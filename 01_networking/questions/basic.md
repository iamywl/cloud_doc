# 네트워킹 초급 문제

> VPC, 서브넷, Security Group, NACL, DNS 등 기본 개념을 점검하는 문제입니다.

---

## Q1. VPC의 CIDR 블록 `10.0.0.0/16`에서 사용 가능한 IP 주소 수와, /24 서브넷에서 실제 사용 가능한 IP 수를 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### CIDR 계산

**CIDR(Classless Inter-Domain Routing)**은 IP 주소 범위를 표기하는 방법이다. `/` 뒤의 숫자는 네트워크 비트 수를 뜻하며, 나머지 비트가 호스트(개별 IP)에 할당된다.

- `/16`: 32 - 16 = 16비트가 호스트용 → 2^16 = **65,536개** IP
- `/24`: 32 - 24 = 8비트가 호스트용 → 2^8 = **256개** IP

### AWS 예약 IP (서브넷당 5개)

AWS는 모든 서브넷에서 VPC 인프라 운영을 위해 5개의 IP를 예약한다.

| 주소 | 용도 |
|------|------|
| `.0` | 네트워크 주소 — IP 표준에서 네트워크 자체를 식별하는 주소 |
| `.1` | VPC 라우터 — 서브넷 간 트래픽을 라우팅하는 가상 라우터 |
| `.2` | DNS 서버 — VPC 내 인스턴스가 사용하는 Amazon DNS(AmazonProvidedDNS) |
| `.3` | 향후 사용 예약 — AWS가 미래 기능을 위해 보유 |
| `.255` | 브로드캐스트 — VPC에서 브로드캐스트를 지원하지 않지만 IP 표준에 따라 예약 |

따라서 `/24` 서브넷 실제 사용 가능 IP: 256 - 5 = **251개**

</details>

---

## Q2. Public Subnet과 Private Subnet의 차이를 Route Table 관점에서 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

서브넷의 "유형"은 서브넷 자체의 속성이 아니라, **연결된 Route Table에 어떤 라우팅 규칙이 있느냐**에 의해 결정된다.

**Route Table**이란 "목적지 IP별로 패킷을 어디로 전달할 것인가"를 정의한 규칙표이다. 서브넷마다 하나의 Route Table이 연결된다.

| 유형 | Route Table 핵심 규칙 | 인터넷 접근 | 설명 |
|------|---------------------|-----------|------|
| **Public** | `0.0.0.0/0 → IGW` | 양방향 (인바운드 + 아웃바운드) | IGW(Internet Gateway)를 통해 인터넷과 직접 통신 |
| **Private** | `0.0.0.0/0 → NAT GW` | 아웃바운드만 | NAT Gateway를 통해 나가는 것만 가능, 외부에서 접근 불가 |
| **Isolated** | 인터넷 라우트 없음 | 불가 | VPC 내부 통신만 가능 |

- **IGW(Internet Gateway)**: VPC와 인터넷 사이의 게이트웨이. 양방향 통신을 허용한다.
- **NAT GW(NAT Gateway)**: Private 인스턴스의 사설 IP를 공인 IP로 변환하여 아웃바운드만 허용. 외부에서 먼저 연결을 시작할 수 없다.
- Public Subnet의 인스턴스는 **Public IP 또는 Elastic IP**가 필요하다 (없으면 IGW가 있어도 인터넷 접근 불가)
- Private Subnet은 NAT Gateway를 통해 소프트웨어 패치 등 아웃바운드만 허용한다
- DB 서브넷은 Isolated로 구성하여 인터넷 접근을 완전히 차단한다

</details>

---

## Q3. Internet Gateway(IGW)와 NAT Gateway의 역할 차이를 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

| 구분 | Internet Gateway | NAT Gateway |
|------|-----------------|-------------|
| **역할** | VPC ↔ 인터넷 양방향 통신 | Private → 인터넷 아웃바운드만 |
| **배치** | VPC에 연결 (VPC당 1개) | Public Subnet에 배치 |
| **대상** | Public Subnet 인스턴스 | Private Subnet 인스턴스 |
| **비용** | 무료 | 시간당 $0.045 + 데이터 처리 $0.045/GB |
| **고가용성** | AWS 자동 관리 (다중 AZ) | AZ 범위 내에서 고가용 (AZ별 1개 권장) |

**NAT(Network Address Translation)**이란 사설 IP 주소를 공인 IP 주소로 변환하는 기술이다. NAT Gateway는 Private 인스턴스(예: 10.0.11.50)가 인터넷에 요청을 보낼 때, 소스 IP를 NAT GW의 EIP(예: 54.x.x.x)로 변환한다. 응답은 NAT GW가 원래 인스턴스로 전달한다. 외부에서 먼저 연결을 시작하는 것은 불가능하다.

**NAT Gateway 비용 절감 팁**: VPC Endpoint(S3, DynamoDB용 Gateway Endpoint는 무료)를 사용하여 AWS 서비스 트래픽을 NAT GW 대신 프라이빗 경로로 전환한다. S3 전송이 월 1TB라면 NAT GW 경유 시 데이터 처리비만 $45/월 발생.

</details>

---

## Q4. Security Group의 Stateful 특성을 TCP 연결 추적 관점에서 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

**Stateful**이란 Security Group이 내부에 **연결 추적 테이블(Connection Tracking Table)**을 유지하여, 인바운드로 허용된 트래픽의 응답은 아웃바운드 규칙에 관계없이 자동 허용한다는 뜻이다.

```
동작 원리: SG 인바운드에 TCP 443만 허용

  [1단계] 클라이언트:49152 → 서버:443  SYN 패킷
    → SG 인바운드 규칙에 TCP 443 허용 → ✅ 통과
    → 연결 추적 테이블에 기록: {클라이언트:49152 ↔ 서버:443, TCP}

  [2단계] 서버:443 → 클라이언트:49152  SYN-ACK 패킷
    → SG가 연결 추적 테이블에서 매칭되는 세션 발견
    → 아웃바운드 규칙을 검사하지 않고 → ✅ 자동 허용

  [3단계] 클라이언트 → 서버  ACK
    → 연결 추적 테이블에 이미 기록됨 → ✅ 자동 허용

  핵심: 아웃바운드 규칙에 49152를 명시하지 않아도 응답 가능
       연결 추적 테이블에서 세션이 존재하는 한, 해당 세션의 패킷은 양방향 허용
```

반면 **NACL은 Stateless**이므로 연결 추적 테이블이 없다. 인바운드/아웃바운드 각각에 명시적으로 규칙이 있어야 통신이 가능하다.

</details>

---

## Q5. NACL에서 Ephemeral Port를 허용해야 하는 이유를 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

NACL은 **Stateless**이므로, 인바운드로 들어온 요청의 응답 트래픽도 아웃바운드에서 별도로 허용해야 한다.

**Ephemeral Port(임시 포트)**란 클라이언트가 서버에 TCP 연결을 시작할 때, OS가 자동으로 할당하는 출발지 포트이다. 서버의 응답은 이 임시 포트로 돌아온다.

```
클라이언트가 웹 서버(443)에 접속할 때:
  요청: 클라이언트:49152 → 서버:443
  응답: 서버:443 → 클라이언트:49152

  NACL 아웃바운드에 Ephemeral Port(1024-65535) 미허용 시
  → 서버의 응답 패킷(목적지: 49152)이 아웃바운드에서 차단됨
  → TCP Handshake가 완료되지 않아 통신 실패
```

**Ephemeral Port 범위가 1024-65535인 이유**: OS마다 사용하는 임시 포트 범위가 다르다(Linux: 32768~60999, Windows: 49152~65535). 모든 OS를 커버하기 위해 1024~65535 전체를 허용하는 것이 안전하다.

NACL 아웃바운드에 반드시 **TCP 1024-65535 → 0.0.0.0/0** 규칙을 추가해야 한다.

</details>

---

## Q6. DNS 질의가 해석되는 순서를 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### DNS 질의 흐름 (6단계)

**DNS(Domain Name System)**는 도메인 이름(www.example.com)을 IP 주소(93.184.216.34)로 변환하는 분산 시스템이다.

1. **브라우저 캐시** 확인 — 이전에 접속한 결과가 남아있으면 바로 사용
2. **OS 캐시** (hosts 파일 포함) 확인 — OS 레벨의 DNS 캐시 조회
3. **Recursive Resolver**(ISP DNS 서버 또는 8.8.8.8 같은 공용 DNS)에 질의 — "끝까지 찾아서 최종 답을 달라"고 요청
4. **Root Name Server** → `.com` TLD 서버 안내 — 전 세계 13개 Root 서버 클러스터가 최상위 도메인을 안내
5. **TLD Name Server** → `example.com` Authoritative 서버 안내 — .com을 관리하는 서버가 해당 도메인의 네임서버를 안내
6. **Authoritative Name Server** → 최종 IP 주소 응답 — 도메인 소유자가 설정한 실제 IP 반환

각 단계에서 **TTL**(Time to Live)에 따라 캐싱이 발생한다. TTL이 길면 DNS 부하는 줄지만, DNS 변경 시 이전 IP를 캐시하고 있는 클라이언트가 많아져 전파가 느려진다.

</details>

---

## Q7. Route 53의 장애조치(Failover) 라우팅 정책의 동작 방식을 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### Failover 라우팅

**Route 53**은 AWS의 관리형 DNS 서비스이다. **Failover 라우팅**은 Primary 서버에 장애가 발생하면 자동으로 Secondary(백업) 서버의 IP를 DNS 응답으로 반환하는 정책이다.

```
정상 상태:
  DNS 질의 → Primary 레코드 (서울 리전 ALB IP) 응답

Primary 장애 시:
  Route 53 헬스체커가 3회 연속 실패 감지
  → Primary 레코드 비활성화
  → DNS 질의 시 Secondary 레코드 (도쿄 리전 ALB IP) 응답

Primary 복구 시:
  헬스체크 성공 감지
  → Primary 레코드 재활성화
  → Primary 응답 재개
```

- Active-Standby 구성의 DR(재해복구)에 사용한다
- 헬스체크 간격: 기본 30초, Fast 10초 (추가 비용 $0.75/월)
- TTL 설정이 짧을수록(예: 60초) 장애 전환이 빠르지만, DNS 질의 빈도가 증가하여 DNS 부하/비용이 늘어남
- 이미 캐싱된 클라이언트는 기존 TTL이 만료될 때까지 이전 IP로 접속 — 이것이 "마이그레이션 전에 TTL을 미리 낮추라"는 이유

</details>

---

## Q8. VPC Endpoint의 Gateway 유형과 Interface 유형의 차이를 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

**VPC Endpoint**는 인터넷을 거치지 않고 AWS 내부 네트워크를 통해 AWS 서비스에 접근하는 통로이다.

| 구분 | Gateway Endpoint | Interface Endpoint |
|------|-----------------|-------------------|
| **지원 서비스** | S3, DynamoDB만 | 대부분 AWS 서비스 (ECR, CloudWatch, SQS 등) |
| **구현 방식** | Route Table에 Prefix List 경로를 추가. 해당 서비스 트래픽이 자동으로 VPC 내부로 라우팅 | 서브넷에 ENI(Elastic Network Interface, 가상 네트워크 카드)를 생성. 이 ENI의 프라이빗 IP로 서비스에 접근 |
| **비용** | 무료 | 시간당 $0.01/ENI + 데이터 $0.01/GB |
| **접근 방식** | 라우팅 기반 (기존 코드 변경 불필요) | Private DNS 활성화 시 기존 서비스 엔드포인트 URL이 자동으로 VPC Endpoint로 해석 |
| **보안** | VPC Endpoint Policy | SG + Endpoint Policy |

**실무 우선 적용**: S3와 DynamoDB는 Gateway Endpoint(**무료**)를 반드시 설정하여 NAT GW 비용을 절감한다. 예를 들어 월 1TB S3 트래픽이 NAT GW를 거치면 데이터 처리비 $45가 발생하지만, Gateway Endpoint를 사용하면 $0이다.

</details>

---

## Q9. 하나의 VPC에 서브넷을 최소 2개 AZ에 배치해야 하는 이유를 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### 고가용성 확보

**AZ(Availability Zone)**는 AWS 리전 내에서 물리적으로 분리된 데이터센터 그룹이다. 각 AZ는 독립된 전원, 냉각, 네트워킹을 가지며, 하나의 AZ에서 전력 장애나 네트워크 장애가 발생해도 다른 AZ는 영향을 받지 않도록 설계되어 있다. 같은 리전의 AZ 간 거리는 수십 km로 유지되며, 전용 광섬유로 연결되어 AZ 간 지연시간은 1~2ms 이하이다.

```
단일 AZ 배치:
  AZ-a 장애 → 전체 서비스 중단 ❌

멀티 AZ 배치:
  AZ-a 장애 → AZ-b에서 서비스 지속 ✅
```

- ALB는 최소 2개 AZ의 서브넷을 요구한다 (1개 AZ만 지정하면 생성 불가)
- RDS Multi-AZ는 자동으로 다른 AZ에 Standby 인스턴스를 배치하여, Primary 장애 시 60~120초 내 자동 Failover
- ASG(Auto Scaling Group)는 여러 AZ에 인스턴스를 균등 분산 배치한다
- AWS SLA(99.99% 가용성)를 충족하려면 멀티 AZ 구성이 필수이다

</details>

---

## Q10. SG 체이닝(참조 기반 규칙)의 장점을 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### SG 체이닝이란?

SG 인바운드 규칙의 소스에 IP 대역 대신 **다른 SG의 ID**를 지정하는 방식이다. AWS가 해당 SG에 연결된 모든 ENI의 IP를 자동으로 매칭한다.

```
예시:
  App-SG 인바운드: ALB-SG → TCP 8080   (ALB-SG에 속한 모든 ENI에서만 접근 가능)
  DB-SG 인바운드:  App-SG → TCP 3306   (App-SG에 속한 모든 ENI에서만 접근 가능)
```

### 장점

| 장점 | 설명 |
|------|------|
| **자동 반영** | ALB IP 변경, 인스턴스 추가/제거 시 규칙 수정 불필요. SG에 속한 ENI 목록이 자동 업데이트 |
| **유지보수 간소화** | IP 주소를 일일이 관리할 필요 없음. Auto Scaling으로 인스턴스가 수시로 교체되어도 무관 |
| **보안 강화** | 해당 SG에 속한 리소스만 접근 가능. 실수로 다른 IP를 허용하는 위험 감소 |
| **마이크로세그멘테이션** | 서비스별 SG 분리로 최소 권한 구현. "App 서버만 DB에 접근" 같은 세밀한 제어 가능 |

IP 기반 규칙은 인스턴스가 교체될 때마다 수정해야 하지만, SG 참조는 자동으로 반영된다.

</details>

---

## 참고문헌 (References)

- [AWS VPC 사용 설명서](https://docs.aws.amazon.com/vpc/latest/userguide/what-is-amazon-vpc.html)
- [AWS Security Group 사용 설명서](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html)
- [AWS Route 53 개발자 가이드](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/Welcome.html)
- [AWS VPC 요금](https://aws.amazon.com/vpc/pricing/)
- [RFC 1918 - 사설 인터넷 주소 할당](https://tools.ietf.org/html/rfc1918)
