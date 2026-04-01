# 분산 시스템 핵심 개념

## 등장 배경

초기의 컴퓨팅 시스템은 하나의 서버(단일 노드)에서 모든 처리를 수행했다. 그러나 서비스 규모가 커지면서 단일 서버 방식은 한계에 부딪혔다:

- **수직 확장(Scale-Up)의 한계**: 단일 서버의 CPU, 메모리, 디스크에는 물리적 상한이 있다. 2020년대 기준 단일 서버는 최대 수 TB 메모리, 수백 코어까지 확장 가능하지만, 비용이 기하급수적으로 증가하고 한계가 있다.
- **단일 장애 지점(SPOF, Single Point of Failure)**: 서버 1대가 고장나면 전체 서비스가 중단된다. Google은 데이터센터에서 연간 서버 장애율을 약 2~4%로 보고했다 (출처: Google, "Failure Trends in a Large Disk Drive Population", FAST 2007).
- **지리적 한계**: 서울의 서버 1대로 미국 사용자에게 서비스하면, 네트워크 왕복 시간(RTT, Round Trip Time)만 약 180ms가 소요된다.

이를 해결하기 위해 여러 대의 컴퓨터(노드)를 네트워크로 연결하여 하나의 시스템처럼 동작하게 만드는 **분산 시스템(Distributed System)**이 등장했다. **분산 시스템**이란 네트워크로 연결된 여러 독립적인 컴퓨터가 협력하여 하나의 통합된 시스템으로 동작하는 구조다.

하지만 여러 노드로 나뉘면서 새로운 문제가 발생한다: 노드 간 데이터 동기화, 네트워크 단절 시 동작 방식, 동시 접근 제어 등이다. 이 문서에서는 이러한 분산 시스템 고유의 문제와 해결 방법을 다룬다.

---

## 1. CAP 정리 (CAP Theorem)

### 네트워크 파티션: 이론 전에 실제 사례 먼저

CAP 정리를 이해하려면, 먼저 **네트워크 파티션(Network Partition)**이 실제로 어떻게 발생하는지 알아야 한다.

**네트워크 파티션**이란 분산 시스템의 노드들 사이의 네트워크 통신이 단절되어, 정상 동작하는 노드들이 서로 통신할 수 없는 상태를 말한다. 노드 자체는 살아있지만, 서로에게 메시지를 보낼 수 없다.

**실제 사례**:
- **2012년 AWS US-East-1 장애**: 데이터센터 내부 네트워크 스위치 장애로, 같은 리전 안의 EC2 인스턴스들이 두 그룹으로 분리되었다. 그룹 A의 노드는 그룹 B의 노드와 통신할 수 없었지만, 양쪽 그룹의 노드 자체는 정상 동작 중이었다 (출처: AWS Post-Event Summary, June 2012).
- **2015년 Google Cloud 네트워크 장애**: 라우터 설정 오류로 특정 존(Zone)의 VM들이 다른 존과 약 18분간 통신 불가 상태가 되었다.
- **해저 케이블 절단**: 2008년 지중해 해저 케이블 절단으로 이집트, 인도 등의 인터넷이 수일간 심각하게 저하. 글로벌 분산 시스템에서 리전 간 파티션이 발생한 대표 사례다.

이런 상황에서 시스템은 선택을 해야 한다: "서울 노드와 버지니아 노드가 통신할 수 없는 상태에서, 사용자 요청에 응답할 것인가(Availability), 아니면 데이터 불일치를 막기 위해 요청을 거부할 것인가(Consistency)?"

### CAP 정리의 세 가지 속성

**CAP 정리**는 2000년 Eric Brewer가 제안한 이론으로, 분산 시스템에서 다음 세 가지를 **동시에 만족하는 것은 불가능**하다.

| 속성 | 정의 | 구체적 의미 |
|------|------|-------------|
| **Consistency (일관성)** | 모든 노드가 동일한 데이터를 반환 | 서울 노드에 데이터를 쓴 직후 버지니아 노드에서 읽어도 최신 값이 반환됨 |
| **Availability (가용성)** | 장애가 없는 모든 노드는 반드시 응답 | 일부 노드에 문제가 있어도, 정상 노드는 요청을 거부하지 않고 응답 |
| **Partition Tolerance (분할 허용)** | 네트워크 분할 상황에서도 시스템이 동작 | 노드 간 통신이 끊겨도 시스템이 중단되지 않음 |

### CAP 선택 조합

```
       C (Consistency)
      / \
    CP    CA (실질적으로 불가)
    /       \
   P ─── AP ─── A (Availability)

CP 시스템: 일관성 우선 → ZooKeeper, etcd, HBase
  → 파티션 발생 시, 일관성을 보장할 수 없는 노드는 요청을 거부(에러 반환)
  → 예: 은행 잔액 조회 — 잘못된 잔액을 보여주느니 에러를 반환하는 것이 나음

AP 시스템: 가용성 우선 → Cassandra, DynamoDB, CouchDB
  → 파티션 발생 시에도 모든 노드가 응답, 단 최신 데이터가 아닐 수 있음
  → 예: 소셜 미디어 좋아요 수 — 잠시 1,000이 아닌 998로 보여도 서비스 중단보다 나음

CA 시스템: 네트워크 파티션이 없는 환경 → 전통 RDBMS (MySQL 단일 서버)
  → 단일 노드이므로 파티션 자체가 불가능 → C와 A를 동시에 만족
  → 그러나 분산 시스템이 아니므로 확장성과 고가용성에 한계
```

> 실무에서는 네트워크 파티션(P)을 피할 수 없으므로 **CP vs AP** 선택이 핵심이다.

### PACELC 확장 모델

**PACELC**는 CAP의 한계를 보완한 모델이다. Daniel Abadi가 2012년에 제안했다.

CAP은 네트워크 파티션 발생 시의 선택만 다루지만, PACELC는 **정상 상황에서도 지연(Latency)과 일관성(Consistency) 사이에 트레이드오프가 존재**한다는 점을 추가했다.

```
P(Partition) 발생 시: A(가용성) vs C(일관성)  → CAP과 동일
E(Else, 정상 시):    L(지연시간) vs C(일관성)  → 추가된 관점

DynamoDB: PA/EL
  → 파티션 시: 가용성 우선 (응답은 하되 최신 데이터가 아닐 수 있음)
  → 정상 시: 저지연 우선 (가까운 복제본에서 읽기 → 빠르지만 최신이 아닐 수 있음)

MongoDB (기본 설정): PA/EC
  → 파티션 시: 가용성 우선
  → 정상 시: 일관성 우선 (Primary에서 읽기 → 항상 최신이지만 Primary가 먼 리전이면 느림)
```

## 2. 분산 합의 알고리즘

### 왜 합의 알고리즘이 필요한가

분산 시스템에서 여러 노드가 **하나의 값에 동의**해야 하는 상황이 빈번하다:
- "현재 Leader 노드는 누구인가?" (Leader Election)
- "이 트랜잭션을 커밋할 것인가?" (분산 트랜잭션)
- "설정 값 X의 최신 값은 무엇인가?" (분산 설정 저장소)

네트워크 지연, 노드 장애가 있는 환경에서 모든 노드가 동일한 결론에 도달하려면, 정해진 절차(알고리즘)가 필요하다. 이것이 **분산 합의(Consensus) 알고리즘**이다.

### Raft 알고리즘

**Raft**는 2014년 Diego Ongaro와 John Ousterhout가 발표한 분산 합의 알고리즘이다. 기존의 **Paxos** 알고리즘(Leslie Lamport가 1989년 제안)이 이론적으로 완성도가 높지만 이해와 구현이 매우 어려웠기 때문에, 동일한 합의 보장을 하면서도 이해하기 쉽게 설계되었다 (출처: "In Search of an Understandable Consensus Algorithm", USENIX ATC 2014).

```
노드의 3가지 상태: Leader / Follower / Candidate

1. Leader Election (리더 선출)
   - Leader는 주기적으로 Heartbeat(생존 신호)를 모든 Follower에게 전송 (기본 150~300ms 간격)
   - Follower가 일정 시간(Election Timeout, 보통 150~300ms) 동안 Heartbeat를 받지 못하면
     → Candidate 상태로 전환하고 새 Leader 투표를 시작
   - 과반수(N/2 + 1) 투표를 받은 Candidate가 새 Leader로 선출

2. Log Replication (로그 복제)
   - Client → Leader에게 쓰기 요청
   - Leader가 자신의 로그에 기록 후, 모든 Follower에게 복제 요청 전송
   - 과반수 Follower가 복제 확인 응답 → Leader가 커밋(Committed) 처리
   - 커밋된 항목은 클라이언트에 성공 응답 반환

3. Safety (안전성)
   - 커밋된 로그는 절대 덮어쓰거나 삭제되지 않음
   - Term(임기) 번호로 구버전 Leader 거부: Leader A가 장애 후 복구되어 옛 명령을 보내도,
     새 Leader B의 Term이 더 높으므로 A의 요청은 무시됨
```

| 알고리즘 | 특징 | 사용 사례 |
|----------|------|-----------|
| **Raft** | 이해 용이, Leader 기반, 실무에서 가장 널리 사용 | etcd, Consul, CockroachDB |
| **Paxos** | 이론적 완성도 높음, 구현이 복잡하여 변형 버전이 다양 | Google Chubby, Spanner |
| **ZAB** | ZooKeeper 전용 프로토콜, Leader 기반으로 Raft와 유사 | Apache ZooKeeper |

## 3. 분산 락 (Distributed Lock)

### 왜 분산 락이 필요한가

단일 서버에서는 프로그래밍 언어의 Lock(예: Java의 `synchronized`, Python의 `threading.Lock`)으로 동시 접근을 제어할 수 있다. 그러나 **여러 서버에서 동시에 같은 리소스에 접근**하는 분산 환경에서는 단일 서버 Lock이 동작하지 않는다. 서버 A의 Lock은 서버 B에서 보이지 않기 때문이다.

**필요한 상황**:
- **재고 동시 차감**: 재고 100개인 상품에 서버 3대에서 동시에 주문이 들어왔을 때, 락 없이 각 서버가 `재고 100 → 99로 감소`를 동시에 수행하면 실제로는 3건이 처리되었는데 재고는 1만 줄어든다
- **배치 작업 단일 실행**: 정산 배치 작업이 서버 3대에서 동시에 실행되면 이중 정산이 발생. 한 서버만 실행하도록 보장해야 한다

### Redis 기반 분산 락 (Redlock)

**Redis**는 인메모리(In-Memory) 데이터 저장소로, 초당 수십만 건의 명령을 처리할 수 있어 분산 락에 적합하다.

```
기본 방식 (단일 Redis):
SETNX lock_key unique_value EX 30
# SETNX: SET if Not eXists — 키가 존재하지 않을 때만 값을 설정하는 원자적 명령
# EX 30: TTL(Time To Live) 30초 — 30초 후 자동 삭제 (락 보유자가 장애로 해제 못 할 경우 대비)
# unique_value: 락을 건 프로세스를 식별하는 고유값 (UUID). 다른 프로세스가 실수로 락을 해제하는 것을 방지

# 작업 수행...

# 락 해제 (Lua Script 사용)
EVAL "if redis.call('GET', KEYS[1]) == ARGV[1] then
        return redis.call('DEL', KEYS[1])
      else
        return 0
      end" 1 lock_key unique_value
```

**Lua Script를 사용하는 이유**: 락 해제 시 "값을 확인(GET) → 삭제(DEL)"를 두 개의 명령으로 나누면, GET과 DEL 사이에 다른 프로세스의 명령이 끼어들 수 있다. **Lua**는 Redis에 내장된 경량 스크립팅 언어로, Lua Script로 작성된 여러 Redis 명령은 서버 내부에서 **원자적(Atomic, 중간에 끼어들 수 없는)**으로 실행된다. 이를 통해 "GET으로 값 확인 → 내 값이 맞으면 DEL"을 안전하게 하나의 연산으로 처리한다.

```
Redlock (다중 Redis 인스턴스):

문제점: 단일 Redis 서버가 장애를 겪으면 락이 사라지거나, Redis가 복구되면서 
       이전 락 정보가 유실될 수 있다.

해결책 — Redlock 알고리즘 (Redis 창시자 Salvatore Sanfilippo 제안):
1. 5개 독립 Redis 인스턴스에 동시에 락 요청 (서로 복제 관계가 아닌 독립 서버)
2. 3개 이상(과반수)에서 성공하고, 전체 소요 시간이 TTL보다 짧으면 → 락 획득 성공
3. 실패 시 모든 인스턴스에서 락 해제 (부분 획득 상태를 깨끗이 정리)
```

### 분산 락 구현 비교

| 방식 | 성능 | 안전성 | 복잡도 | 적합한 상황 |
|------|------|--------|--------|-------------|
| Redis SETNX | 높음 (수만 TPS) | 보통 (TTL 만료에 의한 안전성 구멍 주의) | 낮음 | 짧은 작업의 동시성 제어 (재고 차감, 좌석 예약) |
| Redlock | 높음 | 높음 (단, 논란 존재) | 중간 | Redis 단일 장애 방지가 필요할 때 |
| ZooKeeper | 보통 (수천 TPS) | 매우 높음 (Raft/ZAB 합의 기반) | 높음 | Leader 선출, 분산 설정 등 강한 보장 필요 시 |
| DB Lock | 낮음 (수백 TPS) | 높음 | 낮음 | 별도 인프라 없이 기존 DB만으로 구현할 때 |

> **안전성 논란**: Martin Kleppmann은 "How to do distributed locking" (2016)에서 Redlock의 안전성 문제를 지적했다. Java의 GC Pause(가비지 컬렉션 중 프로세스가 멈추는 현상)나 서버 시계 오차(clock drift)로 인해 TTL이 의도보다 빨리 만료될 수 있고, 이때 두 프로세스가 동시에 락을 보유하는 상황이 발생할 수 있다. 정확한 분산 락이 반드시 필요하면 ZooKeeper/etcd 기반이 더 안전하다.

## 4. 멱등성 (Idempotency)

### 왜 멱등성이 필요한가

**멱등성(Idempotency)**이란 동일한 요청을 여러 번 수행해도 **결과가 동일**한 성질이다. 수학에서 `abs(abs(-5)) = abs(-5) = 5`인 것처럼, 같은 연산을 반복해도 결과가 변하지 않는다.

분산 시스템에서 멱등성이 필수인 이유는 네트워크 불안정성 때문이다:

1. 클라이언트가 결제 요청 전송 → 서버가 결제 처리 완료
2. 그러나 응답이 네트워크 타임아웃으로 클라이언트에 도달하지 않음
3. 클라이언트는 결제 성공 여부를 모르므로 **동일 요청을 재시도**
4. 멱등성이 없으면 → **이중 결제 발생**

### 구현 패턴

```
요청: POST /payments
Header: Idempotency-Key: uuid-abc-123  ← 클라이언트가 요청마다 고유한 키를 생성하여 포함

서버 처리:
1. Redis에서 SETNX idempotency:{uuid-abc-123} 실행
   → 성공(키가 없었음): 신규 요청으로 판단 → 결제 처리 → 결과를 Redis에 저장
   → 실패(키가 이미 존재): 중복 요청으로 판단 → Redis에 저장된 이전 결과를 그대로 반환
2. TTL 설정 (24h)으로 키 자동 정리 (영원히 저장하면 메모리 부족)
```

| HTTP 메서드 | 멱등성 | 왜 그런가 |
|-------------|--------|-----------|
| GET | O | 조회는 서버 상태를 변경하지 않음 |
| PUT | O | "ID 1번 사용자의 이름을 김철수로 설정" — 몇 번 실행해도 결과 동일 |
| DELETE | O | 이미 삭제된 리소스를 다시 삭제해도 "삭제된 상태"로 동일 |
| POST | X | "주문 생성" — 반복 실행 시 주문이 중복 생성됨 → Idempotency Key 필요 |
| PATCH | X | "잔액에 +100원" 같은 상대적 변경 — 반복 실행 시 계속 100원씩 추가됨 |

### 분산 환경에서의 중요성

- **네트워크 타임아웃**: 응답 못 받으면 재시도 → 이중 처리 방지
- **메시지 큐**: at-least-once 전달(최소 1번 전달하되 중복 가능) → Consumer 측의 멱등성 처리 필수
- **결제 시스템**: Idempotency Key로 이중 결제 원천 차단. Stripe, Toss Payments 등 주요 PG(Payment Gateway)사가 Idempotency Key를 표준 지원한다.

## 5. 최종 일관성 (Eventual Consistency)

### 왜 최종 일관성이 필요한가

**강한 일관성(Strong Consistency)**은 쓰기 직후 모든 노드에서 최신 데이터를 읽을 수 있지만, 모든 노드의 동기화를 기다려야 하므로 응답 지연이 크다. 리전 간 동기 복제의 경우, 서울↔버지니아 왕복 ~180ms가 매 쓰기마다 추가된다.

반면 **최종 일관성(Eventual Consistency)**은 쓰기 직후에는 노드마다 다른 데이터를 반환할 수 있지만, 일정 시간이 지나면 모든 노드가 동일한 최신 상태에 수렴하는 모델이다. DynamoDB의 최종 일관성 읽기는 보통 수백 밀리초 이내에 수렴한다 (출처: AWS DynamoDB Developer Guide, "Read Consistency").

```
Strong Consistency:  Write → 모든 노드 동기화 완료를 기다림 → Read 허용 (지연 높음)
Eventual Consistency: Write → 즉시 응답 → 백그라운드에서 비동기 동기화 → 결국 모든 노드 일관 (지연 낮음)
```

| 일관성 수준 | 동작 방식 | 사용 사례 |
|-------------|-----------|-----------|
| Strong | 쓰기가 모든 복제본에 반영된 후에만 읽기 허용 | 은행 잔액, 재고 수량 (잘못된 값이 보이면 안 되는 경우) |
| Eventual | 쓰기 후 일정 시간이 지나면 모든 복제본이 동일해짐 | 소셜 피드, 좋아요 수 (잠시 다른 값이 보여도 문제 없는 경우) |
| Causal | 인과 관계가 있는 이벤트의 순서만 보장 | 댓글-답글 순서 (답글이 원 댓글보다 먼저 보이면 안 됨) |
| Read-your-writes | 자신이 쓴 데이터는 즉시 읽을 수 있음, 다른 사용자는 지연 가능 | 프로필 수정 (내가 수정한 닉네임이 나에게는 즉시 보임) |

## 6. 클라우드별 분산 시스템 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 분산 락 | ElastiCache (Redis) | Memorystore (Redis) | Azure Cache for Redis |
| CP 저장소 | 없음 (직접 etcd 운영) | Cloud Spanner (CP + 고가용, TrueTime 기반 글로벌 일관성) | Cosmos DB (Strong Consistency 모드) |
| AP 저장소 | DynamoDB (Eventual) | Bigtable, Firestore | Cosmos DB (Eventual 모드) |
| 메시지 큐 | SQS, Kinesis | Pub/Sub | Service Bus, Event Hubs |

### 주의사항

- Redis 분산 락의 TTL은 작업 최대 소요 시간의 2~3배로 설정. 예: 재고 차감이 최대 5초 소요되면 TTL은 10~15초. 너무 짧으면 작업 중 락이 만료되어 다른 프로세스가 동시에 진입하고, 너무 길면 장애 시 락이 풀리기까지 대기 시간이 길어진다.
- Redlock 알고리즘은 Martin Kleppmann에 의해 안전성 논란이 있으며, 정확한 분산 락이 필요하면 ZooKeeper/etcd 기반이 더 안전
- 멱등성 키의 TTL은 비즈니스 요구사항에 따라 결정: 결제 24~48시간 (은행 정산 주기 고려), 일반 API 1~6시간

---

## 참고문헌 (References)

- [CAP Theorem - Martin Fowler](https://martinfowler.com/articles/patterns-of-distributed-systems/)
- [How to do distributed locking - Martin Kleppmann](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html)
- [The Raft Consensus Algorithm](https://raft.github.io/)
- [In Search of an Understandable Consensus Algorithm - Diego Ongaro, John Ousterhout (USENIX ATC 2014)](https://raft.github.io/raft.pdf)
- [Amazon DynamoDB - Consistency Models](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html)
- [Cloud Spanner - TrueTime and External Consistency](https://cloud.google.com/spanner/docs/true-time-external-consistency)
- [Consistency Tradeoffs in Modern Distributed Database System Design - Daniel Abadi (2012)](https://dl.acm.org/doi/10.1109/MC.2012.33)
