# 클라우드 보안

## 1. 핵심 개념

### 공유 책임 모델 (Shared Responsibility Model)

```
┌─────────────────────────────────────────┐
│           고객 책임 (Customer)            │
│                                         │
│  - 데이터 암호화 및 무결성               │
│  - 고객 데이터                           │
│  - 플랫폼, 애플리케이션, IAM 관리        │
│  - OS, 네트워크, 방화벽 설정             │
│  - 클라이언트 측 데이터 암호화            │
├─────────────────────────────────────────┤
│           AWS 책임 (Provider)            │
│                                         │
│  - 하드웨어 / 글로벌 인프라              │
│  - 리전, 가용 영역, 엣지 로케이션        │
│  - 컴퓨팅, 스토리지, 데이터베이스, 네트워크│
│  - 소프트웨어 (가상화 계층)              │
│  - 물리적 보안                           │
└─────────────────────────────────────────┘

IaaS: 고객 책임 범위 넓음 (OS부터 관리)
PaaS: 중간 (애플리케이션, 데이터만 관리)
SaaS: 고객 책임 범위 좁음 (데이터, 접근 관리만)
```

### IAM (Identity and Access Management)

```
핵심 구성 요소:
  - User: 개별 사용자 계정
  - Group: 사용자 묶음 (팀/부서별)
  - Role: 임시 권한 부여 (서비스 간 연동)
  - Policy: JSON 형식의 권한 정의 문서

핵심 원칙: 최소 권한 원칙 (Least Privilege)
  → 업무 수행에 필요한 최소한의 권한만 부여
  → 광범위한 권한(Admin) 남용 방지

MFA (Multi-Factor Authentication):
  → 비밀번호 + OTP/하드웨어 키
  → 특히 Root 계정과 관리자 계정에 필수
```

### 데이터 보안

```
전송 중 암호화 (In-Transit):
  - TLS 1.2/1.3으로 네트워크 통신 암호화
  - VPN, Direct Connect로 온프레미스 연동 시 암호화

저장 시 암호화 (At-Rest):
  - AWS KMS (Key Management Service)로 키 관리
  - S3: SSE-S3, SSE-KMS, SSE-C
  - EBS: AES-256 암호화
  - RDS: TDE (Transparent Data Encryption)

키 관리:
  - KMS: 관리형 키 서비스
  - CloudHSM: 전용 하드웨어 보안 모듈
  - 키 자동 로테이션 설정
```

### 네트워크 보안 계층

```
계층 1: DDoS 방어
  → AWS Shield (Standard/Advanced)
  → CloudFront + WAF

계층 2: 웹 애플리케이션 방화벽
  → AWS WAF
  → SQL Injection, XSS, 봇 차단

계층 3: 네트워크 방화벽
  → Security Group (인스턴스)
  → NACL (서브넷)
  → AWS Network Firewall

계층 4: 접근 통제
  → VPC Endpoint (프라이빗 접근)
  → Bastion Host / Session Manager
  → PrivateLink
```

### 감사 및 규정 준수

```
로깅/감사:
  - CloudTrail: API 호출 기록 (누가, 언제, 무엇을)
  - VPC Flow Logs: 네트워크 트래픽 로깅
  - Config: 리소스 구성 변경 이력 추적
  - GuardDuty: 위협 탐지 (비정상 접근, 암호화폐 채굴 등)

규정 준수:
  - SOC 2, ISO 27001, PCI DSS
  - ISMS-P (한국 정보보호관리체계)
  - 개인정보보호법, GDPR
  - AWS Artifact에서 규정 준수 보고서 확인
```

---

## 2. 서술형 예제 문제

### 문제 1
> 클라우드 환경에서의 보안 위협을 설명하고, 다계층 방어(Defense in Depth) 전략을 적용하는 방안을 서술하시오.

### 모범 답안

**1. 클라우드 환경의 주요 보안 위협**

- **데이터 유출**: 잘못된 S3 버킷 공개 설정, DB 접근 통제 미흡
- **자격 증명 탈취**: Access Key 노출, 약한 비밀번호, MFA 미적용
- **내부자 위협**: 과도한 권한 부여, 퇴사자 계정 미삭제
- **DDoS 공격**: 서비스 가용성을 노린 대량 트래픽 공격
- **설정 오류**: Security Group 전체 개방(0.0.0.0/0), 암호화 미적용
- **애플리케이션 취약점**: SQL Injection, XSS, SSRF

**2. 다계층 방어 전략 적용**

다계층 방어(Defense in Depth)는 하나의 보안 계층이 뚫리더라도 다음 계층에서 방어하는 심층 방어 전략이다.

**(1) 엣지 보안 계층**
- CloudFront + AWS Shield로 DDoS 공격 방어
- AWS WAF로 OWASP Top 10 웹 공격 차단
- Rate Limiting으로 비정상적 대량 요청 차단

**(2) 네트워크 보안 계층**
- VPC로 네트워크 격리, Public/Private 서브넷 분리
- Security Group: 필요한 포트만 허용, 소스를 SG ID로 제한
- NACL: 서브넷 레벨의 추가 방어 (명시적 거부 규칙)
- VPC Endpoint: S3, DynamoDB 등에 프라이빗 접근

**(3) 접근 제어 계층**
- IAM 최소 권한 원칙 적용
- MFA 필수화 (특히 콘솔 접근, 민감한 API 호출)
- Service Control Policy(SCP)로 조직 수준 권한 제한
- 임시 자격 증명(IAM Role, STS) 사용, 장기 Access Key 지양

**(4) 데이터 보안 계층**
- 전송 중: TLS 1.3 강제, 인증서 관리(ACM)
- 저장 시: KMS 기반 암호화, 키 자동 로테이션
- S3: 퍼블릭 접근 차단(Block Public Access), 버전 관리 활성화
- 데이터 분류 체계 수립: 기밀/내부/공개 등급별 보안 정책

**(5) 애플리케이션 보안 계층**
- 시큐어 코딩 가이드 적용, 정적 분석(SAST) 도구 사용
- 의존성 취약점 스캐닝 (Dependabot, Snyk)
- 컨테이너 이미지 스캐닝 (ECR 스캐닝, Trivy)

**(6) 탐지 및 대응 계층**
- CloudTrail: 모든 API 호출 기록 및 분석
- GuardDuty: ML 기반 위협 탐지 (비정상 로그인, 암호화폐 채굴 등)
- Config Rules: 보안 설정 규정 준수 자동 감사
- Security Hub: 보안 상태를 중앙에서 통합 관리

**3. 보안 운영 체계**

- 정기 보안 감사: 분기별 설정 점검, 연간 모의침투 테스트
- 인시던트 대응 계획: 탐지 → 분석 → 격리 → 복구 → 사후 분석
- 보안 교육: 전 직원 대상 보안 인식 교육 (분기별)

---

### 문제 2
> IAM 최소 권한 원칙을 설명하고, 조직에서 이를 실천하기 위한 구체적인 방안을 서술하시오.

### 모범 답안

**1. 최소 권한 원칙이란**

사용자, 서비스, 애플리케이션에게 업무 수행에 필요한 최소한의 권한만 부여하는 보안 원칙이다. 과도한 권한은 보안 사고 발생 시 피해 범위를 확대시킨다.

**2. 구체적 실천 방안**

**(1) IAM 정책 설계**
- AWS 관리형 정책보다 커스텀 정책을 사용하여 필요한 권한만 명시적으로 부여
- 리소스 ARN을 특정하여 권한 범위를 제한 (와일드카드 * 지양)
- 조건(Condition)을 활용: IP 범위 제한, MFA 인증 필수, 시간 제한 등

**(2) 역할(Role) 기반 접근 제어 (RBAC)**
- IAM Group을 팀/역할별로 구성 (개발자, 운영자, 감사자)
- 개별 사용자가 아닌 그룹에 정책을 부여
- EC2, Lambda 등 서비스에는 IAM Role을 부여 (Access Key 사용 지양)

**(3) 임시 자격 증명 사용**
- STS(Security Token Service) AssumeRole로 임시 권한 발급
- 세션 시간을 최소로 설정 (기본 1시간)
- 장기 Access Key 사용 시 정기적으로 로테이션 (90일 주기)

**(4) 권한 감사 및 최적화**
- IAM Access Analyzer: 사용하지 않는 권한 식별
- CloudTrail 분석: 실제 사용된 API만 포함하도록 정책 축소
- 정기적 권한 리뷰: 분기별 불필요한 계정/권한 정리

**(5) 조직 수준 거버넌스**
- AWS Organizations + SCP(Service Control Policy)로 전사 보안 가드레일 설정
- 특정 리전 외 사용 금지, 특정 서비스 사용 금지 등
- Root 계정 사용 금지 (MFA 적용, 일상 작업에 사용하지 않음)
