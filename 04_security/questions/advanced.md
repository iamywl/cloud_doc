# 보안 - 고급 문제

---

## Q1. 침해 사고 대응(Incident Response) 절차를 클라우드 환경에서 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
"침해를 100% 막는 것은 불가능하다"는 전제 하에, NIST(National Institute of Standards and Technology)는 SP 800-61 문서를 통해 체계적인 사고 대응 프레임워크를 정의했다. IBM의 "Cost of a Data Breach Report 2023"에 따르면, 침해 사고의 MTTD(Mean Time To Detect, 평균 탐지 시간)는 약 204일이며, 200일 이내에 탐지한 경우 평균 비용이 374만 달러, 200일 이후는 469만 달러로 약 95만 달러의 차이가 발생한다.

### NIST 인시던트 대응 프레임워크

각 단계는 이전 단계의 출력을 입력으로 사용하므로 순서가 중요하다.

| 단계 | 핵심 활동 | AWS 서비스 |
|------|----------|-----------|
| **준비** | 로깅 활성화, Runbook(사고 대응 절차서) 작성 | CloudTrail, Config, GuardDuty |
| **탐지** | 비정상 행위 자동 탐지 | GuardDuty(ML 기반 위협 탐지), Security Hub, CloudWatch |
| **분석** | 공격 경로, 영향 범위 파악 | Detective(그래프 분석), Athena(SQL 쿼리) |
| **격리** | 침해 리소스 네트워크/권한 격리 | SG 교체, IAM Deny, SCP |
| **제거** | 백도어 제거, 키 재발급 | SSM, IAM |
| **복구** | 검증된 백업에서 복원 | Backup, 스냅샷, ASG |
| **사후분석** | RCA(Root Cause Analysis, 근본 원인 분석), Runbook 갱신 | 문서화 |

### EC2 격리 절차
1. EBS 스냅샷 생성 (포렌식용 증거 확보 — **격리 전 반드시 먼저 수행**)
2. Security Group을 "격리용 SG"로 교체 (인바운드: 포렌식 IP만, 아웃바운드: 전체 차단하여 C2 서버 통신 차단)
3. ASG에서 인스턴스 분리 (Detach — 자동 종료 방지)

### IAM 자격증명 격리
1. Access Key 비활성화 (삭제가 아닌 비활성화 → 포렌식 조사 시 키 식별 필요)
2. 인라인 Deny-All 정책 부착 (모든 작업 명시적 거부)
3. 활성 세션 무효화 (aws:TokenIssueTime Condition으로 특정 시간 이전 발급된 세션 거부)
4. 새 자격증명 발급

### 포렌식에서 교차 계정 스냅샷 공유 메커니즘
침해 계정에서 EBS 스냅샷을 생성한 후, 스냅샷의 권한 설정(ModifySnapshotAttribute API)에서 포렌식 계정의 AWS 계정 ID를 추가한다. 포렌식 계정에서는 공유받은 스냅샷 ID를 지정하여 새 EBS 볼륨을 생성하고, 격리된 EC2에 연결하여 Volatility(메모리 분석), Autopsy(디스크 분석) 등의 도구로 조사한다.

### 자동 대응 아키텍처
GuardDuty Finding → EventBridge Rule (Severity + Type 매칭) → Step Functions (워크플로우 오케스트레이션) → Lambda (SG 교체, IAM Key 비활성화, 스냅샷 생성, Slack/PagerDuty 알림)

</details>

---

## Q2. 멀티 계정 보안 전략(AWS Organizations)을 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
단일 AWS 계정에 모든 워크로드를 운영하면 보안 경계가 모호해지고, 하나의 침해가 전체에 영향을 미친다. AWS Organizations를 통해 계정을 용도별로 분리하면, 각 계정이 독립적인 보안 경계(blast radius, 폭발 반경)를 형성하여 침해의 영향을 제한할 수 있다.

### 권장 계정 구조 (Landing Zone)

```
Organizations
├── Management Account (결제/조직 관리만, 워크로드 배포 금지)
├── Security OU
│   ├── Security Account (GuardDuty 위임 관리자, Security Hub 중앙)
│   └── Audit Account (Config 중앙, CloudTrail 조직 Trail)
├── Infrastructure OU
│   ├── Network Account (Transit Gateway, VPN, 공유 네트워크)
│   └── Shared Services (ECR, CI/CD 파이프라인)
├── Workload OU
│   ├── Dev / Staging / Production (각각 별도 계정)
├── Log Archive OU
│   └── Log Account (모든 로그 집중, S3 Object Lock으로 변경 방지)
└── Sandbox OU (실험용, SCP로 리전/서비스 제한)
```

### SCP(Service Control Policy) 설계

SCP는 조직 레벨의 가드레일로, 계정 내 IAM 정책보다 상위에서 최대 권한을 제한한다.

- **거부 목록 (Denylist)**: 기본 허용 + 위험 작업만 차단 (리전 제한, Root 사용 차단). 대부분의 조직에서 사용하는 방식이다.
- **허용 목록 (Allowlist)**: 기본 차단 + 필요한 것만 허용 (규제 산업, 매우 제한적인 환경)

### 자주 사용하는 SCP 규칙
- 리전 제한: `aws:RequestedRegion` 조건으로 서울/버지니아 외 리전 차단
- Root 사용 제한: 멤버 계정 root 사용 차단 (Management Account의 root만 사용)
- 보안 서비스 보호: CloudTrail/Config/GuardDuty 비활성화 API 차단
- 암호화 강제: 암호화 없는 EBS 볼륨, S3 버킷 생성 차단

### IAM Identity Center (구 AWS SSO)
외부 IdP(Okta, Azure AD)와 연동하여 SSO 포털에서 모든 계정에 역할별 접근이 가능하다. SCIM(System for Cross-domain Identity Management) 프로토콜로 사용자/그룹을 자동 동기화하여 IdP에서 사용자를 삭제하면 AWS 접근도 즉시 차단된다.

</details>

---

## Q3. 제로 트러스트 아키텍처의 원칙과 클라우드 구현 방법을 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
2013년 Target 사의 데이터 유출 사건(공조 업체 VPN 자격증명 탈취 → 내부 횡적 이동 → 4,000만 건 카드 정보 유출)은 "네트워크 위치 = 신뢰"라는 경계 보안 모델의 한계를 보여주었다. 2020년 NIST는 SP 800-207을 통해 제로 트러스트 아키텍처를 공식 정의했다.

### 제로 트러스트 핵심 원칙

| 원칙 | 기존 경계 보안 | 제로 트러스트 |
|------|-------------|-------------|
| 신뢰 모델 | 내부=신뢰 | 모든 요청 불신 |
| 인증 | 네트워크 위치 기반 | 매 요청마다 인증 |
| 접근 범위 | 네트워크 접근 = 리소스 접근 | 리소스별 최소 권한 |
| 검증 | 최초 1회 | 지속적 검증 |

### NIST SP 800-207 핵심 구성요소
- **PDP(Policy Decision Point, 정책 결정 지점)**: 사용자의 신원, 디바이스 상태, 요청 컨텍스트를 종합하여 접근 허용/거부를 결정한다.
- **PEP(Policy Enforcement Point, 정책 시행 지점)**: PDP의 결정을 실제로 시행한다. API Gateway, 서비스 메시 프록시 등이 해당한다.

### AWS 구현 방법
1. **중앙 인증 (PDP)**: IAM Identity Center + 외부 IdP로 SSO
2. **디바이스 신뢰 (PDP)**: AWS Verified Access + MDM 연동으로 디바이스 상태 확인
3. **마이크로세그멘테이션 (PEP)**: Security Group을 서비스 단위로 세분화
4. **서비스 간 mTLS (PEP)**: App Mesh / Istio로 서비스 간 상호 인증 (Envoy 사이드카 프록시)
5. **VPN-less 접근**: Verified Access로 앱별 접근 제어 (VPN 대체)
6. **지속적 모니터링**: VPC Flow Logs, GuardDuty, CloudTrail

### 구현 로드맵
1단계: 중앙 IdP + MFA → 2단계: SG 세분화 → 3단계: mTLS → 4단계: VPN-less → 5단계: 지속적 모니터링

### Kubernetes NetworkPolicy
기본 정책으로 모든 트래픽 차단(default deny) 후, 명시적으로 허용된 통신만 개방하여 마이크로세그멘테이션을 구현한다.

</details>

---

## Q4. 클라우드 컴플라이언스(GDPR, HIPAA, SOC 2 등) 준수를 위한 기술적 구현 방안을 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경: 각 규정이 만들어진 이유

- **GDPR(2018)**: EU에서 Facebook-Cambridge Analytica 스캔들 등 대규모 개인정보 오남용을 계기로, 이전의 Data Protection Directive(1995)를 대체하여 제정되었다. 핵심은 개인정보에 대한 **데이터 주체의 권리**(접근, 삭제, 이동, 처리 제한)를 법적으로 강제하는 것이다.
- **HIPAA(1996)**: 미국 의료 보험 기록의 전산화 과정에서 환자 의료 정보(PHI, Protected Health Information)가 충분한 보호 없이 공유되는 문제를 해결하기 위해 제정되었다.
- **SOC 2(2010)**: SaaS/클라우드 서비스 확산으로 "외부 업체가 우리 데이터를 안전하게 다루는가"를 검증할 표준이 필요해져 AICPA(미국공인회계사협회)가 만들었다.
- **PCI DSS(2004)**: 2000년대 초 대형 소매업체에서 수백만 건의 카드 정보 유출 사고가 반복되어, Visa/Mastercard 등이 PCI SSC를 설립하고 제정했다.

### 주요 프레임워크 비교

| 프레임워크 | 핵심 요구사항 | 벌칙 |
|-----------|-------------|------|
| GDPR | 데이터 주체 권리, 72시간 위반 통보, DPO 지정 | 매출 4% 또는 2천만 유로 |
| HIPAA | PHI 보호, BAA(Business Associate Agreement) 계약 | 최대 $1.5M/연 |
| SOC 2 | TSC(Trust Services Criteria) 5원칙 | 감사 보고서 (직접적 벌금은 없지만 비즈니스 신뢰에 직접 영향) |
| PCI DSS | 12가지 요구사항 (네트워크 분리, 암호화, 접근 제어 등) | 벌금 + 카드 처리 자격 박탈 |

### 요구사항별 AWS 구현

| 요구사항 | AWS 서비스 |
|---------|-----------|
| 접근 통제 | IAM, MFA, SCP |
| 데이터 암호화 | KMS, ACM, SSE |
| 로깅/감사 | CloudTrail, Config, VPC Flow Logs |
| 위협 탐지 | GuardDuty, Inspector |
| 개인정보 탐지 | Macie (S3 내 PII를 ML로 자동 탐지) |
| 증거 수집 | Audit Manager (리소스 사용 증거 자동 수집) |
| 규정 준수 보고서 | Artifact (AWS의 SOC, ISO, PCI 인증서 다운로드) |
| 자동 감사 | Config Rules + 자동 교정 (SSM Automation) |

### 자동 감사 파이프라인
리소스 변경 → Config Rules 평가 → Non-Compliant → 자동 교정 (SSM Automation으로 설정 원복) + 알림 (SNS → Slack)

### GDPR 데이터 거주지 구현
SCP로 특정 리전 외 리소스 생성 차단 (`aws:RequestedRegion` 조건). Lake Formation으로 컬럼/행 수준 접근 제어.

</details>

---

## Q5. Supply Chain Attack(공급망 공격)에 대한 방어 전략을 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
2020년 SolarWinds 사건은 공급망 공격의 심각성을 보여주었다. 공격자가 SolarWinds의 빌드 시스템에 침투하여 Orion 소프트웨어 업데이트에 백도어를 삽입했고, 이를 통해 미국 정부 기관과 주요 기업 18,000개 이상이 침해되었다. 소프트웨어가 정상적인 업데이트 경로를 통해 배포되었으므로 기존 보안 도구로는 탐지가 어려웠다. 이 사건을 계기로 SLSA(Supply-chain Levels for Software Artifacts) 프레임워크가 탄생했다.

### 공급망 공격 표면

| 영역 | 공격 예시 |
|------|----------|
| 소스 코드 | 악성 의존성 삽입, Typosquatting(패키지 이름을 유사하게 위장) |
| 빌드 시스템 | 빌드 서버 침해, 파이프라인 변조 (SolarWinds 사례) |
| 아티팩트 저장소 | 레지스트리 이미지 변조 |
| 배포/런타임 | 변조된 바이너리 실행 |

### 방어 4계층

**1. 의존성 관리**
- 잠금 파일(lock file, 예: package-lock.json) + 해시 검증 필수
- 의존성 스캐닝 (Dependabot, Snyk) CI 통합
- 프라이빗 레지스트리로 검증된 패키지만 사용

**2. 빌드 보안 — SLSA 프레임워크**

SLSA(Supply-chain Levels for Software Artifacts, 소프트웨어 공급망 보안 수준)는 Google이 주도하여 만든 프레임워크로, 소프트웨어 빌드 과정의 무결성을 보장하기 위한 4단계 수준을 정의한다.

| 레벨 | 요구사항 | 보호 범위 |
|------|---------|----------|
| **Level 1** | 빌드 프로세스가 문서화되어야 함. 빌드 출처(provenance) 메타데이터 생성 | 가장 기본적인 추적 가능성 |
| **Level 2** | 빌드가 호스팅된 빌드 서비스(예: GitHub Actions, CodeBuild)에서 수행되어야 함. 빌드 출처에 서명 필요 | 빌드 프로세스의 변조 방지 (로컬 빌드 금지) |
| **Level 3** | 빌드 플랫폼이 감사 가능해야 함. 빌드 환경이 일회성(ephemeral)이어야 함. 소스 코드와 빌드 설정이 버전 관리되어야 함 | 빌드 플랫폼 자체의 침해 방지 |
| **Level 4** | 모든 빌드 단계가 재현 가능(Reproducible Build)해야 함. 2인 이상 검토 필수. 빌드 입력의 완전한 무결성 보장 | 최고 수준 — SolarWinds 같은 공격도 방지 |

- 재현 가능한 빌드 (Reproducible Build): 같은 소스에서 같은 바이너리가 생성됨을 검증
- 빌드 아티팩트 서명 (Cosign, Sigstore를 통한 키리스 서명)

**3. 런타임 보안**
- Admission Controller(Kyverno, OPA Gatekeeper)에서 이미지 서명 검증 — 미서명 이미지 배포 차단
- 런타임 이상 행위 탐지 (Falco — 비정상 시스템 콜, 파일 변조 탐지)
- 읽기 전용 파일시스템 + non-root 실행

**4. SBOM (Software Bill of Materials)**
- SBOM은 소프트웨어에 포함된 모든 구성 요소(라이브러리, 프레임워크, 버전)의 목록이다
- 형식: SPDX(Linux Foundation), CycloneDX(OWASP) — 두 가지 표준이 있다
- 새로운 CVE(Common Vulnerabilities and Exposures, 공개 취약점) 공개 시 SBOM으로 영향받는 소프트웨어를 즉시 식별
- 도구: syft(SBOM 생성), grype/trivy(SBOM 기반 취약점 스캔)

</details>

---

## 참고문헌 (References)

- [NIST SP 800-61 - Incident Handling Guide](https://csrc.nist.gov/publications/detail/sp/800-61/rev-2/final)
- [NIST SP 800-207 - Zero Trust Architecture](https://csrc.nist.gov/publications/detail/sp/800-207/final)
- [IBM Cost of a Data Breach Report 2023](https://www.ibm.com/reports/data-breach) — MTTD 204일, 비용 차이 등 수치 출처
- [SLSA Framework 공식 사이트](https://slsa.dev/) — Level 1~4 요구사항 정의
- [Sigstore 프로젝트](https://www.sigstore.dev/)
- [CNCF - Supply Chain Security Best Practices](https://github.com/cncf/tag-security/blob/main/supply-chain-security/supply-chain-security-paper/CNCF_SSCP_v1.pdf)
- [GDPR 제정 배경 - European Commission](https://commission.europa.eu/law/law-topic/data-protection_en)
- [SolarWinds 사건 분석 - CISA](https://www.cisa.gov/news-events/alerts/2020/12/13/active-exploitation-solarwinds-software)
