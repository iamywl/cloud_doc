# 공유 책임 모델 (Shared Responsibility Model)

## 등장 배경

클라우드 이전 시대에는 기업이 서버, 네트워크, 물리적 보안, OS 패치, 애플리케이션 보안까지 모든 계층을 직접 관리했다. 이 방식은 전문 인력과 비용이 많이 소요되었지만, 적어도 책임 소재가 명확했다 — 모든 것이 자기 책임이었다.

클라우드가 등장하면서 인프라의 일부를 CSP(Cloud Service Provider, 클라우드 서비스 제공자)가 운영하게 되었고, **"이 보안 사고는 누구 책임인가?"**라는 질문이 새롭게 생겨났다. 2017년 미국 대형 통신사 Verizon의 고객 데이터 600만 건이 S3 버킷 퍼블릭 노출로 유출되었는데, AWS 인프라 자체에는 문제가 없었고 버킷 접근 설정을 잘못한 고객(파트너 업체) 측 과실이었다. 이 사건은 클라우드에서 보안 책임을 명확히 분담해야 한다는 인식을 확산시켰고, CSP들은 **공유 책임 모델**을 공식화하여 각자의 보안 경계를 문서로 정의하기 시작했다.

즉, 공유 책임 모델은 "클라우드 인프라의 보안은 CSP가, 클라우드 위에서 운영하는 것의 보안은 고객이 책임진다"는 계약적/기술적 분담 체계다.

## 1. 핵심 개념: Why → How → What

### 왜 필요한가 (Why)

클라우드에서는 물리적 서버를 고객이 만질 수 없다. 하이퍼바이저(가상머신을 생성하고 관리하는 소프트웨어 계층)의 보안 패치를 고객이 할 수도 없다. 반대로 CSP는 고객이 S3 버킷에 어떤 데이터를 넣었는지, 그 버킷을 퍼블릭으로 열어두었는지 알 수 없고 관여할 수도 없다. 따라서 **각 계층별로 실제 제어권을 가진 주체가 보안 책임을 진다**는 원칙이 필요하다.

### 어떻게 나뉘는가 (How)

책임 분담의 기준은 **"누가 해당 계층을 실제로 설정하고 운영하는가"**이다.

```
┌─────────────────────────────────────────────┐
│         고객 책임 (Security IN the Cloud)     │
│                                             │
│  데이터 분류/암호화 │ IAM/접근제어           │
│  OS 패치/설정       │ 방화벽(SG/NACL) 규칙   │
│  애플리케이션 보안   │ 네트워크 설정          │
├─────────────────────────────────────────────┤
│         CSP 책임 (Security OF the Cloud)     │
│                                             │
│  물리적 보안/전력    │ 하이퍼바이저 관리      │
│  글로벌 인프라       │ 관리형 서비스 엔진 패치 │
│  하드웨어 폐기       │ 네트워크 인프라 보안    │
└─────────────────────────────────────────────┘
```

- **Security OF the Cloud**: CSP가 클라우드 자체의 인프라를 보호한다. 데이터센터 물리 보안, 하이퍼바이저 패치, 네트워크 백본 보안 등이 해당된다.
- **Security IN the Cloud**: 고객이 클라우드 위에서 운영하는 것을 보호한다. 데이터 암호화, IAM(Identity and Access Management, 사용자와 권한을 관리하는 서비스) 설정, 방화벽 규칙 등이 해당된다.

### 무엇이 나뉘는가 (What)

## 2. 서비스 모델별 책임 범위

서비스 모델에 따라 고객이 관리하는 계층의 범위가 달라진다. **관리형 서비스를 많이 사용할수록 CSP에 보안 책임 위임 범위가 넓어진다.**

| 계층 | IaaS (EC2) | PaaS (Beanstalk/RDS) | SaaS (S3/DynamoDB) | FaaS (Lambda) |
|------|-----------|---------------------|-------------------|---------------|
| 데이터 | 고객 | 고객 | 고객 | 고객 |
| 애플리케이션 | 고객 | 고객 | CSP | 고객 (함수 코드) |
| 런타임/미들웨어 | 고객 | CSP | CSP | CSP |
| OS | 고객 | CSP | CSP | CSP |
| 가상화/하드웨어 | CSP | CSP | CSP | CSP |

IaaS(Infrastructure as a Service)인 EC2를 사용하면 OS 패치부터 애플리케이션까지 고객이 직접 관리해야 한다. PaaS(Platform as a Service)인 RDS를 사용하면 데이터베이스 엔진 패치는 AWS가 처리하지만, 유지보수 윈도우 설정과 데이터 자체의 보안은 고객 책임이다. FaaS(Function as a Service)인 Lambda를 사용하면 런타임 환경까지 CSP가 관리하지만, 함수 코드의 보안과 IAM 역할 설정은 여전히 고객 책임이다.

## 3. CSP별 차이

| 항목 | AWS | Azure | GCP |
|------|-----|-------|-----|
| 모델 명칭 | Shared Responsibility | Shared Responsibility | Shared Fate |
| 특징 | 고객/CSP 책임 명확 분리 | 유사 구조 | "함께 보호" 강조, CSP가 더 적극적 |
| 보안 기본값 | 대부분 비활성화 (고객 설정) | 일부 기본 활성화 | 많은 기능 기본 활성화 |
| 컴플라이언스 | Artifact | Trust Center | Compliance Reports Manager |

### GCP의 Shared Fate 모델

GCP는 기존 Shared Responsibility 모델의 한계를 인식하고 **Shared Fate(운명 공동체)** 모델을 제시했다. 기존 모델은 "인프라는 우리가 보호하니, 나머지는 당신 책임"이라는 입장이었는데, 실제로 고객이 보안 설정을 잘못하는 사고가 빈번했다. GCP는 이 문제를 줄이기 위해 CSP가 안전한 기본값과 도구를 적극적으로 제공하는 방향으로 모델을 전환했다.

```
기존 Shared Responsibility:
  "우리는 인프라를 보호하고, 나머지는 당신 책임"

GCP Shared Fate:
  "우리가 안전한 기본값과 도구를 제공하여
   고객이 보안을 올바르게 구현할 수 있도록 돕는다"

  → Security Command Center 기본 제공
  → Organization Policy 기본 활성화
  → VPC Service Controls 제공
```

## 4. 보안 경계 (Security Boundary)

보안 경계(Security Boundary)란 서로 다른 보안 수준이나 정책이 적용되는 구분선을 의미한다. 클라우드에서는 물리적 → 논리적 → 네트워크 → 데이터 순으로 4개의 동심원 형태의 보안 경계가 존재한다.

```
┌── 물리적 경계 ──────────────────────────┐
│  데이터센터 물리 보안 (CSP 전담)         │
│                                         │
│  ┌── 논리적 경계 ───────────────────┐   │
│  │  계정 격리 (IAM, Organizations)   │   │
│  │                                  │   │
│  │  ┌── 네트워크 경계 ──────────┐   │   │
│  │  │  VPC, 서브넷, SG, NACL    │   │   │
│  │  │                          │   │   │
│  │  │  ┌── 데이터 경계 ────┐   │   │   │
│  │  │  │  암호화, 접근제어  │   │   │   │
│  │  │  └──────────────────┘   │   │   │
│  │  └──────────────────────────┘   │   │
│  └──────────────────────────────────┘   │
└─────────────────────────────────────────┘
```

- **물리적 경계**: 데이터센터의 출입 통제, 감시 카메라, 환경 제어 등. CSP가 전담한다.
- **논리적 경계**: AWS Organizations(여러 AWS 계정을 중앙에서 관리하는 서비스)와 IAM으로 계정 간 격리를 구현한다.
- **네트워크 경계**: VPC(Virtual Private Cloud, 가상 사설 네트워크), 서브넷, SG(Security Group, 인스턴스 레벨 방화벽), NACL(Network ACL, 서브넷 레벨 방화벽)로 트래픽을 제어한다.
- **데이터 경계**: 암호화와 세밀한 접근 제어로 데이터 자체를 보호한다.

## 5. 실무에서 흔한 책임 오해

| 오해 | 실제 |
|------|------|
| "S3는 AWS가 관리하니 안전" | 버킷 정책/ACL은 고객 책임 (퍼블릭 노출 사고 빈발) |
| "RDS 패치는 AWS가 알아서" | 엔진 패치는 AWS, 유지보수 윈도우 설정은 고객 |
| "방화벽은 AWS가 관리" | SG/NACL 규칙 설정은 전적으로 고객 책임 |
| "데이터 백업은 자동" | 자동 백업 설정/보존 기간은 고객이 결정 |
| "Lambda는 서버가 없으니 보안 걱정 없음" | 함수 코드 보안, IAM 역할, 환경변수 관리는 고객 |

## 6. 공유 책임 모델 구현 체크리스트

| 영역 | 확인 항목 |
|------|----------|
| **계정** | Root MFA 활성화, 장기 Access Key 미사용 |
| **IAM** | 최소 권한, 정기 권한 리뷰, 미사용 계정 삭제 |
| **네트워크** | VPC 설계, 0.0.0.0/0 인바운드 최소화, VPC Endpoint |
| **데이터** | 전송 중/저장 시 암호화, S3 Block Public Access |
| **로깅** | CloudTrail 전 리전 활성화, VPC Flow Logs |
| **패치** | EC2 OS 패치 자동화 (SSM Patch Manager) |
| **탐지** | GuardDuty 활성화, Security Hub 중앙 관리 |
| **백업** | 자동 백업 설정, 교차 리전 복사, 복구 테스트 |

## 실무 팁

- **신규 계정 첫 날 체크리스트**: Root MFA 활성화 -> CloudTrail 전 리전 활성화 -> GuardDuty 활성화 -> S3 Block Public Access 계정 레벨 활성화
- **AWS Trusted Advisor**: 무료 Tier에서도 보안 관련 5가지 항목(Root MFA, SG 개방 포트 등)을 검사 가능
- **Config Conformance Pack**: 규정 준수 템플릿(CIS Benchmark, NIST 등)을 한 번에 배포하여 자동 감사 시작 가능

---

## 참고문헌 (References)

- [AWS 공유 책임 모델](https://aws.amazon.com/compliance/shared-responsibility-model/)
- [Google Cloud Shared Fate 모델](https://cloud.google.com/security/overview/shared-fate-model)
- [Azure 공유 책임 모델](https://learn.microsoft.com/en-us/azure/security/fundamentals/shared-responsibility)
- [CNCF - Cloud Native Security Whitepaper](https://github.com/cncf/tag-security/blob/main/security-whitepaper/v2/cloud-native-security-whitepaper.md)
- [CSA (Cloud Security Alliance) - Cloud Controls Matrix](https://cloudsecurityalliance.org/research/cloud-controls-matrix/)
- Verizon 데이터 유출 사고 (2017): S3 버킷 퍼블릭 노출로 600만 건의 고객 데이터 유출 - [UpGuard 보고서](https://www.upguard.com/breaches/verizon-cloud-leak)
