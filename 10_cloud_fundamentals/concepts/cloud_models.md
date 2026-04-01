# 클라우드 서비스 모델과 배포 모델

## 등장 배경

2000년대 초반까지 기업이 소프트웨어를 운영하려면 물리 서버를 구매하고, OS를 설치하고, 런타임 환경을 구성하고, 미들웨어를 설정하고, 그 위에 애플리케이션을 배포해야 했다. 이 전체 스택을 한 조직이 직접 관리했기 때문에, 소규모 웹 서비스 하나를 띄우는 데도 서버 구매부터 네트워크 설정까지 수 주에서 수 개월이 걸렸다.

문제는 **관리 범위의 비효율**이었다. 개발자가 원하는 것은 "내 코드를 실행하는 것"인데, 그 코드를 실행하기 위해 OS 패치, 네트워크 방화벽 설정, 디스크 용량 관리 등 코드와 무관한 인프라 작업에 전체 운영 시간의 60~70%를 소비했다 (Puppet State of DevOps Report, 2018). 이 문제를 해결하기 위해 **"사용자가 관리하는 범위를 단계적으로 줄여주는"** 서비스 모델이 등장했다. 가장 넓은 범위를 직접 관리하는 IaaS부터, 코드만 올리면 되는 PaaS, 함수 단위로 실행하는 FaaS, 설정만 하면 되는 SaaS까지 — 각 모델은 사용자의 관리 부담을 계층적으로 줄여준다.

---

## 1. 서비스 모델 — Why: 왜 여러 모델이 필요한가

서비스 모델은 **"인프라 스택에서 사용자가 어디까지 직접 관리하고, 어디부터 클라우드 사업자(CSP: Cloud Service Provider, 클라우드 인프라와 서비스를 제공하는 기업)에게 위임할 것인가"**를 나누는 기준이다. 모든 워크로드가 같은 수준의 제어를 요구하지 않기 때문에, 제어 수준에 따라 IaaS/PaaS/FaaS/SaaS로 분화되었다.

### IaaS / PaaS / SaaS / FaaS — How: 계층별 관리 범위

```
┌────────────────────────────────────────────┐
│         사용자 관리 범위 (↑ 많음)            │
│  ┌──────┬──────┬──────┬──────┐             │
│  │ IaaS │ PaaS │ FaaS │ SaaS │             │
│  │      │      │      │      │             │
│  │ App  │ App  │      │      │             │
│  │ Data │ Data │ 함수 │      │  ← 사용자   │
│  │ RT   │      │ 코드 │      │    관리     │
│  │ MW   │      │      │      │             │
│  │ OS   │      │      │      │             │
│  ├──────┤ RT~  │      │ 전체 │             │
│  │ VM   │ Infra│ 나머지│      │  ← 클라우드 │
│  │ Net  │      │ 전부 │      │    관리     │
│  │ Stor │      │      │      │             │
│  └──────┴──────┴──────┴──────┘             │
│         클라우드 관리 범위 (↓ 많음)           │
└────────────────────────────────────────────┘
```

> **용어 정리:**
> - **RT(런타임)**: 애플리케이션이 실행되는 환경. 예: Java의 JVM, Python 인터프리터, Node.js 런타임
> - **MW(미들웨어)**: 애플리케이션과 OS 사이에서 통신, 인증, 메시징 등을 처리하는 소프트웨어. 예: Tomcat, RabbitMQ
> - **VM(가상 머신)**: 하이퍼바이저(물리 서버 위에서 여러 가상 OS를 실행하게 해주는 소프트웨어)가 만들어낸 논리적 컴퓨터
> - **CSP(Cloud Service Provider)**: AWS, Azure, GCP 등 클라우드 인프라를 제공하는 사업자

### What: 각 모델의 특성과 용도

| 모델 | 사용자 관리 범위 | 예시 | 적합 상황 |
|------|----------|------|----------|
| **IaaS** | OS부터 앱까지 전부 | EC2, Azure VM, GCE | GPU/특수 OS 등 세밀한 인프라 제어가 필요할 때 |
| **PaaS** | 앱 코드와 데이터만 | Elastic Beanstalk, Heroku, App Engine | 인프라 관리 없이 빠르게 개발/배포할 때 |
| **FaaS** | 함수 코드만 | Lambda, Azure Functions, Cloud Functions | 이벤트 기반의 짧은 작업 (S3 업로드 트리거, API 호출 등) |
| **SaaS** | 설정만 | Gmail, Salesforce, Slack | 직접 개발 없이 즉시 사용할 수 있는 소프트웨어가 필요할 때 |

---

## 2. 서비스 모델 심화 비교

### 책임 분리 매트릭스 (Shared Responsibility Matrix)

이 매트릭스는 **보안 사고가 발생했을 때 누구의 책임인지를 구분하는 기준**이다. "사용자"로 표시된 계층에서 보안 취약점이 생기면 고객이 책임지고, "CSP"로 표시된 계층은 클라우드 사업자가 책임진다. 예를 들어 IaaS에서 OS 패치를 안 해서 해킹당하면 고객 책임이지만, 하이퍼바이저 취약점으로 데이터가 유출되면 CSP 책임이다.

| 계층 | On-Premise | IaaS | PaaS | FaaS | SaaS |
|------|-----------|------|------|------|------|
| 애플리케이션 | 사용자 | 사용자 | 사용자 | 사용자 | CSP |
| 데이터 | 사용자 | 사용자 | 사용자 | 사용자 | CSP |
| 런타임 | 사용자 | 사용자 | CSP | CSP | CSP |
| 미들웨어 | 사용자 | 사용자 | CSP | CSP | CSP |
| OS | 사용자 | 사용자 | CSP | CSP | CSP |
| 가상화 | 사용자 | CSP | CSP | CSP | CSP |
| 서버 | 사용자 | CSP | CSP | CSP | CSP |
| 네트워크 | 사용자 | CSP | CSP | CSP | CSP |

> **핵심 포인트:** On-Premise에서 IaaS로 이전하면 "가상화~네트워크" 3개 계층의 책임이 CSP로 넘어간다. PaaS로 가면 "OS~네트워크" 5개 계층이 넘어간다. SaaS에서는 데이터까지 CSP가 관리하므로, 고객은 "어떤 데이터를 넣을 것인가"에 대한 판단만 하면 된다. 서비스 모델을 올라갈수록 관리 부담은 줄지만, 동시에 제어 권한도 줄어드는 트레이드오프가 존재한다.

---

## 3. 배포 모델 — Why: 왜 하나의 배포 방식이 아닌가

모든 기업의 데이터가 퍼블릭 클라우드에 올라갈 수 있는 것은 아니다. 금융/의료 산업에서는 개인정보보호법이나 산업 규제로 데이터를 자체 인프라에 보관해야 하는 경우가 있고, 이미 수십억 원을 투자한 데이터센터를 즉시 폐기할 수도 없다. 이런 다양한 제약 조건에 대응하기 위해 여러 배포 모델이 존재한다.

### 퍼블릭 / 프라이빗 / 하이브리드 / 멀티 클라우드

| 모델 | 정의 | 장점 | 단점 |
|------|------|------|------|
| **퍼블릭** | CSP가 소유/운영하는 공유 인프라 | 초기 비용 없음, 탄력성 | 커스터마이징 제한, 규제 이슈 |
| **프라이빗** | 단일 조직 전용 인프라 | 보안/규제 준수, 제어력 | 높은 초기 비용, 탄력성 제한 |
| **하이브리드** | 퍼블릭 + 프라이빗 결합 | 유연성, 기존 투자 활용 | 복잡한 관리, 통합 과제 |
| **멀티** | 2+ 퍼블릭 클라우드 사용 | 벤더 종속 방지, 강점 활용 | 매우 복잡, 비용 증가 |

```
┌─────────────────────────────────────────┐
│             하이브리드 클라우드            │
│  ┌──────────┐     ┌──────────────┐      │
│  │ 프라이빗  │ ←→  │  퍼블릭      │      │
│  │ (온프레미스)│ VPN │ (AWS/Azure)  │      │
│  │ 민감 데이터│     │ 웹 서비스    │      │
│  └──────────┘     └──────────────┘      │
└─────────────────────────────────────────┘
```

> **VPN(Virtual Private Network)**: 인터넷 위에 암호화된 터널을 만들어 두 네트워크를 안전하게 연결하는 기술. 온프레미스와 퍼블릭 클라우드 간 통신에 사용된다.

---

## 4. 서비스 모델 선택 가이드

### Why: 의사결정의 핵심 기준

서비스 모델 선택은 결국 **"제어 수준 vs 운영 부담"의 트레이드오프**다. 인프라를 세밀하게 제어해야 하면 IaaS, 코드에만 집중하고 싶으면 PaaS/FaaS, 개발 자체가 불필요하면 SaaS를 선택한다.

### 의사결정 트리

```
인프라를 세밀하게 제어해야 하는가?
  ├── YES → GPU, 특수 OS 필요? → IaaS
  └── NO
        ├── 코드만 배포하면 되는가?
        │     ├── YES → 상시 실행? → PaaS
        │     │         이벤트 기반? → FaaS
        │     └── NO
        └── 직접 개발 없이 사용?
              └── YES → SaaS
```

### CSP별 주요 서비스 매핑

| 카테고리 | AWS | Azure | GCP |
|---------|-----|-------|-----|
| IaaS 컴퓨팅 | EC2 | Virtual Machines | Compute Engine |
| PaaS | Elastic Beanstalk | App Service | App Engine |
| FaaS | Lambda | Functions | Cloud Functions |
| 컨테이너 PaaS | App Runner, ECS | Container Apps | Cloud Run |
| DB PaaS | RDS, Aurora | SQL Database | Cloud SQL |
| AI PaaS | SageMaker | Azure ML | Vertex AI |

---

## 5. FaaS Cold Start — 왜 Java가 특히 느린가

**Cold Start(콜드 스타트)**: FaaS에서 일정 시간 호출이 없던 함수가 다시 호출될 때, 실행 환경을 새로 구성하는 데 걸리는 지연 시간이다.

### 메커니즘

FaaS 플랫폼(예: AWS Lambda)은 함수 호출이 오면 다음 과정을 거친다:

```
1. 컨테이너(또는 microVM) 생성 → ~200ms
2. 런타임 초기화 (인터프리터/VM 로드) → 런타임마다 다름
3. 사용자 코드 로드 + 초기화 → 코드 크기에 비례
4. 함수 실행
```

**Java/C#이 느린 이유**: Java의 경우 2번 단계에서 JVM(Java Virtual Machine)을 부팅하고, 클래스 로더(ClassLoader)가 수백~수천 개의 .class 파일을 탐색하고 로드하며, JIT(Just-In-Time) 컴파일러가 바이트코드를 네이티브 코드로 변환하는 과정이 필요하다. AWS Lambda에서 Java 런타임의 Cold Start는 일반적으로 **3~6초**에 달하며, Spring Framework처럼 리플렉션 기반 의존성 주입이 많은 프레임워크를 사용하면 **10초 이상**도 발생한다 (AWS re:Invent 2022, SVS404 세션 자료).

반면 **Python/Go**는 인터프리터 로드(Python) 또는 정적 컴파일된 바이너리 실행(Go)이므로 Cold Start가 **100~300ms** 수준이다.

| 런타임 | 평균 Cold Start | 원인 |
|--------|---------------|------|
| Python | ~200ms | 인터프리터 로드만 필요 |
| Go | ~100ms | 정적 컴파일 바이너리, VM 불필요 |
| Java | 3~6초 | JVM 부팅 + 클래스 로딩 + JIT 컴파일 |
| C# (.NET) | 1~3초 | CLR 초기화 + 어셈블리 로딩 |

> **출처**: AWS Lambda Power Tuning 벤치마크 (2023), Datadog Serverless State Report (2023)

**대응 방안**: 지연에 민감한 API에는 **Provisioned Concurrency**(미리 실행 환경을 유지하는 옵션, 월 비용 추가)를 설정하거나, Go/Python 런타임을 사용한다.

---

## 6. 비용 모델 — Why: CAPEX에서 OPEX로 전환하는 이유

```
온프레미스: CAPEX (자본 지출)
  → 서버 구매, 데이터센터 구축 (대규모 초기 투자)
  → 3~5년 감가상각: 장비를 한번 사면 수년간 사용해야 투자를 회수

클라우드: OPEX (운영 비용)
  → 사용한 만큼 지불 (Pay-as-you-go)
  → 약정 할인: Reserved Instance (최대 72% 할인, AWS EC2 3년 전체 선결제 기준)
  → Spot Instance (최대 90% 할인, AWS EC2 Spot 평균 할인율, 다만 2분 전 알림으로 중단 가능)
```

> **CAPEX(Capital Expenditure)**: 서버, 건물 등 자산을 취득하는 데 드는 비용. 회계상 감가상각 처리한다.
> **OPEX(Operational Expenditure)**: 서비스 이용료, 전기료 등 운영을 위해 지속적으로 지출하는 비용. 발생 시점에 비용 처리한다.

| 요소 | 온프레미스 | 클라우드 |
|------|----------|---------|
| 초기 비용 | 매우 높음 | 거의 없음 |
| 유휴 리소스 | 피크 기준 구매 → 평시 낭비 | 사용량 따라 확장/축소 |
| 인력 비용 | DC 운영 인력 필요 | 관리형 서비스 활용 |
| 예측 가능성 | 높음 (고정 비용) | 변동적 (모니터링 필요) |

---

## 실무 팁

- IaaS에서 PaaS로 전환할 때 가장 큰 장벽은 **벤더 종속(Vendor Lock-in)**이다. 특정 CSP의 PaaS를 사용하면 다른 CSP로 이전하기 어려워진다. PaaS를 선택할 때 데이터 이식성(Export 가능 여부)과 표준 프로토콜 지원 여부를 반드시 확인하라.
- FaaS(Lambda 등)의 Cold Start는 Java/C# 런타임에서 특히 심하다(수 초). 위의 "FaaS Cold Start" 섹션에서 설명한 것처럼 JVM 클래스 로딩이 근본 원인이다. 지연에 민감한 API에는 Provisioned Concurrency를 설정하거나 Go/Python 런타임을 사용하라.
- SaaS 선택 시 데이터 소유권과 탈퇴 시 데이터 Export 정책을 계약 단계에서 확인하라. 서비스 해지 후 데이터를 받을 수 없는 경우가 실제로 존재한다.

---

## 참고문헌

- [NIST SP 800-145 - Cloud Computing Definition](https://csrc.nist.gov/publications/detail/sp/800-145/final)
- [AWS Types of Cloud Computing](https://aws.amazon.com/types-of-cloud-computing/)
- [Google Cloud Products and Services](https://cloud.google.com/docs/overview)
- [Azure Cloud Service Types](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/strategy/monitoring-strategy)
- [AWS Lambda Power Tuning](https://github.com/alexcasalboni/aws-lambda-power-tuning)
- [Datadog Serverless State Report 2023](https://www.datadoghq.com/state-of-serverless/)
- [Puppet State of DevOps Report 2018](https://puppet.com/resources/report/state-of-devops-report)
