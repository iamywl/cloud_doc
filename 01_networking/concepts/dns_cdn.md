# DNS와 CDN

## 1. DNS (Domain Name System)

### 등장 배경: 왜 DNS가 필요한가?

인터넷에서 컴퓨터끼리 통신하려면 **IP 주소**(예: `93.184.216.34`)가 필요하다.
초기 인터넷(ARPANET, 1970년대)에서는 `hosts.txt`라는 단일 텍스트 파일에 모든 호스트명과 IP 매핑을 기록했다.

```
# 1970년대 hosts.txt 방식
93.184.216.34   example.com
198.51.100.1    university.edu
```

**문제가 발생했다:**
1. **확장성 한계**: 인터넷에 연결된 호스트가 수천 대를 넘어가자, 하나의 파일로 관리가 불가능해졌다
2. **갱신 지연**: 새 호스트가 추가되면 모든 컴퓨터가 이 파일을 다시 다운로드해야 했다
3. **단일 장애점**: 파일을 관리하는 서버(SRI-NIC)가 다운되면 새로운 매핑을 받을 수 없었다

이 문제를 해결하기 위해 1983년, Paul Mockapetris가 **분산형 계층 구조의 이름 해석 시스템**인 DNS를 설계했다 (RFC 882, 883 → 이후 RFC 1034, 1035로 개정).

### 핵심 설계 원리

DNS의 핵심은 **전체 도메인 이름 공간을 트리 구조로 나누고, 각 부분의 관리를 서로 다른 서버에 위임(delegation)하는 것**이다.

```
                    . (Root)             ← 전 세계 13개 Root 서버 클러스터가 관리
                  /    \
              .com     .kr               ← TLD(Top-Level Domain) 서버가 관리
              /          \
         example.com   naver.com         ← 각 도메인 소유자가 지정한 Authoritative 서버가 관리
           /
      www.example.com
```

이 구조 덕분에:
- `.com` 서버는 `.kr`의 레코드를 알 필요가 없다 (관심사 분리)
- `example.com`의 관리자는 자기 도메인 하위만 관리하면 된다 (관리 위임)
- 어느 한 서버가 죽어도 다른 도메인은 영향받지 않는다 (장애 격리)

### DNS 질의 메커니즘 (Recursive + Iterative)

사용자가 `www.example.com`을 브라우저에 입력하면 다음 과정이 일어난다:

```
[1단계: 로컬 캐시 조회]
  브라우저 → OS 순서로 이미 알고 있는 IP가 있는지 확인한다.
  있으면 네트워크 요청 없이 바로 사용한다.

[2단계: Recursive Resolver에 질의]
  캐시에 없으면, OS는 설정된 DNS 서버(보통 ISP 제공 또는 8.8.8.8 같은 공용 DNS)에 질의한다.
  이 서버를 "Recursive Resolver"라 부른다.
  Recursive Resolver는 "클라이언트 대신 끝까지 찾아주는 역할"을 한다.

[3단계: Recursive Resolver가 계층을 따라 Iterative 질의 수행]

  Resolver → Root Server: "www.example.com의 IP는?"
  Root Server → Resolver: "나는 모른다. .com을 담당하는 TLD 서버 주소는 이것이다."
                           (Root는 직접 답을 주지 않고, 다음에 물어볼 곳을 알려준다)

  Resolver → .com TLD Server: "www.example.com의 IP는?"
  TLD Server → Resolver: "나는 모른다. example.com을 담당하는 Authoritative 서버 주소는 이것이다."

  Resolver → Authoritative Server: "www.example.com의 IP는?"
  Authoritative Server → Resolver: "93.184.216.34이다." (최종 답변)

[4단계: 응답 반환 + 캐싱]
  Resolver는 이 결과를 클라이언트에 반환하고, TTL(Time To Live) 시간 동안 캐싱한다.
  TTL이 만료되기 전까지 같은 질의가 오면 캐시된 결과를 바로 돌려준다.
```

**Recursive vs Iterative의 차이:**
- **Recursive 질의**: 클라이언트가 Resolver에게 "끝까지 찾아서 최종 답을 달라"고 요청하는 방식
- **Iterative 질의**: Resolver가 각 서버에게 물어볼 때, 서버가 "나는 모르지만 여기에 물어봐라"라고 다음 단계만 알려주는 방식

### DNS 레코드: 실제로 저장되는 데이터 형식

DNS 서버에는 "레코드"라는 단위로 데이터가 저장된다. 각 레코드는 **이름, 타입, 값, TTL**로 구성된다.

| 레코드 타입 | 기능 | 예시 | 왜 필요한가? |
|------------|------|------|-------------|
| **A** | 도메인 → IPv4 주소 매핑 | `example.com → 93.184.216.34` | 가장 기본적인 이름→주소 변환 |
| **AAAA** | 도메인 → IPv6 주소 매핑 | `example.com → 2606:2800:...` | IPv4 주소 고갈로 IPv6가 도입되면서 필요해짐 |
| **CNAME** | 도메인 → 다른 도메인으로 연결 | `www.example.com → example.com` | 여러 이름이 같은 서버를 가리킬 때, IP를 한 곳에서만 관리하기 위해 |
| **ALIAS** | Zone Apex에서 CNAME 대체 | `example.com → d1234.cloudfront.net` | CNAME은 Zone Apex(example.com 자체)에 설정할 수 없는 DNS 규격 제한이 있어서 등장 |
| **MX** | 메일 수신 서버 지정 | `example.com → mail.example.com (우선순위 10)` | 이메일 전송 시 "이 도메인의 메일은 어디로 보내야 하는가"를 알려줌 |
| **TXT** | 임의 텍스트 저장 | SPF, DKIM 레코드 | 원래 메모용이었으나, 이메일 인증(SPF/DKIM)이나 도메인 소유권 검증에 사용됨 |
| **NS** | 네임서버 위임 | `example.com → ns1.aws.com` | 이 도메인의 DNS를 누가 관리하는지를 상위에 알려주는 역할 |

**Zone Apex란?** `example.com`처럼 서브도메인이 없는 도메인 자체를 말한다. DNS RFC 규격상 Zone Apex에는 CNAME을 설정할 수 없다 (CNAME이 있으면 다른 레코드와 공존할 수 없는 규칙 때문). 이 제약을 우회하기 위해 AWS Route 53의 ALIAS, Cloudflare의 CNAME Flattening 같은 확장 기능이 만들어졌다.

---

## 2. Route 53 (AWS의 관리형 DNS 서비스)

### 등장 배경

자체 DNS 서버를 직접 운영하면 다음 문제가 있다:
- 서버 인프라 관리 (서버 여러 대를 지리적으로 분산 배치해야 안정적)
- DDoS 공격 방어
- 트래픽 증가에 따른 용량 계획

Route 53은 AWS가 전 세계에 분산된 DNS 서버를 대신 운영해주는 서비스다. 이름의 "53"은 DNS가 사용하는 포트 번호(UDP/TCP 53)에서 따왔다.

### 라우팅 정책: 같은 도메인에 대해 "어떤 IP를 응답할 것인가"를 제어

일반 DNS는 항상 같은 IP를 반환하지만, Route 53은 **조건에 따라 다른 IP를 반환**할 수 있다.

| 정책 | 메커니즘 | 사용 상황 |
|------|---------|----------|
| **단순 (Simple)** | 항상 같은 IP를 반환 | 서버가 1대일 때 |
| **가중치 (Weighted)** | 설정한 비율에 따라 확률적으로 다른 IP 반환. 예: A레코드(가중치 90)와 B레코드(가중치 10)이면 90%의 질의에 A의 IP를 반환 | 새 버전을 전체 트래픽의 10%에만 먼저 배포(카나리 배포) |
| **지연시간 (Latency)** | AWS가 측정한 각 리전까지의 네트워크 지연시간 데이터를 기반으로, 사용자에게 가장 빠른 리전의 IP를 반환 | 서울/버지니아 등 여러 리전에 서버가 있을 때 |
| **장애조치 (Failover)** | Primary IP에 대한 헬스체크가 실패하면 Secondary IP를 반환 | 장애 시 자동으로 백업 서버로 전환 |
| **지리위치 (Geolocation)** | 사용자의 IP 기반 위치(국가/대륙)에 따라 다른 IP 반환 | 한국 사용자에게는 한국어 서버, 미국 사용자에게는 영어 서버 |
| **지리근접 (Geoproximity)** | 지리적 거리 + 바이어스 값으로 트래픽 비율 조절. 바이어스를 높이면 더 넓은 지역의 트래픽을 끌어옴 | 특정 리전에 트래픽을 더 많이 보내고 싶을 때 |
| **다중값 (Multivalue)** | 최대 8개의 IP를 한 번에 반환하되, 헬스체크를 통과한 IP만 포함 | 간이 로드밸런싱 (별도 로드밸런서 없이) |

### 헬스체크 메커니즘

Route 53은 전 세계 여러 위치에서 주기적으로(기본 30초, 빠른 옵션 10초) 대상 서버에 HTTP/HTTPS/TCP 요청을 보낸다.

```
헬스체크 판정 기준:
  - 전 세계 헬스체커 중 18% 이상이 "정상"으로 판단하면 → 정상
  - 18% 미만이면 → 비정상 → 해당 레코드를 DNS 응답에서 제외

장애조치 시나리오:
  1. Primary 서버에 대한 헬스체크가 3회 연속 실패
  2. Route 53이 Primary 레코드를 비활성화
  3. 이후 DNS 질의에 대해 Secondary(DR) 레코드의 IP를 반환
  4. 단, 이미 캐싱된 클라이언트는 TTL이 만료되어야 새 IP를 받음
     → 이것이 "마이그레이션 전에 TTL을 낮추라"는 이유다
```

---

## 3. CDN (Content Delivery Network)

### 등장 배경: 왜 CDN이 필요한가?

웹 서비스 초기에는 서버가 한 곳(예: 미국 동부)에만 있었다. 여기서 물리적 거리 문제가 생긴다.

**물리적 한계:**
- 빛(광섬유 신호)의 속도는 유한하다. 광섬유에서 약 200,000 km/s로 전파된다.
- 서울 ↔ 미국 동부 간 광케이블 경로는 약 15,000~20,000 km
- 왕복(Round Trip)하면 최소 **150~200ms**의 지연이 발생한다 (라우터 경유 포함)
- 웹 페이지 하나를 로드하려면 수십 개의 리소스(HTML, CSS, JS, 이미지)를 각각 요청해야 하므로, 이 지연이 누적된다

**서버 부하 문제:**
- 전 세계 사용자의 요청이 모두 한 서버로 집중된다
- 동일한 이미지 파일을 100만 명이 요청하면, 서버는 같은 파일을 100만 번 전송해야 한다

CDN은 이 두 문제를 **"원본 서버의 콘텐츠 복사본을 사용자와 가까운 여러 지점에 미리 배치"**하는 방식으로 해결한다. 1998년 MIT 교수 Tom Leighton이 설립한 Akamai가 최초의 상업적 CDN이다.

### CDN 동작 메커니즘

CDN은 전 세계에 **Edge Server(엣지 서버)**를 배치한다. AWS CloudFront 기준 400개 이상의 PoP(Point of Presence)가 있다.

```
요청 흐름 (서울 사용자가 미국 서버의 이미지를 요청하는 경우):

[최초 요청 - 캐시에 아직 없음]
  1. 사용자 → 서울 Edge Server에 요청 도달 (DNS가 가장 가까운 Edge를 안내)
  2. Edge 캐시 확인 → 없음 (Cache Miss)
  3. Regional Edge Cache 확인 → 없음 (Cache Miss)
  4. Edge가 Origin(미국 S3/서버)에 요청 → 응답 수신
  5. 응답을 사용자에게 전달하면서, Edge와 Regional Cache에 복사본 저장

[이후 같은 리소스 요청 - 캐시에 있음]
  1. 사용자 → 서울 Edge Server에 요청 도달
  2. Edge 캐시 확인 → 있음 (Cache Hit)
  3. 즉시 응답 (Origin까지 갈 필요 없음, 수 ms로 응답)
```

**캐시 계층 구조를 두는 이유:**
- Edge Location은 수백 개이므로, 모두가 각각 Origin에 요청하면 Origin 부하가 크다
- Regional Edge Cache를 중간에 두면, 같은 리전의 Edge들이 이 캐시를 공유하므로 Origin 요청이 크게 줄어든다

### CloudFront 주요 기능

| 기능 | 메커니즘 | 등장 이유 |
|------|---------|----------|
| **Origin Shield** | Regional Cache 앞에 추가 캐시 계층 하나를 더 둠 | 여러 Regional Cache가 동시에 같은 콘텐츠를 Origin에 요청하는 것("thundering herd")을 방지 |
| **Lambda@Edge** | Edge Server에서 사용자의 요청/응답을 가로채 코드를 실행 | 헤더 수정, 인증 검사, A/B 테스트 등을 Origin까지 가지 않고 Edge에서 처리 |
| **CloudFront Functions** | Lambda@Edge보다 가벼운 실행 환경 (JavaScript만, 실행시간 1ms 이하) | URL 리라이트, 간단한 헤더 조작 등 단순 작업에 Lambda@Edge는 과도함 |
| **OAC (Origin Access Control)** | CloudFront가 S3에 접근할 때 서명된 요청을 사용. S3 버킷 정책에서 CloudFront만 허용 | S3 URL로 직접 접근하면 CDN 캐시를 우회하고, 비용/보안 통제가 불가능하므로 차단 |
| **지리 제한** | 사용자 IP의 국가 정보를 기반으로 특정 국가의 요청을 403으로 차단 | 저작권, 법규 준수 등으로 특정 국가에서 콘텐츠 제공이 불가한 경우 |

---

## 4. CDN 캐싱 전략

### 캐시의 근본 문제: "이 복사본이 아직 유효한가?"

CDN 캐시의 핵심 과제는 **원본이 변경되었을 때 복사본도 갱신하는 것**이다. HTTP 표준의 `Cache-Control` 헤더로 이를 제어한다.

### Cache-Control 헤더의 의미

```
Cache-Control: public, max-age=31536000, immutable
```
- `public`: 누구나 캐싱 가능 (CDN, 브라우저 등)
- `max-age=31536000`: 이 응답은 31,536,000초(1년) 동안 유효하다. 그 동안은 Origin에 재확인하지 않는다.
- `immutable`: 이 URL의 콘텐츠는 절대 변하지 않는다 (브라우저가 "혹시 바뀌었나?" 재검증 요청도 하지 않음)

**콘텐츠 유형별 설정이 다른 이유:**

```
정적 자산 (JS/CSS/이미지):
  Cache-Control: public, max-age=31536000, immutable
  → 파일명에 해시가 포함됨 (예: app.3f2a1b.js)
  → 내용이 바뀌면 파일명 자체가 바뀌므로, 기존 URL은 영원히 같은 내용이다
  → 따라서 길게 캐싱해도 안전하다

HTML 페이지:
  Cache-Control: public, max-age=300
  → HTML은 "어떤 JS/CSS를 로드할지" 결정하는 진입점이다
  → 새 배포 시 HTML이 새 해시 파일명을 참조해야 하므로, 짧게(5분) 캐싱한다

API 응답:
  Cache-Control: private, no-cache, max-age=0
  → 사용자마다 다른 데이터를 반환하므로 공유 캐시(CDN)에 저장하면 안 된다
  → private: CDN은 캐싱하지 않고, 브라우저만 캐싱 가능
  → no-cache: 매번 Origin에 유효성을 재확인해야 한다
```

### Cache Invalidation(캐시 무효화) 전략

"캐시에 있는 구버전 콘텐츠를 새 버전으로 교체하는 방법"이다.

| 전략 | 메커니즘 | 장단점 |
|------|---------|--------|
| **TTL 만료** | `max-age`로 설정한 시간이 지나면 자동으로 Origin에 재요청 | 간단하지만, TTL이 남아있는 동안은 구버전이 제공됨 |
| **Cache Busting** | 파일 내용의 해시를 파일명에 포함. 내용이 바뀌면 파일명이 바뀌므로 CDN 입장에서는 "새로운 URL"이 됨 (`app.js` → `app.3f2a1b.js`) | 가장 확실하고 비용 없음. 정적 자산의 표준 방식 |
| **Path Invalidation** | CDN API를 호출하여 특정 경로의 캐시를 강제 삭제 (CloudFront: `CreateInvalidation` API) | 긴급할 때 사용. 전 세계 Edge에 전파되는 데 수 분 소요, 횟수 초과 시 비용 발생 |
| **Versioned URL** | URL 경로에 버전을 포함 (`/v1/api/data` → `/v2/api/data`) | API 버전 관리에 적합. 구버전 URL도 계속 동작하여 하위 호환성 유지 |

---

## 5. DNS + CDN 통합 아키텍처

DNS와 CDN은 별개의 시스템이지만, 실제 서비스에서는 긴밀하게 연동된다.

### 동작 흐름

```
사용자가 www.example.com 접속 시:

[DNS 단계]
  1. Route 53에 www.example.com 질의
  2. Route 53이 ALIAS 레코드로 CloudFront 도메인(d1234.cloudfront.net) 반환
  3. CloudFront의 DNS가 사용자에게 가장 가까운 Edge의 IP를 반환
     (CloudFront는 내부적으로 Anycast + 지리 기반 라우팅을 사용)

[CDN 단계]
  4. 사용자가 해당 Edge IP로 HTTPS 요청
  5. Edge에서 캐시 확인 → 있으면 즉시 응답, 없으면 Origin으로 요청
```

### 트래픽 분리 구성 (실무에서 흔한 패턴)

```
Route 53
  ├─ www.example.com  → ALIAS → CloudFront
  │                              ├─ /static/*  → Origin: S3 버킷 (정적 파일)
  │                              └─ /api/*     → Origin: ALB (애플리케이션 서버)
  │
  ├─ api.example.com  → Latency 라우팅 → 각 리전의 ALB
  │   (서울 사용자는 서울 ALB, 미국 사용자는 버지니아 ALB)
  │
  └─ Failover 설정: Primary(서울) 헬스체크 실패 시 → Secondary(도쿄)
```

### CloudFront vs Global Accelerator

| 비교 항목 | CloudFront | Global Accelerator |
|----------|------------|-------------------|
| **목적** | HTTP/HTTPS 콘텐츠 캐싱 + 배포 | TCP/UDP 연결의 네트워크 경로 최적화 |
| **캐싱** | O (핵심 기능) | X (캐싱 없음, 트래픽을 빠르게 전달만 함) |
| **고정 IP** | 불가 (Edge IP가 동적으로 바뀜) | 가능 (Anycast IP 2개 제공, 방화벽 허용목록에 사용) |
| **프로토콜** | HTTP/HTTPS/WebSocket | TCP/UDP 모두 지원 |
| **적합 용도** | 웹사이트, 정적 파일, API | 게임 서버, IoT, IP 허용목록이 필요한 API |

**Global Accelerator가 필요한 이유:** CloudFront는 HTTP 전용이다. 게임 서버처럼 UDP를 쓰거나, 고정 IP가 필요한 경우에는 사용할 수 없다. Global Accelerator는 AWS의 글로벌 백본 네트워크를 통해 패킷을 전달하여, 공용 인터넷보다 안정적이고 빠른 경로를 제공한다.

### 클라우드별 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| **DNS** | Route 53 | Cloud DNS | Azure DNS |
| **CDN** | CloudFront | Cloud CDN | Azure CDN / Front Door |
| **글로벌 가속** | Global Accelerator | Premium Tier Routing | Azure Front Door |

---

## 실무에서 자주 하는 실수와 대응

| 상황 | 문제 | 대응 |
|------|------|------|
| TTL을 3600초(1시간)로 설정한 채 서버 마이그레이션 | 마이그레이션 후 최대 1시간 동안 일부 사용자가 옛 서버로 접속 | 마이그레이션 **전에** TTL을 60초로 낮추고, 기존 TTL(3600초)이 만료될 때까지 기다린 후 마이그레이션 실행 |
| CloudFront에서 캐시 히트율이 낮음 | 쿼리스트링, 헤더, 쿠키가 캐시 키에 포함되어 같은 콘텐츠인데 다른 캐시로 취급됨 | 캐시 키에 포함할 항목을 최소화 (불필요한 쿼리스트링, 헤더 제외) |
| S3를 CloudFront 없이 직접 서빙 | 느린 응답(Origin까지 매번 왕복), S3 전송 비용이 CloudFront보다 비쌈 | CloudFront + OAC 구성으로 전환 |

### 성능 기준값

- Edge 캐시 히트 시 응답: **1~5ms**
- Origin Fetch 시 응답: **50~200ms** (리전 간 거리에 따라)
- 캐시 히트율 목표: 정적 자산 **95% 이상**, 동적 콘텐츠 **50% 이상**

---

## 참고문헌 (References)

- [RFC 1034 - Domain Names: Concepts and Facilities](https://tools.ietf.org/html/rfc1034)
- [RFC 1035 - Domain Names: Implementation and Specification](https://tools.ietf.org/html/rfc1035)
- [AWS Route 53 개발자 가이드](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/Welcome.html)
- [AWS CloudFront 개발자 가이드](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Introduction.html)
- [HTTP 캐싱 - MDN Web Docs](https://developer.mozilla.org/ko/docs/Web/HTTP/Caching)
