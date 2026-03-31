# 아키텍처 설계 문제 (Q50 ~ Q64)

> 클라우드 아키텍처 설계, MSA, 이벤트 드리븐, 분산 시스템 패턴, 시스템 설계 실전 문제

---

## 초급

### Q50. 모놀리식 아키텍처와 마이크로서비스 아키텍처(MSA)를 비교하시오.

**키워드**: 배포, DB, 확장, 장애 전파, 복잡도, Conway's Law

<details><summary><b>답안 보기</b></summary>

#### 비교표

| 구분 | 모놀리식 | MSA |
|------|----------|-----|
| **배포** | 전체 재배포 (단일 빌드 아티팩트) | 서비스별 독립 배포 |
| **DB** | 단일 공유 DB | 서비스별 독립 DB (Database per Service) |
| **확장** | 전체 수평 확장만 가능 | 서비스 단위 개별 확장 가능 |
| **장애 전파** | 하나의 장애가 전체 시스템에 영향 | 장애 격리 가능 (Fault Isolation) |
| **복잡도** | 코드 복잡도 ↑, 운영 복잡도 ↓ | 코드 복잡도 ↓, 운영 복잡도 ↑ |
| **통신** | In-process (함수 호출) | Inter-process (HTTP/gRPC/메시징) |
| **트랜잭션** | ACID 보장 용이 | 분산 트랜잭션 필요 (SAGA 등) |
| **팀 구조** | 기능별 팀 (프론트/백엔드/DB) | 서비스별 크로스펑셔널 팀 |

#### Conway's Law

> "시스템 구조는 그것을 설계하는 조직의 커뮤니케이션 구조를 따른다."

- 모놀리식: 조직이 하나의 큰 팀으로 구성되면 자연스럽게 모놀리식으로 수렴
- MSA: 독립적인 소규모 팀(Two-pizza team)이 각자 서비스를 소유할 때 적합
- **Inverse Conway Maneuver**: 원하는 아키텍처에 맞게 조직 구조를 먼저 변경하는 전략

#### MSA 전환 판단 기준

- 팀 규모가 10명 이상으로 성장할 때
- 배포 주기가 서비스별로 상이할 때
- 특정 모듈만 독립적으로 확장해야 할 때
- 초기 스타트업에서는 모놀리식 → 성장에 따라 점진적 MSA 전환 권장

</details>

---

### Q51. 3티어 아키텍처를 설명하고, AWS에서 구현하는 방법을 서술하시오.

**키워드**: Presentation/Application/Data Tier, Security Group 체이닝

<details><summary><b>답안 보기</b></summary>

#### 3티어 아키텍처 구성

```
┌─────────────────────────────────────┐
│  Presentation Tier (프레젠테이션)     │
│  - 사용자 인터페이스 / 웹 서버       │
│  - 정적 콘텐츠, SSL 처리            │
├─────────────────────────────────────┤
│  Application Tier (애플리케이션)      │
│  - 비즈니스 로직 처리                │
│  - API 서버, 인증/인가               │
├─────────────────────────────────────┤
│  Data Tier (데이터)                  │
│  - 데이터 저장 및 관리               │
│  - RDB, NoSQL, 캐시                 │
└─────────────────────────────────────┘
```

#### AWS 구현

| 계층 | AWS 서비스 | 서브넷 |
|------|-----------|--------|
| Presentation | CloudFront + ALB + EC2/ECS (Nginx) | Public Subnet |
| Application | EC2/ECS/Lambda (API Server) | Private Subnet |
| Data | RDS/Aurora/DynamoDB + ElastiCache | Private Subnet (Isolated) |

#### Security Group 체이닝

```
Internet → [SG-Web: 0.0.0.0/0:443]
              ↓
         [SG-App: SG-Web:8080]       ← Web SG를 소스로 허용
              ↓
         [SG-DB: SG-App:3306]        ← App SG를 소스로 허용
```

- 각 계층의 SG는 **이전 계층의 SG ID를 소스**로 참조
- IP 기반이 아닌 SG 기반 참조로 유지보수 용이
- Data Tier는 인터넷 접근 완전 차단 (IGW/NAT 불필요)

#### 장점

- **관심사 분리**: 각 계층 독립 개발/배포
- **보안 강화**: 계층별 네트워크 격리
- **확장 유연성**: 계층별 독립 스케일링 (ASG 적용)

</details>

---

### Q52. 이벤트 드리븐 아키텍처(EDA)의 개념과 구성 요소를 설명하시오.

**키워드**: Producer/Broker/Consumer, Pub/Sub, Streaming, Event Sourcing

<details><summary><b>답안 보기</b></summary>

#### 개념

이벤트 드리븐 아키텍처(EDA)는 시스템 컴포넌트 간 통신을 **이벤트(상태 변화 알림)**를 통해 비동기적으로 수행하는 아키텍처 패턴이다.

#### 핵심 구성 요소

| 구성 요소 | 역할 | 예시 |
|-----------|------|------|
| **Producer** | 이벤트 발생/발행 | 주문 서비스가 "주문 생성" 이벤트 발행 |
| **Broker** | 이벤트 중개/라우팅 | Kafka, SNS, EventBridge |
| **Consumer** | 이벤트 수신/처리 | 재고 서비스, 알림 서비스 |

#### EDA 패턴 유형

**1. Pub/Sub (발행/구독)**
- Producer가 토픽에 발행, 다수 Consumer가 구독
- 1:N 관계, 느슨한 결합
- AWS SNS + SQS 조합

**2. Event Streaming**
- 이벤트를 영속적 스트림으로 저장
- Consumer가 원하는 시점부터 재생(replay) 가능
- Apache Kafka, Amazon Kinesis

**3. Event Sourcing**
- 상태를 직접 저장하지 않고, **상태 변화 이벤트의 시퀀스**를 저장
- 현재 상태 = 이벤트 시퀀스의 재생(replay) 결과
- 완벽한 감사 추적(Audit Trail) 가능
- CQRS(Command Query Responsibility Segregation)와 함께 사용

#### EDA vs 동기 통신

| 구분 | 동기 (Request/Response) | 비동기 (Event-Driven) |
|------|------------------------|----------------------|
| 결합도 | 강결합 | 느슨한 결합 |
| 가용성 | 호출 대상 다운 시 실패 | Broker가 버퍼링 |
| 확장성 | 호출자 부하 직접 전파 | Consumer 독립 확장 |
| 일관성 | 즉시 일관성 | 최종 일관성 (Eventual) |

</details>

---

## 중급

### Q53. API Gateway 패턴의 역할과 구현 시 고려사항을 설명하시오.

**키워드**: 라우팅, 인증, Rate Limiting, 프로토콜 변환, 캐싱, BFF

<details><summary><b>답안 보기</b></summary>

#### API Gateway의 역할

```
클라이언트 → [API Gateway] → 마이크로서비스들
                 │
    ┌────────────┼────────────────┐
    │            │                │
  라우팅     공통관심사         변환
  - 경로 기반  - 인증/인가       - 프로토콜 변환
  - 버전 관리  - Rate Limiting   - 요청/응답 변환
  - 로드밸런싱 - 로깅/모니터링   - 응답 집계(Aggregation)
               - 캐싱
```

#### 핵심 기능

1. **요청 라우팅**: URL 패턴 기반으로 적절한 백엔드 서비스로 전달
2. **인증/인가**: JWT 검증, OAuth2 토큰 검사를 게이트웨이에서 일괄 처리
3. **Rate Limiting**: 클라이언트별/API별 호출량 제한으로 백엔드 보호
4. **프로토콜 변환**: 외부 REST ↔ 내부 gRPC 변환
5. **캐싱**: 자주 요청되는 응답 캐싱으로 백엔드 부하 경감
6. **응답 집계**: 여러 서비스 응답을 하나로 합쳐서 반환

#### BFF (Backend for Frontend) 패턴

```
Mobile App  → [Mobile BFF]  → 마이크로서비스들
Web App     → [Web BFF]     → 마이크로서비스들
Partner API → [Partner BFF] → 마이크로서비스들
```

- 클라이언트 유형별로 전용 API Gateway를 두는 패턴
- 모바일은 데이터 최소화, 웹은 풍부한 데이터 등 최적화 가능
- 각 BFF 팀이 프론트엔드 팀과 긴밀 협업

#### 구현 시 고려사항

- **단일 장애점(SPOF)**: 다중 AZ 배포 + 헬스체크 필수
- **성능 병목**: 게이트웨이 자체가 병목이 되지 않도록 수평 확장
- **복잡도 관리**: 비즈니스 로직은 넣지 말 것 (라우팅/공통관심사만)
- **AWS 구현**: Amazon API Gateway, Kong, Envoy, NGINX

</details>

---

### Q54. 서킷 브레이커 패턴을 설명하고, 분산 시스템에서의 적용 방안을 서술하시오.

**키워드**: Closed/Open/Half-Open, Fallback, Resilience4j, Istio

<details><summary><b>답안 보기</b></summary>

#### 개념

서킷 브레이커는 **외부 서비스 호출 실패가 연쇄적으로 전파되는 것을 방지**하는 패턴이다. 전기 회로의 차단기처럼, 실패율이 임계값을 초과하면 호출을 차단한다.

#### 상태 전이

```
        성공률 정상
    ┌──────────────┐
    │              │
    ▼              │
 [CLOSED] ──실패 임계 초과──▶ [OPEN]
    ▲                          │
    │                     타임아웃 경과
    │                          │
    │                          ▼
    └───── 성공 ──── [HALF-OPEN]
                          │
                     실패 → [OPEN]으로 복귀
```

| 상태 | 동작 |
|------|------|
| **Closed** | 정상 호출 허용. 실패 횟수 카운팅 |
| **Open** | 모든 호출 즉시 실패 반환 (Fail Fast). 백엔드에 부하 없음 |
| **Half-Open** | 제한된 수의 테스트 호출 허용. 성공 시 Closed, 실패 시 Open |

#### Fallback 전략

- **기본값 반환**: 캐시된 이전 응답 또는 기본 데이터
- **대체 서비스**: 보조 서비스로 우회
- **Graceful Degradation**: 일부 기능 축소 상태로 운영

#### 구현 방법

**1. 애플리케이션 레벨 (Resilience4j)**
```java
CircuitBreakerConfig config = CircuitBreakerConfig.custom()
    .failureRateThreshold(50)        // 실패율 50% 초과 시 Open
    .waitDurationInOpenState(Duration.ofSeconds(30))
    .slidingWindowSize(10)
    .build();
```

**2. 인프라 레벨 (Istio Service Mesh)**
```yaml
apiVersion: networking.istio.io/v1alpha3
kind: DestinationRule
spec:
  trafficPolicy:
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 30s
      baseEjectionTime: 30s
```

#### 분산 시스템 적용 시 고려사항

- **임계값 튜닝**: 서비스 특성에 맞는 실패율/타임아웃 설정
- **모니터링**: 서킷 상태 변화를 메트릭/알림으로 추적
- **멱등성**: Half-Open에서 재시도 시 멱등한 API 설계 필요
- **Bulkhead 패턴**과 병행하여 스레드풀/커넥션풀 격리

</details>

---

### Q55. Strangler Fig 패턴을 활용한 모놀리스에서 MSA로의 전환 전략을 설명하시오.

**키워드**: 라우터 배치, 기능 식별, 새 서비스 구축, 트래픽 전환, 레거시 제거

<details><summary><b>답안 보기</b></summary>

#### 개념

Strangler Fig(교살자 무화과) 패턴은 **레거시 시스템을 점진적으로 새 시스템으로 교체**하는 전략이다. 빅뱅 마이그레이션의 위험을 회피하고, 비즈니스 연속성을 유지하면서 전환한다.

#### 전환 5단계

```
[1단계] 라우터(Facade) 배치
    │   모놀리스 앞에 API Gateway/Reverse Proxy 배치
    │   모든 트래픽이 라우터를 거치도록 구성
    ▼
[2단계] 기능 식별 및 경계 정의
    │   Domain-Driven Design(DDD)의 Bounded Context로 분리 경계 식별
    │   결합도 낮은 모듈부터 우선순위 선정
    ▼
[3단계] 새 마이크로서비스 구축
    │   식별된 기능을 독립 서비스로 개발
    │   독립 DB 구성 (Database per Service)
    │   Anti-Corruption Layer로 데이터 동기화
    ▼
[4단계] 트래픽 점진 전환
    │   라우터에서 해당 기능 트래픽을 새 서비스로 전환
    │   Canary 배포 (5% → 25% → 50% → 100%)
    │   A/B 비교 검증
    ▼
[5단계] 레거시 코드 제거
    │   해당 기능의 모놀리스 코드 제거
    │   데이터 마이그레이션 완료
    └── 다음 기능에 대해 2~5단계 반복
```

#### 핵심 원칙

- **점진적 전환**: 한 번에 하나의 기능만 이관
- **가역성 확보**: 문제 발생 시 즉시 모놀리스로 롤백 가능
- **데이터 동기화**: 전환 기간 중 양방향 데이터 일관성 유지
- **모니터링**: 신규 서비스와 레거시 성능/에러율 실시간 비교

#### 우선순위 선정 기준

1. 변경 빈도가 높은 모듈 (배포 독립성 효과 극대화)
2. 다른 모듈과의 결합도가 낮은 모듈 (분리 비용 최소화)
3. 확장 요구가 상이한 모듈 (독립 확장 필요성)

</details>

---

### Q56. 멀티테넌시(Multi-tenancy) 아키텍처의 유형과 선택 기준을 설명하시오.

**키워드**: Shared Everything, Shared DB Separate Schema, Separate DB

<details><summary><b>답안 보기</b></summary>

#### 멀티테넌시 개념

하나의 소프트웨어 인스턴스가 **여러 고객(테넌트)**에게 동시에 서비스를 제공하는 아키텍처이다. SaaS 서비스의 핵심 설계 요소이다.

#### 3가지 유형

**1. Shared Everything (Pool Model)**
```
[App Instance] → [공유 DB / 공유 스키마]
                  tenant_id 컬럼으로 데이터 격리
```
- 비용 최저, 운영 복잡도 최저
- 격리 수준 최하 (Noisy Neighbor 위험)
- Row-Level Security(RLS)로 접근 제어

**2. Shared DB, Separate Schema (Bridge Model)**
```
[App Instance] → [공유 DB]
                  ├── schema_tenant_A
                  ├── schema_tenant_B
                  └── schema_tenant_C
```
- 중간 수준의 격리와 비용
- 테넌트별 스키마 커스터마이징 가능
- 마이그레이션 시 스키마별 관리 필요

**3. Separate DB (Silo Model)**
```
[App Instance] → [DB_tenant_A]
              → [DB_tenant_B]
              → [DB_tenant_C]
```
- 최고 수준의 격리 (성능, 보안, 규제 충족)
- 비용 최고, 운영 복잡도 최고
- 테넌트별 백업/복원 독립 가능

#### 선택 기준

| 기준 | Pool | Bridge | Silo |
|------|------|--------|------|
| 테넌트 수 | 수천~수만 | 수백~수천 | 수십~수백 |
| 격리 요구 | 낮음 | 중간 | 높음 (금융/의료) |
| 비용 민감도 | 높음 | 중간 | 낮음 (엔터프라이즈) |
| 커스터마이징 | 제한적 | 스키마 수준 | 완전 자유 |
| 규제 요건 | 일반 | 산업별 | 데이터 주권 필수 |

#### 하이브리드 전략

- 일반 테넌트: Pool Model (비용 효율)
- 프리미엄/엔터프라이즈 테넌트: Silo Model (격리 보장)
- AWS SaaS Lens의 **Tier-based Isolation** 권장

</details>

---

### Q57. 백프레셔(Backpressure) 메커니즘을 설명하고, 시스템 설계에 적용하는 방안을 서술하시오.

**키워드**: 메시지 큐, Rate Limiting, 로드 셰딩, Reactive Streams

<details><summary><b>답안 보기</b></summary>

#### 개념

백프레셔(Backpressure)는 **소비자(Consumer)가 처리 능력 이상의 부하를 받지 않도록, 생산자(Producer)에게 속도 조절 신호를 보내는 메커니즘**이다. 시스템 과부하로 인한 연쇄 장애를 방지한다.

#### 백프레셔가 없을 때의 문제

```
Producer(1000 req/s) → Consumer(100 req/s)
  결과: 메모리 초과(OOM) → 장애 전파 → 캐스케이드 실패
```

#### 적용 방안

**1. 메시지 큐 버퍼링**
```
Producer → [Message Queue] → Consumer
           (SQS, Kafka)
           큐가 버퍼 역할, Consumer 자체 속도로 처리
```
- Consumer가 Pull 방식으로 자신의 처리 능력만큼만 가져감
- 큐 깊이 모니터링 → Auto Scaling 트리거

**2. Rate Limiting (입구 제한)**
- API Gateway에서 요청률 제한
- Token Bucket / Sliding Window 알고리즘
- 429 Too Many Requests 반환

**3. 로드 셰딩 (Load Shedding)**
- 시스템 용량 초과 시 **의도적으로 요청을 버림**
- 우선순위 기반: 중요 요청은 처리, 저우선순위 요청은 거부
- Netflix Concurrency Limiter 패턴

**4. Reactive Streams (프로그래밍 레벨)**
```
Publisher.subscribe(Subscriber)
  Subscriber.onSubscribe(Subscription)
    Subscription.request(n)  ← Consumer가 처리 가능한 수만큼 요청
```
- Subscriber가 `request(n)`으로 처리 가능량을 선언
- Project Reactor, RxJava, Akka Streams

#### 시스템 설계 적용 예시

```
[Client] → [API GW: Rate Limit]
              → [SQS Queue: 버퍼링]
                 → [Worker: Auto Scaling]
                    → [DB: Connection Pool 제한]
```

- 각 계층에서 백프레셔 메커니즘을 적용하여 다층 방어

</details>

---

### Q58. Cell-Based Architecture를 설명하고, 장점을 서술하시오.

**키워드**: Cell Router, 독립 Cell(전체 스택 복제), Blast Radius 제한

<details><summary><b>답안 보기</b></summary>

#### 개념

Cell-Based Architecture는 **시스템 전체 스택을 독립적인 "셀(Cell)" 단위로 복제**하여 장애 영향 범위(Blast Radius)를 제한하는 아키텍처 패턴이다. AWS, Slack, DoorDash 등에서 채택한다.

#### 구조

```
                   [Cell Router]
                  (사용자/테넌트 → Cell 매핑)
                 /       |        \
            [Cell 1]  [Cell 2]  [Cell 3]
            ┌──────┐  ┌──────┐  ┌──────┐
            │ LB   │  │ LB   │  │ LB   │
            │ App  │  │ App  │  │ App  │
            │ Cache│  │ Cache│  │ Cache│
            │ DB   │  │ DB   │  │ DB   │
            └──────┘  └──────┘  └──────┘
              전체 스택이 Cell 단위로 복제
```

#### Cell Router의 역할

- 사용자/테넌트 ID → Cell 매핑 (Consistent Hashing 또는 매핑 테이블)
- Cell Router 자체는 **무상태(Stateless)**로 극도로 단순하게 유지
- Cell Router가 SPOF가 되지 않도록 다중화

#### 장점

1. **Blast Radius 제한**: 한 Cell의 장애가 다른 Cell에 전파되지 않음
   - Cell 1 장애 시 영향: 전체 사용자의 1/N만 영향
2. **독립 배포**: Cell 단위 Canary 배포 가능 (한 Cell에 먼저 배포 → 검증)
3. **확장 용이**: 새 Cell 추가로 수평 확장 (Cell 단위 프로비저닝)
4. **테스트 용이**: Cell 하나를 테스트 환경으로 활용 가능

#### 설계 시 고려사항

- **Cell 크기**: 너무 작으면 오버헤드, 너무 크면 Blast Radius 증가
- **Cross-Cell 통신 최소화**: Cell 간 의존성은 가능한 제거
- **데이터 격리**: Cell 간 데이터 공유가 필요한 경우 비동기 복제
- **Cell Router 안정성**: 전체 시스템의 가용성이 Cell Router에 의존

#### 실제 적용 사례

- **AWS**: 리전 내부를 Cell 단위로 분리 운영
- **Slack**: Channel 단위 Cell 분리로 장애 격리
- **DoorDash**: 지역(region) 기반 Cell 분리

</details>

---

## 고급

### Q59. URL Shortener를 설계하시오.

**키워드**: Base62, 해시/Counter/KGS, CloudFront, ALB, API, Redis, DynamoDB

<details><summary><b>답안 보기</b></summary>

#### 요구사항 정의

- 긴 URL → 짧은 URL 변환 (쓰기)
- 짧은 URL → 원본 URL 리다이렉트 (읽기)
- 읽기:쓰기 비율 = 100:1 (읽기 중심)
- 일 1억 쓰기 → 일 100억 읽기

#### 단축 URL 생성 방식

| 방식 | 설명 | 장점 | 단점 |
|------|------|------|------|
| **Base62 인코딩** | Auto-increment ID를 Base62로 변환 (a-z, A-Z, 0-9) | 충돌 없음, 짧은 URL | 순차적 → 예측 가능 |
| **Hash(MD5/SHA256)** | URL 해시 후 앞 7자리 추출 | 분산 생성 가능 | 충돌 처리 필요 |
| **KGS (Key Generation Service)** | 미리 키를 생성해두고 분배 | 충돌 없음, 분산 가능 | 별도 서비스 관리 필요 |
| **Counter + Base62** | 분산 카운터(Zookeeper) + Base62 | 충돌 없음, 분산 가능 | 카운터 서비스 의존 |

7자리 Base62 = 62^7 = 약 3.5조 조합

#### 아키텍처

```
[Client]
    ↓
[CloudFront] ← 읽기 캐싱 (301 Redirect)
    ↓
[ALB]
    ↓
[API Server (ECS/Lambda)]
    ├── 쓰기: long_url → short_key 생성 → 저장
    └── 읽기: short_key → long_url 조회 → 301 Redirect
    ↓
[Redis] ← Hot URL 캐싱 (LRU)
    ↓
[DynamoDB]
    PK: short_key
    Attributes: long_url, created_at, expiry, user_id
```

#### 상세 설계

**쓰기 흐름**:
1. API가 long_url 수신
2. KGS에서 미리 생성된 키 할당 또는 Counter + Base62
3. DynamoDB에 매핑 저장
4. Redis 캐시에도 기록
5. short_url 반환

**읽기 흐름**:
1. CloudFront 캐시 히트 → 즉시 301 Redirect
2. 캐시 미스 → ALB → API Server
3. Redis 캐시 조회 → 히트 시 반환
4. Redis 미스 → DynamoDB 조회 → Redis에 캐시 후 반환

#### 추가 고려사항

- **301 vs 302**: 301(Permanent) → 브라우저 캐싱, 302(Temporary) → 클릭 통계 수집
- **Rate Limiting**: 악용 방지 (IP/User별 생성 제한)
- **Analytics**: 클릭 수, 지역, 디바이스 등 비동기 수집 (Kinesis → S3)
- **만료 처리**: DynamoDB TTL로 자동 삭제

</details>

---

### Q60. 실시간 채팅 시스템(카카오톡 수준)을 설계하시오.

**키워드**: WebSocket, Fan-out, Snowflake ID, Cassandra

<details><summary><b>답안 보기</b></summary>

#### 요구사항

- 1:1 채팅 + 그룹 채팅 (최대 500명)
- 실시간 메시지 전송 (< 100ms 지연)
- 읽음 확인, 오프라인 사용자 푸시
- DAU 5천만, 동시접속 1천만

#### 핵심 설계 요소

**1. 연결 관리 - WebSocket**
```
[Client] ←── WebSocket ──→ [Chat Server]
              (양방향 실시간 통신)
              Connection Registry: userId → serverIP
```
- HTTP Polling/Long Polling 대비 저지연, 저오버헤드
- WebSocket 서버 Stateful → Sticky Session 또는 Connection Registry 필요
- Redis/Zookeeper에 `userId → chatServerIP` 매핑 저장

**2. 메시지 ID - Snowflake ID**
```
| 1 bit (부호) | 41 bit (타임스탬프) | 10 bit (머신ID) | 12 bit (시퀀스) |
                 69년                  1024대           4096/ms
```
- 시간 순 정렬이 자연스럽게 보장
- 분산 환경에서 충돌 없는 고유 ID 생성

**3. 메시지 저장 - Cassandra**
```
Partition Key: chat_room_id
Clustering Key: message_id (Snowflake, 시간순 정렬)
Columns: sender_id, content, type, created_at
```
- 쓰기 최적화, 시간순 범위 쿼리 효율적
- 파티션별 데이터 분산 → 수평 확장

**4. Fan-out (메시지 전달)**

```
[Sender] → [Chat Server A]
               ↓
         [Message Queue (Kafka)]
               ↓
         [Fan-out Service]
           ├── User1 온라인 → Chat Server B로 WebSocket 전송
           ├── User2 온라인 → Chat Server C로 WebSocket 전송
           └── User3 오프라인 → Push Notification Queue
```

#### 전체 아키텍처

```
[Client] ←WebSocket→ [Chat Server Cluster]
                          ↓
                     [Kafka Topic: messages]
                          ↓
              ┌───────────┼───────────┐
              ↓           ↓           ↓
         [Fan-out]   [Persist]   [Push Service]
              ↓           ↓           ↓
         [Online     [Cassandra] [FCM/APNs]
          Users]
```

#### 읽음 확인 (Read Receipt)

- 클라이언트가 메시지 읽음 시 `{chatRoomId, lastReadMessageId}` 전송
- 그룹 채팅: 각 멤버의 `lastReadMessageId`를 비교하여 읽은 인원 수 계산

#### 추가 고려사항

- **메시지 순서 보장**: 같은 채팅방 메시지는 같은 Kafka 파티션으로
- **미디어 파일**: S3 업로드 후 URL만 메시지에 포함
- **End-to-End 암호화**: Signal Protocol (개인 채팅)
- **메시지 검색**: Elasticsearch에 비동기 인덱싱

</details>

---

### Q61. 뉴스 피드 시스템(Facebook/Instagram 수준)을 설계하시오.

**키워드**: Fan-out on Write/Read 하이브리드, Redis Sorted Set

<details><summary><b>답안 보기</b></summary>

#### 요구사항

- 사용자가 팔로우한 사람들의 게시물을 시간순/랭킹순으로 표시
- DAU 3억, 평균 팔로잉 200명
- 피드 조회 지연 < 200ms

#### Fan-out 전략

**1. Fan-out on Write (Push Model)**
```
[User A 게시물 작성]
    ↓
[Fan-out Service]
    ↓ A의 팔로워 목록 조회
    ↓ 각 팔로워의 피드 캐시에 게시물 ID 추가
[Follower 1 Feed Cache] ← postId 추가
[Follower 2 Feed Cache] ← postId 추가
[Follower N Feed Cache] ← postId 추가
```
- 장점: 읽기 매우 빠름 (미리 피드 구성)
- 단점: 팔로워 많은 유저(셀럽) → 쓰기 폭발 (Hot Key 문제)

**2. Fan-out on Read (Pull Model)**
```
[User B 피드 요청]
    ↓
[Feed Service]
    ↓ B가 팔로우한 유저 목록 조회
    ↓ 각 유저의 최신 게시물 조회
    ↓ 병합 + 정렬 + 랭킹
[피드 반환]
```
- 장점: 쓰기 부하 없음
- 단점: 읽기 시 다수 쿼리 → 느림

**3. 하이브리드 (권장)**
```
일반 유저 (팔로워 < 10,000) → Fan-out on Write
셀럽 유저 (팔로워 ≥ 10,000) → Fan-out on Read
```
- 일반 유저 게시물: 팔로워 피드에 Push
- 셀럽 게시물: 피드 조회 시 Pull로 병합

#### 피드 캐시 - Redis Sorted Set

```
Key:   feed:{userId}
Score: timestamp (또는 ranking score)
Value: postId

ZADD feed:user123 1672531200 post456
ZREVRANGE feed:user123 0 19   ← 최신 20개 조회
```

#### 전체 아키텍처

```
[게시물 작성]
    ↓
[Post Service] → [Posts DB (MySQL/Aurora)]
    ↓
[Kafka: post-created]
    ↓
[Fan-out Service]
    ├── 일반 유저: 팔로워 피드 캐시에 Push
    └── 셀럽: 건너뜀 (읽기 시 Pull)
    ↓
[Redis: feed:{userId}] ← Sorted Set

[피드 조회]
    ↓
[Feed Service]
    ├── Redis에서 Fan-out된 postId 목록 조회
    ├── 셀럽 게시물 Pull (셀럽 목록 → 최신 게시물)
    ├── 병합 + 랭킹 정렬
    └── Post 상세 정보 조회 (Cache/DB)
    ↓
[Client]
```

#### 랭킹 알고리즘

```
Score = f(친밀도, 게시물 유형, 시간 가중치, 인터랙션 예측)
```
- 시간순만이 아닌, ML 기반 개인화 랭킹
- Feature: 좋아요/댓글 수, 작성자와의 친밀도, 콘텐츠 유형 등

#### 추가 고려사항

- **캐시 크기 제한**: 유저당 최신 500개만 유지 (ZREMRANGEBYRANK)
- **비활성 유저**: Fan-out 대상에서 제외 (로그인 시 Pull로 피드 구성)
- **미디어**: CDN(CloudFront)으로 이미지/동영상 서빙

</details>

---

### Q62. 대규모 알림 시스템(일 10억 건)을 설계하시오.

**키워드**: 우선순위 큐, 멱등성, Rate Limiting, DLQ

<details><summary><b>답안 보기</b></summary>

#### 요구사항

- 일 10억 건 알림 (Push, SMS, Email)
- 채널별 전송: FCM/APNs(Push), Twilio(SMS), SES(Email)
- 전송 지연: 일반 < 5분, 긴급 < 30초
- 중복 전송 방지, 사용자 설정 존중

#### 전체 아키텍처

```
[알림 요청 API]
    ↓
[Validation & Rate Limiter]
    ↓
[우선순위 큐 (SQS/Kafka)]
  ├── High Priority Queue (결제, 보안)
  ├── Medium Priority Queue (소셜, 주문)
  └── Low Priority Queue (마케팅, 리포트)
    ↓
[알림 처리 Worker (Auto Scaling)]
    ├── 멱등성 체크 (Redis: notification_id)
    ├── 사용자 설정 체크 (opt-out, quiet hours)
    ├── 템플릿 렌더링
    └── 채널별 라우팅
         ├── [Push Worker] → FCM / APNs
         ├── [SMS Worker]  → Twilio / AWS SNS
         └── [Email Worker] → AWS SES
    ↓
[전송 결과]
  ├── 성공 → 상태 업데이트 (DynamoDB)
  └── 실패 → 재시도 (Exponential Backoff)
              └── 최종 실패 → DLQ (Dead Letter Queue)
```

#### 핵심 설계 요소

**1. 우선순위 큐**
- 긴급 알림(2FA, 결제)은 별도 High Priority 큐에서 우선 처리
- 큐별 독립 Consumer Group으로 리소스 격리

**2. 멱등성 보장**
```
처리 전: Redis SETNX notification:{id} → 성공 시 처리, 실패 시 스킵
TTL: 24시간 (중복 윈도우)
```
- 네트워크 재시도, 큐 재전송으로 인한 중복 방지

**3. Rate Limiting**
- 사용자별: 시간당 최대 N건 (알림 피로도 방지)
- 채널별: FCM/APNs의 API Rate Limit 준수
- 글로벌: 시스템 전체 처리량 상한

**4. DLQ (Dead Letter Queue)**
- 최대 재시도 횟수(예: 3회) 초과 시 DLQ로 이동
- DLQ 모니터링 → 운영자 알림 → 수동/자동 재처리

#### 확장성 설계

```
초당 처리량 = 10억 / 86,400 ≈ 11,574 TPS (평균)
피크 시간 = 평균의 5배 = ~58,000 TPS
```
- Worker Auto Scaling: 큐 깊이 기반 스케일링
- 채널별 Worker 분리로 독립 확장

#### 추가 고려사항

- **사용자 선호도**: 채널별 opt-in/out, 방해 금지 시간대
- **분석**: 전송률, 오픈률, 클릭률 비동기 수집
- **A/B 테스트**: 알림 문구/시간대별 효과 측정

</details>

---

### Q63. 결제 시스템을 설계할 때 고려해야 할 아키텍처적 요소를 서술하시오.

**키워드**: 멱등성, 상태 머신, WAL, Reconciliation, SAGA

<details><summary><b>답안 보기</b></summary>

#### 결제 시스템의 핵심 원칙

> **"돈은 절대 잃어버려서는 안 된다"** - 정확성과 일관성이 최우선

#### 1. 멱등성 (Idempotency)

```
POST /payments
Header: Idempotency-Key: uuid-abc-123

서버 처리:
1. Redis에서 Idempotency-Key 조회
2. 존재하면 → 이전 응답 반환 (중복 결제 방지)
3. 없으면 → 결제 처리 → 결과 + Key 저장
```
- 네트워크 타임아웃, 클라이언트 재시도 시 이중 결제 방지
- 모든 결제 API에 멱등성 키 필수

#### 2. 상태 머신 (State Machine)

```
[CREATED] → [PROCESSING] → [AUTHORIZED] → [CAPTURED] → [SETTLED]
                │                │              │
                ↓                ↓              ↓
           [FAILED]        [CANCELLED]    [REFUNDED]
                                          (부분/전액)
```
- 결제의 모든 상태 전이를 명시적으로 정의
- **잘못된 상태 전이 방지**: CREATED → SETTLED 직접 전이 불가
- 각 상태 전이를 이벤트로 기록 (Event Sourcing)

#### 3. WAL (Write-Ahead Log)

```
1. WAL에 결제 의도 기록 (트랜잭션 전)
2. 외부 PG(Payment Gateway) 호출
3. 결과를 DB에 반영
4. WAL 완료 표시
```
- 시스템 크래시 시 WAL을 기반으로 미완료 결제 복구
- DB 커밋 전 로그를 먼저 기록하여 데이터 손실 방지

#### 4. Reconciliation (대사/정산)

```
[내부 결제 DB]  ←── 비교 ──→  [PG/카드사 정산 데이터]
                      ↓
               불일치 내역 → 알림 → 수동 조사
```
- **일일 대사**: 내부 기록 vs PG사 기록 대조
- 금액, 건수, 상태 불일치를 자동 탐지
- T+1 정산 시스템에서 필수

#### 5. SAGA 패턴 (분산 트랜잭션)

```
결제 SAGA (Choreography):
  1. 주문 서비스: 주문 생성 → "주문 생성됨" 이벤트
  2. 결제 서비스: 결제 처리 → "결제 완료됨" 이벤트
  3. 재고 서비스: 재고 차감 → "재고 차감됨" 이벤트
  4. 배송 서비스: 배송 시작

  실패 시 보상 트랜잭션(Compensating Transaction):
  결제 실패 → "결제 실패" 이벤트 → 주문 서비스: 주문 취소
```
- MSA 환경에서 2PC 대신 SAGA로 최종 일관성 보장
- Orchestration 방식: 중앙 Orchestrator가 SAGA 조율

#### 아키텍처 구성

```
[Client]
    ↓
[API Gateway] (멱등성 키 검증)
    ↓
[Payment Service] (상태 머신, WAL)
    ├── [PG Adapter] → 외부 PG (토스, NHN, 카카오페이)
    ├── [Kafka] → 이벤트 발행 (SAGA)
    └── [Payment DB] (Aurora, 강력한 일관성)
    ↓
[Reconciliation Batch] (일일 대사)
    ↓
[Settlement Service] (정산)
```

#### 추가 고려사항

- **PCI DSS 준수**: 카드 정보 직접 저장 금지, 토큰화
- **감사 추적**: 모든 결제 이벤트 불변 로그 저장
- **타임아웃 처리**: PG 응답 없음 시 → 상태를 UNKNOWN으로 → 비동기 확인
- **통화 정밀도**: 부동소수점 사용 금지 → 정수(최소 화폐 단위, 원) 사용

</details>

---

### Q64. Rate Limiter를 설계하시오.

**키워드**: Token Bucket, Sliding Window, Redis INCR + EXPIRE

<details><summary><b>답안 보기</b></summary>

#### 요구사항

- API별/사용자별 요청률 제한
- 분산 환경에서 동작 (다중 서버)
- 지연 최소화 (< 1ms 오버헤드)

#### 주요 알고리즘

**1. Token Bucket**
```
[버킷 용량: 10]
[리필 속도: 1 token/sec]

요청 도착 → 버킷에 토큰 있음 → 토큰 소비 → 요청 허용
           → 버킷에 토큰 없음 → 요청 거부 (429)
```
- 평균 속도 제한 + 버스트 허용
- AWS API Gateway, Nginx에서 사용
- 파라미터: 버킷 크기(버스트 허용량), 리필 속도(평균 속도)

**2. Sliding Window Log**
```
요청 시각을 Sorted Set에 기록
현재 시각 - 윈도우 크기 이전의 기록 제거
남은 기록 수 ≥ 제한 → 거부
```
- 정확한 윈도우 기반 제한
- 메모리 사용량 높음 (각 요청 기록)

**3. Sliding Window Counter**
```
현재 윈도우 카운트 + 이전 윈도우 카운트 * 겹침 비율
예: 현재 30초 지점, 이전 윈도우 카운트 84, 현재 윈도우 카운트 36
    = 84 * 0.5 + 36 = 78 (제한 100 미만 → 허용)
```
- 메모리 효율적이면서 합리적 정확도
- 고정 윈도우의 경계값 문제 완화

#### 분산 환경 구현 - Redis

**Token Bucket (Redis)**
```
-- Lua Script (원자적 실행)
local tokens = tonumber(redis.call('GET', KEYS[1]) or bucket_size)
local last_refill = tonumber(redis.call('GET', KEYS[2]) or now)

-- 리필 계산
local elapsed = now - last_refill
local new_tokens = math.min(bucket_size, tokens + elapsed * refill_rate)

if new_tokens >= 1 then
    redis.call('SET', KEYS[1], new_tokens - 1)
    redis.call('SET', KEYS[2], now)
    return 1  -- 허용
else
    return 0  -- 거부
end
```

**Fixed Window Counter (Redis - 단순)**
```
key = "rate_limit:{userId}:{minute}"
count = INCR key
if count == 1 then EXPIRE key 60
if count > limit then REJECT
```

#### 전체 아키텍처

```
[Client]
    ↓
[API Gateway / Load Balancer]
    ↓
[Rate Limiter Middleware]
    ├── Rule Engine: API별/사용자별/IP별 규칙
    ├── Redis Cluster: 카운터/토큰 저장
    └── 판정: 허용 → 백엔드 전달
              거부 → 429 + Retry-After 헤더
    ↓
[Backend Service]
```

#### 응답 헤더 설계

```
HTTP/1.1 429 Too Many Requests
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1672531260
Retry-After: 30
```

#### 추가 고려사항

- **다중 레벨**: IP → User → API → 글로벌 (계층적 제한)
- **유연한 규칙**: 무료 유저 100 req/min, 프리미엄 유저 1000 req/min
- **Race Condition**: Redis Lua Script로 원자적 연산 보장
- **로컬 캐시 + 동기화**: 지연 최소화를 위해 로컬 Rate Limiter + 주기적 Redis 동기화
- **Graceful Degradation**: Redis 장애 시 로컬 Rate Limiter로 폴백

</details>
