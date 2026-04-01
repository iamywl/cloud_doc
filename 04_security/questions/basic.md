# 보안 - 초급 문제

---

## Q1. 클라우드 공유 책임 모델(Shared Responsibility Model)을 설명하시오. `초급`

CSP와 고객 간 보안 책임 분담 구조와 서비스 모델(IaaS/PaaS/SaaS)에 따른 변화를 서술하시오.

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
클라우드 이전에는 기업이 서버부터 애플리케이션까지 모든 보안을 직접 관리했다. 클라우드가 등장하면서 인프라 일부를 CSP(Cloud Service Provider, 클라우드 서비스 제공자)가 운영하게 되었고, "이 보안 사고는 누구 책임인가?"라는 질문이 새롭게 생겨났다. 2017년 Verizon의 S3 버킷 퍼블릭 노출 사고(600만 건 고객 데이터 유출, UpGuard 보고서)처럼 CSP 인프라는 정상인데 고객 설정 실수로 사고가 발생하는 경우가 빈번해지면서, 보안 책임의 명확한 분담 체계가 필요해졌다.

### 공유 책임 모델 개요
- **CSP 책임 (Security OF the Cloud)**: 물리적 인프라, 하이퍼바이저(가상머신을 생성/관리하는 소프트웨어 계층), 글로벌 네트워크, 관리형 서비스 엔진 패치
- **고객 책임 (Security IN the Cloud)**: 데이터 암호화, IAM(Identity and Access Management, 사용자/권한 관리 서비스) 관리, SG(Security Group)/NACL(Network ACL) 설정, OS 패치, 앱 보안

### 서비스 모델별 책임 범위

| 계층 | IaaS (EC2) | PaaS (RDS) | SaaS (S3) |
|------|-----------|-----------|-----------|
| 데이터 | 고객 | 고객 | 고객 |
| 앱/미들웨어 | 고객 | CSP | CSP |
| OS | 고객 | CSP | CSP |
| 인프라 | CSP | CSP | CSP |

### 핵심 포인트
- IaaS(Infrastructure as a Service)일수록 고객 책임 범위가 넓다 (OS 패치부터 관리)
- 관리형 서비스를 활용하면 보안 책임을 CSP에 더 많이 위임
- "CSP가 알아서 해주겠지"가 아닌, 고객 책임을 명확히 인식하는 것이 출발점
- 책임 분담의 기준은 **"누가 해당 계층을 실제로 설정하고 운영하는가"**이다

</details>

---

## Q2. IAM의 핵심 구성 요소와 최소 권한 원칙을 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
클라우드 환경에서는 수백 개의 서비스와 수천 개의 API가 존재하며, 여러 사용자와 서비스가 동시에 접근한다. "누가, 어떤 리소스에, 어떤 작업을, 어떤 조건에서 할 수 있는가"를 세밀하게 제어하는 중앙화된 시스템이 필요해졌다.

### IAM 구성 요소

| 구성 요소 | 설명 |
|-----------|------|
| **User** | 개별 사용자 계정 (콘솔/API 접근) |
| **Group** | 사용자 묶음 (팀/부서별 권한 일괄 부여) |
| **Role** | 임시 권한 부여 (서비스 간 연동, AssumeRole). 영구 자격증명이 아닌 STS(Security Token Service)를 통해 시간 제한이 있는 임시 자격증명을 발급받아 사용한다 |
| **Policy** | JSON 형식의 권한 정의 (Effect, Action, Resource, Condition) |

### 최소 권한 원칙 (Least Privilege)
업무 수행에 필요한 최소한의 권한만 부여하는 원칙. 과도한 권한을 가진 계정이 침해되면 공격자가 해당 권한을 모두 악용할 수 있기 때문에 중요하다.

**실천 방법**:
1. AWS 관리형 정책보다 커스텀 정책으로 필요한 권한만 부여
2. 리소스 ARN(Amazon Resource Name, AWS 리소스 고유 식별자)을 특정하여 범위 제한 (와일드카드 * 지양)
3. IAM Access Analyzer로 실제 사용 API만 포함하도록 정책 축소
4. EC2/Lambda에는 IAM Role 부여 (Access Key 하드코딩 금지)
5. STS AssumeRole로 임시 자격증명 사용

</details>

---

## Q3. 전송 중 암호화와 저장 시 암호화의 차이를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
데이터는 세 가지 상태(전송 중, 저장 중, 사용 중)로 존재하며, 각 상태에서 서로 다른 공격 벡터에 노출된다. 전송 중에는 네트워크 도청, 저장 중에는 디스크 탈취나 내부자 접근이 위협이 된다. IBM의 "Cost of a Data Breach Report 2023"에 따르면, 암호화를 적용한 조직은 그렇지 않은 조직보다 침해 비용이 약 36만 달러 낮았다.

### 전송 중 암호화 (In-Transit)
네트워크를 통해 이동하는 데이터를 보호한다.
- TLS 1.2/1.3으로 HTTPS 통신 암호화 (TLS: Transport Layer Security, 클라이언트-서버 간 암호화 터널 생성 프로토콜)
- VPN (IPsec)으로 온프레미스 연결 암호화
- ACM(AWS Certificate Manager)으로 인증서 무료 발급/자동 갱신

### 저장 시 암호화 (At-Rest)
저장소에 보관된 데이터를 보호한다.
- S3: SSE-S3 (AWS 관리 키), SSE-KMS (고객 관리 키로 감사 추적 가능)
- EBS: AES-256, KMS 지원
- RDS: TDE 또는 KMS 기반 암호화

### KMS (Key Management Service)
- AWS 관리형 키: 무료, 자동 로테이션
- 고객 관리형 키 (CMK): 세밀한 접근 제어, 감사 추적
- **Envelope Encryption**: CMK로 DEK(Data Encryption Key, 데이터 암호화 키) 생성 → DEK로 데이터 암호화
  - KMS API 직접 암호화: 최대 4KB
  - 대용량은 DEK로 로컬 암호화 (성능 최적화)
  - **DEK가 필요한 이유**: KMS API는 네트워크 호출이므로, 대용량 데이터를 매번 KMS로 전송하면 지연과 비용이 급증한다. DEK를 로컬 메모리에서 사용하면 AES 하드웨어 가속의 이점을 받아 고속 암호화가 가능하다.

</details>

---

## Q4. Security Group과 NACL의 차이를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
클라우드 환경에서는 물리적 방화벽 대신 소프트웨어 정의 방화벽으로 네트워크 보안을 구현한다. AWS는 두 가지 레벨(인스턴스, 서브넷)의 방화벽을 제공하여 다계층 방어를 가능하게 한다.

| 구분 | Security Group | NACL |
|------|---------------|------|
| 적용 범위 | 인스턴스 (ENI) | 서브넷 |
| 상태 | Stateful (리턴 트래픽 자동 허용) | Stateless (인/아웃 별도 규칙) |
| 기본 규칙 | 인바운드 전체 거부, 아웃바운드 전체 허용 | 모든 트래픽 허용 |
| 규칙 유형 | 허용만 가능 | 허용 + 거부 가능 |
| 평가 방식 | 모든 규칙 종합 평가 | 번호 순서대로 평가 (첫 매칭) |
| 소스 지정 | IP, CIDR, 다른 SG ID | IP, CIDR만 |

### Stateful vs Stateless의 의미
- **Stateful(Security Group)**: TCP 연결 추적 테이블을 유지한다. 인바운드 허용 시 `{소스IP, 소스포트, 목적지IP, 목적지포트, 프로토콜}` 5-튜플(5-tuple) 항목을 생성하고, 이에 매칭되는 아웃바운드 응답 패킷은 규칙 검사 없이 자동 허용한다.
- **Stateless(NACL)**: 연결 추적 없음. 인바운드로 TCP 80을 허용해도, 응답 트래픽을 위해 아웃바운드에서 임시 포트(ephemeral port, 1024-65535)를 별도로 허용해야 한다.

### 사용 가이드
- **Security Group**: 주 방화벽으로 사용, SG 간 참조로 체이닝
- **NACL**: 서브넷 레벨 추가 방어, 특정 IP 차단 등 보조 역할
- 둘 다 인바운드/아웃바운드 규칙을 독립적으로 설정
- SG에서 소스를 다른 SG ID로 지정하면 해당 SG가 연결된 모든 인스턴스를 자동 허용

</details>

---

## Q5. MFA(Multi-Factor Authentication)의 중요성과 적용 대상을 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
비밀번호 단독 인증의 취약점은 오래전부터 알려져 있었다. 피싱, 크리덴셜 스터핑(유출된 비밀번호를 다른 사이트에 시도하는 공격), 무차별 대입 등으로 비밀번호만으로는 안전하지 않다. Microsoft의 2019년 연구에 따르면, MFA를 적용하면 계정 침해의 99.9% 이상을 방지할 수 있다.

### MFA란
비밀번호(지식 요소, "알고 있는 것") + 추가 인증 요소(소유 요소, "가지고 있는 것")를 결합하여 보안을 강화하는 인증 방식이다. 비밀번호가 유출되어도 물리적 장치 없이는 로그인할 수 없다.

### MFA 유형

| 유형 | 예시 | 보안 수준 |
|------|------|----------|
| 가상 MFA | Google Authenticator, Authy | 중간 |
| 하드웨어 TOTP | Gemalto 토큰 | 높음 |
| FIDO2 보안 키 | YubiKey | 최고 (피싱 방지) |

- **TOTP(Time-based One-Time Password)**: 현재 시간을 기반으로 6자리 일회용 코드를 30초마다 생성하는 알고리즘이다.
- **FIDO2**: 공개키 암호화 기반 인증 표준으로, 피싱 사이트에서는 인증이 작동하지 않아 가장 안전하다.

### 필수 적용 대상
1. **Root 계정**: 절대 일상 작업에 사용하지 않고, MFA 필수 설정
2. **관리자 계정**: IAM Admin 권한 보유 사용자
3. **콘솔 로그인**: 모든 IAM 사용자의 콘솔 접근
4. **민감한 API 호출**: IAM Condition에 `aws:MultiFactorAuthPresent` 추가

### IAM 정책으로 MFA 강제
MFA 미인증 시 자신의 MFA 설정과 비밀번호 변경 외 모든 작업을 거부하는 정책을 적용하여 MFA를 사실상 강제할 수 있다.

</details>

---

## Q6. CloudTrail의 역할과 보안 모니터링에서의 활용을 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
클라우드 환경에서는 API 호출 하나로 서버 생성, 삭제, 권한 변경 등 중대한 작업이 수행된다. 보안 사고 발생 시 "누가, 언제, 무엇을 했는가"를 재구성할 수 없으면 원인 파악과 법적 대응이 불가능하다. 또한 GDPR, HIPAA, PCI DSS 등 대부분의 규정이 감사 로그의 수집, 보호, 보관을 의무화하고 있다.

### CloudTrail이란
AWS 계정의 모든 API 호출을 기록하는 감사(Audit) 서비스다.
- **누가** (사용자/역할), **언제** (타임스탬프), **무엇을** (API 액션), **어디서** (소스 IP)

### 설정 모범 사례

| 설정 | 권장값 | 이유 |
|------|--------|------|
| 범위 | 전 리전 활성화 | 미사용 리전에서의 비인가 활동 탐지 |
| 무결성 | 로그 파일 검증 활성화 | 로그 변조 탐지 (SHA-256 해시로 검증) |
| 암호화 | KMS (CMK) | 규제 요건, 접근 감사 |
| 보관 | 별도 계정의 S3에 저장 | 로그 격리, 삭제 방지 |

### 보안 모니터링 활용
- **GuardDuty**: CloudTrail 로그를 분석하여 비정상 행위 자동 탐지 (ML 기반)
- **Athena**: S3에 저장된 로그를 SQL로 쿼리 (특정 사용자의 API 호출 이력 검색)
- **EventBridge**: 특정 API 호출 시 실시간 알림 (Root 로그인, SG 변경 등)
- **CloudTrail Insights**: 비정상적 API 호출 패턴(예: 평소 대비 10배 이상의 API 호출)을 ML로 탐지

</details>

---

## Q7. S3 버킷의 보안 설정 모범 사례를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
S3는 AWS에서 가장 널리 사용되는 스토리지 서비스이며, 동시에 가장 빈번한 보안 사고 대상이다. S3 버킷의 퍼블릭 노출로 인한 데이터 유출 사고가 반복되면서(Capital One 2019, Verizon 2017 등), AWS는 2023년부터 모든 신규 버킷에 Block Public Access를 기본 활성화했다.

### 접근 제어
1. **Block Public Access**: 계정/버킷 레벨에서 퍼블릭 접근 일괄 차단 (기본 활성화)
2. **Bucket Policy**: 리소스 기반 정책으로 접근 제어 (교차 계정 허용 가능)
3. **IAM Policy**: 사용자/역할별 접근 권한 제어
4. **ACL**: 레거시, 사용 지양 (Bucket Owner Enforced 권장)

### 데이터 보호
1. **암호화**: SSE-S3 (기본) 또는 SSE-KMS (감사 추적 필요 시)
2. **버저닝**: 실수 삭제/덮어쓰기 방지 (이전 버전 복구 가능)
3. **MFA Delete**: 버전 삭제 시 MFA 인증 필수 (악의적 삭제 방지)
4. **Object Lock**: 규제 보관용 WORM(Write Once Read Many, 한 번 쓰면 수정/삭제 불가) 기능

### 네트워크 보안
1. **VPC Endpoint (Gateway)**: 프라이빗 네트워크에서 S3 접근 (인터넷 미경유)
2. **Bucket Policy에 VPC Endpoint 조건**: 특정 VPC에서만 접근 허용
3. **Pre-signed URL**: 임시 접근 권한 (만료 시간 설정 가능)

### 모니터링
- S3 Access Logs: 버킷 접근 기록
- CloudTrail Data Events: 객체 수준 API 호출 기록 (100,000건당 $0.10)
- Macie: 민감 데이터(PII, 개인식별정보) 자동 탐지

</details>

---

## Q8. VPC Endpoint의 개념과 보안상 이점을 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
VPC(Virtual Private Cloud, 가상 사설 네트워크) 내의 프라이빗 서브넷에서 S3, DynamoDB 등 AWS 서비스에 접근하려면 원래 NAT Gateway(네트워크 주소 변환 게이트웨이)를 경유하여 인터넷으로 나가야 했다. 이 경로는 보안 측면(데이터가 인터넷을 경유)과 비용 측면(NAT Gateway 데이터 처리 비용) 모두 비효율적이었다.

### VPC Endpoint란
VPC 내부에서 AWS 서비스에 프라이빗 네트워크로 접근하는 기능이다. 인터넷 게이트웨이, NAT Gateway를 경유하지 않고 AWS 내부 네트워크를 통해 직접 연결한다.

### 유형 비교

| 유형 | Gateway Endpoint | Interface Endpoint |
|------|-----------------|-------------------|
| 대상 | S3, DynamoDB | 그 외 AWS 서비스 (Secrets Manager, KMS 등) |
| 비용 | 무료 | ENI당 시간/데이터 과금 ($0.01/GB + $0.01/시간) |
| 구현 | 라우팅 테이블에 경로 추가 | 서브넷에 ENI(Elastic Network Interface) 생성 |
| DNS | 기존 엔드포인트 유지 | Private DNS로 해석 (앱 코드 변경 불필요) |

### 보안상 이점
1. **트래픽 격리**: 데이터가 AWS 네트워크 내부에서만 이동 (인터넷 미경유)
2. **NAT Gateway 비용 절감**: S3/DynamoDB 접근 시 NAT 비용 제거
3. **Endpoint Policy**: 접근 가능한 리소스를 정책으로 제한 (예: 특정 S3 버킷만 허용)
4. **Bucket Policy 연동**: 특정 VPC Endpoint에서만 접근 허용 가능 (aws:sourceVpce 조건)
5. **데이터 유출 방지**: 프라이빗 서브넷의 리소스가 인터넷 없이 AWS 서비스 접근

</details>

---

## 참고문헌 (References)

- [AWS 공유 책임 모델](https://aws.amazon.com/compliance/shared-responsibility-model/)
- [AWS IAM 모범 사례](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html)
- [AWS KMS 공식 문서](https://docs.aws.amazon.com/kms/latest/developerguide/)
- [AWS VPC Endpoint 문서](https://docs.aws.amazon.com/vpc/latest/privatelink/)
- [AWS CloudTrail 공식 문서](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/)
- [IBM Cost of a Data Breach Report 2023](https://www.ibm.com/reports/data-breach)
- [Microsoft MFA 효과 연구 (2019)](https://www.microsoft.com/en-us/security/blog/2019/08/20/one-simple-action-you-can-take-to-prevent-99-9-percent-of-account-attacks/)
