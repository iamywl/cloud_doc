# 보안 - 중급 문제

---

## Q1. WAF의 동작 원리와 OWASP Top 10 방어 전략을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
일반 방화벽(L3/L4)은 IP 주소와 포트 번호만 검사한다. 웹 애플리케이션에 대한 SQL Injection(사용자 입력에 SQL 구문을 삽입하여 DB를 조작하는 공격)이나 XSS(Cross-Site Scripting, 악성 스크립트를 웹 페이지에 삽입하는 공격) 같은 L7 공격은 정상적인 HTTP 포트(80/443)를 사용하므로, 일반 방화벽으로는 탐지할 수 없다. 이를 해결하기 위해 HTTP 요청의 내용(헤더, 바디, URI)까지 검사하는 WAF(Web Application Firewall)가 등장했다.

### WAF 동작 원리
L7(HTTP/HTTPS) 계층에서 웹 요청의 내용(URI, 헤더, 쿼리스트링, 본문)을 검사하여 악성 요청을 차단하는 방화벽이다. 요청이 WAF 규칙에 매칭되면 차단(Block), 허용(Allow), 또는 카운트(Count, 차단하지 않고 기록만)할 수 있다.

### 규칙 유형
| 유형 | 설명 | 예시 |
|------|------|------|
| Rate-based | 요청 빈도 제한 | 동일 IP 5분간 2,000회 초과 차단 |
| Regular | 조건 기반 매칭 | URI, 헤더, 쿼리스트링 검사 |
| Managed Rules | AWS/마켓플레이스 관리 규칙 | OWASP Core Rule Set |

### OWASP Top 10 대응

OWASP(Open Web Application Security Project)는 웹 애플리케이션의 10대 보안 위협을 정기적으로 발표하는 비영리 단체다.

| 위협 | WAF 대응 | 추가 방어 |
|------|---------|----------|
| SQL Injection | SQL Injection 규칙 | Prepared Statement (파라미터화된 쿼리로 SQL 구문 삽입 원천 방지) |
| XSS | XSS 매칭 규칙 | CSP(Content Security Policy) 헤더, 출력 인코딩 |
| SSRF | URI 차단 규칙 | IMDSv2 필수 (세션 토큰 방식으로 메타데이터 접근 보호) |
| Broken Auth | Rate Limiting | MFA, 계정 잠금 |
| Security Misconfiguration | - | Config Rules |

### 운영 모범 사례
1. 신규 규칙은 **Count 모드**로 먼저 배포 (최소 1~2주 오탐 분석)
2. 로그 분석: S3 + Athena 조합으로 공격 패턴 분석 (WAF 로그를 S3에 저장, SQL로 쿼리)
3. Managed Rules 버전 고정 → 스테이징에서 테스트 → 프로덕션 업그레이드

</details>

---

## Q2. DDoS 공격 유형과 클라우드 방어 전략을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
DDoS(Distributed Denial of Service, 분산 서비스 거부)는 다수의 좀비 시스템(봇넷)에서 대량의 트래픽을 보내 서비스를 마비시키는 공격이다. 클라우드 환경에서는 Auto Scaling으로 일부 흡수가 가능하지만, 이는 동시에 비용 급증(billing attack)을 유발할 수 있다.

### DDoS 공격 유형

| 계층 | 유형 | 예시 | 방어 |
|------|------|------|------|
| L3/L4 | Volumetric | UDP Flood, DNS Amplification | Shield Standard |
| L3/L4 | Protocol | SYN Flood, Ping of Death | Shield Standard, NACL |
| L7 | Application | HTTP Flood, Slowloris | WAF Rate-based |

- **DNS Amplification**: 작은 DNS 쿼리(약 60바이트)로 큰 응답(최대 4,000바이트)을 유발하여 피해자에게 대량 트래픽을 전송하는 반사 공격. 증폭 비율이 약 50~70배에 달한다.
- **SYN Flood**: TCP 3-way 핸드셰이크의 SYN 패킷만 대량 전송하여 서버의 연결 대기 테이블(SYN backlog)을 가득 채우는 공격이다.
- **Slowloris**: HTTP 요청 헤더를 아주 천천히 전송하여 서버의 연결을 오래 점유하는 L7 공격이다.

### Shield Standard vs Advanced

| 항목 | Standard | Advanced |
|------|----------|----------|
| 비용 | 무료 | $3,000/월 |
| DRT 지원 | X | O (24/7 전문가 지원) |
| 비용 보호 | X | O (DDoS 스케일링 비용 환불, AWS Shield Advanced SLA 기준) |
| 가시성 | 기본 | 실시간 공격 대시보드 |

### 다계층 방어 아키텍처
1. Route 53 (DNS 레벨 방어 — DNSSEC, 지오 차단)
2. CloudFront + Shield (엣지에서 L3/L4 DDoS 흡수, 전 세계 450+ PoP에서 분산 처리)
3. WAF (L7 공격 차단 — Rate Limiting, Bot Control)
4. ALB + Auto Scaling (정상 트래픽 증가 대응)
5. NACL (특정 IP 대역 긴급 차단)

</details>

---

## Q3. Secrets 관리 전략과 하드코딩 금지 원칙을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
Git의 설계 특성상 한 번 커밋된 시크릿은 이력에 영구 보존되며, 파일을 삭제해도 Git 히스토리에서 복구 가능하다. GitGuardian의 "State of Secrets Sprawl 2023" 보고서에 따르면, 2022년 한 해 동안 공개 GitHub 리포에서 1,000만 건 이상의 시크릿이 노출되었다.

### 하드코딩의 위험성
- Git 커밋 이력에 영구 보존 → 공개 리포 노출 시 즉시 공격
- 키 로테이션 시 코드 변경 + 재배포 필요
- 환경별 설정 분리 불가

### Secrets 관리 도구 비교

| 항목 | Secrets Manager | SSM Parameter Store | Vault |
|------|----------------|--------------------| ------|
| 자동 로테이션 | O (Lambda 기반) | X | O (동적 시크릿) |
| 비용 | $0.40/시크릿/월 | 무료 (Standard) | 자체 운영 |
| RDS 통합 | 네이티브 | 수동 | 플러그인 |
| 동적 시크릿 | X | X | O (요청 시 즉시 생성, TTL 후 자동 삭제) |
| 멀티 클라우드 | X | X | O |

### 모범 사례
1. **절대 하드코딩 금지**: 환경변수 또는 시크릿 관리 도구 사용
2. **자동 로테이션**: 30~90일 주기 자동 교체 (유출 미탐지 시에도 피해 기간 제한)
3. **IAM Role**: EC2/Lambda에 IAM Role로 시크릿 접근 (Access Key 불필요)
4. **감사 추적**: CloudTrail로 시크릿 접근 기록
5. **환경 분리**: dev/staging/prod 시크릿 완전 분리
6. **유출 대응**: git-secrets 훅 (커밋 전 시크릿 패턴 스캔), CI에 시크릿 스캔 통합

</details>

---

## Q4. 컨테이너 보안의 주요 위협과 대응 방안을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
컨테이너(Docker, Kubernetes)는 애플리케이션 배포의 표준이 되었지만, 경량화된 구조로 인해 고유한 보안 위협이 존재한다. 기존 VM과 달리 컨테이너는 호스트 OS 커널을 공유하므로, 권한 상승(Privilege Escalation) 공격 시 호스트 전체가 위험해진다.

### 보안 라이프사이클

| 단계 | 위협 | 대응 |
|------|------|------|
| 빌드 | 취약 베이스 이미지, 패키지 | alpine/distroless 사용, Trivy 스캐닝 |
| 빌드 | 시크릿 포함 | .dockerignore, 멀티스테이지 빌드 |
| 배포 | 미검증 이미지 | Admission Controller(K8s에 배포되는 리소스를 검증/차단하는 컨트롤러), 이미지 서명(Cosign) |
| 배포 | 과도한 권한 | Pod Security Standards |
| 런타임 | 권한 상승, 파일 변조 | seccomp(시스템 콜 필터링), AppArmor(접근 제어), Falco(런타임 이상 행위 탐지) |

### Pod 보안 설정

```yaml
securityContext:
  runAsNonRoot: true           # root 실행 금지 (컨테이너 탈출 시 피해 제한)
  readOnlyRootFilesystem: true # 파일시스템 읽기 전용 (악성 파일 쓰기 차단)
  allowPrivilegeEscalation: false  # 권한 상승 차단
  capabilities:
    drop: ["ALL"]              # 모든 Linux capability 제거 (필요한 것만 추가)
```

### Pod Security Standards (PSS)

Kubernetes 1.25부터 기본 제공되는 Pod 보안 정책이다. 세 가지 수준으로 나뉜다:

- **Privileged**: 제한 없음. 호스트 네트워크, 호스트 PID, 모든 볼륨 마운트가 허용된다. 시스템 컴포넌트(kube-system, CNI 플러그인 등)에만 사용해야 한다.
- **Baseline**: 알려진 위험 설정을 차단한다. 구체적으로: hostNetwork 사용 금지, hostPID/hostIPC 사용 금지, privileged 컨테이너 금지, 위험한 Linux capability(NET_RAW 등) 사용 금지. 대부분의 일반 워크로드에 적합하다.
- **Restricted**: 최대 보안 수준. Baseline의 모든 제한에 추가로: runAsNonRoot 필수, seccomp 프로파일 필수, 모든 capability drop, 볼륨 타입 제한(configMap, secret, emptyDir 등만 허용). 민감 데이터를 다루는 워크로드에 적용한다.

### 이미지 보안 체크리스트
- 최소 베이스 이미지 사용 (alpine: ~5MB, distroless: 쉘 미포함으로 공격 표면 최소화)
- 불필요한 패키지 제거, 버전 고정 (태그 대신 SHA256 digest 사용)
- CI에 취약점 스캐닝 통합 (Critical/High 발견 시 빌드 실패)
- 이미지 서명 (Cosign) + Admission Controller에서 검증

</details>

---

## Q5. ABAC과 RBAC의 차이를 설명하고 적합한 상황을 서술하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
조직이 성장하면서 사용자, 리소스, 프로젝트의 수가 급증하면 RBAC(Role-Based Access Control)만으로는 관리가 어려워진다. 예를 들어, 5개 프로젝트 x 3개 환경 x 4개 역할 = 60개의 IAM Role/정책이 필요하며, 프로젝트 추가 시마다 새 Role을 만들어야 한다. 이 "역할 폭발(Role Explosion)" 문제를 해결하기 위해 ABAC이 등장했다.

### RBAC (Role-Based Access Control)
역할(Role)에 권한을 부여하고, 사용자를 역할에 매핑하는 방식이다.
- 예: DevRole, OpsRole, AuditRole 각각 별도 정책

### ABAC (Attribute-Based Access Control)
속성(Attribute/Tag)에 기반하여 접근을 제어하는 방식이다. IAM에서는 주로 **태그(Tag)**를 사용한다.
- 예: 사용자의 project 태그 = 리소스의 project 태그 → 접근 허용

### 비교

| 구분 | RBAC | ABAC |
|------|------|------|
| 권한 기반 | 역할 (Role) | 속성 (Tag) |
| 확장성 | 역할 수 증가 시 복잡 | 태그 기반 유연 확장 |
| 정책 수 | 역할별 정책 필요 | 소수 정책으로 다수 제어 |
| 새 프로젝트 추가 | 정책 수정 필요 | 태그만 부여 |

### 적합한 상황
- **RBAC**: 역할이 명확하고 변경이 적은 조직 (소규모, 전통 기업)
- **ABAC**: 프로젝트/팀이 동적으로 변화하는 조직 (스타트업, 대규모 MSA)
- **혼합**: RBAC으로 기본 구조 + ABAC으로 세밀한 제어 (실무에서 가장 일반적)

</details>

---

## Q6. API 보안 전략을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
마이크로서비스 아키텍처와 모바일 앱의 확산으로 API가 시스템의 핵심 인터페이스가 되었다. API는 데이터와 기능을 직접 노출하므로, 인증 없는 API 호출은 곧 데이터 유출로 이어진다. OWASP는 2019년 "API Security Top 10"을 별도로 발표하여 API 고유의 보안 위협을 정의했다.

### API Gateway 보안 계층

| 계층 | 기법 | 설명 |
|------|------|------|
| 인증 | Cognito / Lambda Authorizer | JWT(JSON Web Token, 서명된 인증 토큰) 검증, 커스텀 인증 |
| 인가 | IAM Policy / Scope | 리소스별 접근 제어 |
| 제한 | 스로틀링 / Usage Plan | 요청 빈도 제한 (기본 10,000 req/s) |
| 검증 | Request Validation | 요청 본문 스키마 검증 (잘못된 형식 거부) |
| 방어 | WAF WebACL | SQL Injection, XSS 차단 |
| 암호화 | TLS / mTLS | 전송 암호화, 상호 인증 |

### 인증 방식 비교
- **API Key**: 식별 목적만 (보안 아님). 헤더에 평문 전송되므로 인증 수단이 아니다
- **OAuth 2.0 / JWT**: 표준 인증/인가, 토큰 기반. 서버가 상태를 유지하지 않아도 됨
- **Lambda Authorizer**: API Gateway가 요청 수신 시 Lambda 함수를 호출하여 커스텀 인증 로직 수행. 토큰 검증, 헤더 분석, 외부 인증 시스템 연동 등 유연한 처리 가능
- **IAM Auth**: AWS 서비스 간 통신 (SigV4 서명)

### 모범 사례
1. HTTPS만 허용 (HTTP 비활성화)
2. 요청 검증 (Request Validation) 활성화
3. Rate Limiting + Usage Plan 설정
4. WAF 연동으로 웹 공격 차단
5. Resource Policy로 접근 IP/VPC 제한
6. 액세스 로깅 활성화 (CloudWatch Logs)

</details>

---

## Q7. 다계층 방어(Defense in Depth) 전략을 클라우드에서 구현하는 방법을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경
다계층 방어(Defense in Depth)는 군사 전략에서 유래한 개념으로, 하나의 방어선이 뚫리더라도 다음 방어선이 있어 적의 진격을 지연시키는 전략이다. IT 보안에서는 NIST가 이 원칙을 채택하여 "단일 보안 통제에 의존하지 말고, 여러 계층에 독립적인 보안을 적용하라"고 권고한다.

### 다계층 방어란
하나의 보안 계층이 뚫리더라도 다음 계층에서 방어하는 심층 방어 전략이다. 각 계층은 서로 다른 공격 벡터를 방어하며, 독립적으로 동작한다.

### 계층별 구현

| 계층 | AWS 구현 | 역할 |
|------|---------|------|
| **엣지** | CloudFront + Shield + WAF | DDoS/웹 공격 방어 (트래픽이 VPC에 도달하기 전에 차단) |
| **네트워크** | VPC, SG, NACL, Network Firewall | 네트워크 격리/필터링 |
| **접근 제어** | IAM, MFA, SCP | 인증/인가 |
| **데이터** | KMS, SSE, ACM | 암호화 (전송/저장) |
| **애플리케이션** | SAST, SCA, Inspector | 코드/의존성 보안 |
| **탐지/대응** | GuardDuty, Config, Security Hub | 위협 탐지/자동 대응 |

### 핵심 원칙
1. 모든 계층에 독립적인 보안 제어 적용 (하나가 실패해도 나머지가 방어)
2. 한 계층의 실패가 전체 침해로 이어지지 않도록 설계
3. 탐지와 대응은 모든 계층에 걸쳐 수행 (CloudTrail, VPC Flow Logs, GuardDuty)
4. 정기 보안 감사 + 모의 침투 테스트
5. 보안 교육으로 인적 보안 강화 (피싱 시뮬레이션 등)

</details>

---

## 참고문헌 (References)

- [AWS WAF 공식 문서](https://docs.aws.amazon.com/waf/latest/developerguide/)
- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/)
- [AWS Secrets Manager 공식 문서](https://docs.aws.amazon.com/secretsmanager/latest/userguide/)
- [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [AWS Well-Architected Framework - Security Pillar](https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/welcome.html)
- [GitGuardian - State of Secrets Sprawl 2023](https://www.gitguardian.com/state-of-secrets-sprawl-report-2023)
