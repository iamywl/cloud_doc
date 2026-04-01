# 네트워크 보안

## 등장 배경

인터넷이 상용화된 1990년대부터 기업 네트워크는 외부 공격에 노출되기 시작했다. 초기에는 경계(perimeter) 방화벽 하나로 "내부는 안전, 외부는 위험"이라는 단순한 모델을 적용했다. 그러나 2000년대 이후 웹 애플리케이션이 보편화되면서 L7(애플리케이션 계층) 공격, DDoS(Distributed Denial of Service, 분산 서비스 거부 공격), 그리고 내부자 위협이 증가했고, **단일 방화벽만으로는 충분하지 않다**는 인식이 자리잡았다.

클라우드 환경에서는 네트워크 경계 자체가 모호해졌다. 서버가 여러 리전(Region, 지리적으로 분리된 데이터센터 그룹)에 분산되고, 외부 API 호출이 빈번하며, 사용자가 어디서든 접근한다. 이에 따라 **다계층 방어(Defense in Depth)** 전략이 필수가 되었다. 각 계층에서 독립적으로 보안을 적용하여, 하나의 방어선이 뚫리더라도 다음 계층에서 공격을 차단하는 구조다.

## 1. 다계층 방어 아키텍처: 왜 이 순서인가

아래 아키텍처에서 각 계층은 트래픽이 최종 애플리케이션에 도달하기 전에 순차적으로 필터링한다. 외부에서 가까운 계층(엣지)이 대량의 악성 트래픽을 먼저 걸러내어 내부 리소스의 부하를 줄이는 구조다.

```
인터넷 트래픽
    │
    ▼
[Route 53] ─── DNS 방어 (DNSSEC으로 DNS 응답 위변조 방지, 지오 차단)
    │
    ▼
[CloudFront + Shield] ─── L3/L4 DDoS 흡수 (전 세계 450+ 엣지 로케이션에서 분산 처리)
    │
    ▼
[AWS WAF] ─── L7 웹 공격 차단 (SQL Injection, XSS 등 HTTP 페이로드 검사)
    │
    ▼
[ALB/NLB] ─── 로드밸런싱 + TLS 종료
    │
    ▼
[Network Firewall] ─── 상태저장 패킷 검사 (IDS/IPS, 시그니처 기반 위협 탐지)
    │
    ▼
[NACL] ─── 서브넷 레벨 (Stateless, IP/포트 기반 필터링)
    │
    ▼
[Security Group] ─── 인스턴스 레벨 (Stateful, 연결 추적 기반 필터링)
    │
    ▼
[Application] ─── 앱 레벨 방어 (입력 검증, 인증)
```

- **DNSSEC(DNS Security Extensions)**: DNS 응답에 디지털 서명을 추가하여 위변조를 방지하는 기술이다.
- **IDS/IPS(Intrusion Detection/Prevention System)**: 네트워크 트래픽에서 알려진 공격 패턴(시그니처)을 탐지(IDS)하고 차단(IPS)하는 시스템이다.

## 2. WAF (Web Application Firewall)

WAF(Web Application Firewall)는 HTTP/HTTPS 요청의 내용(헤더, 바디, URI 등)을 검사하여 악성 요청을 차단하는 L7 방화벽이다. 일반 방화벽이 IP와 포트만 검사하는 것과 달리, WAF는 요청의 의미(semantics)를 분석한다.

### WAF 규칙 유형

| 유형 | 설명 | 예시 |
|------|------|------|
| Rate-based | 요청 빈도 제한 | 동일 IP에서 5분간 2,000회 초과 차단 |
| Regular | 조건 기반 매칭 | 특정 헤더, URI, 쿼리스트링 검사 |
| Managed Rules | AWS/마켓플레이스 관리 규칙 | OWASP Core Rule Set, Bot Control |

### OWASP Top 10 대응 매핑

OWASP(Open Web Application Security Project)는 웹 애플리케이션의 10대 보안 위협을 정기적으로 발표하는 비영리 단체다.

| 위협 | WAF 대응 | 추가 방어 |
|------|---------|----------|
| Injection (SQL/NoSQL) | SQL Injection 규칙 | Prepared Statement, ORM |
| Broken Authentication | Rate Limiting | MFA, 계정 잠금 정책 |
| XSS | XSS 매칭 규칙 | CSP 헤더, 출력 인코딩 |
| SSRF | URI 차단 규칙 | IMDSv2 필수, VPC Endpoint |
| Security Misconfiguration | - | Config Rules, Inspector |
| Broken Access Control | - | IAM, 앱 레벨 인가 |

- **SQL Injection**: 사용자 입력에 SQL 구문을 삽입하여 데이터베이스를 조작하는 공격이다.
- **XSS(Cross-Site Scripting)**: 웹 페이지에 악성 스크립트를 삽입하여 다른 사용자의 브라우저에서 실행시키는 공격이다.
- **SSRF(Server-Side Request Forgery)**: 서버가 내부 네트워크의 다른 서비스에 요청을 보내도록 속이는 공격이다. EC2의 IMDS(Instance Metadata Service)를 통해 IAM 자격증명을 탈취하는 데 악용된다.

### WAF 운영 모범 사례

```
1단계: Count 모드로 규칙 배포 (오탐 분석, 최소 1~2주 관찰)
2단계: 로그 분석 (S3 + Athena 또는 CloudWatch로 차단 대상 확인)
3단계: 오탐 예외 처리 후 Block 모드 전환
4단계: Managed Rules 버전 고정 → 테스트 → 업그레이드
```

## 3. DDoS 방어

DDoS(Distributed Denial of Service)는 다수의 좀비 시스템에서 대량의 트래픽을 보내 서비스를 마비시키는 공격이다.

### 공격 유형과 방어

| 계층 | 공격 유형 | 예시 | 방어 수단 |
|------|----------|------|----------|
| L3/L4 | Volumetric | UDP Flood, DNS Amplification | Shield Standard (자동) |
| L3/L4 | Protocol | SYN Flood, Ping of Death | Shield Standard, NACL |
| L7 | Application | HTTP Flood, Slowloris | WAF Rate-based, Shield Advanced |

- **Volumetric 공격**: 대역폭을 소진시키는 공격. DNS Amplification은 작은 DNS 쿼리로 큰 응답을 유발하여 피해자에게 대량의 트래픽을 전송하는 반사 공격이다.
- **Protocol 공격**: SYN Flood는 TCP 3-way 핸드셰이크의 SYN 패킷만 대량 전송하여 서버의 연결 대기 테이블(SYN backlog)을 가득 채우는 공격이다.
- **Slowloris**: HTTP 요청 헤더를 아주 천천히 전송하여 서버의 연결을 오래 점유하는 공격이다.

### Shield Standard vs Advanced

| 항목 | Standard | Advanced |
|------|----------|----------|
| 비용 | 무료 | $3,000/월 + 데이터 전송 |
| 보호 대상 | CloudFront, Route 53 | EC2, ELB, CloudFront, Global Accelerator |
| DRT 지원 | X | O (DDoS Response Team 24/7) |
| 비용 보호 | X | O (DDoS로 인한 스케일링 비용 환불) |
| 가시성 | 기본 메트릭 | 실시간 공격 가시성, 상세 보고서 |

## 4. API 보안

```
[클라이언트]
    │
    ▼
[API Gateway]
  ├── 인증: Cognito, Lambda Authorizer, IAM
  ├── 제한: 스로틀링 (10,000 req/s 기본)
  ├── 검증: 요청 본문 스키마 검증
  ├── WAF: WebACL 연동
  └── mTLS: 상호 인증서 검증
    │
    ▼
[Backend Service]
```

| 보안 기법 | 설명 |
|----------|------|
| API Key | 식별 목적 (보안 아님), 사용량 추적. API Key만으로는 인증이 아니며 헤더에 평문 전송되므로 보안 수단이 아니다 |
| OAuth 2.0 / JWT | 표준 인증/인가 토큰. JWT(JSON Web Token)는 서명된 토큰으로 서버가 상태를 유지하지 않고도 사용자를 인증할 수 있다 |
| Lambda Authorizer | 커스텀 인증 로직 (토큰/헤더 검증). API Gateway가 요청을 받으면 Lambda 함수를 호출하여 인증을 수행한다 |
| Resource Policy | API Gateway 접근 IP/VPC 제한 |
| Usage Plan | API Key별 요청 제한 (쿼터/스로틀) |

## 5. 네트워크 격리 패턴

```
┌─────────────── VPC ─────────────────┐
│                                     │
│  ┌─ Public Subnet ──────────────┐   │
│  │  [NAT GW]  [ALB]            │   │
│  └──────────────────────────────┘   │
│                                     │
│  ┌─ Private Subnet (App) ──────┐   │
│  │  [EC2/ECS]                  │   │
│  │  SG: ALB SG만 허용          │   │
│  └──────────────────────────────┘   │
│                                     │
│  ┌─ Private Subnet (Data) ─────┐   │
│  │  [RDS] [ElastiCache]        │   │
│  │  SG: App SG만 허용          │   │
│  └──────────────────────────────┘   │
│                                     │
│  [VPC Endpoint] ← S3, DynamoDB     │
│  (인터넷 경유 없이 AWS 서비스 접근)  │
└─────────────────────────────────────┘
```

이 구조에서 데이터 계층(RDS, ElastiCache)은 App 계층에서만 접근 가능하고, App 계층은 ALB에서만 접근 가능하다. 각 계층 간의 접근을 Security Group으로 체이닝하여 **인가된 경로 외에는 일체 통신이 불가능**하도록 설계한다.

## 6. Security Group vs NACL

| 구분 | Security Group | NACL |
|------|---------------|------|
| 적용 범위 | 인스턴스(ENI) | 서브넷 |
| 상태 | Stateful (리턴 트래픽 자동 허용) | Stateless (인/아웃 별도 규칙) |
| 기본 규칙 | 인바운드 전체 거부, 아웃바운드 전체 허용 | 모든 트래픽 허용 |
| 규칙 유형 | 허용만 | 허용 + 거부 |
| 평가 방식 | 모든 규칙 종합 평가 | 번호 순서대로 평가 (첫 매칭) |
| 사용 | 주 방화벽 | 서브넷 레벨 추가 방어 |

### Stateful 방화벽의 TCP 연결 추적 메커니즘

Security Group이 "Stateful(상태 저장)"이라는 것은 단순히 "리턴 트래픽을 자동 허용"한다는 의미가 아니라, **TCP 연결 추적 테이블(Connection Tracking Table)**을 유지한다는 의미다. 동작 방식은 다음과 같다:

1. **연결 생성**: 인바운드 SYN 패킷이 허용되면, Security Group은 연결 추적 테이블에 `{소스IP, 소스포트, 목적지IP, 목적지포트, 프로토콜}` 5-튜플(5-tuple) 항목을 생성한다.
2. **리턴 트래픽 허용**: 이 5-tuple에 매칭되는 아웃바운드 응답 패킷(SYN-ACK, ACK, 데이터 등)은 아웃바운드 규칙을 검사하지 않고 자동으로 허용된다.
3. **연결 종료**: TCP FIN/RST를 수신하거나 유휴 타임아웃(기본 350초)이 지나면 추적 항목이 삭제되고, 이후의 패킷은 다시 규칙 평가를 받는다.

반면 NACL은 Stateless이므로 연결 추적 테이블이 없다. 따라서 인바운드로 TCP 80을 허용해도, 응답 트래픽을 위해 아웃바운드에서 임시 포트(ephemeral port, 1024-65535) 범위를 명시적으로 허용해야 한다.

## 7. 제로 트러스트 네트워크 원칙

| 원칙 | 구현 방법 |
|------|----------|
| 신뢰하지 않는다 | 모든 요청에 인증/인가 필수 |
| 최소 접근 | 마이크로세그멘테이션 (SG를 세밀하게 분리) |
| 지속적 검증 | 매 요청마다 토큰/인증서 검증 |
| 암호화 통신 | 내부 통신도 mTLS 적용 |
| 가시성 확보 | 모든 트래픽 로깅 (VPC Flow Logs) |

## 8. 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| DDoS 방어 | Shield Standard/Advanced | Cloud Armor | Azure DDoS Protection |
| WAF | AWS WAF | Cloud Armor WAF | Azure WAF |
| 네트워크 방화벽 | Network Firewall | Cloud Firewall | Azure Firewall |
| VPC / 네트워크 | VPC, SG, NACL | VPC, Firewall Rules | VNet, NSG |
| API Gateway | API Gateway | Apigee / Cloud Endpoints | Azure API Management |
| 프라이빗 연결 | PrivateLink | Private Service Connect | Private Link |

## 주의사항

- **IMDSv2 필수화**: EC2 인스턴스 메타데이터 서비스(IMDS, Instance Metadata Service) v1은 단순 HTTP GET 요청으로 접근 가능하여 SSRF 공격에 취약하다. IMDSv2는 세션 토큰 방식(PUT 요청으로 토큰 발급 → 토큰을 헤더에 포함하여 GET 요청)으로 SSRF를 통한 메타데이터 탈취를 방지한다. 신규 인스턴스는 반드시 IMDSv2만 허용하도록 설정해야 한다.
- **WAF 오탐 관리**: Managed Rules 적용 초기에는 반드시 Count 모드로 운영하여 정상 트래픽 차단 여부를 확인해야 한다 (최소 1~2주 관찰 권장).
- **Shield Advanced 비용**: $3,000/월이지만, DDoS 공격으로 인한 Auto Scaling 비용이 환불되므로 대규모 서비스에서는 ROI가 높다. AWS Shield Advanced SLA에 따르면, DDoS 공격으로 인한 EC2, ELB, CloudFront, Route 53, Global Accelerator의 스케일링 비용에 대해 크레딧을 제공한다.

---

## 참고문헌 (References)

- [AWS WAF 공식 문서](https://docs.aws.amazon.com/waf/latest/developerguide/)
- [AWS Shield 공식 문서](https://docs.aws.amazon.com/waf/latest/developerguide/shield-chapter.html)
- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [Google Cloud Armor 문서](https://cloud.google.com/armor/docs)
- [NIST SP 800-41 - Guidelines on Firewalls](https://csrc.nist.gov/publications/detail/sp/800-41/rev-1/final)
- [AWS EC2 IMDSv2 문서](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html)
