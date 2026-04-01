# 대규모 시스템 - 고급 문제

---

## Q1. DAU 1,000만 SNS 서비스의 피드 시스템을 설계하시오. Fan-out 전략 선택과 트레이드오프를 포함하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

SNS 피드를 매번 실시간으로 계산하면(팔로잉 500명의 최신 게시물을 조회 + 병합 정렬), 피드 요청마다 수백ms가 걸려 DAU 1,000만 규모에서는 DB가 감당할 수 없다. 읽기 시점의 부하를 쓰기 시점으로 옮기는 Fan-out 전략이 필요하다.

### 하이브리드 Fan-out 전략

**일반 사용자 (팔로워 < 10만):** Fan-out on Write
- 게시물 작성 시 Fan-out Worker가 팔로워의 Redis 피드 캐시에 즉시 반영
- 피드 조회 시 Redis Sorted Set에서 바로 반환 (< 50ms)
- 팔로워 수가 적으므로 쓰기 비용이 합리적

**셀럽 사용자 (팔로워 > 10만):** Fan-out on Read
- 게시물을 셀럽 타임라인에만 저장
- 피드 조회 시 캐시된 일반 피드 + 셀럽 게시물을 실시간 병합
- 1,000만 팔로워에게 Push하는 비용(수 분 소요)을 피함

### 트래픽 산정
- 게시물 작성: DAU 10% × 1건 = 100만 건/일 ≈ 12 RPS
- Fan-out 쓰기: 100만 × 평균 팔로워 500 = 5억 캐시 쓰기/일 ≈ 5,800 writes/sec
- 피드 읽기: 1,000만 × 10회 = 1억 조회/일 ≈ 1,157 RPS (피크 시 ×5 = 약 6,000 RPS)

### 저장소
- 게시물: DynamoDB (높은 쓰기 처리량, 단일 자릿수 ms 응답)
- 피드 캐시: Redis Sorted Set (score=timestamp, 사용자당 최근 500개 유지)
- 미디어: S3 + CloudFront (이미지/동영상은 Object Storage + CDN)

### 확장 고려사항
- 비활성 사용자(30일 이상 미접속)의 피드 캐시는 갱신하지 않아 비용 절감
- 셀럽 판단 기준(팔로워 10만)은 동적으로 관리. 바이럴 계정도 있으므로 Fan-out 지연 모니터링과 연동

</details>

---

## Q2. 실시간 채팅 시스템에서 100만 동시 접속을 처리하기 위한 아키텍처를 설계하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

HTTP 폴링으로 채팅을 구현하면 동시 접속 100만 명 × 초당 1회 폴링 = 초당 100만 건의 대부분 "빈" 요청이 발생한다. WebSocket(양방향 영구 연결 프로토콜)으로 전환하면 서버가 새 메시지를 즉시 push할 수 있어 불필요한 요청이 사라진다.

### 아키텍처
```
[Client] → WebSocket → [Chat Server Cluster (20대+)]
                              ↕ Redis Pub/Sub (서버 간 실시간 라우팅)
                              ↓ Kafka (메시지 영속 저장, 순서 보장)
                         [Message Store (Cassandra)]
```

### 핵심 설계
- **연결 관리:** Redis에 user→server 매핑 저장. 서버당 약 5만 WebSocket 연결 (OS 파일 디스크립터 및 커널 튜닝 필요: `ulimit -n 65536`, `net.core.somaxconn`)
- **메시지 라우팅:** User A → Chat Server 1 → Redis Pub/Sub에서 User B의 서버(Chat Server 3) 조회 → 해당 서버로 전달 → User B에게 push
- **순서 보장:** Kafka 파티션 키 = channel_id. 같은 채팅방의 메시지는 같은 파티션에 순서대로 기록
- **그룹 채팅:** 소규모(< 50명) Write-time Fan-out (즉시 전달), 대규모(50~500명) Read-time Fan-out (그룹 타임라인에서 읽기)
- **오프라인 사용자:** Push Notification (FCM/APNs)으로 알림

### 장애 대응
- Chat Server 장애: LB Health Check 감지 → 클라이언트 자동 재연결(WebSocket reconnect) → 다른 서버 배정
- 메시지 중복 방지: message_id 기반 멱등성(Idempotency, 같은 연산을 여러 번 수행해도 결과가 동일한 성질) 처리
- 네트워크 끊김: 클라이언트 로컬 큐에 임시 저장 → 재연결 시 last_received_message_id 기준 동기화

### 트래픽 산정
- 초당 메시지: 100만 × 2건/분 ÷ 60 ≈ 33,000 msg/sec (피크 시 ×3 = 약 100,000 msg/sec)
- 일일 저장: 약 30억 건 × 500B = 일 1.5TB

</details>

---

## Q3. 마이크로서비스 환경에서 Saga 패턴을 사용한 분산 트랜잭션 설계를 Choreography와 Orchestration 방식으로 비교하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

모놀리식 아키텍처에서는 단일 DB에서 ACID 트랜잭션(Atomicity, Consistency, Isolation, Durability를 보장하는 트랜잭션)으로 데이터 정합성을 보장했다. 마이크로서비스에서는 서비스마다 별도 DB를 사용하므로, 여러 서비스에 걸친 작업(예: 주문 생성 + 결제 + 재고 차감)을 하나의 트랜잭션으로 묶을 수 없다. 이를 해결하기 위해 **Saga 패턴**(장기 실행 트랜잭션을 여러 로컬 트랜잭션의 연쇄로 분해하고, 실패 시 보상 트랜잭션으로 롤백하는 패턴)이 등장했다.

### Choreography (이벤트 기반)

각 서비스가 이벤트를 발행하고, 다음 서비스가 해당 이벤트를 구독하여 처리한다. 중앙 조율자가 없다.

```
주문 서비스: 주문 생성 → [주문 생성 이벤트 발행]
                              ↓
결제 서비스: 이벤트 수신 → 결제 처리 → [결제 완료 이벤트 발행]
                              ↓
재고 서비스: 이벤트 수신 → 재고 차감

실패 시 보상 트랜잭션:
결제 실패 → [결제 실패 이벤트 발행] → 주문 서비스: 주문 취소 (보상)
```

### Orchestration (중앙 조율)

Saga Orchestrator(중앙 조율 서비스)가 각 단계를 순서대로 호출하고, 실패 시 역순으로 보상 트랜잭션을 실행한다.

```
Saga Orchestrator → 1. 주문 생성 → 2. 결제 처리 → 3. 재고 차감
                  ← 실패 시 역순으로 보상 실행:
                     3. 재고 복원 → 2. 결제 취소 → 1. 주문 취소
```

### 비교

| 구분 | Choreography | Orchestration |
|------|-------------|---------------|
| 결합도 | 느슨 (각 서비스가 이벤트만 알면 됨) | Orchestrator가 모든 서비스를 알아야 함 |
| 복잡도 | 서비스가 많아지면 이벤트 흐름 추적이 어려움 | 중앙에서 전체 흐름을 관리하므로 파악 용이 |
| 확장성 | 새 서비스 추가 시 이벤트만 구독하면 됨 | Orchestrator 코드 수정 필요 |
| 디버깅 | 어려움 (이벤트 체인 추적 필요) | 상대적으로 쉬움 (Orchestrator 로그 확인) |
| 적합 상황 | 단순한 흐름, 서비스 수 적을 때 (3~4개) | 복잡한 흐름, 보상 로직이 많을 때 |

### 공통 필수 사항

두 방식 모두 다음을 함께 적용해야 안정적이다:
- **멱등성(Idempotency)**: 같은 이벤트가 중복 전달되어도 결과가 동일해야 한다. 메시지 고유 ID + 처리 이력 테이블로 구현
- **Transactional Outbox 패턴**: DB 변경과 이벤트 발행을 하나의 트랜잭션으로 보장한다. DB의 outbox 테이블에 이벤트를 저장하고, 별도 프로세스(CDC 등)가 이를 읽어 메시지 큐에 발행

</details>

---

## Q4. 글로벌 서비스(DAU 1억)의 데이터 복제 전략과 일관성 모델을 설계하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

단일 리전에서 서비스를 운영하면, 원격 사용자의 네트워크 지연이 크고(미국↔한국 RTT 약 150~200ms), 해당 리전 장애 시 전체 서비스가 중단된다. 멀티 리전으로 확장하면 지연과 가용성 문제를 해결할 수 있지만, **여러 리전 간 데이터를 어떻게 동기화할 것인가**라는 새로운 과제가 생긴다. CAP 정리(Consistency, Availability, Partition tolerance 중 최대 2개만 보장 가능하다는 분산 시스템 이론)에 따라 데이터 유형별로 일관성 모델을 다르게 적용해야 한다.

### 멀티 리전 데이터 복제

| 데이터 유형 | 복제 방식 | 일관성 모델 | 서비스 | 선택 근거 |
|------------|----------|-----------|--------|----------|
| 사용자 프로필 | 비동기 복제 | 최종 일관성 (Eventually Consistent) | DynamoDB Global Tables | 프로필 변경이 수 초 늦게 반영되어도 사용자 경험에 큰 영향 없음 |
| 결제/주문 | 단일 리전 쓰기 + 읽기 복제 | 강한 일관성 (Strong Consistency) | Aurora Global (쓰기는 프라이머리 리전만) | 금전 관련 데이터는 정합성이 최우선. 최종 일관성은 이중 결제 등의 위험 |
| 세션 | 리전별 독립 관리 | 리전 로컬 일관성 | ElastiCache Global Datastore | 사용자가 리전을 이동하는 경우는 드물고, 재로그인으로 해결 가능 |
| 이벤트/로그 | 비동기 미러링 | 최종 일관성 | Kafka MirrorMaker 2.0 | 분석용 데이터이므로 수 초~수 분 지연 허용 |

### 충돌 해결 전략

멀티 리전에서 동일 데이터가 동시에 변경되면 충돌이 발생한다.

- **Last Writer Wins (LWW)**: 타임스탬프가 더 최신인 쓰기가 우선. 구현이 단순하나, 동시 쓰기 시 한쪽 변경이 유실될 수 있다
- **Application-Level Resolution**: 비즈니스 로직으로 충돌 해결. 예: 장바구니는 양쪽 변경을 모두 병합(union)
- **CRDT (Conflict-free Replicated Data Type)**: 수학적으로 충돌이 발생할 수 없는 자료구조. 예: G-Counter(증가만 가능한 카운터), OR-Set(추가/삭제가 자유로운 집합). 구현 복잡도가 높지만 자동으로 수렴(convergence) 보장

### Cell Architecture

각 리전이 **독립된 Cell(셀)**로 동작하여, 한 리전의 장애가 다른 리전으로 전파되지 않도록 설계한다. 리전 간 의존성을 최소화하고, 각 Cell이 독자적으로 서비스를 제공할 수 있어야 한다.

</details>

---

## Q5. 초당 10만 RPS를 처리하는 API 시스템의 다층 캐싱 아키텍처를 설계하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

10만 RPS를 DB만으로 처리하려면, 일반적인 RDB가 Read Replica를 포함해 초당 수만 건을 처리하므로 DB만으로는 부족하다. 여러 계층의 캐시를 배치하여 DB에 도달하는 요청을 단계적으로 줄여야 한다.

### 다층 캐싱 구조

각 계층의 히트율은 워크로드 특성에 따라 달라지며, 아래는 일반적인 읽기 중심 API의 예시이다.

```
[Client] ← 브라우저 캐시 (Cache-Control 헤더로 제어)
    ↓
[CDN Edge] ← 약 60% 히트 → 6만 RPS 처리 (정적 콘텐츠, API 응답 캐시)
    ↓ 4만 RPS
[API Gateway] ← Rate Limiting (Token Bucket 알고리즘으로 남용 방지)
    ↓
[App Server] ← 로컬 캐시 (Caffeine 등 JVM 내 캐시, 약 10% 히트) → 4천 RPS 처리
    ↓ 3.6만 RPS
[Redis Cluster] ← 분산 캐시 (약 70% 히트) → 2.5만 RPS 처리
    ↓ 약 1.1만 RPS
[DB Cluster] ← 실제 도달: 약 1.1만 RPS
  (Read Replica 4대 + 필요 시 샤딩)
```

### 캐시 무효화 전략 (계층별)

| 계층 | 무효화 방식 | 이유 |
|------|-----------|------|
| CDN | Surrogate Key + Soft Purge | 태그 기반으로 연관 캐시를 선택적 삭제. Soft Purge는 새 데이터를 가져오는 동안 이전 캐시를 제공 |
| Redis | 이벤트 기반 무효화 (데이터 변경 시 Kafka → Cache Invalidator 서비스가 해당 키 삭제) | 데이터 변경 즉시 캐시를 갱신하여 불일치 최소화 |
| 로컬 캐시 | 짧은 TTL (5~10초) + Redis Pub/Sub로 서버 간 동기화 | 로컬 캐시는 서버 간 공유가 안 되므로 TTL을 짧게 설정하고, 중요한 변경은 Pub/Sub로 즉시 알림 |

### 장애 시나리오

| 장애 | 대응 |
|------|------|
| Redis 장애 | 로컬 캐시 히트율 상승 + DB Direct 폴백. 이때 DB 부하가 급증하므로 서킷브레이커를 적용하여 과부하 방지 (Graceful Degradation) |
| DB 장애 | 캐시 TTL을 연장하여 가능한 한 캐시에서 응답. 쓰기는 메시지 큐에 버퍼링하고, 읽기 전용 모드로 전환 |

</details>

---

## Q6. 대규모 Elasticsearch 클러스터의 성능 최적화 전략을 인덱싱, 검색, 운영 관점에서 설명하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

Elasticsearch는 기본 설정으로도 동작하지만, 데이터가 수십TB, 쿼리가 초당 수천 건에 달하면 기본 설정으로는 성능이 급격히 저하된다. 인덱싱, 검색, 운영 각 관점에서 최적화가 필요하다.

### 인덱싱 성능 최적화

| 전략 | 동작 | 왜 효과적인가 |
|------|------|-------------|
| **Bulk API** | 단건 대신 수천 건을 하나의 HTTP 요청으로 배치 인덱싱 | 요청당 네트워크 오버헤드와 Lucene 세그먼트 생성 비용을 분산 |
| **refresh_interval 조정** | 기본 1초 → 대량 적재 시 30초로 변경 | refresh(검색 가능 상태로 만드는 작업)가 1초마다 실행되면 인덱싱 속도가 저하됨 |
| **replica 0** | 초기 대량 적재 시 복제본을 비활성화하고, 적재 완료 후 복원 | 인덱싱된 데이터를 복제본에도 기록하는 비용 제거 |
| **인덱스 사전 생성** | 시계열 인덱스(`logs-2026-04-01`)를 미리 생성 | 새 인덱스 생성 시의 오버헤드(매핑 설정, 샤드 할당)를 미리 처리 |

### 검색 성능 최적화

| 전략 | 동작 | 왜 효과적인가 |
|------|------|-------------|
| **filter context 활용** | 스코어링(점수 계산)이 불필요한 조건은 `filter`로 실행 | filter는 결과를 캐시할 수 있고, 점수 계산 비용이 없어 빠름 |
| **keyword 타입** | 정확 일치 검색 필드는 `text` 대신 `keyword` 타입 | text 필드는 Analyzer로 토큰화하므로 인덱싱/검색 비용이 높음 |
| **쿼리 캐시** | 자주 반복되는 쿼리의 결과를 노드 레벨에서 캐싱 | 동일 쿼리 재실행 시 디스크 I/O 없이 즉시 반환 |
| **routing** | 관련 데이터를 같은 샤드에 배치 (예: `routing=user_id`) | 검색 시 모든 샤드를 스캔하지 않고 특정 샤드만 조회 |

### 운영 최적화

- **ILM(Index Lifecycle Management)**: Hot(SSD) → Warm(HDD) → Cold → Delete 단계로 비용 최적화
- **JVM Heap**: 물리 메모리의 50% 이하, 최대 31GB 권장 (출처: [Elastic 공식 가이드](https://www.elastic.co/guide/en/elasticsearch/reference/current/advanced-configuration.html)). 31GB를 넘으면 JVM이 Compressed OOPs(Ordinary Object Pointers)를 사용할 수 없어 오히려 성능이 저하됨
- **샤드 크기**: 샤드당 20~40GB 권장. 너무 작으면 샤드 수가 과도해져 Master 노드에 부담, 너무 크면 리밸런싱과 복구가 느림
- **Coordinating Node 분리**: 검색 요청의 Scatter-Gather와 인덱싱 부하를 물리적으로 분리하여, 검색 지연이 인덱싱에 영향 받지 않도록 함

</details>

---

## 참고문헌

- [Kafka Documentation - Design](https://kafka.apache.org/documentation/#design)
- [Martin Fowler - Microservices and Sagas](https://microservices.io/patterns/data/saga.html)
- [AWS DynamoDB Global Tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GlobalTables.html)
- [Elasticsearch Performance Tuning](https://www.elastic.co/guide/en/elasticsearch/reference/current/tune-for-search-speed.html)
- [AWS Well-Architected - Performance Efficiency Pillar](https://docs.aws.amazon.com/wellarchitected/latest/performance-efficiency-pillar/welcome.html)
- [Elastic JVM Heap Size Configuration](https://www.elastic.co/guide/en/elasticsearch/reference/current/advanced-configuration.html)
