# API 설계

## 등장 배경

소프트웨어 시스템이 모놀리식에서 분산 아키텍처(MSA)로 전환되면서, 서비스 간 통신 방식이 핵심 설계 요소가 되었다. 모놀리식에서는 같은 프로세스 내 함수 호출로 데이터를 주고받았지만, 서비스가 분리되면 네트워크를 통한 통신이 필요하다.

이때 **API(Application Programming Interface)**가 서비스 간의 계약 역할을 한다. API는 "어떤 데이터를 어떤 형식으로 요청하면, 어떤 형식으로 응답하겠다"는 약속이다. 잘 설계된 API는 서비스 간 결합을 느슨하게 유지하면서도 명확한 통신을 가능하게 한다.

API 통신 기술도 진화해왔다:
- **2000년대**: SOAP/XML 기반의 무거운 프로토콜이 주류. 메시지 하나에 XML 헤더가 수 KB 추가됨
- **2010년대**: REST/JSON이 대중화. JSON은 XML 대비 메시지 크기가 평균 30~50% 작고, 사람이 읽기 쉬움
- **2015년 이후**: gRPC(Google, 2015 공개)와 GraphQL(Facebook, 2015 공개)이 등장. gRPC는 바이너리 직렬화로 REST 대비 메시지 크기를 60~80% 줄이고, GraphQL은 클라이언트가 필요한 데이터만 정확히 요청 가능

---

## 1. REST vs gRPC vs GraphQL

### 왜 여러 API 방식이 존재하는가

각 방식은 서로 다른 문제를 해결하기 위해 설계되었다:

- **REST**: 웹 표준(HTTP, URI, JSON)을 그대로 활용. 브라우저에서 직접 호출 가능. 공개 API에 적합
- **gRPC**: Protocol Buffers(바이너리 직렬화 포맷)와 HTTP/2를 사용하여 고성능 통신. MSA 내부 서비스 간 통신에 적합
- **GraphQL**: 클라이언트가 필요한 필드만 선택하여 요청. 복잡한 데이터 관계를 가진 조회에 적합

| 항목 | REST | gRPC | GraphQL |
|------|------|------|---------|
| 프로토콜 | HTTP/1.1 | HTTP/2 (다중 요청 병렬 처리) | HTTP/1.1 or 2 |
| 데이터 형식 | JSON (텍스트) | Protocol Buffers (바이너리) | JSON (텍스트) |
| 타입 시스템 | OpenAPI (선택사항) | Proto 파일 (필수, 컴파일 타임 검증) | Schema (필수, 런타임 검증) |
| 성능 | 보통 | 높음 — 직렬화/역직렬화 속도 REST 대비 최대 10배 빠름, 메시지 크기 60~80% 절감 (출처: gRPC 공식 벤치마크) | 보통 |
| 스트리밍 | 제한적 (SSE, WebSocket 별도) | 양방향 스트리밍 내장 | Subscription (WebSocket 기반) |
| 브라우저 지원 | 우수 (네이티브 지원) | 제한적 (gRPC-Web 프록시 필요) | 우수 |
| 적합 용도 | 공개 API, CRUD | 서비스 간 내부 통신, 저지연 | 복잡한 데이터 조회, 모바일 |

### REST 성숙도 모델 (Richardson Maturity Model)

REST API의 설계 수준을 4단계로 분류한 모델이다. Leonard Richardson이 제안하고 Martin Fowler가 정리했다.

```
Level 0: HTTP를 단순한 전송 터널로 사용 (단일 URI, POST만 사용)
  예: POST /api → body에 action: "getUser", id: 1

Level 1: 리소스 개념 도입 (URI로 리소스 구분)
  예: POST /users/1, POST /orders/5

Level 2: HTTP 메서드 활용 (GET, POST, PUT, DELETE로 행위 구분)
  예: GET /users/1, DELETE /orders/5

Level 3: HATEOAS (Hypermedia As The Engine Of Application State)
  → 응답에 다음 가능한 행위의 링크를 포함
  예: {"id": 1, "name": "김철수", "links": [{"rel": "orders", "href": "/users/1/orders"}]}
```

대부분의 실무 REST API는 Level 2 수준으로 설계된다.

### gRPC 통신 패턴

**gRPC**에서 **Protocol Buffers(Protobuf)**는 Google이 개발한 바이너리 직렬화 형식이다. JSON은 `{"name": "김철수", "age": 30}`처럼 필드 이름이 매번 포함되지만, Protobuf는 필드를 숫자로 매핑하여 필드 이름을 제거하고 값만 바이너리로 인코딩한다. 이 때문에 메시지 크기가 크게 줄어든다.

```
1. Unary:        Client ──req──→ Server ──res──→ Client
   (1요청-1응답, 일반 API 호출과 동일)

2. Server Stream: Client ──req──→ Server ══res══→ Client (다수)
   (1요청-N응답, 예: 실시간 주가 스트리밍)

3. Client Stream: Client ══req══→ Server ──res──→ Client
   (N요청-1응답, 예: 대용량 파일 업로드를 청크 단위로 전송)

4. Bidirectional:  Client ═══════════════════════ Server
   (N요청-N응답, 예: 실시간 채팅)
```

## 2. API 버저닝 전략

### 왜 버저닝이 필요한가

API를 이미 사용하는 클라이언트가 있는 상태에서 응답 구조를 변경하면, 기존 클라이언트가 깨진다. 하지만 기능 개선을 위해 API 변경은 불가피하다. **API 버저닝**은 기존 클라이언트에 영향을 주지 않으면서 새로운 API를 제공하는 전략이다.

| 전략 | 예시 | 장점 | 단점 |
|------|------|------|------|
| **URI 경로** | `/v1/users` | 명확하고 직관적, CDN 캐싱 용이 | URI 자체가 변경됨 |
| **헤더** | `Accept: application/vnd.api.v2+json` | URI가 깔끔하게 유지됨 | 브라우저에서 테스트 불편 |
| **쿼리 파라미터** | `?version=2` | 간편, 기본값 설정 가능 | CDN 캐싱이 복잡해짐 |
| **Content-Type** | `application/vnd.api.v2+json` | HTTP 표준 준수 | 설정이 복잡 |

### 버전 관리 원칙

- **하위 호환성 유지**: 필드 추가는 OK (기존 클라이언트는 새 필드를 무시), 필드 삭제/이름 변경은 새 버전으로 분리
- **Deprecation(폐기 예고) 공지**: 최소 6개월 전 알림, 마이그레이션 가이드 제공. Stripe는 API 버전을 날짜 기반으로 관리하며 2년간 이전 버전을 유지한다 (출처: Stripe API Versioning Policy).
- **최대 2개 버전 동시 운영**: v1(deprecated) + v2(current). 3개 이상 유지하면 운영 부담이 급증

## 3. Rate Limiting

### 왜 Rate Limiting이 필요한가

**Rate Limiting**은 일정 시간 내 허용되는 API 호출 횟수를 제한하는 기술이다. 제한이 없으면 악의적 클라이언트가 초당 수만 건의 요청을 보내 서버를 마비시킬 수 있고(DDoS 공격), 단일 클라이언트가 자원을 독점하여 다른 사용자에게 영향을 줄 수 있다.

### 주요 알고리즘

```
Token Bucket (토큰 버킷):
  - 버킷에 일정 속도로 토큰이 추가됨 (예: 초당 100개)
  - 요청 1건당 토큰 1개 소비, 토큰이 없으면 요청 거부 (HTTP 429)
  - 버킷에 토큰이 쌓여 있으면 순간적 버스트 트래픽도 허용
  - 예: 버킷 크기 200, 충전 속도 100/초 → 평상시 초당 100건, 순간 최대 200건

Sliding Window Counter (슬라이딩 윈도우 카운터):
  - 현재 시간 기준으로 이전 윈도우와 현재 윈도우의 요청 수를 가중 평균
  - 고정 윈도우의 경계 문제 해결: 윈도우 경계에서 2배 트래픽이 통과하는 문제를 방지
  - 메모리 효율적 (윈도우 2개 분량의 카운터만 저장)
```

### 다중 레벨 Rate Limiting

```
Level 1: IP 기반       → 10,000 req/min (DDoS 방어)
Level 2: 사용자 기반    → 1,000 req/min (공정 사용 보장)
Level 3: API 엔드포인트 → 100 req/min (민감 API: 결제, 비밀번호 변경)
Level 4: 글로벌        → 시스템 전체 처리량 상한 (전체 인프라 보호)
```

### 응답 헤더

Rate Limit 초과 시 서버는 다음 헤더를 포함하여 클라이언트에 상태를 알려야 한다:

```
HTTP/1.1 429 Too Many Requests
X-RateLimit-Limit: 1000          # 전체 허용량
X-RateLimit-Remaining: 0         # 남은 허용량
X-RateLimit-Reset: 1672531200    # 리밋 초기화 시각 (Unix timestamp)
Retry-After: 30                  # 재시도까지 대기 시간(초)
```

## 4. 인증/인가 패턴

### 인증과 인가의 차이

- **인증(Authentication)**: "당신은 누구인가?" — 사용자의 신원을 확인하는 과정
- **인가(Authorization)**: "당신은 이 작업을 할 수 있는가?" — 확인된 사용자의 권한을 확인하는 과정

### 인증 (Authentication) 방식

| 방식 | 동작 원리 | 적합 용도 |
|------|-----------|-----------|
| **API Key** | 고정된 문자열을 요청 헤더에 포함. 서버가 Key를 DB에서 검증 | 서버 간 통신, 공개 API (키 노출 주의) |
| **OAuth 2.0** | 사용자가 제3자 서비스(Google 등)에 인증을 위임. 토큰 기반 | 소셜 로그인, 서드파티 앱 연동 |
| **JWT** | JSON 형태의 토큰을 서명하여 발급. 서버가 DB 조회 없이 토큰 자체로 검증 가능 | MSA 서비스 간 인증 (무상태) |
| **mTLS** | 서버와 클라이언트가 서로의 인증서를 검증 (양방향 TLS) | Service Mesh, 내부 서비스 통신 |

### OAuth 2.0 + JWT 흐름

**OAuth 2.0**은 인증을 위임하는 프레임워크이고, **JWT(JSON Web Token)**는 인증 결과를 담는 토큰 형식이다. 둘을 조합하면 무상태(Stateless) 인증이 가능하다.

```
┌────────┐   ①로그인     ┌──────────┐
│ Client │────────────→ │ Auth     │
│        │←────────────│ Server   │
└───┬────┘  ②JWT 발급    └──────────┘
    │
    │ ③JWT 포함 요청 (Authorization: Bearer eyJhbGci...)
    ↓
┌──────────┐   ④JWT 검증 (서명만 확인하면 됨, Auth Server 재호출 불필요)
│ Resource │
│ Server   │   JWT 구조 = Header.Payload.Signature
└──────────┘   - Header: 서명 알고리즘 (예: RS256), 토큰 타입
               - Payload: 사용자 ID(sub), 만료시간(exp), 권한(roles)
               - Signature: Header + Payload를 비밀키로 서명 (위변조 방지)
```

### 인가 (Authorization) 패턴

| 모델 | 동작 방식 | 적합 상황 |
|------|-----------|-----------|
| **RBAC** (Role-Based Access Control) | 사용자에게 역할(Admin, User, Viewer) 부여, 역할별 권한 정의 | 일반 웹 서비스 |
| **ABAC** (Attribute-Based Access Control) | 속성(부서, 시간, IP, 디바이스 등) 조건의 조합으로 접근 제어 | 복잡한 정책 (예: "영업팀 + 업무시간 + 사내 IP"만 허용) |
| **ReBAC** (Relationship-Based Access Control) | 리소스와 사용자 간 관계(소유자, 팀원, 뷰어)로 접근 제어 | Google Drive 같은 공유 모델. Google Zanzibar 논문(2019) 기반 |

## 5. API 설계 모범 사례

### RESTful API 설계 규칙

```
# 리소스는 명사(복수형), 행위는 HTTP 메서드로
GET    /users          # 목록 조회
GET    /users/{id}     # 단건 조회
POST   /users          # 생성
PUT    /users/{id}     # 전체 수정 (모든 필드를 보내야 함)
PATCH  /users/{id}     # 부분 수정 (변경할 필드만 보내면 됨)
DELETE /users/{id}     # 삭제

# 중첩 리소스 (관계 표현)
GET /users/{id}/orders  # 해당 사용자의 주문 목록

# 필터링/정렬/페이지네이션
GET /users?status=active&sort=-created_at&page=2&size=20
# sort=-created_at : 마이너스(-)는 내림차순
```

### 에러 응답 표준화

에러 응답은 일관된 구조를 가져야 클라이언트가 에러를 프로그래밍적으로 처리할 수 있다:

```json
{
  "error": {
    "code": "INSUFFICIENT_BALANCE",
    "message": "잔액이 부족합니다",
    "details": {
      "current_balance": 5000,
      "required_amount": 10000
    },
    "trace_id": "abc-123-def"
  }
}
```

- `code`: 프로그래밍적 분기에 사용하는 고유 에러 코드
- `message`: 사람이 읽을 수 있는 설명
- `trace_id`: 분산 트레이싱에서 해당 요청을 추적하기 위한 ID

### 페이지네이션 방식

| 방식 | 동작 원리 | 장점 | 단점 |
|------|-----------|------|------|
| Offset | `LIMIT 20 OFFSET 40` → 41번째부터 20건 | 직관적, 특정 페이지 점프 가능 | 데이터가 많으면 OFFSET이 커질수록 성능 저하 (DB가 N건을 스킵해야 함) |
| Cursor | `WHERE id > {last_id} LIMIT 20` → 마지막 ID 이후 20건 | 인덱스 활용으로 일관된 성능 | 특정 페이지로 점프 불가 (순차 탐색만) |
| Keyset | Cursor와 유사하지만 복합 키(id + created_at) 활용 | 인덱스 활용, 고성능 | 정렬 기준이 인덱스에 포함되어야 함 |

## 6. 클라우드별 API 관리 서비스

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| API Gateway | API Gateway (REST/WebSocket) | Apigee (엔터프라이즈급) | API Management |
| gRPC 지원 | ALB (gRPC 타겟 지원) | Cloud Endpoints | API Management (gRPC 변환) |
| Rate Limiting | API Gateway 사용 계획(Usage Plan) | Apigee 쿼터(Quota) 정책 | API Management 정책 |
| 인증 | Cognito + API GW | Identity Platform | Azure AD B2C |

### 실무 팁

- API 응답 시간 벤치마크: P50 < 50ms, P99 < 200ms, P99.9 < 1s 권장. P99는 전체 요청의 99%가 이 시간 이내에 완료된다는 의미이다. Netflix는 내부적으로 P99.9를 핵심 SLI(Service Level Indicator)로 사용한다 (출처: Netflix Tech Blog).
- Rate Limiting 초과 시 `429 Too Many Requests`와 함께 `Retry-After` 헤더를 반드시 포함. 클라이언트가 재시도 시점을 알 수 있도록 해야 한다.
- gRPC는 REST 대비 직렬화/역직렬화 속도 최대 10배, 메시지 크기 최대 60~80% 절감 (출처: gRPC 공식 벤치마크, Protocol Buffers 문서). 단, 브라우저 직접 호출 시 gRPC-Web 프록시가 필요하므로 외부 공개 API에는 REST가 적합하다.
- GraphQL은 N+1 쿼리 문제에 주의. 예를 들어 사용자 10명의 주문을 조회할 때, 사용자 목록 1회 + 사용자별 주문 조회 10회 = 11회 DB 쿼리가 발생할 수 있다. **DataLoader 패턴**으로 사용자 ID를 모아 `WHERE user_id IN (1,2,...,10)` 한 번의 쿼리로 해결한다.

---

## 참고문헌 (References)

- [RESTful API Design - Microsoft Azure Architecture](https://learn.microsoft.com/en-us/azure/architecture/best-practices/api-design)
- [gRPC Official Documentation](https://grpc.io/docs/)
- [Google API Design Guide](https://cloud.google.com/apis/design)
- [OAuth 2.0 - RFC 6749](https://datatracker.ietf.org/doc/html/rfc6749)
- [Richardson Maturity Model - Martin Fowler](https://martinfowler.com/articles/richardsonMaturityModel.html)
- [Protocol Buffers Documentation](https://protobuf.dev/overview/)
