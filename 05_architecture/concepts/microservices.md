# 마이크로서비스 아키텍처 (MSA)

## 등장 배경

2000년대 중반까지 대부분의 소프트웨어는 **모놀리식(Monolithic) 아키텍처**로 구축되었다. 모놀리식이란 하나의 배포 단위(예: 단일 WAR/JAR 파일)에 모든 기능이 포함된 구조를 말한다. 이 방식은 초기 개발이 빠르지만, 서비스가 성장하면서 심각한 문제가 발생했다.

**모놀리식의 한계**:
- **배포 병목**: 코드 한 줄을 수정해도 전체 애플리케이션을 재배포해야 했다. Netflix는 2008년 모놀리식 시절, 하나의 DB 장애로 3일간 DVD 배송이 중단된 사건을 겪었다 (Netflix Tech Blog, 2012).
- **확장 비효율**: 검색 기능에 부하가 집중되어도 결제, 배송 등 모든 기능을 함께 확장(Scale-out)해야 했다.
- **장애 전파**: 하나의 기능에서 메모리 누수(memory leak)가 발생하면 전체 프로세스가 중단되었다.
- **기술 종속**: 전체 시스템이 하나의 언어/프레임워크에 묶여, 새로운 기술 도입이 사실상 불가능했다.

2011년 James Lewis가 "Micro Services"라는 용어를 처음 사용하고, 2014년 Martin Fowler와 함께 공식 정의를 발표하면서 MSA가 본격적으로 확산되었다. Netflix, Amazon, Uber 등 대규모 트래픽을 처리하는 기업들이 모놀리식의 한계를 극복하기 위해 MSA를 도입하면서 업계 표준으로 자리잡았다.

---

## 1. MSA 핵심 원칙

MSA(Microservices Architecture)란 하나의 애플리케이션을 작고 독립적인 서비스들의 집합으로 분해하여, 각 서비스가 독립적으로 배포·확장·운영될 수 있게 하는 아키텍처 스타일이다.

| 원칙 | 설명 | 왜 필요한가 |
|------|------|-------------|
| **단일 책임** | 하나의 서비스는 하나의 비즈니스 기능만 담당 | 변경 범위를 최소화하여 배포 리스크를 줄인다 |
| **독립 배포** | 다른 서비스 변경 없이 독립적으로 배포 가능 | Amazon은 평균 11.7초마다 배포를 수행한다 (2023 re:Invent 기조연설). 독립 배포가 없으면 이 속도는 불가능하다 |
| **분산 데이터** | 서비스별 독립 DB (Database per Service 패턴) | 서비스 간 DB를 공유하면 스키마 변경 시 모든 서비스에 영향이 전파된다 |
| **장애 격리** | 한 서비스 장애가 전체로 전파되지 않음 | 서킷 브레이커(Circuit Breaker) 등의 패턴으로 장애 확산을 차단한다 |
| **기술 다양성** | 서비스별 최적의 언어/프레임워크 선택 가능 | 검색 서비스는 Elasticsearch + Python, 결제 서비스는 Java + RDB처럼 각 도메인에 최적화된 기술을 쓸 수 있다 |
| **자동화** | CI/CD, 인프라 자동화 필수 | 서비스 수가 수십~수백 개로 늘어나면 수동 배포/관리가 불가능하다 |

## 2. 서비스 분리 전략

### DDD 기반 Bounded Context

**DDD(Domain-Driven Design, 도메인 주도 설계)** 란 소프트웨어의 복잡성을 비즈니스 도메인(업무 영역) 중심으로 모델링하여 관리하는 설계 방법론이다. Eric Evans가 2003년 동명의 저서에서 제안했다.

**Bounded Context(경계 컨텍스트)** 란 DDD의 핵심 개념으로, 하나의 도메인 모델이 유효한 명시적 경계를 의미한다. 같은 용어라도 Context에 따라 의미가 다를 수 있다. 예를 들어 "Product"는 상품 Context에서는 카탈로그 정보(이름, 설명, 이미지)를 의미하지만, 재고 Context에서는 SKU와 수량 정보를 의미한다.

```
┌─ 주문 Context ─┐  ┌─ 결제 Context ─┐  ┌─ 배송 Context ─┐
│  Order          │  │  Payment        │  │  Shipping       │
│  OrderItem      │  │  Transaction    │  │  Delivery       │
│  OrderStatus    │  │  Refund         │  │  Tracking       │
└────────────────┘  └────────────────┘  └────────────────┘
       ↑                   ↑                   ↑
       └─── Anti-Corruption Layer로 경계 보호 ───┘
```

**Anti-Corruption Layer(ACL, 부패 방지 계층)** 란 서로 다른 Bounded Context 사이에서 하나의 Context의 모델이 다른 Context를 오염시키지 않도록 변환(translation)을 수행하는 중간 계층이다. 구체적으로 동작하는 방식은 다음과 같다:

1. 주문 Context에서 결제를 요청할 때, 주문 모델의 `OrderItem`을 결제 모델의 `PaymentLineItem`으로 변환한다
2. ACL이 없으면 결제 서비스가 주문 서비스의 내부 모델(`OrderItem`)에 직접 의존하게 되어, 주문 모델 변경 시 결제 서비스까지 수정해야 한다
3. ACL을 두면 변환 로직만 수정하면 되므로 서비스 간 결합도가 낮아진다

### 분리 기준 판단

| 기준 | 분리 권장 | 통합 유지 |
|------|-----------|-----------|
| 배포 주기 | 서로 다름 | 동일 |
| 확장 요구 | 서로 다름 | 동일 |
| 데이터 소유권 | 명확히 분리 | 공유 필요 많음 |
| 팀 구조 | 별도 팀 | 같은 팀 |
| 장애 격리 | 필요 | 불필요 |

## 3. API Gateway

**API Gateway**란 클라이언트의 모든 요청을 받아서 적절한 백엔드 서비스로 라우팅하는 단일 진입점(Single Entry Point)이다. MSA에서 클라이언트가 수십 개의 서비스를 직접 호출하면 관리가 불가능해지기 때문에, 하나의 관문에서 공통 관심사(인증, 제한, 로깅 등)를 처리한다.

```
┌─────────┐     ┌──────────────┐     ┌──────────┐
│  Mobile  │────→│              │────→│ 주문 서비스│
├─────────┤     │  API Gateway │────→│ 결제 서비스│
│   Web   │────→│              │────→│ 상품 서비스│
├─────────┤     │ - 인증/인가   │────→│ 사용자    │
│ Partner │────→│ - Rate Limit │     └──────────┘
└─────────┘     │ - 라우팅     │
                │ - 로깅/모니터링│
                └──────────────┘
```

**주요 기능**: 요청 라우팅, 인증/인가, Rate Limiting(일정 시간 내 허용 요청 수 제한), 프로토콜 변환(REST-gRPC), 응답 집계, 캐싱

**주의사항**: 비즈니스 로직 금지, SPOF(Single Point of Failure, 단일 장애점) 방지를 위해 다중 AZ(Availability Zone) 배포 필수, 수평 확장 설계

## 4. BFF (Backend for Frontend)

**BFF(Backend for Frontend)** 란 각 클라이언트 유형(모바일, 웹, 파트너)에 맞춤화된 별도의 백엔드 계층이다. API Gateway가 모든 클라이언트에게 동일한 범용 API를 제공하는 것과 달리, BFF는 클라이언트 특성에 최적화된 응답을 구성한다. Sam Newman이 2015년 이 패턴을 공식화했다.

```
┌────────┐    ┌──────────┐
│ Mobile │───→│ Mobile   │──→ 백엔드
│  App   │    │ BFF      │    서비스들
└────────┘    └──────────┘
┌────────┐    ┌──────────┐
│  Web   │───→│  Web     │──→ 백엔드
│Browser │    │  BFF     │    서비스들
└────────┘    └──────────┘
```

| 구분 | API Gateway | BFF |
|------|-------------|-----|
| 목적 | 공통 관심사 처리 | 클라이언트별 최적화 |
| 개수 | 1개 (중앙) | 클라이언트 유형별 N개 |
| 응답 | 범용 | 클라이언트에 맞춤 가공 |

- 모바일 BFF: 데이터 최소화, 배터리/네트워크 고려 (예: 리스트 조회 시 썸네일 URL만 반환, 고해상도 이미지 제외)
- 웹 BFF: 풍부한 데이터, SEO(검색 엔진 최적화) 지원
- 파트너 BFF: API 버전 관리, SLA(Service Level Agreement, 서비스 수준 계약) 차별화

## 5. 서비스 디스커버리

**서비스 디스커버리(Service Discovery)** 란 분산 환경에서 서비스의 네트워크 위치(IP, 포트)를 자동으로 등록하고 조회하는 메커니즘이다. MSA에서 서비스 인스턴스는 오토스케일링, 재배포 등으로 IP가 수시로 변하기 때문에, 하드코딩된 주소 대신 동적으로 위치를 찾아야 한다.

### 클라이언트 사이드 vs 서버 사이드

```
클라이언트 사이드 (Client-side Discovery)
Client → Registry(Eureka) → 직접 호출
- 클라이언트가 서비스 목록 조회 후 직접 LB(Load Balancing, 부하 분산)
- 장점: 지연 낮음 (LB 홉 없음) / 단점: 클라이언트 복잡

서버 사이드 (Server-side Discovery)
Client → LB/Router → 서비스
- LB가 Registry 조회 후 라우팅
- 장점: 클라이언트 단순 / 단점: LB 홉 추가 (네트워크 경유지 1개 추가)
```

### K8s 환경의 서비스 디스커버리

```
Pod A → CoreDNS → Service(ClusterIP) → Pod B
         ↓
  order-svc.default.svc.cluster.local → 10.96.0.5
```

- K8s(Kubernetes) Service가 자동으로 서비스 디스커버리 제공
- CoreDNS(K8s 내장 DNS 서버)가 Service 이름을 ClusterIP(클러스터 내부 가상 IP)로 변환
- 별도의 Registry(Eureka, Consul) 없이도 동작

## 6. MSA 도입 시 필수 인프라

| 영역 | 도구 | 역할 |
|------|------|------|
| API Gateway | Kong, AWS API GW, Envoy | 클라이언트 요청의 단일 진입점 |
| 서비스 메시 | Istio, Linkerd, Cilium | 서비스 간 통신을 사이드카 프록시로 제어 (트래픽 관리, mTLS 암호화, 관측) |
| 분산 트레이싱 | Jaeger, Zipkin, OpenTelemetry | 하나의 요청이 여러 서비스를 거치는 경로를 추적 |
| 중앙 로깅 | ELK/EFK, Loki | 흩어진 서비스 로그를 한 곳에 수집·검색 |
| 설정 관리 | ConfigMap, Consul, Spring Cloud Config | 서비스별 설정을 중앙에서 관리·배포 |
| 시크릿 관리 | Vault, AWS Secrets Manager | DB 비밀번호, API 키 등 민감 정보를 안전하게 관리 |
| CI/CD | ArgoCD, GitHub Actions, Jenkins | 코드 변경 → 빌드 → 테스트 → 배포 자동화 |

## 7. 클라우드별 MSA 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| API Gateway | API Gateway, AppSync | Apigee, Cloud Endpoints | API Management |
| 서비스 메시 | App Mesh, ECS Service Connect | Traffic Director, Anthos SM | Open Service Mesh |
| 분산 트레이싱 | X-Ray | Cloud Trace | Application Insights |
| 중앙 로깅 | CloudWatch Logs | Cloud Logging | Azure Monitor Logs |
| 설정/시크릿 | Parameter Store, Secrets Manager | Secret Manager | Key Vault |
| 컨테이너 오케스트레이션 | EKS, ECS | GKE, Cloud Run | AKS, Container Apps |

### 실무 팁

- MSA 전환 초기에 서비스 수를 5개 이내로 제한하고, 운영 안정화 후 점진적으로 분리. Martin Fowler는 이를 "Monolith First" 원칙으로 권장한다.
- 분산 트레이싱(OpenTelemetry)은 **서비스 2개 이상**일 때부터 반드시 도입. 서비스 간 호출 체인이 생기면 어떤 서비스에서 지연이 발생했는지 추적이 불가능해지기 때문이다.
- 서비스 간 통신 장애율은 평균 0.1~1%이므로 (Google SRE Book, Chapter 22), 서킷 브레이커와 재시도 로직은 필수

---

## 참고문헌 (References)

- [Microservices - Martin Fowler](https://martinfowler.com/articles/microservices.html)
- [Building Microservices on AWS - AWS Whitepaper](https://docs.aws.amazon.com/whitepapers/latest/microservices-on-aws/microservices-on-aws.html)
- [Microservices Architecture on Google Cloud](https://cloud.google.com/architecture/microservices-architecture-introduction)
- [Microservices Architecture on Azure](https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/microservices)
- [BFF Pattern - Sam Newman](https://samnewman.io/patterns/architectural/bff/)
- [Domain-Driven Design - Eric Evans (2003)](https://www.domainlanguage.com/ddd/)
- [Netflix: Completing the Netflix Cloud Migration (2016)](https://about.netflix.com/en/news/completing-the-netflix-cloud-migration)
