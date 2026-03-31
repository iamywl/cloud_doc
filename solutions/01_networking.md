# 01. 네트워킹 (Networking) - 솔루션

> Q1~Q13 문제에 대한 개념 해설과 심화 설명입니다.
> 각 개념은 상호 링크로 연결되어 있으며, 관련 시스템 설계 문서를 참조합니다.

---

## 목차

1. [VPC(Virtual Private Cloud)](#1-vpcvirtual-private-cloud)
2. [서브넷(Subnet) 설계](#2-서브넷subnet-설계)
3. [DNS와 CDN](#3-dns와-cdn)
4. [연결(VPN/Direct Connect)](#4-연결vpndirect-connect)
5. [로드밸런서](#5-로드밸런서)
6. [서비스 메시(Service Mesh)](#6-서비스-메시service-mesh)
7. [Zero Trust 네트워크](#7-zero-trust-네트워크)
8. [트러블슈팅과 고급 주제](#8-트러블슈팅과-고급-주제)

---

## 1. VPC(Virtual Private Cloud)

> **관련 문제:** [Q1](../questions/01_networking.md#q1-vpcvirtual-private-cloud의-개념과-구성-요소를-설명하시오-초급), [Q2](../questions/01_networking.md#q2-security-group과-nacl의-차이를-설명하시오-초급)

### 1.1 VPC 개요

VPC는 AWS 클라우드 내에서 사용자가 정의한 **논리적으로 격리된 가상 네트워크**이다. 온프레미스 데이터센터의 네트워크 인프라를 클라우드에서 소프트웨어적으로 구현한 것이다.

VPC를 생성할 때 가장 먼저 결정하는 것이 **CIDR 블록**이다. 이는 VPC가 사용할 사설 IP 주소 범위를 정의한다.

```
VPC CIDR: 10.0.0.0/16 (65,536 IPs)
├── Public Subnet A:  10.0.1.0/24 (256 IPs) - AZ-a
├── Public Subnet B:  10.0.2.0/24 (256 IPs) - AZ-b
├── Private Subnet A: 10.0.11.0/24           - AZ-a
├── Private Subnet B: 10.0.12.0/24           - AZ-b
├── DB Subnet A:      10.0.21.0/24           - AZ-a
└── DB Subnet B:      10.0.22.0/24           - AZ-b
```

### 1.2 핵심 구성 요소 상세

#### Internet Gateway (IGW)
VPC와 인터넷 간의 관문이다. VPC당 하나만 연결 가능하며, 수평 확장되어 대역폭 병목이 없다. Public Subnet의 Route Table에 `0.0.0.0/0 → IGW`를 설정해야 인터넷 통신이 가능하다.

#### NAT Gateway
Private Subnet의 리소스가 인터넷으로 **아웃바운드** 통신할 수 있게 해주는 관리형 서비스이다. 인터넷에서 Private Subnet으로의 인바운드는 차단된다. Public Subnet에 배치하며, AZ별로 하나씩 구성하는 것이 고가용성 모범 사례이다.

> 참고: NAT Gateway 비용이 부담될 경우 [VPC Endpoint](#vpc-endpoint-활용)를 통해 AWS 서비스 트래픽을 줄일 수 있다.

#### Route Table
서브넷에서 나가는 트래픽의 경로를 결정하는 라우팅 규칙이다. 가장 구체적인(Longest Prefix Match) 규칙이 우선 적용된다.

### 1.3 Security Group vs NACL

이 두 보안 계층은 **방어 심층(Defense in Depth)** 전략의 핵심이다.

**Security Group (SG)**
- 인스턴스(ENI) 레벨에서 동작하는 **가상 방화벽**
- **Stateful**: 인바운드로 허용된 트래픽의 응답은 자동으로 허용
- 허용 규칙만 정의 가능 (명시되지 않은 것은 모두 차단)
- 모든 규칙을 종합 평가하여 판단

**NACL (Network ACL)**
- 서브넷 레벨에서 동작하는 **접근 제어 목록**
- **Stateless**: 인바운드/아웃바운드 규칙을 각각 정의해야 함
- 허용 + 거부 규칙 모두 정의 가능
- 규칙 번호 순서대로 평가 (첫 번째 매칭 규칙 적용)

실무에서는 SG를 주요 방화벽으로 사용하고, NACL은 서브넷 레벨의 추가 방어선(특정 IP 차단 등)으로 활용한다.

> 관련 개념: [Zero Trust 네트워크](#7-zero-trust-네트워크)의 마이크로세그멘테이션에서 SG를 핵심 도구로 활용

---

## 2. 서브넷(Subnet) 설계

> **관련 문제:** [Q3](../questions/01_networking.md#q3-public-subnet과-private-subnet의-차이와-각각에-배치하는-리소스를-설명하시오-초급)

### 2.1 서브넷 유형

| 유형 | 인터넷 접근 | 라우트 핵심 | 배치 리소스 |
|------|-----------|-----------|-----------|
| **Public** | 양방향 | `0.0.0.0/0 → IGW` | ALB, NAT GW, Bastion |
| **Private** | 아웃바운드만 | `0.0.0.0/0 → NAT GW` | App 서버, ECS, Lambda |
| **Isolated** | 없음 | 인터넷 라우트 없음 | RDS, ElastiCache |

### 2.2 3-Tier 아키텍처 설계

클라우드에서 가장 널리 사용되는 네트워크 설계 패턴이다.

```
                    ┌───────────────────┐
                    │     Internet      │
                    └────────┬──────────┘
                             │
                    ┌────────▼──────────┐
                    │       IGW         │
                    └────────┬──────────┘
              ┌──────────────┼──────────────┐
     ┌────────▼────────┐           ┌───────▼─────────┐
     │  Public Subnet  │           │  Public Subnet   │
     │     (AZ-a)      │           │     (AZ-b)       │
     │   ALB, NAT GW   │           │   ALB, NAT GW    │
     └────────┬────────┘           └───────┬──────────┘
     ┌────────▼────────┐           ┌───────▼──────────┐
     │ Private Subnet  │           │ Private Subnet   │
     │     (AZ-a)      │           │     (AZ-b)       │
     │   App Servers   │           │   App Servers    │
     └────────┬────────┘           └───────┬──────────┘
     ┌────────▼────────┐           ┌───────▼──────────┐
     │ Isolated Subnet │           │ Isolated Subnet  │
     │     (AZ-a)      │           │     (AZ-b)       │
     │      RDS        │           │   RDS Standby    │
     └─────────────────┘           └──────────────────┘
```

### 2.3 서브넷 설계 모범 사례

1. **CIDR 여유 확보**: 향후 확장을 고려해 `/16` VPC에 `/24` 서브넷으로 시작
2. **AZ 분산**: 모든 티어를 최소 2개 AZ에 배치
3. **서브넷 넘버링 규칙**: Public(1-9), Private(11-19), DB(21-29) 등 체계적 할당

> 참고: 로드밸런서 설계 상세는 [로드밸런서](#5-로드밸런서) 섹션 및 [시스템 설계: 로드밸런서](../system_design/02_load_balancer.md) 참조

---

## 3. DNS와 CDN

> **관련 문제:** [Q4](../questions/01_networking.md#q4-dns의-동작-원리와-route-53의-라우팅-정책을-설명하시오-초급), [Q5](../questions/01_networking.md#q5-cdn의-동작-원리를-설명하고-cache-invalidation-전략을-서술하시오-중급)

### 3.1 DNS 동작 원리

DNS(Domain Name System)는 도메인 이름을 IP 주소로 변환하는 분산 데이터베이스 시스템이다.

**질의 흐름:**
```
브라우저 캐시 → OS 캐시(hosts) → Recursive Resolver
    → Root NS (.com 안내)
    → TLD NS (example.com 안내)
    → Authoritative NS (최종 IP 응답)
```

각 단계에서 TTL(Time to Live)에 따라 캐싱이 발생하며, 이는 DNS 변경 시 전파 지연의 원인이 된다.

### 3.2 Route 53 라우팅 정책

| 정책 | 동작 방식 | 핵심 사용 사례 |
|------|----------|--------------|
| **단순(Simple)** | 단일 값 반환 | 단일 리소스 |
| **가중치(Weighted)** | 비율 기반 분산 | 카나리 배포 (90:10) |
| **지연시간(Latency)** | 최저 레이턴시 리전 | 글로벌 서비스 최적화 |
| **장애조치(Failover)** | Active-Standby | DR(재해복구) |
| **지리위치(Geolocation)** | 사용자 위치 기반 | 지역별 콘텐츠/규정 준수 |
| **다중값응답(Multivalue)** | 헬스체크 + 다중 IP | 간이 로드밸런싱 |

> 글로벌 트래픽 관리에 대해서는 [GSLB](#53-gslbglobal-server-load-balancing) 참조
> 시스템 설계 관점: [08_networking](../system_design/08_networking.md)

### 3.3 CDN(Content Delivery Network)

CDN은 전 세계에 분산된 **Edge Location**에 콘텐츠를 캐싱하여 사용자에게 가장 가까운 위치에서 콘텐츠를 제공하는 기술이다.

**동작 흐름:**
1. 사용자 요청 → DNS가 가장 가까운 Edge Location으로 라우팅 (Anycast)
2. **Cache Hit**: Edge에 캐시 존재 시 즉시 응답 (수 ms)
3. **Cache Miss**: Origin 서버에서 콘텐츠 가져온 후 Edge에 캐싱

### 3.4 Cache Invalidation 전략

캐시 무효화는 CDN 운영의 핵심 과제이다.

| 전략 | 구현 방법 | 적합한 상황 |
|------|----------|-----------|
| **TTL 기반** | `Cache-Control: max-age=86400` | 변경이 드문 콘텐츠 |
| **Path 무효화** | CloudFront Invalidation API | 긴급 콘텐츠 업데이트 |
| **Cache Busting** | 파일명에 해시 포함 (`app.3f2a1b.js`) | 정적 자산 배포 파이프라인 |
| **Surrogate Key** | 태그 기반 선택적 무효화 | 세밀한 캐시 제어 (Fastly, Varnish) |

실무에서는 **정적 자산은 Cache Busting**, **API 응답은 TTL 기반**, **긴급 수정은 Path 무효화**를 조합한다.

---

## 4. 연결(VPN/Direct Connect)

> **관련 문제:** [Q6](../questions/01_networking.md#q6-vpn과-direct-connect전용선를-비교하고-각각의-적합한-사용-상황을-설명하시오-중급), [Q7](../questions/01_networking.md#q7-transit-gateway의-역할과-도입이-필요한-상황을-설명하시오-중급)

### 4.1 VPN vs Direct Connect

온프레미스와 클라우드를 연결하는 두 가지 주요 방법이다.

**Site-to-Site VPN**
- 인터넷을 통한 **IPsec 암호화 터널**
- 수 분 내 구축 가능, 비용이 저렴
- 인터넷 상태에 따라 대역폭과 지연시간이 변동
- 이중화: 2개 터널 자동 생성 (Active-Standby)

**Direct Connect (전용선)**
- AWS와 고객 데이터센터 간 **물리적 전용 회선**
- 1Gbps / 10Gbps / 100Gbps 대역폭 보장
- 안정적이고 낮은 지연시간, 대용량 데이터 전송에 적합
- 구축 기간: 수 주~수 개월, 비용이 높음

**하이브리드 구성 모범 사례:**
- Primary: Direct Connect
- Backup: Site-to-Site VPN
- BGP를 통한 자동 장애 조치

### 4.2 Transit Gateway (TGW)

#### VPC Peering의 한계
VPC Peering은 1:1 연결이며 **전이적 라우팅이 불가**하다. N개의 VPC를 풀 메시로 연결하려면 N(N-1)/2 개의 Peering이 필요하다.

```
VPC Peering (풀 메시)          Transit Gateway (허브-스포크)

 A ── B                        A ─┐
 │ ╲╱ │                        B ─┤
 │ ╱╲ │                        C ─┼── TGW ── On-Premise
 C ── D                        D ─┤
                               E ─┘
 → 6개 연결 필요               → 5개 연결로 충분
```

#### TGW 핵심 기능
- **허브-스포크 토폴로지**: 중앙 라우팅 허브 역할
- **라우트 테이블**: 세밀한 네트워크 세그먼테이션
- **멀티캐스트 지원**: VPC 간 멀티캐스트 통신
- **통합 연결**: VPC, VPN, Direct Connect를 하나의 게이트웨이에서 관리

> TGW의 라우팅 설계는 [시스템 설계: 네트워킹](../system_design/08_networking.md) 참조

---

## 5. 로드밸런서

> **관련 문제:** [Q8](../questions/01_networking.md#q8-l4-로드밸런서와-l7-로드밸런서의-차이를-기술적으로-깊이-설명하시오-중급), [Q9](../questions/01_networking.md#q9-gslbglobal-server-load-balancing의-동작-원리와-구현-방법을-설명하시오-중급)
> **시스템 설계:** [02_load_balancer](../system_design/02_load_balancer.md)

### 5.1 L4 로드밸런서 (NLB)

OSI 4계층(Transport Layer)에서 동작하며, **TCP/UDP 패킷의 IP와 Port**만 보고 라우팅한다.

**특징:**
- 패킷 단위 처리로 **초고속 성능** (수백만 RPS)
- 클라이언트 IP 보존 (DSR - Direct Server Return 가능)
- Elastic IP 할당 가능 (고정 IP 필요 시)
- TLS Passthrough 지원 (백엔드에서 TLS 처리)

**사용 사례:** 게임 서버, IoT, gRPC, TCP 기반 프로토콜

### 5.2 L7 로드밸런서 (ALB)

OSI 7계층(Application Layer)에서 동작하며, **HTTP/HTTPS 요청의 내용을 분석**하여 라우팅한다.

**특징:**
- **Reverse Proxy** 방식으로 연결을 종단(Terminate)
- URL Path, Host Header, HTTP Header, Query String 기반 라우팅
- SSL Termination 수행 (백엔드는 HTTP로 통신)
- WebSocket, HTTP/2, gRPC 지원
- 고급 기능: Sticky Session, 가중치 기반 Target Group

**사용 사례:** REST API, 마이크로서비스, A/B 테스트, 멀티 도메인 서비스

### 5.3 GSLB(Global Server Load Balancing)

DNS 기반으로 전 세계에 분산된 서버/리전으로 트래픽을 지능적으로 분산하는 기술이다.

**동작 원리:**
1. 클라이언트가 DNS 질의
2. GSLB가 **헬스체크 상태 + 지리적 위치 + 레이턴시**를 종합 판단
3. 최적의 리전 IP를 DNS 응답으로 반환

**구현 서비스:**
- AWS Route 53 (지연시간/지리위치/장애조치 라우팅)
- CloudFlare (Anycast 기반 글로벌 로드밸런싱)
- Google Cloud Load Balancing (Anycast + 프리미엄 티어)

> DNS 라우팅 정책 상세는 [DNS와 CDN](#32-route-53-라우팅-정책) 참조

---

## 6. 서비스 메시(Service Mesh)

> **관련 문제:** [Q10](../questions/01_networking.md#q10-service-meshistio의-아키텍처와-도입-필요성을-설명하시오-고급)

### 6.1 Service Mesh 개요

마이크로서비스 아키텍처에서 서비스 간 통신(East-West Traffic)을 인프라 레벨에서 관리하는 전용 네트워크 계층이다. 애플리케이션 코드를 수정하지 않고 **트래픽 관리, 보안, 관측성**을 제공한다.

### 6.2 Istio 아키텍처

**Control Plane - Istiod:**
- **Pilot**: 서비스 디스커버리, 트래픽 규칙을 Envoy에 배포
- **Citadel**: 인증서 발급/관리, mTLS 자동 설정
- **Galley**: 설정 검증 및 배포

**Data Plane - Envoy Sidecar:**
- 모든 Pod에 사이드카로 주입되는 L7 프록시
- 서비스 간 모든 트래픽을 중간에서 가로채어 처리
- xDS API를 통해 Control Plane으로부터 설정을 동적으로 수신

### 6.3 핵심 기능

| 기능 | 설명 | 효과 |
|------|------|------|
| **mTLS** | 서비스 간 상호 TLS 인증 + 암호화 | [Zero Trust](#7-zero-trust-네트워크) 구현 |
| **트래픽 관리** | 카나리 배포, A/B 테스트, 서킷 브레이커 | 안전한 배포, 장애 격리 |
| **Observability** | 분산 트레이싱, 메트릭, 액세스 로그 | 마이크로서비스 디버깅 |
| **Rate Limiting** | 서비스별 요청 제한 | 과부하 보호 |

### 6.4 도입 판단 기준

**도입 권장:**
- 마이크로서비스 10개 이상
- 서비스 간 인증/암호화 필수 (금융, 의료)
- 트래픽 제어(카나리, 장애 주입)가 빈번

**도입 비권장:**
- 모놀리식 또는 소수의 서비스
- 팀의 Kubernetes 운영 역량이 부족
- 오버헤드(레이턴시 +2~3ms, 리소스 +15~20%)가 부담

> 관련: [로드밸런서](#5-로드밸런서)와 Service Mesh의 역할 차이 이해 필요
> 시스템 설계 관점: [08_networking](../system_design/08_networking.md)

---

## 7. Zero Trust 네트워크

> **관련 문제:** [Q11](../questions/01_networking.md#q11-zero-trust-네트워크-아키텍처를-설명하고-클라우드에서-구현하는-방안을-서술하시오-고급)

### 7.1 핵심 원칙

> **"Never Trust, Always Verify"** - 아무것도 신뢰하지 않고 항상 검증한다.

전통적 경계 보안(Castle-and-Moat) 모델은 내부 네트워크를 신뢰하고 외부만 차단했다. Zero Trust는 **내부/외부를 구분하지 않고** 모든 요청을 검증한다.

**3대 원칙:**
1. **명시적 검증 (Verify Explicitly)**: 모든 요청에 인증/인가
2. **최소 권한 (Least Privilege)**: 필요한 최소한의 접근만 허용
3. **침해 가정 (Assume Breach)**: 이미 침해되었다고 가정하고 설계

### 7.2 클라우드 구현 전략

| 영역 | 구현 도구/방법 | 설명 |
|------|-------------|------|
| **ID 관리** | IAM, AWS SSO, MFA | 최소 권한, 임시 자격 증명(STS) |
| **네트워크** | [SG 마이크로세그멘테이션](#13-security-group-vs-nacl), Private Link | 서비스별 SG 분리, VPC Endpoint |
| **디바이스** | BeyondCorp, AWS Verified Access | 디바이스 상태 기반 접근 제어 |
| **데이터** | KMS, TLS, [mTLS(Service Mesh)](#63-핵심-기능) | 전송 중 + 저장 시 암호화 |
| **모니터링** | CloudTrail, GuardDuty, VPC Flow Logs | 지속적 위협 탐지 |

### 7.3 Google BeyondCorp 모델

VPN 없이 인터넷에서 직접 내부 애플리케이션에 접근하는 모델이다.

```
[사용자] → [Identity-Aware Proxy] → [내부 애플리케이션]
              │
         사용자 ID 확인
         디바이스 상태 확인
         컨텍스트(위치,시간) 확인
         접근 정책 평가
```

AWS에서는 **AWS Verified Access**가 유사한 기능을 제공한다.

---

## 8. 트러블슈팅과 고급 주제

> **관련 문제:** [Q12](../questions/01_networking.md#q12-ipv4-고갈-문제와-클라우드에서의-대응-전략을-설명하시오-고급), [Q13](../questions/01_networking.md#q13-네트워크-트러블슈팅-특정-ec2에서-외부-api-호출이-실패할-때-점검-순서를-설명하시오-고급)

### 8.1 EC2 외부 통신 실패 트러블슈팅

체계적 점검 순서는 **안쪽에서 바깥쪽으로** 진행한다.

```
Step 1: Security Group 아웃바운드 규칙 확인
  └→ 443 포트 허용 여부

Step 2: NACL 아웃바운드 + 인바운드 Ephemeral Port 확인
  └→ Stateless이므로 양방향 규칙 필요

Step 3: Route Table 확인
  └→ 0.0.0.0/0 → NAT GW 라우트 존재 여부

Step 4: NAT Gateway 상태 확인
  └→ Public Subnet 배치, EIP 연결, 상태 Active

Step 5: DNS 해석 확인
  └→ VPC DNS 설정 (enableDnsSupport, enableDnsHostnames)

Step 6: VPC Endpoint 확인
  └→ S3/DynamoDB Gateway Endpoint, Interface Endpoint

Step 7: VPC Flow Logs 분석
  └→ REJECT 레코드로 차단 지점 특정

Step 8: 애플리케이션 레벨
  └→ TLS 버전, 타임아웃 설정, 프록시 환경변수
```

> [SG와 NACL 개념](#13-security-group-vs-nacl) 숙지 필수

### 8.2 IPv4 고갈 대응 전략

IPv4 주소 공간(약 43억 개)은 이미 고갈되었으며, 클라우드에서는 VPC 확장에 따라 IP 소모가 가속된다.

#### 대응 전략 로드맵

```
[단기] NAT Gateway + Private Subnet → Public IP 사용 최소화
  ↓
[단기] VPC Endpoint / Private Link → AWS 서비스 트래픽을 VPC 내부로
  ↓
[중기] IPv6 듀얼 스택 도입 → IPv4 + IPv6 동시 운용
  ↓
[중기] Shared VPC / IPAM → 중앙 집중 IP 관리
  ↓
[장기] IPv6-only 전환 → DNS64 + NAT64로 호환성 확보
```

#### VPC Endpoint 활용

VPC Endpoint를 사용하면 인터넷(Public IP)을 거치지 않고 AWS 서비스에 접근할 수 있다.

| 유형 | 지원 서비스 | 비용 |
|------|-----------|------|
| **Gateway Endpoint** | S3, DynamoDB | 무료 |
| **Interface Endpoint** | 대부분의 AWS 서비스 | 시간당 + 데이터 처리 비용 |

NAT Gateway 비용 절감과 보안 강화를 동시에 달성할 수 있다.

> 네트워크 설계의 전체적인 시스템 설계 관점은 [08_networking](../system_design/08_networking.md) 참조
> 로드밸런서 심화는 [02_load_balancer](../system_design/02_load_balancer.md) 참조
