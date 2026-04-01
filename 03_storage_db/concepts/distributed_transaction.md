# 분산 트랜잭션

## 등장 배경

모놀리식(Monolithic) 아키텍처에서는 모든 비즈니스 로직이 하나의 애플리케이션과 하나의 DB를 공유했다. "주문 생성 + 결제 처리 + 재고 차감"을 하나의 로컬 트랜잭션(`BEGIN → COMMIT`)으로 처리할 수 있었고, ACID가 자동으로 보장되었다.

MSA(Microservices Architecture, 서비스를 독립적인 작은 단위로 분리하는 아키텍처)로 전환하면서 문제가 발생했다. 각 서비스가 독립된 DB를 소유하게 되면서, 하나의 비즈니스 작업이 여러 서비스의 DB에 걸치게 되었다. 로컬 트랜잭션으로는 서비스 간 데이터 일관성을 보장할 수 없다. 이 문제를 해결하기 위해 **분산 트랜잭션(Distributed Transaction)** 패턴들이 발전했다.

---

## 1. 왜 분산 트랜잭션이 필요한가

```
모놀리식: 단일 DB → 로컬 트랜잭션으로 ACID 보장
  BEGIN;
    INSERT INTO orders (...);
    INSERT INTO payments (...);
    UPDATE inventory SET quantity = quantity - 1;
  COMMIT;  ← 전부 성공 또는 전부 실패

MSA: 서비스별 독립 DB
  [주문 서비스] → [주문 DB]
  [결제 서비스] → [결제 DB]
  [재고 서비스] → [재고 DB]

  "주문 생성 + 결제 처리 + 재고 차감"을
  하나의 논리적 트랜잭션으로 처리해야 함
  → 주문 DB에 INSERT 성공, 결제 DB에 INSERT 실패 시?
  → 분산 트랜잭션 패턴 필요
```

## 2. 2PC (Two-Phase Commit)

### 왜 2PC가 등장했는가

분산 환경에서 강한 일관성(ACID)을 보장하는 가장 직관적인 방법이다. 모든 참여자가 "준비 완료"를 확인한 후에만 커밋하므로, 일부만 커밋되는 상태를 방지한다.

### 동작 메커니즘

```
Phase 1: Prepare (투표 단계)
  [Coordinator] ──Prepare──→ [Participant A] → "준비 완료" (데이터를 임시 저장, 락 획득)
                ──Prepare──→ [Participant B] → "준비 완료" (데이터를 임시 저장, 락 획득)

Phase 2: Commit (확정 단계)
  전원 "준비 완료" 시:
  [Coordinator] ──Commit──→ [Participant A] → 커밋 완료 (임시 데이터를 확정, 락 해제)
                ──Commit──→ [Participant B] → 커밋 완료

  하나라도 실패 시:
  [Coordinator] ──Rollback──→ [Participant A] → 롤백 (임시 데이터 삭제, 락 해제)
                ──Rollback──→ [Participant B] → 롤백
```

**Coordinator(코디네이터)**: 분산 트랜잭션의 진행을 관리하는 중앙 노드. Prepare와 Commit/Rollback 명령을 발행한다.

**Participant(참여자)**: 실제 데이터를 저장하는 각 서비스의 DB 노드.

| 장점 | 단점 |
|------|------|
| 강한 일관성 (ACID) 보장 | 코디네이터가 SPOF(Single Point of Failure) -- 코디네이터 장애 시 참여자들이 락을 잡은 채 대기 |
| 구현이 비교적 단순 (XA 표준 프로토콜 존재) | 블로킹 프로토콜 -- Phase 1에서 모든 참여자가 락을 잡고 Phase 2 완료까지 대기 |
| 결과 보장 (전부 커밋 또는 전부 롤백) | 확장성 저하 -- 참여자가 증가할수록 락 대기 시간 증가 |

**MSA에서 2PC를 피하는 이유**: 서비스 간 강한 결합(모든 서비스가 동시에 가용해야 함), 긴 락 유지(타 트랜잭션 차단), 독립 배포/확장 불가(하나의 서비스 변경이 전체에 영향)

## 3. Saga 패턴

### 왜 Saga가 MSA에 적합한가

2PC의 블로킹과 강한 결합 문제를 피하면서 분산 트랜잭션을 처리하는 패턴이다. 각 서비스가 로컬 트랜잭션을 순차적으로 실행하고, 실패 시 **보상 트랜잭션(Compensating Transaction)**으로 이미 완료된 작업을 취소한다. 강한 일관성 대신 **최종 일관성(Eventual Consistency)**을 제공한다.

### 동작 흐름

```
정방향 실행:
  T1(주문 생성) → T2(결제 처리) → T3(재고 차감) → 완료

T3 실패 시 보상 트랜잭션:
  C2(결제 취소) ← C1(주문 취소)
  (T3은 실패했으므로 보상 불필요)
```

### Choreography vs Orchestration

| 구분 | Choreography (안무) | Orchestration (지휘) |
|------|-------------|---------------|
| 조율 방식 | 이벤트 기반 -- 각 서비스가 이벤트를 발행하고, 다음 서비스가 이벤트를 구독하여 자신의 작업 실행 | 중앙 Orchestrator(조율자)가 각 서비스에 작업을 지시하고 결과를 수집 |
| 결합도 | 낮음 -- 서비스 간 직접 호출 없음 | Orchestrator에 의존 -- Orchestrator 장애 시 전체 중단 |
| 복잡도 | 단순 워크플로우(3개 이하 서비스)에 적합 | 복잡한 워크플로우에 적합 |
| 가시성 | 전체 흐름 파악 어려움 (이벤트 체인 추적 필요) | 한 곳에서 전체 흐름 관리/모니터링 가능 |
| 장애 추적 | 어려움 (분산 추적 도구 필요) | 비교적 용이 (Orchestrator 로그 확인) |

### Choreography 예시

```
[주문 서비스]                    [결제 서비스]                   [재고 서비스]
     │                               │                              │
     │──OrderCreated 이벤트 발행─→    │                              │
     │                               │──PaymentCompleted 발행──→    │
     │                               │                              │
     │                               │    ← ReserveFailed 발행──── │
     │                               │                              │
     │   ← PaymentFailed 이벤트 ─────│  (결제 취소 보상 수행)        │
     │                               │                              │
     │  (주문 취소 보상 수행)          │                              │
```

### Orchestration 예시

```
          [Saga Orchestrator]
         /        |          \
     ① 주문     ② 결제     ③ 재고
     생성 요청   처리 요청   차감 요청
        │          │          │
     주문 서비스 결제 서비스 재고 서비스

     ③ 실패 시:
     Orchestrator가 ② 결제 취소 → ① 주문 취소 순서로 보상 트랜잭션 호출
```

## 4. 이벤트 소싱 (Event Sourcing)

### 왜 이벤트 소싱이 필요한가

일반적인 DB는 현재 상태만 저장한다. 계좌 잔액이 700원이라는 사실은 알 수 있지만, 어떤 과정을 거쳐 700원이 되었는지는 알 수 없다. 금융, 결제, 의료 등 **감사 추적(audit trail)**이 필수인 도메인에서는 모든 상태 변경의 이력이 필요하다.

### 동작 메커니즘

```
기존 방식 (현재 상태 저장):
  [Account: balance=700]  ← 현재 값만 저장. 과거 이력 없음

이벤트 소싱 (상태 변경 이벤트 저장):
  Event 1: AccountCreated(balance=1000)    ← 계좌 생성
  Event 2: Withdrawn(amount=200)           ← 출금
  Event 3: Deposited(amount=100)           ← 입금
  Event 4: Withdrawn(amount=200)           ← 출금
  → 리플레이 결과: balance = 1000 - 200 + 100 - 200 = 700

  이벤트는 불변(immutable) -- 한번 저장된 이벤트는 수정/삭제하지 않는다
  현재 상태는 이벤트를 처음부터 순서대로 재생(replay)하여 구성한다
```

| 장점 | 단점 |
|------|------|
| 완전한 감사 추적 -- 무엇이 언제 왜 변경되었는지 기록 | 이벤트 스토어 용량 증가 -- 모든 변경이 누적 |
| 시간 여행 -- 특정 시점의 상태를 이벤트 리플레이로 복원 | 이벤트 스키마 진화 관리 복잡 -- v1 이벤트와 v2 이벤트 호환 |
| 새로운 프로젝션(뷰)을 이벤트 리플레이로 언제든 추가 가능 | 최종 일관성 허용 필요 -- 이벤트 처리에 시간차 발생 |
| 디버깅 용이 -- 문제 발생 시 이벤트 시퀀스 분석 | 학습 곡선 높음 -- 기존 CRUD 사고방식과 다른 패러다임 |

## 5. CQRS (Command Query Responsibility Segregation)

### 왜 읽기와 쓰기를 분리하는가

대부분의 서비스에서 읽기와 쓰기의 패턴과 빈도가 다르다. 예를 들어, 전자상거래에서 상품 조회(읽기)는 주문(쓰기)보다 100배 이상 많다. 읽기에 최적화된 데이터 구조(비정규화, 인덱스)와 쓰기에 최적화된 데이터 구조(정규화, ACID)는 서로 다르다. CQRS는 이 둘을 분리하여 각각 독립적으로 최적화하고 확장하는 패턴이다.

```
[Command Side]                    [Query Side]
  │                                    │
  ▼                                    ▼
[Command Handler]              [Query Handler]
  │                                    │
  ▼                                    ▼
[Write DB]  ──이벤트/CDC──→   [Read DB / Search]
(정규화, ACID)                 (비정규화, 읽기 최적화)

데이터 흐름:
1. 쓰기 요청 → Command Handler → Write DB에 저장 (정규화된 테이블)
2. Write DB 변경 → 이벤트 발행 또는 CDC(Change Data Capture)로 캡처
3. 변경 이벤트 → Read DB에 비정규화된 형태로 반영
4. 읽기 요청 → Query Handler → Read DB에서 JOIN 없이 빠르게 조회
```

| 적합한 경우 | 부적합한 경우 |
|------------|-------------|
| 읽기/쓰기 비율 차이가 큰 서비스 (읽기 >> 쓰기) | 단순 CRUD 애플리케이션 (과도한 복잡성) |
| 읽기 모델이 쓰기 모델과 구조적으로 다른 경우 | 강한 일관성이 필수인 경우 (Write→Read 동기화 지연) |
| 읽기/쓰기를 독립적으로 확장해야 하는 경우 | 팀 규모가 작고 복잡도를 감당할 수 없는 경우 |

## 6. Outbox 패턴

### 왜 Outbox 패턴이 필요한가

MSA에서 서비스는 "DB에 데이터 저장"과 "이벤트 발행(Kafka 등)"을 모두 수행해야 한다. 그런데 이 두 작업은 서로 다른 시스템(DB와 메시지 브로커)에 대한 것이므로, 하나의 트랜잭션으로 묶을 수 없다. DB 저장이 성공하고 이벤트 발행이 실패하면 데이터 불일치가 발생한다.

### 해결 메커니즘

```
문제:
  [서비스] → DB 저장 (성공) → 이벤트 발행 (실패!) → 데이터 불일치

해결: Outbox 테이블 활용
  [서비스] → 로컬 트랜잭션으로 동시에:
              ├── 비즈니스 테이블에 데이터 저장  (예: orders 테이블에 INSERT)
              └── Outbox 테이블에 이벤트 저장    (예: outbox 테이블에 INSERT)
              (같은 DB의 같은 트랜잭션이므로 원자성 보장)

  [이벤트 릴레이] → Outbox 테이블 폴링 또는 CDC(DB 트랜잭션 로그 캡처)
                  → 메시지 브로커(Kafka)로 이벤트 발행
                  → 발행 완료 후 Outbox 레코드 삭제 또는 '발행 완료' 마킹
```

### CDC 기반 Outbox (Debezium)

**CDC(Change Data Capture)**: DB의 트랜잭션 로그(MySQL의 binlog, PostgreSQL의 WAL)를 실시간으로 읽어 변경사항을 캡처하는 기술이다. Outbox 테이블을 폴링하는 것보다 지연이 적고 DB 부하가 낮다.

**Debezium**: 오픈소스 CDC 플랫폼으로, DB 트랜잭션 로그를 Kafka 토픽으로 스트리밍한다.

```
[비즈니스 DB]
  ├── orders 테이블
  └── outbox 테이블
        │
        ▼ (CDC: 트랜잭션 로그에서 outbox INSERT를 캡처)
  [Debezium Connector]
        │
        ▼
  [Kafka Topic]  (예: order-events 토픽)
        │
        ▼
  [소비자 서비스들]  (결제, 재고, 알림 서비스)
```

## 7. 패턴 선택 가이드

| 상황 | 추천 패턴 | 이유 |
|------|----------|------|
| 서비스 간 강한 일관성 필수 (드문 경우) | 2PC | ACID 보장, 단 블로킹/결합도 높음 |
| MSA 서비스 간 비즈니스 트랜잭션 | Saga (Orchestration) | 복잡한 흐름 관리, 보상 트랜잭션 가시성 |
| 단순한 이벤트 체인 (3개 이하 서비스) | Saga (Choreography) | 느슨한 결합, 구현 단순 |
| DB 저장 + 이벤트 발행 원자성 | Outbox 패턴 | 로컬 트랜잭션으로 원자성 보장 |
| 감사 추적, 시간 여행이 필요한 도메인 | Event Sourcing | 완전한 변경 이력 보존 |
| 읽기/쓰기 모델 분리 필요 | CQRS | 독립적 최적화/확장 |
| Event Sourcing + 읽기 최적화 | CQRS + Event Sourcing | 이벤트 저장 + 프로젝션으로 읽기 모델 구성 |

## 8. 멱등성 (Idempotency) 보장

### 왜 멱등성이 중요한가

분산 환경에서는 네트워크 장애, 재시도, 메시지 중복 전달이 불가피하다. 같은 이벤트가 두 번 처리되면 결제가 두 번 되거나 재고가 두 번 차감될 수 있다. **멱등성(Idempotency)**은 동일한 작업을 여러 번 실행해도 결과가 한 번 실행한 것과 같은 성질이다.

```
분산 환경에서 이벤트 중복 처리 불가피
→ 모든 소비자는 멱등성을 보장해야 함

방법 1: 고유 이벤트 ID + 처리 기록 테이블
  BEGIN;
    -- 이미 처리한 이벤트인지 확인
    IF NOT EXISTS (SELECT 1 FROM processed_events WHERE event_id = ?)
    THEN
      -- 비즈니스 로직 실행
      UPDATE inventory SET quantity = quantity - 1 WHERE product_id = ?;
      -- 처리 기록 저장
      INSERT INTO processed_events (event_id, processed_at) VALUES (?, NOW());
    END IF;
  COMMIT;

방법 2: 조건부 업데이트 (낙관적 락)
  UPDATE inventory
  SET quantity = quantity - 1, version = version + 1
  WHERE product_id = ? AND version = ?
  -- version이 일치하지 않으면 UPDATE가 0행 영향 → 이미 처리됨
```

## 실무 팁

- **Saga 보상 트랜잭션 설계**: 보상이 불가능한 작업(이메일 발송, 외부 API 호출)은 Saga의 마지막 단계에 배치하여, 앞 단계 실패 시 보상이 필요할 확률을 최소화한다.
- **Outbox 테이블 관리**: Outbox 레코드가 누적되면 DB 성능이 저하된다. 발행 완료된 레코드는 주기적으로 삭제하거나, 별도 아카이브 테이블로 이동하는 배치 작업을 운영한다.
- **이벤트 소싱 스냅샷**: 이벤트가 수천 건 이상 누적되면 리플레이 시간이 길어진다. 주기적으로 현재 상태를 스냅샷으로 저장하여 리플레이 시작점을 단축한다 (예: 100개 이벤트마다 스냅샷 저장 → 리플레이는 최근 스냅샷 이후 이벤트만 재생).

---

## 참고문헌 (References)

- [Martin Fowler - Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html)
- [Martin Fowler - CQRS](https://martinfowler.com/bliki/CQRS.html)
- [Microservices.io - Saga 패턴](https://microservices.io/patterns/data/saga.html)
- [Debezium 공식 문서 - Outbox Event Router](https://debezium.io/documentation/reference/transformations/outbox-event-router.html)
- [Google SRE Book - Distributed Consensus](https://sre.google/sre-book/managing-critical-state/)
