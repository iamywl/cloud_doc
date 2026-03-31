# 01. 네트워킹 (Networking) - 문제

> 클라우드 네트워킹 핵심 개념을 점검하는 Q1~Q13 문제입니다.
> 각 문제의 답안을 토글로 확인할 수 있습니다.

---

## Q1. VPC(Virtual Private Cloud)의 개념과 구성 요소를 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### VPC란?
AWS 클라우드 내에서 논리적으로 격리된 가상 네트워크 공간이다. 온프레미스 데이터센터의 네트워크를 클라우드에서 구현한 것과 동일한 개념이다.

### 핵심 구성 요소

| 구성 요소 | 설명 |
|-----------|------|
| **CIDR 블록** | VPC의 IP 주소 범위 (예: `10.0.0.0/16` → 65,536개 IP) |
| **Subnet** | VPC 내부를 AZ 단위로 분할한 네트워크 세그먼트 |
| **Internet Gateway (IGW)** | VPC와 인터넷 간의 통신 게이트웨이 |
| **NAT Gateway** | Private Subnet의 아웃바운드 인터넷 접근을 중계 |
| **Route Table** | 서브넷별 트래픽 경로를 결정하는 라우팅 규칙 |
| **Security Group (SG)** | 인스턴스 레벨의 가상 방화벽 (Stateful) |
| **NACL** | 서브넷 레벨의 접근 제어 목록 (Stateless) |

**관련 풀이:** [01_networking 솔루션 - VPC 개념](../solutions/01_networking.md#1-vpcvirtual-private-cloud)

</details>

---

## Q2. Security Group과 NACL의 차이를 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### 비교표

| 구분 | Security Group | NACL |
|------|---------------|------|
| **적용 레벨** | 인스턴스(ENI) 레벨 | 서브넷 레벨 |
| **상태 추적** | **Stateful** - 응답 트래픽 자동 허용 | **Stateless** - 인바운드/아웃바운드 각각 규칙 필요 |
| **규칙 유형** | 허용(Allow) 규칙만 | 허용(Allow) + 거부(Deny) 규칙 |
| **규칙 평가** | 모든 규칙을 종합 평가 | 규칙 번호 순서대로 평가 (첫 매칭 적용) |
| **기본 동작** | 모든 아웃바운드 허용, 인바운드 차단 | 모든 트래픽 허용 (기본 NACL) |

### 실무 적용
- SG는 **화이트리스트** 방식으로 허용할 트래픽만 명시
- NACL은 특정 IP 대역을 **블랙리스트**로 차단할 때 유용

**관련 풀이:** [01_networking 솔루션 - VPC 개념](../solutions/01_networking.md#1-vpcvirtual-private-cloud)

</details>

---

## Q3. Public Subnet과 Private Subnet의 차이와 각각에 배치하는 리소스를 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### 서브넷 유형별 비교

| 유형 | 인터넷 접근 | 라우트 설정 | 배치 리소스 |
|------|-----------|-----------|-----------|
| **Public Subnet** | 양방향 (인바운드+아웃바운드) | `0.0.0.0/0 → IGW` | ALB, NAT Gateway, Bastion Host |
| **Private Subnet** | 아웃바운드만 (NAT GW 경유) | `0.0.0.0/0 → NAT GW` | Application 서버, ECS Task, Lambda |
| **Isolated Subnet** | 없음 | 인터넷 라우트 없음 | RDS, ElastiCache 등 DB 전용 |

### 3-Tier 아키텍처 예시
```
[Internet] → IGW → Public Subnet (ALB)
                      ↓
                  Private Subnet (App Server)
                      ↓
                  Isolated Subnet (RDS)
```

**관련 풀이:** [01_networking 솔루션 - 서브넷 설계](../solutions/01_networking.md#2-서브넷subnet-설계)

</details>

---

## Q4. DNS의 동작 원리와 Route 53의 라우팅 정책을 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### DNS 질의 흐름
1. **브라우저 캐시** 확인
2. **OS 캐시** (hosts 파일 포함) 확인
3. **Recursive Resolver** (ISP DNS 서버)에 질의
4. **Root Name Server** → `.com` TLD 서버 안내
5. **TLD Name Server** → `example.com` Authoritative 서버 안내
6. **Authoritative Name Server** → 최종 IP 주소 응답

### Route 53 라우팅 정책

| 정책 | 설명 | 사용 사례 |
|------|------|----------|
| **단순 라우팅** | 단일 리소스로 트래픽 전달 | 단일 서버 운영 |
| **가중치 기반** | 비율에 따라 트래픽 분산 | 카나리 배포 |
| **지연 시간 기반** | 가장 낮은 레이턴시 리전으로 라우팅 | 글로벌 서비스 |
| **장애 조치** | Active-Standby 기반 페일오버 | DR 구성 |
| **지리 위치 기반** | 사용자 위치 기반 라우팅 | 지역별 콘텐츠 제공 |
| **다중값 응답** | 여러 IP를 반환 + 헬스체크 | 간단한 로드밸런싱 |

**관련 풀이:** [01_networking 솔루션 - DNS/CDN](../solutions/01_networking.md#3-dns와-cdn)

</details>

---

## Q5. CDN의 동작 원리를 설명하고, Cache Invalidation 전략을 서술하시오. `중급`

<details>
<summary>답안 보기</summary>

### CDN 동작 원리
1. 사용자가 콘텐츠 요청
2. 가장 가까운 **Edge Location**으로 라우팅 (Anycast)
3. **Cache Hit**: Edge에 캐시 존재 → 즉시 응답
4. **Cache Miss**: Origin 서버에서 콘텐츠를 가져와 Edge에 캐싱 후 응답

### Cache Invalidation 전략

| 전략 | 방법 | 장단점 |
|------|------|--------|
| **TTL 기반** | `Cache-Control: max-age=86400` | 간단하지만 즉시 반영 불가 |
| **Path 무효화** | `POST /invalidation {/images/*}` | 즉시 반영, API 호출 비용 발생 |
| **Cache Busting** | 파일명에 해시 포함 `app.3f2a1b.js` | 가장 효과적, 빌드 파이프라인 필요 |
| **Surrogate Key** | 태그 기반 선택적 무효화 | 세밀한 제어, CDN 지원 필요 (Fastly 등) |

**관련 풀이:** [01_networking 솔루션 - DNS/CDN](../solutions/01_networking.md#3-dns와-cdn)

</details>

---

## Q6. VPN과 Direct Connect(전용선)를 비교하고, 각각의 적합한 사용 상황을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### 비교표

| 구분 | VPN (Site-to-Site) | Direct Connect (전용선) |
|------|-------------------|----------------------|
| **연결 방식** | 인터넷을 통한 IPsec 암호화 터널 | 물리적 전용 회선 |
| **구축 기간** | 수 분~수 시간 | 수 주~수 개월 |
| **대역폭** | 인터넷 상태에 따라 변동 | 1Gbps / 10Gbps 보장 |
| **비용** | 저렴 (인터넷 비용만) | 고가 (포트비 + 회선비) |
| **지연시간** | 상대적으로 높음 | 안정적이고 낮음 |
| **암호화** | 기본 암호화 (IPsec) | 별도 설정 필요 (MACsec 또는 VPN over DX) |

### 사용 상황
- **VPN**: 빠른 구축이 필요하거나, 트래픽이 적고, 백업 연결로 사용할 때
- **Direct Connect**: 대용량 데이터 전송, 일관된 네트워크 성능이 필요한 프로덕션 환경
- **하이브리드**: DX를 Primary, VPN을 Backup으로 구성

**관련 풀이:** [01_networking 솔루션 - 연결(VPN/Direct Connect)](../solutions/01_networking.md#4-연결vpndirect-connect)

</details>

---

## Q7. Transit Gateway의 역할과 도입이 필요한 상황을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### Transit Gateway란?
여러 VPC와 온프레미스 네트워크를 **허브-스포크(Hub-Spoke)** 토폴로지로 연결하는 중앙 라우팅 허브이다.

### VPC Peering의 한계
- N개의 VPC를 풀 메시로 연결하면 **N(N-1)/2** 개의 Peering 필요
- 예: VPC 10개 → 45개 Peering, VPC 20개 → 190개 Peering
- **전이적 라우팅(Transitive Routing) 불가**: A↔B, B↔C가 연결되어도 A↔C 불가

### Transit Gateway 도입 효과
- VPC 수에 관계없이 **TGW 1개에 연결만 하면 됨**
- 라우트 테이블로 세밀한 네트워크 세그먼테이션 가능
- VPN/Direct Connect도 TGW에 연결하여 통합 관리

### 도입이 필요한 상황
1. VPC가 3개 이상으로 증가할 때
2. 온프레미스와 다수의 VPC 연결이 필요할 때
3. 중앙 집중형 보안 검사(Inspection VPC)를 도입할 때

**관련 풀이:** [01_networking 솔루션 - 연결(VPN/Direct Connect)](../solutions/01_networking.md#4-연결vpndirect-connect)

</details>

---

## Q8. L4 로드밸런서와 L7 로드밸런서의 차이를 기술적으로 깊이 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### 비교표

| 구분 | L4 로드밸런서 (NLB) | L7 로드밸런서 (ALB) |
|------|-------------------|-------------------|
| **OSI 계층** | Transport Layer (TCP/UDP) | Application Layer (HTTP/HTTPS) |
| **처리 단위** | 패킷 단위 (IP + Port) | 요청 단위 (URL, Header, Cookie) |
| **성능** | 초고속, 수백만 RPS | 상대적으로 낮음 |
| **동작 방식** | DSR(Direct Server Return) 가능 | **Reverse Proxy** (연결 종단) |
| **SSL 종료** | TLS Passthrough 가능 | ALB에서 SSL Termination |
| **라우팅** | IP + Port 기반 | Path, Host, Header, Query 기반 |
| **고정 IP** | Elastic IP 할당 가능 | 불가 (DNS 이름만 제공) |

### 사용 사례
- **NLB**: 게임 서버, IoT, gRPC, 극한의 성능이 필요한 경우
- **ALB**: REST API, 마이크로서비스, WebSocket, A/B 테스트

**관련 풀이:** [01_networking 솔루션 - 로드밸런서](../solutions/01_networking.md#5-로드밸런서)
**관련 시스템 설계:** [02_load_balancer](../system_design/02_load_balancer.md)

</details>

---

## Q9. GSLB(Global Server Load Balancing)의 동작 원리와 구현 방법을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### GSLB란?
DNS 기반으로 전 세계에 분산된 서버/리전으로 트래픽을 지능적으로 분산하는 글로벌 로드밸런싱 기술이다.

### 동작 원리
1. 클라이언트가 DNS 질의
2. GSLB가 헬스체크 상태, 지리적 위치, 레이턴시 등을 종합 판단
3. 최적의 리전 IP를 DNS 응답으로 반환
4. 클라이언트가 해당 리전에 직접 접속

### 구현 방법

| 방법 | 서비스 예시 | 특징 |
|------|-----------|------|
| **DNS 기반** | Route 53, CloudFlare DNS | 가장 보편적, TTL에 의존 |
| **Anycast** | CloudFlare, Google Cloud LB | IP 하나로 전 세계 라우팅 |
| **Traffic Manager** | Azure Traffic Manager | DNS + 성능 모니터링 |

### 라우팅 판단 기준
- 서버 헬스체크 결과
- 클라이언트 지리 위치 (GeoIP)
- 각 리전의 응답 레이턴시
- 가중치(Weight) 설정

**관련 풀이:** [01_networking 솔루션 - 로드밸런서](../solutions/01_networking.md#5-로드밸런서)
**관련 시스템 설계:** [08_networking](../system_design/08_networking.md)

</details>

---

## Q10. Service Mesh(Istio)의 아키텍처와 도입 필요성을 설명하시오. `고급`

<details>
<summary>답안 보기</summary>

### Service Mesh란?
마이크로서비스 간 통신을 인프라 레벨에서 관리하는 전용 네트워크 계층이다. 애플리케이션 코드 수정 없이 트래픽 관리, 보안, 관측성을 제공한다.

### Istio 아키텍처

```
┌─────────────────────────────────────────┐
│              Control Plane              │
│  ┌─────────────────────────────────┐    │
│  │           Istiod                │    │
│  │  (Pilot + Citadel + Galley)    │    │
│  └─────────────────────────────────┘    │
└─────────────────────────────────────────┘
           ↕ xDS API (설정 배포)
┌─────────────────────────────────────────┐
│              Data Plane                 │
│  ┌──────────┐      ┌──────────┐        │
│  │ Service A│      │ Service B│        │
│  │ ┌──────┐ │      │ ┌──────┐ │        │
│  │ │Envoy │ │ ←──→ │ │Envoy │ │        │
│  │ │Sidecar│ │      │ │Sidecar│ │        │
│  │ └──────┘ │      │ └──────┘ │        │
│  └──────────┘      └──────────┘        │
└─────────────────────────────────────────┘
```

### 핵심 기능
- **mTLS (상호 TLS)**: 서비스 간 통신 자동 암호화 + 인증
- **트래픽 관리**: 카나리 배포, A/B 테스트, 서킷 브레이커, 재시도
- **Observability**: 분산 트레이싱, 메트릭, 액세스 로그 자동 수집

### 도입이 필요한 시점
- 마이크로서비스가 10개 이상으로 증가
- 서비스 간 인증/암호화가 필수적인 환경
- 트래픽 제어(카나리, 장애 주입 등)가 빈번한 경우

**관련 풀이:** [01_networking 솔루션 - 서비스 메시](../solutions/01_networking.md#6-서비스-메시service-mesh)

</details>

---

## Q11. Zero Trust 네트워크 아키텍처를 설명하고, 클라우드에서 구현하는 방안을 서술하시오. `고급`

<details>
<summary>답안 보기</summary>

### Zero Trust 원칙
> **"아무것도 신뢰하지 않고, 항상 검증한다 (Never Trust, Always Verify)"**

전통적 경계 보안 모델(Castle-and-Moat)과 달리, 네트워크 내부/외부를 구분하지 않고 모든 요청을 검증한다.

### 핵심 원칙
1. **명시적 검증**: 모든 요청에 대해 인증/인가 수행
2. **최소 권한**: 필요한 최소한의 접근만 허용
3. **침해 가정**: 이미 침해되었다고 가정하고 설계

### 클라우드 구현 방안

| 영역 | 구현 방법 |
|------|----------|
| **ID/접근 관리** | IAM 최소 권한, MFA 강제, 임시 자격 증명 (STS) |
| **네트워크 세그먼테이션** | 마이크로세그멘테이션 (SG per 서비스), Private Link |
| **디바이스 신뢰** | BeyondCorp 모델 - 디바이스 상태 기반 접근 |
| **데이터 보호** | 전송 중 암호화 (TLS), 저장 시 암호화 (KMS) |
| **지속적 모니터링** | VPC Flow Logs, CloudTrail, GuardDuty |

### Google BeyondCorp 모델
- VPN 없이 인터넷에서 직접 내부 애플리케이션 접근
- 사용자 ID + 디바이스 상태 + 컨텍스트를 종합 판단
- Identity-Aware Proxy (IAP)로 구현

**관련 풀이:** [01_networking 솔루션 - Zero Trust](../solutions/01_networking.md#7-zero-trust-네트워크)

</details>

---

## Q12. IPv4 고갈 문제와 클라우드에서의 대응 전략을 설명하시오. `고급`

<details>
<summary>답안 보기</summary>

### IPv4 고갈 현황
- IPv4 주소 공간: 약 43억 개 (2^32)
- IANA 할당 완료(2011), 각 RIR 순차 고갈
- 클라우드에서는 VPC당 IP 소모가 빠르게 증가

### 클라우드 대응 전략

| 전략 | 설명 |
|------|------|
| **NAT Gateway** | Private IP 사용 + NAT로 아웃바운드만 허용 |
| **Private Link / VPC Endpoint** | 인터넷(Public IP) 없이 AWS 서비스 접근 |
| **IPv6 듀얼 스택** | IPv4 + IPv6 동시 운용, 점진적 IPv6 전환 |
| **Shared VPC** | 여러 계정이 하나의 VPC를 공유하여 IP 절약 |
| **IPAM (IP Address Management)** | 중앙에서 IP 대역 계획/할당 관리 (AWS VPC IPAM) |

### IPv6 전환 시 고려사항
- 듀얼 스택으로 시작 → IPv6-only로 점진적 전환
- Egress-only IGW로 IPv6 아웃바운드만 허용
- DNS64 + NAT64로 IPv4 전용 서비스와의 호환성 확보

**관련 풀이:** [01_networking 솔루션 - 트러블슈팅/고급 주제](../solutions/01_networking.md#8-트러블슈팅과-고급-주제)

</details>

---

## Q13. 네트워크 트러블슈팅: 특정 EC2에서 외부 API 호출이 실패할 때 점검 순서를 설명하시오. `고급`

<details>
<summary>답안 보기</summary>

### 체계적 점검 순서 (안쪽 → 바깥쪽)

```
[EC2 인스턴스]
  1. Security Group (아웃바운드 규칙)
     ↓
  2. NACL (서브넷의 아웃바운드 + 인바운드 Ephemeral 포트)
     ↓
  3. Route Table (0.0.0.0/0 → NAT GW 라우트 존재 여부)
     ↓
  4. NAT Gateway (상태, 서브넷, EIP 확인)
     ↓
  5. DNS 확인 (nslookup/dig으로 이름 해석 가능 여부)
     ↓
  6. VPC Endpoint (S3/DynamoDB 등 게이트웨이 엔드포인트 확인)
     ↓
  7. VPC Flow Logs (REJECT 로그 분석)
     ↓
  8. 애플리케이션 레벨 (TLS 버전, 타임아웃, 프록시 설정)
```

### 주요 점검 명령어
```bash
# DNS 확인
nslookup api.example.com
dig api.example.com

# 연결성 확인
telnet api.example.com 443
curl -v https://api.example.com

# 라우팅 확인
ip route show
traceroute api.example.com

# 리슨 포트 확인
ss -tlnp
```

### 흔한 원인 Top 3
1. SG 아웃바운드에서 443 포트 미허용
2. Private Subnet인데 NAT GW 라우트 누락
3. NACL에서 Ephemeral Port(1024-65535) 인바운드 미허용

**관련 풀이:** [01_networking 솔루션 - 트러블슈팅](../solutions/01_networking.md#8-트러블슈팅과-고급-주제)
**관련 시스템 설계:** [08_networking](../system_design/08_networking.md)

</details>
