# Observability (관측 가능성)

## 등장 배경

2010년대 이전, 대부분의 시스템은 모놀리식 아키텍처(하나의 애플리케이션이 하나의 서버에서 동작하는 구조)로 운영되었다. 이때는 서버에 SSH로 접속하여 로그 파일을 `grep`으로 검색하거나, CPU/메모리 사용률 그래프를 보는 것만으로 문제를 파악할 수 있었다.

그러나 마이크로서비스 아키텍처(하나의 서비스를 수십~수백 개의 독립 서비스로 분리한 구조)가 보편화되면서 상황이 달라졌다. 하나의 사용자 요청이 API Gateway → 인증 서비스 → 주문 서비스 → 결제 서비스 → DB를 순차적으로 거치는 환경에서는, 어느 서비스에서 지연이 발생했는지, 어떤 경로로 에러가 전파되었는지 기존의 단순 모니터링으로는 파악이 불가능했다.

이러한 문제를 해결하기 위해 **Observability(관측 가능성)** 개념이 등장했다. Observability는 제어 이론(Control Theory)에서 유래한 용어로, "시스템의 외부 출력만으로 내부 상태를 추론할 수 있는 능력"을 의미한다.

## 개념: 모니터링과 Observability의 차이

모니터링과 Observability는 종종 혼동되지만 근본적인 차이가 있다.

- **모니터링(Monitoring)**: 사전에 정의한 대시보드와 알림 규칙으로 **이미 알고 있는 문제**를 감시하는 것이다. "CPU 사용률이 90%를 넘으면 알림을 보내라"와 같이, 무엇을 볼지 미리 정해두는 방식이다.
- **Observability**: **예측하지 못한 문제**까지 사후에 탐색할 수 있는 능력이다. Ad-hoc 질의(미리 정의되지 않은 즉석 쿼리)를 통해 "왜 특정 사용자의 요청만 느린가?", "왜 오후 3시에만 에러가 발생하는가?" 같은 질문에 답할 수 있다.

정리하면, 모니터링은 "무엇이 고장났는가?"에 답하고, Observability는 "왜 고장났는가?"까지 답할 수 있게 한다.

## 왜 3 Pillars(3대 축)인가?

분산 시스템에서 문제를 진단하려면 세 가지 서로 다른 관점의 데이터가 필요하다. 각 축은 단독으로는 불완전하며, 세 축이 결합될 때 비로소 문제의 전체 모습을 파악할 수 있다.

| 축 | 정의 | 왜 필요한가 | 특징 | 대표 도구 |
|----|------|------------|------|-----------|
| **Metrics** | 수치화된 시계열 데이터 (특정 시점의 수치를 시간순으로 기록한 데이터) | 이상 징후를 빠르게 감지해야 하므로 (수치 비교/집계가 즉시 가능) | 저장 비용 낮음, 집계에 최적 | Prometheus, Datadog |
| **Logs** | 이벤트별 텍스트 기록 (특정 시점에 발생한 사건의 상세 내용) | 에러의 구체적 원인과 맥락을 파악해야 하므로 (스택 트레이스, 에러 메시지 등) | 상세 맥락 제공, 저장 비용 높음 | ELK, Loki |
| **Traces** | 요청의 서비스 간 경로 추적 (하나의 요청이 어떤 서비스들을 거쳤는지 기록) | 분산 시스템에서 병목 지점과 에러 전파 경로를 파악해야 하므로 | 서비스 간 인과관계 파악 | Jaeger, Tempo |

### 3축의 상호 보완 관계: 실제 디버깅 흐름

```
1. Metrics → "무엇이 이상한가?"
   예: Grafana 대시보드에서 에러율이 0.1% → 5%로 급증한 것을 감지

2. Logs   → "어디서, 왜 발생했는가?"
   예: 에러가 발생한 시간대의 로그를 검색하여
       "payment-service: connection timeout to db-primary:5432" 메시지 확인

3. Traces → "어떤 경로로 전파되었는가?"
   예: 해당 에러가 포함된 Trace를 조회하여
       API Gateway → User Service(정상) → Payment Service(5초 지연) → DB(타임아웃)
       경로를 확인하고 Payment Service → DB 구간이 병목임을 특정
```

## Metrics 유형: 왜 4가지로 나뉘는가

시스템의 다양한 성격의 수치를 효율적으로 표현하려면, 단일 데이터 구조로는 부족하다. Prometheus는 네 가지 메트릭 유형을 제공하며, 각각 서로 다른 측정 목적에 최적화되어 있다.

| 유형 | 작동 방식 | 왜 필요한가 | 예시 |
|------|----------|------------|------|
| **Counter** | 0에서 시작하여 단조 증가만 하는 값. 리셋 시 0으로 돌아감 | 누적 횟수를 기록하고, `rate()` 함수로 초당 증가율을 계산하기 위해 | 총 요청 수, 총 에러 수 |
| **Gauge** | 증가와 감소가 모두 가능한 현재 시점의 값 | 현재 상태의 스냅샷이 필요한 경우 (비율, 현재량 등) | CPU 사용률(72%), 메모리 사용량(3.2GB), 대기 중인 요청 수(15) |
| **Histogram** | 관측값을 사전 정의된 구간(버킷)에 분류하여 분포를 기록. 예: 0~50ms 버킷에 1000건, 50~100ms에 500건 | 평균값만으로는 파악 불가능한 분포를 보기 위해. P99(상위 1% 최악 응답시간) 계산에 필수 | 응답시간 분포, 요청 크기 분포 |
| **Summary** | Histogram과 유사하지만, 백분위(Percentile)를 서버가 아닌 클라이언트(애플리케이션)에서 직접 계산 | 서버 측 집계가 불가능할 때 사용. 단, 여러 인스턴스의 Summary는 합산 불가 | P50, P99 응답시간 (단일 인스턴스 기준) |

## 구조화 로깅 (Structured Logging): 왜 필요한가

비구조화 로그는 사람이 읽기에는 편하지만, 기계가 파싱(텍스트를 분석하여 의미 있는 필드로 분리)하기 어렵다. 수십만 건의 로그에서 특정 사용자의 에러만 검색하려면, 로그가 일관된 구조(JSON 등)로 작성되어야 한다.

```json
// 비구조화 로그: 텍스트를 정규식으로 파싱해야 함 → 느리고 불안정
"2024-03-15 14:30:22 ERROR PaymentService: timeout connecting to DB"

// 구조화 로그: 각 필드가 키-값 쌍으로 분리되어 즉시 검색/필터 가능
{
  "timestamp": "2024-03-15T14:30:22Z",
  "level": "ERROR",
  "service": "payment",
  "message": "timeout connecting to DB",
  "trace_id": "abc-123",
  "duration_ms": 5000,
  "user_id": "user-456"
}
```

구조화 로그의 핵심 이점:
- **검색 속도**: `service=payment AND level=ERROR`처럼 필드 기반 검색이 가능하여, 풀텍스트 검색 대비 10~100배 빠름
- **3축 연결**: `trace_id` 필드를 통해 로그 → 트레이스 → 메트릭을 하나로 연결
- **비용 절감**: Loki 같은 도구에서는 레이블(label)만 인덱싱하므로, 구조화 로그가 인덱싱 비용을 크게 줄임

## OpenTelemetry (OTel): 왜 등장했는가

OTel 이전에는 각 백엔드(Prometheus, Jaeger, Datadog 등)마다 전용 SDK를 사용해야 했다. 예를 들어, Datadog에서 Jaeger로 트레이싱 백엔드를 변경하려면 애플리케이션 코드의 계측(instrumentation, 데이터를 수집하기 위해 코드에 삽입하는 장치) 부분을 전부 수정해야 했다.

OpenTelemetry는 CNCF(Cloud Native Computing Foundation) 프로젝트로, Metrics/Logs/Traces 3축을 **단일 표준 SDK**로 통합 수집한다. 백엔드를 변경할 때 애플리케이션 코드는 그대로 두고, Collector의 Exporter 설정만 변경하면 된다.

### OTel 데이터 흐름

```
[Application]
  └─ OTel SDK (계측 코드)
       └─ OTLP 프로토콜 (OpenTelemetry Protocol: OTel의 표준 데이터 전송 형식)
            └─ OTel Collector (중앙 수집/처리 서버)
                 ├─ Receiver: 다양한 포맷의 데이터를 수신 (OTLP, Jaeger, Zipkin 등)
                 ├─ Processor: 배치 처리, 불필요 데이터 필터링, 샘플링 수행
                 └─ Exporter: 처리된 데이터를 백엔드로 전송
                      ├─ Prometheus (Metrics)
                      ├─ Jaeger/Tempo (Traces)
                      └─ Loki/ES (Logs)
```

### OTel의 핵심 가치

| 가치 | 구체적 의미 |
|------|-----------|
| **벤더 중립** | 백엔드를 Datadog → Grafana Cloud로 변경해도 애플리케이션 코드 수정 불필요. Collector의 Exporter 설정만 변경 |
| **통합 표준** | Metrics/Logs/Traces를 하나의 SDK로 수집. 기존에는 Prometheus client + Jaeger client + Fluentd를 각각 설정해야 했음 |
| **Auto-instrumentation** | 코드 변경 없이 자동으로 HTTP 요청, DB 쿼리, gRPC 호출 등의 데이터를 수집 |
| **Context Propagation** | Trace ID를 자동으로 로그에 주입하여, 하나의 요청에 대한 메트릭/로그/트레이스를 연결 가능 |

### Auto-instrumentation 작동 방식

Auto-instrumentation은 언어별로 서로 다른 기술적 메커니즘을 사용한다.

| 언어 | 방식 | 작동 원리 | 상태 |
|------|------|----------|------|
| Java | javaagent (바이트코드 조작) | JVM이 클래스를 로딩할 때, 바이트코드(Java 소스가 컴파일된 중간 코드)를 실행 시점에 수정하여 계측 코드를 삽입한다. 원본 `.java` 파일은 변경되지 않음 | Stable |
| Python | monkey-patching | 프로그램 실행 시점에 기존 라이브러리의 함수를 계측 코드가 포함된 래퍼 함수로 동적 교체한다. 예: `requests.get()`을 호출하면 실제로는 OTel이 감싼 함수가 실행되어 요청 시간/상태를 자동 기록 | Stable |
| Node.js | require hook | Node.js의 모듈 로딩 시스템(`require()`)을 가로채어, 모듈이 로드될 때 자동으로 계측 코드를 주입한다 | Stable |
| Go | eBPF 기반 | eBPF(extended Berkeley Packet Filter)는 리눅스 커널 내부에서 안전하게 코드를 실행할 수 있는 기술이다. 애플리케이션 코드를 수정하지 않고 커널 수준에서 함수 호출, 네트워크 패킷 등을 추적한다. 바이너리 컴파일 후 수정이 어려운 Go 언어 특성상 이 방식이 채택됨 | Experimental |

## Observability 성숙도 모델

조직의 Observability 도입 수준을 5단계로 구분할 수 있다. 각 단계는 이전 단계의 기반 위에 구축된다.

```
Level 0: 로그만 있음 (SSH 접속해서 grep) — 장애 발생 시 어떤 서버에 접속해야 하는지부터 파악해야 함
Level 1: 중앙 집중 로깅 + 기본 메트릭 대시보드 — 한 곳에서 검색 가능하지만, 알림이 없어 장애를 수동 발견
Level 2: 알림 체계 구축, SLO 정의 — 장애를 자동 감지하고, 서비스 목표 수준을 수치로 관리
Level 3: 분산 트레이싱 도입, 3축 상관관계 — 메트릭에서 로그, 트레이스로 원클릭 이동하여 원인 분석
Level 4: AI 기반 이상 감지, 자동 복구 — 과거 패턴 학습으로 이상 징후를 사전 감지, 자동 대응
```

## 카디널리티 (Cardinality) 관리

**카디널리티(Cardinality)**란 메트릭에 부착된 레이블(label, 메트릭을 분류하기 위한 키-값 태그) 값의 고유한 종류 수를 의미한다. 카디널리티가 높으면 시계열(Time Series, 레이블 조합 하나당 생성되는 독립적인 데이터 스트림) 수가 폭증하여 저장 비용과 쿼리 시간이 급격히 증가한다.

### 왜 문제가 되는가: 구체적 수치로 이해

```
메트릭: http_requests_total

레이블이 {method, status, endpoint}일 때:
  method: 4종류 (GET, POST, PUT, DELETE)
  status: 5종류 (200, 201, 400, 404, 500)
  endpoint: 20종류
  → 4 × 5 × 20 = 400 시계열 (관리 가능)

여기에 user_id 레이블을 추가하면:
  user_id: 100만 종류
  → 4 × 5 × 20 × 1,000,000 = 4억 시계열 (TSDB 붕괴)
```

Prometheus의 권장 시계열 수는 인스턴스당 약 1,000만 이하이다 (Prometheus 공식 문서 기준). 4억 시계열은 어떤 TSDB도 감당할 수 없다.

### 관리 전략

```
- 레이블 값의 종류를 제한: 하나의 레이블당 고유값 1,000개 미만 권장
- user_id, request_id 같은 고유 식별자는 메트릭이 아닌 로그/트레이스에만 사용
- 메트릭은 집계된 통계에 집중: 개별 요청이 아닌 "서비스별", "엔드포인트별" 수준으로 집계
```

## 클라우드별 Observability 서비스 매핑

| 축 | AWS | GCP | Azure |
|----|-----|-----|-------|
| Metrics | CloudWatch Metrics | Cloud Monitoring | Azure Monitor Metrics |
| Logs | CloudWatch Logs | Cloud Logging | Azure Monitor Logs |
| Traces | X-Ray | Cloud Trace | Application Insights |
| 통합 | CloudWatch Container Insights | Google Cloud Operations | Azure Monitor |

---

> **관련 자료**: [Prometheus/Grafana](prometheus_grafana.md) | [분산 추적](distributed_tracing.md)

---

## 참고문헌 (References)

- [OpenTelemetry 공식 문서](https://opentelemetry.io/docs/)
- [Google SRE Book - Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/)
- [CNCF Observability Technical Advisory Group](https://github.com/cncf/tag-observability)
- [Grafana 공식 문서 - Observability](https://grafana.com/docs/)
- [Prometheus 메트릭 유형](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus Storage - TSDB 권장 사양](https://prometheus.io/docs/prometheus/latest/storage/)
