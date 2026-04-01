# URL 단축 서비스 설계 예제

## 등장 배경

초기 인터넷에서는 URL 길이가 큰 문제가 아니었다. 그러나 Twitter(현 X)처럼 글자 수 제한이 있는 플랫폼이 등장하고, SMS나 QR 코드처럼 짧은 텍스트가 필요한 매체가 확산되면서, 긴 URL(`https://example.com/products/category/electronics/item/12345?ref=campaign&utm_source=...`)을 짧은 형태(`https://sho.rt/abc1234`)로 변환하는 서비스가 필요해졌다. 또한 클릭 수, 접속 국가, 사용 디바이스 등 **링크별 분석 데이터**를 수집하는 용도로도 활용된다.

---

## 요구사항

- 일일 URL 생성 1억 건, 읽기(리다이렉트) 10억 건
- 단축 URL 길이 최소화 (7자 이내)
- 리다이렉트 응답 < 50ms
- 커스텀 별칭 지원 (예: `sho.rt/my-brand`)
- 클릭 통계 제공

---

## 전체 아키텍처

```
[클라이언트]
    ↓ (생성: POST /api/shorten)
[API Gateway] ← Rate Limiting으로 남용 방지
    ↓
[URL Service] → [ID Generator] → [DB (DynamoDB)]
                                       ↑
[클라이언트]                       [Redis Cache]
    ↓ (조회: GET /abc1234)              ↑
[CDN/Edge] → [Redirect Service] ───────┘
                    ↓
            [Analytics Pipeline (Kafka)]
```

---

## 핵심 설계 요소

### 1. 왜 해싱과 인코딩이 필요한가? (Why)

URL을 단축하려면 각 URL에 고유한 짧은 코드를 부여해야 한다. 숫자 ID를 그대로 쓰면 `sho.rt/12345678`처럼 길어지므로, **Base62 인코딩**(알파벳 대소문자 52개 + 숫자 10개 = 62개 문자를 사용하는 인코딩)을 적용하여 더 짧은 문자열로 변환한다.

```
Base62 인코딩: [a-z, A-Z, 0-9] = 62 문자
  7자리: 62^7 = 약 3.5조 개 (충분한 URL 공간)
  6자리: 62^6 = 약 568억 개

예: 숫자 ID 12345678 → Base62 변환 → "dnh8S"
  (12345678을 62진법으로 표현한 결과)
```

### 2. 고유 ID 생성 전략 (How)

| 전략 | 장점 | 단점 |
|------|------|------|
| **Auto Increment** | 단순, 순차적 | 단일 DB가 병목. ID가 예측 가능하여 보안 취약 |
| **UUID → Hash → Base62** | 여러 서버에서 독립 생성 가능 | 해시 충돌 확인 필요. UUID가 128비트라 Base62로도 22자가 됨 |
| **Snowflake ID → Base62** | 분산 생성 + 시간순 정렬 가능 | 구현 복잡도. 머신 ID 관리 필요 |
| **사전 생성 (Key Pool)** | 충돌 없음. 할당이 매우 빠름 | Key 관리 서비스(KGS) 운영 필요 |

### 사전 생성 방식 (Key Generation Service)

가장 실용적인 방식이다. 미리 대량의 고유 키를 생성해놓고, URL 생성 요청 시 하나씩 할당한다.

```
┌─────────────────────┐
│ Key Generation DB    │
│ ┌────────┬────────┐ │
│ │ unused │  used  │ │
│ │ abc123 │ xyz789 │ │
│ │ def456 │ ...    │ │
│ └────────┴────────┘ │
└─────────────────────┘

동작 방식:
1. KGS가 미리 수백만 개의 고유 키를 생성하여 unused 테이블에 저장
2. URL Service가 키를 batch(예: 1,000개)로 가져와 로컬 메모리에 보관
3. URL 생성 요청 시 로컬에서 즉시 할당 (DB 조회 없이 마이크로초 단위)
4. 서버 크래시 시 로컬에 남은 미사용 키가 유실됨 (3.5조 중 수천 개이므로 허용 가능)
```

---

## 데이터 모델

```
URL 매핑 테이블 (DynamoDB):
  PK: short_code (String)  예: "abc1234"
  Attributes:
    original_url: "https://example.com/very/long/path"
    user_id: "user_123" (옵션)
    created_at: 1680000000 (Unix 타임스탬프)
    expires_at: 1711536000 (옵션, 만료 시각)
    click_count: 0
```

DynamoDB를 선택한 이유: 단일 키(short_code)로 조회하는 패턴이 99%이므로 Key-Value 형태에 최적화된 DynamoDB가 적합하다. 단일 자릿수 밀리초 응답 시간을 보장한다.

---

## 리다이렉트 최적화

단축 URL의 핵심은 리다이렉트 속도이다. 다층 캐싱으로 대부분의 요청을 원본 서버에 도달하기 전에 처리한다.

```
1차: CDN 캐시 (CloudFront)
  → 인기 URL은 Edge 서버에서 즉시 301/302 리다이렉트
  → 캐시 히트율 약 80% (상위 20%의 URL이 전체 트래픽의 80%를 차지하는 파레토 법칙)

2차: Redis 캐시
  → short_code → original_url 매핑
  → TTL: 24시간, LRU eviction (가장 오래 사용되지 않은 항목 삭제)

3차: DynamoDB 조회
  → 단일 자릿수 밀리초 응답
```

### 301 vs 302 리다이렉트

| 코드 | 의미 | 캐싱 동작 | 통계 수집 |
|------|------|----------|----------|
| **301** | 영구 이동 (Permanent Redirect) | 브라우저가 응답을 캐시. 이후 같은 URL 접근 시 서버를 경유하지 않음 | 브라우저가 서버를 거치지 않으므로 정확한 클릭 수 추적 불가 |
| **302** | 임시 이동 (Temporary Redirect) | 브라우저가 매번 서버에 요청 | 매 클릭이 서버에 기록되어 정확한 통계 수집 가능 |

통계가 중요하면 302, 성능이 중요하면 301을 사용한다.

---

## 분산 ID 생성: Snowflake 구조

Twitter에서 설계한 64비트 분산 ID 생성 알고리즘이다. 별도의 중앙 서버 없이 각 서버에서 독립적으로 고유 ID를 생성할 수 있다.

```
64비트 ID 구조:
  [0][41비트 타임스탬프][10비트 머신ID][12비트 시퀀스]

  타임스탬프: 2^41 밀리초 ≈ 69년 (기준 시각으로부터)
  머신 ID: 2^10 = 1,024대 서버 지원
  시퀀스: 2^12 = 4,096개/밀리초/서버
  → 서버 1대당 초당 약 409만 6천 ID 생성 가능
```

(출처: [Twitter Snowflake GitHub](https://github.com/twitter-archive/snowflake))

---

## 클릭 분석 파이프라인

클릭 이벤트를 리다이렉트 응답과 분리하여 비동기로 처리한다. 분석 데이터 수집이 리다이렉트 속도에 영향을 주지 않아야 하기 때문이다.

```
[Redirect Service]
    ↓ 클릭 이벤트 (비동기, Fire-and-Forget)
[Kafka Topic: click-events]
    ↓
[Stream Processor (Flink)]
    ↓
┌──────────┬──────────────────┐
│ 실시간    │ 배치             │
│ Redis    │ S3 → Athena     │
│ (카운터)  │ (상세 분석)       │
└──────────┴──────────────────┘

이벤트 데이터: short_code, timestamp, ip, user_agent, referer, country
```

---

## 트래픽 산정

```
쓰기 (URL 생성): 1억/일 ÷ 86,400초 ≈ 1,160 RPS
읽기 (리다이렉트): 10억/일 ÷ 86,400초 ≈ 11,600 RPS
읽기/쓰기 비율: 10:1 (읽기 중심 워크로드)

저장 용량 (5년):
  1억/일 × 365일 × 5년 = 1,825억 건
  레코드당 평균 500바이트 → 약 91TB

캐시 크기 (파레토 법칙: 상위 20%가 트래픽의 80% 차지):
  1,825억 × 20% × 500바이트 ≈ 18TB → Redis Cluster로 분산
```

---

## 주의사항

- URL 단축 서비스는 악성 URL 배포에 악용될 수 있다. 생성 시 Google Safe Browsing API 등으로 URL 안전성을 검증하고, 신고 기능과 자동 차단 메커니즘을 구현하라.
- Base62 인코딩 결과에 부적절한 단어가 포함될 수 있다. 금칙어 필터(Blocklist)를 적용하여 불쾌한 단축 코드가 생성되지 않도록 하라.
- 302 리다이렉트를 사용하더라도 CDN 레벨에서 캐싱하면 Origin 서버에 클릭이 기록되지 않는다. 통계 수집 시 CDN 캐시 정책에 유의하라.

### 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| Key-Value DB | DynamoDB | Cloud Bigtable | Cosmos DB |
| 분석 파이프라인 | Kinesis + S3 + Athena | Pub/Sub + BigQuery | Event Hubs + Synapse |
| CDN 리다이렉트 | CloudFront + Lambda@Edge | Cloud CDN | Azure CDN |

---

## 참고문헌

- [AWS DynamoDB Developer Guide](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html)
- [Twitter Snowflake ID (GitHub)](https://github.com/twitter-archive/snowflake)
- [Google Cloud CDN Documentation](https://cloud.google.com/cdn/docs/overview)
- [AWS Well-Architected - Cost Optimization](https://aws.amazon.com/architecture/well-architected/)
- [Google Safe Browsing API](https://developers.google.com/safe-browsing)
