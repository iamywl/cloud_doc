# API Gateway

## 등장 배경

Lambda 같은 FaaS가 등장하면서, 함수를 HTTP 엔드포인트(클라이언트가 호출할 수 있는 URL)로 노출해야 하는 필요가 생겼다. Lambda 자체는 HTTP 서버가 아니므로 직접 URL을 가질 수 없다(Lambda Function URL은 2022년에 추가된 간소화 기능이다).

기존에 EC2에서 API를 운영할 때는 Nginx/ALB가 요청을 라우팅하고, 코드 내에서 인증/인가/Rate Limiting을 직접 구현해야 했다. API가 10개, 100개로 늘어나면 이러한 공통 기능이 각 서비스에 중복되는 문제가 발생했다.

API Gateway는 이 공통 기능(라우팅, 인증, 스로틀링, 캐싱, 요청 변환)을 하나의 관리형 서비스로 통합하여, 개발자가 비즈니스 로직에만 집중할 수 있게 한다.

---

## 1. API Gateway란?

클라이언트와 백엔드 서비스 사이에서 API 요청을 수신, 라우팅, 인증, 변환하는 **완전 관리형 서비스**이다. API Gateway(API 게이트웨이)는 모든 API 요청이 통과하는 단일 진입점(Single Entry Point) 역할을 한다.

---

## 2. REST API vs HTTP API — 왜 두 가지가 존재하고, 가격이 다른가

AWS는 원래 REST API만 제공했다. REST API는 캐싱, WAF 연동, 사용량 계획, VTL 템플릿 기반 요청/응답 변환 등 풍부한 기능을 갖추고 있었다. 그런데 실제 사용 패턴을 분석해보니, 대부분의 사용자는 이런 고급 기능을 사용하지 않고 단순히 "Lambda에 요청을 전달하고 응답을 반환"하는 프록시 통합만 사용하고 있었다.

AWS는 2019년 이 다수 사용자를 위해 HTTP API를 출시했다. 불필요한 기능을 제거하고 Lambda 프록시 통합에 최적화함으로써, 내부 처리 파이프라인이 단순해져 지연이 줄고 비용이 낮아진 것이다.

### 가격 차이의 근본 원인

| 항목 | REST API ($3.50/1M) | HTTP API ($1.00/1M) |
|------|---------------------|---------------------|
| 요청 처리 파이프라인 | 7단계 (매핑 템플릿, 모델 검증, 캐시 조회, WAF 검사 등) | 3단계 (라우팅, 인증, 통합) |
| 캐시 | 내장 캐시 클러스터 운영 | 미지원 |
| WAF 연동 | 지원 (WAF 규칙 평가 비용 포함) | 미지원 |
| 사용량 계획 | API Key + Quota 관리 인프라 | 미지원 |
| 요청/응답 변환 | VTL(Velocity Template Language) 엔진 실행 | 미지원 |
| 지연 | ~10ms (파이프라인이 길어서) | ~5ms (파이프라인이 짧아서) |

REST API가 3.5배 비싼 이유는 캐시 클러스터, WAF 평가, VTL 엔진, 사용량 추적 인프라를 내부적으로 운영하기 때문이다. HTTP API는 이 모든 것을 제거하여 비용을 70% 낮추고 지연을 50% 줄였다.

| 항목 | REST API | HTTP API |
|------|----------|----------|
| 비용 | $3.50/1M 요청 | $1.00/1M 요청 |
| 지연 | ~10ms | ~5ms |
| 캐싱 | 지원 | 미지원 |
| WAF 연동 | 지원 | 미지원 |
| 사용량 계획 | 지원 (API Key + Quota) | 미지원 |
| 요청/응답 변환 | VTL 템플릿 지원 | 미지원 |
| 인증 | IAM, Cognito, Lambda Authorizer | IAM, Cognito, JWT |
| 프록시 통합 | Lambda, HTTP, AWS 서비스 | Lambda, HTTP |

```
선택 가이드:

REST API 선택:
  → 캐싱, WAF, 사용량 계획이 필요한 공개 API
  → 요청/응답 변환이 필요한 레거시 시스템 연동
  → API Key 기반 제3자 API 관리 (파트너 API 등)

HTTP API 선택:
  → Lambda 프록시 통합 (대부분의 일반적인 API)
  → 비용 최적화가 중요한 경우 (70% 저렴)
  → JWT 기반 인증 (Cognito, Auth0)
  → 대부분의 새 프로젝트에 권장
```

---

## 3. WebSocket API — 왜 서버리스에서 실시간 통신이 가능한가

기존 서버리스는 요청-응답 모델이라 서버에서 클라이언트로 능동적으로 데이터를 보낼 수 없었다. WebSocket API는 이 제한을 해결하기 위해 클라이언트와 API Gateway 사이에 양방향 연결을 유지하고, 서버 측에서 Management API를 통해 특정 연결에 메시지를 푸시할 수 있게 한다.

```
WebSocket API 동작 흐름:

[클라이언트]
    │
    │ ws://api.example.com  (WebSocket 프로토콜로 연결)
    ↓
[API Gateway WebSocket]
    │
    ├── $connect    → [Lambda: 연결 처리]
    │                  → connectionId(각 연결의 고유 식별자)를 DynamoDB에 저장
    │
    ├── $disconnect → [Lambda: 연결 해제]
    │                  → DynamoDB에서 connectionId 삭제
    │
    ├── sendMessage → [Lambda: 메시지 처리]
    │                  → DynamoDB에서 수신 대상의 connectionId 조회
    │                  → API GW Management API를 호출하여 해당 연결에 메시지 푸시
    │
    └── $default    → [Lambda: 기본 라우트]

과금 구조:
  연결 시간: $0.25/1M 연결 분(connection minutes)
  메시지: $1.00/1M 메시지

비용 예시:
  1,000명이 평균 30분 접속 시:
  연결 시간: 1,000 × 30 = 30,000분/일 = 900,000분/월 ≈ $0.23/월
  메시지 (사용자당 100건/일): 1,000 × 100 × 30 = 3M 메시지/월 = $3.00/월
  합계: ~$3.23/월 (EC2 기반 Socket.io 서버 대비 매우 저렴)
```

---

## 4. 인증과 인가

API Gateway는 백엔드 Lambda가 실행되기 전에 인증을 수행하여, 인증되지 않은 요청이 Lambda를 호출하지 못하게 한다. 이는 Lambda 실행 비용을 절약하고 보안을 강화한다.

```
인증 방식 비교:

1. IAM 인증
   → AWS SigV4 서명 (AWS SDK가 요청에 서명을 추가하는 프로토콜)
   → 서비스 간 통신, AWS 내부 API에 적합
   → IAM Role/Policy로 세밀한 권한 제어

2. Cognito User Pool
   → JWT 토큰 (JSON Web Token, 사용자 정보와 서명이 포함된 인증 토큰) 기반 인증
   → 회원 가입/로그인/소셜 로그인 통합
   → User Pool Authorizer가 토큰 검증 (Lambda 호출 없이 API GW 내부에서 처리)

3. Lambda Authorizer
   → 커스텀 인증 로직을 Lambda 함수로 구현
   → 레거시 토큰 형식, 서드파티 OAuth 등 비표준 인증 지원
   → 인증 결과 캐싱 가능 (최대 3,600초). 캐싱하면 반복 요청 시 Lambda 호출 비용 절감

권한 검증 흐름:
  [클라이언트 요청]
       │
       ↓
  [API Gateway] → [Authorizer 검증]
                   │            │
                   ↓ 성공       ↓ 실패
              [Lambda 실행]  [403 Forbidden 반환]
                               (Lambda 호출 없이 차단)
```

---

## 5. 스로틀링 (Throttling)

스로틀링(Throttling)은 단위 시간당 허용되는 요청 수를 제한하여 백엔드를 과부하로부터 보호하는 메커니즘이다.

| 수준 | 설정 | 목적 |
|------|------|------|
| 계정 레벨 | 리전당 10,000 RPS (AWS 기본값) | 계정 전체의 API를 보호 |
| 스테이지 레벨 | 커스텀 설정 | dev/staging/prod 환경별 제한 |
| 메서드 레벨 | 라우트별 설정 | 비용이 큰 특정 API만 별도 제한 |
| 사용량 계획 | API Key별 Quota/Rate | 제3자(파트너/고객)에게 API를 제공할 때 사용 |

```
사용량 계획 예시 (외부 파트너에게 API 제공 시):

Free Plan:
  Rate Limit : 10 RPS (초당 최대 10건)
  Burst      : 20 (순간적으로 20건까지 허용)
  Quota      : 10,000 요청/월

Pro Plan:
  Rate Limit : 100 RPS
  Burst      : 200
  Quota      : 1,000,000 요청/월

스로틀링 시: 429 Too Many Requests 응답
  → 클라이언트는 지수 백오프(1초 → 2초 → 4초)로 재시도해야 함
```

---

## 6. 캐싱 (REST API 전용)

캐싱은 동일한 요청에 대해 Lambda를 반복 호출하지 않고 이전 응답을 재사용하는 기능이다. REST API에서만 지원된다.

```
API Gateway 캐싱 동작:

[클라이언트] → [API GW 캐시] → 히트 → [캐시된 응답 반환] (Lambda 호출 없음)
                    │
                    └── 미스 → [Lambda 호출] → 응답 캐시에 저장

캐시 설정:
  용량   : 0.5GB ~ 237GB
  TTL    : 0 ~ 3,600초 (기본 300초)
  비용   : $0.02/hr (0.5GB) ~ $3.80/hr (237GB)
  캐시 키 : URL 경로 + 쿼리 파라미터 + 지정 헤더의 조합

캐시 무효화:
  → Cache-Control: max-age=0 헤더로 강제 갱신
  → 콘솔/API에서 수동 플러시
  → TTL 만료 시 자동 갱신

비용 대비 효과 판단:
  캐시 0.5GB = $0.02/hr = ~$14.4/월
  Lambda 비용 절감량 = (캐시 히트 수) × (Lambda 1회 실행 비용)
  → 초당 10건 이상 동일 요청이 있을 때 비용 절감 효과가 발생
  → 트래픽이 적으면 캐시 비용이 Lambda 비용보다 높아질 수 있음
```

---

## 7. 통합 패턴

```
Lambda 프록시 통합 (가장 일반적):
  API GW → Lambda (event에 HTTP 메서드, 경로, 헤더, 바디 등 전체 요청 정보 전달)
  → Lambda가 statusCode, headers, body 형식으로 응답 구성

AWS 서비스 직접 통합 (Lambda 없이 연동):
  API GW → DynamoDB (PutItem/GetItem)
  API GW → SQS (SendMessage)
  API GW → Step Functions (StartExecution)
  API GW → S3 (GetObject/PutObject)
  → Lambda를 거치지 않으므로 Lambda 비용 0 + 지연 ~50% 감소
  → 단순 CRUD나 메시지 전달에 적합

HTTP 통합:
  API GW → 외부 HTTP 엔드포인트
  → 기존 API 앞에 API Gateway를 배치하여 인증/스로틀링 추가
```

---

> **핵심 정리**: 대부분의 새 프로젝트는 HTTP API + Lambda 프록시 통합으로 충분하다. REST API는 캐싱, WAF, 사용량 계획이 필요한 공개 API에 선택한다. Lambda 없이 AWS 서비스를 직접 연동하면 비용과 지연을 동시에 줄일 수 있다.

## 실무 팁

```
1. REST API($3.50/1M) vs HTTP API($1.00/1M)
   → 기능 차이를 확인하고, 캐싱/WAF/사용량 계획이 불필요하면 HTTP API 선택.
   → 월 1,000만 요청 시 차이: $35 vs $10 = 연 $300 절감 (AWS 요금 페이지 기준)
2. API GW → DynamoDB 직접 통합 시 Lambda 비용 제거 + 지연 ~50% 감소.
   → 단순 CRUD에 적합. 복잡한 비즈니스 로직이 필요하면 Lambda 사용.
3. WebSocket API 비용: 소규모(1,000명 이하)에서는 월 수 달러로 매우 저렴.
   → 다만 연결이 수만 건으로 늘면 DynamoDB 연결 관리 비용도 함께 증가.
4. 캐시 0.5GB = $14.4/월. 트래픽이 적으면 캐시를 끄는 것이 더 저렴.
5. Custom Domain + ACM 인증서로 API 엔드포인트를 브랜드 도메인으로 매핑 가능.
```

## 멀티 클라우드 API Gateway 비교

| 항목 | AWS API Gateway | Azure API Management | GCP API Gateway |
|------|----------------|---------------------|-----------------|
| 서버리스 통합 | Lambda | Functions | Cloud Functions |
| WebSocket | 지원 | 지원 | 미지원 |
| 무료 티어 | 1M 요청/월 (12개월) | 100만 호출/월 (Consumption) | 2M 요청/월 |

## 참고문헌 (References)

- [AWS API Gateway 개발자 안내서](https://docs.aws.amazon.com/apigateway/latest/developerguide/welcome.html)
- [AWS API Gateway 요금](https://aws.amazon.com/api-gateway/pricing/)
- [AWS API Gateway REST vs HTTP API](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-vs-rest.html)
- [Azure API Management 문서](https://learn.microsoft.com/en-us/azure/api-management/)
- [GCP API Gateway 문서](https://cloud.google.com/api-gateway/docs)
