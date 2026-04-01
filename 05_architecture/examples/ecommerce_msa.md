# 이커머스 MSA 설계 예제

## 등장 배경

이 예제는 왜 이커머스 플랫폼에 MSA가 필요한지를 다룬다. 초기 이커머스 서비스는 모놀리식(하나의 배포 단위에 모든 기능 포함)으로 시작하지만, 규모가 커지면 다음 문제에 직면한다:

- **배포 병목**: 상품 카탈로그 수정을 위해 결제 기능까지 포함된 전체 시스템을 재배포해야 함
- **확장 비효율**: 상품 검색 트래픽이 급증해도 결제, 배송 모듈까지 함께 확장해야 함
- **장애 전파**: 추천 서비스의 메모리 누수로 결제까지 중단되는 사고 발생

실제로 Amazon은 2001년경 모놀리식에서 MSA로 전환하여, 배포 시간을 11.6시간에서 수 분으로 단축하고 팀별 독립 배포를 달성했다 (출처: Amazon re:Invent 2015).

---

## 시나리오

월 1,000만 MAU(Monthly Active Users, 월간 활성 사용자), 일 100만 주문을 처리하는 이커머스 플랫폼을 MSA로 설계한다.

규모 산정:
- 일 100만 주문 → 피크 시간(오후 8~10시) 집중 시 초당 약 280 TPS(Transactions Per Second)
- 상품 조회는 주문의 약 100배 → 초당 약 28,000 QPS(Queries Per Second)

## 1. 서비스 분리 (Bounded Context)

**Bounded Context(경계 컨텍스트)**란 하나의 도메인 모델이 일관된 의미를 가지는 범위다. 이커머스에서 "상품"은 카탈로그에서는 이름/가격/이미지를, 재고에서는 SKU/수량을, 배송에서는 무게/크기를 의미한다. 이런 의미의 차이가 있는 지점이 서비스 분리 경계가 된다.

```
┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐
│ 상품   │  │ 주문   │  │ 결제   │  │ 배송   │
│Service │  │Service │  │Service │  │Service │
│ [DB]  │  │ [DB]  │  │ [DB]  │  │ [DB]  │
└───┬────┘  └───┬────┘  └───┬────┘  └───┬────┘
    │           │           │           │
┌───┴────┐  ┌───┴────┐  ┌───┴────┐  ┌───┴────┐
│ 사용자 │  │ 장바구니│  │ 재고   │  │ 알림   │
│Service │  │Service │  │Service │  │Service │
│ [DB]  │  │[Redis] │  │ [DB]  │  │ [Queue]│
└────────┘  └────────┘  └────────┘  └────────┘
```

| 서비스 | 책임 | DB 선택 | 왜 이 DB를 선택하는가 |
|--------|------|---------|----------------------|
| 상품 | 카탈로그, 검색, 리뷰 | Elasticsearch + RDS | Elasticsearch: 전문 검색(형태소 분석, 자동완성). RDS: 상품 마스터 데이터의 ACID 보장 |
| 주문 | 주문 생성/관리/이력 | RDS (PostgreSQL) | 주문 데이터는 정합성이 핵심. ACID 트랜잭션으로 주문-결제-재고 일관성 보장 |
| 결제 | PG(Payment Gateway) 연동, 환불, 정산 | RDS + Event Store | 감사 추적(언제 누가 얼마를 결제했는지) 필수. Event Store로 모든 결제 이벤트를 불변 로그로 저장 |
| 배송 | 배송 추적, 물류 연동 | MongoDB | 배송사마다 데이터 구조가 다름. MongoDB의 유연한 스키마(schemaless)가 적합 |
| 사용자 | 인증, 프로필, 등급 | RDS + Redis(세션) | 관계형 데이터(사용자-등급-포인트 관계) + Redis로 세션 캐싱(빠른 인증 확인) |
| 장바구니 | 임시 저장, 만료 관리 | Redis | 장바구니는 영속성보다 속도가 중요. TTL(Time To Live)로 7일 후 자동 만료 |
| 재고 | 실시간 재고 관리 | Redis + RDS | Redis: 동시성 제어(원자적 DECRBY 명령). RDS: 재고 데이터의 영속적 저장 |
| 알림 | Push/SMS/Email 발송 | SQS + DynamoDB | 비동기 처리(대량 알림 발송). DynamoDB: 발송 이력 관리(사용자별 알림 조회) |

## 2. 전체 아키텍처

```
[CDN] → [WAF] → [ALB]
                  ↓
         ┌── API Gateway ──┐
         │  (Kong/AWS APIGW)│
         │  - JWT 검증      │  ← 모든 요청의 인증을 여기서 일괄 처리
         │  - Rate Limiting │  ← IP별 10,000 req/min, 사용자별 1,000 req/min
         │  - 라우팅        │  ← URL 패턴별 적절한 서비스로 전달
         └───────┬──────────┘
                 │
    ┌────────────┼────────────┐
    ↓            ↓            ↓
[Web BFF]   [Mobile BFF]  [Partner API]
    │            │            │
    └────────────┼────────────┘
                 │
    ┌────┬───────┼───────┬────┐
    ↓    ↓       ↓       ↓    ↓
  상품  주문    결제    배송  사용자
                 │
            [Kafka Cluster]
            (이벤트 버스)  ← 서비스 간 비동기 이벤트 전달
```

**각 구성 요소의 역할**:
- **CDN(Content Delivery Network)**: 정적 자산(이미지, JS, CSS)을 사용자 가까이에서 전달
- **WAF(Web Application Firewall)**: SQL Injection, XSS 등 웹 공격 차단
- **ALB(Application Load Balancer)**: 요청을 API Gateway 인스턴스들에 분산
- **BFF(Backend for Frontend)**: 클라이언트 유형별 맞춤 API. 모바일 BFF는 데이터 최소화, 웹 BFF는 풍부한 데이터 제공

## 3. 주문 처리 흐름 (Saga Orchestration)

**Saga 패턴**은 여러 서비스에 걸친 분산 트랜잭션을 로컬 트랜잭션의 연쇄로 처리하고, 실패 시 보상 트랜잭션을 역순으로 실행하는 패턴이다. 여기서는 주문 서비스가 **Orchestrator(조율자)** 역할을 수행한다.

```
정상 흐름:
1. 주문 서비스: 주문 생성 (상태: PENDING)
2. 재고 서비스: 재고 차감 요청 → 성공 (Redis 원자적 연산)
3. 결제 서비스: 결제 처리 요청 → PG사 승인 성공
4. 주문 서비스: 상태 변경 (PENDING → CONFIRMED)
5. 배송 서비스: 배송 요청 (Kafka 비동기 이벤트)
6. 알림 서비스: 주문 확인 알림 발송 (Kafka 비동기 이벤트)

실패 시 (3단계 결제 실패):
3. 결제 서비스: PG사 승인 실패
→ 2'. 재고 서비스: 재고 복원 (보상 트랜잭션)
→ 1'. 주문 서비스: 주문 취소 (상태: CANCELLED, 보상 트랜잭션)
→ 알림 서비스: 주문 실패 알림 발송
```

## 4. 핵심 설계 포인트

### 재고 동시성 제어

수백 명이 동시에 같은 상품을 주문할 때, 재고를 정확하게 관리하려면 **원자적(Atomic) 연산**이 필요하다. Redis의 Lua Script를 사용하여 "재고 확인 + 차감"을 하나의 원자적 연산으로 수행한다.

**Lua Script**는 Redis에 내장된 경량 스크립팅 언어로, 여러 Redis 명령을 서버 내부에서 원자적으로 실행한다. 중간에 다른 클라이언트의 명령이 끼어들 수 없으므로 동시성 문제가 발생하지 않는다.

```lua
-- Redis Lua Script: 원자적 재고 차감
-- KEYS[1] = 재고 키 (예: "stock:product:123")
-- ARGV[1] = 차감할 수량 (예: 2)
EVAL "
  local stock = redis.call('GET', KEYS[1])    -- 현재 재고 조회
  if tonumber(stock) >= tonumber(ARGV[1]) then -- 재고 >= 요청 수량인지 확인
    redis.call('DECRBY', KEYS[1], ARGV[1])     -- 재고 차감 (원자적)
    return 1                                    -- 성공
  end
  return 0                                      -- 재고 부족
" 1 "stock:product:123" 2

-- GET과 DECRBY 사이에 다른 요청이 끼어들 수 없음 → 재고가 음수가 되지 않음
```

### 장애 격리

서비스 간 호출 시 장애가 전파되지 않도록 하는 패턴들이다:

| 패턴 | 적용 위치 | 동작 방식 | 구현 값 |
|------|-----------|-----------|---------|
| **서킷 브레이커** | 결제 → PG사, 배송 → 물류사 | 연속 실패가 임계치를 넘으면 호출을 차단(Open)하여 백엔드 보호 | 실패 임계치: 최근 10건 중 5건 실패 시 Open. Open 유지: 30초. Half-Open 테스트: 1건 |
| **Bulkhead** | 서비스별 스레드풀 격리 | 결제 서비스 호출이 느려져도 상품 조회용 스레드풀은 영향 없음 | 서비스별 스레드풀 크기: 10~50 |
| **Timeout** | 모든 서비스 간 통신 | 응답을 무한 대기하지 않도록 제한 | 기본 3초, PG사 연동 5~10초 |
| **Retry + Backoff** | 일시적 실패에 대한 재시도 | 1차 100ms, 2차 200ms, 3차 400ms (지수 증가)로 재시도 | 최대 3회, Jitter(무작위 편차) 추가 |
| **Fallback** | 추천 서비스 장애 시 | 추천 서비스가 응답하지 않으면 미리 캐싱된 인기 상품 목록 반환 | 캐시 갱신 주기: 1시간 |

### 모니터링 구성

MSA에서는 하나의 요청이 여러 서비스를 거치므로, 어디서 지연이 발생했는지 추적하는 **분산 트레이싱**이 필수다.

```
서비스 → OpenTelemetry SDK → Jaeger (분산 트레이싱: 요청의 서비스 간 경로 추적)
서비스 → Prometheus 메트릭   → Grafana (대시보드: CPU, 메모리, 응답시간 시각화)
서비스 → Fluentd 로그 수집   → Elasticsearch (중앙 로깅: 모든 서비스 로그를 한곳에서 검색)

핵심 모니터링 지표:
- 주문 성공률: 목표 99.9% 이상
- P99 응답 지연: 목표 200ms 이내
- 재고 불일치 건수: Redis 재고와 RDS 재고의 차이 (0이어야 정상)
```

## 5. 확장 전략

각 서비스의 부하 특성에 맞는 확장 전략을 적용한다:

| 서비스 | 스케일링 기준 | 전략 | 구체적 수치 |
|--------|---------------|------|-------------|
| 상품 (검색) | 검색 QPS | HPA(Horizontal Pod Autoscaler) + Elasticsearch 노드 확장 | QPS 1,000/Pod 기준 오토스케일 |
| 주문 | 주문 TPS | HPA + DB Read Replica (읽기 분산) | TPS 100/Pod 기준, Read Replica 3대 |
| 결제 | 결제 TPS | HPA (PG사 Rate Limit 고려하여 최대 인스턴스 수 제한) | PG사 허용 TPS 내에서 확장 |
| 장바구니 | 동시 세션 수 | Redis Cluster 샤딩 (데이터를 여러 Redis 노드에 분산 저장) | 노드당 메모리 사용률 70% 기준 확장 |

---

## 참고문헌 (References)

- [Building Microservices on AWS](https://docs.aws.amazon.com/whitepapers/latest/microservices-on-aws/microservices-on-aws.html)
- [Saga Pattern - Microsoft Azure Architecture](https://learn.microsoft.com/en-us/azure/architecture/reference-architectures/saga/saga)
- [Microservices Architecture on Google Cloud](https://cloud.google.com/architecture/microservices-architecture-introduction)
- [Distributed Sagas - Caitie McCaffrey](https://www.youtube.com/watch?v=0UTOLRTwOX0)
- [The Twelve-Factor App](https://12factor.net/)
