# Security Group과 NACL

## 1. 등장 배경: 왜 이중 방화벽이 필요한가?

물리적 데이터센터에서는 네트워크 보안을 위해 방화벽(Firewall) 장비를 사용한다. 보통 네트워크 경계에 1대의 방화벽을 두는데, 이 방화벽이 뚫리면 내부는 무방비 상태가 된다.

클라우드에서는 **"Defense in Depth(방어 심층)"** 원칙에 따라 여러 계층에 보안을 배치한다. AWS는 두 종류의 가상 방화벽을 제공한다:

1. **Security Group(SG)**: 인스턴스(정확히는 ENI, Elastic Network Interface) 레벨에서 동작하는 방화벽
2. **NACL(Network ACL)**: 서브넷 레벨에서 동작하는 방화벽

둘 다 있어야 하는 이유는, SG가 실수로 잘못 설정되더라도 NACL이 2차 방어선 역할을 하고, 반대로 NACL이 넓게 열려 있어도 SG가 최종 방어를 하기 때문이다.

**ENI(Elastic Network Interface)**란? AWS 인스턴스에 부착되는 가상 네트워크 카드다. 인스턴스는 하나 이상의 ENI를 가질 수 있으며, Security Group은 이 ENI에 적용된다.

---

## 2. 핵심 비교

| 구분 | Security Group (SG) | NACL |
|------|--------------------|------|
| **적용 레벨** | 인스턴스 (ENI 단위) | 서브넷 (서브넷 내 모든 트래픽에 적용) |
| **상태 추적** | **Stateful** (연결 상태를 기억) | **Stateless** (각 패킷을 독립적으로 판단) |
| **규칙 유형** | 허용만 (Whitelist 방식) | 허용 + 거부 (명시적 DENY 가능) |
| **규칙 평가** | 모든 규칙을 종합 평가 | 번호가 낮은 순서대로 평가, 첫 매칭에서 결정 |
| **기본 동작** | 인바운드 전체 차단, 아웃바운드 전체 허용 | 기본 NACL: 모두 허용 / 신규 NACL: 모두 차단 |
| **적용 개수** | ENI당 최대 5개 SG | 서브넷당 1개 NACL만 연결 |
| **변경 반영** | 즉시 (기존 연결에는 영향 없음) | 즉시 (기존 연결도 즉시 영향) |

---

## 3. Stateful vs Stateless: TCP 연결 추적의 관점에서

이 차이는 단순히 "응답이 자동 허용된다/안 된다"가 아니라, **연결 추적 테이블(Connection Tracking Table)**의 존재 여부에 의한 것이다.

### Stateful (Security Group) — 연결 추적 테이블 사용

Security Group은 내부적으로 **연결 추적 테이블(conntrack table)**을 유지한다. 이 테이블은 현재 진행 중인 모든 TCP/UDP 연결의 상태를 기록한다.

```
연결 추적 테이블 동작 방식:

  1. 클라이언트가 서버:443으로 SYN 패킷 전송
  2. SG가 인바운드 규칙 확인 → TCP 443 허용됨 → 패킷 통과
  3. 동시에 conntrack table에 기록:
     ┌─────────────────────────────────────────────────────────┐
     │ Protocol │ Src IP:Port        │ Dst IP:Port     │ State │
     │ TCP      │ 203.0.113.50:49152 │ 10.0.1.100:443  │ SYN   │
     └─────────────────────────────────────────────────────────┘
  4. 서버가 SYN-ACK 응답 → SG가 conntrack table에서 매칭되는 항목 발견
     → 아웃바운드 규칙을 검사하지 않고 바로 통과시킴
  5. 이후 이 연결의 모든 패킷(ACK, 데이터 등)은 conntrack 매칭으로 자동 허용

TCP 3-Way Handshake 전체 흐름:
  [클라이언트] ─── SYN (443) ──→ [서버]     ✅ 인바운드 규칙으로 허용
  [클라이언트] ←── SYN-ACK ──── [서버]      ✅ conntrack 매칭으로 자동 허용
  [클라이언트] ─── ACK ──────→ [서버]       ✅ conntrack 매칭으로 자동 허용

핵심: 아웃바운드 규칙에 관계없이, 인바운드로 허용된 연결의 응답은 자동 허용
     그 반대도 마찬가지 — 아웃바운드로 시작된 연결의 인바운드 응답도 자동 허용
```

**conntrack 테이블의 한도**: 인스턴스당 약 65,535개의 동시 연결을 추적할 수 있다. 이 한도를 초과하면 새 연결의 패킷이 드롭된다. CloudWatch 메트릭 `ConnTrackAllowanceExceeded`로 모니터링할 수 있다. ([AWS 문서](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/monitoring-network-performance-ena.html))

### Stateless (NACL) — 연결 추적 없음

NACL은 연결 추적 테이블이 없다. 들어오는 모든 패킷을 개별적으로, 독립적으로 규칙에 대조한다.

```
NACL: 인바운드 TCP 443 허용만 설정한 경우

  [클라이언트] ─── SYN (dst:443) ──→ [서버]     ✅ 인바운드 규칙 매칭 → 허용
  [클라이언트] ←── SYN-ACK (src:443, dst:49152) ── [서버]
                                                   ❌ 아웃바운드 규칙에 49152 허용 없음!

  NACL은 "이 패킷이 기존 연결의 응답인지" 알 방법이 없다.
  → 반드시 아웃바운드에도 응답 트래픽을 위한 Ephemeral Port 허용 필요

  아웃바운드 규칙 추가:
    TCP 1024-65535 → 0.0.0.0/0   (Ephemeral Port 허용)
```

**Ephemeral Port(임시 포트)**란? 클라이언트가 서버에 연결할 때, OS가 자동으로 할당하는 출발지 포트다. 일반적으로 1024~65535 범위에서 임의로 선택된다. 서버의 응답은 이 임시 포트로 돌아온다. Linux는 32768~60999, Windows는 49152~65535를 사용하지만, NACL에서는 1024~65535 전체를 허용하는 것이 안전하다.

---

## 4. Security Group 설계 패턴

### SG 체이닝 (참조 기반)

SG 인바운드 규칙에서 소스를 IP 주소 대신 **다른 SG의 ID**로 지정하는 패턴이다. AWS 내부에서 해당 SG에 속한 모든 ENI의 IP를 자동으로 매칭한다.

```
SG 체이닝 (가장 권장되는 패턴):

  ALB-SG:
    인바운드: 0.0.0.0/0 → TCP 443

  App-SG:
    인바운드: ALB-SG → TCP 8080    ← IP 대신 SG ID 참조
    (ALB는 IP가 수시로 변경되는데, SG 참조를 쓰면 IP 변경과 무관하게 동작)

  DB-SG:
    인바운드: App-SG → TCP 3306   ← App 서버에서만 DB 접근 가능
    (App 서버가 Auto Scaling으로 10대→50대로 늘어나도, App-SG에 속하면 자동 허용)

  동작 원리:
    AWS는 SG 참조를 해석할 때, 해당 SG가 연결된 모든 ENI의 프라이빗 IP 목록을 실시간으로 확인한다.
    즉, "App-SG → TCP 3306"은 "App-SG에 속한 모든 인스턴스의 IP → TCP 3306"과 동일하다.
    인스턴스가 추가/제거되면 이 목록이 자동으로 갱신된다.
```

### 용도별 SG 설계

```
웹 서버 SG:
  인바운드:
    TCP 443  ← ALB-SG        (ALB에서만 트래픽 수신)
    TCP 22   ← Bastion-SG    (관리 접속용)
  아웃바운드:
    All Traffic → 0.0.0.0/0   (패치 다운로드, 외부 API 호출 등)

DB 서버 SG:
  인바운드:
    TCP 3306 ← App-SG        (App 서버에서만 MySQL 접근)
    TCP 3306 ← Lambda-SG     (배치 처리용 Lambda에서 접근)
  아웃바운드:
    TCP 443  → 0.0.0.0/0     (DB 패치 다운로드 시 필요)

Bastion SG:
  인바운드:
    TCP 22   ← 관리자 IP/32  (/32는 단일 IP 1개만 허용한다는 뜻)
  아웃바운드:
    TCP 22   → Private Subnet CIDR  (Private 인스턴스로의 SSH만 허용)
```

---

## 5. NACL 설계 패턴

### 규칙 번호 설계

NACL은 규칙 번호가 낮은 순서대로 평가하여, **첫 번째로 매칭되는 규칙을 적용**하고 나머지는 무시한다. 규칙 번호 설계가 중요한 이유다.

```
NACL 규칙 번호 설계 (100 단위 권장):

  인바운드:
    100  ALLOW  TCP 443    0.0.0.0/0      (HTTPS)
    200  ALLOW  TCP 80     0.0.0.0/0      (HTTP)
    300  ALLOW  TCP 22     10.0.1.0/24    (SSH from Bastion 서브넷만)
    400  DENY   TCP 22     0.0.0.0/0      (그 외 모든 SSH 차단)
    900  ALLOW  TCP 1024-65535  0.0.0.0/0 (Ephemeral Port — 응답 트래픽용)
    *    DENY   ALL        0.0.0.0/0      (기본 거부 — 위 규칙에 해당하지 않는 모든 트래픽)

  평가 순서 예시 (10.0.1.50에서 SSH 접속 시):
    → 규칙 100: TCP 22 ≠ TCP 443 → 매칭 안 됨, 다음으로
    → 규칙 200: TCP 22 ≠ TCP 80 → 매칭 안 됨, 다음으로
    → 규칙 300: TCP 22 + 소스 10.0.1.50 ∈ 10.0.1.0/24 → 매칭! → ALLOW
    → 이후 규칙은 평가하지 않음

  100 단위로 번호를 부여하는 이유:
    → 규칙 300과 400 사이에 새 규칙을 추가해야 할 때, 350번으로 삽입 가능
    → 1 단위로 부여하면 중간 삽입이 불가능
```

### NACL 활용 시나리오

| 시나리오 | NACL 규칙 | SG로 안 되는 이유 |
|---------|----------|------------------|
| **특정 IP 차단** | DENY 규칙으로 악성 IP 차단 | SG는 DENY 규칙이 없음 (허용만 가능) |
| **지역별 차단** | 특정 국가 IP 대역 DENY | SG는 DENY 불가 |
| **포트 제한** | DB 서브넷에 3306만 허용 | SG로도 가능하나, 서브넷 레벨 추가 방어선 |
| **DDoS 완화** | 비정상 트래픽 소스 IP 차단 | SG는 차단 규칙이 없으므로 NACL이 필수 |

---

## 6. 방어 심층 (Defense in Depth) 전략

외부에서 내부까지 여러 계층의 보안을 배치하여, 한 계층이 뚫려도 다음 계층이 방어하는 전략이다.

```
보안 계층 구조 (외부 → 내부):

  Layer 1: AWS Shield / WAF
    → Shield: 네트워크/전송 계층 DDoS 자동 방어
    → WAF: HTTP 요청의 SQL Injection, XSS 등 악성 패턴 차단
    ↓
  Layer 2: NACL (서브넷 레벨)
    → 알려진 악성 IP 대역을 DENY로 차단
    → 서브넷 간 허용 포트를 제한
    ↓
  Layer 3: Security Group (인스턴스 레벨)
    → SG 체이닝으로 서비스 간 접근을 최소 권한으로 제어
    → "App-SG → DB-SG: 3306만"처럼 필요한 포트만 허용
    ↓
  Layer 4: 애플리케이션 방화벽
    → JWT 토큰 인증/인가
    → Rate Limiting (초당 요청 수 제한)
    → 입력 검증 (파라미터 유효성 확인)
```

---

## 7. 흔한 실수와 트러블슈팅

| 증상 | 원인 | 해결 |
|------|------|------|
| 인스턴스 간 통신 불가 | SG 인바운드에 상대 SG 미등록 | SG 체이닝 규칙 추가 |
| Private 인스턴스 인터넷 접근 불가 | NACL 아웃바운드에 Ephemeral Port 누락 | TCP 1024-65535 허용 추가 |
| SSH 접속 불가 | SG에 22번 허용했으나 NACL에서 차단 | NACL 인바운드 + 아웃바운드 양쪽 확인 |
| 간헐적 연결 실패 | NACL Ephemeral Port 범위가 좁음 (예: 49152-65535만 허용) | 1024-65535 전체 허용 (Linux는 32768부터 사용) |
| Lambda → RDS 실패 | Lambda의 SG를 DB SG 인바운드에 미등록 | Lambda-SG → DB-SG: 3306 규칙 추가 |

### SG 규칙 수 한도

```
기본 한도:
  - SG당 인바운드 규칙: 60개
  - SG당 아웃바운드 규칙: 60개
  - ENI당 SG: 5개
  → ENI당 총 규칙: 5 × 60 = 300개

한도 초과 시:
  → Prefix List 활용: 여러 IP 대역을 하나의 그룹으로 묶어 1개 규칙으로 관리
  → SG 통합/정리: 사용하지 않는 규칙 제거
  → 서비스 한도 증가 요청: AWS Support를 통해 한도 상향 가능
```

---

## 8. 클라우드별 보안 그룹 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| **인스턴스 방화벽** | Security Group | VPC Firewall Rules | NSG (Network Security Group) |
| **서브넷 방화벽** | NACL | VPC Firewall Rules (네트워크 태그 기반) | NSG (서브넷에 연결) |
| **WAF** | AWS WAF | Cloud Armor | Azure WAF |
| **DDoS 방어** | Shield / Shield Advanced | Cloud Armor | Azure DDoS Protection |

---

## 실무 팁

- SG 변경은 즉시 반영되지만 **기존 연결에는 영향 없음**: conntrack table에 이미 등록된 연결은 규칙이 변경되어도 유지된다. 기존 연결까지 차단하려면 해당 연결을 끊어야 한다.
- NACL 규칙 번호는 100 단위로 부여하여 중간 삽입 여유를 확보한다.
- SG conntrack 한도: 인스턴스 유형에 따라 다르며, 일반적으로 약 65,535개다. 고트래픽 환경에서는 CloudWatch의 `ConnTrackAllowanceExceeded` 메트릭을 모니터링해야 한다. 한도 초과 시 패킷이 드롭되어 간헐적 연결 실패가 발생한다.
- **AWS Config Rules**로 SG 규칙 변경을 자동 감사하고, "0.0.0.0/0에서 22번 포트 허용" 같은 비준수 규칙을 탐지할 수 있다.

---

## 참고문헌 (References)

- [AWS Security Group 사용 설명서](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html)
- [AWS NACL 사용 설명서](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html)
- [AWS 네트워크 성능 모니터링 (conntrack 관련)](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/monitoring-network-performance-ena.html)
- [Google Cloud VPC 방화벽 규칙](https://cloud.google.com/vpc/docs/firewalls)
- [Azure NSG 개요](https://learn.microsoft.com/ko-kr/azure/virtual-network/network-security-groups-overview)
- [NIST 네트워크 보안 가이드라인](https://csrc.nist.gov/publications/detail/sp/800-41/rev-1/final)
