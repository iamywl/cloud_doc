# 이벤트 드리븐 주문 처리 시스템 예제

## 등장 배경

이커머스의 주문 처리는 여러 서비스(주문, 재고, 결제, 배송, 알림)가 협력해야 한다. 이를 **동기 방식(REST 직접 호출)**으로 구현하면 다음 문제가 발생한다:

- **강한 결합**: 결제 서비스가 다운되면 주문 서비스도 함께 멈춘다. 주문 서비스가 결제 서비스를 직접 호출하여 응답을 기다리기 때문이다.
- **장애 전파(Cascading Failure)**: 배송 서비스가 느려지면 → 주문 서비스의 스레드가 대기 → 주문 서비스도 느려지는 연쇄 효과 발생
- **확장 제약**: 알림 서비스가 초당 100건만 처리 가능해도, 동기 호출이면 주문 전체가 100 TPS로 제한됨

**이벤트 드리븐 아키텍처(Event-Driven Architecture)**는 서비스 간 통신을 메시지 브로커(Kafka 등)를 통한 비동기 이벤트로 전환하여 이 문제를 해결한다. 각 서비스는 이벤트를 발행하고, 관심 있는 서비스가 이벤트를 구독하여 독립적으로 처리한다.

---

## 시나리오

주문-결제-재고-배송-알림 서비스를 이벤트 드리븐으로 연결하여, 느슨한 결합과 확장성을 확보한다.

## 1. 전체 아키텍처

```
┌─────────┐   REST   ┌──────────┐
│ Client  │────────→│ 주문 서비스│  ← 유일하게 동기 호출을 받는 진입점
└─────────┘          └────┬─────┘
                          │ OrderCreated 이벤트 발행
                    ┌─────┴──────────────────┐
                    ↓                        ↓
              ┌──────────┐            ┌──────────┐
              │ Kafka    │            │ Kafka    │
              │ Topic:   │            │ Topic:   │
              │ orders   │            │ inventory│
              └────┬─────┘            └────┬─────┘
          ┌────────┼────────┐              │
          ↓        ↓        ↓              ↓
     ┌────────┐┌────────┐┌────────┐  ┌────────┐
     │ 결제   ││ 알림   ││ 분석   │  │ 재고   │
     │서비스  ││서비스  ││서비스  │  │서비스  │
     └───┬────┘└────────┘└────────┘  └───┬────┘
         │ PaymentCompleted               │ StockReserved
         ↓                                ↓
   ┌──────────┐                    ┌──────────┐
   │ 배송     │←── ShipmentReady ──│  주문    │
   │ 서비스   │                    │ (상태갱신)│
   └──────────┘                    └──────────┘
```

**핵심 구조**:
- 클라이언트 → 주문 서비스: 유일한 동기(REST) 호출
- 서비스 간: 모든 통신이 Kafka를 통한 비동기 이벤트
- Fan-out: 하나의 이벤트(OrderCreated)를 결제, 알림, 분석 서비스가 각각 독립적으로 소비

## 2. 이벤트 흐름 상세

### 정상 흐름

각 단계에서 서비스가 이벤트를 발행하고, 다음 서비스가 이를 구독하여 처리한다.

```
① OrderCreated
   → 주문 서비스가 주문 생성 후 Kafka 'orders' 토픽에 이벤트 발행
   → Payload: {orderId, userId, items[], totalAmount}
   → 구독자: 재고 서비스, 결제 서비스, 알림 서비스, 분석 서비스

② StockReserved
   → 재고 서비스가 Redis Lua Script로 원자적 재고 예약 후 이벤트 발행
   → Payload: {orderId, reservedItems[]}
   → 구독자: 주문 서비스 (상태를 STOCK_RESERVED로 갱신)

③ PaymentRequested
   → 주문 서비스가 재고 확인 후 결제 요청 이벤트 발행
   → 구독자: 결제 서비스

④ PaymentCompleted
   → 결제 서비스가 PG(Payment Gateway)사 처리 완료 후 이벤트 발행
   → Payload: {orderId, paymentId, amount, method}
   → 구독자: 주문 서비스

⑤ OrderConfirmed
   → 주문 서비스가 최종 확정(CONFIRMED) 후 이벤트 발행
   → 구독자: 배송 서비스, 알림 서비스

⑥ ShipmentCreated
   → 배송 서비스가 배송 접수 완료 후 이벤트 발행
   → 구독자: 알림 서비스 (배송 시작 알림 발송)
```

### 실패 흐름 (보상 이벤트)

이벤트 드리븐에서도 **보상 트랜잭션**이 필요하다. 중간 단계가 실패하면, 이전 단계를 되돌리는 보상 이벤트를 발행한다.

```
결제 실패 시:
PaymentFailed → StockReleased (재고 서비스가 예약 해제) → OrderCancelled (주문 취소)

재고 부족 시:
StockInsufficient → OrderCancelled (주문 취소) → 알림 서비스: 품절 알림 발송
```

## 3. Kafka 토픽 설계

**Kafka**는 메시지를 **토픽(Topic)**이라는 논리적 채널에 저장한다. 각 토픽은 여러 **파티션(Partition)**으로 나뉘며, 파티션 내에서는 메시지 순서가 보장된다.

| 토픽 | 파티션 수 | 파티션 Key | 목적 |
|------|-----------|------------|------|
| `orders` | 16 | orderId | 주문 관련 이벤트. 파티션 수가 가장 많음 — 주문이 가장 높은 처리량 필요 |
| `payments` | 8 | orderId | 결제 관련 이벤트 |
| `inventory` | 8 | productId | 재고 관련 이벤트. productId 기준으로 같은 상품의 재고 변경이 순서 보장됨 |
| `shipments` | 8 | orderId | 배송 관련 이벤트 |
| `notifications` | 4 | userId | 알림 이벤트. 상대적으로 처리량이 낮으므로 파티션 수 적음 |
| `dlq.orders` | 4 | orderId | DLQ(Dead Letter Queue): 처리 실패한 이벤트를 별도 보관 |

### 파티션 키 선택 원칙

```
orderId를 Key로 사용 → 같은 주문의 이벤트가 같은 파티션에 저장
→ 파티션 내 순서 보장 → 주문 이벤트 순서 일관성 확보
→ 예: OrderCreated → StockReserved → PaymentCompleted 순서가 반드시 보장됨

주의: 파티션 수는 늘릴 수 있지만 줄일 수 없음. 초기에 넉넉하게 설정해야 함.
Consumer 수 > 파티션 수이면 유휴 Consumer가 발생하므로, 파티션 수 >= 최대 Consumer 수로 설계
```

## 4. Outbox 패턴 적용

**Outbox 패턴**은 "DB 저장"과 "이벤트 발행"의 원자성을 보장하는 패턴이다. DB에 주문을 저장했지만 Kafka 발행이 실패하면, 주문은 존재하지만 다른 서비스는 주문을 모르는 불일치가 발생한다.

```
┌── 주문 서비스 DB (하나의 트랜잭션) ─────────────┐
│  1. INSERT INTO orders (...)                   │  ← 주문 데이터 저장
│  2. INSERT INTO outbox (event_type, payload)   │  ← 발행할 이벤트를 같은 DB에 저장
│  → 같은 DB 트랜잭션이므로 두 INSERT가 함께 성공하거나 함께 실패 (원자성 보장) │
└───────────────────────────────────────────────┘
         ↓
┌── Debezium (CDC 도구) ──────────────────────┐
│  outbox 테이블의 변경(INSERT)을 실시간 감지    │  ← DB의 WAL(Write-Ahead Log)을 읽어서 감지
│  감지된 이벤트를 Kafka로 자동 발행             │
│  발행 완료 후 outbox 레코드 삭제/완료 표시     │
└─────────────────────────────────────────────┘
```

**CDC(Change Data Capture)**란 DB의 변경 로그(WAL)를 읽어서 변경 사항을 외부 시스템으로 전달하는 기술이다. **Debezium**은 오픈소스 CDC 플랫폼으로, Kafka Connect와 연동하여 DB 변경을 Kafka로 자동 스트리밍한다.

### Outbox 테이블 구조

```sql
CREATE TABLE outbox (
    id           UUID PRIMARY KEY,       -- 이벤트 고유 ID
    aggregate_id VARCHAR(255),           -- orderId (어떤 주문의 이벤트인지)
    event_type   VARCHAR(100),           -- 'OrderCreated', 'OrderCancelled' 등
    payload      JSONB,                  -- 이벤트 데이터 (JSON 형태)
    created_at   TIMESTAMP,              -- 이벤트 생성 시각
    published    BOOLEAN DEFAULT FALSE   -- Kafka 발행 완료 여부
);
```

## 5. 이벤트 스키마 (CloudEvents 표준)

서비스가 많아지면 이벤트의 형식이 제각각이 되어 혼란이 발생한다. **CloudEvents**는 CNCF(Cloud Native Computing Foundation)가 관리하는 이벤트 형식 표준으로, 서비스 간 이벤트의 공통 구조를 정의한다.

```json
{
  "specversion": "1.0",
  "type": "com.ecommerce.order.created",
  "source": "/order-service",
  "id": "evt-uuid-123",
  "time": "2026-04-01T09:00:00Z",
  "datacontenttype": "application/json",
  "data": {
    "orderId": "ORD-001",
    "userId": "USR-456",
    "items": [
      {"productId": "PRD-789", "quantity": 2, "price": 15000}
    ],
    "totalAmount": 30000
  }
}
```

각 필드의 의미:

| 필드 | 의미 | 예시 |
|------|------|------|
| `specversion` | CloudEvents 명세의 버전. 현재 최신 버전은 "1.0" (2019년 10월 정식 릴리스, CNCF) | `"1.0"` |
| `type` | 이벤트의 종류. 역방향 도메인 네이밍으로 고유성 보장 | `"com.ecommerce.order.created"` |
| `source` | 이벤트를 발행한 서비스/리소스의 식별자 | `"/order-service"` |
| `id` | 이벤트의 고유 ID. 멱등성 처리에 사용 | `"evt-uuid-123"` |
| `time` | 이벤트 발생 시각 (RFC 3339 형식) | `"2026-04-01T09:00:00Z"` |
| `datacontenttype` | data 필드의 콘텐츠 타입 | `"application/json"` |
| `data` | 실제 이벤트 페이로드 (비즈니스 데이터) | 주문 상세 정보 |

## 6. 장애 처리 전략

| 상황 | 처리 방법 | 구체적 설정 |
|------|-----------|-------------|
| Consumer 처리 실패 | Exponential Backoff로 재시도 | 1차 100ms, 2차 200ms, 3차 400ms (지수 증가 + Jitter) |
| 최대 재시도 초과 | DLQ(Dead Letter Queue)로 이동 | 3회 재시도 후 DLQ 토픽으로 전송 |
| DLQ 적체 | 알림 + 수동 재처리 대시보드 | DLQ 메시지 100건 초과 시 PagerDuty 알림 |
| 중복 이벤트 | Consumer 멱등성 처리 | eventId 기반 중복 체크 (아래 참조) |
| 순서 역전 | 이벤트 시퀀스 번호 검증 | 기대 순서보다 앞선 이벤트 도착 시 대기/거부 |

### Consumer 멱등성 구현

메시지 브로커는 **at-least-once(최소 1회 전달)** 보장이 일반적이므로, 같은 이벤트가 두 번 전달될 수 있다. Consumer는 중복 이벤트를 안전하게 무시해야 한다.

```
1. 이벤트 수신: eventId = "evt-uuid-123"
2. Redis SETNX processed:{evt-uuid-123} "1"
   → 성공(키가 없었음): 신규 이벤트 → 처리 진행
   → 실패(키가 이미 존재): 중복 이벤트 → 스킵 (이전에 이미 처리됨)
3. 처리 완료 후 TTL 설정 (7일) → 메모리 절약을 위해 일정 기간 후 자동 삭제
```

## 7. 모니터링 핵심 지표

| 지표 | 임계값 | 왜 중요한가 |
|------|--------|-------------|
| Consumer Lag | > 10,000 메시지 | Consumer가 Kafka에 쌓인 메시지를 처리하지 못하고 밀리고 있음. 처리 지연 경고 |
| DLQ 메시지 수 | > 100건 | 처리 실패가 누적되고 있음. 비즈니스 영향 발생 가능. 즉시 조치 필요 |
| 이벤트 처리 지연 | P99 > 5초 | 99%의 이벤트가 5초 이내에 처리되지 않음. 성능 저하 조사 필요 |
| 주문-결제 완료 시간 | > 30초 | 주문 생성부터 결제 완료까지 30초 초과. 사용자 이탈 위험 |

---

## 참고문헌 (References)

- [Event-Driven Architecture - AWS Architecture](https://aws.amazon.com/event-driven-architecture/)
- [CloudEvents Specification v1.0 - CNCF](https://cloudevents.io/)
- [The Outbox Pattern - Debezium](https://debezium.io/blog/2019/02/19/reliable-microservices-data-exchange-with-the-outbox-pattern/)
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/)
- [Event Sourcing - Martin Fowler](https://martinfowler.com/eaaDev/EventSourcing.html)
