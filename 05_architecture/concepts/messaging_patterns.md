# 메시징 패턴과 비동기 통신

## 등장 배경

MSA 환경에서 서비스 간 통신을 **동기 방식(REST/gRPC)**으로만 처리하면 다음과 같은 문제가 발생한다:

- **강한 결합**: 주문 서비스가 결제 서비스를 직접 호출하면, 결제 서비스가 다운되었을 때 주문 서비스도 함께 멈춘다
- **장애 전파(Cascading Failure)**: 하나의 서비스 지연이 호출 체인 전체를 느리게 만든다. 서비스 A → B → C 순서로 호출할 때, C의 응답이 5초 지연되면 A의 응답도 5초 이상 지연된다
- **확장 비효율**: 주문은 초당 1,000건이지만 알림 발송은 초당 100건 처리 가능한 경우, 동기 호출이면 알림이 병목이 되어 주문 전체가 초당 100건으로 제한된다

이를 해결하기 위해 서비스 간에 **메시지 브로커(Message Broker)**를 두고, 비동기로 메시지를 주고받는 **메시징 패턴**이 등장했다. 메시지 브로커란 메시지를 임시 저장하고 전달하는 중간 서버로, 생산자(Producer)와 소비자(Consumer)를 분리하여 서로의 가용 상태에 의존하지 않게 만든다.

---

## 1. 메시지 큐 (Message Queue)

### 왜 메시지 큐가 필요한가

메시지 큐는 가장 기본적인 비동기 통신 패턴이다. 생산자가 메시지를 큐에 넣고, 소비자가 자신의 처리 속도에 맞게 큐에서 꺼내 처리한다. 이를 통해 생산자와 소비자의 처리 속도 차이를 큐가 버퍼 역할을 하여 흡수한다.

### 기본 구조

```
Producer → [Queue] → Consumer
           FIFO (First In, First Out)

- Point-to-Point: 하나의 메시지를 하나의 Consumer만 처리 (경쟁 소비)
- 순서 보장: FIFO 큐 사용 시 메시지 입력 순서대로 처리 가능
- 재시도: 처리 실패 시 큐에 재입력 또는 DLQ(Dead Letter Queue, 처리 실패 메시지 보관 큐)로 이동
```

### 주요 메시지 브로커 비교

| 브로커 | 모델 | 순서 보장 | 처리량 | 적합 용도 |
|--------|------|-----------|--------|-----------|
| **Kafka** | 로그 기반 스트리밍. 메시지를 디스크에 순서대로 기록하고, Consumer가 오프셋(offset, 읽기 위치)을 관리 | 파티션 내 보장 | 매우 높음 (단일 파티션 ~10MB/s, 클러스터 전체 수 GB/s) | 이벤트 스트리밍, 로그 수집 |
| **RabbitMQ** | 전통적 메시지 큐. 메시지를 Consumer에게 Push하고, ACK 수신 후 삭제 | 큐 단위 보장 | 보통 (수만 msg/s) | 작업 큐, RPC 패턴 |
| **SQS** | AWS 관리형 큐. 인프라 관리 불필요 | FIFO 큐만 보장 (Standard 큐는 미보장) | 높음 | 서버리스 연동, 간단한 큐잉 |
| **NATS** | 경량 메시징. 바이너리 크기 ~10MB, 설정 최소화 | 제한적 | 매우 높음 (수백만 msg/s) | 초저지연 서비스 간 통신 |

## 2. Pub/Sub 패턴

### 왜 Pub/Sub이 필요한가

메시지 큐는 1:1 통신(하나의 Producer → 하나의 Consumer)에 적합하다. 하지만 "주문이 생성되면 결제 서비스, 알림 서비스, 분석 서비스가 모두 알아야 한다"처럼 **1:N 메시지 배포**가 필요한 경우가 많다. 이때 사용하는 것이 **Pub/Sub(Publish/Subscribe)** 패턴이다.

```
Publisher → [Topic/Channel] → Subscriber A (결제 서비스)
                            → Subscriber B (알림 서비스)
                            → Subscriber C (분석 서비스)

- 1:N 메시지 배포 (Fan-out)
- Publisher는 Subscriber가 누구인지 모름 (느슨한 결합)
- 새 Subscriber 추가 시 Publisher 코드 변경 불필요
```

### Pub/Sub 구현 예시

| 서비스 | 방식 | 특징 |
|--------|------|------|
| AWS SNS+SQS | SNS Topic으로 발행 → SQS 큐가 구독 | Fan-out + 메시지 내구성(SQS에 영속 저장) |
| Kafka | Topic에 발행 + Consumer Group으로 구독 | 스트리밍 + 메시지 영속성 (디스크 저장, 보존 기간 설정 가능) |
| Redis Pub/Sub | 인메모리 채널 기반 | 초저지연이지만 메시지 영속성 없음 (구독자가 없으면 메시지 유실) |
| Google Pub/Sub | 관리형 글로벌 메시징 | 글로벌 토픽, 최소 1회 전달 보장 |

## 3. 이벤트 소싱 (Event Sourcing)

### 왜 이벤트 소싱이 필요한가

**이벤트 소싱(Event Sourcing)**은 데이터의 현재 상태를 직접 저장하는 대신, **상태를 변경한 모든 이벤트를 순서대로 저장**하는 패턴이다.

전통적인 CRUD 방식에서는 데이터를 UPDATE하면 이전 값이 사라진다. 예를 들어 잔액을 1,000원에서 800원으로 UPDATE하면, 왜 200원이 줄었는지(출금? 수수료? 오류?)를 알 수 없다. 이벤트 소싱은 모든 변경을 이벤트로 기록하기 때문에 **완전한 이력 추적**이 가능하다.

### 전통 방식 vs 이벤트 소싱

```
전통 방식: 현재 상태만 저장 (UPDATE로 덮어쓰기)
┌──────────────────┐
│ Account: A001    │
│ Balance: 800     │  ← 최종 상태만 알 수 있음. 왜 800인지 알 수 없음
└──────────────────┘

이벤트 소싱: 모든 상태 변화를 이벤트로 저장 (INSERT만, UPDATE/DELETE 없음)
┌─────────────────────────────────────┐
│ 1. AccountCreated(A001, 초기잔액 1000)│  ← 계좌 생성
│ 2. MoneyWithdrawn(A001, 300)        │  ← ATM 출금
│ 3. MoneyDeposited(A001, 100)        │  ← 이체 입금
│ → 현재 잔액: 1000 - 300 + 100 = 800│  ← 이벤트 재생으로 계산
└─────────────────────────────────────┘
```

이벤트를 처음부터 순서대로 재생(Replay)하면 어떤 시점의 상태든 복원할 수 있다. 이벤트 2번까지만 재생하면 2번 시점의 잔액(700원)을 알 수 있다.

| 장점 | 단점 |
|------|------|
| 완전한 감사 추적 (모든 변경 이력 보존) | 이벤트 스토어 크기가 계속 증가 (스냅샷으로 완화) |
| 시점 복원 가능 (이벤트 재생) | 현재 상태 조회가 비효율적 → Projection(투영) 필요 |
| 디버깅 용이 (버그 발생 시점의 이벤트 확인) | 이벤트 스키마 변경(진화)이 어려움 |
| CQRS와 자연스러운 결합 | 학습 곡선이 높음 |

> **Projection(투영)**이란 이벤트 스트림을 읽어서 조회에 최적화된 형태(Read Model)로 변환하는 과정이다. 예를 들어 계좌 이벤트들을 순회하면서 현재 잔액을 계산하여 별도의 조회용 테이블에 저장하는 것이다.

## 4. Saga 패턴

### 왜 Saga 패턴이 필요한가

MSA에서는 하나의 비즈니스 작업(예: 주문)이 **여러 서비스에 걸쳐** 수행된다. 모놀리식에서는 하나의 DB 트랜잭션으로 `주문 생성 + 재고 차감 + 결제 처리`를 한 번에 묶을 수 있었지만, MSA에서는 각 서비스가 독립 DB를 사용하므로 분산 트랜잭션이 필요하다.

**Saga 패턴**은 여러 서비스에 걸친 작업을 **로컬 트랜잭션의 연쇄**로 분해하고, 중간에 실패하면 **보상 트랜잭션(Compensating Transaction)**을 역순으로 실행하여 일관성을 복구하는 패턴이다.

### Choreography (이벤트 기반)

각 서비스가 이벤트를 발행하고, 다른 서비스가 해당 이벤트에 자율적으로 반응하는 방식이다.

```
주문생성 ──이벤트──→ 결제처리 ──이벤트──→ 재고차감 ──이벤트──→ 배송시작
                        │                   │
                    실패 시              실패 시
                        ↓                   ↓
                  주문취소(보상)      결제취소(보상) → 주문취소(보상)
```

### Orchestration (중앙 조율)

중앙의 **Orchestrator(조율자)**가 각 서비스에 명령을 보내고, 응답에 따라 다음 단계를 결정하는 방식이다.

```
┌──────────────────┐
│  Saga Orchestrator │
│  (주문 서비스)      │
└────────┬─────────┘
    ①결제요청  ②재고차감  ③배송요청
         ↓          ↓          ↓
    [결제서비스] [재고서비스] [배송서비스]
    
실패 시: Orchestrator가 보상 트랜잭션을 역순으로 실행
```

| 방식 | 장점 | 단점 | 적합한 상황 |
|------|------|------|-------------|
| Choreography | 느슨한 결합, 각 서비스가 자율적 | 서비스 수 증가 시 흐름 추적 어려움 | 3~4개 서비스의 간단한 흐름 |
| Orchestration | 전체 흐름이 한 곳에서 관리, 모니터링 용이 | Orchestrator에 대한 중앙 의존 | 5개 이상 서비스의 복잡한 흐름 |

## 5. 비동기 통신 패턴

### 요청-응답 vs 이벤트 vs 명령

서비스 간 비동기 통신은 메시지의 성격에 따라 세 가지로 분류된다:

```
동기 요청-응답:  Client ──→ Server ──→ Response (대기, 블로킹)
비동기 요청-응답: Client ──→ Queue ──→ Server ──→ Reply Queue ──→ Client (비대기)
이벤트 (알림):   Producer ──→ Topic ──→ Consumers (발생한 사실을 통보, 반응은 Consumer가 결정)
명령 (지시):     Sender ──→ Queue ──→ Handler (특정 작업 수행을 지시)
```

| 패턴 | 결합도 | 신뢰성 | 지연 | 사용 사례 |
|------|--------|--------|------|-----------|
| 동기 REST/gRPC | 높음 (대상 서비스 필요) | 서비스 가용성에 의존 | 낮음 | 실시간 조회 (상품 상세) |
| 비동기 큐 | 낮음 (큐가 중간 매개) | 높음 (큐에 영속 저장) | 보통 | 주문 처리, 결제 요청 |
| Pub/Sub 이벤트 | 매우 낮음 (1:N) | 높음 (브로커에 영속) | 보통 | 알림, 데이터 동기화, 분석 |

### Outbox 패턴

**Outbox 패턴**은 DB 트랜잭션과 메시지 발행의 원자성을 보장하는 패턴이다.

**문제 상황**: 주문 서비스가 DB에 주문을 저장한 후 Kafka에 이벤트를 발행하는 경우, DB 저장은 성공했지만 Kafka 발행이 실패하면 데이터 불일치가 발생한다 (DB에는 주문이 있지만 다른 서비스는 주문 생성을 모름).

```
해결 방법:
1. 비즈니스 데이터 + Outbox 테이블 INSERT → 같은 DB 트랜잭션으로 원자성 보장
2. CDC(Change Data Capture) 또는 Polling이 Outbox 테이블의 변경을 감지
3. 감지된 이벤트를 메시지 브로커(Kafka)로 발행
4. 발행 완료 후 Outbox 레코드 삭제 또는 발행 완료 표시

→ DB 커밋과 이벤트 발행의 일관성 보장
→ Debezium(오픈소스 CDC 도구) + Kafka Connect로 CDC 구현 가능
```

**CDC(Change Data Capture)**란 DB의 변경 사항(INSERT, UPDATE, DELETE)을 실시간으로 감지하여 외부 시스템으로 전달하는 기술이다. DB의 변경 로그(WAL, Write-Ahead Log)를 읽어서 동작한다.

## 6. 메시지 전달 보장 수준

메시지 시스템이 메시지를 얼마나 정확하게 전달하는지에 대한 보장 수준이다.

| 보장 수준 | 의미 | 구현 복잡도 | 사용 사례 |
|-----------|------|-------------|-----------|
| **At-most-once** | 최대 1번 전달. 유실 가능하지만 중복은 없음 | 낮음 (ACK 없이 전송) | 로그 수집, 메트릭 (일부 유실 허용) |
| **At-least-once** | 최소 1번 전달. 중복 가능하지만 유실은 없음 | 중간 (ACK + 재시도) | 대부분의 비즈니스 처리 |
| **Exactly-once** | 정확히 1번 전달. 유실도 중복도 없음 | 높음 (Kafka 트랜잭션 등) | 결제, 정산 등 정확성 필수 |

> 실무에서는 **At-least-once + Consumer 멱등성**이 가장 보편적인 조합이다. Exactly-once는 구현 비용이 높고 처리량이 낮아지므로, Consumer 측에서 멱등성(Idempotency Key 등)을 보장하는 방식이 더 현실적이다.

## 7. 클라우드별 메시징 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 메시지 큐 | SQS | Cloud Tasks | Azure Queue Storage |
| Pub/Sub | SNS + SQS | Pub/Sub | Service Bus Topics |
| 스트리밍 | Kinesis, MSK (관리형 Kafka) | Dataflow, Pub/Sub | Event Hubs (Kafka 호환 API 제공) |
| 이벤트 버스 | EventBridge | Eventarc | Event Grid |
| CDC | DMS (Database Migration Service) | Datastream | Change Feed (Cosmos DB) |

### 실무 팁

- Kafka 파티션 수는 처음에 넉넉하게 설정. 파티션 증가는 가능하나 **감소는 불가**. 초기에 너무 적게 설정하면 Consumer를 늘려도 처리량이 증가하지 않는다 (Consumer 수 > 파티션 수이면 유휴 Consumer 발생)
- Kafka 처리량 벤치마크: 단일 파티션 ~10MB/s, 3-브로커 클러스터에서 파티션 수십 개 구성 시 수백 MB/s~수 GB/s 가능 (출처: Apache Kafka 공식 문서, LinkedIn 벤치마크)
- DLQ(Dead Letter Queue)는 반드시 모니터링 및 알림 설정. DLQ에 메시지가 쌓이는 것은 Consumer가 처리하지 못한 장애를 의미한다. CloudWatch/Prometheus 알림을 설정하여 즉시 대응해야 한다

---

## 참고문헌 (References)

- [Event-Driven Architecture - AWS Architecture](https://aws.amazon.com/event-driven-architecture/)
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/)
- [Cloud Pub/Sub Documentation - Google Cloud](https://cloud.google.com/pubsub/docs/overview)
- [Saga Pattern - Microsoft Azure Architecture](https://learn.microsoft.com/en-us/azure/architecture/reference-architectures/saga/saga)
- [The Outbox Pattern - Debezium](https://debezium.io/blog/2019/02/19/reliable-microservices-data-exchange-with-the-outbox-pattern/)
- [Event Sourcing - Martin Fowler](https://martinfowler.com/eaaDev/EventSourcing.html)
