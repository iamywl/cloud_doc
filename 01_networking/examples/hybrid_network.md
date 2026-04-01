# 하이브리드 네트워크 구성 예제

## 시나리오

제조업체가 온프레미스 데이터센터(서울)의 ERP/MES 시스템을 유지하면서 AWS로 신규 서비스를 확장한다. 안정적인 하이브리드 네트워크를 구성한다.

### 등장 배경: 왜 하이브리드 구성이 필요한가?

제조업체의 ERP(Enterprise Resource Planning)와 MES(Manufacturing Execution System)는 공장 설비와 직접 연동되어 있어, 클라우드로 이전하기 어렵다. 동시에 신규 서비스(고객 포탈, 데이터 분석 등)는 클라우드의 확장성이 필요하다. 이 두 환경이 **프라이빗 네트워크로 안전하게 통신**해야 하므로 하이브리드 구성이 필요하다.

핵심 요구사항:
1. **안정적 연결**: 공장 ERP와 클라우드 서비스 간 통신이 끊기면 생산 차질 발생
2. **대역폭 보장**: 생산 데이터, 파일 전송에 인터넷 의존 불가
3. **보안**: 생산 데이터가 공용 인터넷을 통과하면 안 됨
4. **네트워크 격리**: 개발 환경이 프로덕션이나 온프레미스에 접근하면 안 됨

---

## 1. 전체 아키텍처

```
┌─── 온프레미스 DC (서울) ───┐     ┌──── AWS (서울 리전) ────────────┐
│                            │     │                                │
│  ┌────────────┐           │     │         ┌──────────┐          │
│  │ ERP/MES    │           │     │    ┌───→│ VPC-Prod │          │
│  │ (172.16.1.0/24)│       │     │    │    │10.1.0.0/16│         │
│  └────────────┘           │     │    │    └──────────┘          │
│                            │     │    │                          │
│  ┌────────────┐           │     │  ┌─┴──────────┐              │
│  │ 파일 서버   │  DX(1G)  │═════╪═→│  Transit   │              │
│  │ (172.16.2.0/24)│──────│─────╪──│  Gateway   │              │
│  └────────────┘           │     │  └─┬──────────┘              │
│                            │     │    │                          │
│  ┌────────────┐  VPN     │─ ─ ─╪─ ─ │ (Backup)               │
│  │ Customer GW │(Backup) │     │    │    ┌──────────┐          │
│  │ (VPN 장비)  │─ ─ ─ ─ ─│─ ─ ─╪─ ─┼───→│ VPC-Dev  │          │
│  └────────────┘           │     │    │    │10.2.0.0/16│         │
│                            │     │    │    └──────────┘          │
│  ┌────────────┐           │     │    │                          │
│  │ DNS 서버   │           │     │    │    ┌──────────┐          │
│  │ (172.16.0.2)│          │     │    └───→│VPC-Shared│          │
│  └────────────┘           │     │         │10.3.0.0/16│         │
│                            │     │         │ DNS, AD   │         │
└────────────────────────────┘     │         └──────────┘          │
                                   └────────────────────────────────┘
```

---

## 2. 네트워크 설계

### IP 대역 계획

IP 대역을 미리 계획하는 이유는, 온프레미스와 AWS의 IP가 **겹치면 라우팅이 불가능**하기 때문이다. 두 네트워크에서 동일한 IP(예: 10.0.1.100)가 존재하면, 패킷을 어디로 보내야 할지 결정할 수 없다.

| 네트워크 | CIDR | 용도 | 설계 근거 |
|---------|------|------|----------|
| 온프레미스 DC | 172.16.0.0/12 | ERP, MES, 파일 서버 | 기존 DC가 이미 172.16.x.x 사용 중 |
| VPC-Prod | 10.1.0.0/16 | 프로덕션 워크로드 | 온프레미스와 겹치지 않는 10.x 대역 선택 |
| VPC-Dev | 10.2.0.0/16 | 개발/테스트 환경 | Prod와 다른 두 번째 옥텟으로 구분 |
| VPC-Shared | 10.3.0.0/16 | 공유 서비스 (DNS, AD, 모니터링) | 모든 환경에서 접근해야 하는 서비스 |

### Transit Gateway Route Table

**Transit Gateway(TGW)**는 중앙 허브 역할을 한다. Route Table을 분리하여 "누가 누구와 통신할 수 있는가"를 제어한다.

```
On-Premise RT (온프레미스에서 AWS로 접근할 수 있는 범위):
  172.16.0.0/12 → On-Premise (DX를 통해)
  10.1.0.0/16   → VPC-Prod       (프로덕션에 접근 가능)
  10.3.0.0/16   → VPC-Shared     (DNS, AD 등 공유 서비스)
  ※ VPC-Dev 경로 없음 → 온프레미스에서 개발 환경 접근 불가

Prod RT (프로덕션에서 접근할 수 있는 범위):
  10.1.0.0/16   → VPC-Prod (자체)
  10.3.0.0/16   → VPC-Shared     (공유 서비스)
  172.16.0.0/12 → On-Premise     (ERP API 호출, 파일 서버 접근)
  ※ VPC-Dev 접근 불가 → 개발 코드가 프로덕션 데이터에 영향 미칠 수 없음

Dev RT (개발에서 접근할 수 있는 범위):
  10.2.0.0/16   → VPC-Dev (자체)
  10.3.0.0/16   → VPC-Shared     (DNS, AD 등)
  ※ VPC-Prod, On-Premise 접근 불가 → 완전 격리
```

---

## 3. Direct Connect + VPN 이중화

### 왜 이중화가 필요한가?

Direct Connect 1회선만으로는 회선 장애, DX Location 장애 시 AWS와의 통신이 완전히 끊긴다. AWS는 **99.99% 가용성**을 위해 DX + VPN 이중화를 권장한다 ([AWS DX 복원력 권장사항](https://docs.aws.amazon.com/directconnect/latest/UserGuide/resilency_failover.html)).

```
연결 구성:

  Primary: Direct Connect 1Gbps (Dedicated)
    └─ Transit VIF → Transit Gateway
    └─ BGP AS 번호: 65001 (고객 DC) ↔ 64512 (AWS)
    └─ BFD 활성화 (아래 설명)

  Backup: Site-to-Site VPN
    └─ Customer Gateway → Transit Gateway
    └─ 2개 터널 (AZ별 이중화)
    └─ BGP AS Path Prepend: 65001 65001 65001
```

### BGP 경로 우선순위와 AS Path Prepend

**BGP(Border Gateway Protocol)**는 네트워크 간 경로 정보를 교환하는 프로토콜이다. BGP는 목적지까지 거치는 **AS(Autonomous System)**의 수가 적은 경로를 우선 선택한다.

**AS Path Prepend**는 VPN 경로의 AS Path에 자신의 ASN을 반복적으로 추가하여, 의도적으로 경로를 "길게" 만드는 기법이다. 이렇게 하면 BGP가 DX 경로(짧은 AS Path)를 항상 우선 선택하고, VPN은 DX 장애 시에만 사용된다.

```
DX 경로 AS Path:  65001 → 64512          (길이 2, 짧음 → 우선 선택)
VPN 경로 AS Path: 65001 65001 65001 → 64512  (길이 4, 김 → 백업)
```

### BFD와 BGP의 관계

**BFD(Bidirectional Forwarding Detection)**는 두 네트워크 장비 사이에서 연결 상태를 빠르게 감지하는 프로토콜이다.

BGP 자체도 장애를 감지할 수 있지만 느리다:
- BGP keepalive 간격: 기본 30초
- BGP Hold Timer: 기본 90초 (keepalive 3회 연속 실패 후 경로 철회)
- 즉, **장애 감지에 최대 90초**가 걸린다

BFD를 활성화하면:
- BFD는 50~300ms 간격으로 경량 패킷을 교환하여 연결 상태를 감시
- BFD가 장애를 감지하면 (보통 **1~3초 이내**) BGP 세션에 즉시 통보
- BGP는 통보를 받고 즉시 해당 경로를 라우팅 테이블에서 철회
- 결과: 장애 감지 시간이 90초 → **수 초**로 단축

```
장애 전환 시나리오:
  DX 정상: 모든 트래픽이 DX 경유 (AS Path 짧으므로 BGP가 선택)
  DX 장애: BFD가 수 초 내에 감지 → BGP에 통보 → DX 경로 철회
           → VPN 경로만 남음 → 30초 이내에 VPN으로 자동 전환
  DX 복구: BGP가 DX 경로 재광고 → AS Path가 짧으므로 DX로 자동 복귀
```

---

## 4. DNS 하이브리드 구성

### 왜 DNS 하이브리드가 필요한가?

온프레미스의 서버(`erp.corp.example.com`)와 AWS의 서버(`api.prod.aws.example.com`)는 서로 다른 DNS 서버에 레코드가 있다. 하이브리드 DNS를 설정하지 않으면, AWS 인스턴스가 `erp.corp.example.com`을 질의해도 해석할 수 없다.

**Route 53 Resolver**는 AWS VPC와 온프레미스 DNS 서버 사이에서 DNS 질의를 양방향으로 전달하는 서비스이다.

```
Route 53 Resolver 구성:

  [온프레미스 → AWS 질의]
    Inbound Endpoint: VPC-Shared에 ENI 2개 생성 (10.3.0.10, 10.3.0.11)
    → 온프레미스 DNS 서버에 Conditional Forwarder 설정:
      *.amazonaws.com → 10.3.0.10 (Route 53 Resolver Inbound)
    → 온프레미스 서버가 AWS 서비스(S3, RDS 등)의 DNS를 질의할 때
      Route 53이 응답

  [AWS → 온프레미스 질의]
    Outbound Endpoint: VPC-Shared에 ENI 2개 생성 (10.3.0.20, 10.3.0.21)
    → Route 53 Resolver Rule 설정:
      *.corp.example.com → 172.16.0.2 (온프레미스 DNS 서버로 전달)
    → AWS 인스턴스가 온프레미스 서버의 도메인을 질의할 때
      온프레미스 DNS가 응답

  동작 예시:
    AWS의 App 서버가 erp.corp.example.com 질의
    → Route 53 → Resolver Rule 매칭 → Outbound Endpoint(10.3.0.20)
    → DX를 통해 온프레미스 DNS(172.16.0.2)에 질의
    → 172.16.1.100 (ERP 서버 IP) 응답
```

---

## 5. 보안 설계

### 네트워크 세그멘테이션

TGW Route Table과 Network Firewall을 조합하여, 환경 간 통신을 엄격하게 제어한다.

```
Traffic Flow 제어:

  온프레미스 → Prod:
    허용: ERP API (TCP 8443), DB 동기화 (TCP 3306)
    경유: TGW → Network Firewall (검사) → VPC-Prod
    → Network Firewall이 IDS/IPS 규칙으로 악성 트래픽을 검사한 후 전달

  Prod → 온프레미스:
    허용: 파일 공유 (TCP 445, SMB 프로토콜), AD 인증 (TCP 389/636, LDAP/LDAPS)
    → 프로덕션 서버가 온프레미스 AD로 인증하고, 파일 서버에서 데이터를 가져옴

  Dev → 온프레미스:
    차단 (TGW Route Table에서 172.16.0.0/12 경로가 없으므로 라우팅 자체가 불가)

  Dev → Prod:
    차단 (TGW Route Table에서 10.1.0.0/16 경로가 없으므로 라우팅 불가)
```

### 암호화

| 구간 | 방법 | 이유 |
|------|------|------|
| DX (전용선) | MACsec (10/100Gbps) 또는 VPN over DX (1Gbps) | DX는 기본 비암호화. 규정 준수 시 암호화 필요 |
| VPN (백업) | IPsec 기본 암호화 (AES-256) | VPN은 인터넷을 경유하므로 암호화 필수 |
| VPC 간 | TGW 경유 (VPC 내부 통신) | AWS 내부 네트워크이므로 추가 암호화 선택적 |
| 애플리케이션 | TLS 1.3 End-to-End | 전 구간 암호화로 데이터 보호 |

**MACsec**이란? IEEE 802.1AE 표준의 Layer 2 암호화이다. 이더넷 프레임 레벨에서 암호화하므로 IPsec보다 오버헤드가 적고 성능이 좋다. 단, AWS DX에서는 10Gbps와 100Gbps 연결에서만 지원된다. 1Gbps DX에서 암호화가 필요하면 VPN over DX(DX 회선 위에 IPsec 터널을 추가)를 사용해야 한다.

---

## 6. 모니터링 및 운영

```
모니터링 체계:

  Direct Connect:
    CloudWatch Metrics: ConnectionState (UP/DOWN), VirtualInterfaceBpsEgress (대역폭)
    알림: DX 연결 다운 → SNS → PagerDuty/Slack 긴급 알림
    → BFD가 장애를 감지하여 VPN으로 자동 전환되지만, 운영팀에도 통보 필요

  VPN:
    CloudWatch Metrics: TunnelState (UP/DOWN), TunnelDataIn/Out (전송량)
    알림: 양쪽 터널 모두 다운 → 긴급 알림 (DX도 VPN도 불가 상황)

  Transit Gateway:
    Flow Logs: 트래픽 패턴 분석 (어느 VPC 간 통신이 가장 많은가?)
    CloudWatch: BytesIn/Out per Attachment (각 VPC의 트래픽량)

  Network Firewall:
    Alert Logs: 차단된 트래픽 실시간 모니터링 (악성 IP 접근 시도 등)
    Flow Logs: Stateful 규칙 매칭 로그
```

---

## 7. 마이그레이션 단계

| 단계 | 작업 | 기간 | 설명 |
|------|------|------|------|
| 1단계 | VPN 구성 + VPC 기본 설계 | 1주 | VPN은 수 시간 내 구축 가능. 먼저 연결 확보 |
| 2단계 | DX 신청 + 설치 | 4~8주 | DX는 물리 회선이므로 시간이 오래 걸림. VPN 사용 중 병행 진행 |
| 3단계 | TGW 구성 + DNS 하이브리드 | 1주 | TGW로 VPC 연결, Route 53 Resolver로 DNS 통합 |
| 4단계 | Network Firewall + 보안 규칙 | 1주 | 트래픽 검사 규칙 정의 및 적용 |
| 5단계 | 신규 서비스 AWS 배포 | 병렬 진행 | VPN 위에서 개발/테스트 진행, DX 준비와 병렬 |
| 6단계 | VPN을 Backup으로 전환 | DX 안정화 후 | DX가 안정적으로 동작하면 BGP AS Path Prepend로 VPN을 백업으로 |

---

## 실무 팁

- Direct Connect 1Gbps 포트 비용: 약 $0.30/hr (서울 리전), 월 ~$219 ([AWS DX 요금](https://aws.amazon.com/directconnect/pricing/))
- DX + VPN 이중화는 99.99% 가용성을 위한 AWS 권장 아키텍처이다
- BFD 활성화로 장애 감지를 수 초 이내로 단축한다. BFD 없이 BGP만 사용하면 장애 감지에 최대 90초 소요
- Route 53 Resolver Endpoint는 AZ당 1개 ENI를 생성하며, ENI당 시간당 $0.125 비용 발생. Inbound 2개 + Outbound 2개 = 4 ENI × $0.125 = $0.50/hr, 월 ~$365
- MACsec 암호화는 10/100Gbps DX에서만 지원. 1Gbps에서는 VPN over DX를 사용

---

## 참고문헌 (References)

- [AWS 하이브리드 네트워킹 모범 사례](https://docs.aws.amazon.com/whitepapers/latest/hybrid-connectivity/hybrid-connectivity.html)
- [AWS Direct Connect Resiliency 권장 사항](https://docs.aws.amazon.com/directconnect/latest/UserGuide/resilency_failover.html)
- [AWS Direct Connect 요금](https://aws.amazon.com/directconnect/pricing/)
- [AWS Route 53 Resolver 사용 설명서](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver.html)
- [Google Cloud 하이브리드 연결 패턴](https://cloud.google.com/architecture/hybrid-and-multi-cloud-network-topologies)
- [Azure 하이브리드 네트워크 아키텍처](https://learn.microsoft.com/ko-kr/azure/architecture/reference-architectures/hybrid-networking/)
