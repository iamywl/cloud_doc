# 08. 모니터링·SRE (Monitoring & Site Reliability Engineering) - 솔루션

> Q86~Q93 문제에 대한 개념 설명과 풀이입니다.
> 각 개념은 위키 스타일로 상호 참조되며, 관련 시스템 설계 문서와 연결됩니다.

---

## 목차

1. [Observability 3축](#1-observability-3축)
2. [Prometheus/Grafana 스택](#2-prometheusgrafana-스택)
3. [4 Golden Signals](#3-4-golden-signals)
4. [분산 트레이싱(Distributed Tracing)](#4-분산-트레이싱distributed-tracing)
5. [알림(Alerting) 설계](#5-알림alerting-설계)
6. [대규모 로그 수집 파이프라인](#6-대규모-로그-수집-파이프라인)
7. [SLO 기반 운영(Error Budget)](#7-slo-기반-운영error-budget)
8. [OpenTelemetry](#8-opentelemetry)

---

## 1. Observability 3축

> **관련 문제:** [Q86](../questions/08_monitoring_sre.md#q86-observability의-3대-축metrics-logs-traces을-설명하시오-초급)
> **관련 설계:** [시스템 설계 - 모니터링](../system_design/01_monitoring.md)

### 개념 정의

Observability(관측 가능성)란 시스템 외부에서 수집할 수 있는 데이터(Metrics, Logs, Traces)를 통해 시스템 내부의 상태를 추론할 수 있는 능력이다. 전통적 모니터링이 사전 정의된 대시보드로 "알려진 문제"를 감시하는 것이라면, Observability는 "알려지지 않은 문제"까지 탐색할 수 있게 한다.

### Metrics (메트릭)

수치화된 시계열 데이터로, 시스템 상태를 집계된 숫자로 표현한다.

- **특징**: 저장 비용이 낮고, 집계·비교·알림에 최적화
- **유형**: Counter(누적), Gauge(현재값), Histogram(분포), Summary(백분위)
- **도구**: [Prometheus](#2-prometheusgrafana-스택), CloudWatch, Datadog
- **활용**: "전체 시스템이 정상인가?" → 이상 징후 탐지의 첫 단계

### Logs (로그)

개별 이벤트의 상세 기록으로, 비정형 또는 구조화된 텍스트 형태이다.

- **특징**: 풍부한 맥락 정보 제공, 저장 비용이 높음
- **구조화 로그**: JSON 형태로 파싱·검색이 용이 (`{"level":"error","msg":"timeout","service":"payment"}`)
- **도구**: ELK Stack, Grafana Loki, CloudWatch Logs
- **활용**: "무슨 일이 일어났는가?" → 원인 분석 ([로그 파이프라인](#6-대규모-로그-수집-파이프라인) 참고)

### Traces (트레이스)

분산 시스템에서 하나의 요청이 여러 서비스를 거치는 경로를 추적한다.

- **특징**: 서비스 간 인과 관계와 시간 흐름을 시각화
- **핵심**: Trace ID, Span, Context Propagation
- **도구**: Jaeger, Zipkin, AWS X-Ray, Grafana Tempo
- **활용**: "어디서 느려지는가?" → 병목 식별 ([분산 트레이싱](#4-분산-트레이싱distributed-tracing) 참고)

### OpenTelemetry 통합

[OpenTelemetry](#8-opentelemetry)는 3축을 단일 표준으로 통합 수집하는 CNCF 프로젝트이다. SDK로 계측하고 Collector로 수집·변환·라우팅하여 벤더 중립적 Observability를 구현한다.

---

## 2. Prometheus/Grafana 스택

> **관련 문제:** [Q87](../questions/08_monitoring_sre.md#q87-prometheus--grafana-모니터링-스택의-아키텍처를-설명하시오-초급)
> **관련 설계:** [시스템 설계 - 모니터링](../system_design/01_monitoring.md)

### 아키텍처 개요

Prometheus는 CNCF 졸업 프로젝트로, Pull 기반 메트릭 수집 시스템이다. 타겟의 `/metrics` 엔드포인트를 주기적으로 스크래핑하여 내장 TSDB(Time Series Database)에 저장한다.

### 핵심 컴포넌트

**Prometheus Server**
- Service Discovery(Kubernetes SD, Consul SD, file SD)로 타겟 자동 탐지
- 스크래핑 주기: 기본 15초, 서비스별 커스터마이징 가능
- TSDB: 로컬 디스크에 2시간 단위 블록으로 저장, 기본 15일 보존

**Exporter**
- node_exporter: 서버 CPU/메모리/디스크/네트워크
- mysqld_exporter, redis_exporter 등 DB별 전용 Exporter
- 커스텀 Exporter: `/metrics` 엔드포인트를 구현하면 어떤 앱이든 연동 가능

**AlertManager**
- Prometheus가 평가한 알림 규칙을 수신하여 [그룹핑, 억제, 라우팅](#5-알림alerting-설계) 수행
- 수신자(Receiver): Slack, PagerDuty, Email, Webhook

**Grafana**
- PromQL로 데이터를 조회하여 대시보드 시각화
- 다양한 데이터소스 지원: Prometheus, Loki, Tempo, Elasticsearch, CloudWatch

### PromQL 핵심

```promql
# 즉시 벡터: 현재 시점의 메트릭
up{job="api-server"}

# 범위 벡터: 시간 범위의 메트릭
http_requests_total[5m]

# 집계 함수
rate()       # Counter의 초당 증가율
increase()   # Counter의 절대 증가량
histogram_quantile()  # 히스토그램에서 백분위 계산
```

### 대규모 확장

단일 Prometheus는 수백만 시계열까지 처리 가능하지만, 멀티 클러스터/장기 저장이 필요한 경우:

| 솔루션 | 접근법 | 장점 |
|--------|--------|------|
| **Thanos** | 기존 Prometheus에 Sidecar 추가 | 기존 환경 최소 변경, 글로벌 쿼리 뷰 |
| **Cortex/Mimir** | Remote Write 기반 완전 분산 | 멀티테넌시, 무제한 수평 확장 |
| **VictoriaMetrics** | 단일 바이너리 또는 클러스터 | 높은 성능, 낮은 리소스 사용량 |

---

## 3. 4 Golden Signals

> **관련 문제:** [Q88](../questions/08_monitoring_sre.md#q88-4-golden-signals를-설명하고-각-signal에-대한-알림-설정-전략을-서술하시오-중급)
> **관련 설계:** [시스템 설계 - 모니터링](../system_design/01_monitoring.md)

### 개념

Google SRE Book에서 제시한 서비스 모니터링의 4가지 핵심 지표이다. 어떤 서비스든 이 4가지를 먼저 계측하면 대부분의 문제를 탐지할 수 있다.

### Latency (지연 시간)

요청을 처리하는 데 걸리는 시간이다.

- **측정**: p50(중간값), p95, p99로 분포를 파악해야 함 (평균은 이상치에 둔감)
- **주의**: 성공 요청과 실패 요청의 Latency를 분리해야 함 (빠른 에러가 평균을 왜곡)
- **알림**: `histogram_quantile(0.99, ...) > 500ms` (5분 지속)

### Traffic (트래픽)

시스템에 들어오는 요청의 양이다.

- **측정**: HTTP RPS, gRPC QPS, 메시지 큐 처리량
- **활용**: 용량 계획, 비정상 트래픽(DDoS) 탐지
- **알림**: 평소 대비 급격한 변동 (±50% 이상)

### Errors (에러)

실패한 요청의 비율이다.

- **측정**: 5xx 비율, 타임아웃 비율, 비즈니스 로직 에러
- **주의**: 명시적 에러(5xx) + 암묵적 에러(200이지만 잘못된 응답)까지 포함
- **알림**: 에러율 > 1% (5분 지속) → [SLO/Error Budget](#7-slo-기반-운영error-budget)과 연계

### Saturation (포화도)

리소스가 얼마나 가득 찼는가를 나타낸다.

- **측정**: CPU, 메모리, 디스크 I/O, 네트워크 대역폭, 스레드 풀, 커넥션 풀
- **특징**: 포화도가 높아지면 Latency가 급격히 증가하는 비선형 관계
- **알림**: CPU > 85% (10분), 디스크 > 90%, 커넥션 풀 > 80%

### 알림 설계와의 연결

4 Golden Signals는 [알림 설계](#5-알림alerting-설계)의 기본 프레임워크가 된다. Symptom 기반 알림의 "증상"이 바로 이 4가지 신호의 이상 변동이다.

---

## 4. 분산 트레이싱(Distributed Tracing)

> **관련 문제:** [Q89](../questions/08_monitoring_sre.md#q89-분산-트레이싱의-동작-원리와-도입-효과를-설명하시오-중급)
> **관련 설계:** [시스템 설계 - 모니터링](../system_design/01_monitoring.md)

### 동작 원리

분산 트레이싱은 마이크로서비스 환경에서 하나의 요청이 여러 서비스를 통과하는 전체 경로를 추적하는 기술이다.

**핵심 데이터 모델:**

- **Trace**: 하나의 요청에 대한 전체 여정. 고유한 Trace ID로 식별
- **Span**: Trace 내의 개별 작업 단위. 서비스 호출, DB 쿼리, 캐시 조회 등
- **Parent-Child 관계**: Span 간 호출 관계를 Parent Span ID로 표현

**Context Propagation:**

서비스 간 Trace ID를 전달하는 메커니즘이다.

```
HTTP Header: traceparent: 00-<trace-id>-<span-id>-<flags>
gRPC Metadata: 동일한 W3C Trace Context 표준 사용
메시지 큐: 메시지 헤더에 Trace Context 삽입
```

### 도입 효과

1. **병목 식별**: Waterfall 뷰에서 어느 Span이 오래 걸리는지 즉시 파악
2. **의존성 맵**: 서비스 간 호출 관계를 자동 생성 → 아키텍처 문서화
3. **에러 전파 추적**: 에러의 Root Cause 서비스를 정확히 특정
4. **최적화 기회 발견**: 직렬 호출을 병렬화할 수 있는 지점 식별

### Sampling 전략

대규모 서비스에서는 모든 트레이스를 저장하면 비용이 과다하므로 샘플링이 필수이다.

| 전략 | 설명 | 장단점 |
|------|------|--------|
| **Head-based** | 요청 시작 시점에 확률적으로 결정 | 구현 간단, 중요 트레이스 누락 가능 |
| **Tail-based** | 요청 완료 후 조건(에러, 고지연)으로 결정 | 중요 트레이스 보존, 구현 복잡 |
| **Adaptive** | 트래픽 양에 따라 비율 자동 조정 | 비용 제어 용이 |

### 도구 비교

| 도구 | 특징 | 적합 환경 |
|------|------|-----------|
| **Jaeger** | CNCF 졸업, Uber 개발, Elasticsearch/Cassandra 백엔드 | Kubernetes 네이티브 |
| **Zipkin** | Twitter 개발, 경량, 다양한 언어 지원 | 소규모 시작 |
| **AWS X-Ray** | AWS 서비스와 네이티브 통합 | AWS 중심 환경 |
| **Grafana Tempo** | 오브젝트 스토리지 기반, 인덱스 최소화 | 비용 효율 중시 |

[OpenTelemetry](#8-opentelemetry)를 계측 표준으로 사용하면 백엔드 도구를 자유롭게 교체할 수 있다.

---

## 5. 알림(Alerting) 설계

> **관련 문제:** [Q90](../questions/08_monitoring_sre.md#q90-효과적인-알림alerting-설계-원칙과-alert-fatigue-방지-전략을-설명하시오-중급)
> **관련 설계:** [시스템 설계 - 모니터링](../system_design/01_monitoring.md)

### 설계 원칙

**Symptom 기반 알림**

원인(Cause)이 아닌 증상(Symptom) 기준으로 알림을 설정한다.

```
나쁜 예: "CPU 사용률 > 90%" → CPU가 높아도 서비스는 정상일 수 있음
좋은 예: "HTTP 5xx 비율 > 1%" → 사용자에게 실제 영향이 있는 증상
```

[4 Golden Signals](#3-4-golden-signals)가 Symptom 기반 알림의 핵심 프레임워크이다.

**Actionable 알림**

알림을 받았을 때 반드시 수행할 수 있는 조치가 있어야 한다. "확인했습니다"만 할 수 있는 알림은 제거 대상이다.

**런북(Runbook) 연결**

모든 알림에 대응 절차 문서 링크를 포함한다.

```yaml
annotations:
  summary: "API 서버 에러율 증가"
  runbook_url: "https://wiki.example.com/runbook/api-error-rate"
```

### Alert Fatigue 방지

| 전략 | 설명 | AlertManager 설정 |
|------|------|-------------------|
| **그룹핑** | 동일 원인의 알림을 하나로 묶기 | `group_by: ['alertname', 'cluster']` |
| **억제(Inhibition)** | 상위 알림 발생 시 하위 알림 자동 차단 | `inhibit_rules` |
| **무음(Silence)** | 계획된 작업 시 임시 비활성화 | AlertManager UI에서 설정 |
| **정기 리뷰** | 미대응 알림 분석, 임계값 조정 | 월 1회 On-Call 회고 |

### 알림 품질 측정

- **SNR (Signal-to-Noise Ratio)**: Actionable 알림 비율. 목표 > 80%
- **MTTA (Mean Time to Acknowledge)**: 알림 인지까지 소요 시간
- **주당 On-Call 알림 수**: 목표 < 2건/교대 (Google SRE 권장)

[SLO 기반 알림](#7-slo-기반-운영error-budget)은 Symptom 기반 알림의 가장 체계적인 구현 방식이다.

---

## 6. 대규모 로그 수집 파이프라인

> **관련 문제:** [Q91](../questions/08_monitoring_sre.md#q91-대규모-로그-수집-파이프라인일-수십-tb을-설계하시오-고급)
> **관련 설계:** [시스템 설계 - 모니터링](../system_design/01_monitoring.md)

### 아키텍처 설계

일 수십 TB 규모의 로그를 처리하려면 각 계층을 디커플링하고 독립적으로 확장할 수 있어야 한다.

**수집 계층 (Collection)**

| 에이전트 | 특징 | 적합 환경 |
|----------|------|-----------|
| **Fluent Bit** | C로 작성, 메모리 < 50MB, 경량 | Kubernetes DaemonSet |
| **Fluentd** | Ruby 기반, 풍부한 플러그인 | 복잡한 변환이 필요한 경우 |
| **Vector** | Rust 기반, 고성능, 통합 파이프라인 | 수집+변환을 단일 에이전트로 |

**버퍼링 계층 (Buffering)**

Kafka를 중간 버퍼로 두어 수집과 처리를 디커플링한다.

- 파티션으로 병렬 처리 확장
- 소비자 장애 시 데이터 유실 방지 (보존 기간 설정)
- 재처리(Replay) 가능

**처리 계층 (Processing)**

- 파싱: 비정형 로그를 구조화된 필드로 변환
- 필터링: 불필요한 로그(DEBUG 레벨) 제거로 저장 비용 절감
- 보강(Enrichment): IP → 지역, Pod Name → 서비스명 매핑

**저장 계층 (Storage)**

실시간 검색과 장기 보관을 분리한다.

- **Elasticsearch**: 실시간 풀텍스트 검색, 비용 높음
- **S3 + Parquet**: 장기 보관, Athena로 애드혹 쿼리
- **Grafana Loki**: 레이블 인덱싱만으로 비용 대폭 절감

### 핫/웜/콜드 티어링

```
Hot  (0~7일)  : SSD 노드, 원본 인덱스, 빠른 검색
Warm (7~30일) : HDD 노드, Force Merge, 읽기 전용
Cold (30~90일): S3 Searchable Snapshot, 필요 시 조회
Frozen (90일+): S3 only, 규정 준수용 보관
```

Elasticsearch ILM(Index Lifecycle Management) 정책으로 자동 전환한다.

### Loki vs Elasticsearch

| 비교 항목 | Elasticsearch | Grafana Loki |
|-----------|--------------|--------------|
| **인덱싱** | 풀텍스트 인덱스 | 레이블만 인덱싱 |
| **검색 성능** | 매우 빠름 | 레이블 필터 후 grep |
| **저장 비용** | 높음 (인덱스 오버헤드) | 낮음 (원본 + 레이블) |
| **운영 복잡도** | 높음 (JVM 튜닝, 샤드 관리) | 낮음 (오브젝트 스토리지) |
| **적합 상황** | 복잡한 검색, 보안 분석 | 비용 효율, Grafana 통합 |

[Observability 3축](#1-observability-3축)의 Logs 영역과 직접 연결되며, [OpenTelemetry](#8-opentelemetry) Collector로 수집을 통합할 수 있다.

---

## 7. SLO 기반 운영(Error Budget)

> **관련 문제:** [Q92](../questions/08_monitoring_sre.md#q92-slo-기반-알림error-budget-burn-rate-alert을-설명하시오-고급)
> **관련 설계:** [시스템 설계 - 모니터링](../system_design/01_monitoring.md)

### SLI → SLO → SLA → Error Budget

**SLI (Service Level Indicator)**

서비스 품질을 정량화하는 지표이다. 일반적으로 비율(ratio)로 표현한다.

```
SLI = 성공 요청 수 / 전체 요청 수
SLI = p99 Latency < 300ms인 요청 수 / 전체 요청 수
```

**SLO (Service Level Objective)**

SLI에 대한 목표치이다.

```
SLO: 가용성 SLI ≥ 99.9% (30일 롤링 윈도우)
→ 허용 다운타임: 30일 × 24h × 60m × 0.1% = 43.2분
```

**Error Budget**

SLO가 허용하는 실패 한도이다. 개발 속도(변경)와 안정성(신뢰성) 사이의 균형을 정량화한다.

```
Error Budget = 1 - SLO = 0.1%
월간 요청 1억 건 → 에러 허용: 10만 건
```

### Burn Rate Alert

전통적 임계값 알림 대신, Error Budget 소비 속도 기반으로 알림을 설정한다.

```
Burn Rate = 현재 에러 발생 속도 / (에러 버짓 / SLO 윈도우)

Burn Rate 1  = 정상 속도 (30일에 버짓 정확히 소진)
Burn Rate 10 = 10배 빠른 속도 (3일 만에 소진)
```

### Multi-Window 알림 설계

단일 윈도우는 노이즈가 많거나 느린 문제를 놓칠 수 있으므로, Long Window + Short Window를 조합한다.

| 알림 유형 | Long Window | Short Window | Burn Rate | 심각도 |
|-----------|-------------|--------------|-----------|--------|
| **Fast Burn** | 1시간 | 5분 | > 14.4x | P1 Critical |
| **Fast Burn** | 6시간 | 30분 | > 6x | P2 Warning |
| **Slow Burn** | 3일 | 6시간 | > 1x | P3 Ticket |

- Long Window: 전체 추세를 확인하여 오탐 방지
- Short Window: 이미 해소된 문제에 알림이 지속되는 것을 방지

### Sloth / Pyrra 도구

| 도구 | 접근법 | 특징 |
|------|--------|------|
| **Sloth** | SLO YAML 정의 → Prometheus 규칙 자동 생성 | CLI 기반, GitOps 친화적 |
| **Pyrra** | Kubernetes CRD로 SLO 정의 | 내장 대시보드, K8s 네이티브 |

SLO 기반 알림은 [알림 설계](#5-알림alerting-설계)에서 다룬 Symptom 기반 원칙의 가장 체계적인 구현이며, [4 Golden Signals](#3-4-golden-signals)의 Errors/Latency를 SLI로 활용한다.

---

## 8. OpenTelemetry

> **관련 문제:** [Q93](../questions/08_monitoring_sre.md#q93-opentelemetry의-아키텍처와-도입-전략을-설명하시오-고급)
> **관련 설계:** [시스템 설계 - 모니터링](../system_design/01_monitoring.md)

### 개요

OpenTelemetry(OTel)는 CNCF의 Observability 표준 프로젝트로, [Metrics, Logs, Traces](#1-observability-3축)의 생성·수집·전송을 벤더 중립적으로 통합한다. OpenTracing과 OpenCensus가 합쳐져 탄생했다.

### 아키텍처 구성

**SDK (Software Development Kit)**

애플리케이션 내에서 텔레메트리 데이터를 생성하는 계측 라이브러리이다.

- Traces API/SDK: Span 생성, Context Propagation
- Metrics API/SDK: Counter, Histogram 등 메트릭 기록
- Logs API/SDK: 구조화된 로그 생성, Trace Context 주입
- 지원 언어: Java, Python, Go, JavaScript, .NET, Ruby, PHP, Rust 등

**Collector**

텔레메트리 데이터의 수집·처리·전송 파이프라인이다.

```
Receiver → Processor → Exporter

Receiver  : OTLP, Jaeger, Prometheus, Zipkin 등 다양한 포맷 수신
Processor : 배치 처리, 필터링, 샘플링, 속성 추가/삭제, Tail Sampling
Exporter  : Jaeger, Prometheus, OTLP, Datadog, New Relic 등으로 전송
```

배포 모드:
- **Agent 모드**: 각 노드에 DaemonSet으로 배포, 로컬 수집
- **Gateway 모드**: 중앙 집중형, 복잡한 처리·라우팅 담당

### Auto-instrumentation

코드 수정 없이 자동으로 계측하는 방식이다.

| 언어 | 방식 | 성숙도 |
|------|------|--------|
| **Java** | javaagent (바이트코드 조작) | Stable |
| **Python** | monkey-patching | Stable |
| **Node.js** | require hook | Stable |
| **.NET** | CLR Profiler | Stable |
| **Go** | eBPF 기반 (실험적) | Experimental |

Kubernetes에서는 OTel Operator가 Pod에 자동으로 사이드카/init 컨테이너를 주입하여 Auto-instrumentation을 적용한다.

### 도입 전략 (단계적)

**Phase 1 - Traces 우선 도입**
- Auto-instrumentation으로 빠른 성과 달성
- 핵심 서비스(API Gateway, 주요 백엔드)부터 시작
- [분산 트레이싱](#4-분산-트레이싱distributed-tracing)의 효과를 먼저 체감

**Phase 2 - Metrics 통합**
- 기존 [Prometheus](#2-prometheusgrafana-스택) 메트릭을 OTel Collector로 수집
- Prometheus Receiver + Remote Write Exporter 조합
- 점진적으로 OTel SDK 메트릭으로 전환

**Phase 3 - Logs 연동**
- Trace ID를 로그에 자동 주입 (Log Correlation)
- Traces 화면에서 관련 로그를 바로 조회 가능
- [로그 파이프라인](#6-대규모-로그-수집-파이프라인)과 통합

**Phase 4 - 벤더 유연성 확보**
- Collector의 Exporter만 교체하여 백엔드 변경
- 멀티 백엔드: 동일 데이터를 여러 백엔드에 동시 전송 가능
- 벤더 Lock-in 탈출 또는 벤더 비교 평가에 활용

### 벤더 Lock-in 방지

```
기존: [App] --SDK--> [Vendor A]     (변경 시 SDK 교체 필요)
OTel: [App] --OTel SDK--> [Collector] --Exporter--> [Any Backend]
                                       (Exporter만 교체)
```

OTLP(OpenTelemetry Protocol)가 업계 표준으로 자리잡으면서 대부분의 Observability 벤더가 OTLP 네이티브 수신을 지원한다.

---

> **관련 자료**
> - [시스템 설계 - 모니터링](../system_design/01_monitoring.md)
> - [시스템 설계 - CI/CD DevOps](../system_design/13_cicd_devops.md)
> - [08_monitoring_sre 문제](../questions/08_monitoring_sre.md)
