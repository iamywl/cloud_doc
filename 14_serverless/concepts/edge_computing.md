# 엣지 컴퓨팅과 Lambda@Edge

## 등장 배경

### 왜 엣지에서 컴퓨팅을 해야 하는가 — 3가지 엔지니어링 이유

**1. 물리적 거리에 의한 지연 (Latency)**

빛의 속도는 광섬유에서 약 200,000km/s이다. 서울에서 AWS us-east-1(버지니아)까지의 거리는 약 11,000km이므로, 왕복(RTT)에만 최소 110ms가 소요된다. 여기에 라우터 홉, TCP 핸드셰이크, TLS 핸드셰이크를 더하면 실제 RTT는 200~300ms이다.

서울에 있는 CloudFront PoP(Point of Presence, CDN 엣지 로케이션)에서 처리하면 물리적 거리가 수 km로 줄어 RTT가 5~10ms가 된다.

**2. 대역폭 절감 (Bandwidth)**

IoT 디바이스가 1초에 100건의 센서 데이터를 생성하여 중앙 서버에 전송하면, 디바이스 1,000대 기준으로 초당 100,000건의 데이터가 네트워크를 통해 이동한다. 엣지에서 데이터를 집계(1초 평균값만 전송)하면 전송량을 99% 줄일 수 있다.

**3. 데이터 주권 (Data Sovereignty)**

GDPR(EU 일반 데이터 보호 규정)이나 한국의 개인정보보호법은 특정 데이터가 특정 지역 밖으로 나가지 못하도록 규정한다. 엣지 컴퓨팅으로 데이터가 생성된 지역에서 처리/저장하면 이 규제를 준수할 수 있다.

```
지연 비교 (실측 기준):

기존 중앙 집중 처리:
  [사용자 (서울)] ──── RTT 200~300ms ────→ [리전 (버지니아)]

엣지 컴퓨팅:
  [사용자 (서울)] ──── RTT 5~10ms ────→ [엣지 (서울 PoP)]
                                         여기서 처리 완료
                                         (필요 시에만 오리진으로 전달)
```

---

## 1. Lambda@Edge vs CloudFront Functions — 왜 두 가지인가

AWS는 엣지에서 실행할 수 있는 두 가지 서비스를 제공한다. Lambda@Edge가 먼저 출시되었고(2017년), CloudFront Functions가 나중에 출시되었다(2021년). CloudFront Functions가 별도로 만들어진 이유는, Lambda@Edge의 비용($0.60/1M)과 오버헤드가 "URL 재작성" 같은 단순 작업에는 과도했기 때문이다.

| 항목 | Lambda@Edge | CloudFront Functions |
|------|------------|---------------------|
| 실행 위치 | 리전 엣지 캐시 (13개 리전) | CloudFront PoP (450+개, 사용자에게 더 가까움) |
| 런타임 | Node.js, Python | JavaScript만 |
| 최대 실행 시간 | 30초 (Origin 트리거) / 5초 (Viewer 트리거) | 1ms (매우 엄격) |
| 메모리 | 128~10,240MB | 2MB |
| 네트워크 접근 | 가능 (외부 API 호출 가능) | 불가 (순수 연산만) |
| 비용 | $0.60/1M 요청 (Lambda 대비 3배) | $0.10/1M 요청 (6배 저렴) |
| 트리거 시점 | Viewer Request/Response + Origin Request/Response | Viewer Request/Response만 |

### CloudFront 이벤트 흐름에서의 실행 시점

```
[사용자]
    │ ① Viewer Request  ← CloudFront Functions 실행 가능 (URL 재작성, 헤더 조작)
    ↓                     ← Lambda@Edge 실행 가능
[CloudFront PoP]
    │ (캐시 히트 시 여기서 응답 반환 → ②③ 단계 없음)
    │ ② Origin Request  ← Lambda@Edge만 실행 가능 (동적 오리진 선택, 인증)
    ↓
[Origin 서버 (S3, ALB 등)]
    │ ③ Origin Response  ← Lambda@Edge만 실행 가능 (응답 변환, 이미지 리사이즈)
    ↓
[CloudFront PoP]
    │ ④ Viewer Response  ← CloudFront Functions 실행 가능 (보안 헤더 추가)
    ↓                      ← Lambda@Edge 실행 가능
[사용자]

선택 원칙:
  CloudFront Functions로 가능하면 CloudFront Functions 사용 (비용 1/6, 지연 최소)
  네트워크 접근, 복잡한 연산, Origin 트리거가 필요하면 Lambda@Edge 사용
```

---

## 2. Lambda@Edge 활용 사례

```
1. 동적 콘텐츠 라우팅
   → User-Agent 헤더를 파싱하여 모바일/데스크톱 버전 분기
   → Accept-Language 헤더로 지역별 콘텐츠 제공
   → A/B 테스트: 쿠키 기반으로 트래픽의 N%를 다른 오리진으로 라우팅

2. 보안 강화
   → Bot 탐지/차단 (Viewer Request에서 User-Agent, IP 패턴 분석)
   → 보안 헤더 주입 (CSP, HSTS, X-Frame-Options 등)
   → JWT 토큰 검증 (공개키를 캐싱하여 Viewer Request에서 인증)
   → IP 기반 접근 제어 (지역 차단, 화이트리스트)

3. URL 재작성/리다이렉션
   → vanity URL → 실제 S3 경로 매핑 (예: /products → /index.html)
   → HTTP → HTTPS 리다이렉션
   → 레거시 URL → 신규 URL 리다이렉션

4. 이미지 최적화 (Origin Response 트리거)
   → 클라이언트 Accept 헤더를 확인하여 WebP/AVIF 포맷으로 변환
   → 디바이스 화면 크기에 맞는 해상도로 리사이즈
   → 변환된 이미지를 CloudFront 캐시에 저장 (이후 요청은 캐시 히트)
```

---

## 3. CloudFront Functions 활용

```javascript
// CloudFront Functions 예시: URL 정규화
// SPA(Single Page Application)에서 /about 같은 경로를 /about/index.html로 변환
function handler(event) {
    var request = event.request;
    var uri = request.uri;

    // /about → /about/index.html
    if (uri.endsWith('/')) {
        request.uri += 'index.html';
    } else if (!uri.includes('.')) {
        request.uri += '/index.html';
    }

    return request;
}
// 이 함수는 1ms 이내에 실행되어야 한다.
// 외부 네트워크 호출이나 복잡한 연산은 불가하다.
```

```
CloudFront Functions 적합 시나리오:
  ✅ URL 재작성/정규화
  ✅ 헤더 추가/수정 (캐시 키 조작)
  ✅ 간단한 리다이렉션 (301/302)
  ✅ 요청/응답 헤더 조작
  ✅ 초경량 인증 (API Key 문자열 비교)

Lambda@Edge가 필요한 시나리오:
  ✅ 외부 API 호출 필요 (JWT 검증을 위한 공개키 조회 등)
  ✅ 복잡한 연산 (1ms 초과)
  ✅ 파일 시스템 접근 (/tmp 사용)
  ✅ 대용량 응답 변환 (이미지 리사이즈)
  ✅ Origin Request/Response 트리거 (오리진 선택, 응답 변환)
```

---

## 4. IoT Greengrass — 인터넷이 없는 엣지에서의 컴퓨팅

Lambda@Edge와 CloudFront Functions는 CDN 엣지에서 실행된다. 하지만 공장, 차량, 원격지처럼 인터넷 연결이 불안정하거나 없는 환경에서는 사용할 수 없다. IoT Greengrass는 이 문제를 해결한다.

```
IoT Greengrass 아키텍처:

[IoT 센서/디바이스들]
    │
    ↓ (로컬 네트워크, 인터넷 불필요)
[Greengrass Core 디바이스] ← 엣지 서버 역할 (라즈베리파이, 산업용 PC 등)
    │ ← Lambda 함수를 로컬에서 실행 (AWS 클라우드 없이)
    │ ← ML 추론 로컬 실행 (SageMaker 모델 배포)
    │ ← 로컬 MQTT 메시징 (디바이스 간 통신)
    │ ← 오프라인 동작 지원 (인터넷 단절 시에도 동작)
    │
    ↓ (인터넷 연결 시 동기화)
[AWS IoT Core] → [Lambda / S3 / DynamoDB]

핵심 기능:
  → Lambda를 엣지 디바이스에서 실행: 센서 데이터 필터링, 이상 탐지
  → 오프라인 동작: 인터넷이 끊겨도 로컬에서 처리 계속
  → 엣지 ML 추론: 카메라 이미지를 로컬에서 분석 (불량품 탐지 등)
  → OTA 업데이트: 원격으로 소프트웨어 업데이트 배포
```

---

## 5. 엣지 컴퓨팅 패턴

```
패턴 1: 캐시 개인화
  문제: CloudFront 캐시는 URL 기반이라 모든 사용자에게 같은 콘텐츠를 반환
  해결: CloudFront Function에서 쿠키/헤더 기반으로 캐시 키를 생성
        → 사용자 세그먼트별 (무료/프리미엄, 한국/미국) 별도 캐시

패턴 2: 오리진 실드
  문제: 전세계 450+개 PoP가 각각 오리진에 요청하면 오리진 부하가 큼
  해결: [CloudFront PoP] → [Origin Shield (리전 캐시)] → [Origin]
        Origin Shield가 2차 캐시 역할을 하여 오리진 요청을 크게 줄임
        (AWS 문서에 따르면 오리진 부하 50~90% 감소)

패턴 3: 엣지 인증
  문제: 인증을 Lambda에서 처리하면 오리진까지 왕복이 필요 (200ms+ 추가)
  해결: Lambda@Edge의 Viewer Request에서 JWT 검증
        → 유효하면 Origin으로 전달, 무효하면 401 반환
        → 인증되지 않은 요청이 오리진에 도달하지 않음 (보안 + 비용 절감)

패턴 4: 지역별 콘텐츠 라우팅
  문제: 국가별로 다른 콘텐츠(언어, 가격)를 제공해야 함
  해결: CloudFront Function에서 CloudFront-Viewer-Country 헤더 확인
        → 국가별 다른 Origin/경로로 라우팅
        → 예: 한국 사용자 → /kr/, 일본 사용자 → /jp/
```

---

## 6. 엣지 컴퓨팅 비교

| 서비스 | AWS | Azure | GCP |
|--------|-----|-------|-----|
| CDN 함수 | CloudFront Functions | - | - |
| 엣지 함수 | Lambda@Edge | Azure Front Door Rules | Cloud CDN |
| IoT 엣지 | Greengrass | IoT Edge | Cloud IoT Edge |
| 글로벌 앱 | Global Accelerator | Front Door | Cloud CDN |

---

> **핵심 정리**: 엣지 컴퓨팅은 물리적 거리에 의한 지연을 줄이고, 대역폭을 절감하며, 데이터 주권을 준수하기 위한 전략이다. 단순 헤더 조작은 CloudFront Functions(빠르고 저렴, $0.10/1M), 외부 API 호출이나 복잡한 로직은 Lambda@Edge($0.60/1M), 인터넷이 없는 환경은 Greengrass를 선택한다.

## 주의사항

```
1. Lambda@Edge는 us-east-1 리전에서만 생성/배포 가능
   (CloudFront가 글로벌 서비스이므로 us-east-1에서 배포하면 전세계 엣지에 복제됨)
2. CloudFront Functions의 1ms 제한은 매우 엄격
   → 문자열 처리, 헤더 조작 정도만 가능. JSON 파싱도 조심해야 함
3. Lambda@Edge 비용: $0.60/1M 요청 (일반 Lambda $0.20/1M 대비 3배)
   → 월 1억 요청 시 $60. 트래픽이 많으면 비용 최적화 필요
4. Lambda@Edge는 환경변수를 지원하지 않음
   → 설정값은 코드 내 상수, SSM Parameter Store, 또는 S3에서 읽어야 함
5. Origin Shield 활성화 시 추가 비용 발생하지만 오리진 부하 50~90% 감소
   (AWS CloudFront 요금 페이지 참조)
```

## 참고문헌 (References)

- [AWS Lambda@Edge 개발자 안내서](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/lambda-at-the-edge.html)
- [AWS CloudFront Functions](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cloudfront-functions.html)
- [AWS IoT Greengrass 개발자 안내서](https://docs.aws.amazon.com/greengrass/v2/developerguide/what-is-iot-greengrass.html)
- [Azure Front Door Rules Engine](https://learn.microsoft.com/en-us/azure/frontdoor/front-door-rules-engine)
- [Cloudflare Workers 문서](https://developers.cloudflare.com/workers/)
