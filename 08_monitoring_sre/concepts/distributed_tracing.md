# 분산 추적 (Distributed Tracing)

## 등장 배경

모놀리식 애플리케이션(하나의 프로세스에서 모든 기능이 동작하는 구조)에서는 디버깅이 비교적 단순했다. 에러가 발생하면 하나의 스택 트레이스(함수 호출 경로 기록)를 확인하면 원인을 파악할 수 있었다.

그러나 마이크로서비스 환경에서는 하나의 사용자 요청이 5~20개의 서비스를 순차/병렬로 호출한다. "주문 API가 느리다"는 보고가 들어왔을 때, 문제가 API Gateway인지, 인증 서비스인지, 결제 서비스인지, 외부 PG사 연동인지 알 수 없었다. 각 서비스의 로그를 개별적으로 확인해도 **서비스 간 인과관계**가 보이지 않았다.

2010년, Google은 내부 분산 추적 시스템 **Dapper**에 대한 논문을 발표했다. 이 논문에서 Trace(하나의 요청 전체 경로)와 Span(각 서비스에서의 개별 작업 단위)이라는 핵심 데이터 모델이 제시되었으며, 이를 기반으로 Zipkin(2012, Twitter), Jaeger(2017, Uber/CNCF) 등의 오픈소스 도구가 등장했다.

## 핵심 데이터 모델: Trace와 Span의 구조

분산 추적은 **하나의 요청이 여러 서비스를 통과하는 전체 경로를 기록**하는 기술이다.

```
사용자 요청 → API Gateway → User Service → Payment Service → DB
                Span A         Span B          Span C       Span D
              ←─────────── Trace ID: abc-123 ──────────────→
```

| 개념 | 정의 | 역할 |
|------|------|------|
| **Trace** | 하나의 요청에 대한 전체 여정. 고유한 Trace ID로 식별 | 요청의 시작부터 끝까지를 하나의 단위로 묶음 |
| **Span** | Trace 내 개별 작업 단위 (서비스 호출 하나, DB 쿼리 하나 등) | 각 작업의 시작 시간, 종료 시간, 상태(성공/실패), 메타데이터를 기록 |
| **Span ID** | 각 Span의 고유 식별자 | 개별 Span을 구분 |
| **Parent Span ID** | 이 Span을 호출한 상위 Span의 ID | 부모-자식 관계를 표현하여 호출 트리를 구성 |
| **Baggage** | Span 간 전달되는 사용자 정의 키-값 쌍 | user_id, tenant_id 같은 비즈니스 컨텍스트를 전파 |

## Context Propagation: 서비스 간 추적 정보 전달 방식

**Context Propagation(컨텍스트 전파)**은 서비스 A가 서비스 B를 호출할 때, Trace ID와 Span ID를 함께 전달하는 메커니즘이다. 이것이 없으면 각 서비스의 Span이 개별적으로 존재하여 하나의 Trace로 연결할 수 없다.

### W3C Trace Context 표준

W3C(World Wide Web Consortium)가 2020년에 권고한 표준으로, 서로 다른 추적 도구(Jaeger, Zipkin, Datadog 등) 간에도 Trace 정보를 호환되게 전달할 수 있도록 HTTP 헤더 형식을 정의했다. OTel은 이 표준을 기본으로 사용한다.

```
HTTP Header 형식:
  traceparent: 00-<trace-id>-<span-id>-<flags>
  예: traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

  구성 요소:
    00           → 버전 (현재 00)
    4bf92f...    → 128비트 Trace ID (요청 전체를 식별)
    00f067...    → 64비트 Parent Span ID (현재 Span의 부모)
    01           → 플래그 (01=샘플링 대상, 00=샘플링 제외)

gRPC: Metadata 필드에 동일한 W3C Trace Context 형식으로 전달
Kafka/RabbitMQ: 메시지 헤더에 Trace Context를 삽입하여 비동기 호출도 추적
```

이 표준이 없었을 때는 Zipkin은 B3 헤더, AWS X-Ray는 X-Amzn-Trace-Id 등 각자 다른 헤더를 사용하여 도구 간 호환이 불가능했다.

## Trace 시각화 (Waterfall View)

Trace를 시각화하면 각 Span의 시작/종료 시간이 타임라인에 표시되어, 어느 구간에서 지연이 발생했는지 즉시 파악할 수 있다.

```
API Gateway  [████████████████████████████]  200ms (전체 요청)
  User Svc     [██████████]                   80ms
    DB Query      [████]                       30ms
  Payment Svc              [████████████]     100ms
    External API             [██████████]      80ms  ← 병목!
```

이 예시에서 Payment Service가 External API 호출에 80ms를 소비하고 있으며, 이것이 전체 응답시간의 40%를 차지하는 병목임을 즉시 확인할 수 있다.

## 도구 비교

| 도구 | 개발/관리 | 백엔드 저장소 | 특징 |
|------|----------|-------------|------|
| **Jaeger** | CNCF 졸업 프로젝트 | ES/Cassandra/Kafka | Kubernetes 네이티브, UI 내장, 성숙한 생태계 |
| **Zipkin** | Twitter에서 시작, 커뮤니티 운영 | ES/MySQL/Cassandra | 경량, B3 헤더 호환, 다양한 언어 SDK |
| **Grafana Tempo** | Grafana Labs | Object Storage (S3/GCS) | 인덱스를 최소화하여 저장 비용이 Jaeger(ES 백엔드) 대비 1/10 수준. Grafana 생태계와 긴밀 통합 |
| **AWS X-Ray** | AWS | AWS 관리형 | Lambda, API Gateway 등 AWS 서비스와 네이티브 통합. 운영 부담 없음 |

## 샘플링 전략: Head-based vs Tail-based의 기술적 차이

대규모 서비스에서 모든 트레이스를 저장하면 비용이 과다하므로 샘플링(일부만 선택 저장)이 필수이다. 핵심은 **언제 샘플링 결정을 내리느냐**이다.

### Head-based Sampling (요청 시작 시 결정)

```
작동 메커니즘:
1. 첫 번째 서비스(API Gateway)에서 요청이 도착하는 즉시 난수를 생성
2. 난수가 설정된 비율(예: 10%) 이내이면 traceparent 헤더의 플래그를 01(샘플링 대상)로 설정
3. 이후 모든 서비스는 이 플래그를 보고 Span을 기록할지 결정
4. 샘플링 결정은 첫 서비스에서 1회만 수행 → 나머지 서비스는 전달된 결정을 따름

장점: 구현이 단순하고 오버헤드가 거의 없음 (난수 1회 생성)
단점: 결정 시점에 이 요청이 에러가 날지, 느릴지 알 수 없음
      → 10% 샘플링이면 에러 요청도 90%가 버려질 수 있음
```

### Tail-based Sampling (요청 완료 후 결정)

```
작동 메커니즘:
1. 모든 서비스가 모든 요청의 Span을 일단 OTel Collector로 전송
2. Collector가 Trace ID별로 모든 Span을 메모리에 임시 버퍼링 (기본 30초~수 분)
3. Trace가 완성되면(모든 Span 도착 또는 타임아웃), 전체 Trace를 분석
4. 에러 발생, 응답시간 > 임계값 등 조건에 해당하면 저장, 아니면 삭제

장점: 에러/고지연 요청을 100% 수집 가능. 정상 요청만 버림
단점:
  - Collector가 결정 전까지 모든 Span을 메모리에 보관해야 함
    → 초당 10만 요청 × 평균 5 Span × 30초 버퍼 = 1,500만 Span 메모리 상주
  - Collector에 장애가 발생하면 버퍼의 데이터가 유실될 수 있음
  - 모든 Span이 네트워크를 통해 전송되므로 트래픽 비용 발생
```

### 실무 권장 조합

| 환경 | 전략 | 비율 |
|------|------|------|
| 개발/스테이징 | 전수 수집 | 100% |
| 프로덕션 일반 트래픽 | Head-based | 1~10% |
| 에러/고지연 요청 | Tail-based | 100% |

| 전략 | 결정 시점 | 장점 | 단점 |
|------|-----------|------|------|
| **Head-based** | 요청 시작 시 | 구현 간단, 오버헤드 낮음 | 중요 트레이스 누락 가능 |
| **Tail-based** | 요청 완료 후 | 에러/고지연만 수집 | 구현 복잡, 메모리 필요 |
| **Adaptive** | 트래픽 기반 동적 조절 | 비용 제어 용이 | 설정 복잡 |
| **Rate Limiting** | 초당 N개 고정 | 예측 가능한 비용 | 트래픽 급증 시 샘플링 비율 자동 감소 |

## 상관관계 ID (Correlation ID): 3축을 연결하는 핵심

```
Trace ID를 로그에 주입하여 Metrics/Logs/Traces 3축을 연결:

로그:    {"trace_id":"abc-123", "message":"payment failed", "duration_ms":5200}
트레이스: Trace abc-123 → API Gateway(50ms) → Payment(5100ms, ERROR) → DB(timeout)
메트릭:  abc-123 요청 시점의 에러율 급증, Payment Service CPU 95%

→ Grafana에서 메트릭 그래프 클릭 → 해당 시점의 Trace 목록 표시
→ Trace 클릭 → 해당 Trace의 로그 자동 필터링
→ 한 번의 클릭 흐름으로 로그/트레이스/메트릭 통합 조회
```

## 도입 효과

| 효과 | 구체적 설명 |
|------|-----------|
| **병목 식별** | Waterfall View에서 어느 서비스/구간에서 지연이 발생하는지 시각적으로 즉시 파악 |
| **의존성 맵** | 수집된 Trace 데이터를 분석하여 서비스 간 호출 관계(의존성 그래프)를 자동 생성 |
| **에러 추적** | 에러의 Root Cause(근본 원인) 서비스를 정확히 특정. "Payment Service가 에러를 반환했지만, 실제 원인은 DB 커넥션 풀 고갈" |
| **최적화 기회** | 불필요한 직렬 호출(A→B→C를 순차 실행)을 병렬화(A→[B,C] 동시 실행)할 기회를 발견 |
| **SLO 모니터링** | 서비스별 지연시간 기여도를 분석하여 SLO 위반의 원인 서비스를 특정 |

## 서비스 메시와의 연동

서비스 메시(Service Mesh)란 Istio, Linkerd 같은 도구로, 서비스 간 통신을 Sidecar Proxy(각 Pod에 자동 주입되는 프록시 컨테이너)가 중계하는 아키텍처이다.

```
Sidecar Proxy(Envoy)가 하는 일:
  - 모든 인바운드/아웃바운드 트래픽을 가로채서 자동으로 Span을 생성
  - 애플리케이션 코드 수정 없이 서비스 간 호출 추적이 가능

단, Context Propagation(헤더 전달)은 애플리케이션에서 해야 한다:
  - Envoy가 수신한 traceparent 헤더를, 다음 서비스 호출 시 그대로 포워딩해야 함
  - 이것을 하지 않으면 각 서비스의 Span이 별개의 Trace로 분리됨
  - OTel Auto-instrumentation이 이 헤더 전달을 자동으로 처리

[클라이언트] → [Envoy Proxy] → [앱 서비스] → [Envoy Proxy] → [다음 서비스]
                 (Span 생성)    (헤더 포워딩)    (Span 생성)
```

## Trace 기반 테스트

```
프로덕션 트레이스를 기반으로 통합 테스트를 자동 생성할 수 있다:

1. 프로덕션에서 주요 경로의 트레이스를 수집
   (예: 로그인 → 상품 검색 → 결제 경로)
2. 트레이스를 테스트 시나리오로 변환
   (각 Span의 입력/출력을 테스트 기대값으로 사용)
3. 스테이징 환경에서 재현하여 회귀 검증
   (코드 변경 후 동일 경로의 응답이 달라졌는지 확인)

도구: Tracetest (OpenTelemetry 기반 오픈소스)
```

## 실무 팁

```
1. 샘플링 비율과 비용 가이드
   - 개발/스테이징: 100% (전수 수집)
   - 프로덕션 일반: 1~10% (Head-based)
   - 에러/고지연: 100% (Tail-based)
   - 비용 참고: 1억 요청/일 × 100% 수집 = 약 $5,000/월
     (AWS X-Ray 기준, 2024년 공개 가격: $5/100만 Trace 기록 + $0.50/100만 Trace 검색)

2. Context Propagation 체크리스트
   - 서비스 메시(Envoy)가 자동 Span 생성하지만
   - HTTP 클라이언트에서 traceparent 헤더를 반드시 forwarding해야 함
   - OTel Auto-instrumentation이 이를 자동 처리
   - 비동기 통신(Kafka 등)에서는 메시지 헤더에 별도 삽입 필요

3. 클라우드별 분산 추적 서비스
   - AWS: X-Ray (Lambda, API Gateway 자동 통합)
   - GCP: Cloud Trace (1일 무료 Tier 제공)
   - Azure: Application Insights (APM 기능 포함)
   - 벤더 중립: OpenTelemetry + Jaeger/Tempo
```

---

> **관련 자료**: [Observability](observability.md) | [로깅](logging.md)

---

## 참고문헌 (References)

- [Google Dapper 논문 (2010)](https://research.google/pubs/pub36356/)
- [OpenTelemetry - Distributed Tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
- [Jaeger 공식 문서 - CNCF 프로젝트](https://www.jaegertracing.io/docs/)
- [W3C Trace Context 표준 (2020년 W3C 권고)](https://www.w3.org/TR/trace-context/)
- [Grafana Tempo 공식 문서](https://grafana.com/docs/tempo/latest/)
- [Google SRE Book - Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/)
