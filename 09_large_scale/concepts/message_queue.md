# 메시지 큐 패턴 (Message Queue Patterns)

## 등장 배경

초기 분산 시스템에서는 서비스 간 통신이 모두 동기 HTTP 호출이었다. 서비스 A가 서비스 B를 호출하고, B가 C를 호출하는 체인 구조에서는 **하나의 서비스가 느려지거나 장애가 나면 호출 체인 전체가 실패**했다. 또한 트래픽이 급증하면 뒷단 서비스가 감당할 수 없는 요청을 한꺼번에 받아 과부하로 다운되었다.

이 문제를 해결하기 위해 **서비스 간에 중간 버퍼를 두고 비동기로 통신하는 메시지 큐(Message Queue)** 개념이 등장했다. 생산자(Producer, 메시지를 보내는 서비스)는 큐에 메시지를 넣고 즉시 다음 작업을 계속한다. 소비자(Consumer, 메시지를 받아 처리하는 서비스)는 자신의 처리 속도에 맞춰 큐에서 메시지를 꺼내 처리한다.

```
동기 호출의 문제:
  [A] → [B] → [C] → 응답
  B가 3초 걸리면 A도 3초 대기. C가 장애 나면 A까지 실패.

메시지 큐를 사용한 비동기 처리:
  [A] → [MQ] → 즉시 응답 (A는 B, C의 상태를 몰라도 됨)
          ↓
     [B], [C]가 각자 속도에 맞춰 독립 처리
```

---

## 1. 메시지 큐의 핵심 가치 (Why)

1. **서비스 결합도 감소**: 생산자와 소비자가 서로의 존재를 직접 알 필요가 없다. 큐 주소만 알면 된다.
2. **트래픽 버퍼링**: 초당 10,000건의 요청이 밀려와도, 소비자가 초당 1,000건만 처리할 수 있다면 나머지 9,000건은 큐에 대기한다. 소비자가 과부하로 다운되는 것을 방지한다.
3. **장애 격리**: 소비자가 일시적으로 장애 상태여도 메시지는 큐에 보존되어 있으므로, 소비자가 복구되면 밀린 메시지를 처리할 수 있다.

---

## 2. 주요 메시지 큐 비교 (What)

| 구분 | Apache Kafka | AWS SQS | RabbitMQ |
|------|-------------|---------|----------|
| **유형** | 분산 이벤트 스트리밍 플랫폼. 메시지를 디스크에 순차 기록(append-only log)하여 장기간 보존한다 | AWS 완전 관리형 큐 서비스. 인프라 운영이 불필요하다 | AMQP(Advanced Message Queuing Protocol) 기반 메시지 브로커. 복잡한 라우팅 규칙을 지원한다 |
| **처리량** | 초당 수백만 건 (LinkedIn 기준, 일 7조 메시지 처리 - 2023 Engineering Blog) | 거의 무제한 (AWS가 자동으로 확장) | 초당 수만 건 |
| **메시지 보존** | 설정 기간 동안 보존 (기본 7일). 소비 후에도 삭제되지 않음 | 소비자가 처리 후 명시적으로 삭제 (최대 14일 보존) | Consumer가 ACK(처리 완료 신호)를 보내면 삭제 |
| **순서 보장** | 파티션(Partition, 토픽 내 데이터를 분산 저장하는 단위) 내에서만 보장 | FIFO 큐(선입선출 큐)에서만 보장 | 큐 단위 FIFO |
| **컨슈머 모델** | Pull 방식. Consumer Group(같은 역할의 소비자 그룹)으로 병렬 처리 | Pull 방식 | Push/Pull 모두 지원 |
| **라우팅** | 토픽(Topic, 메시지 카테고리) + 파티션 | 큐 단위 | Exchange(라우팅 규칙 엔진) 기반 복잡 라우팅 |
| **운영 부담** | 높음 (브로커, ZooKeeper/KRaft 관리 필요) | 없음 (서버리스) | 중간 |
| **재처리** | 오프셋(offset, 파티션 내 메시지 위치 번호) 되감기로 과거 메시지 재소비 가능 | 미지원 (DLQ로 실패 메시지 격리) | 미지원 (DLQ로 격리) |

---

## 3. 핵심 패턴 (How)

### 순서 보장 (Ordering)

Kafka에서 순서를 보장하려면 **파티션 키(Partition Key)**를 지정해야 한다. 파티션 키란 메시지를 어느 파티션에 배치할지 결정하는 기준값이다. Kafka는 이 키의 해시값으로 파티션을 결정하므로, 같은 키를 가진 메시지는 항상 같은 파티션에 들어간다.

```
파티션 키 = user_id 로 설정하면:

  user_id = 123 → hash(123) % 3 = 1 → Partition 1
  user_id = 456 → hash(456) % 3 = 2 → Partition 2

  → user_id=123의 이벤트는 항상 Partition 1에 순서대로 기록됨
  → 하나의 파티션은 하나의 Consumer만 읽으므로, 처리 순서도 보장됨
```

### Dead Letter Queue (DLQ)

DLQ는 **정상적으로 처리할 수 없는 메시지를 격리하는 별도의 큐**이다.

메시지가 DLQ로 보내지는 이유는 다양하다:
- **메시지 형식 오류**: JSON 파싱 실패, 필수 필드 누락 등으로 아무리 재시도해도 처리 불가능한 경우
- **비즈니스 로직 예외**: 이미 삭제된 사용자에 대한 이벤트, 잘못된 금액 등 데이터 자체의 문제
- **외부 의존성 장기 장애**: 외부 API가 장시간 복구되지 않아 재시도 횟수를 초과한 경우
- **버전 불일치**: 생산자가 새 형식으로 메시지를 보냈는데 소비자가 아직 구 형식만 처리하는 경우

DLQ가 필요한 핵심 이유는, 처리 불가능한 메시지가 원래 큐에 남아 있으면 **그 메시지 뒤에 있는 정상 메시지들까지 처리가 막히기 때문**이다 (Head-of-Line Blocking).

```
[메시지] → [Consumer 처리 시도] → 실패 → 재시도 (1회, 2회, 3회)
                                              ↓ 3회 모두 실패
                                       [DLQ에 격리]
                                              ↓
                                    [모니터링 알림 → 원인 분석 → 수동/자동 재처리]
```

- DLQ 메시지 수를 CloudWatch/Prometheus 등으로 모니터링하여 이상을 즉시 감지한다
- 원인을 수정한 뒤 DLQ의 메시지를 원래 큐에 다시 넣어 재처리한다

### 재처리 (Retry) 전략

| 전략 | 설명 | 적합 상황 |
|------|------|----------|
| **즉시 재시도** | 실패 즉시 같은 요청을 다시 시도 | 일시적 네트워크 타임아웃 |
| **Exponential Backoff** | 재시도 간격을 지수적으로 증가시킨다: 1초→2초→4초→8초 | 외부 서비스가 과부하 상태일 때 점진적으로 부하를 줄이기 위해 |
| **지수 백오프 + Jitter** | 위 방식에 랜덤 지연(예: 0~1초)을 추가한다 | 여러 Consumer가 동시에 재시도하면 동일 시점에 요청이 몰린다(Thundering Herd). Jitter(무작위 지연)로 요청 시점을 분산시킨다 |

---

## 4. 메시지 전달 보장 수준

메시지 시스템이 메시지를 몇 번 전달하는지에 따라 세 가지 수준으로 나뉜다.

| 수준 | 설명 | 구현 방식 |
|------|------|----------|
| **At-Most-Once** | 최대 1회 전달. 메시지가 유실될 수 있다 | Consumer가 메시지를 받는 즉시 자동 ACK. 처리 중 장애 나면 메시지 손실 |
| **At-Least-Once** | 최소 1회 전달. 메시지가 중복 전달될 수 있다 | Consumer가 처리 완료 후 수동 ACK. ACK 전에 장애 나면 같은 메시지가 다시 전달됨 |
| **Exactly-Once** | 정확히 1회 전달. 유실도 중복도 없다 | 멱등성(Idempotency) + 트랜잭션으로 구현 (Kafka EOS) |

### 멱등성(Idempotency) 확보 방법

**멱등성**이란 같은 연산을 여러 번 수행해도 결과가 한 번 수행한 것과 동일한 성질이다. 예를 들어 "잔액을 1000원으로 설정"은 멱등적이지만, "잔액에 1000원 추가"는 멱등적이지 않다. 메시지 큐에서 At-Least-Once 전달 시 동일 메시지가 2번 이상 올 수 있으므로, 소비자 측에서 멱등성을 확보해야 중복 처리를 방지할 수 있다.

```
1. Idempotency Key: 각 메시지에 고유 ID를 부여한다
2. DB Upsert: INSERT ON CONFLICT DO NOTHING (이미 존재하면 무시)
3. 처리 이력 테이블: 처리 완료된 메시지 ID를 기록하고, 같은 ID가 오면 스킵
```

---

## 5. Kafka 아키텍처 심화

Kafka 클러스터는 여러 대의 브로커(Broker, Kafka 서버 인스턴스)로 구성된다. 각 토픽은 여러 파티션으로 나뉘고, 각 파티션은 하나의 리더(Leader)와 여러 팔로워(Follower) 복제본을 가진다.

```
┌──────────────────────────────────────┐
│          Kafka Cluster               │
│  ┌─────────┐ ┌─────────┐ ┌────────┐ │
│  │Broker 1 │ │Broker 2 │ │Broker 3│ │
│  │ P0(L)   │ │ P1(L)   │ │ P2(L)  │ │
│  │ P1(F)   │ │ P2(F)   │ │ P0(F)  │ │
│  └─────────┘ └─────────┘ └────────┘ │
│  L=Leader(읽기/쓰기 담당)            │
│  F=Follower(Leader 데이터를 복제)    │
└──────────────────────────────────────┘
```

### 핵심 설정

| 설정 | 권장값 | 설명 |
|------|--------|------|
| `replication.factor` | 3 | 각 파티션을 3개 브로커에 복제하여 1~2대 장애에도 데이터를 보존 |
| `min.insync.replicas` | 2 | 쓰기 시 최소 2개 복제본에 기록이 완료되어야 성공으로 처리. 이 값이 1이면 Leader만 기록해도 성공이므로 Leader 장애 시 데이터 유실 위험이 있다 |
| `acks` | all | 모든 **ISR(In-Sync Replicas, 리더와 데이터가 동기화된 팔로워 집합)**에 기록이 완료된 후에 생산자에게 응답한다. ISR에 포함되려면 팔로워가 `replica.lag.time.max.ms`(기본 30초) 이내에 리더의 데이터를 따라잡아야 한다 |
| `retention.ms` | 604800000 (7일) | 메시지를 7일간 보존 후 자동 삭제. 비즈니스 요구에 따라 조정 |

---

## 6. 선택 가이드

| 요구사항 | 추천 |
|----------|------|
| 대용량 이벤트 스트리밍, 로그 수집 | Kafka |
| 서버리스, 간단한 비동기 처리 | SQS |
| 복잡한 라우팅, 우선순위 큐 | RabbitMQ |
| AWS 네이티브 + Kafka 호환 | Amazon MSK |
| 이벤트 소싱, CQRS | Kafka + Schema Registry |

---

## 실무 팁

- Kafka 파티션 수는 나중에 늘릴 수 있지만 줄일 수 없다. 초기에 너무 적게 설정하면 소비자 병렬성이 제한되므로, 예상 최대 Consumer 수의 2~3배로 시작하라.
- SQS FIFO 큐는 초당 300건(배치 시 3,000건) 제한이 있다 (출처: [AWS SQS FIFO Quotas](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/quotas-messages.html)). 높은 처리량이 필요하면 Message Group ID로 병렬 처리하라.
- Consumer 처리 시간이 Visibility Timeout(SQS에서 메시지를 다른 Consumer에게 보이지 않게 하는 시간)보다 길면 메시지가 중복 처리된다. 반드시 멱등성을 확보하라.

### 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 관리형 Kafka | Amazon MSK | - | Azure Event Hubs (Kafka 호환) |
| 메시지 큐 | SQS | Cloud Pub/Sub | Azure Service Bus |
| 이벤트 스트리밍 | Kinesis Data Streams | Cloud Pub/Sub | Azure Event Hubs |

---

## 참고문헌

- [Apache Kafka Documentation](https://kafka.apache.org/documentation/)
- [AWS SQS Developer Guide](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/welcome.html)
- [Amazon MSK Best Practices](https://docs.aws.amazon.com/msk/latest/developerguide/bestpractices.html)
- [Martin Fowler - Event-Driven Architecture](https://martinfowler.com/articles/201701-event-driven.html)
- [LinkedIn Engineering - Kafka at Scale (2023)](https://engineering.linkedin.com/blog/2023/kafka-at-linkedin)
