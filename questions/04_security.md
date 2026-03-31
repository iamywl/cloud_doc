# 보안 (Security) - 서술형 문제

> **카테고리**: 보안
> **문항 범위**: Q39 ~ Q49
> **난이도 분포**: 초급 3 / 중급 4 / 고급 4
> **관련 개념서**: [클라우드 보안](../system_design/10_security.md)

---

## Q39. 클라우드의 공유 책임 모델(Shared Responsibility Model)을 설명하시오. `초급`

클라우드 서비스 제공자(CSP)와 고객 간 보안 책임의 분담 구조를 설명하고, 서비스 모델(IaaS/PaaS/SaaS)에 따른 책임 범위 변화를 서술하시오.

<details>
<summary><b>답안 보기</b></summary>

### 1. 공유 책임 모델 개요

공유 책임 모델은 클라우드 보안을 **CSP 책임(Security OF the Cloud)**과 **고객 책임(Security IN the Cloud)**으로 분리하는 프레임워크이다.

### 2. AWS(CSP) 책임 영역

| 영역 | 세부 항목 |
|------|----------|
| 물리적 인프라 | 데이터센터 물리 보안, 전력, 냉각, 네트워크 |
| 하이퍼바이저 | 가상화 계층 보안, 호스트 OS 패치 |
| 관리형 서비스 | RDS 엔진 패치, Lambda 런타임, S3 내부 복제 |

### 3. 고객 책임 영역

| 영역 | 세부 항목 |
|------|----------|
| 데이터 암호화 | 전송 중(TLS), 저장 시(KMS) 암호화 적용 |
| IAM | 사용자/역할/정책 관리, MFA 적용, 최소 권한 |
| 네트워크 보안 | Security Group, NACL 규칙 설정 |
| OS 패치 | EC2 인스턴스의 운영체제 보안 업데이트 |
| 애플리케이션 보안 | 시큐어 코딩, 취약점 스캐닝, WAF 규칙 |

### 4. 서비스 모델별 책임 범위

```
고객 책임 범위
  ▲
  │  ┌─────────┐
  │  │  IaaS   │ → 고객 책임 가장 넓음 (OS부터 관리)
  │  ├─────────┤
  │  │  PaaS   │ → 중간 (애플리케이션, 데이터만 관리)
  │  ├─────────┤
  │  │  SaaS   │ → 고객 책임 가장 좁음 (데이터/접근 관리만)
  ▼  └─────────┘
```

- **IaaS**(EC2): 고객이 OS 패치, 미들웨어, 런타임, 앱, 데이터 모두 관리
- **PaaS**(Elastic Beanstalk): CSP가 OS/런타임 관리, 고객은 앱 코드와 데이터 관리
- **SaaS**(S3, DynamoDB): 고객은 데이터 암호화와 접근 제어만 관리

</details>

---

## Q40. IAM의 핵심 구성 요소와 최소 권한 원칙을 설명하시오. `초급`

IAM(Identity and Access Management)의 구성 요소를 설명하고, 최소 권한 원칙(Least Privilege Principle)을 실무에서 구현하기 위한 방안을 서술하시오.

<details>
<summary><b>답안 보기</b></summary>

### 1. IAM 핵심 구성 요소

| 구성 요소 | 설명 |
|-----------|------|
| **User** | 개별 사용자 계정 (콘솔/API 접근) |
| **Group** | 사용자 묶음 (팀/부서별 권한 일괄 부여) |
| **Role** | 임시 권한 부여 (서비스 간 연동, AssumeRole) |
| **Policy** | JSON 형식의 권한 정의 문서 (Allow/Deny, Action, Resource) |

### 2. 정책(Policy) 유형

| 유형 | 적용 대상 | 예시 |
|------|----------|------|
| **Identity-based** | User, Group, Role에 연결 | S3 읽기 권한 정책 |
| **Resource-based** | 리소스에 직접 연결 | S3 버킷 정책, SQS 정책 |
| **SCP** | AWS Organizations의 OU/계정에 연결 | 특정 리전 외 사용 금지 |

### 3. 최소 권한 원칙 구현 방안

**(1) 와일드카드(`*`) 지양**
- 리소스 ARN을 구체적으로 지정하여 권한 범위 최소화
- `arn:aws:s3:::my-bucket/*` (O) vs `arn:aws:s3:::*` (X)

**(2) Condition 활용**
- IP 범위 제한: `aws:SourceIp`
- MFA 필수: `aws:MultiFactorAuthPresent`
- 시간 제한, 태그 기반 접근 제어

**(3) IAM Access Analyzer 활용**
- 미사용 권한 식별 및 제거
- 외부 접근 가능한 리소스 탐지
- CloudTrail 기반 실제 사용 이력을 분석하여 정책 최적화

**(4) 임시 자격 증명 사용**
- IAM Role + STS AssumeRole로 임시 토큰 발급
- 장기 Access Key 사용 지양, 불가피한 경우 90일 주기 로테이션

</details>

---

## Q41. 데이터 암호화의 유형(전송 중/저장 시)과 KMS의 역할을 설명하시오. `초급`

클라우드 환경에서의 데이터 암호화 유형과 AWS KMS(Key Management Service)의 역할 및 Envelope Encryption 방식을 설명하시오.

<details>
<summary><b>답안 보기</b></summary>

### 1. 전송 중 암호화 (In-Transit)

| 기술 | 설명 |
|------|------|
| **TLS 1.2/1.3** | HTTPS를 통한 클라이언트-서버 간 통신 암호화 |
| **ACM** | AWS Certificate Manager로 SSL/TLS 인증서 자동 발급 및 갱신 |
| **VPN / Direct Connect** | 온프레미스-클라우드 간 전용 암호화 채널 |

### 2. 저장 시 암호화 (At-Rest)

| 방식 | 키 관리 | 사용 사례 |
|------|---------|----------|
| **SSE-S3** | AWS가 키를 완전 관리 | 간편한 기본 암호화 |
| **SSE-KMS** | KMS로 키 관리 (감사 추적 가능) | 규정 준수가 필요한 환경 |
| **SSE-C** | 고객이 직접 키 관리/제공 | 완전한 키 통제가 필요한 경우 |

### 3. KMS의 역할

**(1) Envelope Encryption (봉투 암호화)**

```
1. KMS에서 CMK(Customer Master Key)로 DEK(Data Encryption Key) 생성
2. DEK 평문으로 데이터를 암호화
3. DEK 자체를 CMK로 암호화하여 보관
4. 복호화 시: CMK로 DEK 복호화 → DEK로 데이터 복호화
```

- 대용량 데이터를 직접 CMK로 암호화하지 않아 **성능 최적화**
- CMK는 KMS 밖으로 나가지 않아 **보안 강화**

**(2) 키 유형**

| 키 유형 | 설명 |
|---------|------|
| AWS 관리형 키 | `aws/s3`, `aws/ebs` 등 서비스별 자동 생성 |
| 고객 관리형 키 (CMK) | 고객이 생성, 로테이션/삭제 직접 제어 |
| 외부 가져온 키 | 온프레미스 HSM에서 생성한 키를 KMS에 임포트 |

**(3) 키 로테이션**
- 자동 로테이션: 1년 주기 자동 교체 (고객 관리형 키)
- 이전 키는 복호화용으로 보관, 새 키로 암호화 수행

</details>

---

## Q42. WAF(Web Application Firewall)의 동작 원리와 주요 방어 규칙을 설명하시오. `중급`

WAF의 동작 계층, 주요 방어 규칙, 관리 방안을 서술하시오.

<details>
<summary><b>답안 보기</b></summary>

### 1. WAF 동작 원리

WAF는 **L7(애플리케이션 계층) 방화벽**으로, HTTP/HTTPS 요청의 내용을 검사하여 악성 트래픽을 차단한다.

```
클라이언트 → CloudFront/ALB → [AWS WAF] → 애플리케이션
                                  │
                          규칙 평가 (Allow / Block / Count)
```

- 기존 네트워크 방화벽(L3/L4)은 IP/Port만 검사하지만, WAF는 HTTP 헤더, 쿼리스트링, Body 등을 분석
- CloudFront, ALB, API Gateway, AppSync에 연결하여 사용

### 2. 주요 방어 규칙

| 규칙 유형 | 설명 |
|-----------|------|
| **Managed Rules** | AWS 및 마켓플레이스 제공 규칙 (OWASP Top 10, Known Bad Inputs 등) |
| **Rate-based Rules** | 특정 IP의 요청 빈도 제한 (예: 5분간 2,000회 초과 시 차단) |
| **IP/Geo Filtering** | 특정 IP 대역 또는 국가별 허용/차단 |
| **Bot Control** | 자동화된 봇 트래픽 탐지 및 관리 (CAPTCHA, Challenge) |
| **Custom Rules** | 정규표현식 기반 SQL Injection, XSS, Path Traversal 패턴 차단 |

### 3. WAF 운영 방안

- **Count 모드**: 신규 규칙 적용 전 탐지만 수행하여 오탐(False Positive) 확인
- **로깅**: CloudWatch, S3, Kinesis Firehose로 로그 수집 후 분석
- **규칙 우선순위**: 번호가 낮을수록 먼저 평가, 매칭 시 즉시 액션 수행
- **Web ACL 구성**: 여러 규칙을 그룹으로 묶어 관리, 리소스별 하나의 Web ACL 연결

</details>

---

## Q43. DDoS 공격의 유형과 클라우드에서의 방어 전략을 설명하시오. `중급`

DDoS 공격의 유형별 특성과 AWS 환경에서의 다계층 방어 전략을 서술하시오.

<details>
<summary><b>답안 보기</b></summary>

### 1. DDoS 공격 유형

| 유형 | 계층 | 특성 | 예시 |
|------|------|------|------|
| **Volumetric** | L3/L4 | 대량 트래픽으로 네트워크 대역폭 포화 | UDP Flood, DNS Amplification |
| **Protocol** | L3/L4 | 프로토콜 취약점을 이용한 연결 자원 고갈 | SYN Flood, Ping of Death |
| **Application Layer** | L7 | 정상 요청처럼 보이는 공격으로 서버 자원 고갈 | HTTP Flood, Slowloris |

### 2. AWS 방어 전략

**(1) AWS Shield**

| 등급 | 비용 | 기능 |
|------|------|------|
| **Standard** | 무료 (기본 제공) | L3/L4 DDoS 자동 방어, SYN/UDP Flood 방어 |
| **Advanced** | 유료 ($3,000/월) | L7 공격 탐지, 24/7 DRT 전문가 지원, 비용 보호, 실시간 가시성 |

**(2) CloudFront + Auto Scaling 기반 방어**

```
공격 트래픽 → CloudFront (엣지에서 분산 흡수)
                 → WAF (악성 요청 필터링)
                    → ALB + Auto Scaling (부하 분산 및 자동 확장)
```

- **CloudFront**: 전 세계 엣지 로케이션에서 트래픽 분산 흡수
- **WAF**: Rate-based Rule로 IP별 요청 제한, Geo 차단
- **Auto Scaling**: 트래픽 급증 시 자동 확장으로 서비스 유지
- **Route 53**: Anycast 라우팅으로 DNS 공격 분산

**(3) 추가 방어 조치**
- VPC Flow Logs로 비정상 트래픽 패턴 모니터링
- Security Group/NACL로 불필요한 포트/IP 차단
- CloudWatch Alarm으로 트래픽 급증 시 자동 알림

</details>

---

## Q44. Secrets 관리 전략을 설명하시오. (하드코딩 금지 원칙) `중급`

애플리케이션에서 비밀 정보(DB 비밀번호, API 키 등)를 안전하게 관리하기 위한 전략을 서술하시오.

<details>
<summary><b>답안 보기</b></summary>

### 1. 하드코딩 금지 원칙

소스 코드에 비밀번호, API 키, 토큰 등을 직접 작성하면 다음 위험이 발생한다:
- Git 이력에 영구 남아 노출 위험
- 환경별(dev/staging/prod) 설정 변경 불가
- 키 로테이션 시 코드 재배포 필요

### 2. AWS Secrets 관리 도구

| 도구 | 특성 | 사용 사례 |
|------|------|----------|
| **Secrets Manager** | 자동 로테이션, RDS 통합, 비용 발생 | DB 비밀번호, API 키 |
| **SSM Parameter Store** | 무료(Standard), 계층적 경로, 버전 관리 | 설정값, 엔드포인트, 일반 비밀값 |
| **HashiCorp Vault** | 멀티 클라우드, 동적 시크릿, PKI | 하이브리드/멀티 클라우드 환경 |

### 3. Secrets Manager 자동 로테이션

```
1. Secrets Manager에 DB 비밀번호 저장
2. Lambda 함수가 주기적으로 로테이션 실행
3. 새 비밀번호 생성 → DB에 적용 → Secret 업데이트
4. 애플리케이션은 항상 최신 Secret을 조회하여 사용
```

### 4. Kubernetes 환경: External Secrets Operator

```
┌─────────────────┐     ┌──────────────────────┐
│ ExternalSecret   │────→│ AWS Secrets Manager  │
│ (K8s CRD)       │     │ / SSM Parameter Store│
└────────┬────────┘     └──────────────────────┘
         │ 동기화
         ▼
┌─────────────────┐
│ K8s Secret      │ ← 자동 생성/갱신
│ (기존 Pod에서   │
│  마운트/참조)   │
└─────────────────┘
```

- 외부 Secret Store와 Kubernetes Secret을 자동 동기화
- Secret 변경 시 자동 갱신, Pod 재시작 없이 반영 가능(reloader 연동)

### 5. 운영 모범 사례

- `.gitignore`에 `.env`, `credentials` 파일 등록
- pre-commit hook으로 Secret 하드코딩 탐지 (git-secrets, detect-secrets)
- IAM Role 기반 접근 제어로 Secret 조회 권한 제한
- 감사 로그(CloudTrail)로 Secret 접근 이력 추적

</details>

---

## Q45. 컨테이너 보안의 주요 위협과 대응 방안을 서술하시오. `중급`

컨테이너 라이프사이클(빌드/런타임/오케스트레이션) 각 단계별 보안 위협과 대응 방안을 설명하시오.

<details>
<summary><b>답안 보기</b></summary>

### 1. 빌드(Build) 단계 보안

| 위협 | 대응 방안 |
|------|----------|
| 취약한 베이스 이미지 | **최소 이미지** 사용 (Alpine, Distroless, scratch) |
| 알려진 CVE 포함 | **이미지 스캐닝** (Trivy, ECR 스캐닝, Snyk Container) |
| 불필요한 패키지 포함 | 멀티스테이지 빌드로 빌드 도구와 런타임 분리 |
| Secret 포함 | `.dockerignore` 활용, 빌드 시 Secret 주입하지 않기 |

### 2. 런타임(Runtime) 단계 보안

| 위협 | 대응 방안 |
|------|----------|
| root 권한 실행 | **non-root 사용자**로 컨테이너 실행 (`runAsNonRoot: true`) |
| 호스트 커널 공격 | **seccomp/AppArmor** 프로파일로 시스템 콜 제한 |
| 컨테이너 탈출 | `privileged: false`, capability drop |
| 파일시스템 변조 | `readOnlyRootFilesystem: true` 설정 |

### 3. 오케스트레이션(Orchestration) 단계 보안

| 위협 | 대응 방안 |
|------|----------|
| 과도한 Pod 권한 | **Pod Security Standards** (Restricted/Baseline/Privileged) |
| 무제한 네트워크 통신 | **NetworkPolicy**로 Pod 간 통신 제어 (기본 Deny) |
| 미인가 이미지 실행 | Admission Controller로 허용된 레지스트리만 사용 강제 |
| RBAC 미설정 | ServiceAccount별 최소 권한 Role 바인딩 |

### 4. 컨테이너 보안 아키텍처

```
[빌드]                    [배포]                    [런타임]
이미지 스캐닝       →    Admission Control    →    런타임 모니터링
최소 이미지 사용          Pod Security              Falco (이상 행위 탐지)
멀티스테이지 빌드         NetworkPolicy             seccomp/AppArmor
이미지 서명(Cosign)       RBAC                      읽기 전용 파일시스템
```

</details>

---

## Q46. 침해 사고 대응(Incident Response) 절차를 클라우드 환경에서 서술하시오. `고급`

NIST 인시던트 대응 프레임워크를 기반으로, 클라우드 환경에서의 침해 사고 대응 절차를 설명하시오.

<details>
<summary><b>답안 보기</b></summary>

### 1. NIST 인시던트 대응 프레임워크

```
준비(Preparation) → 탐지(Detection) → 분석(Analysis) → 격리(Containment)
     → 제거(Eradication) → 복구(Recovery) → 사후 분석(Post-Incident)
```

### 2. 단계별 클라우드 환경 대응

**(1) 준비 (Preparation)**
- CloudTrail, VPC Flow Logs, GuardDuty 사전 활성화
- 인시던트 대응 Runbook 작성 (자동화된 대응 절차)
- IAM Role 사전 준비: 인시던트 대응 전용 역할 생성
- 정기적 모의 훈련 (GameDay) 실시

**(2) 탐지 (Detection)**
- **GuardDuty**: 비정상 API 호출, 암호화폐 채굴, 비인가 접근 탐지
- **CloudWatch Alarms**: 비정상 트래픽 패턴, 리소스 사용량 급증 감지
- **Security Hub**: 보안 이벤트 중앙 집계 및 우선순위화
- **Config Rules**: 보안 설정 위반 실시간 탐지

**(3) 분석 (Analysis)**
- CloudTrail 로그 분석: 공격자의 API 호출 이력 추적 (누가, 언제, 무엇을)
- VPC Flow Logs: 비정상 네트워크 통신 패턴 분석
- 영향 범위 파악: 침해된 리소스, 유출된 데이터 식별

**(4) 격리 (Containment)**
- 침해 EC2: Security Group을 격리용 SG로 즉시 교체 (인바운드/아웃바운드 차단)
- 침해 IAM: Access Key 비활성화, 세션 토큰 무효화
- 침해 계정: SCP로 해당 계정의 모든 작업 차단
- **중요**: 포렌식을 위해 EBS 스냅샷 확보 후 격리

**(5) 제거 (Eradication)**
- 침해 원인 제거: 취약한 소프트웨어 패치, 유출된 키 재발급
- 백도어 제거: 공격자가 생성한 IAM 사용자/역할/키 삭제
- 감염된 리소스 재생성 (AMI/컨테이너 이미지 재빌드)

**(6) 복구 (Recovery)**
- 검증된 백업/스냅샷에서 리소스 복원
- 단계적 서비스 복구 및 모니터링 강화
- 보안 설정 재검증 후 트래픽 재개

**(7) 사후 분석 (Post-Incident / Lessons Learned)**
- 타임라인 문서화: 탐지부터 복구까지 전체 과정 기록
- 근본 원인 분석(RCA) 수행
- 재발 방지 대책 수립 및 Runbook 업데이트
- 규정 준수 보고 (ISMS-P, PCI DSS 등 의무 보고)

</details>

---

## Q47. 클라우드 컴플라이언스(ISMS-P, PCI DSS 등)를 준수하기 위한 기술적 구현 방안을 서술하시오. `고급`

주요 보안 규정/인증의 요구사항과 AWS 환경에서 이를 기술적으로 구현하는 방안을 설명하시오.

<details>
<summary><b>답안 보기</b></summary>

### 1. 주요 컴플라이언스 프레임워크

| 규정 | 대상 | 핵심 요구사항 |
|------|------|--------------|
| **ISMS-P** | 한국 정보보호 의무 대상 | 관리체계 수립, 보호대책 구현, 개인정보 처리 |
| **PCI DSS** | 신용카드 데이터 처리 기업 | 네트워크 보안, 접근 통제, 암호화, 모니터링 |
| **ISO 27001** | 전 세계 (국제 표준) | 정보보안 관리체계(ISMS) 수립 및 운영 |
| **GDPR** | EU 개인정보 처리 | 데이터 주체 권리 보장, DPO 지정, 위반 신고 |

### 2. AWS Config Rules를 활용한 자동 감사

```
┌──────────────────┐     ┌──────────────────┐
│ AWS Config       │────→│ Config Rules     │
│ (리소스 변경 추적)│     │ (규정 준수 평가)  │
└──────────────────┘     └────────┬─────────┘
                                  │ 위반 시
                                  ▼
                         ┌──────────────────┐
                         │ Auto Remediation │
                         │ (SSM Automation)  │
                         └──────────────────┘
```

| Config Rule 예시 | 검사 대상 |
|------------------|----------|
| `s3-bucket-server-side-encryption-enabled` | S3 암호화 적용 여부 |
| `iam-password-policy` | 비밀번호 정책 준수 여부 |
| `vpc-flow-logs-enabled` | VPC Flow Logs 활성화 여부 |
| `cloud-trail-enabled` | CloudTrail 활성화 여부 |
| `restricted-ssh` | SSH(22) 전체 개방 여부 |

### 3. AWS Audit Manager

- 컴플라이언스 프레임워크별 **자동 증거 수집**
- ISMS-P, PCI DSS, SOC 2 등 사전 정의된 프레임워크 제공
- 수동 증거 업로드 기능 (정책 문서, 교육 이수 증명 등)
- 감사 보고서 자동 생성

### 4. 기술적 구현 방안 종합

| 요구사항 | AWS 서비스/기능 |
|---------|----------------|
| 접근 통제 | IAM, MFA, SCP, VPC |
| 암호화 | KMS, ACM, SSE |
| 로깅/감사 | CloudTrail, VPC Flow Logs, Config |
| 위협 탐지 | GuardDuty, Security Hub, Inspector |
| 데이터 보호 | Macie (개인정보 자동 탐지), S3 Block Public Access |
| 규정 준수 관리 | Config Rules, Audit Manager, Artifact |
| 네트워크 분리 | VPC, Private Subnet, Security Group, NACL |

</details>

---

## Q48. Supply Chain Attack(공급망 공격)에 대한 방어 전략을 설명하시오. `고급`

소프트웨어 공급망 공격의 유형과 빌드/배포 파이프라인에서의 방어 전략을 서술하시오.

<details>
<summary><b>답안 보기</b></summary>

### 1. 공급망 공격의 유형

| 유형 | 설명 | 사례 |
|------|------|------|
| **의존성 공격** | 악성 패키지 배포, Typosquatting | event-stream, ua-parser-js |
| **빌드 시스템 공격** | CI/CD 파이프라인 침해 | SolarWinds (빌드 서버 감염) |
| **컨테이너 이미지 공격** | 악성 베이스 이미지, 레이어 변조 | Docker Hub 악성 이미지 |
| **인프라 코드 공격** | Terraform 모듈/Helm Chart 변조 | 악성 모듈 의존성 |

### 2. 의존성 관리 (Dependency Management)

- **잠금 파일** 사용: `package-lock.json`, `go.sum`, `requirements.txt` 해시 고정
- **의존성 스캐닝**: Dependabot, Snyk, OWASP Dependency-Check
- **프라이빗 레지스트리**: 검증된 패키지만 사내 미러에 등록하여 사용
- **버전 고정**: 시맨틱 버전 범위(`^`, `~`) 대신 정확한 버전 지정

### 3. 빌드 보안 (Build Security)

- **재현 가능한 빌드(Reproducible Build)**: 동일 소스에서 동일 바이너리 생성 보장
- **빌드 격리**: 격리된 환경(에어갭, 전용 CI 러너)에서 빌드 수행
- **SLSA(Supply chain Levels for Software Artifacts)** 프레임워크 적용
  - Level 1: 빌드 프로세스 문서화
  - Level 2: 빌드 서비스 사용 (소스 버전 관리)
  - Level 3: 변조 방지 빌드 플랫폼
- **코드 서명**: 빌드 아티팩트에 서명하여 무결성 보장 (Cosign, Sigstore)

### 4. 런타임 보안 (Runtime Security)

- **이미지 서명 검증**: Admission Controller에서 서명된 이미지만 배포 허용
- **읽기 전용 파일시스템**: 런타임 파일 변조 방지
- **런타임 모니터링**: Falco로 비정상 시스템 콜/프로세스 탐지

### 5. SBOM (Software Bill of Materials)

```
SBOM: 소프트웨어에 포함된 모든 구성 요소의 목록
  - 형식: SPDX, CycloneDX
  - 생성 도구: syft, trivy sbom
  - 활용: 새로운 CVE 발표 시 영향받는 소프트웨어 즉시 식별
  - 규제: 미국 행정명령(EO 14028)으로 SBOM 의무화 추세
```

</details>

---

## Q49. 멀티 계정 보안 전략(AWS Organizations)을 설명하시오. `고급`

AWS Organizations를 활용한 멀티 계정 보안 전략과 계정 구조 설계 방안을 서술하시오.

<details>
<summary><b>답안 보기</b></summary>

### 1. 멀티 계정 전략의 필요성

- 환경별(dev/staging/prod) 보안 경계 분리
- 팀/서비스별 비용 추적 및 자원 격리
- 보안 사고 시 **폭발 반경(Blast Radius)** 최소화
- 규정 준수를 위한 계정 수준의 접근 통제

### 2. 권장 계정 구조

```
AWS Organizations (Management Account)
├── Security OU
│   ├── Security Account      ← GuardDuty, Security Hub 위임 관리자
│   └── Audit Account         ← Config, CloudTrail 중앙 집계
├── Infrastructure OU
│   ├── Network Account       ← Transit Gateway, VPN, DNS
│   └── Shared Services       ← 공용 CI/CD, ECR, 도구
├── Workload OU
│   ├── Dev Account           ← 개발 환경
│   ├── Staging Account       ← 스테이징 환경
│   └── Prod Account          ← 운영 환경
├── Log Archive OU
│   └── Log Account           ← 모든 계정의 로그 중앙 저장
└── Sandbox OU
    └── Sandbox Account       ← 실험/PoC 환경
```

### 3. SCP (Service Control Policy)

| SCP 예시 | 효과 |
|---------|------|
| 리전 제한 | `ap-northeast-2`(서울) 외 리전 사용 금지 |
| Root 계정 제한 | Management 외 계정에서 root 사용 차단 |
| 보안 서비스 보호 | CloudTrail, Config, GuardDuty 비활성화 금지 |
| VPC 제한 | Internet Gateway 생성 금지 (Prod OU) |

- SCP는 **허용 목록(Allowlist)** 또는 **거부 목록(Denylist)** 방식으로 운영
- OU 계층 구조에 따라 상속되며, 상위 OU의 SCP가 하위에 적용

### 4. AWS Control Tower

- **Landing Zone**: 멀티 계정 환경 모범 사례 자동 구성
- **Guardrails(Controls)**: 사전 정의된 보안/운영 규칙
  - 예방적(Preventive): SCP 기반 (예: Root 사용 금지)
  - 탐지적(Detective): Config Rules 기반 (예: 암호화 미적용 탐지)
- **Account Factory**: 표준화된 계정 자동 생성 (Terraform/AFT 연동)

### 5. IAM Identity Center (구 AWS SSO)

- 모든 계정에 대한 **중앙 집중식 인증/인가**
- 외부 IdP 연동: Azure AD, Okta, Google Workspace
- Permission Set으로 역할별 권한 세트 정의
- 하나의 로그인으로 여러 계정/역할에 접근 (Single Sign-On)

</details>
