# 아키텍처 패턴 총정리

## 등장 배경

소프트웨어 시스템은 규모가 커지면서 코드의 구조를 어떻게 잡을 것인지가 점점 중요해졌다. 초기에는 모든 코드를 하나의 파일이나 모듈에 작성하는 방식으로 충분했지만, 시스템이 복잡해지면서 다음과 같은 문제가 반복적으로 발생했다:

- 하나의 기능 수정이 예상치 못한 다른 기능에 영향을 줌 (사이드 이펙트)
- 특정 기능만 독립적으로 확장(Scale-Out)하거나 배포할 수 없음
- 새로운 팀원이 시스템 구조를 이해하는 데 수 주가 소요됨

이런 문제들을 해결하기 위해 소프트웨어 설계의 반복적 해결책을 정리한 것이 **아키텍처 패턴(Architecture Pattern)**이다. 패턴은 "이런 상황에서는 이런 구조가 효과적이다"는 경험적 지식의 집합이다.

---

## 1. 주요 아키텍처 패턴 비교

| 패턴 | 핵심 개념 | 어떤 문제를 해결하는가 | 장점 | 단점 | 적합한 상황 |
|------|-----------|----------------------|------|------|-------------|
| **모놀리식** | 단일 배포 단위 | 초기 개발 속도 확보 | 단순, 빠른 초기 개발, 디버깅 용이 | 규모 커지면 확장/배포 어려움 | MVP(최소 기능 제품), 소규모 팀 |
| **SOA** | 서비스 재사용, ESB 중심 | 엔터프라이즈 시스템 통합 | 재사용성, 표준화 | ESB가 병목, 복잡한 거버넌스 | 기존 레거시 시스템 통합 |
| **MSA** | 서비스 독립성, API 통신 | 대규모 시스템의 독립 배포/확장 | 독립 배포/확장, 기술 다양성 | 분산 복잡성 (트레이싱, 트랜잭션) | 대규모 조직, 빈번한 배포 |
| **이벤트 드리븐** | 이벤트 기반 비동기 통신 | 서비스 간 강한 결합 해소 | 느슨한 결합, 확장성 | 흐름 추적 어려움, 디버깅 난이도 | 실시간 처리, IoT, 알림 |
| **헥사고날** | 포트/어댑터로 외부 격리 | 비즈니스 로직과 인프라의 강한 결합 | 테스트 용이, 인프라 교체 유연 | 초기 설계 비용 높음 | 도메인 복잡도 높은 시스템 |
| **CQRS** | 읽기/쓰기 모델 분리 | 읽기와 쓰기의 성능 요구가 다른 경우 | 각각 독립 최적화 가능 | 두 모델 간 동기화 복잡 | 읽기/쓰기 비율이 극단적 (읽기 90%+) |

## 2. SOA vs MSA

### SOA (Service-Oriented Architecture)

**SOA**는 2000년대 대기업에서 레거시 시스템들을 통합하기 위해 사용된 아키텍처다. 핵심 요소는 **ESB(Enterprise Service Bus)**로, 모든 서비스 간 통신이 이 중앙 버스를 경유한다.

**ESB(Enterprise Service Bus)**는 서비스 간 메시지를 중계하는 미들웨어다. 메시지 변환(XML→JSON), 라우팅, 프로토콜 변환 등을 담당한다.

```
SOA (Service-Oriented Architecture)
┌─────────────────────────────────────┐
│           ESB (Enterprise Service Bus)           │
│  ┌───────┐  ┌───────┐  ┌───────┐  │
│  │서비스A │  │서비스B │  │서비스C │  │
│  │(공유DB)│  │(공유DB)│  │(공유DB)│  │
│  └───────┘  └───────┘  └───────┘  │
└─────────────────────────────────────┘

MSA (Microservices Architecture)
┌──────┐  ┌──────┐  ┌──────┐
│서비스A│  │서비스B│  │서비스C│
│ [DB] │  │ [DB] │  │ [DB] │
└──┬───┘  └──┬───┘  └──┬───┘
   └─── API Gateway / Mesh ───┘
```

| 구분 | SOA | MSA |
|------|-----|-----|
| 통신 | ESB (중앙 집중) → ESB가 병목이 되면 전체 시스템 영향 | API Gateway / 직접 통신 → 서비스별 독립 |
| 데이터 | 공유 DB 허용 → 스키마 변경 시 모든 서비스에 영향 | 서비스별 독립 DB → 스키마 독립 |
| 서비스 크기 | 비교적 큼 (하나의 서비스가 여러 비즈니스 기능 포함) | 작고 집중적 (하나의 서비스가 하나의 비즈니스 기능) |
| 프로토콜 | SOAP/XML 중심 (메시지 오버헤드 큼) | REST/gRPC/이벤트 (경량) |
| 거버넌스 | 중앙 집중 (ESB 팀이 통신 규칙 관리) | 분산 자율 (각 팀이 자체 결정) |

## 3. 헥사고날 아키텍처 (포트와 어댑터)

### 왜 헥사고날 아키텍처가 필요한가

일반적인 계층형 아키텍처(Controller → Service → Repository)에서는 비즈니스 로직이 DB 기술(JPA, MyBatis)이나 HTTP 프레임워크(Spring MVC)에 직접 의존한다. DB를 PostgreSQL에서 MongoDB로 교체하면 비즈니스 로직 코드까지 변경해야 하고, 테스트 시에도 실제 DB가 필요하다.

**헥사고날 아키텍처**는 비즈니스 로직(Domain)을 중심에 놓고, 외부 시스템(DB, API, 메시지 큐 등)과의 연결을 **포트(Port, 인터페이스)**와 **어댑터(Adapter, 구현체)**로 분리한다. Alistair Cockburn이 2005년에 제안했다.

```
              ┌─────────────────┐
   REST API ──┤  Inbound Port   │
              │  (인터페이스)    │
   gRPC ──────┤  ┌───────────┐  │──── DB Adapter (PostgreSQL 구현)
              │  │   Domain   │  │
   CLI ───────┤  │   Logic    │  │──── Message Queue Adapter (Kafka 구현)
              │  │ (순수 비즈니스)│  │
   Event ─────┤  Outbound Port  │──── External API Adapter (PG사 연동)
              │  (인터페이스)    │
              └─────────────────┘
```

- **Inbound Port**: 외부에서 도메인으로 들어오는 요청의 인터페이스. 예: `CreateOrderUseCase` 인터페이스
- **Outbound Port**: 도메인에서 외부 시스템을 호출하는 인터페이스. 예: `OrderRepository` 인터페이스
- **Adapter**: 포트의 구체적 구현. 예: `JpaOrderRepository` (PostgreSQL), `MongoOrderRepository` (MongoDB)

**핵심 효과**: 도메인 로직이 인프라에 의존하지 않아, DB를 PostgreSQL에서 MongoDB로 교체해도 도메인 코드는 변경 불필요. Adapter만 교체하면 된다. 테스트 시에도 실제 DB 대신 Mock Adapter를 사용할 수 있어 **테스트 속도와 안정성이 크게 향상**된다.

## 4. CQRS (Command Query Responsibility Segregation)

### 왜 CQRS가 필요한가

**CQRS(Command Query Responsibility Segregation, 명령과 조회의 책임 분리)**는 데이터의 쓰기(Command) 모델과 읽기(Query) 모델을 분리하는 패턴이다.

대부분의 시스템에서 읽기와 쓰기의 비율은 극단적으로 다르다. 이커머스에서 상품 조회(읽기)는 초당 수만 건이지만, 상품 등록(쓰기)은 하루 수백 건이다. 하나의 모델로 양쪽을 모두 처리하면 최적화에 한계가 생긴다.

```
┌──────────┐    Command     ┌──────────┐    동기화    ┌──────────┐
│  Client  │───(쓰기)──────→│ Write DB │───(이벤트)──→│ Read DB  │
│          │───(읽기)─────────────────────────────────→│ (최적화) │
└──────────┘    Query       └──────────┘              └──────────┘
```

| 구분 | Command (쓰기) | Query (읽기) |
|------|----------------|--------------|
| 모델 | 정규화된 도메인 모델 (데이터 중복 최소화) | 비정규화된 뷰 모델 (조회에 최적화, JOIN 불필요) |
| DB | RDB (ACID 트랜잭션 보장) | NoSQL/캐시 (읽기 최적화, 수평 확장 용이) |
| 확장 | 쓰기 부하에 맞게 확장 | 읽기 부하에 맞게 **독립적으로** 확장 |

### CQRS + Event Sourcing 조합

**Event Sourcing(이벤트 소싱)**은 데이터의 현재 상태를 저장하는 대신, 상태를 변경한 모든 이벤트를 순서대로 저장하는 패턴이다. 은행 통장의 거래 내역을 생각하면 이해하기 쉽다: 현재 잔액(상태)만 저장하는 것이 아니라, 입금 100만원, 출금 30만원, 입금 10만원 등 모든 거래 이벤트를 저장하고, 이벤트를 순서대로 재생하면 현재 잔액을 계산할 수 있다.

CQRS와 Event Sourcing을 조합하면:

- **쓰기 측**: 상태 변화를 이벤트로 **Event Store**에 적재. Event Store는 이벤트를 시간순으로 저장하는 특화된 저장소다.
- **읽기 측**: 이벤트를 **Projection(투영)**하여 Read Model 구성. Projection은 이벤트 스트림을 읽어서 조회에 최적화된 형태로 변환하는 과정이다.

| 장점 | 단점 |
|------|------|
| 완전한 감사 로그 (모든 상태 변화 기록) | 최종 일관성(Eventual Consistency) — Write 직후 Read에 반영되지 않을 수 있음 |
| 시점 복원 가능 (특정 시점의 상태를 이벤트 재생으로 복원) | 구현 복잡성 증가 (Event Store, Projection 등 추가 인프라 필요) |
| 읽기/쓰기 독립 최적화 | 이벤트 스키마 변경(진화)이 어려움 |

## 5. 패턴 선택 가이드

```
팀 규모 < 10명, 도메인 단순           → 모놀리식
엔터프라이즈 레거시 통합 필요          → SOA
대규모 트래픽, 빈번한 배포 (일 수십 회) → MSA
실시간 데이터, 느슨한 결합 필요        → 이벤트 드리븐
도메인 복잡, 테스트 중시              → 헥사고날
읽기/쓰기 비율 극단적 (읽기 90%+)    → CQRS
```

> 하나의 시스템에 여러 패턴을 **혼합 적용**하는 것이 실무의 일반적 접근이다. 예를 들어, 전체 시스템은 MSA로 구성하되, 결제 서비스 내부는 헥사고날 아키텍처를, 주문 조회는 CQRS를 적용할 수 있다.

## 6. 실무 팁

| 팁 | 설명 |
|-----|------|
| **모놀리식 우선 (Monolith First)** | 처음부터 MSA를 도입하지 말고, 모놀리식에서 시작하여 필요 시 분리. Martin Fowler가 제안한 전략으로, 도메인 경계가 불명확한 초기에 MSA로 시작하면 잘못된 경계로 분리할 위험이 크다 (출처: Martin Fowler, "MonolithFirst", 2015). |
| **Strangler Fig 패턴** | 레거시 시스템을 점진적으로 MSA로 전환하는 전략. 새로운 기능은 MSA로 구현하고, 기존 기능을 하나씩 마이그레이션한다. 무화과나무(Strangler Fig)가 숙주 나무를 천천히 감싸며 대체하는 것에서 이름을 따왔다. |
| **Conway의 법칙** | "시스템 구조는 그것을 설계하는 조직의 커뮤니케이션 구조를 반영한다" (Melvin Conway, 1967). 아키텍처 전환 시 팀 구조도 함께 재편해야 효과적이다. |
| **비용 인식** | MSA 전환 시 분산 트레이싱, 로깅, 서비스 메시 등 운영 비용이 3~5배 증가할 수 있다 (출처: ThoughtWorks Technology Radar, "Microservices Envy" 경고). 서비스 수가 적을 때는 모놀리식이 총 비용이 낮다. |

---

## 참고문헌 (References)

- [Microservices - Martin Fowler](https://martinfowler.com/articles/microservices.html)
- [Pattern: Monolithic Architecture - microservices.io](https://microservices.io/patterns/monolithic.html)
- [CQRS Pattern - Microsoft Azure Architecture](https://learn.microsoft.com/en-us/azure/architecture/patterns/cqrs)
- [Hexagonal Architecture - Alistair Cockburn](https://alistair.cockburn.us/hexagonal-architecture/)
- [The Twelve-Factor App](https://12factor.net/)
- [Event Sourcing - Martin Fowler](https://martinfowler.com/eaaDev/EventSourcing.html)
