# 아키텍처 설계 솔루션 (Q50 ~ Q64)

> 아키텍처 패턴, MSA, 이벤트 드리븐, 분산 시스템 패턴, 시스템 설계 실전에 대한 개념 정리와 풀이

---

## 목차

- [1. 아키텍처 패턴](#1-아키텍처-패턴)
  - [1.1 모놀리식 vs MSA](#11-모놀리식-vs-msa)
  - [1.2 3티어 아키텍처](#12-3티어-아키텍처)
  - [1.3 멀티테넌시](#13-멀티테넌시)
  - [1.4 Cell-Based Architecture](#14-cell-based-architecture)
- [2. MSA 핵심 개념](#2-msa-핵심-개념)
  - [2.1 API Gateway와 BFF](#21-api-gateway와-bff)
  - [2.2 Strangler Fig 패턴](#22-strangler-fig-패턴)
- [3. 이벤트 드리븐 아키텍처](#3-이벤트-드리븐-아키텍처)
  - [3.1 EDA 구성 요소와 패턴](#31-eda-구성-요소와-패턴)
  - [3.2 Fan-out 전략](#32-fan-out-전략)
- [4. 분산 시스템 패턴](#4-분산-시스템-패턴)
  - [4.1 서킷 브레이커](#41-서킷-브레이커)
  - [4.2 백프레셔](#42-백프레셔)
  - [4.3 멱등성](#43-멱등성)
  - [4.4 SAGA 패턴](#44-saga-패턴)
- [5. 시스템 설계 실전](#5-시스템-설계-실전)
  - [5.1 URL Shortener](#51-url-shortener)
  - [5.2 실시간 채팅 시스템](#52-실시간-채팅-시스템)
  - [5.3 뉴스 피드 시스템](#53-뉴스-피드-시스템)
  - [5.4 대규모 알림 시스템](#54-대규모-알림-시스템)
  - [5.5 결제 시스템](#55-결제-시스템)
  - [5.6 Rate Limiter](#56-rate-limiter)

---

## 1. 아키텍처 패턴

### 1.1 모놀리식 vs MSA

> 관련 문제: [Q50](../questions/05_architecture.md#q50-모놀리식-아키텍처와-마이크로서비스-아키텍처msa를-비교하시오)

#### 핵심 개념

**모놀리식 아키텍처**는 모든 기능이 하나의 코드베이스, 하나의 배포 단위로 구성된 전통적인 방식이다. **마이크로서비스 아키텍처(MSA)**는 각 비즈니스 기능을 독립적인 서비스로 분리하여 개별 배포, 확장, 운영하는 방식이다.

#### 비교 핵심

| 관점 | 모놀리식 | MSA |
|------|----------|-----|
| 배포 | 전체 재배포 | 서비스별 독립 배포 |
| 데이터 | 공유 DB | 서비스별 DB (Database per Service) |
| 확장 | 전체 수평 확장 | 서비스 단위 확장 |
| 장애 | 전파 범위 넓음 | 격리 가능 (Fault Isolation) |
| 복잡도 | 운영 단순 / 코드 복잡 | 운영 복잡 / 코드 단순 |

#### Conway's Law

조직 구조와 시스템 아키텍처는 상호 반영 관계에 있다. MSA를 성공시키려면 **Inverse Conway Maneuver** - 원하는 아키텍처에 맞게 조직을 먼저 변경하는 전략이 필요하다. Two-pizza 팀 규모의 크로스펑셔널 팀이 각 서비스를 소유하는 구조가 적합하다.

> 참고: [3티어 아키텍처](../system_design/04_three_tier_architecture.md) - 계층 분리 원칙

---

### 1.2 3티어 아키텍처

> 관련 문제: [Q51](../questions/05_architecture.md#q51-3티어-아키텍처를-설명하고-aws에서-구현하는-방법을-서술하시오)

#### 핵심 개념

애플리케이션을 3개의 논리적 계층으로 분리하는 패턴이다.

1. **Presentation Tier**: 사용자 인터페이스, 웹 서버 (Public Subnet)
2. **Application Tier**: 비즈니스 로직, API 서버 (Private Subnet)
3. **Data Tier**: 데이터 저장/관리 (Isolated Private Subnet)

#### Security Group 체이닝

AWS에서 각 계층 간 통신을 IP가 아닌 **Security Group ID를 소스로 참조**하여 관리한다. 이를 통해 IP 변경에 영향받지 않는 유지보수 용이한 보안 규칙을 구성한다.

```
SG-Web(0.0.0.0/0:443) → SG-App(SG-Web:8080) → SG-DB(SG-App:3306)
```

> 상세 설계: [3티어 아키텍처 상세](../system_design/04_three_tier_architecture.md)

---

### 1.3 멀티테넌시

> 관련 문제: [Q56](../questions/05_architecture.md#q56-멀티테넌시multi-tenancy-아키텍처의-유형과-선택-기준을-설명하시오)

#### 3가지 격리 모델

| 모델 | 격리 수준 | 비용 | 적합 대상 |
|------|-----------|------|-----------|
| **Pool** (Shared Everything) | 낮음 (Row-Level) | 최저 | 소규모 SaaS, 수천 테넌트 |
| **Bridge** (Shared DB, Separate Schema) | 중간 (Schema-Level) | 중간 | 산업별 규제, 수백 테넌트 |
| **Silo** (Separate DB) | 높음 (DB-Level) | 최고 | 금융/의료, 엔터프라이즈 |

실무에서는 **하이브리드 전략** - 일반 테넌트는 Pool, 프리미엄 테넌트는 Silo - 을 적용하는 **Tier-based Isolation**이 권장된다.

---

### 1.4 Cell-Based Architecture

> 관련 문제: [Q58](../questions/05_architecture.md#q58-cell-based-architecture를-설명하고-장점을-서술하시오)

#### 핵심 개념

시스템 전체 스택(LB + App + Cache + DB)을 독립적인 **Cell** 단위로 복제하고, **Cell Router**가 사용자/테넌트를 특정 Cell로 라우팅하는 패턴이다.

#### Blast Radius 제한

Cell 1이 장애를 겪어도 Cell 2, 3은 영향 없음 → 전체 사용자의 1/N만 영향을 받는다. 이는 대규모 시스템의 **장애 격리(Fault Isolation)**에 매우 효과적이다.

- Cell 단위 Canary 배포로 안전한 릴리스
- 새 Cell 추가로 수평 확장
- Cross-Cell 통신은 최소화가 원칙

> 참고: [대규모 트래픽 처리](../system_design/06_large_scale_traffic.md) - 확장성 전략과 연계

---

## 2. MSA 핵심 개념

### 2.1 API Gateway와 BFF

> 관련 문제: [Q53](../questions/05_architecture.md#q53-api-gateway-패턴의-역할과-구현-시-고려사항을-설명하시오)

#### API Gateway의 역할

클라이언트와 백엔드 마이크로서비스 사이의 **단일 진입점**으로, 다음 공통 관심사(Cross-cutting Concerns)를 처리한다.

- **요청 라우팅**: URL 패턴 기반 서비스 라우팅
- **인증/인가**: JWT, OAuth2 토큰 검증을 일괄 처리
- **Rate Limiting**: 클라이언트별/API별 호출량 제한 → [Rate Limiter 설계](#56-rate-limiter) 참고
- **프로토콜 변환**: 외부 REST ↔ 내부 gRPC
- **캐싱**: 반복 요청 캐싱으로 백엔드 부하 경감
- **응답 집계(Aggregation)**: 여러 서비스 응답을 병합

#### BFF (Backend for Frontend)

클라이언트 유형별(모바일, 웹, 파트너) 전용 API Gateway를 두어, 각 클라이언트에 최적화된 API를 제공하는 패턴이다. 모바일은 데이터를 최소화하고, 웹은 풍부한 데이터를 반환하는 등 차별화가 가능하다.

#### 주의사항

- API Gateway에 **비즈니스 로직을 넣지 말 것** (라우팅/공통관심사만)
- **SPOF 방지**: 다중 AZ 배포, 헬스체크 필수
- 게이트웨이 자체가 병목이 되지 않도록 수평 확장 설계

> 참고: [대규모 트래픽 처리](../system_design/06_large_scale_traffic.md) - 트래픽 관리와 API Gateway

---

### 2.2 Strangler Fig 패턴

> 관련 문제: [Q55](../questions/05_architecture.md#q55-strangler-fig-패턴을-활용한-모놀리스에서-msa로의-전환-전략을-설명하시오)

#### 점진적 전환 전략

모놀리스를 한 번에 교체하는 빅뱅 마이그레이션 대신, **점진적으로 기능을 새 서비스로 이관**하는 패턴이다. 교살자 무화과나무가 숙주 나무를 서서히 대체하는 것에서 유래했다.

**5단계 프로세스:**
1. **라우터 배치**: 모놀리스 앞에 API Gateway/Reverse Proxy 배치
2. **기능 식별**: DDD의 Bounded Context로 분리 경계 식별
3. **새 서비스 구축**: 식별된 기능을 독립 서비스로 개발 (독립 DB)
4. **트래픽 전환**: Canary 방식으로 점진 전환 (5% → 25% → 100%)
5. **레거시 제거**: 모놀리스에서 해당 코드 제거, 다음 기능 반복

#### 우선순위 기준

- 변경 빈도 높은 모듈 → 배포 독립성 효과 극대화
- 결합도 낮은 모듈 → 분리 비용 최소화
- 확장 요구 상이한 모듈 → 독립 확장 필요성

> 참고: [모놀리식 vs MSA](#11-모놀리식-vs-msa) - MSA 전환 판단 기준

---

## 3. 이벤트 드리븐 아키텍처

### 3.1 EDA 구성 요소와 패턴

> 관련 문제: [Q52](../questions/05_architecture.md#q52-이벤트-드리븐-아키텍처eda의-개념과-구성-요소를-설명하시오)

#### 핵심 구성 요소

- **Producer**: 이벤트(상태 변화 알림)를 발행하는 컴포넌트
- **Broker**: 이벤트를 중개/라우팅하는 인프라 (Kafka, SNS, EventBridge)
- **Consumer**: 이벤트를 수신하고 처리하는 컴포넌트

#### EDA 패턴 유형

| 패턴 | 특징 | 사용 사례 |
|------|------|-----------|
| **Pub/Sub** | 1:N 발행/구독, 느슨한 결합 | SNS+SQS, 알림 시스템 |
| **Event Streaming** | 영속적 스트림, 재생(replay) 가능 | Kafka, Kinesis, 로그 분석 |
| **Event Sourcing** | 상태 변화 이벤트 시퀀스를 저장 | 결제/금융 감사 추적 |

Event Sourcing은 현재 상태를 직접 저장하지 않고, **이벤트 시퀀스를 재생하여 현재 상태를 도출**한다. CQRS(Command Query Responsibility Segregation)와 함께 사용하면 읽기/쓰기 최적화를 독립적으로 할 수 있다.

> 참고: [SAGA 패턴](#44-saga-패턴) - EDA 기반 분산 트랜잭션

---

### 3.2 Fan-out 전략

> 관련 문제: [Q61](../questions/05_architecture.md#q61-뉴스-피드-시스템facebookinstagram-수준을-설계하시오)

#### Fan-out on Write vs Fan-out on Read

| 전략 | 동작 | 장점 | 단점 |
|------|------|------|------|
| **Fan-out on Write** (Push) | 게시물 작성 시 팔로워 피드에 Push | 읽기 빠름 | 셀럽 → 쓰기 폭발 |
| **Fan-out on Read** (Pull) | 피드 조회 시 팔로워 게시물 Pull | 쓰기 부하 없음 | 읽기 느림 |
| **하이브리드** | 일반 Push + 셀럽 Pull | 균형 | 구현 복잡 |

실무에서는 **팔로워 수 임계값**(예: 10,000)을 기준으로 Push/Pull을 결정하는 하이브리드 전략을 사용한다. 피드 캐시에는 **Redis Sorted Set**을 사용하여 시간순/랭킹순 정렬을 효율적으로 처리한다.

> 참고: [대규모 트래픽 처리](../system_design/06_large_scale_traffic.md) - 캐싱 전략, 데이터 분산

---

## 4. 분산 시스템 패턴

### 4.1 서킷 브레이커

> 관련 문제: [Q54](../questions/05_architecture.md#q54-서킷-브레이커-패턴을-설명하고-분산-시스템에서의-적용-방안을-서술하시오)

#### 상태 전이 모델

```
[CLOSED] ──실패 임계 초과──→ [OPEN] ──타임아웃──→ [HALF-OPEN]
   ↑                                                  │
   └──────────── 성공 ──────────────────────────────────┘
                                            실패 → [OPEN] 복귀
```

| 상태 | 동작 |
|------|------|
| Closed | 정상 호출, 실패 카운팅 |
| Open | 즉시 실패 반환 (Fail Fast), 백엔드 부하 차단 |
| Half-Open | 제한적 테스트 호출, 성공/실패에 따라 상태 결정 |

#### 구현 수준

- **애플리케이션 레벨**: Resilience4j (Java), Polly (.NET)
- **인프라 레벨**: Istio Service Mesh의 Outlier Detection

#### Fallback 전략

Open 상태에서 캐시된 이전 응답, 대체 서비스 우회, 또는 기능 축소(Graceful Degradation)로 사용자 경험을 유지한다. **Bulkhead 패턴**과 병행하여 스레드풀/커넥션풀을 격리하면 더욱 견고한 시스템을 구축할 수 있다.

> 참고: [백프레셔](#42-백프레셔) - 과부하 방지 메커니즘과 연계

---

### 4.2 백프레셔

> 관련 문제: [Q57](../questions/05_architecture.md#q57-백프레셔backpressure-메커니즘을-설명하고-시스템-설계에-적용하는-방안을-서술하시오)

#### 핵심 개념

소비자(Consumer)가 처리 능력 이상의 부하를 받지 않도록, **생산자(Producer)에게 속도 조절 신호를 보내는 메커니즘**이다.

#### 4가지 적용 방안

1. **메시지 큐 버퍼링**: SQS/Kafka가 버퍼 역할, Consumer가 Pull 방식으로 자체 속도 처리
2. **Rate Limiting**: API Gateway에서 입구 제한 → [Rate Limiter 설계](#56-rate-limiter) 참고
3. **로드 셰딩(Load Shedding)**: 용량 초과 시 저우선순위 요청을 의도적으로 버림
4. **Reactive Streams**: `Subscription.request(n)`으로 Consumer가 처리 가능량 선언 (Reactor, RxJava)

각 계층(API GW → Queue → Worker → DB)에서 백프레셔를 적용하여 **다층 방어(Defense in Depth)**를 구성하는 것이 핵심이다.

> 참고: [대규모 트래픽 처리](../system_design/06_large_scale_traffic.md) - 트래픽 폭증 대응

---

### 4.3 멱등성

> 관련 문제: [Q62](../questions/05_architecture.md#q62-대규모-알림-시스템일-10억-건을-설계하시오), [Q63](../questions/05_architecture.md#q63-결제-시스템을-설계할-때-고려해야-할-아키텍처적-요소를-서술하시오)

#### 핵심 개념

동일한 요청을 여러 번 수행해도 **결과가 동일한** 성질이다. 분산 시스템에서 네트워크 재시도, 메시지 중복 전달 등으로 인한 부작용을 방지하는 핵심 원칙이다.

#### 구현 방법

```
요청: POST /payments, Header: Idempotency-Key: uuid-abc-123

1. Redis SETNX idempotency:{key} → 성공: 신규 요청 → 처리
2. 실패(이미 존재): 중복 요청 → 이전 결과 반환
3. TTL 설정 (24h)으로 메모리 관리
```

- **결제 시스템**: Idempotency Key로 이중 결제 방지
- **알림 시스템**: notification_id 기반 중복 발송 방지
- **메시지 큐**: Consumer의 멱등한 처리로 at-least-once 전달 보장

---

### 4.4 SAGA 패턴

> 관련 문제: [Q63](../questions/05_architecture.md#q63-결제-시스템을-설계할-때-고려해야-할-아키텍처적-요소를-서술하시오)

#### 핵심 개념

MSA 환경에서 **여러 서비스에 걸친 비즈니스 트랜잭션**을 관리하는 패턴이다. 전통적인 2PC(Two-Phase Commit) 대신, 각 서비스의 로컬 트랜잭션과 보상 트랜잭션(Compensating Transaction)을 조합하여 **최종 일관성(Eventual Consistency)**을 보장한다.

#### 두 가지 방식

| 방식 | 특징 | 장점 | 단점 |
|------|------|------|------|
| **Choreography** | 이벤트 기반, 각 서비스가 자율 반응 | 느슨한 결합 | 흐름 추적 어려움 |
| **Orchestration** | 중앙 Orchestrator가 흐름 조율 | 흐름 명확 | Orchestrator 의존 |

#### 보상 트랜잭션 예시 (결제 SAGA)

```
정상: 주문생성 → 결제처리 → 재고차감 → 배송시작
실패: 재고차감 실패 → 결제취소(보상) → 주문취소(보상)
```

> 상세: [스토리지/DB 솔루션](../solutions/03_storage_db.md) - 분산 트랜잭션, SAGA 패턴 심화

---

## 5. 시스템 설계 실전

### 5.1 URL Shortener

> 관련 문제: [Q59](../questions/05_architecture.md#q59-url-shortener를-설계하시오)

#### 설계 핵심

- **단축 키 생성**: Base62 인코딩 (7자리 = 62^7 = 약 3.5조 조합)
- **생성 방식**: Hash, Auto-increment Counter, KGS(Key Generation Service) 중 선택
- **읽기 중심 시스템**: 읽기:쓰기 = 100:1 → 캐싱이 핵심

#### 아키텍처 흐름

```
쓰기: Client → API → KGS(키생성) → DynamoDB 저장 + Redis 캐시
읽기: Client → CloudFront(캐시) → ALB → API → Redis → DynamoDB → 301 Redirect
```

- **301 vs 302**: 301(영구) → 브라우저 캐싱 효율, 302(임시) → 클릭 통계 수집 가능
- **DynamoDB**: PK=short_key, 높은 읽기 처리량, TTL로 만료 관리
- **CloudFront**: 전 세계 엣지에서 캐싱하여 지연 최소화

> 참고: [대규모 트래픽 처리](../system_design/06_large_scale_traffic.md) - 캐싱 전략, CDN

---

### 5.2 실시간 채팅 시스템

> 관련 문제: [Q60](../questions/05_architecture.md#q60-실시간-채팅-시스템카카오톡-수준을-설계하시오)

#### 설계 핵심

| 요소 | 기술 선택 | 이유 |
|------|-----------|------|
| 실시간 통신 | WebSocket | 양방향, 저지연, 저오버헤드 |
| 메시지 ID | Snowflake ID | 시간순 정렬 보장, 분산 고유성 |
| 메시지 저장 | Cassandra | 쓰기 최적화, 시간순 범위 쿼리 |
| 메시지 전달 | Kafka + Fan-out Service | 신뢰성 있는 비동기 전달 |

#### Fan-out 흐름

```
Sender → Chat Server → Kafka → Fan-out Service
  ├── 온라인 유저: WebSocket으로 실시간 전달
  └── 오프라인 유저: Push Notification(FCM/APNs)
```

- **Connection Registry**: Redis에 `userId → chatServerIP` 매핑으로 메시지 라우팅
- **메시지 순서**: 같은 채팅방 메시지는 같은 Kafka 파티션에 배치
- **읽음 확인**: 각 멤버의 `lastReadMessageId`를 비교하여 읽은 인원 수 계산

> 참고: [이벤트 드리븐 아키텍처](#31-eda-구성-요소와-패턴) - Pub/Sub, Streaming 패턴

---

### 5.3 뉴스 피드 시스템

> 관련 문제: [Q61](../questions/05_architecture.md#q61-뉴스-피드-시스템facebookinstagram-수준을-설계하시오)

#### 설계 핵심

- **Fan-out 하이브리드**: 일반 유저(팔로워 < 10K) → Push, 셀럽(>= 10K) → Pull
- **Redis Sorted Set**: `feed:{userId}`에 postId를 score(timestamp)로 저장
- **랭킹**: 시간순 + ML 기반 개인화 (친밀도, 인터랙션 예측 등)

#### 피드 조회 흐름

```
1. Redis에서 Push된 postId 목록 조회 (ZREVRANGE)
2. 팔로우한 셀럽의 최신 게시물 Pull
3. 병합 + 랭킹 정렬
4. Post 상세 정보 조회 (Cache → DB)
```

- **비활성 유저**: Fan-out 대상 제외, 로그인 시 Pull로 피드 구성
- **캐시 관리**: 유저당 최신 500개만 유지 (ZREMRANGEBYRANK)

> 참고: [Fan-out 전략](#32-fan-out-전략) - Push/Pull 비교 상세

---

### 5.4 대규모 알림 시스템

> 관련 문제: [Q62](../questions/05_architecture.md#q62-대규모-알림-시스템일-10억-건을-설계하시오)

#### 설계 핵심 (일 10억 건, 피크 ~58K TPS)

**4대 핵심 메커니즘:**

1. **우선순위 큐**: High(결제/보안) / Medium(소셜/주문) / Low(마케팅) 분리
2. **멱등성**: Redis SETNX로 notification_id 기반 중복 발송 방지 → [멱등성](#43-멱등성) 참고
3. **Rate Limiting**: 사용자별/채널별/글로벌 호출량 제한 → [Rate Limiter](#56-rate-limiter) 참고
4. **DLQ (Dead Letter Queue)**: 최대 재시도 초과 시 DLQ로 이동, 모니터링 + 수동 재처리

#### 아키텍처

```
알림 API → Validation → 우선순위 큐(SQS/Kafka)
  → Worker(멱등성 체크 → 사용자 설정 → 템플릿 → 채널 라우팅)
    → Push(FCM/APNs) / SMS(Twilio) / Email(SES)
    → 실패 시 Exponential Backoff 재시도 → 최종 실패 → DLQ
```

> 참고: [대규모 트래픽 처리](../system_design/06_large_scale_traffic.md) - Auto Scaling, 큐 기반 아키텍처

---

### 5.5 결제 시스템

> 관련 문제: [Q63](../questions/05_architecture.md#q63-결제-시스템을-설계할-때-고려해야-할-아키텍처적-요소를-서술하시오)

#### 5대 핵심 아키텍처 요소

| 요소 | 목적 |
|------|------|
| **멱등성** | Idempotency Key로 이중 결제 방지 |
| **상태 머신** | CREATED→PROCESSING→AUTHORIZED→CAPTURED→SETTLED 명시적 전이 |
| **WAL** | 트랜잭션 전 로그 기록, 크래시 시 복구 근거 |
| **Reconciliation** | 내부 DB vs PG사 데이터 일일 대사, 불일치 탐지 |
| **SAGA** | MSA 환경 분산 트랜잭션, 보상 트랜잭션으로 일관성 보장 |

#### 핵심 원칙

> "돈은 절대 잃어버려서는 안 된다" - 정확성과 일관성이 최우선

- PG 응답 없음 → UNKNOWN 상태 → 비동기 확인
- 부동소수점 사용 금지 → 정수(최소 화폐 단위) 사용
- PCI DSS 준수: 카드 정보 토큰화
- 모든 이벤트 불변 로그 저장 (감사 추적)

> 상세: [스토리지/DB 솔루션 - SAGA](../solutions/03_storage_db.md) - 분산 트랜잭션 심화
> 참고: [멱등성](#43-멱등성), [SAGA 패턴](#44-saga-패턴)

---

### 5.6 Rate Limiter

> 관련 문제: [Q64](../questions/05_architecture.md#q64-rate-limiter를-설계하시오)

#### 주요 알고리즘 비교

| 알고리즘 | 특징 | 버스트 허용 | 메모리 |
|----------|------|------------|--------|
| **Token Bucket** | 토큰 소비 방식, 버스트+평균 제한 | O | 낮음 |
| **Sliding Window Log** | 요청 시각 기록, 정확한 윈도우 | X | 높음 |
| **Sliding Window Counter** | 이전/현재 윈도우 비율 계산 | X | 낮음 |

#### 분산 환경 구현 (Redis)

**Token Bucket**: Redis Lua Script로 토큰 리필 + 소비를 원자적으로 처리
**Fixed Window Counter**: `INCR key` + `EXPIRE key 60`의 단순 조합

```
key = "rate_limit:{userId}:{minute}"
INCR key → count == 1이면 EXPIRE key 60 → count > limit이면 429
```

#### 설계 포인트

- **다중 레벨 제한**: IP → User → API → 글로벌 (계층적)
- **응답 헤더**: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `Retry-After`
- **Race Condition**: Redis Lua Script로 원자적 연산 보장
- **Graceful Degradation**: Redis 장애 시 로컬 Rate Limiter로 폴백

> 참고: [백프레셔](#42-백프레셔) - Rate Limiting은 백프레셔 메커니즘의 일부
> 참고: [API Gateway](#21-api-gateway와-bff) - Gateway 레벨 Rate Limiting 적용

---

## 참고 자료 링크

| 주제 | 링크 |
|------|------|
| 3티어 아키텍처 상세 | [../system_design/04_three_tier_architecture.md](../system_design/04_three_tier_architecture.md) |
| 대규모 트래픽 처리 | [../system_design/06_large_scale_traffic.md](../system_design/06_large_scale_traffic.md) |
| 스토리지/DB (SAGA, 분산 트랜잭션) | [../solutions/03_storage_db.md](../solutions/03_storage_db.md) |
