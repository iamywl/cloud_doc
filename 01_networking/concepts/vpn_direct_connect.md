# VPN, Direct Connect, 연결 서비스

## 1. 등장 배경: 왜 온프레미스와 클라우드를 연결해야 하는가?

기업이 클라우드를 도입할 때, 모든 시스템을 한 번에 클라우드로 이전하는 경우는 드물다. 대부분은 **하이브리드 환경** — 온프레미스 데이터센터에서 기존 시스템(ERP, DB 등)을 운영하면서, 신규 서비스만 클라우드에 배포하는 방식 — 으로 시작한다.

이때 온프레미스의 서버가 AWS VPC의 서버와 통신해야 하는데, 공용 인터넷을 통해 통신하면 다음 문제가 있다:

1. **보안 위험**: 데이터가 공용 인터넷을 평문으로 통과하면 도청/변조 위험이 있다.
2. **성능 불안정**: 인터넷 경로는 ISP 간 혼잡, 라우팅 변경 등으로 지연시간이 변동한다.
3. **대역폭 한계**: 대량 데이터 전송 시 인터넷 대역폭이 병목이 된다.
4. **규정 준수 불가**: 금융, 의료 등의 규정은 민감 데이터의 공용 인터넷 전송을 금지하는 경우가 많다.

AWS는 이 문제를 해결하기 위해 두 가지 연결 방식을 제공한다:
- **Site-to-Site VPN**: 인터넷 위에 암호화 터널을 만드는 방식 (빠른 구축, 저비용)
- **Direct Connect**: 물리적 전용 회선으로 연결하는 방식 (안정적 대역폭, 낮은 지연)

---

## 2. Site-to-Site VPN

### VPN이란?

**VPN(Virtual Private Network)**은 공용 네트워크(인터넷) 위에 **암호화된 터널**을 만들어, 마치 전용 회선처럼 안전하게 통신하는 기술이다. AWS Site-to-Site VPN은 **IPsec**(Internet Protocol Security) 프로토콜을 사용하여 패킷을 암호화한다.

**IPsec**이란? IP 패킷을 암호화하고 인증하는 프로토콜 묶음이다. 두 지점 간에 SA(Security Association)를 설정하여 암호화 키를 교환하고, 이후 모든 패킷을 AES-256 등으로 암호화한다.

### 구성 요소

```
[온프레미스 DC]                    [AWS]
┌──────────────┐              ┌───────────────┐
│ Customer GW  │──IPsec──────→│ Virtual Private│
│ (물리/소프트웨어│  터널 2개    │ Gateway (VGW) │
│  VPN 장비)   │ (이중화)     │ 또는 TGW      │
└──────────────┘              └───────────────┘

구성 요소 설명:
  Customer Gateway (CGW): 고객 데이터센터에 있는 VPN 장비. 물리 장비(Cisco, Juniper 등)
                          또는 소프트웨어(strongSwan, pfSense 등)를 사용한다.
  Virtual Private Gateway (VGW): AWS 측 VPN 엔드포인트. 특정 VPC에 연결된다.
  Transit Gateway (TGW): VGW 대신 사용 가능. 여러 VPC에 동시 연결할 때 유리하다.

터널 이중화:
  터널 1: AZ-a의 VPN Endpoint
  터널 2: AZ-b의 VPN Endpoint
  → AWS는 항상 2개 터널을 생성한다. 하나의 터널에 장애가 발생하면
    BGP(아래 설명)가 이를 감지하여 나머지 터널로 자동 전환한다.
```

**BGP(Border Gateway Protocol)**란? 인터넷에서 네트워크 간 경로 정보를 교환하는 프로토콜이다. "목적지 네트워크에 도달하려면 어떤 경로를 거쳐야 하는가"를 AS(Autonomous System, 독립 네트워크 단위) 간에 주고받는다. VPN/DX에서 BGP를 사용하면, 경로 장애 시 자동으로 대체 경로를 선택할 수 있다.

**AS(Autonomous System)**란? 하나의 기관이 관리하는 IP 네트워크의 집합이다. 각 AS는 고유한 번호(ASN)를 가진다. 예를 들어 고객 DC는 ASN 65001, AWS는 ASN 64512를 사용할 수 있다. BGP는 이 ASN을 기반으로 경로를 교환한다.

### VPN 옵션

| 항목 | 설명 |
|------|------|
| **라우팅** | 정적(Static): 수동으로 경로 설정 / 동적(BGP): 자동 경로 교환. 이중화 자동 전환에는 BGP 필수 |
| **암호화** | AES-256(암호화), SHA-256(무결성 검증), DH Group 14+(키 교환) |
| **대역폭** | 터널당 최대 1.25 Gbps — 이는 AWS의 하드 리밋으로 늘릴 수 없음 ([AWS VPN 문서](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-limits.html)) |
| **Accelerated VPN** | AWS Global Accelerator와 연동하여, VPN 트래픽이 가장 가까운 AWS Edge에서 AWS 백본 네트워크로 진입. 인터넷 구간을 최소화하여 지연시간 감소 |
| **VPN CloudHub** | 다중 온프레미스 사이트를 VPN으로 허브(VGW) 연결하여, 사이트 간 통신도 VPN을 경유 |

---

## 3. Direct Connect (전용선)

### 왜 VPN으로 부족한가?

VPN은 빠르게 구축할 수 있지만, 인터넷을 경유하므로 다음 한계가 있다:
- **지연시간 변동**: 인터넷 혼잡 시 지연이 급증한다 (예: 평소 20ms → 혼잡 시 100ms)
- **대역폭 한계**: 터널당 최대 1.25Gbps. 대량 데이터 전송에 부족하다
- **안정성**: 인터넷 경로 변경, ISP 장애 등에 영향을 받는다

Direct Connect(DX)는 AWS와 고객 데이터센터를 **물리적 전용 광섬유 회선**으로 연결한다. 인터넷을 전혀 경유하지 않으므로 안정적인 대역폭과 낮은 지연을 보장한다.

### 연결 유형

| 유형 | 대역폭 | 구축 기간 | 특징 |
|------|--------|----------|------|
| **Dedicated** | 1/10/100 Gbps | 수 주~수 개월 | AWS DX Location에서 전용 물리 포트를 할당받음 |
| **Hosted** | 50Mbps ~ 10Gbps | 수 일 | AWS DX 파트너(KT, LG U+ 등)의 회선을 공유 |
| **Hosted VIF** | - | 수 일 | 파트너의 DX 연결 위에 가상 인터페이스만 제공받음 |

### Virtual Interface (VIF)

**VIF(Virtual Interface)**는 하나의 물리적 DX 연결 위에 생성하는 논리적 통신 채널이다. 물리 포트 1개로 여러 용도의 트래픽을 분리할 수 있다. VLAN 태그로 구분된다.

```
DX 연결 위에 생성하는 가상 인터페이스:

  Private VIF:
    → VPC 리소스에 프라이빗 IP로 접근 (VGW 또는 Direct Connect Gateway 연결)
    → 온프레미스 서버가 VPC 내 EC2, RDS 등에 직접 통신

  Public VIF:
    → AWS 퍼블릭 서비스에 접근 (S3, DynamoDB, SQS 등의 공인 엔드포인트)
    → 인터넷을 거치지 않고 전용선으로 AWS 서비스에 직접 연결

  Transit VIF:
    → Transit Gateway에 연결
    → 하나의 VIF로 TGW에 연결된 모든 VPC에 접근 가능
    → VPC가 많을 때 VIF를 VPC마다 만들지 않아도 됨
```

### DX + VPN 하이브리드 구성

**AS Path Prepend**란? BGP에서 경로의 우선순위를 낮추기 위해 사용하는 기법이다. BGP는 목적지까지 경유하는 AS의 수(AS Path 길이)가 짧은 경로를 우선 선택한다. AS Path Prepend는 자신의 ASN을 경로에 의도적으로 반복 추가하여, 해당 경로의 AS Path를 길게 만든다. 이렇게 하면 BGP가 이 경로를 "멀리 돌아가는 경로"로 판단하여 다른 짧은 경로(DX)를 우선 사용하게 된다.

**MACsec**이란? IEEE 802.1AE 표준에 정의된 Layer 2(데이터링크 계층) 암호화 기술이다. 이더넷 프레임 단위로 암호화하므로 IPsec보다 오버헤드가 적고 성능이 좋다. 단, DX에서는 10Gbps와 100Gbps 연결에서만 지원된다.

```
Primary: Direct Connect (고대역폭, 안정성)
Backup:  Site-to-Site VPN (빠른 구축, 저비용)

BGP 라우팅 우선순위:
  1. DX 경로: AS Path가 짧음 (예: 65001 → 64512, 길이 2)
  2. VPN 경로: AS Path Prepend 적용 (예: 65001 65001 65001 → 64512, 길이 4)
  → BGP는 AS Path가 짧은 DX 경로를 우선 선택
  → DX 장애 시 DX의 BGP 경로가 철회되고, VPN 경로만 남아 자동 전환

장애 감지 속도:
  기본 BGP Hold Timer: 90초 (BGP keepalive 3회 실패 후 경로 철회)
  → 장애 감지에 최대 90초 소요

  BFD(Bidirectional Forwarding Detection) 활성화 시:
    BFD는 50~300ms 간격으로 경량 패킷을 교환하여 연결 상태를 감시하는 프로토콜이다.
    BFD가 장애를 감지하면(보통 1~3초 이내) BGP에 즉시 통보하여 경로를 철회시킨다.
    → 장애 감지가 90초 → 수 초로 단축된다.

  BFD와 BGP의 관계:
    BFD는 BGP의 장애 감지를 대체하는 것이 아니라, "빠른 알림 채널"을 제공한다.
    BGP 자체의 keepalive는 30초 간격이므로 느리지만,
    BFD는 ms 단위로 감시하여 장애를 먼저 발견하고 BGP에 "이 경로가 죽었다"고 알려준다.

암호화:
  DX는 기본적으로 비암호화 (전용선이므로 물리적 보안에 의존)
  암호화가 필요한 경우:
    방법 1: VPN over DX — DX 회선 위에 IPsec VPN 터널을 추가
    방법 2: MACsec — Layer 2 암호화 (10/100Gbps DX에서만 지원)
    1Gbps DX에서는 MACsec을 사용할 수 없으므로 VPN over DX를 사용해야 한다.
```

---

## 4. Transit Gateway (TGW)

### 왜 필요한가?

VPC가 여러 개이고 온프레미스도 연결해야 할 때, VPC Peering + VPN을 각각 설정하면 연결 수가 폭발적으로 늘어난다. TGW는 모든 VPC와 VPN/DX를 하나의 중앙 허브에 연결하여 관리를 단순화한다.

### 허브-스포크 토폴로지

```
                    ┌────────────┐
                    │  Transit   │
      ┌─────────────│  Gateway   │─────────────┐
      │             └──────┬─────┘             │
      │                    │                   │
┌─────▼──────┐   ┌────────▼────────┐   ┌──────▼──────┐
│ VPC-Prod   │   │ VPC-Dev         │   │ VPC-Shared  │
│ 10.1.0.0/16│   │ 10.2.0.0/16    │   │ 10.3.0.0/16 │
└────────────┘   └─────────────────┘   └─────────────┘
      │
      │  (DX 또는 VPN 연결)
      │
┌─────▼──────────┐
│ On-Premise DC  │
│ 172.16.0.0/12  │
└────────────────┘
```

### TGW Route Table 세그멘테이션

TGW의 핵심 기능은 **Route Table을 분리**하여 네트워크를 격리할 수 있다는 것이다. 각 Attachment(VPC, VPN 등)에 서로 다른 Route Table을 연결하여, "누가 누구와 통신할 수 있는가"를 제어한다.

```
라우트 테이블 분리 예시:

  Prod RT:
    10.1.0.0/16 → VPC-Prod       (자체)
    10.3.0.0/16 → VPC-Shared     (공유 서비스: DNS, AD, 모니터링)
    172.16.0.0/12 → On-Premise   (데이터센터 접근)
    ※ VPC-Dev 경로 없음 → Dev 접근 불가 (보안 격리)

  Dev RT:
    10.2.0.0/16 → VPC-Dev        (자체)
    10.3.0.0/16 → VPC-Shared     (공유 서비스)
    ※ VPC-Prod, On-Premise 경로 없음 → 접근 불가

  Shared RT:
    10.1.0.0/16 → VPC-Prod
    10.2.0.0/16 → VPC-Dev
    10.3.0.0/16 → VPC-Shared
    → 모든 VPC 접근 가능 (DNS, AD 등 공유 서비스를 제공해야 하므로)
```

---

## 5. PrivateLink

### 왜 필요한가?

VPC Peering이나 TGW는 **네트워크 전체**를 연결한다. 즉, 연결된 VPC의 모든 리소스에 접근할 수 있다. 하지만 때로는 "특정 서비스 하나만 노출"하고 싶을 때가 있다. 예를 들어, SaaS 제공업체가 고객 VPC에 API를 제공하되 나머지 내부 시스템은 노출하고 싶지 않은 경우다.

PrivateLink는 **특정 서비스만** 프라이빗 IP로 노출하는 기술이다. Consumer VPC에 ENI가 생성되어, 그 ENI의 프라이빗 IP로 서비스에 접근한다.

```
PrivateLink 구조:
  [Consumer VPC]             [Provider VPC]
  ┌────────────┐            ┌────────────┐
  │ App Server │            │ NLB        │
  │     │      │            │   │        │
  │ VPC Endpoint│──Private──→│ Service   │
  │ (ENI)      │  Link     │ Endpoint   │
  └────────────┘            └────────────┘

  데이터 경로:
    App Server → VPC Endpoint(ENI, 10.0.1.50) → AWS 내부 네트워크
    → Provider VPC의 NLB → 실제 서비스

  핵심 특성:
  → 인터넷 노출 없이 서비스 소비 (AWS 백본 네트워크 내에서만 이동)
  → 단방향: Consumer → Provider만 가능 (Provider가 Consumer에 접근 불가)
  → Cross-Account, Cross-VPC 지원
  → VPC CIDR이 겹쳐도 사용 가능 (ENI의 프라이빗 IP로 접근하므로)
```

### 연결 서비스 선택 가이드

| 요구사항 | 권장 서비스 | 이유 |
|---------|-----------|------|
| 빠른 구축, 낮은 트래픽 | Site-to-Site VPN | 수 분 만에 구축, 인터넷만 있으면 됨 |
| 대역폭 보장, 안정성 | Direct Connect | 전용선으로 성능 보장 |
| 다수 VPC 연결 | Transit Gateway | 허브-스포크로 관리 단순화 |
| 서비스 프라이빗 접근 | PrivateLink | 특정 서비스만 노출 |
| AWS 서비스 접근 (S3) | VPC Gateway Endpoint | 무료, Route Table에 경로 추가 |
| 멀티 리전 연결 | TGW Inter-Region Peering | 리전 간 VPC를 TGW로 연결 |
| DC 이중화 | DX + VPN 하이브리드 | DX를 Primary, VPN을 Backup으로 |

---

## 6. AWS Network Firewall

```
중앙 집중식 트래픽 검사:

  [VPC A] ─┐
  [VPC B] ─┤── TGW ── [Inspection VPC] ── TGW ── [인터넷]
  [VPC C] ─┘              │
                    AWS Network Firewall
                    (IDS/IPS, DPI, 도메인 필터링)

  동작:
  → TGW Route Table을 설정하여 모든 VPC의 인터넷 트래픽이 Inspection VPC를 경유하도록 강제
  → Network Firewall이 Stateful/Stateless 규칙으로 트래픽을 검사
  → Suricata 호환 규칙 엔진으로 IDS/IPS 시그니처 매칭, 도메인 필터링 수행

  IDS(Intrusion Detection System): 침입 탐지 — 악성 트래픽을 감지하여 알림
  IPS(Intrusion Prevention System): 침입 방지 — 악성 트래픽을 감지하여 차단
  DPI(Deep Packet Inspection): 패킷 내용(페이로드)까지 분석하여 검사
```

---

## 주의사항

- Direct Connect 구축에 최소 4~8주가 소요되므로 VPN을 먼저 구성하고 DX를 병행 준비한다
- DX는 기본적으로 비암호화이므로, 규정 준수가 필요한 환경에서는 VPN over DX 또는 MACsec을 적용한다
- VPN 터널당 최대 대역폭 1.25Gbps는 하드 리밋이므로, 대역폭이 부족하면 **ECMP(Equal-Cost Multi-Path)**로 다중 터널을 구성한다. ECMP는 동일 목적지에 대해 여러 경로로 트래픽을 분산하는 기술이다. TGW + VPN 조합에서 최대 50개 터널 ECMP를 지원한다.
- DX 비용: 포트 시간당(1Gbps: $0.30/hr, 월 ~$219) + 데이터 전송비($0.02/GB) ([AWS DX 요금](https://aws.amazon.com/directconnect/pricing/))

### 클라우드별 연결 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| **VPN** | Site-to-Site VPN | Cloud VPN | VPN Gateway |
| **전용선** | Direct Connect | Cloud Interconnect (Dedicated/Partner) | ExpressRoute |
| **허브 라우터** | Transit Gateway | Network Connectivity Center | Virtual WAN |
| **프라이빗 접근** | PrivateLink | Private Service Connect | Private Link |

---

## 참고문헌 (References)

- [AWS Direct Connect 사용 설명서](https://docs.aws.amazon.com/directconnect/latest/UserGuide/Welcome.html)
- [AWS Site-to-Site VPN 사용 설명서](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPC_VPN.html)
- [AWS VPN 터널 대역폭 제한](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-limits.html)
- [AWS Transit Gateway 사용 설명서](https://docs.aws.amazon.com/vpc/latest/tgw/what-is-transit-gateway.html)
- [AWS Direct Connect 요금](https://aws.amazon.com/directconnect/pricing/)
- [Google Cloud Interconnect 문서](https://cloud.google.com/network-connectivity/docs/interconnect)
- [Azure ExpressRoute 문서](https://learn.microsoft.com/ko-kr/azure/expressroute/expressroute-introduction)
