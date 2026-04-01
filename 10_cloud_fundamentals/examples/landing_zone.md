# 클라우드 랜딩존 설계 예제

## 등장 배경

기업이 클라우드를 처음 도입할 때, 하나의 AWS 계정에 모든 서비스를 배치하는 것이 일반적이었다. 하지만 조직이 성장하고 워크로드가 늘어나면 다음과 같은 문제가 발생했다:

1. **보안 격리 불가**: 개발 환경과 프로덕션 환경이 같은 계정에 있으면, 개발자의 실수가 프로덕션에 직접 영향을 미칠 수 있다.
2. **비용 추적 불가**: 팀 A와 팀 B의 리소스가 같은 계정에 섞여 있으면, 어떤 팀이 얼마를 사용하는지 분리할 수 없다.
3. **권한 관리 어려움**: 하나의 계정에서 IAM 정책으로 세밀하게 격리하는 것은 복잡하고 실수에 취약하다.

이 문제를 해결하기 위해 **멀티 계정 구조 + 네트워크 설계 + 보안 기준선 + 자동화**를 통합한 초기 설정 패턴을 **랜딩존(Landing Zone)**이라고 부르게 되었다.

---

## 랜딩존이란?

**랜딩존(Landing Zone)**: 클라우드 환경을 안전하고 확장 가능하게 사용하기 위한 **기반 아키텍처**이다. 비행기가 착륙하는 활주로(Landing Zone)처럼, 새로운 워크로드가 클라우드에 안전하게 "착륙"할 수 있는 표준화된 기반을 의미한다. 멀티 계정 전략, 네트워크, 보안, 거버넌스를 포함하는 초기 설정이다.

---

## 멀티 계정 구조 (AWS 기준) — Why: 왜 계정을 나누는가

**핵심 원리:** AWS 계정은 가장 강력한 격리 경계다. 같은 계정 내의 리소스는 IAM 정책으로 격리하지만 실수의 여지가 있고, 계정이 다르면 명시적으로 허용하지 않는 한 접근 자체가 불가능하다. 따라서 **환경(Dev/Prod)별, 목적(보안/네트워크/워크로드)별로 계정을 분리**하는 것이 모범 사례다.

```
┌─────────────────────────────────────────┐
│           AWS Organization              │
│  ┌──────────────────────────────────┐   │
│  │        Management Account        │   │
│  │  (조직 관리, 통합 빌링)           │   │
│  └──────────────────────────────────┘   │
│                                         │
│  ┌── Security OU ────────────────────┐  │
│  │  [Log Archive]   [Security Hub]   │  │
│  │  (중앙 로그)      (보안 감사)      │  │
│  └───────────────────────────────────┘  │
│                                         │
│  ┌── Infrastructure OU ─────────────┐   │
│  │  [Network]       [Shared Svc]    │   │
│  │  (Transit GW)    (CI/CD, AD)     │   │
│  └───────────────────────────────────┘  │
│                                         │
│  ┌── Workloads OU ──────────────────┐   │
│  │  [Prod-A]  [Prod-B]  [Staging]   │   │
│  │  [Dev-A]   [Dev-B]   [Sandbox]   │   │
│  └───────────────────────────────────┘  │
└─────────────────────────────────────────┘
```

> **OU(Organizational Unit)**: AWS Organizations에서 계정을 논리적으로 그룹화하는 단위. OU에 SCP(서비스 제어 정책)를 적용하면 하위 모든 계정에 일괄 적용된다.
> **통합 빌링(Consolidated Billing)**: 여러 계정의 비용을 하나의 청구서로 합쳐서 관리. 합산 사용량에 대해 볼륨 할인이 적용되어 비용 절감 효과도 있다.

### 핵심 계정 역할

| 계정 | 역할 | 주요 서비스 | 왜 별도 계정인가 |
|------|------|-----------|----------------|
| **Management** | 조직 관리, 통합 빌링 | Organizations, SSO | 조직 전체를 관리하는 최상위 계정. 워크로드를 여기에 배치하면 안 됨 |
| **Log Archive** | 모든 계정 로그 중앙 수집 | S3, CloudTrail 집약 | 로그가 삭제/변조되지 않도록 별도 격리. 보안 감사 시 단일 지점에서 조회 |
| **Security** | 보안 감사, 컴플라이언스 | GuardDuty, Security Hub, Config | 보안 도구를 워크로드 계정과 분리하여 독립적 감사 가능 |
| **Network** | 공유 네트워크 관리 | Transit Gateway, VPN, Direct Connect | 네트워크 변경의 영향 범위를 격리. 네트워크 팀만 접근 |
| **Shared Services** | 공통 인프라 | CI/CD, Container Registry, AD | 모든 워크로드가 공통으로 사용하는 서비스를 한 곳에서 관리 |
| **Workload** | 실제 워크로드 (환경별) | EC2, RDS, EKS 등 | 환경별(Prod/Dev) 격리로 개발 실수가 프로덕션에 영향을 미치지 않게 함 |

---

## 네트워크 설계

### Why: 왜 Transit Gateway를 사용하는가

VPC가 10개일 때 각각 VPC Peering으로 연결하면 **10×9÷2 = 45개의 Peering 연결**이 필요하다. VPC가 늘어날수록 관리가 불가능해진다. **Transit Gateway(TGW)**는 중앙 허브 역할을 하여, 모든 VPC가 TGW 하나에 연결되면 상호 통신이 가능해진다.

```
┌──────────────────────────────────────┐
│         Transit Gateway              │
│  (중앙 네트워크 허브)                  │
├──────┬──────┬──────┬────────────────┤
│Prod  │Stage │Dev   │ Shared        │
│VPC   │VPC   │VPC   │ Services VPC  │
│10.1  │10.2  │10.3  │ 10.0          │
│.0.0  │.0.0  │.0.0  │ .0.0          │
│/16   │/16   │/16   │ /16           │
└──────┴──────┴──────┴────────────────┘
         │
    [Direct Connect / VPN]
         │
    [온프레미스 DC]
```

### CIDR 설계 원칙

> **CIDR(Classless Inter-Domain Routing)**: IP 주소 범위를 표현하는 방식. 예: 10.1.0.0/16은 10.1.0.0 ~ 10.1.255.255 범위(65,536개 IP)를 의미한다. /16은 첫 16비트가 네트워크 주소라는 뜻이다.

| 원칙 | 설명 | 이유 |
|------|------|------|
| 겹치지 않는 CIDR | 모든 VPC, 온프레미스 대역이 고유 | CIDR이 겹치면 라우팅 충돌로 통신 불가 |
| 충분한 IP 범위 | /16 이상으로 확장 여유 확보 | /16 = 65,536개 IP. 향후 서브넷 추가 시 부족하지 않게 |
| 서브넷 표준화 | Public/Private/DB 서브넷 패턴 통일 | 모든 VPC에 동일 구조를 적용하여 운영 일관성 확보 |
| IP 주소 관리 | IPAM(IP Address Manager)으로 중앙 관리 | 계정/VPC가 늘어나면 수동 관리가 불가능 |

---

## 보안 기준선 (Security Baseline)

### SCP (Service Control Policy)

**SCP**: AWS Organizations에서 OU 또는 계정에 적용하는 **최상위 권한 제한 정책**. IAM 정책보다 우선하여, SCP에서 거부(Deny)된 행위는 아무리 IAM에서 허용해도 실행할 수 없다.

```json
{
  "Effect": "Deny",
  "Action": [
    "ec2:RunInstances"
  ],
  "Condition": {
    "StringNotEquals": {
      "aws:RequestedRegion": ["ap-northeast-2", "us-east-1"]
    }
  }
}
```

이 SCP는 허용된 리전(서울, 버지니아) 외에서 EC2 인스턴스 생성을 차단한다. 실수로 다른 리전에 리소스를 생성하여 비용이 발생하거나 데이터가 분산되는 것을 원천 방지한다.

### 보안 가드레일

> **가드레일(Guardrail)**: 허용된 범위를 벗어나지 않도록 하는 자동화된 보호 장치. "예방" 가드레일은 금지 행위를 차단하고, "탐지" 가드레일은 비준수 상태를 발견하여 알린다.

| 가드레일 | 유형 | 설명 | 동작 방식 |
|----------|------|------|----------|
| 리전 제한 | 예방 | 허가된 리전에서만 리소스 생성 | SCP Deny 정책 |
| 루트 사용 금지 | 예방 | 루트 계정 사용 시 알림 | CloudTrail + EventBridge + SNS 알림 |
| S3 퍼블릭 차단 | 예방 | S3 버킷 퍼블릭 접근 원천 차단 | S3 Block Public Access 계정 수준 활성화 |
| 암호화 필수 | 예방 | EBS, RDS 암호화 미적용 시 차단 | SCP로 암호화 없는 리소스 생성 거부 |
| CloudTrail 필수 | 탐지 | 모든 계정에서 API 로깅 활성화 | Config Rule로 비활성 탐지 → 자동 알림 |
| Config Rules | 탐지 | 비준수 리소스 자동 탐지 | 예: "Security Group에서 0.0.0.0/0 Inbound 허용" 탐지 |

---

## IAM 설계

### Why: 왜 SSO(Single Sign-On)를 사용하는가

10개 이상의 계정이 있을 때 각 계정에 개별 IAM 사용자를 만들면, 퇴사자 처리 시 모든 계정에서 일일이 삭제해야 한다. **SSO(IAM Identity Center)**를 사용하면 하나의 중앙 ID로 모든 계정에 역할 기반 접근이 가능하다.

```
AWS SSO (IAM Identity Center):
  ┌─────────────────────────────┐
  │ 역할 기반 접근 제어 (RBAC)    │
  │                             │
  │ Admin     → Management 계정 │
  │ SecOps    → Security 계정   │
  │ NetOps    → Network 계정    │
  │ Developer → Dev 계정 (제한) │
  │ ReadOnly  → Prod 계정 (읽기)│
  └─────────────────────────────┘
  
  외부 IdP (Okta, Azure AD) 연동 → SSO
  → 퇴사 시 IdP에서 비활성화하면 모든 AWS 계정 접근이 자동 차단
```

> **RBAC(Role-Based Access Control)**: 사용자 개인이 아닌 "역할(Role)"에 권한을 할당하는 방식. 새 팀원이 합류하면 역할만 부여하면 되므로 관리가 효율적이다.
> **IdP(Identity Provider)**: Okta, Azure AD(Entra ID) 등 사용자 인증을 중앙에서 관리하는 시스템

---

## 자동화: IaC 구성

### Why: 왜 IaC로 랜딩존을 구성하는가

랜딩존의 VPC, IAM, 보안 설정을 콘솔에서 수동으로 하면, 새 계정을 만들 때마다 같은 작업을 반복해야 하고 설정 실수가 누적된다. **IaC(Infrastructure as Code)**로 정의하면 모든 계정에 동일한 설정을 자동 적용할 수 있다.

```
landing-zone/
├── terraform/
│   ├── organization/     # OU, 계정, SCP 정의
│   ├── networking/       # VPC, TGW, 서브넷 정의
│   ├── security/         # GuardDuty, Config, CloudTrail 설정
│   ├── iam/              # SSO, 역할, 정책 정의
│   └── baseline/         # 신규 계정 기본 설정
├── modules/
│   ├── vpc/              # VPC 모듈 (재사용 가능)
│   ├── account-baseline/ # 계정 초기화 모듈
│   └── security-baseline/# 보안 기준선 모듈
└── pipelines/
    └── account-vending/  # 신규 계정 자동 생성 파이프라인
```

### Account Vending Machine

**Account Vending Machine**: 새 팀/서비스를 위한 AWS 계정을 요청하면 자동으로 생성하고, 보안 기준선까지 적용하여 바로 사용 가능한 상태로 제공하는 자동화 파이프라인이다.

```
신규 팀 계정 요청 (예: Jira 티켓 또는 Service Catalog 요청)
    ↓
[Terraform + CI/CD 파이프라인]
    ↓
자동 생성:
  1. AWS 계정 생성 (Organizations API)
  2. 적절한 OU에 배치
  3. VPC + 서브넷 생성 (표준 CIDR 할당)
  4. Security Baseline 적용 (CloudTrail, Config, GuardDuty 활성화)
  5. SSO 역할 할당 (요청 팀에 Developer 역할 부여)
  6. Transit Gateway에 연결
    ↓
[30분 내 사용 가능한 계정 제공]
```

---

## AWS Control Tower vs 커스텀

| 구분 | Control Tower | 커스텀 랜딩존 (Terraform) |
|------|-------------|------------------------|
| 구축 시간 | 수 시간 | 수 주~수 개월 |
| 유연성 | AWS가 정의한 구조 내에서 제한적 커스터마이징 | 완전 커스텀 (VPC CIDR, OU 구조, SCP 모두 자유) |
| 가드레일 | AWS가 사전 정의한 약 400개 가드레일 | 직접 설계하여 조직 요구에 맞춤 |
| 적합 대상 | 중소규모, 빠른 시작, 클라우드 초기 도입 | 대규모, 특수 규제 요구, 기존 Terraform 역량 보유 |
| 유지보수 | AWS가 업데이트 관리 | 직접 유지보수 필요 |

---

## 주의사항

- 랜딩존의 **VPC CIDR 설계는 나중에 변경하기 매우 어렵다**. VPC의 CIDR 범위는 축소가 불가능하고, 확장도 보조 CIDR 추가로만 가능하다. 향후 5년간의 확장을 고려하여 충분히 넓은 IP 범위(/16)를 할당하라. 온프레미스 대역과 겹치지 않도록 사전에 전체 IP 체계를 설계하라.
- **SCP는 루트 계정에도 적용된다.** SCP 설정 실수로 자기 자신(Management Account)을 잠글 수 있으므로, 반드시 테스트 OU에서 먼저 검증 후 적용하라. SCP를 Production OU에 바로 적용하지 말 것.
- Account Vending Machine은 Terraform + CI/CD 파이프라인으로 구현하되, 계정 생성 후 반드시 **Security Baseline(CloudTrail, Config, GuardDuty)이 자동 활성화**되도록 구성하라. 보안 기준선 없이 계정이 제공되면 보안 사각지대가 된다.

---

## 참고문헌

- [AWS Control Tower Documentation](https://docs.aws.amazon.com/controltower/latest/userguide/what-is-control-tower.html)
- [AWS Organizations Best Practices](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_best-practices.html)
- [Azure Landing Zone Documentation](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/ready/landing-zone/)
- [Google Cloud Foundation Toolkit](https://cloud.google.com/docs/terraform/blueprints/terraform-blueprints)
