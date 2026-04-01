# 아키텍처 설계 - 고급 문제

> 분산 시스템 심화, 글로벌 아키텍처, 시스템 설계 실전

---

### Q1. 이벤트 소싱 기반 결제 시스템의 설계와 고려사항을 서술하시오. `고급`

**키워드**: Event Store, 멱등성, 상태 머신, WAL, Reconciliation, SAGA

<details><summary>답안 보기</summary>

**이벤트 소싱(Event Sourcing)**은 데이터의 현재 상태를 직접 저장하는 대신, 상태를 변경한 모든 이벤트를 순서대로 저장하는 패턴이다. 결제 시스템에서 이벤트 소싱이 특히 적합한 이유는, 모든 결제 내역의 완전한 감사 추적(Audit Trail)이 법적으로 필수이기 때문이다.

**이벤트 소싱 기반 결제 설계**:

```
이벤트 시퀀스 (정상 흐름):
PaymentCreated → PaymentAuthorized → PaymentCaptured → PaymentSettled
  (결제 생성)     (PG사 승인)          (실제 차감)        (가맹점 정산)

보상 이벤트 (실패 흐름):
PaymentFailed → RefundInitiated → RefundCompleted
  (결제 실패)    (환불 시작)        (환불 완료)
```

**상태 머신(State Machine)**: 결제의 상태 전이를 명시적으로 정의하여, 유효하지 않은 전이를 코드 수준에서 차단한다.

```
CREATED → PROCESSING → AUTHORIZED → CAPTURED → SETTLED
                ↓              ↓          ↓
              FAILED        FAILED     REFUND_INITIATED → REFUND_COMPLETED
```
예: CREATED에서 바로 CAPTURED로 전이하는 것은 불가능. 반드시 AUTHORIZED를 거쳐야 한다.

**5대 핵심 요소**:

| 요소 | 목적 | 구현 방법 |
|------|------|-----------|
| **멱등성** | 네트워크 재시도로 인한 이중 결제 방지 | Idempotency Key를 Redis SETNX로 체크. 동일 키는 이전 결과 반환 |
| **상태 머신** | 잘못된 상태 전이 차단 | 허용된 전이만 정의. CREATED→CAPTURED 같은 불법 전이 거부 |
| **WAL(Write-Ahead Log)** | 애플리케이션 크래시 시 데이터 복구 | DB에 쓰기 전 로그에 먼저 기록. 크래시 후 로그를 재생하여 복구 |
| **Reconciliation (대사)** | 내부 DB와 외부 PG사 데이터 불일치 감지 | 매일 내부 결제 이벤트와 PG사 정산 데이터를 비교. 불일치 건은 자동 알림 |
| **SAGA** | 주문-결제-재고에 걸친 분산 트랜잭션 관리 | 결제 실패 시 재고 복원(보상) → 주문 취소(보상) 순서로 보상 트랜잭션 실행 |

**핵심 원칙**:
- **부동소수점 금지**: 금액 계산 시 부동소수점(float/double)을 사용하면 오차 발생. 정수(원 단위) 또는 BigDecimal 사용 필수
- **PG 응답 없음 → UNKNOWN 상태**: PG사 응답 타임아웃 시 성공도 실패도 아닌 UNKNOWN 상태로 관리. Reconciliation에서 확정
- **PCI DSS 준수**: PCI DSS(Payment Card Industry Data Security Standard)는 카드 결제 데이터의 보안 표준이다. Visa, MasterCard 등 카드사가 공동으로 제정했으며, 카드 번호를 직접 저장하지 않고 **토큰화**(카드 번호를 고유 토큰으로 대체)하여 저장해야 한다. 준수 수준은 Level 1(연간 600만 건 이상)~Level 4(연간 2만 건 미만)로 구분되며, Level 1은 외부 감사(QSA)가 필수다
- **모든 이벤트 불변 로그 저장**: 한번 기록된 이벤트는 수정/삭제 불가. UPDATE/DELETE 없이 INSERT만 허용

</details>

---

### Q2. 멀티리전 Active-Active 아키텍처에서 데이터 충돌 해결 전략을 설명하시오. `고급`

**키워드**: LWW, CRDT, 충돌 감지, 비동기 복제, 데이터 주권

<details><summary>답안 보기</summary>

**왜 충돌이 발생하는가**: Active-Active 구성에서 모든 리전이 동시에 쓰기를 처리한다. 서울 리전에서 사용자 A의 프로필을 "김철수"로, 동시에 버지니아 리전에서 같은 사용자의 프로필을 "Kim Cheolsu"로 수정하면 충돌이 발생한다.

**충돌 해결 3가지 전략**:

| 전략 | 방식 | 장점 | 단점 |
|------|------|------|------|
| **LWW (Last Writer Wins)** | 타임스탬프가 가장 최신인 쓰기가 최종 값으로 채택 | 구현 단순 | 밀리초 차이로 먼저 쓴 값이 사라짐 (데이터 손실 가능) |
| **CRDT** | 수학적으로 충돌이 불가능한 데이터 구조 | 자동 병합, 충돌 원천 방지 | 적용 가능한 데이터 타입이 제한됨 |
| **Application-level** | 충돌 감지 → 비즈니스 로직 또는 사용자가 해결 | 가장 정확한 해결 | 구현 복잡, 사용자 경험에 영향 |

**CRDT(Conflict-free Replicated Data Types)**는 수학적으로 충돌이 불가능하도록 설계된 데이터 구조다. 어떤 순서로 병합하든 항상 동일한 결과가 보장된다.

CRDT의 구체적 예시:

- **G-Counter (Grow-only Counter)**: 각 리전이 자신만의 카운터를 관리하고, 읽기 시 합산
  ```
  서울: {서울: 5, 버지니아: 0}  → 서울에서 좋아요 5번
  버지니아: {서울: 0, 버지니아: 3}  → 버지니아에서 좋아요 3번
  병합: {서울: max(5,0)=5, 버지니아: max(0,3)=3}  → 총 8
  ```

- **G-Set (Grow-only Set)**: 합집합 연산으로 병합. 삭제는 지원하지 않음
  ```
  서울: {A, B} 추가 / 버지니아: {B, C} 추가
  병합: {A, B, C}  → 어떤 순서로 병합해도 결과 동일
  ```

- **OR-Set (Observed-Remove Set)**: 추가와 삭제를 모두 지원. 각 요소에 고유 태그를 부여하여 동시 추가/삭제 충돌을 해결

**데이터 분류 전략** (모든 데이터에 같은 전략을 쓰지 않는다):
- 사용자 프로필 (쓰기 빈도 낮음): Global Primary (단일 리전에서만 쓰기) → 충돌 원천 회피
- 좋아요/카운터: CRDT Counter → 자동 병합, 충돌 불가
- 주문/결제 (강한 일관성 필수): 단일 리전에서만 쓰기 → 충돌 원천 회피
- 시청 기록 (최신 값만 중요): LWW → 최신 쓰기 우선

**데이터 주권**: GDPR(EU 일반 데이터 보호 규정, 위반 시 전 세계 매출 최대 4% 과징금) / 개인정보보호법(한국, 위반 시 매출 최대 3%)에 따라 PII(Personally Identifiable Information, 개인 식별 정보)는 해당 지역 리전에만 저장해야 한다. Cross-Region 복제 시 PII 필드는 마스킹하거나 복제 대상에서 제외해야 한다.

</details>

---

### Q3. 대규모 알림 시스템(일 10억 건)을 설계하시오. `고급`

**키워드**: 우선순위 큐, 멱등성, Rate Limiting, DLQ, 채널 라우팅

<details><summary>답안 보기</summary>

**설계 규모 산정**:
- 일 10억 건 → 초당 평균 약 11,574 TPS
- 피크 시간(아침 9시, 저녁 8시) 트래픽 5배 집중 가정 → 피크 ~58,000 TPS

**아키텍처 흐름**:
```
알림 API → Validation(입력값 검증, 필수 필드 확인)
  → 우선순위 큐 (Kafka, 토픽을 우선순위별로 분리)
    → Worker Fleet (처리 워커 클러스터)
      → 멱등성 체크 (Redis SETNX: notification_id 기반 중복 발송 방지)
      → 사용자 설정 확인 (수신 동의 여부, Do Not Disturb 시간대, 채널별 수신 설정)
      → 템플릿 렌더링 (사용자 언어, 이름 등을 삽입)
      → 채널 라우팅 (Push/SMS/Email 분기)
    → 실패 시 Exponential Backoff 재시도 (100ms → 200ms → 400ms, 최대 3회)
    → 최종 실패 → DLQ(Dead Letter Queue) → 모니터링 대시보드 + 알림 + 수동 재처리
```

**4대 핵심 메커니즘**:

1. **우선순위 큐**: 알림 종류별로 Kafka 토픽을 분리하여 우선순위 처리
   - **High** (결제 확인, 보안 알림, 인증 코드): 별도 토픽, 전용 Worker → 즉시 처리
   - **Medium** (소셜 알림, 댓글, 좋아요): 일반 토픽 → 수 초 이내 처리
   - **Low** (마케팅, 프로모션): 별도 토픽, 비피크 시간 우선 처리

2. **멱등성**: `notification_id` 기반으로 Redis SETNX 체크하여 동일 알림 이중 발송 방지. TTL은 48시간

3. **Rate Limiting**: 사용자별 알림 빈도 제한으로 스팸 방지. 예: 사용자당 시간당 최대 10건, 일 최대 50건

4. **DLQ(Dead Letter Queue)**: 최대 재시도 초과 메시지를 별도 토픽에 보관. 100건 초과 시 PagerDuty 알림, 운영 대시보드에서 원인 분석 및 수동 재처리

**채널별 독립 처리**: Push(FCM/APNs), SMS(Twilio), Email(SES) 각각 독립 Worker를 운영. 채널별 특성(FCM은 빠르지만 미보장, SMS는 느리지만 확실, Email은 대량 발송에 유리)에 맞게 Worker 수와 재시도 전략을 다르게 설정한다.

</details>

---

### Q4. Cell-Based Architecture의 개념과 장점을 설명하시오. `고급`

**키워드**: Blast Radius, Cell Router, 장애 격리, 수평 확장

<details><summary>답안 보기</summary>

**왜 필요한가**: 일반적인 MSA에서도 공유 인프라(DB, 캐시, 메시지 큐)의 장애는 전체 서비스에 영향을 준다. **Cell-Based Architecture**는 시스템의 전체 스택을 독립적인 Cell 단위로 복제하여, 장애의 영향 범위(Blast Radius)를 극도로 제한한다.

**Blast Radius**란 장애 발생 시 영향을 받는 사용자/시스템의 범위를 의미한다. Cell-Based Architecture의 목표는 이 범위를 전체 사용자의 1/N으로 제한하는 것이다.

```
[Cell Router] ─── 사용자 A → Cell 1 [LB + App + Cache + DB] (전체 스택 독립)
              ─── 사용자 B → Cell 2 [LB + App + Cache + DB] (전체 스택 독립)
              ─── 사용자 C → Cell 3 [LB + App + Cache + DB] (전체 스택 독립)
```

**장점**:
- **장애 격리**: Cell 1의 DB 장애가 Cell 2, 3에 전혀 영향을 주지 않음 → 전체 사용자의 1/3만 영향
- **독립 배포**: Cell 단위로 Canary 배포 → Cell 1에 먼저 배포하고 문제 없으면 나머지 Cell에 확산. 문제 발생 시 Cell 1만 롤백
- **수평 확장**: 새 Cell을 추가하는 것만으로 용량 확장 가능
- **테스트**: Cell 단위로 Chaos Engineering (장애 주입 테스트) 수행 가능

**설계 원칙**:
- **Cross-Cell 통신 최소화**: Cell 간 의존이 있으면 장애 격리 효과가 줄어듦
- **Cell 간 데이터 독립**: 각 Cell이 자체 DB를 보유. 사용자 데이터는 하나의 Cell에만 존재
- **라우팅 키 기반 할당**: userId의 해시값으로 Cell을 결정. `hash(userId) % cellCount = cellId`. 사용자는 항상 같은 Cell로 라우팅됨
- **Cell Router는 SPOF가 되지 않도록 설계**: 다중 AZ 배포, 단순한 라우팅 로직만 수행

**적합한 상황**: AWS, Azure 같은 대규모 클라우드 사업자, SaaS 플랫폼. AWS는 내부적으로 Cell-Based Architecture를 활용한다 (출처: AWS Well-Architected Framework, "Reducing Scope of Impact with Cell-Based Architecture").

</details>

---

### Q5. 실시간 채팅 시스템의 아키텍처를 설계하시오. `고급`

**키워드**: WebSocket, Snowflake ID, Fan-out, 온/오프라인, 읽음 확인

<details><summary>답안 보기</summary>

**핵심 기술 선택**:

| 요소 | 기술 | 왜 이 기술인가 |
|------|------|---------------|
| 실시간 통신 | **WebSocket** | HTTP와 달리 클라이언트-서버 간 양방향 지속 연결. 서버가 클라이언트에 즉시 메시지 Push 가능. REST 폴링 대비 지연 수십 ms 수준 |
| 메시지 ID | **Snowflake ID** | Twitter가 개발한 분산 ID 생성 알고리즘. 64비트 = 타임스탬프(41비트) + 워커ID(10비트) + 시퀀스(12비트). 시간순 정렬 가능 + 분산 환경에서도 고유성 보장 + 초당 409만 개 생성 가능 |
| 메시지 저장 | **Cassandra** | 쓰기 최적화된 분산 DB. 시간순 범위 쿼리(특정 채팅방의 최근 메시지 N건)에 효율적. Facebook Messenger가 Cassandra를 사용 |
| 메시지 전달 | **Kafka + Fan-out Service** | 비동기 전달로 신뢰성 보장. 채팅방ID를 파티션 키로 사용하여 같은 방의 메시지 순서 보장 |

**Fan-out 흐름** (메시지를 채팅방 참여자 모두에게 전달하는 과정):
```
Sender → Chat Server → Kafka (파티션 키: chatRoomId)
  → Fan-out Service (채팅방 참여자 목록 조회)
    ├─ 온라인 사용자: Connection Registry(Redis)에서 접속 서버 확인 → WebSocket으로 즉시 전달
    └─ 오프라인 사용자: Push Notification (FCM/APNs) 발송
```

**Connection Registry**: Redis에 `userId → {chatServerIP, connectionId}` 매핑을 저장. 사용자가 WebSocket으로 접속하면 등록, 연결 해제 시 삭제. 메시지 전달 시 수신자의 접속 서버를 찾아 해당 서버로 메시지를 라우팅한다.

**읽음 확인 구현**: 채팅방 멤버별 `lastReadMessageId`를 저장. 메시지의 ID(Snowflake)와 비교하여 읽은 인원 수를 계산한다.
```
메시지 ID: 1234567890 (Snowflake)
멤버 A lastReadMessageId: 1234567890 → 읽음
멤버 B lastReadMessageId: 1234567800 → 안 읽음 (더 오래된 메시지까지만 확인)
```

**메시지 순서 보장**: 같은 채팅방의 메시지는 Kafka에서 같은 파티션에 저장됨 (chatRoomId를 파티션 키로 사용) → 파티션 내 순서 보장 → 메시지 순서 일관성 확보.

</details>

---

### Q6. 헥사고날 아키텍처를 적용한 MSA 서비스의 설계와 테스트 전략을 서술하시오. `고급`

**키워드**: 포트/어댑터, 도메인 격리, 의존성 역전, 테스트 더블

<details><summary>답안 보기</summary>

**왜 필요한가**: 일반적인 계층형 아키텍처(Controller → Service → Repository)에서는 비즈니스 로직이 DB 기술(JPA, MyBatis)이나 HTTP 프레임워크(Spring MVC)에 직접 의존한다. 이러면 DB를 교체하거나 테스트할 때 비즈니스 로직 코드까지 변경해야 한다.

**헥사고날 아키텍처(Hexagonal Architecture)**는 Alistair Cockburn이 2005년 제안한 패턴으로, 비즈니스 로직(Domain)을 중심에 두고 외부 시스템과의 연결을 **포트(Port, 인터페이스)**와 **어댑터(Adapter, 구현체)**로 분리한다.

```
Inbound Adapters    │  Domain Core  │  Outbound Adapters
───────────────────┤               ├───────────────────
REST Controller    │  Use Cases    │  DB Repository (PostgreSQL 구현)
gRPC Handler       │  Domain Model │  Message Publisher (Kafka 구현)
Event Listener     │  Domain Rules │  External API Client (PG사 연동)
                   │  (순수 비즈니스)│
```

**의존성 방향**: `Adapter → Port(인터페이스) ← Domain`
- Domain은 외부에 의존하지 않음 (Port 인터페이스만 정의)
- Adapter가 Port를 구현하여 Domain에 주입
- **의존성 역전 원칙(DIP, Dependency Inversion Principle)**: 고수준 모듈(Domain)이 저수준 모듈(DB Adapter)에 의존하지 않고, 양쪽 모두 추상화(Port)에 의존

**테스트 전략**:

| 레벨 | 대상 | 방법 | 속도 |
|------|------|------|------|
| **단위 테스트** | Domain Logic (Use Case, Domain Model) | 외부 의존 없이 순수 함수 테스트. Port를 Mock으로 대체 | 매우 빠름 (ms 단위) |
| **통합 테스트** | Port + Adapter 결합 | Testcontainers로 실제 DB(PostgreSQL 컨테이너) 연동 테스트 | 보통 (초 단위) |
| **계약 테스트** | API 스키마 호환성 | Pact 또는 Spring Cloud Contract로 Provider/Consumer 간 API 계약 검증 | 보통 |
| **E2E 테스트** | 전체 서비스 흐름 | 최소한으로 유지 (핵심 비즈니스 흐름만). 비용과 실행 시간이 높음 | 느림 (분 단위) |

**핵심 효과**:
- DB를 PostgreSQL에서 MongoDB로 교체해도, Domain Core 코드는 변경 불필요. Outbound Adapter만 새로 구현하면 됨
- 테스트 시 실제 DB/Kafka 대신 Mock Adapter를 사용하여 빠르고 안정적인 테스트 가능. 단위 테스트에서 외부 인프라 의존성을 완전히 제거
- 팀원 간 역할 분담이 명확: Domain 개발자는 비즈니스 로직에, Adapter 개발자는 인프라 연동에 집중

</details>

---

## 참고문헌 (References)

- [Event Sourcing - Martin Fowler](https://martinfowler.com/eaaDev/EventSourcing.html)
- [Cell-Based Architecture - AWS](https://docs.aws.amazon.com/wellarchitected/latest/reducing-scope-of-impact-with-cell-based-architecture/reducing-scope-of-impact-with-cell-based-architecture.html)
- [CRDT - Conflict-free Replicated Data Types](https://crdt.tech/)
- [Hexagonal Architecture - Alistair Cockburn](https://alistair.cockburn.us/hexagonal-architecture/)
- [System Design Primer - GitHub](https://github.com/donnemartin/system-design-primer)
- [PCI DSS - PCI Security Standards Council](https://www.pcisecuritystandards.org/)
- [Snowflake ID - Twitter Engineering](https://blog.twitter.com/engineering/en_us/a/2010/announcing-snowflake)
