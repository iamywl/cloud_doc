# Rate Limiting (요청 제한)

## 등장 배경

인터넷에 공개된 API는 누구든 호출할 수 있다. 악의적인 봇이 초당 수만 건의 요청을 보내면 서버 리소스가 고갈되어 정상 사용자도 서비스를 이용할 수 없게 된다. 또한 과금 기반 API(예: 지도 API, AI API)에서 실수로 무한 루프 호출이 발생하면 예상치 못한 거액의 요금이 청구될 수 있다.

이런 문제를 방지하기 위해 **특정 시간 동안 허용되는 요청 수에 상한선을 두는 Rate Limiting**이 등장했다. 예를 들어 "사용자당 분당 60회"라는 제한을 두면, 초과 요청은 HTTP 429 (Too Many Requests) 응답으로 거부된다.

---

## 1. Rate Limiting의 목적 (Why)

```
- DDoS/Bot 공격 방어: 단일 IP에서 비정상적으로 많은 요청이 오는 것을 차단
- API Fair Usage: 한 사용자가 전체 리소스를 독점하는 것을 방지
- 백엔드 서비스 보호: 뒷단 DB, 외부 API 등이 감당할 수 있는 수준으로 트래픽을 조절
- 비용 통제: API 호출당 과금 시 예기치 못한 과다 호출 방지
```

---

## 2. Rate Limiting 알고리즘 (How)

### Token Bucket

**Token Bucket**은 일정 속도로 토큰이 충전되는 양동이에 비유할 수 있지만, 실제 메커니즘은 다음과 같다:

1. 양동이에 최대 용량(burst size)만큼의 토큰을 보관할 수 있다
2. 일정 속도(예: 초당 10개)로 토큰이 추가된다
3. 요청이 올 때마다 토큰 1개를 소비한다
4. 토큰이 0이면 요청을 거부한다 (HTTP 429)

```
┌─────────────┐
│ Bucket      │  ← 초당 10개 토큰 충전
│ ●●●●●○○○○○ │  ← 최대 용량: 10개
└─────────────┘
  요청 도착 → 토큰 1개 소비 → 토큰 없으면 거부 (429)
```

| 특성 | 설명 |
|------|------|
| 장점 | **버스트 트래픽을 허용한다.** 잠시 요청이 없어 토큰이 가득 차면, 순간적으로 최대 용량만큼의 요청을 한꺼번에 처리 가능 |
| 단점 | 버스트 후에는 토큰이 다시 찰 때까지 요청 불가 |
| 적용 | AWS API Gateway, Nginx (기본 Rate Limiting 알고리즘) |

### Leaky Bucket

**Leaky Bucket**은 요청을 고정 크기 큐에 넣고, 큐에서 일정 속도로 꺼내 처리하는 방식이다.

```
┌─────────────┐
│ Queue       │  ← 요청이 큐에 쌓임
│ ■■■■■■■■■■ │  ← 큐가 가득 차면 새 요청 거부
└──────┬──────┘
       ↓ 일정 속도로 처리 (예: 초당 10개)
```

| 특성 | 설명 |
|------|------|
| 장점 | 출력 속도가 항상 일정하여 트래픽이 평탄화된다 |
| 단점 | 순간적으로 많은 요청이 와도 처리 속도가 일정하므로 응답 지연이 발생 |
| 적용 | 네트워크 트래픽 셰이핑 (패킷 전송 속도 제어) |

### Fixed Window Counter

시간을 고정 구간(예: 1분)으로 나누고, 각 구간에서의 요청 수를 카운트한다.

```
|←── 1분 (Window 1) ──→|←── 1분 (Window 2) ──→|
       [47/100]               [0/100]

문제: Window 1의 마지막 30초에 100건 + Window 2의 첫 30초에 100건
  → 연속 1분간 200건 처리 가능 (제한의 2배!)
```

이 **경계 문제(boundary problem)**가 Fixed Window의 최대 약점이다.

### Sliding Window Log

각 요청의 **타임스탬프(요청 시각)**를 모두 기록하고, 현재 시점부터 1분 전까지의 요청 수를 정확히 계산한다.

```
현재 시각: 10:01:30
저장된 타임스탬프: [10:00:31, 10:00:45, 10:01:02, 10:01:15, 10:01:28]
→ 10:00:30 이후 요청 = 5건 → 정확함

단점: 요청마다 타임스탬프를 저장하므로 메모리 사용량이 높다
     (요청 100만 건이면 100만 개의 타임스탬프 저장)
```

### Sliding Window Counter

Fixed Window의 경계 문제와 Sliding Window Log의 메모리 문제를 절충한 방식이다.

**왜 이 접근법이 필요한가?** Fixed Window는 경계에서 2배 트래픽을 허용하고, Sliding Window Log는 정확하지만 메모리가 많이 든다. Sliding Window Counter는 **이전 윈도우의 카운터와 현재 윈도우의 카운터, 단 2개의 숫자만으로** 현재 시점의 요청 수를 근사 계산한다.

**겹침 비율 계산의 원리:**

현재 시각이 윈도우의 25% 지점이라면, 현재 시점 기준 "1분 전~현재"라는 슬라이딩 윈도우는 이전 윈도우의 75%와 현재 윈도우의 25%가 겹친다.

```
|←── 이전 윈도우 ──→|←── 현재 윈도우 ──→|
                  ■■■■■■■■■■■■■■■■■■■■
                  |←─ 실제 슬라이딩 윈도우 (1분) ─→|
                  |← 이전 75% →|← 현재 25% →|

이전 윈도우 요청: 42건
현재 윈도우 요청: 18건
현재 윈도우 경과: 25%

근사 요청 수 = 이전 42건 × 겹침 비율 0.75 + 현재 18건 = 31.5 + 18 = 49.5 ≈ 50건
```

이 방식은 카운터 2개(이전 윈도우, 현재 윈도우)만 저장하면 되므로 메모리가 매우 효율적이면서도, Fixed Window의 경계 문제를 상당히 완화한다.

| 특성 | 설명 |
|------|------|
| 장점 | 메모리 효율적(카운터 2개) + 경계 문제 완화 |
| 단점 | 근사치이므로 완벽히 정확하지는 않다 |
| 적용 | 대부분의 API Rate Limiting에서 채택 |

---

## 3. 알고리즘 비교 요약

| 알고리즘 | 버스트 허용 | 메모리 | 정확도 | 구현 복잡도 |
|----------|-----------|--------|--------|-----------|
| Token Bucket | O | 낮음 (토큰 수 1개) | 높음 | 낮음 |
| Leaky Bucket | X | 낮음 (큐 크기) | 높음 | 낮음 |
| Fixed Window | O (경계에서 2배) | 낮음 (카운터 1개) | 낮음 | 낮음 |
| Sliding Log | X | 높음 (타임스탬프 N개) | 매우 높음 | 중간 |
| Sliding Counter | 부분적 | 낮음 (카운터 2개) | 높음 | 중간 |

---

## 4. 분산 환경 Rate Limiting (How - 분산)

### 중앙 집중식 (Redis 기반)

여러 대의 API 서버가 있을 때, 각 서버가 독립적으로 카운팅하면 전체 제한을 초과할 수 있다. 예를 들어 서버 3대에서 각각 100건을 허용하면 합계 300건이 처리된다. 이를 방지하기 위해 Redis 같은 중앙 저장소에서 글로벌 카운터를 관리한다.

```
[API Server 1] ──┐
[API Server 2] ──┼── [Redis] ← 글로벌 카운터 관리
[API Server 3] ──┘
```

아래는 Redis에서 Token Bucket을 구현하는 Lua 스크립트 예시이다. Redis에서 Lua 스크립트를 사용하는 이유는 **원자성(atomicity)** 때문이다. "토큰 확인 → 토큰 차감"을 별도 명령으로 실행하면, 두 명령 사이에 다른 요청이 끼어들어 동시성 문제가 발생할 수 있다. Lua 스크립트는 Redis 서버 내에서 단일 명령처럼 실행되어 이 문제를 방지한다.

```lua
-- Redis Lua 스크립트 (Token Bucket)
-- KEYS[1]: 사용자별 토큰 버킷 키 (예: "ratelimit:user123")
-- MAX_TOKENS: 버킷 최대 용량

local tokens = redis.call('GET', KEYS[1]) or MAX_TOKENS
if tonumber(tokens) > 0 then
    redis.call('DECR', KEYS[1])  -- 토큰 1개 차감
    return 1  -- 허용
else
    return 0  -- 거부 (429)
end
-- 별도의 TTL 설정으로 주기적 토큰 충전을 구현하거나,
-- 타임스탬프 기반으로 경과 시간에 따른 토큰 충전량을 계산한다
```

### API Gateway 레벨

| 서비스 | 지원 방식 |
|--------|----------|
| AWS API Gateway | Usage Plan + API Key (Token Bucket 알고리즘) |
| Kong | Rate Limiting Plugin (Token Bucket, Fixed Window 등 여러 알고리즘 선택 가능) |
| Nginx | `limit_req_zone` (Leaky Bucket 알고리즘) |
| Envoy | Local/Global Rate Limiting Filter |

---

## 5. API 스로틀링 설계

### 다층 Rate Limiting

하나의 계층에서만 Rate Limiting을 적용하면 우회가 가능하거나, 특정 유형의 공격에 취약하다. 따라서 여러 계층에서 서로 다른 기준으로 제한을 적용한다.

```
Layer 1: CDN/WAF 레벨 → IP별 초당 1,000 요청 (DDoS 방어)
Layer 2: API Gateway  → API Key별 분당 500 요청 (사용자별 제한)
Layer 3: Application  → 사용자별 엔드포인트당 분당 60 요청 (세밀한 제어)
```

### 응답 헤더 표준

Rate Limit에 걸렸을 때 클라이언트가 언제 재시도해야 하는지 알 수 있도록 표준 헤더를 포함한다.

```
HTTP/1.1 429 Too Many Requests
X-RateLimit-Limit: 100          ← 허용된 총 요청 수
X-RateLimit-Remaining: 0        ← 남은 요청 수
X-RateLimit-Reset: 1680000060   ← 제한이 초기화되는 Unix 타임스탬프
Retry-After: 30                 ← 30초 후 재시도하라는 의미
```

---

## 6. 실무 적용 가이드

| 시나리오 | 알고리즘 | 제한 단위 | 선택 이유 |
|----------|---------|----------|----------|
| 공개 API | Token Bucket | API Key + 엔드포인트 | 버스트 트래픽을 허용하면서 평균 속도를 제어 |
| 로그인 시도 | Sliding Window | IP + 계정 | 경계 문제 없이 정확한 카운팅으로 Brute Force 방지 |
| 결제 API | Fixed Window | 사용자 ID | 구현 단순. 결제는 빈도가 낮아 경계 문제 영향 적음 |
| 내부 MSA 통신 | Token Bucket | 서비스명 | 서비스 간 일시적 트래픽 증가를 허용 |

---

## 주의사항

- 분산 환경에서 Redis 기반 Rate Limiting 시 Redis 장애가 곧 Rate Limiting 해제를 의미한다. **Fail-Open(Redis 장애 시 모든 요청 허용)** vs **Fail-Close(Redis 장애 시 모든 요청 차단)** 정책을 사전에 결정하라. 일반적으로 공개 API는 Fail-Open, 보안 민감 API(로그인 등)는 Fail-Close가 적합하다.
- API Key 기반 Rate Limiting만으로는 DDoS를 막을 수 없다. 반드시 WAF/CDN 레벨의 IP 기반 제한과 함께 다층 방어를 적용하라.
- Rate Limit 응답(429)에는 반드시 `Retry-After` 헤더를 포함하여 클라이언트가 언제 재시도해야 하는지 알려주라.

### 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| API Rate Limiting | API Gateway Usage Plans | Cloud Endpoints / Apigee | Azure API Management |
| DDoS 방어 | AWS Shield + WAF | Cloud Armor | Azure DDoS Protection |
| Edge Rate Limiting | CloudFront Functions | Cloud CDN | Azure Front Door |

---

## 참고문헌

- [AWS API Gateway Throttling](https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-request-throttling.html)
- [Rate Limiting Algorithms - Redis Best Practices](https://redis.io/docs/latest/develop/use/rate-limiting/)
- [Google Cloud Armor Rate Limiting](https://cloud.google.com/armor/docs/rate-limiting-overview)
- [NGINX Rate Limiting](https://www.nginx.com/blog/rate-limiting-nginx/)
- [AWS SQS FIFO Quotas](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/quotas-messages.html)
