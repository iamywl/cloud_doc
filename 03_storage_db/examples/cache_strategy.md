# 캐싱 전략 설계 예제

## 등장 배경

애플리케이션이 데이터를 읽을 때마다 DB에 쿼리를 보내면, DB의 CPU/디스크 I/O가 포화되어 응답 시간이 증가하고 결국 서비스가 느려진다. 특히 같은 데이터를 반복적으로 읽는 패턴(상품 정보 조회, 세션 확인 등)에서는 매번 DB를 조회하는 것이 비효율적이다.

**캐시(Cache)**는 자주 접근하는 데이터를 빠른 저장소(주로 DRAM 기반 인메모리)에 임시 복사하여, DB 조회 없이 즉시 반환하는 기법이다. DRAM의 읽기 지연은 약 100나노초로, 디스크 기반 DB의 1~10밀리초 대비 10,000~100,000배 빠르다. 이 속도 차이가 캐싱의 근본적인 가치다.

캐싱 개념은 CPU 캐시(L1/L2/L3)에서 시작되었지만, 2000년대 Memcached(2003), Redis(2009)의 등장으로 분산 캐시가 웹 서비스의 표준 아키텍처가 되었다.

---

## 1. 캐싱이 필요한 이유

### 왜 DB만으로 부족한가

```
캐시 미사용:
  [App] ──매번 쿼리──→ [DB]
  지연: 1~10ms/쿼리, DB CPU 사용률: 80~90%
  초당 쿼리 한계: 수천 QPS (인스턴스 사양 의존)

캐시 사용:
  [App] ──→ [Redis Cache] ──Hit──→ 즉시 반환 (< 1ms)
                │
                └──Miss──→ [DB] → 캐시에 저장 → 반환

  효과:
  - DB 부하 80~95% 감소 (캐시 Hit Rate 90% 이상 시)
  - 응답 시간: DB 직접 조회 5ms → 캐시 Hit 0.5ms (10x 개선)
  - DB 인스턴스를 다운그레이드하여 비용 절감 가능
```

## 2. 캐싱 전략 비교

### Cache-Aside (Lazy Loading)

**왜 가장 많이 사용되는가**: 구현이 간단하고, 실제로 요청된 데이터만 캐싱하므로 메모리 낭비가 적다.

```
읽기:
  [App] → Cache에 데이터 있나? → Hit → 반환
                                → Miss → DB 조회 → Cache 저장 → 반환

쓰기:
  [App] → DB에 쓰기 → Cache에서 해당 키 삭제 (Invalidate)
  (Cache를 갱신하지 않고 삭제하는 이유: 갱신 시점의 race condition 방지)
```

| 장점 | 단점 |
|------|------|
| 구현 간단 -- 캐시 라이브러리 없이 직접 구현 가능 | Cache Miss 시 DB 조회 지연 발생 |
| 필요한 데이터만 캐싱 -- 메모리 효율적 | 데이터 불일치 가능 (TTL 만료 전까지 오래된 데이터 반환) |
| Cache 장애 시 DB에서 서빙 가능 -- 장애 내성 | Cold Start 문제 -- 서비스 시작 시 캐시가 비어있음 |

### Write-Through

**왜 사용하는가**: 캐시와 DB의 데이터가 항상 동기화되어야 하는 경우에 적합하다.

```
쓰기:
  [App] → Cache에 쓰기 → Cache가 DB에 동기 쓰기 → 완료 (두 단계 모두 완료 후 반환)

읽기:
  [App] → Cache에서 읽기 (항상 최신 데이터가 캐시에 존재)
```

| 장점 | 단점 |
|------|------|
| 캐시와 DB 항상 동기화 | 쓰기 지연 증가 (Cache + DB 두 번 쓰기) |
| 읽기 시 Cache Miss 없음 | 사용하지 않는 데이터도 캐싱 -- 메모리 낭비 |
| 데이터 일관성 높음 | Cache 장애 시 쓰기 실패 |

### Write-Behind (Write-Back)

**왜 사용하는가**: 쓰기 성능이 최우선이고, 일시적인 데이터 유실이 허용되는 경우(리더보드, 카운터 등)에 적합하다.

```
쓰기:
  [App] → Cache에 쓰기 → 즉시 완료 반환 (DB 쓰기를 기다리지 않음)
                  │
           [비동기 배치 프로세스]
                  │ (일정 간격 또는 일정 건수마다)
                  ▼
               [DB에 배치 쓰기]
```

| 장점 | 단점 |
|------|------|
| 쓰기 성능 최고 (비동기, 즉시 반환) | 데이터 유실 위험 (Cache 장애 시 아직 DB에 안 쓴 데이터 손실) |
| DB 쓰기 부하 평탄화 (배치로 모아서 쓰기) | 구현 복잡 (배치 프로세스, 장애 복구 로직 필요) |
| 배치 쓰기로 DB 최적화 (INSERT 묶음) | 일관성 보장 어려움 |

### Read-Through

```
읽기:
  [App] → Cache에 요청 → Hit → 반환
                        → Miss → Cache가 직접 DB 조회 → 저장 → 반환

  (Cache-Aside와 유사하나, DB 조회를 애플리케이션이 아닌 캐시 라이브러리가 처리)
```

## 3. 전략 선택 가이드

| 상황 | 추천 전략 | 이유 |
|------|----------|------|
| 읽기 위주, 간단한 캐싱 | Cache-Aside | 구현 간단, 장애 내성 |
| 읽기/쓰기 모두 빈번, 일관성 중요 | Write-Through | 캐시-DB 항상 동기화 |
| 쓰기 폭주, 약간의 유실 허용 | Write-Behind | 쓰기 성능 최고, DB 부하 분산 |
| 읽기 위주, 캐시 라이브러리 활용 | Read-Through | 캐시가 DB 조회 자동 처리 |
| 실시간 정합성 필수 | Write-Through + Cache-Aside | 쓰기 동기화 + 읽기 최적화 |

## 4. 실전 설계: 이커머스 캐싱

```
┌─────────────────────────────────────────────────┐
│                  캐싱 아키텍처                    │
│                                                 │
│  [상품 목록] ← Cache-Aside + TTL 1시간          │
│  Redis String: "product:{id}" → JSON            │
│  (상품 정보는 드물게 변경, 1시간 TTL이면 충분)     │
│                                                 │
│  [장바구니] ← Write-Through (실시간 동기화)      │
│  Redis Hash: "cart:{user_id}" → {상품:수량}      │
│  (장바구니 변경 시 Redis와 DB에 동시 반영)        │
│                                                 │
│  [세션] ← Write-Through + TTL 30분              │
│  Redis String: "session:{token}" → 사용자 정보   │
│  (세션 데이터는 정합성 필수, 30분 비활성 시 만료)  │
│                                                 │
│  [인기 상품 랭킹] ← Write-Behind (배치 집계)     │
│  Redis Sorted Set: "ranking:daily" → {상품:점수} │
│  (실시간 집계 후 주기적으로 DB에 저장)             │
│                                                 │
│  [재고 수량] ← Write-Behind + 주기적 DB 동기화   │
│  Redis String: "stock:{product_id}" → 수량       │
│  (DECR로 실시간 차감, 분 단위로 DB와 정합)        │
└─────────────────────────────────────────────────┘
```

## 5. 캐시 무효화 전략

### 왜 캐시 무효화가 어려운가

Phil Karlton의 유명한 말처럼, "컴퓨터 과학에서 어려운 것은 두 가지뿐이다: 캐시 무효화와 이름 짓기." 캐시에 저장된 데이터가 원본(DB)과 달라지는 시점을 정확히 감지하고 처리하는 것이 핵심 과제다.

| 전략 | 설명 | 적합 상황 |
|------|------|----------|
| TTL 기반 | 일정 시간 후 자동 만료. 만료 후 다음 요청에서 DB 재조회 | 허용 가능한 불일치 (상품 정보, 설정 등) |
| 이벤트 기반 | DB 변경 시 캐시 삭제/갱신. CDC 또는 애플리케이션 이벤트 활용 | 실시간 일관성 (재고, 가격 등) |
| 버전 기반 | 키에 버전 포함 (예: `product:v2:{id}`). 버전 변경 시 새 키 사용 | 정적 자산, 설정 파일 |
| 퍼블리시 기반 | Redis Pub/Sub로 전체 노드에 무효화 메시지 전파 | 분산 캐시 클러스터 (여러 앱 인스턴스가 로컬 캐시를 사용할 때) |

### 캐시 스탬피드 방지

**캐시 스탬피드(Cache Stampede)**: 인기 키가 만료되는 순간, 동시에 수백~수천 요청이 캐시 Miss를 겪고 전부 DB로 쿼리를 보내는 현상이다. DB에 순간적으로 과부하가 걸려 전체 서비스가 느려질 수 있다.

```
문제: 인기 키 만료 시 동시에 수백 요청이 DB로 집중

해결 1: 뮤텍스 (분산 락)
  캐시 Miss 발생 시:
    SETNX cache_lock:{key} 1 EX 5   ← 락 획득 시도
    
    SETNX(SET if Not eXists): 키가 존재하지 않을 때만 값을 설정하는
    Redis 원자적 명령이다. 여러 클라이언트가 동시에 SETNX를 호출해도
    오직 하나만 성공(1 반환)하고, 나머지는 실패(0 반환)한다.
    EX 5는 5초 후 자동 만료(데드락 방지).
    
    락 획득 성공(반환값 1) → DB 조회 → 캐시 저장 → 락 해제(DEL)
    락 획득 실패(반환값 0) → 50ms 대기 → 캐시 재확인 (락 보유자가 캐시를 채웠을 가능성)

해결 2: 사전 갱신 (Preemptive Refresh)
  TTL 만료 전에 백그라운드에서 캐시를 갱신한다.
  예: TTL 60초, 50초 시점에 비동기 갱신 트리거
  → 캐시가 만료되는 일 자체가 발생하지 않음

해결 3: 확률적 만료 (Jitter)
  TTL에 랜덤 값을 추가하여 동시 만료를 방지한다.
  TTL = base_ttl + random(-jitter, +jitter)
  예: 60초 ± 10초 → 각 키가 50~70초 사이에 제각각 만료
  → 동일 시점에 만료되는 키 수를 분산
```

## 6. 캐시 모니터링 지표

| 지표 | 의미 | 목표값 | 이상 시 조치 |
|------|------|--------|-------------|
| Hit Rate | 캐시 적중률 (캐시에서 바로 반환된 비율) | > 90% | TTL 조정, 캐시 워밍, 키 설계 검토 |
| Miss Rate | 캐시 미적중률 | < 10% | 위와 동일 |
| Eviction Count | 메모리 부족으로 제거된 키 수 | 최소화 | 메모리 증설 또는 TTL 단축 |
| Memory Usage | 메모리 사용률 | < 80% | 80% 초과 시 Eviction 시작 위험 |
| Latency (P99) | 99퍼센타일 응답 시간 | < 1ms | 네트워크 지연, 키 크기 점검 |
| Connection Count | 활성 연결 수 | 풀 크기 이내 | 커넥션 풀 설정 점검 |

## 7. 다계층 캐싱 (Multi-Level Cache)

### 왜 여러 계층이 필요한가

각 계층은 속도와 용량의 트레이드오프가 다르다. 가까울수록 빠르지만 용량이 작고, 멀수록 느리지만 용량이 크다. 여러 계층을 조합하면 각 계층의 장점을 살릴 수 있다.

```
[클라이언트] → [CDN (CloudFront)] → [API Gateway Cache]
                                          │
                                          ▼
                                   [애플리케이션]
                                          │
                                   [로컬 캐시 (In-Memory)]
                                          │ Miss
                                   [분산 캐시 (Redis)]
                                          │ Miss
                                   [데이터베이스]

L1: CDN/브라우저 캐시
    → 정적 자산(이미지, CSS, JS), 공개 API 응답
    → 지연: 수 ms (가장 가까운 엣지에서 반환)

L2: API Gateway 캐시
    → API 레벨 캐싱, 스테이지별 설정
    → 지연: 수 ms

L3: 로컬 캐시 (Caffeine, Guava 등)
    → 앱 인스턴스 메모리에 저장, 네트워크 호출 없음
    → 지연: 마이크로초 (가장 빠름, 단 인스턴스 간 동기화 없음)

L4: 분산 캐시 (Redis/Memcached)
    → 여러 앱 인스턴스가 공유하는 캐시
    → 지연: 서브밀리초 (네트워크 1홉)

L5: DB
    → 최종 데이터 소스
    → 지연: 1~10ms
```

## 8. 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 인메모리 캐시 (Redis) | ElastiCache for Redis | Memorystore for Redis | Azure Cache for Redis |
| 인메모리 캐시 (Memcached) | ElastiCache for Memcached | Memorystore for Memcached | - |
| CDN 캐싱 | CloudFront | Cloud CDN | Azure CDN / Front Door |
| API 캐싱 | API Gateway Cache | Apigee Cache | API Management Cache |

## 주의사항

- **캐시 워밍(Cache Warming)**: 서비스 배포/재시작 후 캐시가 비어 있으면 모든 요청이 DB로 가는 Cold Start 문제가 발생한다. 인기 데이터를 미리 캐시에 로드하는 워밍 스크립트를 배포 프로세스에 포함시킨다.
- **직렬화 형식**: JSON보다 MessagePack/Protobuf 사용 시 Redis 메모리 30~50% 절감 + 직렬화/역직렬화 속도 향상이 가능하다 (MessagePack 공식 벤치마크 기준). 단, 디버깅 시 데이터를 사람이 읽을 수 없는 트레이드오프가 있다.
- **Redis Cluster 모드에서의 MGET**: MGET(여러 키를 한 번에 조회)에서 키가 여러 샤드에 분산되면, 내부적으로 샤드별로 쿼리를 분할하여 성능이 저하된다. **해시 태그** (`{tag}:key1`, `{tag}:key2`)를 사용하면 `{tag}` 부분의 해시로 슬롯이 결정되므로, 관련 키들이 같은 샤드에 배치된다.
- **TTL 설계 원칙**: 데이터 변경 빈도에 맞춰 TTL을 설정한다. 자주 변경되는 데이터(재고)는 짧게(30초), 드물게 변경되는 데이터(상품 정보)는 길게(1시간). TTL이 너무 짧으면 Hit Rate가 낮아지고, 너무 길면 데이터 불일치가 커진다.

---

## 참고문헌 (References)

- [Redis 공식 문서 - 캐싱 패턴](https://redis.io/docs/manual/patterns/)
- [Amazon ElastiCache 공식 문서](https://docs.aws.amazon.com/AmazonElastiCache/latest/red-ug/)
- [AWS Caching Best Practices 백서](https://aws.amazon.com/caching/best-practices/)
- [Google Cloud Memorystore 문서](https://cloud.google.com/memorystore/docs/redis)
- [Martin Fowler - Two Hard Things (Cache Invalidation)](https://martinfowler.com/bliki/TwoHardThings.html)
- [Redis SETNX 명령어 문서](https://redis.io/commands/setnx/)
