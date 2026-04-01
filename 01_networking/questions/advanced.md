# 네트워킹 고급 문제

> 멀티리전 설계, Zero Trust, 성능 최적화 등 고급 주제를 다루는 문제입니다.

---

## Q1. 멀티리전 Active-Active 아키텍처의 네트워크 설계를 서술하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

단일 리전 배치는 해당 리전 전체 장애 시 서비스가 중단된다. 글로벌 사용자에게 낮은 지연시간을 제공하려면, 여러 리전에 서비스를 배포하고 사용자에게 가장 가까운 리전에서 응답해야 한다.

**Active-Active**란 모든 리전이 동시에 트래픽을 처리하는 구성이다. Active-Standby(한 리전은 대기만)와 달리, 모든 리전의 인프라를 효율적으로 활용한다.

### 아키텍처 개요

```
[사용자] → Route 53 (Latency 기반 라우팅)
              ├→ 서울 리전: CloudFront → ALB → EKS
              └→ 도쿄 리전: CloudFront → ALB → EKS

데이터 동기화:
  Aurora Global Database: 서울(Writer) ↔ 도쿄(Reader)
    → 복제 지연: 보통 1초 이하 (AWS 공식: "typically under 1 second")
  DynamoDB Global Tables: 양방향 복제 (Eventually Consistent)
    → 복제 지연: 보통 1초 이내
  S3 Cross-Region Replication
    → 대부분 15분 이내 복제 완료
```

### 핵심 설계 요소

| 요소 | 구현 | 왜 필요한가? |
|------|------|-------------|
| **글로벌 라우팅** | Route 53 Latency 기반 + 헬스체크 | 사용자를 가장 가까운 리전으로 안내. 장애 리전은 자동 제외 |
| **리전 간 통신** | TGW Inter-Region Peering | 서비스 간 리전 간 통신이 필요한 경우 (예: 인증 서비스 동기화) |
| **데이터 일관성** | 최종 일관성(Eventually Consistent) 허용 | 양방향 복제에서 강한 일관성은 지연을 크게 증가시킴 |
| **장애 전환** | 헬스체크 실패 → 다른 리전으로 DNS 전환 | TTL을 짧게(60초) 설정하여 빠른 전환 |
| **CIDR 설계** | 리전별 겹치지 않는 CIDR 할당 | 서울: 10.1.0.0/16, 도쿄: 10.2.0.0/16 — 리전 간 라우팅 충돌 방지 |

### 주의사항

- **리전 간 복제 지연(Replication Lag)**: 서울에서 쓴 데이터가 도쿄에 반영되기까지 시간이 있다. 이 동안 도쿄에서 읽으면 구버전 데이터를 볼 수 있다
- **쓰기 충돌(Write Conflict)**: 양 리전에서 같은 데이터를 동시에 수정하면 충돌이 발생한다. DynamoDB Global Tables는 **Last Writer Wins**(타임스탬프가 나중인 쓰기가 우선) 전략을 사용한다
- **리전 간 데이터 전송 비용**: 리전 간 데이터 전송은 $0.02/GB (같은 리전 내 AZ 간 $0.01/GB 대비 2배)

</details>

---

## Q2. Zero Trust 네트워크를 클라우드에서 구현하는 전략을 계층별로 설명하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경: 경계 보안의 한계

전통적인 **경계 보안(Castle-and-Moat)** 모델은 "방화벽 안쪽은 안전하다"고 가정한다. 하지만 공격자가 내부에 침입하면(내부자 위협, 피싱 등) 네트워크 내에서 자유롭게 이동(Lateral Movement)할 수 있다.

### Zero Trust 원칙

> "Never Trust, Always Verify" — 내부/외부를 구분하지 않고 모든 요청을 검증한다

**Zero Trust**는 2010년 Forrester Research의 John Kindervag가 제안한 보안 모델이다. NIST SP 800-207에서 공식적으로 정의했다.

### 계층별 구현

| 계층 | 구현 방법 | AWS 서비스 | 왜 필요한가? |
|------|----------|-----------|-------------|
| **ID/인증** | MFA 강제, 임시 자격증명(STS), RBAC | IAM, STS, SSO | 영구 비밀번호 대신 임시 토큰 사용. 탈취 시 피해 최소화 |
| **네트워크** | 마이크로세그멘테이션, PrivateLink | SG per 서비스, VPC Endpoint | 서비스별 SG로 최소 권한 통신만 허용 |
| **디바이스** | 디바이스 상태 기반 접근 제어 | Verified Access | 패치 미적용 디바이스의 접근 차단 |
| **애플리케이션** | mTLS, JWT 검증, API Gateway | Istio, API Gateway | 모든 서비스 간 통신에서 상호 인증 |
| **데이터** | 암호화(전송+저장), 토큰화 | KMS, ACM | 데이터가 유출되어도 암호화로 보호 |
| **모니터링** | 지속적 위협 탐지, 이상 행동 감지 | GuardDuty, CloudTrail | 침입 후 빠른 탐지. "예방에 실패해도 탐지에 성공" |

### 기존 경계 보안 vs Zero Trust

```
경계 보안 (Castle-and-Moat):
  [외부] ──방화벽──→ [내부: 신뢰 영역]
  → 내부 진입 후 자유로운 이동 (Lateral Movement 가능)
  → 한 번 인증하면 내부에서는 추가 검증 없음

Zero Trust:
  [모든 요청] → [인증] → [인가] → [암호화] → [감사]
  → 매 요청마다 "누구인가? 권한이 있는가? 정상적 행동인가?" 검증
  → 네트워크 위치(내부/외부)가 신뢰의 기준이 되지 않음
  → Istio mTLS STRICT 모드가 서비스 간 Zero Trust의 핵심 구현
```

</details>

---

## Q3. IPv4 고갈 문제와 클라우드에서의 단계별 대응 전략을 설명하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

**IPv4 주소 고갈**은 인터넷의 근본적 문제이다.

- IPv4 총 주소: 약 43억 개 (2^32 = 4,294,967,296)
- **IANA(Internet Assigned Numbers Authority)** 할당 완료: 2011년 2월 3일
- 각 지역 레지스트리(RIR)도 순차적으로 소진 (APNIC 2011년, RIPE 2012년, ARIN 2015년 등)
- 클라우드에서 VPC 확장, 컨테이너/서버리스 증가로 IP 소모 가속
- AWS는 2024년 2월부터 Public IPv4 주소에 시간당 $0.005 과금을 시작하여, IPv6 전환을 장려

### 단계별 대응 전략

```
[단기] Private IP + NAT Gateway
  → 인스턴스에 Public IP를 부여하지 않고, NAT GW의 EIP 1개로 인터넷 접근
  → 수백 대의 인스턴스가 Public IP 1개를 공유

[단기] VPC Endpoint / PrivateLink
  → AWS 서비스 트래픽을 인터넷 밖으로 보내지 않음
  → Public IP 자체가 불필요해지는 통신 경로 확보

[중기] IPv6 듀얼 스택
  → 기존 IPv4를 유지하면서 IPv6를 추가 (dual-stack)
  → VPC에 IPv6 CIDR 할당, 서브넷에 /64 IPv6 블록 추가
  → Egress-only IGW로 IPv6 아웃바운드 허용 (IPv6용 NAT 역할)

[중기] IPAM (IP Address Management)
  → AWS VPC IPAM으로 조직 내 모든 VPC의 IP 대역을 중앙 관리
  → IP 충돌 방지, 사용률 모니터링, 자동 할당

[장기] IPv6-only
  → 인스턴스에 IPv6만 할당 (IPv4 없음)
  → DNS64 + NAT64로 IPv4 서비스와 호환
    DNS64: IPv4만 지원하는 외부 서비스의 A 레코드를 합성 AAAA 레코드로 변환
    NAT64: IPv6 패킷을 IPv4로 변환하여 전달
  → EKS IPv6 모드, Lambda IPv6 지원 등 AWS 서비스의 IPv6 지원 확대
```

### IPv6 전환 시 고려사항

- Security Group/NACL에 IPv6 규칙을 **별도로** 추가해야 한다 (IPv4 규칙이 IPv6에 자동 적용되지 않음)
- 일부 3rd Party 서비스가 아직 IPv6를 지원하지 않을 수 있다 → DNS64/NAT64로 대응
- IPv6 주소는 128비트로 매우 길어(예: 2600:1f18:1:2::1) 운영 시 가독성이 떨어진다

</details>

---

## Q4. 네트워크 지연시간이 높을 때 체계적 분석 방법을 서술하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

"응답이 느리다"는 증상은 DNS, TCP 연결, TLS 핸드셰이크, 서버 처리, 데이터 전송 등 여러 구간에서 발생할 수 있다. 전체 응답 시간만 보면 어디가 병목인지 알 수 없으므로, **각 구간의 소요시간을 분리**하여 분석해야 한다.

### 지연시간 분해 분석

```bash
curl -w "DNS: %{time_namelookup}s\nTCP: %{time_connect}s\n\
TLS: %{time_appconnect}s\nFirst Byte: %{time_starttransfer}s\n\
Total: %{time_total}s\n" -o /dev/null -s https://api.example.com
```

| 구간 | 정상 범위 | 이상 시 원인 | 분석 방법 |
|------|----------|-------------|----------|
| DNS | <50ms | DNS 서버 지연, TTL 만료 후 재질의 | `dig +trace`로 각 DNS 서버 응답시간 확인 |
| TCP Connect | <100ms (같은 리전 <5ms) | 네트워크 경로 문제, SG/NACL 지연 | `traceroute`로 홉별 지연 확인 |
| TLS Handshake | <200ms | 인증서 체인이 긴 경우, OCSP 검증 지연 | `openssl s_client`로 인증서 체인 확인 |
| First Byte | <500ms | 서버 처리 지연, DB 쿼리 느림 | APM(X-Ray), 슬로 쿼리 로그 확인 |
| Total | <1s | 전체 구간 종합 | 위 각 구간의 합산 |

### 계층별 분석 도구

| 도구 | 분석 대상 | 언제 사용하는가? |
|------|----------|---------------|
| `traceroute / mtr` | 홉별 지연, 패킷 손실 | 네트워크 경로 문제 의심 시. mtr은 실시간 업데이트로 간헐적 문제 탐지 |
| VPC Flow Logs | 네트워크 레벨 패킷 수/크기 | REJECT 여부 확인, 비정상 트래픽 패턴 분석 |
| ALB Access Log | 요청/응답 시간 상세 | `target_processing_time` 필드로 서버 처리 시간 분리 |
| X-Ray | 애플리케이션 분산 트레이싱 | 마이크로서비스 간 각 구간의 소요시간 시각화 |
| CloudWatch | 네트워크 메트릭 트렌드 | 장기간 지연시간 추이, 특정 시간대 패턴 분석 |

### 개선 전략

- **DNS**: Route 53 Latency 기반 라우팅으로 가장 가까운 리전에서 응답
- **네트워크**: Global Accelerator로 AWS 백본 네트워크를 통해 전달 (공용 인터넷 구간 최소화)
- **TLS**: TLS 1.3 사용 (1-RTT Handshake로 TLS 지연 절반 감소), Session Resumption으로 재연결 시 Handshake 생략
- **애플리케이션**: 연결 풀링(DB 연결 재사용), 캐싱(Redis), 비동기 처리(SQS)

</details>

---

## Q5. MTU 이슈로 인한 통신 장애의 원인과 해결 방법을 설명하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

**MTU(Maximum Transmission Unit)**는 네트워크에서 한 번에 전송할 수 있는 패킷의 최대 크기(바이트)이다. MTU 이슈는 "작은 요청은 성공하는데 큰 데이터 전송은 실패"하는 특이한 증상을 보여, 원인을 파악하기 어렵다.

```
이더넷 기본 MTU: 1,500 bytes
VPN/터널 사용 시: 캡슐화 헤더가 추가되어 실효 MTU가 줄어든다
  IPsec VPN: 1,500 - 50~60(IPsec 헤더) = 1,440~1,450 bytes
  GRE 터널:  1,500 - 24(GRE 헤더)     = 1,476 bytes
```

### 증상

- **소규모 요청**(ping, 작은 API 호출): **정상** — 패킷이 MTU보다 작으므로
- **대규모 전송**(파일 다운로드, 큰 API 응답): **실패 또는 중단** — 패킷이 MTU를 초과하므로

### 원인: PMTUD 실패

```
Path MTU Discovery(PMTUD) 정상 동작:
  1. 발신자가 1,500B 패킷 + DF(Don't Fragment) 비트 설정하여 전송
  2. VPN 구간(MTU 1,440)에서 "패킷이 너무 크다"고 판단
  3. ICMP Type 3 Code 4 "Fragmentation Needed" 메시지를 발신자에게 반환
     → 메시지에 "MTU를 1,440으로 줄여라" 정보 포함
  4. 발신자가 패킷 크기를 1,440으로 줄여서 재전송 → 성공

PMTUD 실패 (MTU 블랙홀):
  1~2단계는 동일
  3. SG 또는 NACL에서 ICMP가 차단되어 있으면
     → "Fragmentation Needed" 메시지가 발신자에게 도달하지 못함
  4. 발신자는 패킷 크기를 줄여야 한다는 사실을 모르고 계속 큰 패킷을 전송
     → 패킷이 VPN 구간에서 계속 버려짐 → 통신 실패
     → 이것을 "PMTU 블랙홀"이라 한다
```

### 해결

| 방법 | 설명 | 적용 위치 |
|------|------|----------|
| **ICMP 허용** | SG/NACL에서 ICMP Type 3 (Destination Unreachable) 허용 | AWS SG/NACL |
| **TCP MSS Clamping** | VPN 장비에서 TCP 세그먼트 최대 크기(MSS)를 강제로 낮게 설정. PMTUD에 의존하지 않고 처음부터 작은 패킷 사용 | VPN 장비(Customer Gateway) |
| **MTU 수동 설정** | 인스턴스에서 `ip link set dev eth0 mtu 1400`으로 MTU를 낮춤 | EC2 인스턴스 |
| **Jumbo Frame 활용** | VPC 내부에서는 최대 9,001 bytes MTU 사용 가능. 대용량 내부 전송 성능 향상 | VPC 내부 통신만 (인터넷/VPN은 1,500 유지) |

</details>

---

## Q6. AWS Network Firewall을 활용한 중앙 집중식 트래픽 검사 아키텍처를 설계하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

VPC가 여러 개이고, 모든 VPC의 인터넷 트래픽을 **하나의 지점에서 검사**하고 싶을 때 필요하다. 각 VPC에 개별 방화벽을 두면 관리가 복잡하고 정책 일관성을 유지하기 어렵다.

**AWS Network Firewall**은 VPC 레벨의 관리형 방화벽 서비스로, Stateful/Stateless 규칙 엔진과 **Suricata** 호환 IDS/IPS 기능을 제공한다.

### 중앙 검사 아키텍처

```
[VPC-A] ─┐
[VPC-B] ─┤── TGW ── [Inspection VPC] ── TGW ── [IGW]
[VPC-C] ─┘               │
                   Network Firewall
                   (IDS/IPS, DPI)

동작:
  1. 모든 VPC의 인터넷 트래픽이 TGW를 거쳐 Inspection VPC로 전달
     (TGW Route Table에서 0.0.0.0/0 → Inspection VPC로 설정)
  2. Network Firewall이 트래픽 검사
  3. 허용된 트래픽만 IGW를 통해 인터넷으로 나감
```

### Network Firewall 규칙 계층

```
Stateless 규칙 (L3/L4):
  → 패킷 단위로 빠르게 필터링 (IP, 포트 기반)
  → 알려진 악성 IP 차단, 특정 포트 차단
  → 처리 순서: 우선순위 번호가 낮은 규칙부터 평가

Stateful 규칙 (L7):
  → Suricata 호환 규칙 엔진 사용
  → 도메인 기반 필터링: *.malware.com 접근 차단
  → TLS SNI(Server Name Indication) 검사: HTTPS 트래픽의 목적지 도메인 확인
  → IDS/IPS 시그니처 매칭: 알려진 공격 패턴 탐지/차단
```

**Suricata**란? 오픈소스 IDS/IPS 엔진이다. 네트워크 트래픽을 분석하여 악성 패턴(시그니처)을 탐지하고 차단한다. AWS Network Firewall은 Suricata 규칙 형식을 지원하므로, 커뮤니티에서 제공하는 수만 개의 규칙을 그대로 사용할 수 있다.

### 구현 시 고려사항

| 항목 | 설명 |
|------|------|
| 성능 | 트래픽에 따라 Firewall Endpoint 수를 AZ별로 조정 |
| 비용 | Endpoint 시간당 $0.395 + 데이터 처리 $0.065/GB ([AWS NF 요금](https://aws.amazon.com/network-firewall/pricing/)) |
| 가용성 | 각 AZ에 Firewall Endpoint를 배치하여 AZ 장애에도 검사 지속 |
| 로그 | Alert 로그 → S3/CloudWatch로 전송, 실시간 모니터링 |
| 우회 방지 | TGW RT에서 모든 트래픽이 Inspection VPC를 경유하도록 강제. 직접 IGW 경로가 없어야 함 |

</details>

---

## Q7. 대규모 트래픽(초당 100만 요청)을 처리하는 글로벌 네트워크 아키텍처를 설계하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

초당 100만 요청(1M RPS)을 단일 서버나 단일 리전으로 처리하는 것은 불가능하다. **CDN에서 캐싱으로 대부분의 트래픽을 흡수**하고, 나머지를 여러 리전에 분산하는 계층적 아키텍처가 필요하다.

### 글로벌 아키텍처

```
[전 세계 사용자]
      │
  [CloudFront (400+ Edge)]
  → 정적 콘텐츠 캐싱 (전체 트래픽의 80~90% 흡수)
  → 100만 RPS 중 ~90만이 Edge에서 처리, Origin에는 ~10만 RPS만 도달
      │
  [Route 53 Latency 기반]
  → 가장 가까운 리전으로 동적 요청 라우팅
      │
  ┌───┴────────┬────────────┐
  [서울 리전]   [버지니아]    [프랑크푸르트]
  NLB → ASG   NLB → ASG    NLB → ASG
```

### 계층별 최적화

| 계층 | 전략 | 처리 능력 | 근거 |
|------|------|----------|------|
| **CDN** | CloudFront 캐싱 + Origin Shield | 정적 트래픽 80~90% 흡수 | Edge 캐시 히트 시 1~5ms 응답 |
| **DNS** | Route 53 다중값 + Latency 라우팅 | 지역별 분산 | 최대 8개 IP 반환, 헬스체크 통과한 것만 |
| **LB** | NLB (수백만 RPS) + ALB (L7 라우팅) | AZ별 분산 | NLB: ~100µs 지연, ALB: 1~5ms 지연 |
| **서버** | ASG + Graviton 인스턴스 | 수평 확장 | Graviton3: x86 대비 ~25% 가성비 향상 |
| **DB** | DynamoDB Global Tables | 자동 확장 | 초당 수백만 RW, 용량 자동 조정 |
| **캐시** | ElastiCache Global Datastore | 읽기 부하 흡수 | 리전별 Reader로 밀리초 응답 |

### 핵심 설계 원칙

- **캐싱 극대화**: CDN(정적) + Redis(동적 데이터) + 브라우저 캐시 — 3계층 캐시로 Origin 부하 최소화
- **비동기 처리**: SQS/EventBridge로 동기 호출 최소화. 결제 완료 후 이메일 발송은 비동기로 처리하여 응답시간 단축
- **데이터 지역성**: 사용자 가까운 리전에서 데이터를 제공. DynamoDB Global Tables, ElastiCache Global Datastore 활용
- **Graceful Degradation**: 부하 초과 시 비핵심 기능(추천, 리뷰)을 일시 비활성화하여 핵심 기능(검색, 결제) 보호

</details>

---

## 참고문헌 (References)

- [AWS Well-Architected Framework - 보안 기둥](https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/welcome.html)
- [AWS Network Firewall 사용 설명서](https://docs.aws.amazon.com/network-firewall/latest/developerguide/what-is-aws-network-firewall.html)
- [AWS Network Firewall 요금](https://aws.amazon.com/network-firewall/pricing/)
- [NIST Zero Trust Architecture (SP 800-207)](https://csrc.nist.gov/publications/detail/sp/800-207/final)
- [Google SRE Book - Handling Overload](https://sre.google/sre-book/handling-overload/)
- [RFC 8200 - IPv6 사양](https://tools.ietf.org/html/rfc8200)
