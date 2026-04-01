# IAM (Identity and Access Management)

## 등장 배경

클라우드 이전의 전통적인 IT 환경에서는 서버실에 물리적으로 접근할 수 있는 사람이 곧 관리자였고, 네트워크 내부에 있으면 대부분의 리소스에 접근이 가능했다. 접근 제어는 주로 OS 계정(root, admin)과 네트워크 방화벽에 의존했다.

클라우드 환경에서는 상황이 근본적으로 달라졌다. 수백 개의 서비스와 수천 개의 API가 존재하고, 하나의 조직에서 수십~수백 명이 동시에 접근하며, 서비스끼리도 API를 호출한다. **"누가, 어떤 리소스에, 어떤 작업을, 어떤 조건에서 할 수 있는가"**를 세밀하게 제어할 수 있는 중앙화된 시스템이 필요해졌고, 이것이 IAM(Identity and Access Management, 신원 및 접근 관리)이다.

IAM은 인증(Authentication, 이 요청이 누구인지 확인)과 인가(Authorization, 이 사람이 이 작업을 해도 되는지 판단)를 클라우드 리소스 전체에 걸쳐 통합 관리한다.

## 1. IAM 정책 구조

IAM 정책(Policy)은 JSON 형식으로 작성된 권한 정의 문서다. 하나의 정책은 여러 개의 Statement(선언)로 구성되며, 각 Statement는 "누가 무엇을 할 수 있는가"를 정의한다.

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",           // Allow 또는 Deny
    "Action": "s3:GetObject",    // 허용할 API 액션
    "Resource": "arn:aws:s3:::my-bucket/*",  // 대상 리소스
    "Condition": {               // 조건부 적용
      "IpAddress": {"aws:SourceIp": "10.0.0.0/8"}
    }
  }]
}
```

- **Effect**: 허용(Allow) 또는 거부(Deny)를 지정한다.
- **Action**: 허용/거부할 AWS API 작업이다. `s3:GetObject`는 S3 객체 읽기를 의미한다.
- **Resource**: 정책이 적용될 대상 리소스의 ARN(Amazon Resource Name, AWS 리소스를 고유하게 식별하는 문자열)이다.
- **Condition**: 특정 조건에서만 정책이 적용되도록 제한한다. 위 예시는 소스 IP가 `10.0.0.0/8` 대역일 때만 허용한다.

### 정책 평가 로직: 왜 이 순서인가

AWS IAM의 정책 평가는 다음 순서로 진행된다. 이 순서가 존재하는 이유는 **보안에서는 "거부"가 "허용"보다 항상 우선해야 하며, 상위 조직의 제한이 하위 계정의 허용을 반드시 제약해야 하기 때문**이다.

```
요청 수신
  │
  ├── 1. 명시적 Deny 존재? → YES → 거부
  │      (어디서든 Deny가 있으면 무조건 거부. 보안의 최우선 원칙)
  │
  ├── 2. SCP 허용? → NO → 거부
  │      (조직 레벨의 가드레일. 아무리 계정 내에서 허용해도
  │       SCP에서 차단하면 불가. 조직 관리자 > 계정 관리자)
  │
  ├── 3. Permission Boundary 허용? → NO → 거부
  │      (개별 사용자/역할의 최대 권한 한도. IAM 관리자가
  │       개발자에게 "이 범위 안에서만 자유롭게 권한을 줘"라고
  │       설정하는 안전장치)
  │
  ├── 4. Identity/Resource Policy 허용? → YES → 허용
  │      (실제 권한 부여. 사용자 정책 또는 리소스 정책에
  │       명시적 Allow가 있어야 접근 가능)
  │
  └── 5. 기본값 → 묵시적 거부 (Implicit Deny)
         (아무 정책도 매칭되지 않으면 기본적으로 거부)
```

이 순서의 핵심 설계 원칙은 다음과 같다:
- **Deny 우선**: 명시적 Deny는 어떤 Allow보다 항상 우선한다. 이는 "실수로 너무 넓은 권한을 줘도 Deny 정책으로 제한할 수 있다"는 안전장치를 제공한다.
- **상위 제한 우선**: SCP(Service Control Policy, 조직 레벨 권한 제한)는 개별 계정의 IAM 정책보다 상위에서 평가된다. 조직 관리자가 "이 계정에서는 특정 리전만 사용 가능"이라고 SCP를 걸면, 계정 내 AdministratorAccess 권한이 있어도 해당 리전 제한을 넘을 수 없다.
- **기본 거부**: 명시적으로 허용되지 않은 모든 것은 거부된다(Deny by default). 이는 보안의 기본 원칙인 "화이트리스트 접근법"이다.

## 2. 정책 유형별 비교

| 유형 | 적용 대상 | 교차 계정 | 용도 |
|------|----------|----------|------|
| Identity-based | User, Group, Role | X | 주체에 권한 부여 |
| Resource-based | S3, SQS, Lambda 등 | O | 리소스에 접근 허용 |
| SCP | Organizations OU/계정 | X | 계정 최대 권한 경계 |
| Permission Boundary | User, Role | X | 개별 주체 최대 권한 |
| Session Policy | STS 세션 | X | 임시 세션 권한 제한 |
| VPC Endpoint Policy | VPC Endpoint | X | 엔드포인트 접근 제한 |

- **Identity-based Policy**: 사용자, 그룹, 역할에 부착하여 "이 주체가 무엇을 할 수 있는가"를 정의한다.
- **Resource-based Policy**: S3 버킷 정책처럼 리소스에 부착하여 "이 리소스에 누가 접근할 수 있는가"를 정의한다. 교차 계정 접근을 허용할 수 있는 유일한 정책 유형이다.
- **SCP(Service Control Policy)**: AWS Organizations에서 OU(Organizational Unit, 계정을 묶는 조직 단위)나 계정에 적용하여 해당 범위 내의 최대 권한을 제한한다. SCP 자체는 권한을 부여하지 않고 **상한선**만 설정한다.
- **Permission Boundary**: IAM 관리자가 개발자에게 IAM 권한 생성을 위임할 때, "이 범위 안에서만 권한을 줄 수 있다"는 한도를 설정하는 데 사용한다.

## 3. IAM Role과 STS

IAM Role(역할)은 영구적인 자격증명(Access Key)이 아닌 **임시 자격증명**을 발급받아 사용하는 방식이다. STS(Security Token Service)가 임시 자격증명을 발급하는 서비스다.

```
교차 계정 접근 (Cross-Account):

[계정 A: 개발]           [계정 B: 프로덕션]
  │                          │
  └── AssumeRole 요청 ──→ [Role: ProdReadOnly]
      (STS)                   │
      ←── 임시 자격증명 ──────┘
      (AccessKey + SecretKey + SessionToken)
      (기본 1시간, 최대 12시간)
```

임시 자격증명은 만료 시간이 있어 유출되더라도 피해 범위가 제한된다. 반면 장기 Access Key는 명시적으로 비활성화하기 전까지 영구적으로 유효하다.

### STS 주요 API

| API | 용도 |
|-----|------|
| AssumeRole | IAM Role의 임시 자격증명 획득 |
| AssumeRoleWithSAML | SAML IdP(Security Assertion Markup Language Identity Provider, 기업 인증 시스템) 인증 후 Role 획득 |
| AssumeRoleWithWebIdentity | OIDC IdP(OpenID Connect Identity Provider, Google/Cognito 등 웹 기반 인증) 인증 후 Role 획득 |
| GetSessionToken | MFA(Multi-Factor Authentication, 다중 인증) 인증 후 임시 토큰 획득 |

## 4. 최소 권한 원칙 (Least Privilege)

최소 권한 원칙이란 **업무 수행에 필요한 최소한의 권한만 부여하는 보안 원칙**이다. 이 원칙이 중요한 이유는, 과도한 권한을 가진 계정이 침해되면 공격자가 해당 권한을 모두 악용할 수 있기 때문이다.

### 구현 로드맵

```
Phase 1: 현황 파악
  → IAM Access Analyzer로 외부 접근 분석
    (다른 계정이나 인터넷에서 접근 가능한 리소스를 자동 탐지)
  → Credential Report로 미사용 계정/키 식별
    (90일 이상 미사용 Access Key, MFA 미설정 계정 등을 CSV로 출력)

Phase 2: 권한 축소
  → CloudTrail 로그에서 실제 사용 API 추출
    (최근 90일간 실제로 호출한 API만 파악하여 정책에 반영)
  → IAM Access Advisor로 미사용 서비스 권한 제거
    (각 서비스별 마지막 접근 일시를 확인하여 불필요한 권한 제거)
  → aws:RequestedRegion 조건으로 리전 제한
    (서울 리전만 사용하는 팀에게 다른 리전 접근을 차단)

Phase 3: 자동화
  → Config Rules로 과도한 권한 자동 탐지
  → Lambda로 미사용 Access Key 자동 비활성화
  → 정기 권한 리뷰 프로세스 수립 (분기별)
```

## 5. ABAC vs RBAC

RBAC(Role-Based Access Control)과 ABAC(Attribute-Based Access Control)은 접근 제어의 두 가지 주요 모델이다.

| 구분 | RBAC (Role-Based) | ABAC (Attribute-Based) |
|------|-------------------|----------------------|
| 권한 기반 | 역할 (Role) | 속성 (Tag) |
| 확장성 | 역할 수 증가 시 관리 복잡 | 태그 기반으로 유연한 확장 |
| 정책 수 | 역할별 정책 필요 | 소수의 정책으로 다수 제어 |
| 예시 | DevRole, OpsRole 각각 정책 | `project=X` 태그 리소스만 접근 |

### ABAC이 등장한 이유

RBAC은 역할이 늘어날수록 정책 수가 폭발적으로 증가한다. 예를 들어, 5개 프로젝트 x 3개 환경(dev/staging/prod) x 4개 역할(admin/dev/ops/audit) = 60개의 IAM Role과 정책이 필요하다. 프로젝트가 추가될 때마다 새 Role과 정책을 만들어야 한다.

ABAC은 이 문제를 해결한다. **태그(Tag)**를 사용하여 "사용자의 project 태그 값과 리소스의 project 태그 값이 같으면 접근 허용"이라는 단일 정책으로 모든 프로젝트를 커버할 수 있다.

```
조건: 사용자의 project 태그 = 리소스의 project 태그
효과: 같은 프로젝트 리소스만 접근 허용

장점:
  - 새 프로젝트 추가 시 정책 수정 불필요
  - 태그만 부여하면 자동으로 권한 적용
  - IAM 정책 수 폭발 방지
```

## 6. 교차계정 접근 패턴

멀티 계정 환경에서 다른 계정의 리소스에 접근하는 4가지 패턴이 있다.

```
패턴 1: Resource-based Policy (S3, SQS 등)
  [계정 A] ──→ [계정 B의 S3 Bucket Policy에 계정 A 허용]
  → 별도 Role 전환 없이 직접 접근. S3, SQS, Lambda, SNS 등 지원

패턴 2: IAM Role AssumeRole
  [계정 A] ──AssumeRole──→ [계정 B의 Role] ──→ [계정 B 리소스]
  → 가장 범용적인 방식. 모든 서비스에서 사용 가능

패턴 3: AWS RAM (Resource Access Manager)
  [계정 A] ←── 공유 ──→ [계정 B]
  (Transit Gateway, 서브넷, License Manager 등)
  → 특정 리소스 유형을 Organizations 내에서 공유하는 전용 서비스

패턴 4: IAM Identity Center (SSO)
  [사용자] ──SSO Portal──→ [계정 A | 계정 B | 계정 C]
  (가장 권장되는 멀티 계정 접근 방식)
  → 사용자가 웹 포털에서 계정/역할을 선택하여 콘솔/CLI 접근
```

## 7. IAM 보안 모범 사례

| 원칙 | 구현 방법 |
|------|----------|
| Root 계정 보호 | MFA 활성화, Access Key 삭제, 일상 작업 미사용 |
| 장기 자격증명 지양 | IAM Role + STS 사용, Access Key 90일 로테이션 |
| MFA 강제 | IAM 조건에 `aws:MultiFactorAuthPresent` 추가 |
| 권한 분리 | 관리자/운영자/감사자 역할 분리 |
| 서비스 계정 | EC2/Lambda에 IAM Role 부여, 절대 Access Key 하드코딩 금지 |
| 감사 | CloudTrail + Access Analyzer 상시 운영 |
| 비상 접근 | Break-glass 계정 (MFA + 강력한 비밀번호, 알림 설정) |

## 8. 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 사용자/그룹/역할 | IAM | Cloud IAM | Azure AD / Entra ID |
| SSO | IAM Identity Center | Cloud Identity | Entra ID SSO |
| 임시 자격증명 | STS AssumeRole | Service Account impersonation | Managed Identity |
| 권한 분석 | Access Analyzer | IAM Recommender | Privileged Identity Management |
| 계정 조직 | Organizations + SCP | Organization Policy | Management Groups + Azure Policy |

## 주의사항

- **Access Key 유출 대응**: AWS는 유출된 키를 자동 탐지하여 AWSCompromisedKeyQuarantine 정책을 자동 부착한다. 이 정책은 해당 키로 새로운 리소스 생성이나 권한 상승을 차단한다. 유출 발견 시 즉시 키를 비활성화하고 CloudTrail에서 해당 키의 활동 이력을 확인해야 한다.
- **IAM 정책 크기 제한**: 관리형 정책 최대 6,144자, 인라인 정책 최대 2,048자. 초과 시 정책 분리 또는 ABAC 방식으로 전환해야 한다.
- **서비스 연결 역할(SLR, Service-Linked Role)**: AWS 서비스가 다른 AWS 서비스를 호출하기 위해 자동 생성하는 역할이다. 예를 들어 ECS가 ELB를 관리하기 위한 역할이 자동 생성된다. 삭제 시 해당 서비스 동작에 영향을 주므로 반드시 의존 관계를 확인해야 한다.

---

## 참고문헌 (References)

- [AWS IAM 공식 문서](https://docs.aws.amazon.com/IAM/latest/UserGuide/)
- [AWS IAM 모범 사례](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html)
- [AWS IAM Policy Evaluation Logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html)
- [Google Cloud IAM 문서](https://cloud.google.com/iam/docs)
- [Azure Entra ID 문서](https://learn.microsoft.com/en-us/entra/identity/)
- [NIST SP 800-63 - Digital Identity Guidelines](https://pages.nist.gov/800-63-3/)
