# 아키텍처 설계 - 중급 문제

> MSA 심화, 분산 시스템 패턴, 이벤트 드리븐, API 설계 심화

---

### Q1. CQRS 패턴을 설명하고, Event Sourcing과의 관계를 서술하시오. `중급`

**키워드**: Command/Query 분리, Read Model, Event Store, Projection

<details><summary>답안 보기</summary>

**CQRS(Command Query Responsibility Segregation, 명령과 조회의 책임 분리)**는 데이터의 쓰기(Command) 모델과 읽기(Query) 모델을 분리하는 패턴이다.

**왜 필요한가**: 대부분의 시스템에서 읽기와 쓰기의 비율은 극단적으로 다르다. 이커머스에서 상품 조회(읽기)는 초당 수만 건이지만 상품 등록(쓰기)은 하루 수백 건이다. 하나의 모델로 양쪽을 모두 처리하면 최적화에 한계가 생긴다.

| 구분 | Command (쓰기) | Query (읽기) |
|------|----------------|--------------|
| 모델 | 정규화된 도메인 모델 (데이터 중복 최소화) | 비정규화된 뷰 모델 (JOIN 없이 조회 최적화) |
| DB | RDB (ACID 트랜잭션 보장) | NoSQL/캐시 (수평 확장, 읽기 최적화) |
| 확장 | 쓰기 부하에 맞게 | 읽기 부하에 맞게 **독립적으로** 확장 |

**Event Sourcing(이벤트 소싱)**은 데이터의 현재 상태를 저장하는 대신, **상태를 변경한 모든 이벤트를 순서대로 저장**하는 패턴이다. 은행 통장의 거래 내역처럼, 현재 잔액(상태)이 아니라 입출금 이벤트를 모두 기록하고, 이벤트를 재생하면 현재 잔액을 계산할 수 있다.

**Event Sourcing과의 결합**:
- 쓰기 측: 상태 변화를 이벤트로 **Event Store**(이벤트를 시간순으로 저장하는 특화된 저장소)에 저장
- 읽기 측: 이벤트를 **Projection(투영)**하여 Read Model 구성. Projection은 이벤트 스트림을 읽어서 조회에 최적화된 형태로 변환하는 과정이다.
- 장점: 완전한 감사 로그 (모든 변경 이력 보존), 시점 복원 (특정 시점의 이벤트까지만 재생), 독립 최적화
- 단점: 최종 일관성(Eventual Consistency) — Write DB와 Read DB 사이에 동기화 지연 존재, 구현 복잡성

**적합한 상황**: 읽기/쓰기 비율이 극단적(읽기 90% 이상), 감사 추적 필수(금융, 의료), 복잡한 도메인

</details>

---

### Q2. Saga 패턴의 Choreography와 Orchestration을 비교하시오. `중급`

**키워드**: 보상 트랜잭션, 이벤트 기반, 중앙 조율, 최종 일관성

<details><summary>답안 보기</summary>

**왜 Saga 패턴이 필요한가**: MSA에서는 하나의 비즈니스 작업(예: 주문)이 여러 서비스에 걸쳐 수행된다. 모놀리식에서는 하나의 DB 트랜잭션으로 묶을 수 있었지만, MSA에서는 각 서비스가 독립 DB를 사용하므로 단일 트랜잭션이 불가능하다.

**Saga 패턴**은 분산 트랜잭션을 **로컬 트랜잭션의 연쇄**로 분해하고, 중간에 실패하면 **보상 트랜잭션(Compensating Transaction)**을 역순으로 실행하여 일관성을 복구하는 패턴이다.

| 구분 | Choreography (이벤트 기반) | Orchestration (중앙 조율) |
|------|---------------------------|--------------------------|
| 조율 방식 | 각 서비스가 이벤트를 발행, 다른 서비스가 자율적으로 반응 | 중앙 Orchestrator가 각 서비스에 명령을 보내고 흐름 제어 |
| 결합도 | 느슨함 (서비스가 서로를 직접 모름) | Orchestrator에 의존 |
| 흐름 추적 | 어려움 (분산 트레이싱 필수) | 용이 (Orchestrator에서 전체 흐름 관리/모니터링) |
| 적합 규모 | 3~4개 서비스의 간단한 흐름 | 5개 이상 서비스의 복잡한 흐름 |

**보상 트랜잭션 예시 (이커머스 주문)**:
```
정상: 주문생성(PENDING) → 재고차감 → 결제처리 → 배송시작 → 주문확정(CONFIRMED)

실패 (결제실패): 
→ 재고복원(보상) → 주문취소(CANCELLED, 보상) → 실패 알림 발송
```

Choreography는 서비스가 자율적으로 반응하므로 느슨한 결합이 장점이지만, 서비스 수가 많아지면 전체 흐름 파악이 어려워진다. 이 경우 Orchestration으로 전환하여 중앙에서 흐름을 명시적으로 관리하는 것이 적합하다.

</details>

---

### Q3. 서킷 브레이커 패턴의 상태 전이와 적용 방안을 설명하시오. `중급`

**키워드**: Closed, Open, Half-Open, Fallback, Bulkhead

<details><summary>답안 보기</summary>

**왜 필요한가**: MSA에서 서비스 A가 서비스 B를 호출할 때, 서비스 B가 응답하지 않으면 서비스 A의 스레드가 대기 상태로 묶인다. 이런 호출이 누적되면 서비스 A도 응답 불가 상태가 되어 장애가 전파(Cascading Failure)된다.

**서킷 브레이커(Circuit Breaker)**는 전기 회로의 차단기처럼, 장애가 감지되면 호출을 즉시 차단하여 장애 전파를 막는 패턴이다.

```
[CLOSED] ──실패 임계 초과──→ [OPEN] ──타임아웃──→ [HALF-OPEN]
   ↑                                                │
   └──────── 성공 ──────────────────────────────────┘
                                          실패 → [OPEN]
```

| 상태 | 동작 | 구현 설정값 (Resilience4j 기준) |
|------|------|-------------------------------|
| **Closed** | 정상 호출 수행, 실패 횟수 카운팅 | slidingWindowSize: 10 (최근 10건 관찰) |
| **Open** | 모든 호출을 즉시 실패 반환 (Fail Fast), 백엔드 보호 | failureRateThreshold: 50% (10건 중 5건 실패 시 Open) |
| **Half-Open** | 제한된 수의 테스트 호출로 복구 여부 확인 | waitDurationInOpenState: 30초, permittedNumberOfCallsInHalfOpenState: 3 |

**Fallback 전략** (서킷이 Open일 때 대안 응답):
- 캐시된 이전 응답 반환 (예: 추천 서비스 장애 → 캐싱된 인기 상품 목록)
- 대체 서비스로 우회 (예: 외부 PG사 장애 → 다른 PG사로 전환)
- 기능 축소(Graceful Degradation) (예: 개인화 추천 → 전체 인기순 목록)

**Bulkhead 패턴 병행**: 서비스별 스레드풀/커넥션풀을 격리. 결제 서비스 호출이 느려져도 상품 조회용 스레드풀은 영향 없음

**구현 방법**:
- 애플리케이션 레벨: Resilience4j (Java), Polly (.NET), Hystrix (레거시)
- 인프라 레벨: Istio Outlier Detection (서비스 메시에서 비정상 Pod 자동 제외)

</details>

---

### Q4. Outbox 패턴의 필요성과 구현 방법을 설명하시오. `중급`

**키워드**: 원자성, CDC, Debezium, 이벤트 발행

<details><summary>답안 보기</summary>

**문제 상황**: DB 트랜잭션과 메시지 발행을 별도로 수행하면 일관성이 깨질 수 있다.
- 시나리오 1: DB에 주문 저장 성공 → Kafka 발행 실패 → 주문은 존재하지만 다른 서비스는 모름
- 시나리오 2: Kafka 먼저 발행 → DB 저장 실패 → 다른 서비스는 주문을 처리하지만 실제 주문이 없음

**Outbox 패턴 해결 방법**:
1. 비즈니스 데이터와 Outbox 테이블을 **같은 DB 트랜잭션**으로 처리 → 원자성 보장 (둘 다 성공하거나 둘 다 실패)
2. **CDC(Change Data Capture)**가 Outbox 테이블의 변경을 실시간 감지
3. 감지된 이벤트를 메시지 브로커(Kafka)로 발행
4. 발행 완료 후 Outbox 레코드를 처리 완료 표시

**CDC(Change Data Capture)**란 DB의 변경 로그(WAL, Write-Ahead Log)를 읽어서 변경 사항을 외부 시스템으로 전달하는 기술이다.

```sql
-- 하나의 DB 트랜잭션으로 원자성 보장
BEGIN;
  INSERT INTO orders (id, amount) VALUES ('ORD-1', 50000);
  INSERT INTO outbox (event_type, payload) 
    VALUES ('OrderCreated', '{"orderId":"ORD-1"}');
COMMIT;
-- 두 INSERT가 함께 성공하거나 함께 실패 (중간 상태 없음)
```

**CDC 구현**: **Debezium**(오픈소스 CDC 플랫폼) + Kafka Connect가 outbox 테이블의 INSERT를 실시간 감지하여 Kafka로 자동 발행. Debezium은 DB의 WAL을 읽으므로 애플리케이션 코드 변경 없이 동작한다.

</details>

---

### Q5. gRPC의 특징과 REST 대비 장단점을 설명하시오. `중급`

**키워드**: Protocol Buffers, HTTP/2, 스트리밍, 서비스 간 통신

<details><summary>답안 보기</summary>

**gRPC**는 Google이 2015년에 공개한 고성능 RPC(Remote Procedure Call) 프레임워크다. MSA 내부의 서비스 간 통신에서 REST의 성능 한계를 극복하기 위해 등장했다.

**핵심 기술**:
- **Protocol Buffers(Protobuf)**: Google이 개발한 바이너리 직렬화 형식. JSON은 `{"name": "김철수"}` 처럼 필드 이름이 매번 포함되지만, Protobuf는 필드를 숫자로 매핑하여 이름을 제거하고 값만 바이너리로 인코딩. 메시지 크기 60~80% 절감 (출처: Protocol Buffers 공식 문서)
- **HTTP/2**: 하나의 TCP 연결에서 여러 요청을 동시에 처리(멀티플렉싱). HTTP/1.1은 요청당 별도 연결 필요

| 항목 | REST | gRPC |
|------|------|------|
| 프로토콜 | HTTP/1.1 | HTTP/2 (멀티플렉싱) |
| 데이터 형식 | JSON (텍스트, 사람이 읽기 쉬움) | Protocol Buffers (바이너리, 기계 최적화) |
| 성능 | 보통 | 직렬화 속도 최대 10배, 메시지 크기 60~80% 절감 |
| 스트리밍 | 제한적 (SSE, WebSocket 별도) | 양방향 스트리밍 내장 |
| 타입 안전성 | OpenAPI (선택, 런타임 검증) | Proto 파일 (필수, 컴파일 타임 검증) |
| 브라우저 지원 | 우수 (네이티브) | 제한적 (gRPC-Web 프록시 필요) |
| 코드 생성 | 선택 | Proto 파일에서 다중 언어 코드 자동 생성 |

**gRPC 4가지 통신 패턴**:
- **Unary**: 1요청-1응답 (일반 API 호출)
- **Server Streaming**: 1요청-N응답 (실시간 주가 스트리밍)
- **Client Streaming**: N요청-1응답 (대용량 파일 업로드를 청크 단위로 전송)
- **Bidirectional**: N요청-N응답 (실시간 채팅)

**적합 용도**: MSA 서비스 간 내부 통신 (고성능, 타입 안전), 저지연 필수 시스템, 스트리밍 데이터. 외부 공개 API에는 브라우저 호환성이 좋은 REST가 더 적합하다.

</details>

---

### Q6. 백프레셔(Backpressure) 메커니즘의 개념과 적용 방안을 설명하시오. `중급`

**키워드**: 과부하 방지, Pull 방식, Rate Limiting, Load Shedding

<details><summary>답안 보기</summary>

**왜 필요한가**: 시스템에서 데이터를 생산하는 속도가 소비하는 속도보다 빠르면, 중간 버퍼가 가득 차고 결국 메모리 부족(OOM)이나 시스템 중단이 발생한다.

**백프레셔(Backpressure)**란 Consumer가 처리 능력 이상의 부하를 받지 않도록 **Producer에게 속도 조절 신호를 보내는 메커니즘**이다. 수도관에서 물이 너무 빠르게 흐르면 밸브를 조여서 유량을 조절하는 것과 같다.

**4가지 적용 방안**:

| 방안 | 동작 방식 | 적용 위치 |
|------|-----------|-----------|
| **메시지 큐 버퍼링** | Consumer가 Pull 방식으로 자신의 처리 속도에 맞게 메시지를 가져감 (Kafka의 Consumer Pull) | 서비스 간 통신 |
| **Rate Limiting** | API Gateway에서 입구부터 요청 수를 제한 (예: IP당 분당 1,000건) | API 계층 |
| **Load Shedding** | 서버 용량 초과 시 저우선순위 요청을 의도적으로 폐기 (HTTP 503 반환). 전체 시스템 붕괴보다 일부 요청 폐기가 나음 | 서버 내부 |
| **Reactive Streams** | `request(n)` 호출로 처리 가능한 양만 선언. Java의 Project Reactor, RxJava 등에서 지원 | 애플리케이션 코드 |

**다층 방어 (Defense in Depth)**:
```
API Gateway (Rate Limit: 입구 제한)
  → Queue (버퍼링: 속도 차이 흡수)
    → Worker (Load Shedding: 과부하 시 폐기)
      → DB (Connection Pool: 동시 접근 수 제한)
```
각 계층에서 독립적으로 백프레셔를 적용하여, 어느 한 계층이 무너져도 다음 계층이 방어하는 구조다.

</details>

---

### Q7. API 버저닝 전략을 비교하고, 하위 호환성 유지 방법을 설명하시오. `중급`

**키워드**: URI 경로, 헤더, Deprecation, 하위 호환

<details><summary>답안 보기</summary>

**왜 필요한가**: API를 사용하는 클라이언트가 이미 있는 상태에서 응답 구조를 변경하면, 기존 클라이언트가 깨진다. **API 버저닝**은 기존 클라이언트에 영향 없이 새 API를 제공하는 전략이다.

| 전략 | 예시 | 장점 | 단점 |
|------|------|------|------|
| **URI 경로** | `/v1/users` | 명확하고 직관적, CDN 캐싱 용이 | URI 자체가 변경됨 |
| **헤더** | `Accept: application/vnd.api.v2+json` | URI 깔끔 유지 | 브라우저에서 테스트 불편 |
| **쿼리 파라미터** | `?version=2` | 간편, 기본값 설정 가능 | CDN 캐싱 복잡해짐 |

**하위 호환성 유지 원칙**:
- **필드 추가**: OK — 기존 클라이언트는 새 필드를 무시 (JSON 파서 기본 동작)
- **필드 삭제/이름 변경**: 새 버전으로 분리 필수 — 기존 클라이언트가 해당 필드에 의존
- **Deprecation(폐기 예고)**: 최소 6개월 전 공지, 마이그레이션 가이드 제공. Stripe는 API 버전을 날짜 기반으로 관리하며 2년간 이전 버전 유지 (출처: Stripe API Versioning Policy)
- **동시 운영**: 최대 2개 버전 (v1 deprecated + v2 current). 3개 이상 유지하면 운영 부담이 급증

실무에서는 **URI 경로 방식**이 가장 보편적이며, 명확하고 테스트/디버깅이 용이하다.

</details>

---

## 참고문헌 (References)

- [CQRS Pattern - Microsoft Azure Architecture](https://learn.microsoft.com/en-us/azure/architecture/patterns/cqrs)
- [Saga Pattern - Microsoft Azure Architecture](https://learn.microsoft.com/en-us/azure/architecture/reference-architectures/saga/saga)
- [Circuit Breaker Pattern - Martin Fowler](https://martinfowler.com/bliki/CircuitBreaker.html)
- [gRPC Official Documentation](https://grpc.io/docs/)
- [The Outbox Pattern - Debezium](https://debezium.io/blog/2019/02/19/reliable-microservices-data-exchange-with-the-outbox-pattern/)
- [Event Sourcing - Martin Fowler](https://martinfowler.com/eaaDev/EventSourcing.html)
