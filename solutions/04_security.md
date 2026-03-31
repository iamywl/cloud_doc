# 보안 (Security) - 개념 해설 및 풀이

> **관련 문제**: [보안 서술형 문제](../questions/04_security.md) (Q39~Q49)
> **관련 개념서**: [클라우드 보안](../system_design/10_security.md)

---

## 목차

1. [공유 책임 모델](#1-공유-책임-모델-shared-responsibility-model)
2. [IAM과 접근 제어](#2-iam과-접근-제어)
3. [데이터 암호화와 KMS](#3-데이터-암호화와-kms)
4. [네트워크 보안 - WAF와 DDoS 방어](#4-네트워크-보안---waf와-ddos-방어)
5. [Secrets 관리](#5-secrets-관리)
6. [컨테이너 보안](#6-컨테이너-보안)
7. [침해 사고 대응](#7-침해-사고-대응-incident-response)
8. [컴플라이언스](#8-컴플라이언스)
9. [공급망 보안](#9-공급망-보안-supply-chain-security)
10. [멀티 계정 보안 전략](#10-멀티-계정-보안-전략)

---

## 1. 공유 책임 모델 (Shared Responsibility Model)

> **관련 문제**: [Q39](../questions/04_security.md#q39-클라우드의-공유-책임-모델shared-responsibility-model을-설명하시오-초급)
> **관련 개념서**: [클라우드 보안 - 공유 책임 모델](../system_design/10_security.md)

### 핵심 개념

공유 책임 모델은 클라우드 보안의 **가장 기본적인 프레임워크**로, CSP와 고객 간 책임 경계를 명확히 한다.

```
┌────────────────────────────────────────────────────┐
│                 고객 책임 (IN the Cloud)             │
│                                                    │
│  데이터 분류/암호화 │ IAM 관리     │ 앱 보안       │
│  OS/네트워크 설정   │ SG/NACL 구성 │ 패치 관리     │
├────────────────────────────────────────────────────┤
│                 CSP 책임 (OF the Cloud)              │
│                                                    │
│  물리적 보안        │ 하이퍼바이저  │ 글로벌 인프라  │
│  하드웨어           │ 관리형 서비스 │ 네트워크 장비  │
└────────────────────────────────────────────────────┘
```

### 서비스 모델별 책임 범위 비교

| 계층 | IaaS (EC2) | PaaS (Beanstalk) | SaaS (S3) |
|------|-----------|-----------------|-----------|
| 데이터 | 고객 | 고객 | 고객 |
| 애플리케이션 | 고객 | 고객 | CSP |
| 미들웨어/런타임 | 고객 | CSP | CSP |
| OS | 고객 | CSP | CSP |
| 가상화 | CSP | CSP | CSP |
| 물리 인프라 | CSP | CSP | CSP |

### 실무 포인트

- EC2(IaaS)를 사용할 때가 고객 책임이 가장 넓음 - OS 패치부터 직접 관리
- 관리형 서비스(RDS, Lambda 등)를 활용하면 CSP에 더 많은 보안 책임을 위임 가능
- **클라우드 보안의 출발점**: "CSP가 알아서 해주겠지"가 아니라 고객 책임을 명확히 인식하는 것

> **함께 보기**: [클라우드 컴퓨팅 기초](../system_design/07_cloud_fundamentals.md) - IaaS/PaaS/SaaS 서비스 모델 비교

---

## 2. IAM과 접근 제어

> **관련 문제**: [Q40](../questions/04_security.md#q40-iam의-핵심-구성-요소와-최소-권한-원칙을-설명하시오-초급)
> **관련 개념서**: [클라우드 보안 - IAM](../system_design/10_security.md)

### 핵심 구성 요소

```
                  ┌─────────┐
                  │ Policy  │ (JSON 권한 정의)
                  └────┬────┘
          ┌────────────┼────────────┐
          ▼            ▼            ▼
     ┌────────┐  ┌─────────┐  ┌────────┐
     │  User  │  │  Group  │  │  Role  │
     └────────┘  └─────────┘  └────────┘
      개별 계정    사용자 묶음   임시 권한
```

### 정책(Policy) 유형 심화

| 유형 | 적용 대상 | 특징 |
|------|----------|------|
| **Identity-based** | User, Group, Role | 주체에 "무엇을 할 수 있는지" 정의 |
| **Resource-based** | S3, SQS, Lambda 등 | 리소스에 "누가 접근할 수 있는지" 정의 (cross-account 허용) |
| **SCP** | Organizations OU/계정 | 계정 수준의 **최대 권한 경계** 설정 (허용의 상한선) |
| **Permission Boundary** | User, Role | 개별 주체의 **최대 권한 경계** 설정 |

### 최소 권한 원칙 구현 로드맵

```
1단계: 넓은 권한으로 시작 (필요 시)
  ↓
2단계: CloudTrail + Access Analyzer로 실제 사용 API 분석
  ↓
3단계: 실제 사용된 권한만 포함한 커스텀 정책으로 교체
  ↓
4단계: Condition 추가 (IP 제한, MFA 필수, 태그 기반)
  ↓
5단계: 정기 권한 리뷰 (분기별)
```

> **함께 보기**: [멀티 계정 보안 전략](#10-멀티-계정-보안-전략) - SCP와 IAM Identity Center

---

## 3. 데이터 암호화와 KMS

> **관련 문제**: [Q41](../questions/04_security.md#q41-데이터-암호화의-유형전송-중저장-시과-kms의-역할을-설명하시오-초급)
> **관련 개념서**: [클라우드 보안 - 데이터 보안](../system_design/10_security.md)

### 암호화 계층 구조

```
┌─────────────────────────────────────────┐
│          전송 중 (In-Transit)            │
│  TLS 1.2/1.3 │ ACM 인증서 │ VPN        │
├─────────────────────────────────────────┤
│          저장 시 (At-Rest)              │
│  SSE-S3 │ SSE-KMS │ SSE-C │ EBS 암호화 │
├─────────────────────────────────────────┤
│          키 관리 (Key Management)        │
│  KMS │ CloudHSM │ 외부 키 임포트        │
└─────────────────────────────────────────┘
```

### Envelope Encryption 상세

```
암호화 과정:
  CMK ──생성──→ DEK (평문 + 암호화된 사본)
                  │
           DEK 평문으로 데이터 암호화
                  │
           DEK 평문 삭제, 암호화된 DEK만 보관

복호화 과정:
  CMK ──복호화──→ 암호화된 DEK → DEK 평문
                                    │
                            DEK 평문으로 데이터 복호화
```

**왜 Envelope Encryption을 사용하는가?**
- KMS API로 직접 암호화 가능한 데이터 크기: **최대 4KB**
- 대용량 데이터는 DEK로 로컬 암호화 수행 (성능 최적화)
- CMK는 KMS HSM 밖으로 절대 내보내지지 않음 (보안 강화)

### 키 유형별 비교

| 키 유형 | 관리 주체 | 로테이션 | 비용 |
|---------|----------|---------|------|
| AWS 소유 키 | AWS | AWS 관리 | 무료 |
| AWS 관리형 키 | AWS | 1년 자동 | 무료 |
| 고객 관리형 키 (CMK) | 고객 | 1년 자동(선택) | $1/월 + API 호출 비용 |
| 외부 가져온 키 | 고객 | 수동 | $1/월 + API 호출 비용 |

> **함께 보기**: [Secrets 관리](#5-secrets-관리) - KMS와 Secrets Manager의 연동

---

## 4. 네트워크 보안 - WAF와 DDoS 방어

> **관련 문제**: [Q42](../questions/04_security.md#q42-wafweb-application-firewall의-동작-원리와-주요-방어-규칙을-설명하시오-중급), [Q43](../questions/04_security.md#q43-ddos-공격의-유형과-클라우드에서의-방어-전략을-설명하시오-중급)
> **관련 개념서**: [클라우드 보안 - 네트워크 보안 계층](../system_design/10_security.md)

### 네트워크 보안 다계층 방어 아키텍처

```
인터넷 트래픽
    │
    ▼
[Route 53] ─── DNS 레벨 방어 (Anycast)
    │
    ▼
[CloudFront + Shield] ─── L3/L4 DDoS 방어 (엣지에서 흡수)
    │
    ▼
[AWS WAF] ─── L7 웹 공격 방어 (SQL Injection, XSS, Bot)
    │
    ▼
[ALB] ─── 로드밸런싱
    │
    ▼
[NACL] ─── 서브넷 레벨 패킷 필터링 (Stateless)
    │
    ▼
[Security Group] ─── 인스턴스 레벨 방화벽 (Stateful)
    │
    ▼
[Application]
```

### WAF vs Shield 비교

| 항목 | WAF | Shield |
|------|-----|--------|
| 방어 계층 | L7 (HTTP/HTTPS) | L3/L4 (네트워크/전송) |
| 방어 대상 | SQL Injection, XSS, Bot | DDoS (볼류메트릭, 프로토콜) |
| 규칙 관리 | 사용자 정의 규칙 + Managed Rules | 자동 탐지/방어 |
| Standard | - | 무료 (기본 제공) |
| Advanced | 별도 과금 | $3,000/월 (DRT 지원 포함) |

### DDoS 공격 유형별 방어 매핑

| 공격 유형 | 특성 | 방어 수단 |
|-----------|------|----------|
| Volumetric | 대역폭 포화 (UDP/DNS Amp) | CloudFront + Shield Standard |
| Protocol | 연결 자원 고갈 (SYN Flood) | Shield Standard, NACL |
| Application | 정상 요청 위장 (HTTP Flood) | WAF Rate-based, Shield Advanced |

### WAF 운영 팁

- 신규 규칙은 반드시 **Count 모드**로 먼저 적용하여 오탐 확인
- Managed Rules 업데이트 시 버전 고정 후 검증 후 전환
- 로그 분석: S3 + Athena 조합으로 공격 패턴 분석

> **함께 보기**: [클라우드 네트워킹](../system_design/08_networking.md) - Security Group, NACL 상세
> **함께 보기**: [로드밸런서](../system_design/02_load_balancer.md) - ALB/NLB와 WAF 연동
> **함께 보기**: [대용량 트래픽 처리](../system_design/06_large_scale_traffic.md) - 트래픽 분산 전략

---

## 5. Secrets 관리

> **관련 문제**: [Q44](../questions/04_security.md#q44-secrets-관리-전략을-설명하시오-하드코딩-금지-원칙-중급)

### 왜 하드코딩이 위험한가

```
소스 코드에 비밀값 하드코딩
  → Git 커밋 이력에 영구 보존
  → GitHub 등 공개 저장소에 노출 가능
  → 키 로테이션 시 코드 변경 + 재배포 필요
  → 환경별 설정 분리 불가
```

### Secrets 관리 도구 비교

| 항목 | Secrets Manager | SSM Parameter Store | HashiCorp Vault |
|------|----------------|--------------------|-----------------|
| 자동 로테이션 | O (Lambda 기반) | X | O (동적 시크릿) |
| 비용 | $0.40/시크릿/월 | 무료(Standard) | 자체 운영 비용 |
| RDS 통합 | 네이티브 지원 | 수동 구현 | 플러그인 |
| 멀티 클라우드 | X (AWS 전용) | X (AWS 전용) | O |
| 계층적 관리 | X | O (`/app/prod/db-pass`) | O |
| 동적 시크릿 | X | X | O (사용 후 자동 폐기) |

### Kubernetes 연동: External Secrets Operator

```yaml
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: db-credentials
spec:
  refreshInterval: 1h              # 1시간 주기 동기화
  secretStoreRef:
    name: aws-secrets-manager
    kind: ClusterSecretStore
  target:
    name: db-secret                # 생성될 K8s Secret 이름
  data:
    - secretKey: password
      remoteRef:
        key: prod/db/password      # Secrets Manager의 키
```

> **함께 보기**: [CI/CD와 DevOps](../system_design/13_cicd_devops.md) - 파이프라인에서의 Secret 주입
> **함께 보기**: [컨테이너와 오케스트레이션](../system_design/11_container_orchestration.md) - K8s Secret 관리

---

## 6. 컨테이너 보안

> **관련 문제**: [Q45](../questions/04_security.md#q45-컨테이너-보안의-주요-위협과-대응-방안을-서술하시오-중급)

### 컨테이너 보안 라이프사이클

```
┌──────────┐      ┌──────────┐      ┌──────────┐
│  빌드    │ ───→ │  배포    │ ───→ │  런타임  │
│ (Build)  │      │ (Deploy) │      │(Runtime) │
└──────────┘      └──────────┘      └──────────┘
  이미지 스캐닝    Admission Ctrl    런타임 모니터링
  최소 이미지      Pod Security      seccomp/AppArmor
  멀티스테이지     NetworkPolicy     Falco
  이미지 서명      RBAC              읽기전용 FS
```

### 빌드 단계: 이미지 보안 체크리스트

| 항목 | 모범 사례 |
|------|----------|
| 베이스 이미지 | `alpine`, `distroless`, `scratch` 사용 |
| 패키지 관리 | 불필요한 패키지 제거, 버전 고정 |
| 빌드 방식 | 멀티스테이지 빌드 (빌드 도구 ≠ 런타임) |
| 스캐닝 | CI 파이프라인에 Trivy/Grype 스캐닝 통합 |
| Secret | 빌드 인자로 Secret 전달 금지, `.dockerignore` 활용 |

### 런타임 단계: Pod 보안 설정 예시

```yaml
securityContext:
  runAsNonRoot: true              # root 실행 금지
  runAsUser: 1000                 # 일반 사용자로 실행
  readOnlyRootFilesystem: true    # 파일시스템 읽기 전용
  allowPrivilegeEscalation: false # 권한 상승 금지
  capabilities:
    drop: ["ALL"]                 # 모든 Linux capability 제거
  seccompProfile:
    type: RuntimeDefault          # seccomp 프로파일 적용
```

### 오케스트레이션 단계: Pod Security Standards

| 수준 | 설명 | 적용 대상 |
|------|------|----------|
| **Privileged** | 제한 없음 | 시스템 컴포넌트 (kube-system) |
| **Baseline** | 알려진 위험 설정만 차단 | 일반 워크로드 |
| **Restricted** | 최대 보안 (non-root, 읽기전용 FS 등) | 민감 워크로드 |

> **함께 보기**: [컨테이너와 오케스트레이션](../system_design/11_container_orchestration.md) - K8s 아키텍처 및 보안
> **함께 보기**: [공급망 보안](#9-공급망-보안-supply-chain-security) - 이미지 서명 및 SBOM

---

## 7. 침해 사고 대응 (Incident Response)

> **관련 문제**: [Q46](../questions/04_security.md#q46-침해-사고-대응incident-response-절차를-클라우드-환경에서-서술하시오-고급)

### NIST 인시던트 대응 프레임워크

```
┌──────┐   ┌──────┐   ┌──────┐   ┌──────┐   ┌──────┐   ┌──────┐   ┌──────────┐
│ 준비 │→→→│ 탐지 │→→→│ 분석 │→→→│ 격리 │→→→│ 제거 │→→→│ 복구 │→→→│ 사후분석 │
└──────┘   └──────┘   └──────┘   └──────┘   └──────┘   └──────┘   └──────────┘
                                                                        │
                                 ← ← ← ← ← 피드백 루프 ← ← ← ← ← ← ←┘
```

### 단계별 AWS 서비스 매핑

| 단계 | AWS 서비스/기능 | 핵심 활동 |
|------|----------------|----------|
| **준비** | CloudTrail, GuardDuty, VPC Flow Logs | 로깅 사전 활성화, Runbook 작성 |
| **탐지** | GuardDuty, Security Hub, CloudWatch | 비정상 행위 탐지 및 알림 |
| **분석** | CloudTrail Logs, Athena, Detective | 공격 경로/영향 범위 분석 |
| **격리** | Security Group 교체, SCP, IAM | 침해 리소스 네트워크/권한 격리 |
| **제거** | Systems Manager, IAM | 백도어 제거, 키 재발급, 패치 |
| **복구** | Backup, 스냅샷, ASG | 검증된 백업에서 복원 |
| **사후분석** | 문서화 | RCA, Runbook 업데이트, 재발 방지 |

### 격리(Containment) 상세 기법

```
EC2 격리:
  1. EBS 스냅샷 확보 (포렌식용)
  2. Security Group을 "격리용 SG"로 교체
     - 인바운드: 포렌식 IP만 허용
     - 아웃바운드: 전체 차단 (C2 서버 통신 차단)
  3. Auto Scaling Group에서 분리

IAM 격리:
  1. Access Key 비활성화
  2. 인라인 Deny-All 정책 연결
  3. 활성 세션 무효화 (aws:TokenIssueTime Condition)
```

> **함께 보기**: [모니터링 시스템 구축](../system_design/01_monitoring.md) - 로깅 및 알림 체계
> **함께 보기**: [고가용성 구축](../system_design/03_high_availability.md) - 장애 대응과 복구 전략

---

## 8. 컴플라이언스

> **관련 문제**: [Q47](../questions/04_security.md#q47-클라우드-컴플라이언스isms-p-pci-dss-등를-준수하기-위한-기술적-구현-방안을-서술하시오-고급)

### 주요 프레임워크 비교

| 프레임워크 | 관할 | 대상 | 핵심 요구사항 |
|-----------|------|------|--------------|
| **ISMS-P** | 한국 | 정보통신서비스 제공자 | 관리체계 + 보호대책 + 개인정보 |
| **PCI DSS** | 국제 | 카드 데이터 처리 기업 | 12가지 요구사항 (네트워크, 암호화, 접근 통제 등) |
| **ISO 27001** | 국제 | 전 산업 | ISMS 수립/운영/유지/개선 |
| **GDPR** | EU | 개인정보 처리 기업 | 데이터 주체 권리, 72시간 내 위반 통보 |

### AWS Config Rules 기반 자동 감사 체계

```
리소스 변경 발생
    │
    ▼
[AWS Config] ─── 변경 이력 기록
    │
    ▼
[Config Rules] ─── 규정 준수 평가 (Compliant / Non-Compliant)
    │
    ├─── Compliant → 정상
    │
    └─── Non-Compliant → [자동 교정]
                              │
                         SSM Automation
                         Lambda 함수
```

### 컴플라이언스 요구사항 → AWS 서비스 매핑

| 요구사항 | 해당 규정 | AWS 구현 |
|---------|----------|---------|
| 접근 통제 | ISMS-P, PCI DSS, ISO | IAM, MFA, SCP |
| 암호화 | PCI DSS, GDPR | KMS, ACM, SSE |
| 로깅/감사 | 전체 | CloudTrail, Config, VPC Flow Logs |
| 위협 탐지 | ISMS-P, PCI DSS | GuardDuty, Inspector, Security Hub |
| 개인정보 탐지 | GDPR, ISMS-P | Macie |
| 증거 수집 | 전체 | Audit Manager |
| 규정 준수 보고서 | 전체 | Artifact |

> **함께 보기**: [멀티 계정 보안 전략](#10-멀티-계정-보안-전략) - 조직 수준의 거버넌스
> **함께 보기**: [클라우드 보안](../system_design/10_security.md) - 감사 및 규정 준수 섹션

---

## 9. 공급망 보안 (Supply Chain Security)

> **관련 문제**: [Q48](../questions/04_security.md#q48-supply-chain-attack공급망-공격에-대한-방어-전략을-설명하시오-고급)

### 공급망 공격 표면(Attack Surface)

```
소스 코드        빌드 시스템       아티팩트 저장소    배포/런타임
┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐
│ 악성 의존성│   │ 빌드서버  │   │ 레지스트리│   │ 변조된    │
│ 코드 변조  │   │ 침해     │   │ 이미지변조│   │ 바이너리  │
│ Typosquat │   │ 파이프라인│   │ 중간자공격│   │ 실행     │
└──────────┘   └──────────┘   └──────────┘   └──────────┘
```

### 방어 전략 4계층

**계층 1: 의존성 관리**
- 잠금 파일(lock file) + 해시 검증 필수
- 의존성 스캐닝 도구(Dependabot, Snyk)를 CI에 통합
- 프라이빗 레지스트리로 검증된 패키지만 사용

**계층 2: 빌드 보안**
- SLSA 프레임워크 적용 (Level 1~4)
- 재현 가능한 빌드(Reproducible Build) 구현
- 빌드 환경 격리 (에어갭, 전용 러너)
- 빌드 아티팩트 서명 (Cosign, Sigstore)

**계층 3: 런타임 보안**
- Admission Controller에서 서명 검증 (Connaisseur, Kyverno)
- 런타임 이상 행위 탐지 (Falco)
- 읽기 전용 파일시스템 + non-root 실행

**계층 4: SBOM (Software Bill of Materials)**
- 모든 빌드 아티팩트에 대한 구성 요소 목록 생성
- 형식: SPDX, CycloneDX
- 도구: syft, trivy sbom
- 새로운 CVE 공개 시 영향받는 소프트웨어를 SBOM으로 즉시 식별

> **함께 보기**: [CI/CD와 DevOps](../system_design/13_cicd_devops.md) - 빌드 파이프라인 보안
> **함께 보기**: [컨테이너 보안](#6-컨테이너-보안) - 이미지 스캐닝 및 서명

---

## 10. 멀티 계정 보안 전략

> **관련 문제**: [Q49](../questions/04_security.md#q49-멀티-계정-보안-전략aws-organizations을-설명하시오-고급)

### 권장 계정 구조 (Landing Zone)

```
AWS Organizations
│
├── Management Account (결제, Organizations 관리만)
│
├── Security OU
│   ├── Security Account (GuardDuty, Security Hub 위임 관리)
│   └── Audit Account (Config 집계, CloudTrail 중앙 관리)
│
├── Infrastructure OU
│   ├── Network Account (Transit Gateway, VPN, Route 53)
│   └── Shared Services (ECR, CI/CD, 공용 도구)
│
├── Workload OU
│   ├── Dev Account
│   ├── Staging Account
│   └── Production Account
│
├── Log Archive OU
│   └── Log Account (모든 계정의 CloudTrail, VPC Flow Logs 집중)
│
└── Sandbox OU
    └── Sandbox Account (실험/PoC, 엄격한 비용 제한)
```

### SCP 설계 원칙

| 전략 | 설명 | 예시 |
|------|------|------|
| **거부 목록 (Denylist)** | 기본 허용 + 위험 작업만 차단 | 리전 제한, 특정 서비스 차단 |
| **허용 목록 (Allowlist)** | 기본 차단 + 필요한 것만 허용 | 매우 제한적 환경 (규제 산업) |

**자주 사용하는 SCP 규칙:**

| 규칙 | 효과 |
|------|------|
| 리전 제한 | `ap-northeast-2` 외 리전의 모든 작업 차단 |
| Root 사용 제한 | 모든 멤버 계정에서 root 사용 차단 |
| 보안 서비스 보호 | CloudTrail, Config, GuardDuty 비활성화 차단 |
| 네트워크 보호 | IGW 생성 차단 (prod), VPC 피어링 제한 |
| 암호화 강제 | 암호화 없는 S3 버킷, EBS 볼륨 생성 차단 |

### Control Tower vs 직접 구성

| 항목 | Control Tower | 직접 구성 |
|------|--------------|----------|
| 설정 난이도 | 낮음 (자동화) | 높음 (수동) |
| 커스터마이징 | 제한적 | 완전 자유 |
| Guardrails | 사전 정의 + 커스텀 | SCP + Config Rules 직접 작성 |
| Account Factory | 기본 제공 (AFT 연동) | Terraform/CloudFormation 직접 구현 |
| 적합 환경 | 신규 조직, 빠른 시작 | 기존 조직, 복잡한 요구사항 |

### IAM Identity Center (구 AWS SSO)

```
사용자 (외부 IdP: Azure AD, Okta)
    │
    ▼
[IAM Identity Center] ─── Single Sign-On
    │
    ├── Permission Set: AdminAccess → Prod Account (운영팀)
    ├── Permission Set: ReadOnly → Prod Account (개발팀)
    ├── Permission Set: PowerUser → Dev Account (개발팀)
    └── Permission Set: AuditAccess → Audit Account (보안팀)
```

- 하나의 로그인 포털에서 모든 계정에 역할별 접근
- 외부 IdP와 SCIM으로 사용자/그룹 자동 동기화
- 세션 기간, MFA 정책 중앙 관리

> **함께 보기**: [IAM과 접근 제어](#2-iam과-접근-제어) - IAM 정책 유형 및 최소 권한 원칙
> **함께 보기**: [클라우드 보안](../system_design/10_security.md) - IAM, 감사 및 규정 준수
> **함께 보기**: [재해 복구](../system_design/14_disaster_recovery.md) - 멀티 계정 DR 전략
