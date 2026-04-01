# 네트워크 트러블슈팅

## 1. 등장 배경: 왜 체계적 트러블슈팅이 필요한가?

클라우드 네트워크에서 "통신이 안 된다"는 증상은 동일하지만, 원인은 수십 가지일 수 있다. OS 방화벽 설정, Security Group, NACL, Route Table, NAT Gateway, DNS — 어느 하나라도 잘못되면 통신이 실패한다.

물리적 데이터센터에서는 네트워크 장비에 직접 접근하여 패킷 캡처를 할 수 있었지만, 클라우드에서는 물리 인프라에 접근할 수 없다. 대신 AWS는 **VPC Flow Logs, Reachability Analyzer** 같은 도구를 제공한다. 이 도구들을 효과적으로 사용하려면, 네트워크 계층별로 체계적으로 점검하는 방법을 알아야 한다.

---

## 2. 체계적 점검 순서

네트워크 문제는 **안쪽(인스턴스)에서 바깥쪽(게이트웨이)으로** 계층별 점검한다. 가장 안쪽부터 확인하는 이유는, 바깥쪽 문제보다 안쪽 문제가 더 흔하고 확인이 빠르기 때문이다.

```
[1. 인스턴스 레벨]
  OS 방화벽(iptables/firewalld)이 포트를 차단하고 있지 않은가?
  서비스(nginx, mysql 등)가 해당 포트에서 리슨하고 있는가?
    ↓
[2. Security Group]
  인바운드/아웃바운드 규칙이 올바른가?
  SG 체이닝에서 참조 SG가 맞는가?
    ↓
[3. NACL]
  서브넷 레벨 허용/거부가 올바른가?
  Ephemeral Port(1024-65535) 아웃바운드가 허용되어 있는가?
    ↓
[4. Route Table]
  목적지에 대한 라우팅 경로가 존재하는가?
  IGW/NAT GW/TGW로의 라우트가 올바른가?
    ↓
[5. 게이트웨이]
  IGW가 VPC에 연결되어 있는가?
  NAT GW 상태가 Active인가? EIP가 연결되어 있는가?
  VPN/DX 터널 상태가 UP인가?
    ↓
[6. DNS]
  도메인 이름이 올바른 IP로 해석되는가?
  Route 53 레코드가 정확한가?
    ↓
[7. VPC Flow Logs]
  ACCEPT/REJECT 로그를 분석하여 어느 계층에서 차단되었는지 확인
    ↓
[8. 애플리케이션]
  TLS 인증서 문제, 타임아웃 설정, 프록시 설정
```

---

## 3. VPC Flow Logs

### 왜 필요한가?

Security Group과 NACL은 트래픽을 허용/차단하지만, "왜 차단되었는가"를 알려주지 않는다. VPC Flow Logs는 VPC 내 ENI를 통과하는 모든 트래픽의 메타데이터(소스/대상 IP, 포트, 프로토콜, 허용/거부 결과)를 기록한다.

### 로그 형식

```
VPC Flow Log 레코드 필드:
  version account-id interface-id
  srcaddr dstaddr srcport dstport
  protocol packets bytes start end
  action log-status

예시:
  2 123456789 eni-abc123
  10.0.1.50 10.0.2.100 49152 3306
  6 10 840 1620000000 1620000060
  ACCEPT OK

해석:
  ENI: eni-abc123
  소스: 10.0.1.50:49152 → 대상: 10.0.2.100:3306
  프로토콜: 6 = TCP (IANA 프로토콜 번호: 6=TCP, 17=UDP, 1=ICMP)
  결과: ACCEPT (허용됨)
  기간: 60초 동안 10 패킷, 840 바이트 전송
```

### Flow Log의 ACCEPT/REJECT 판정 기준

VPC Flow Logs의 action 필드가 ACCEPT 또는 REJECT인지는 **Security Group과 NACL의 평가 결과**에 의해 결정된다. 구체적으로:

1. 패킷이 ENI에 도달하면, **먼저 NACL**이 평가된다 (서브넷 레벨)
2. NACL을 통과하면, **Security Group**이 평가된다 (ENI 레벨)
3. 두 계층 모두 통과하면 ACCEPT, 어느 하나라도 차단하면 REJECT

```
Flow Log 분석 패턴:

  ACCEPT: SG와 NACL 모두 허용 → 정상 통신

  REJECT (인바운드): 두 가지 가능성
    가능성 1: SG 인바운드 규칙에 해당 소스/포트가 없어 차단
    가능성 2: NACL 인바운드 규칙에서 DENY에 매칭되어 차단
    → 구분 방법: SG를 확인 후 규칙이 있다면 NACL이 원인

  REJECT (아웃바운드):
    흔한 원인: NACL 아웃바운드에 Ephemeral Port(1024-65535) 미허용
    → SG는 Stateful이므로 아웃바운드를 자동 허용하지만,
      NACL은 Stateless이므로 아웃바운드도 명시적 허용 필요

  로그 없음: Flow Logs가 활성화되지 않았거나, 캡처 필터에서 제외됨
```

### 활성화 레벨

```
Flow Log 캡처 대상 (범위 선택):
  VPC 레벨:     VPC 내 모든 ENI 트래픽 → 전체 모니터링, 로그양 많음
  서브넷 레벨:  특정 서브넷 ENI 트래픽 → 특정 영역만 모니터링
  ENI 레벨:     특정 인스턴스 트래픽 → 특정 문제 디버깅 시

저장 대상:
  CloudWatch Logs: 실시간 분석 및 알림 설정 가능. 비용 $0.50/GB
  S3:              장기 저장에 적합. 비용 $0.25/GB. Athena로 SQL 쿼리 가능
  Kinesis Firehose: 실시간 스트리밍 분석 (ElasticSearch, Splunk 등으로 전달)
```

---

## 4. 주요 점검 명령어

### 연결성 확인

```bash
# DNS 확인 — 도메인이 올바른 IP로 해석되는가?
nslookup api.example.com
dig api.example.com +short

# TCP 연결 확인 — 해당 포트에 TCP 연결이 가능한가?
telnet db.example.com 3306
nc -zv db.example.com 3306        # -z: 데이터를 보내지 않고 연결만 확인

# HTTP 연결 확인 — HTTP 요청이 정상 응답하는가?
curl -v https://api.example.com/health    # -v: 상세 출력 (TLS, 헤더 등)
curl -o /dev/null -s -w "%{http_code}\n" https://api.example.com  # 상태 코드만

# 경로 추적 — 목적지까지 어떤 라우터를 경유하는가?
traceroute -n api.example.com     # -n: DNS 역조회 생략 (빠름)
mtr api.example.com               # traceroute + ping 통합, 실시간 업데이트
```

### 시스템 네트워크 상태

```bash
# 리슨 포트 확인 — 서비스가 해당 포트에서 대기 중인가?
ss -tlnp    # TCP 리슨 포트 (-t: TCP, -l: listen, -n: 숫자, -p: 프로세스명)
ss -ulnp    # UDP 리슨 포트

# 라우팅 테이블 — OS 레벨에서 어떤 경로로 패킷을 보내는가?
ip route show
route -n

# 인터페이스 정보 — IP 주소, MTU 등 확인
ip addr show
ifconfig

# 연결 상태 통계 — 현재 활성 연결 수
ss -s       # 소켓 통계 요약
netstat -an | grep ESTABLISHED | wc -l  # ESTABLISHED 상태 연결 수
```

---

## 5. 흔한 문제와 해결

### Private 서브넷 인터넷 접근 불가

```
점검 순서 (안쪽에서 바깥쪽으로):
  1. Route Table: 0.0.0.0/0 → NAT GW 라우트가 존재하는가?
  2. NAT GW 배치: NAT GW가 Public Subnet에 있는가? (Private에 배치하면 동작 안 함)
  3. NAT GW 상태: 상태가 "Available"인가? EIP가 연결되어 있는가?
  4. NAT GW의 서브넷 Route Table: 해당 Public Subnet에 0.0.0.0/0 → IGW 라우트가 있는가?
  5. SG: 아웃바운드에 TCP 443(HTTPS) 허용이 있는가?
  6. NACL: 아웃바운드 허용 + 인바운드 Ephemeral Port(1024-65535) 허용이 있는가?

가장 흔한 원인 Top 3:
  1. NAT GW 라우트가 Route Table에 누락됨
  2. NAT GW가 Private Subnet에 잘못 배치됨 (Public Subnet에 있어야 함)
  3. NACL 아웃바운드 또는 인바운드 Ephemeral Port 미허용
```

### Cross-AZ 통신 문제

```
VPC 내부 통신 실패 시:
  1. SG 인바운드: 소스 SG 또는 CIDR이 허용되어 있는가?
  2. NACL: 양쪽 서브넷의 인바운드/아웃바운드 규칙 확인
  3. Route Table: local 라우트 (10.0.0.0/16 → local) 존재하는가?
     → VPC 생성 시 자동으로 추가되며, 삭제 불가. 누락될 수 없음.
     → local 라우트가 있는데 통신이 안 되면 SG 또는 NACL이 원인
  4. VPC Flow Logs: REJECT 여부 확인하여 차단 지점 파악
```

---

## 6. 지연시간 분석

### 왜 지연시간을 구간별로 분해하는가?

"응답이 느리다"는 증상의 원인은 DNS, TCP 연결, TLS 핸드셰이크, 서버 처리 등 여러 구간에 걸칠 수 있다. 각 구간의 소요시간을 분리하여 병목 지점을 식별해야 한다.

### 지연시간 측정 방법

| 도구 | 측정 대상 | 사용 시나리오 |
|------|----------|-------------|
| `ping` | ICMP RTT (왕복 시간) | 기본 연결성 + 네트워크 지연 측정 |
| `traceroute` | 홉별 지연 | 어느 라우터 구간에서 지연이 발생하는가? |
| `mtr` | 실시간 경로 분석 (traceroute + ping) | 간헐적 패킷 손실이나 지연 변동 탐지 |
| `curl -w` | HTTP 요청의 각 단계별 시간 | DNS/연결/TLS/서버 처리 시간 구분 |
| CloudWatch | 네트워크 메트릭 | 장기 트렌드 분석 |

### curl 응답 시간 분석

```bash
curl -w "\
  DNS:        %{time_namelookup}s\n\
  TCP 연결:    %{time_connect}s\n\
  TLS:        %{time_appconnect}s\n\
  첫 바이트:   %{time_starttransfer}s\n\
  총 시간:     %{time_total}s\n" \
  -o /dev/null -s https://api.example.com

# 출력 예시:
#   DNS:        0.012s    ← DNS 해석에 12ms. 50ms 이상이면 DNS 서버 문제 의심
#   TCP 연결:    0.045s    ← TCP 3-Way Handshake. 같은 리전이면 보통 1~5ms
#   TLS:        0.120s    ← TLS Handshake. 200ms 이상이면 인증서 체인 길이나 OCSP 검증 문제 의심
#   첫 바이트:   0.250s    ← 서버가 요청을 처리하고 첫 바이트를 반환할 때까지. 서버 로직이나 DB 쿼리 지연
#   총 시간:     0.300s

# 각 구간 소요시간 계산:
#   DNS = 12ms
#   TCP = 45 - 12 = 33ms (네트워크 지연)
#   TLS = 120 - 45 = 75ms (TLS 핸드셰이크)
#   서버 = 250 - 120 = 130ms (애플리케이션 처리)
#   전송 = 300 - 250 = 50ms (응답 데이터 전송)
```

---

## 7. MTU 이슈

### MTU란?

**MTU(Maximum Transmission Unit)**는 한 번에 전송할 수 있는 패킷의 최대 크기(바이트)이다. 이더넷의 기본 MTU는 1,500 bytes이다.

패킷이 MTU보다 크면 분할(Fragmentation)하거나 전송이 실패한다. VPN 터널 등 캡슐화 구간에서는 헤더가 추가되어 실효 MTU가 줄어든다.

```
MTU 크기와 캡슐화 오버헤드:
  이더넷 기본 MTU: 1,500 bytes
  IPsec VPN:      1,500 - 50~60(IPsec 헤더) = 1,440~1,450 bytes
  GRE 터널:       1,500 - 24(GRE 헤더) = 1,476 bytes

Path MTU Discovery (PMTUD):
  TCP/IP 프로토콜이 목적지까지의 경로에서 가장 작은 MTU를 자동으로 찾는 메커니즘이다.

  동작:
  1. 발신자가 큰 패킷(1500B)에 DF(Don't Fragment) 비트를 설정하여 전송
  2. 경로 중 MTU가 1440인 VPN 구간 도달
  3. 해당 라우터: "이 패킷은 1440B보다 크고 분할 금지이므로 전달 불가"
     → ICMP Type 3 Code 4 "Fragmentation Needed" 메시지를 발신자에게 반환
  4. 발신자: ICMP 메시지에서 적절한 MTU 값을 읽고 패킷 크기를 줄여서 재전송

  문제: SG나 NACL에서 ICMP를 차단하면 이 ICMP 메시지가 발신자에게 도달하지 않는다
  → 발신자는 패킷 크기를 줄여야 한다는 사실을 모르고 계속 큰 패킷을 보냄
  → 패킷 블랙홀 발생: 작은 요청(ping, 작은 API)은 성공하지만, 큰 응답은 실패

해결:
  1. ICMP Type 3 (Destination Unreachable) 허용 — SG/NACL에서
  2. TCP MSS Clamping — VPN 장비에서 TCP 세그먼트 최대 크기를 강제 설정
  3. 인스턴스에서 MTU 수동 설정: ip link set dev eth0 mtu 1400

Jumbo Frame:
  VPC 내부: 최대 9,001 bytes MTU 지원
  → 대용량 데이터 전송(예: DB 복제) 시 성능 향상 (패킷 수 감소)
  인터넷/VPN: 반드시 1,500 bytes MTU 유지 (경로 중 지원하지 않는 장비 존재)
```

---

## 8. 트러블슈팅 체크리스트

| 순번 | 점검 항목 | 확인 방법 | 흔한 실수 |
|------|---------|----------|----------|
| 1 | 서비스 리슨 여부 | `ss -tlnp` | 서비스가 0.0.0.0이 아닌 127.0.0.1에만 바인딩 |
| 2 | OS 방화벽 | `iptables -L` / `ufw status` | Amazon Linux에서 firewalld가 활성화된 경우 |
| 3 | SG 인바운드 | AWS 콘솔 / CLI | 소스 SG ID를 잘못 지정 |
| 4 | SG 아웃바운드 | AWS 콘솔 / CLI | 기본 "All Traffic" 규칙 삭제 후 필요한 규칙 미추가 |
| 5 | NACL 인바운드 | AWS 콘솔 (규칙 순서 확인) | DENY 규칙이 ALLOW보다 앞에 위치 |
| 6 | NACL 아웃바운드 | Ephemeral Port 포함 확인 | 1024-65535 미허용 |
| 7 | Route Table | 대상별 라우트 존재 확인 | NAT GW 라우트 누락 |
| 8 | NAT GW / IGW | 상태, 서브넷 배치 확인 | NAT GW를 Private 서브넷에 배치 |
| 9 | DNS 해석 | `dig` / `nslookup` | Private Hosted Zone 미연결 |
| 10 | VPC Flow Logs | REJECT 레코드 분석 | Flow Logs 미활성화 |

---

## 실무 팁

- VPC Flow Logs 비용: CloudWatch Logs 수집 $0.50/GB, S3 직접 전송 시 $0.25/GB로 절감 가능 ([AWS Flow Logs 문서](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs.html))
- Athena로 S3에 저장된 Flow Logs를 SQL로 쿼리하면, "지난 1시간 동안 10.0.2.100:3306으로의 REJECT 건수"를 바로 분석할 수 있다
- `traceroute`는 ICMP를 사용하므로 SG에서 ICMP가 차단된 경우 결과가 불완전하다. `traceroute -T`(TCP 모드) 사용을 권장
- **Reachability Analyzer**(AWS)를 사용하면 두 엔드포인트 간 경로를 GUI로 분석할 수 있다. SG, NACL, Route Table을 종합적으로 검사하여 차단 지점을 보여준다.

### 클라우드별 트러블슈팅 도구 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| **Flow Logs** | VPC Flow Logs | VPC Flow Logs | NSG Flow Logs |
| **경로 분석** | Reachability Analyzer | Connectivity Tests | Network Watcher |
| **트래픽 미러링** | Traffic Mirroring | Packet Mirroring | Network Watcher |

---

## 참고문헌 (References)

- [AWS VPC Flow Logs 사용 설명서](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs.html)
- [AWS Reachability Analyzer 문서](https://docs.aws.amazon.com/vpc/latest/reachability/what-is-reachability-analyzer.html)
- [AWS MTU 가이드](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html)
- [Google Cloud VPC Flow Logs](https://cloud.google.com/vpc/docs/using-flow-logs)
- [Azure Network Watcher 문서](https://learn.microsoft.com/ko-kr/azure/network-watcher/network-watcher-monitoring-overview)
- [Google SRE Book - Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/)
