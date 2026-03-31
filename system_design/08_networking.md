# 클라우드 네트워킹

## 1. 핵심 개념

### VPC (Virtual Private Cloud)
클라우드 내에서 논리적으로 격리된 가상 네트워크 환경이다. 자체 IP 주소 범위, 서브넷, 라우팅 테이블, 보안 그룹을 설정할 수 있다.

### VPC 구성 요소

```
┌─────────────────── VPC (10.0.0.0/16) ───────────────────┐
│                                                          │
│  ┌──── AZ-a ────────────┐  ┌──── AZ-b ────────────┐    │
│  │                      │  │                      │    │
│  │  Public Subnet       │  │  Public Subnet       │    │
│  │  10.0.1.0/24        │  │  10.0.3.0/24        │    │
│  │  [NAT GW] [Bastion] │  │  [NAT GW] [ALB]     │    │
│  │                      │  │                      │    │
│  │  Private Subnet      │  │  Private Subnet      │    │
│  │  10.0.2.0/24        │  │  10.0.4.0/24        │    │
│  │  [App Server]        │  │  [App Server]        │    │
│  │                      │  │                      │    │
│  │  DB Subnet           │  │  DB Subnet           │    │
│  │  10.0.5.0/24        │  │  10.0.6.0/24        │    │
│  │  [RDS Primary]       │  │  [RDS Standby]       │    │
│  │                      │  │                      │    │
│  └──────────────────────┘  └──────────────────────┘    │
│                                                          │
│  [Internet Gateway]  [Route Table]  [NACL]              │
└──────────────────────────────────────────────────────────┘
```

### 서브넷 유형

| 구분 | Public Subnet | Private Subnet |
|------|--------------|----------------|
| 인터넷 접근 | 가능 (IGW 연결) | 불가 (NAT GW를 통해서만 아웃바운드) |
| 배치 대상 | 로드밸런서, Bastion Host, NAT GW | 앱 서버, DB 서버 |
| 공인 IP | 자동/수동 할당 가능 | 불필요 |

### 보안 구성

```
Security Group (보안 그룹) - 인스턴스 레벨
  → Stateful (응답 트래픽 자동 허용)
  → 허용 규칙만 설정 (Whitelist)
  → 예: 웹 서버 SG → 인바운드 80, 443 허용

NACL (Network ACL) - 서브넷 레벨
  → Stateless (인바운드/아웃바운드 각각 설정)
  → 허용 + 거부 규칙 설정
  → 예: DB 서브넷 NACL → App 서브넷에서 3306만 허용

WAF (Web Application Firewall) - 애플리케이션 레벨
  → SQL Injection, XSS 등 웹 공격 차단
  → ALB, CloudFront에 연결
```

### DNS 서비스

```
Route 53 (AWS) / Cloud DNS (GCP) / Azure DNS

라우팅 정책:
- 단순 라우팅: 하나의 리소스로 라우팅
- 가중치 기반: 서버별 가중치로 트래픽 분배
- 지연시간 기반: 가장 낮은 지연시간의 리전으로 라우팅
- 장애조치: 헬스 체크 실패 시 대체 리소스로 라우팅
- 지리 위치: 사용자 위치 기반 라우팅
```

### CDN (Content Delivery Network)

```
CDN 동작 원리:

[사용자 (서울)] → [Edge Location (서울)] → 캐시 히트 → 즉시 응답
                                         → 캐시 미스 → [Origin (미국)] → 응답 + 캐싱

이점:
- 지연시간 감소 (물리적으로 가까운 Edge에서 제공)
- 오리진 서버 부하 감소
- DDoS 방어 효과
- SSL/TLS 처리 오프로드
```

---

## 2. 서술형 예제 문제

### 문제 1
> 웹 서비스를 AWS에 배포할 때, VPC를 설계하고 보안을 적용하는 방안을 서술하시오. Public Subnet과 Private Subnet의 역할과 배치 전략을 포함하시오.

### 모범 답안

**1. VPC 설계 기본 원칙**

보안을 위해 외부에 노출되어야 하는 자원만 Public Subnet에 배치하고, 나머지는 Private Subnet에 격리한다. 최소 2개의 가용 영역(AZ)에 걸쳐 서브넷을 배치하여 고가용성을 확보한다.

**2. VPC CIDR 설계**

VPC CIDR: 10.0.0.0/16 (65,536개 IP)

| 서브넷 | CIDR | AZ | 용도 |
|--------|------|----|------|
| Public-a | 10.0.1.0/24 | AZ-a | ALB, NAT GW, Bastion |
| Public-b | 10.0.2.0/24 | AZ-b | ALB, NAT GW |
| Private-a | 10.0.10.0/24 | AZ-a | App 서버 |
| Private-b | 10.0.11.0/24 | AZ-b | App 서버 |
| DB-a | 10.0.20.0/24 | AZ-a | RDS Primary |
| DB-b | 10.0.21.0/24 | AZ-b | RDS Standby |

**3. Public Subnet 구성**

- Internet Gateway(IGW)를 연결하여 인터넷 접근을 허용한다
- ALB(Application Load Balancer)를 배치하여 외부 트래픽을 수신한다
- NAT Gateway를 배치하여 Private Subnet의 아웃바운드 인터넷 접근을 제공한다
- Bastion Host를 배치하여 관리자가 SSH로 Private 인스턴스에 접근할 수 있게 한다

**4. Private Subnet 구성**

- App 서버를 배치하며, ALB에서만 트래픽을 수신한다
- 인터넷에서 직접 접근할 수 없어 보안이 강화된다
- NAT Gateway를 통해 소프트웨어 업데이트 등 아웃바운드 접근만 허용한다

**5. DB Subnet 구성**

- RDS를 위한 전용 서브넷 그룹으로 구성한다
- App 서버에서만 접근 가능하도록 설정한다
- 인터넷 접근을 완전히 차단한다

**6. 보안 그룹 설정**

```
ALB SG:
  인바운드: 0.0.0.0/0 → 80, 443

App SG:
  인바운드: ALB SG → 8080 (ALB에서만 접근)

DB SG:
  인바운드: App SG → 3306 (App에서만 접근)

Bastion SG:
  인바운드: 관리자 IP → 22
```

**7. NACL 설정**

DB 서브넷 NACL에서 App 서브넷 CIDR에서 오는 3306 포트만 허용하고, 나머지 인바운드 트래픽은 모두 거부한다. 이중 보안 계층(Security Group + NACL)으로 방어 심도를 확보한다.

**8. 추가 보안 조치**

- VPC Flow Logs를 활성화하여 네트워크 트래픽을 로깅한다
- AWS WAF를 ALB에 연결하여 웹 공격을 차단한다
- VPC Endpoint를 사용하여 S3, DynamoDB 등 AWS 서비스와 프라이빗 통신한다
