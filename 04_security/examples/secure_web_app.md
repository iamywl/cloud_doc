# 보안 웹 애플리케이션 아키텍처 예제

## 등장 배경

웹 애플리케이션은 인터넷에 직접 노출되므로 가장 공격 빈도가 높은 시스템이다. Verizon의 "2023 Data Breach Investigations Report(DBIR)"에 따르면, 전체 침해 사고의 약 83%가 외부 행위자에 의한 것이며, 웹 애플리케이션이 주요 공격 벡터 중 하나다.

초기 웹 서비스는 단일 서버에 모든 기능을 배포하고, 앞에 방화벽 하나를 두는 구조였다. 이 구조에서는 방화벽이 뚫리면 모든 데이터가 노출되었다. 현대 클라우드 아키텍처에서는 **계층별 독립 보안(Defense in Depth)**을 적용하여, 엣지 → 네트워크 → 애플리케이션 → 데이터 각 계층에서 독립적으로 보안을 적용한다. 하나의 계층이 뚫려도 다음 계층이 방어하는 구조다.

## 1. 전체 보안 아키텍처

```
[사용자]
    │
    ▼
[Route 53] ─── DNSSEC 활성화 (DNS 응답 위변조 방지)
    │
    ▼
[CloudFront] ─── TLS 1.3 강제, 보안 헤더 주입
    │               OAC로 S3 직접 접근 차단
    ▼
[AWS WAF] ─── OWASP 규칙, Rate Limiting, Bot 탐지
    │
    ▼
[ALB] ─── HTTPS Only, 보안 그룹: CloudFront IP만
    │
    ▼
[ECS/EKS (Private Subnet)]
    │   IAM Role (최소 권한)
    │   ECR 이미지 스캐닝
    │   Secrets Manager 연동
    │
    ├──→ [RDS (Private Subnet)]
    │     암호화, SG: App만, Multi-AZ
    │
    ├──→ [ElastiCache (Private Subnet)]
    │     전송중 암호화, AUTH 토큰
    │
    └──→ [S3] ─── VPC Endpoint 경유
          SSE-KMS, Block Public Access
```

## 2. 계층별 보안 설정

### 엣지 보안 (CloudFront + WAF)

| 설정 | 값 | 목적 |
|------|---|------|
| 최소 TLS 버전 | TLSv1.2 | 취약 프로토콜 차단 (TLS 1.0/1.1은 POODLE, BEAST 공격에 취약) |
| 보안 헤더 | HSTS, CSP, X-Frame-Options | 브라우저 보안 |
| WAF Rate Limit | 2000 req/5min/IP | DDoS/브루트포스 방지 |
| Geo Restriction | 서비스 대상 국가만 | 불필요한 공격 표면 축소 |
| Origin Access Control | OAC 사용 | S3 직접 접근 차단 |

#### OAC(Origin Access Control)가 등장한 이유

기존에는 OAI(Origin Access Identity)를 사용하여 CloudFront만 S3에 접근하도록 제한했다. 그러나 OAI에는 다음과 같은 한계가 있었다:

1. **SSE-KMS 미지원**: OAI는 KMS로 암호화된 S3 객체에 접근할 수 없었다. KMS 키 정책에 OAI를 추가하는 것이 불가능했기 때문이다.
2. **POST/PUT 미지원**: OAI는 GET 요청만 지원하여, S3에 파일을 업로드하는 시나리오에서는 별도의 Pre-signed URL을 사용해야 했다.
3. **세밀한 권한 제어 불가**: OAI는 단일 신원으로 동작하여 버킷별/경로별 세밀한 IAM 정책 적용이 어려웠다.

OAC는 이 문제를 해결한다. OAC는 AWS Signature Version 4(SigV4)를 사용하여 CloudFront가 IAM 서비스 프린시펄로서 S3에 요청을 서명한다. 이를 통해 SSE-KMS 호환, POST/PUT 지원, 세밀한 IAM 정책 적용이 모두 가능해졌다.

### 애플리케이션 보안

보안 헤더(Security Header)는 브라우저에게 보안 정책을 지시하는 HTTP 응답 헤더다. CloudFront Response Headers Policy를 사용하면 Lambda@Edge 없이도 보안 헤더를 주입할 수 있다.

```
보안 헤더 설정 (CloudFront Response Headers Policy):
  Strict-Transport-Security: max-age=63072000; includeSubDomains
    → HSTS: 브라우저에게 향후 2년간 HTTPS만 사용하도록 지시
  Content-Security-Policy: default-src 'self'; script-src 'self'
    → CSP: 외부 스크립트 로딩을 차단하여 XSS 공격 방지
  X-Content-Type-Options: nosniff
    → 브라우저의 MIME 타입 추측을 비활성화
  X-Frame-Options: DENY
    → iframe 삽입을 차단하여 클릭재킹(Clickjacking) 방지
  Referrer-Policy: strict-origin-when-cross-origin
    → 외부 사이트로의 리퍼러 정보 노출 최소화
```

### 인증/인가 아키텍처

```
[사용자] ──로그인──→ [Cognito User Pool]
                         │
                    JWT 토큰 발급
                         │
                         ▼
              [API Gateway / ALB]
              JWT 검증 (Cognito Authorizer)
                         │
                    토큰 유효 → 백엔드 호출
                    토큰 무효 → 401 반환

토큰 구성:
  Access Token  → API 접근 권한 (짧은 수명: 1시간)
  Refresh Token → Access Token 갱신 (긴 수명: 30일)
  ID Token     → 사용자 정보 (프로필)
```

- **JWT(JSON Web Token)**: `Header.Payload.Signature` 구조의 토큰이다. 서버가 비밀키로 서명하므로, 토큰을 변조하면 서명 검증에 실패한다. 서버가 세션 상태를 유지하지 않아도 되므로 수평 확장(스케일아웃)에 유리하다.
- **Access Token의 수명이 짧은 이유**: 토큰이 탈취되더라도 1시간 후에는 자동으로 만료되어 피해 범위를 제한한다.

#### Lambda Authorizer 토큰 검증 구현 예시

Lambda Authorizer는 API Gateway가 요청을 백엔드로 전달하기 전에 Lambda 함수를 호출하여 커스텀 인증 로직을 수행하는 방식이다.

```python
# Lambda Authorizer 구현 예시 (Python)
import jwt
import json
import os

def handler(event, context):
    token = event['authorizationToken'].replace('Bearer ', '')
    
    try:
        # 1. JWT 토큰 디코딩 및 서명 검증
        #    JWKS(JSON Web Key Set) URL에서 공개키를 가져와 검증
        decoded = jwt.decode(
            token,
            key=get_public_key(),        # Cognito/IdP의 공개키
            algorithms=['RS256'],         # 서명 알고리즘 명시 (반드시 지정)
            audience=os.environ['CLIENT_ID'],  # 토큰의 수신자 검증
            issuer=os.environ['ISSUER_URL']    # 토큰 발급자 검증
        )
        
        # 2. 추가 비즈니스 로직 검증
        #    (예: 사용자 그룹, 커스텀 클레임 확인)
        if 'admin' not in decoded.get('cognito:groups', []):
            raise Exception('Insufficient permissions')
        
        # 3. IAM 정책 문서 반환 (API Gateway에 전달)
        return generate_policy(decoded['sub'], 'Allow', event['methodArn'])
        
    except jwt.ExpiredSignatureError:
        raise Exception('Unauthorized: Token expired')
    except jwt.InvalidTokenError:
        raise Exception('Unauthorized: Invalid token')

def generate_policy(principal_id, effect, resource):
    return {
        'principalId': principal_id,
        'policyDocument': {
            'Version': '2012-10-17',
            'Statement': [{
                'Action': 'execute-api:Invoke',
                'Effect': effect,
                'Resource': resource
            }]
        }
    }
```

## 3. 데이터 보안

```
┌─── 전송 중 ─────────────────────────────┐
│  [클라이언트] ──HTTPS──→ [CloudFront]    │
│  [CloudFront] ──HTTPS──→ [ALB]          │
│  [App] ──TLS──→ [RDS/ElastiCache]       │
│  [App] ──HTTPS──→ [S3 VPC Endpoint]     │
└─────────────────────────────────────────┘

┌─── 저장 시 ─────────────────────────────┐
│  [RDS] → KMS CMK 암호화                 │
│  [S3] → SSE-KMS                         │
│  [EBS] → KMS 기본 암호화                 │
│  [ElastiCache] → At-Rest 암호화          │
│  [Secrets Manager] → KMS 자동 암호화     │
└─────────────────────────────────────────┘
```

### 민감 데이터 처리

| 데이터 유형 | 처리 방법 |
|-----------|----------|
| 비밀번호 | bcrypt/scrypt 해싱 (평문 저장 절대 금지). bcrypt는 의도적으로 연산을 느리게 설계하여 무차별 대입 공격의 비용을 높인다 |
| 개인정보 (PII) | 컬럼 레벨 암호화, 접근 로깅 |
| 카드 정보 | PCI DSS 준수, 토큰화 (직접 저장 금지). 토큰화란 실제 카드번호를 무의미한 토큰으로 대체하여 저장하는 방식이다 |
| API 키/시크릿 | Secrets Manager (자동 로테이션) |
| 세션 데이터 | Redis AUTH + 전송 암호화 + TTL(Time To Live, 만료 시간) |

## 4. 네트워크 격리

```
┌─── VPC (10.0.0.0/16) ──────────────────────────┐
│                                                 │
│  ┌─ Public Subnet ──────────────────────────┐  │
│  │  [NAT Gateway]  [ALB]                    │  │
│  │  SG: 443 from CloudFront Managed Prefix  │  │
│  └──────────────────────────────────────────┘  │
│                                                 │
│  ┌─ Private App Subnet ────────────────────┐   │
│  │  [ECS Tasks / EKS Pods]                 │   │
│  │  SG: 8080 from ALB SG only             │   │
│  │  아웃바운드: NAT GW (패치), VPC EP (AWS) │   │
│  └──────────────────────────────────────────┘  │
│                                                 │
│  ┌─ Private Data Subnet ──────────────────┐   │
│  │  [RDS] [ElastiCache]                   │   │
│  │  SG: 5432/6379 from App SG only        │   │
│  │  아웃바운드: 없음                       │   │
│  └──────────────────────────────────────────┘  │
│                                                 │
│  VPC Endpoints: S3 (Gateway), Secrets Manager,  │
│  ECR, CloudWatch Logs, KMS (Interface)          │
└─────────────────────────────────────────────────┘
```

- **CloudFront Managed Prefix List**: CloudFront의 IP 범위를 AWS가 관리하는 프리픽스 리스트로 제공한다. ALB의 Security Group에서 이 프리픽스 리스트를 소스로 지정하면 CloudFront에서 오는 트래픽만 허용할 수 있다.
- **Data Subnet 아웃바운드 없음**: 데이터 계층은 외부로 나가는 트래픽이 전혀 필요하지 않다. 이를 통해 데이터 유출 경로를 원천 차단한다.

## 5. CI/CD 파이프라인 보안

```
[개발자] → [CodeCommit/GitHub]
              │
              ▼
        [CodeBuild]
          ├── SAST: SonarQube / Semgrep (소스 코드 정적 분석)
          ├── SCA: Snyk / Dependabot (오픈소스 취약점 스캔)
          ├── 시크릿 스캔: git-secrets / trufflehog (하드코딩된 비밀값 탐지)
          ├── 컨테이너 스캔: Trivy / ECR 스캔 (컨테이너 이미지 CVE 탐지)
          └── IaC 스캔: checkov / tfsec (Terraform/CloudFormation 보안 설정 검사)
              │
              ▼
        [ECR] ← 이미지 서명 (Cosign으로 이미지 무결성 보장)
              │
              ▼
        [ECS/EKS 배포] ← 서명 검증 (Admission Controller에서 미서명 이미지 차단)
```

## 6. 모니터링과 알림

| 모니터링 대상 | 도구 | 알림 조건 |
|-------------|------|----------|
| API 호출 | CloudTrail | Root 로그인, IAM 변경 |
| 웹 공격 | WAF 로그 | 차단 건수 급증 |
| 위협 | GuardDuty | High Severity Finding |
| 취약점 | Inspector | Critical CVE 탐지 |
| 설정 변경 | Config | SG 0.0.0.0/0 추가 |
| 인증 실패 | Cognito + CloudWatch | 로그인 실패 급증 |

## 7. 보안 체크리스트 요약

| 계층 | 필수 설정 |
|------|----------|
| 엣지 | CloudFront + WAF + Shield, TLS 1.2+ |
| 인증 | Cognito/OIDC, JWT, MFA |
| 네트워크 | Private Subnet, SG 최소화, VPC Endpoint |
| 애플리케이션 | SAST/SCA, 보안 헤더, 입력 검증 |
| 데이터 | KMS 암호화, Secrets Manager, 접근 로깅 |
| 컨테이너 | 이미지 스캔, non-root, 읽기전용 FS |
| 감사 | CloudTrail, Config Rules, GuardDuty |

## 실무 팁

- **보안 헤더 배포**: CloudFront Response Headers Policy를 사용하면 Lambda@Edge 없이도 보안 헤더를 주입할 수 있다 (비용 절감).
- **Cognito 사용자 풀 고급 보안**: Cognito Advanced Security 기능을 활성화하면 이상 로그인 탐지, 계정 탈취 방어, 적응형 인증이 가능하다 (추가 비용 $0.050/MAU).
- **ECR 이미지 스캔 자동화**: ECR에 "scan on push" 옵션을 활성화하면 이미지 푸시 시 자동으로 CVE 스캔이 수행된다 (무료).
- **HTTPS Redirect**: ALB에서 HTTP(80) 리스너에 HTTPS(443) 리다이렉트 규칙을 추가하여 암호화되지 않은 연결을 방지한다.

---

## 참고문헌 (References)

- [AWS Well-Architected Framework - Security Pillar](https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/welcome.html)
- [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/)
- [Mozilla Web Security Guidelines](https://infosec.mozilla.org/guidelines/web_security)
- [AWS WAF Security Automations](https://aws.amazon.com/solutions/implementations/aws-waf-security-automations/)
- [Content Security Policy (CSP) Reference](https://content-security-policy.com/)
- [AWS CloudFront OAC 문서](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html) — OAI에서 OAC로의 전환 배경 포함
- [Verizon DBIR 2023](https://www.verizon.com/business/resources/reports/dbir/) — 웹 애플리케이션 공격 통계 출처
