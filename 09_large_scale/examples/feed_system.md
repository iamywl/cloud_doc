# SNS 피드 시스템 설계 예제

## 등장 배경

초기 SNS 서비스에서 피드(타임라인)를 보여주려면, 사용자가 팔로우하는 모든 사람의 최신 게시물을 실시간으로 조회하고 시간순으로 정렬해야 했다. 팔로잉이 500명이면 500개의 테이블/파티션을 조회한 뒤 병합 정렬하는 것인데, 이 작업을 매 피드 요청마다 실행하면 수백 밀리초~수 초가 걸린다. DAU(Daily Active Users, 일일 활성 사용자)가 수백만 명이 되면 이런 실시간 계산 방식은 DB를 감당할 수 없다.

이 문제를 해결하기 위해 **게시물 작성 시점에 미리 팔로워들의 피드를 구성해두는 Fan-out 전략**이 등장했다. 읽기 시점의 부하를 쓰기 시점으로 옮기는 것이 핵심 아이디어이다.

---

## 요구사항

- DAU 1,000만, 팔로워 수 최대 1,000만 (셀럽 계정)
- 피드 로딩 < 500ms
- 게시물 작성 후 팔로워 피드에 30초 이내 반영
- 좋아요, 댓글, 공유 실시간 반영

---

## 전체 아키텍처

```
[클라이언트]
    ↓
[API Gateway + CDN]
    ↓
┌──────────────┬──────────────┐
│ Post Service │ Feed Service │
│ (게시물 CRUD)│ (피드 생성)   │
└──────┬───────┴──────┬───────┘
       ↓              ↓
[Post Storage]  [Feed Cache (Redis)]
 (DynamoDB)           ↓
       ↓         [Feed Storage]
[Kafka/SNS]      (Cassandra)
       ↓
[Fan-out Workers]
```

---

## 핵심 설계: Fan-out 전략 (Why → How)

피드를 생성하는 시점에 따라 크게 두 가지 전략이 있다.

### Fan-out on Write (Push 모델)

게시물이 작성되는 시점에 미리 팔로워들의 피드에 넣어둔다.

```
User A가 게시물 작성
  → Fan-out Worker가 A의 팔로워 목록 조회 (예: 1,000명)
  → 각 팔로워의 Redis 피드 캐시에 게시물 ID 추가
  → 1,000명의 피드가 갱신됨
```

| 장점 | 단점 |
|------|------|
| 피드 읽기가 매우 빠르다. Redis에서 이미 구성된 피드를 가져오기만 하면 된다 | 셀럽(팔로워 1,000만)이 게시물 작성 시 1,000만 건의 캐시 갱신이 발생. 수 분이 걸릴 수 있다 |
| 구현이 단순하다 | 비활성 사용자(30일 이상 미접속)에게도 불필요한 캐시 갱신이 발생 |

### Fan-out on Read (Pull 모델)

피드를 요청하는 시점에 팔로잉 목록을 기반으로 실시간 계산한다.

```
User B가 피드 요청
  → B의 팔로잉 목록 조회 (예: 500명)
  → 각 팔로잉의 최신 게시물 조회
  → 시간순 병합 정렬 (Merge Sort)
  → 결과 반환
```

| 장점 | 단점 |
|------|------|
| 쓰기 부하가 없다. 게시물은 저자의 타임라인에만 저장 | 읽기 시 다수의 쿼리가 필요하여 응답이 느림 (수백ms) |
| 비활성 사용자에 대한 비용 없음 | 팔로잉이 많을수록 느려짐 |

### 하이브리드 전략 (실무 권장)

대부분의 대규모 SNS(Instagram, Twitter 등)는 두 전략을 조합한다.

```
일반 사용자 (팔로워 < 10만): Fan-out on Write
  → 게시물 작성 시 팔로워 피드에 즉시 반영
  → 팔로워 수가 적으므로 쓰기 비용이 합리적

셀럽 사용자 (팔로워 > 10만): Fan-out on Read
  → 셀럽 게시물은 셀럽 타임라인에만 저장
  → 피드 조회 시 셀럽 게시물을 실시간으로 가져와 병합

User B의 피드 = [캐시된 일반 피드] + [셀럽 게시물 실시간 조회] → 시간순 병합
```

---

## 피드 캐시 구조

Redis의 Sorted Set 자료구조를 사용한다. Sorted Set은 각 원소에 점수(score)를 부여하여 정렬 상태를 유지하는 자료구조이다.

```
Redis Sorted Set:
  Key: feed:{user_id}
  Score: timestamp (게시 시각)
  Value: post_id

  feed:user_789
    score: 1680000100 → post_5001
    score: 1680000200 → post_5002
    score: 1680000300 → post_5003

  피드 조회: ZREVRANGEBYSCORE feed:user_789 +inf -inf LIMIT 0 20
  → 최신 20개 게시물 ID를 O(log N + 20) 시간에 반환

캐시 크기 제한: 사용자당 최근 500개 게시물 ID만 유지
  → ZREMRANGEBYRANK로 500개 초과 시 오래된 항목 자동 삭제
```

---

## 게시물 저장소 설계

```
Posts 테이블 (DynamoDB):
  PK: post_id
  Attributes: author_id, content, media_urls,
              like_count, comment_count, created_at

Timeline 테이블 (Cassandra):
  PK: user_id (파티션 키)
  CK: created_at (DESC) (클러스터링 키 - 파티션 내 정렬 기준)
  Columns: post_id, author_id, preview
```

Cassandra를 Timeline 저장소로 선택한 이유: 쓰기 성능이 높고(append-only 구조), 파티션 키(user_id) 기준으로 시간순 정렬된 데이터를 효율적으로 읽을 수 있다.

---

## 실시간 상호작용

```
좋아요/댓글 카운터:
  Redis INCR 명령으로 즉시 카운터 증가 → 비동기로 DB에 반영 (Write-Behind 패턴)
  → 사용자에게는 실시간 카운터 표시, DB에는 최종 일관성(Eventually Consistent) 보장

실시간 알림:
  [좋아요 이벤트] → Kafka → Notification Worker → Push Notification / WebSocket
```

---

## 트래픽 산정

```
DAU: 1,000만
평균 피드 조회: 사용자당 일 10회
피드 읽기 RPS: 1,000만 × 10 / 86,400 ≈ 1,157 RPS (평균)
피크 시: × 5 = 약 6,000 RPS

게시물 작성: DAU의 10%가 일 1건 = 100만 건/일
Fan-out 쓰기 (평균 팔로워 500명): 100만 × 500 = 5억 캐시 쓰기/일
초당 캐시 쓰기: 5억 / 86,400 ≈ 5,800 writes/sec (평균)
```

---

## 확장 포인트

| 과제 | 해결 방안 |
|------|----------|
| 셀럽 Fan-out 지연 | 하이브리드 모델로 셀럽 게시물은 읽기 시 병합 |
| 피드 정렬 개인화 | ML 기반 랭킹 모델 (단순 시간순에 관심도, 참여율 등 가중치 적용) |
| 미디어 처리 | S3에 업로드 → Lambda/Step Functions로 트랜스코딩 → CloudFront CDN 배포 |
| 글로벌 서비스 | DynamoDB Global Tables (멀티 리전 복제) + 리전별 Redis 캐시 |

---

## 실무 팁

- Fan-out on Write에서 비활성 사용자(30일 이상 미접속)의 피드 캐시는 갱신하지 않는 것이 비용 효율적이다. 재접속 시 Feed를 새로 생성하면 된다.
- Redis Sorted Set의 피드 캐시 크기(ZCARD)를 제한하라. 사용자당 500~1,000개를 초과하면 ZRANGEBYSCORE 성능이 저하된다. `ZREMRANGEBYRANK`로 오래된 항목을 정리하라.
- 셀럽 계정 판단 기준(팔로워 10만)은 정적이 아니라 동적으로 관리하라. 갑자기 바이럴이 되는 계정도 있으므로, Fan-out 지연 모니터링과 함께 임계값을 자동 조정하는 로직이 필요하다.

---

## 참고문헌

- [AWS DynamoDB Global Tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GlobalTables.html)
- [Redis Sorted Sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/)
- [Martin Fowler - CQRS](https://martinfowler.com/bliki/CQRS.html)
- [AWS CloudFront CDN Best Practices](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/best-practices.html)
- [Instagram Engineering - Scaling the Instagram Explore Recommendations](https://engineering.fb.com/2023/08/09/ml-applications/scaling-instagram-explore-recommendations/)
