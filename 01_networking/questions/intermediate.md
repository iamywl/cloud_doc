# 네트워킹 중급 문제

> 로드밸런서, VPN, Direct Connect, 서비스메시 등 심화 개념을 점검하는 문제입니다.

---

## Q1. ALB와 NLB의 차이를 설명하고, 각각 적합한 사용 사례를 서술하시오. `중급`

<details>
<summary>답안 보기</summary>

**ALB(Application Load Balancer)**는 OSI Layer 7(HTTP/HTTPS)에서 동작하여 요청의 URL, 헤더, 쿠키 등을 분석한다. **NLB(Network Load Balancer)**는 OSI Layer 4(TCP/UDP)에서 동작하여 IP와 포트 번호만으로 분배한다.

| 구분 | ALB | NLB |
|------|-----|-----|
| **OSI 계층** | L7 (HTTP/HTTPS) | L4 (TCP/UDP) |
| **라우팅** | Path, Host, Header 기반 | IP + Port 기반 |
| **성능** | 수만 RPS (HTTP 파싱 오버헤드) | 수백만 RPS (패킷 내용을 파싱하지 않으므로) |
| **고정 IP** | 불가 (DNS 이름만 제공) | Elastic IP 할당 가능 |
| **SSL** | Termination (ALB에서 복호화) | Passthrough 가능 (암호화 내용을 보지 않고 전달) |
| **클라이언트 IP** | X-Forwarded-For 헤더에 기록 | 직접 보존 (원본 IP 그대로 서버에 전달) |

**ALB 적합**: REST API 마이크로서비스(Path 기반 라우팅), A/B 테스트(헤더 기반), WebSocket, 멀티 도메인 서비스

**NLB 적합**: 게임 서버(UDP 프로토콜 필수), gRPC/HTTP2(TLS Passthrough), IoT MQTT(수백만 동시 연결), 고정 IP 필수 환경(방화벽 허용목록), 초저지연 금융 시스템(~100µs 추가 지연)

**DSR(Direct Server Return)**: NLB는 응답 트래픽이 로드밸런서를 우회하여 클라이언트에게 직접 전달되는 DSR과 유사한 방식으로 동작할 수 있다. 이로 인해 LB의 대역폭 병목이 줄어 처리량이 높다.

</details>

---

## Q2. SSL Termination, SSL Passthrough, SSL Re-encryption의 차이를 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

**SSL/TLS**는 네트워크 통신을 암호화하는 프로토콜이다. 로드밸런서에서 TLS를 어떻게 처리하느냐에 따라 3가지 방식이 있다.

```
SSL Termination:
  [Client] ──HTTPS──→ [LB] ──HTTP──→ [Server]
  동작: LB가 TLS를 복호화하고, 서버에는 평문 HTTP로 전달
  장점: 서버의 TLS 연산 부하 제거, 인증서를 LB에서만 관리
  단점: LB-서버 구간 비암호화 (VPC 내부라 일반적으로 수용)

SSL Passthrough:
  [Client] ──TLS──→ [LB] ──TLS──→ [Server]
  동작: LB는 암호화 내용을 열어보지 않고 서버에 그대로 전달
  장점: End-to-End 암호화, LB가 데이터를 볼 수 없어 보안 강화
  단점: LB가 HTTP 내용을 모르므로 L7 라우팅(경로/헤더 기반 분배) 불가

SSL Re-encryption:
  [Client] ──HTTPS──→ [LB] ──HTTPS──→ [Server]
  동작: LB에서 복호화(L7 라우팅 수행) 후, 서버에 다시 HTTPS로 암호화 전달
  장점: L7 기능 활용 + 전 구간 암호화
  단점: TLS Handshake가 2번 발생하여 지연 증가
```

금융/의료 등 규정 준수가 필요한 환경에서는 Re-encryption 또는 Passthrough를 사용한다. LB-서버 구간도 암호화해야 한다면 Re-encryption, L7 기능이 불필요하면 Passthrough가 적합하다.

</details>

---

## Q3. VPN과 Direct Connect를 비교하고, 하이브리드 구성 모범 사례를 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

**Site-to-Site VPN**은 인터넷 위에 IPsec 암호화 터널을 만드는 방식이다. **Direct Connect(DX)**는 AWS와 고객 데이터센터를 물리적 전용 회선으로 연결하는 방식이다.

| 구분 | Site-to-Site VPN | Direct Connect |
|------|-----------------|----------------|
| **연결** | 인터넷 위 IPsec 암호화 터널 | 물리적 전용 광섬유 회선 |
| **구축 기간** | 수 분~수 시간 | 수 주~수 개월 |
| **대역폭** | 터널당 최대 1.25 Gbps (하드 리밋) | 1/10/100 Gbps |
| **지연** | 인터넷 의존 (변동 있음) | 전용선이므로 안정적이고 낮음 |
| **비용** | 저렴 (VPN 연결당 $0.05/hr) | 고가 (포트 시간당 + 회선비) |
| **암호화** | IPsec 기본 제공 | 별도 설정 필요 (MACsec 또는 VPN over DX) |

### 하이브리드 모범 사례

```
Primary: Direct Connect (안정성, 대역폭)
Backup:  VPN (빠른 구축, 저비용)

BGP 우선순위 제어:
  DX: AS Path 짧음 → BGP가 우선 선택
  VPN: AS Path Prepend로 ASN을 반복 추가하여 경로를 의도적으로 길게 설정 → 백업
  → DX 장애 시 BGP가 DX 경로를 철회하고 VPN 경로만 남음 → 자동 전환

BFD(Bidirectional Forwarding Detection) 활성화:
  → 50~300ms 간격으로 연결 상태를 감시하는 프로토콜
  → 기본 BGP만 사용하면 장애 감지에 최대 90초 소요
  → BFD 활성화 시 수 초 이내에 감지하여 BGP에 통보 → 빠른 경로 전환
```

**AS Path Prepend**란? BGP에서 경로의 우선순위를 낮추기 위해 자신의 ASN을 경로에 반복 추가하는 기법이다. BGP는 AS Path가 짧은 경로를 우선하므로, ASN을 3번 반복하면 "3배 먼 경로"로 인식되어 다른 짧은 경로(DX)가 우선된다.

</details>

---

## Q4. Transit Gateway의 역할과 VPC Peering 대비 장점을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### Transit Gateway란?

**Transit Gateway(TGW)**는 여러 VPC와 온프레미스를 **허브-스포크** 토폴로지로 연결하는 중앙 라우팅 허브이다. 모든 VPC를 TGW에 연결하면, TGW가 중간에서 트래픽을 라우팅한다.

### VPC Peering의 한계

**VPC Peering**은 두 VPC를 1:1로 직접 연결하는 방식이다.

- N개 VPC 풀 메시 연결: **N(N-1)/2** 개 Peering 필요 (10개 VPC = 45개, 20개 = 190개)
- **전이적 라우팅 불가**: A↔B, B↔C를 Peering해도 A↔C는 통신 불가. A→C 통신이 필요하면 별도 A↔C Peering을 만들어야 한다

### TGW 장점

| 장점 | 설명 |
|------|------|
| 단순한 연결 | N개 VPC → N개 TGW Attachment만 필요 (Peering 대비 연결 수 대폭 감소) |
| 전이적 라우팅 | TGW를 경유하여 모든 연결된 VPC 간 통신 가능 |
| 세그멘테이션 | Route Table 분리로 "Prod는 Dev에 접근 불가" 같은 네트워크 격리 구현 |
| 통합 관리 | VPC, VPN, DX를 하나의 허브에서 관리 |
| 멀티캐스트 | VPC 간 멀티캐스트 통신 지원 (VPC Peering은 미지원) |

**도입 시점**: VPC가 3개 이상이거나 온프레미스와 다수 VPC 연결이 필요할 때. VPC 2개만 연결하면 Peering이 더 단순하고 비용 효율적이다.

</details>

---

## Q5. CDN의 Cache Invalidation 전략 4가지를 비교하시오. `중급`

<details>
<summary>답안 보기</summary>

**Cache Invalidation(캐시 무효화)**이란 CDN Edge에 캐싱된 구버전 콘텐츠를 새 버전으로 교체하는 방법이다. CDN의 근본 문제는 "원본이 변경되었는데 복사본은 아직 구버전"인 상황이다.

| 전략 | 메커니즘 | 비용 | 반영 속도 | 적합한 상황 |
|------|---------|------|----------|-----------|
| **TTL 기반** | `Cache-Control: max-age=3600` 설정. 설정 시간 후 자동 만료 | 무료 | TTL 만료 후 | 변경이 드문 콘텐츠 |
| **Cache Busting** | 파일명에 내용의 해시를 포함 (`app.3f2a1b.js`). 내용이 바뀌면 파일명이 바뀌므로 CDN에서는 새 URL로 인식 | 무료 | 즉시 | 정적 자산(JS/CSS/이미지) 배포 |
| **Path 무효화** | CloudFront API(`CreateInvalidation`)를 호출하여 특정 경로의 캐시를 강제 삭제 | 월 1,000건 무료, 이후 건당 $0.005 | 수 분 | 긴급 콘텐츠 수정 |
| **Surrogate Key** | 태그 기반으로 관련 캐시를 선택적으로 무효화 (Fastly 등 지원) | CDN별 상이 | 즉시 | 세밀한 제어가 필요한 경우 |

### 실무 조합 전략

```
정적 자산 (JS/CSS/이미지): Cache Busting
  → 빌드 시 파일명에 해시 포함 (예: app.3f2a1b.js)
  → Cache-Control: max-age=31536000 (1년) — 파일명이 바뀌면 새 URL이므로 안전

HTML 페이지: TTL 기반
  → Cache-Control: max-age=300 (5분) — HTML은 새 JS/CSS 파일명을 참조하는 진입점

API 응답: TTL 기반 (짧게)
  → Cache-Control: max-age=60 (1분) 또는 no-cache
  → 사용자마다 다른 데이터면 private으로 설정

긴급 수정: Path 무효화
  → CloudFront CreateInvalidation API 호출
  → 전 세계 Edge에 전파되는 데 수 분 소요
```

</details>

---

## Q6. Cross-Zone Load Balancing이 비활성화된 경우 발생할 수 있는 문제를 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### Cross-Zone 비활성 시 부하 불균형

로드밸런서는 기본적으로 각 AZ에 트래픽을 **균등하게**(50:50) 분배한다. 그런데 AZ별 인스턴스 수가 다르면 각 인스턴스에 걸리는 부하가 불균형해진다.

```
AZ-a: 인스턴스 2대    AZ-b: 인스턴스 8대

Cross-Zone 비활성:
  AZ-a로 50% 트래픽 → 2대가 나눠 가짐 → 인스턴스당 25% 부하
  AZ-b로 50% 트래픽 → 8대가 나눠 가짐 → 인스턴스당 6.25% 부하
  → AZ-a 서버에 4배 과부하! → 응답 지연 증가, 장애 위험

Cross-Zone 활성:
  전체 10대 인스턴스에 균등 분배 → 인스턴스당 10% 부하 ✅
```

### ALB vs NLB 기본 설정

| 로드밸런서 | 기본값 | 비용 |
|-----------|--------|------|
| ALB | 활성 (변경 불가) | 추가 비용 없음 |
| NLB | 비활성 | 활성 시 AZ 간 데이터 전송 비용 $0.01/GB 발생 |

NLB에서 Cross-Zone을 비활성 상태로 유지하려면 AZ별 인스턴스 수를 균등하게 유지해야 한다. Auto Scaling Group의 AZ 분산 설정으로 관리할 수 있다.

</details>

---

## Q7. PrivateLink의 동작 원리와 사용 사례를 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### PrivateLink란?

**PrivateLink**는 VPC Endpoint 서비스를 통해 다른 VPC(또는 AWS 서비스)에 **프라이빗 IP로만 접근**하는 기술이다. VPC Peering이나 TGW와 달리 네트워크 전체를 연결하지 않고, **특정 서비스 하나만** 노출한다.

```
[Consumer VPC]              [Provider VPC]
  App Server                  NLB → Service
      │                          ↑
  VPC Endpoint ──PrivateLink──→ Endpoint Service
  (ENI: 10.0.1.50)

데이터 흐름:
  App Server → ENI(10.0.1.50) → AWS 내부 네트워크 → NLB → 실제 서비스
  → 인터넷을 전혀 경유하지 않음
```

### 핵심 특성

- **인터넷 비노출**: 트래픽이 AWS 백본 네트워크 내에서만 이동
- **단방향**: Consumer → Provider 접근만 가능. Provider가 Consumer에 접근할 수 없으므로 보안 강화
- **Cross-Account**: 다른 AWS 계정의 서비스에도 접근 가능
- **IP 충돌 없음**: VPC CIDR이 겹쳐도 사용 가능 (ENI의 프라이빗 IP로 접근하므로 CIDR 독립적)

### 사용 사례

| 사례 | 설명 |
|------|------|
| SaaS 서비스 연결 | 3rd Party SaaS(Datadog, Snowflake 등)를 프라이빗으로 소비 |
| 내부 서비스 공유 | 조직 내 다른 계정에 API 제공 (마이크로서비스 간) |
| AWS 서비스 | Interface VPC Endpoint로 ECR, CloudWatch, SQS 등에 프라이빗 접근 |
| 규정 준수 | 인터넷 노출 없이 서비스 연결이 필수인 금융/의료 환경 |

</details>

---

## Q8. Service Mesh(Istio)에서 mTLS의 동작 원리와 STRICT 모드의 의미를 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### mTLS (Mutual TLS)

일반 TLS는 **서버만** 인증서로 자신을 증명하고, 클라이언트는 서버가 진짜인지 확인한다. **mTLS(Mutual TLS)**는 **클라이언트와 서버 양쪽**이 인증서를 교환하여 상호 인증한다. "너는 정말 Payment Service인가?"와 "너는 정말 Auth Service인가?"를 양쪽에서 동시에 검증한다.

### Istio mTLS 자동화 과정

```
1. Istiod(Control Plane)의 Citadel(CA)이 각 서비스에 X.509 인증서를 자동 발급
   → X.509: 공개키 인증서의 표준 형식. 서비스 ID(SPIFFE ID), 유효기간, 공개키를 포함
2. 인증서를 Envoy Sidecar에 전달 (Kubernetes Secret으로)
3. 서비스 A가 서비스 B를 호출할 때:
   → A의 Envoy가 B의 Envoy와 TLS Handshake 자동 수행
   → 양쪽 인증서를 교환하고 검증
4. 인증서 자동 갱신 (기본 24시간) — 짧은 수명으로 인증서 탈취 시 피해 최소화
5. 애플리케이션 코드 변경 전혀 불필요
```

### mTLS 모드 비교

| 모드 | 동작 | 사용 시점 |
|------|------|----------|
| **STRICT** | mTLS만 허용. 인증서 없는 평문 요청은 거부 | 보안 요구가 높은 프로덕션 (PCI-DSS 등) |
| **PERMISSIVE** | mTLS + 평문 모두 허용 | 메시 마이그레이션 중. 메시 밖 서비스가 메시 안 서비스를 호출해야 할 때 |
| **DISABLE** | mTLS 비활성 | 테스트/디버깅 시에만 |

**STRICT 모드**는 **Zero Trust 네트워크**의 핵심 구현이다. 네트워크 내부에서도 모든 서비스 간 통신이 암호화되고 상호 인증되어, 내부 공격자가 트래픽을 도청하거나 위조할 수 없다. PCI-DSS 요구사항 4.1(전송 중 카드 데이터 암호화)을 인프라 수준에서 일괄 충족한다.

</details>

---

## 참고문헌 (References)

- [AWS Elastic Load Balancing 사용 설명서](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/what-is-load-balancing.html)
- [AWS Transit Gateway 사용 설명서](https://docs.aws.amazon.com/vpc/latest/tgw/what-is-transit-gateway.html)
- [AWS PrivateLink 사용 설명서](https://docs.aws.amazon.com/vpc/latest/privatelink/what-is-privatelink.html)
- [Istio mTLS 인증 문서](https://istio.io/latest/docs/concepts/security/)
- [AWS CloudFront 캐시 최적화](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cache-hit-ratio.html)
