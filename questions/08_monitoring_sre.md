# 08. 모니터링·SRE (Monitoring & Site Reliability Engineering) - 문제

> 모니터링과 SRE 핵심 개념을 점검하는 Q86~Q93 문제입니다.
> 각 문제의 답안을 토글로 확인할 수 있습니다.

---

## Q86. Observability의 3대 축(Metrics, Logs, Traces)을 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### Observability(관측 가능성)란?

시스템의 외부 출력(메트릭, 로그, 트레이스)을 통해 내부 상태를 이해할 수 있는 능력이다. 단순 모니터링이 "무엇이 고장났는가"에 답한다면, Observability는 "왜 고장났는가"까지 답할 수 있게 한다.

### 3대 축 비교

| 축 | 정의 | 특징 | 대표 도구 |
|-----|------|------|-----------|
| **Metrics** | 수치화된 시계열 데이터 | 집계·비교에 최적, 저장 비용 낮음 | Prometheus, CloudWatch, Datadog |
| **Logs** | 이벤트별 비정형/반정형 텍스트 기록 | 상세 맥락 제공, 저장 비용 높음 | ELK Stack, Loki, CloudWatch Logs |
| **Traces** | 요청이 서비스 간 흐르는 경로 추적 | 분산 시스템 병목·의존성 파악 | Jaeger, Zipkin, AWS X-Ray |

### 3축의 상호 보완 관계

```
Metrics → "무엇이 이상한가?" (이상 징후 탐지)
   ↓
Logs   → "어디서, 왜 발생했는가?" (원인 분석)
   ↓
Traces → "어떤 경로로 전파되었는가?" (영향 범위 파악)
```

### OpenTelemetry 통합 수집

- **OTel SDK**: 애플리케이션에 삽입하여 Metrics/Logs/Traces를 단일 표준으로 생성
- **OTel Collector**: 수집·변환·라우팅을 통합 처리하는 에이전트
- 벤더 중립적 표준으로 Lock-in 방지

**관련 풀이:** [08_monitoring_sre 솔루션 - Observability 3축](../solutions/08_monitoring_sre.md#1-observability-3축)

</details>

---

## Q87. Prometheus + Grafana 모니터링 스택의 아키텍처를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### Prometheus 아키텍처

```
[Target: App/Node/DB]
        │
        │ (Pull: HTTP /metrics)
        ▼
┌─────────────────────┐
│  Prometheus Server   │──→ TSDB (시계열 저장)
│  (스크래핑 + 저장)   │
└─────────┬───────────┘
          │ PromQL
          ▼
   ┌──────────────┐       ┌─────────────────┐
   │   Grafana    │       │  AlertManager   │
   │  (시각화)    │       │ (알림 라우팅)    │
   └──────────────┘       └────────┬────────┘
                                   ▼
                          Slack / PagerDuty / Email
```

### 핵심 컴포넌트

| 컴포넌트 | 역할 |
|----------|------|
| **Prometheus Server** | Pull 방식으로 타겟에서 메트릭 수집, TSDB에 저장 |
| **Exporter** | 애플리케이션/인프라 메트릭을 Prometheus 포맷으로 노출 (node_exporter, mysqld_exporter 등) |
| **AlertManager** | 알림 규칙 평가 → 그룹핑 → 라우팅 → 전송 |
| **Grafana** | PromQL 기반 대시보드 시각화 |

### Pull vs Push 모델

- **Pull(Prometheus)**: 서버가 타겟을 주기적으로 스크래핑 → 타겟 상태 파악 용이, 서비스 디스커버리 필요
- **Push(Datadog 등)**: 에이전트가 서버로 전송 → 방화벽 친화적, 단명 Job에 적합

### PromQL 주요 함수

```promql
# 5분간 평균 CPU 사용률
rate(node_cpu_seconds_total{mode="idle"}[5m])

# HTTP 요청 에러율
sum(rate(http_requests_total{status=~"5.."}[5m]))
/ sum(rate(http_requests_total[5m]))

# 95th percentile 응답시간
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))
```

### 대규모 확장: Thanos / Cortex

| 솔루션 | 방식 | 특징 |
|--------|------|------|
| **Thanos** | Sidecar + Object Storage | 기존 Prometheus에 사이드카 추가, 글로벌 쿼리, 장기 저장 |
| **Cortex** | Remote Write 기반 | 멀티테넌시, 수평 확장, 완전 분산 아키텍처 |

**관련 풀이:** [08_monitoring_sre 솔루션 - Prometheus/Grafana](../solutions/08_monitoring_sre.md#2-prometheusgrafana-스택)

</details>

---

## Q88. 4 Golden Signals를 설명하고, 각 Signal에 대한 알림 설정 전략을 서술하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 4 Golden Signals (Google SRE Book)

| Signal | 정의 | 측정 예시 | 알림 기준 예시 |
|--------|------|-----------|---------------|
| **Latency** | 요청 처리 시간 | p50, p95, p99 응답시간 | p99 > 500ms (5분 지속) |
| **Traffic** | 시스템 수요량 | RPS, QPS, 동시 접속수 | 평소 대비 ±50% 이상 변동 |
| **Errors** | 실패한 요청 비율 | 5xx 비율, 타임아웃 비율 | 에러율 > 1% (5분 지속) |
| **Saturation** | 리소스 포화도 | CPU, 메모리, 디스크, 큐 길이 | CPU > 85% (10분 지속) |

### 심각도별 알림 채널 분리

```
┌────────────────────────────────────────────────┐
│  Severity    │ 채널           │ 대응           │
├──────────────┼────────────────┼────────────────┤
│  P1 Critical │ PagerDuty 호출 │ 즉시 대응      │
│  P2 Warning  │ Slack #alert   │ 업무 시간 내   │
│  P3 Info     │ Slack #monitor │ 다음 스프린트  │
└────────────────────────────────────────────────┘
```

### Alert Fatigue 방지 전략

- **Symptom 기반 알림**: 원인(cause)이 아닌 증상(symptom) 중심으로 설정
- **적절한 임계값**: 지나치게 민감한 임계값은 피로도를 높임
- **그룹핑**: 관련 알림을 묶어 단일 알림으로 전송
- **정기 리뷰**: 월 1회 알림 효과성 검토, 불필요한 알림 제거

**관련 풀이:** [08_monitoring_sre 솔루션 - Golden Signals](../solutions/08_monitoring_sre.md#3-4-golden-signals)

</details>

---

## Q89. 분산 트레이싱의 동작 원리와 도입 효과를 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 핵심 개념

| 개념 | 설명 |
|------|------|
| **Trace** | 하나의 요청이 시스템을 통과하는 전체 여정 |
| **Span** | Trace 내 개별 작업 단위 (서비스 호출, DB 쿼리 등) |
| **Trace ID** | 요청 전체를 고유하게 식별하는 ID |
| **Span ID / Parent Span ID** | Span 간 부모-자식 관계를 표현 |
| **Context Propagation** | Trace ID를 서비스 간 전달하는 메커니즘 (HTTP Header, gRPC Metadata) |

### 동작 흐름

```
Client → [API Gateway] → [User Service] → [DB]
  │         Span A            Span B        Span C
  │
  └─ Trace ID: abc-123
     전체 Trace = Span A → Span B → Span C

  HTTP Header로 전파:
  traceparent: 00-abc123-spanA-01
```

### 도입 효과

1. **병목 식별**: 어느 서비스/구간에서 지연이 발생하는지 시각적으로 파악
2. **의존성 맵**: 서비스 간 호출 관계를 자동으로 생성
3. **에러 추적**: 에러가 어느 서비스에서 시작되어 어디로 전파되었는지 추적
4. **성능 최적화**: 불필요한 직렬 호출 → 병렬화 기회 발견

### Sampling 전략

| 전략 | 설명 | 적합 상황 |
|------|------|-----------|
| **Head-based** | 요청 시작 시 샘플링 여부 결정 | 일반적인 환경 |
| **Tail-based** | 요청 완료 후 조건 기반 결정 | 에러/고지연 트레이스만 수집 |
| **Rate Limiting** | 초당 N개로 제한 | 트래픽이 매우 높은 환경 |

**관련 풀이:** [08_monitoring_sre 솔루션 - 분산 트레이싱](../solutions/08_monitoring_sre.md#4-분산-트레이싱distributed-tracing)

</details>

---

## Q90. 효과적인 알림(Alerting) 설계 원칙과 Alert Fatigue 방지 전략을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 알림 설계 핵심 원칙

| 원칙 | 설명 |
|------|------|
| **Symptom 기반** | "CPU 90%"(원인)가 아닌 "응답시간 증가"(증상) 기준 |
| **Actionable** | 알림을 받으면 반드시 취할 수 있는 조치가 있어야 함 |
| **런북(Runbook) 연결** | 모든 알림에 대응 절차 문서 링크 포함 |
| **적절한 임계값** | 너무 민감하면 노이즈, 너무 둔감하면 장애 놓침 |

### Alert Fatigue 방지 전략

```
1. 그룹핑 (Grouping)
   → 동일 원인의 알림을 하나로 묶기
   예: 10개 Pod 동시 OOM → 1개 알림

2. 억제 (Inhibition)
   → 상위 알림 발생 시 하위 알림 자동 억제
   예: 노드 다운 → 해당 노드의 Pod 알림 억제

3. 무음 (Silence)
   → 계획된 작업(배포, 점검) 시 임시 비활성화

4. 정기 리뷰
   → 월 1회: 미대응 알림 분석, 임계값 조정
   → 분기 1회: 알림 체계 전면 검토
```

### 알림 라우팅 설계 (AlertManager 예시)

```yaml
route:
  receiver: 'slack-default'
  group_by: ['alertname', 'cluster']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - match:
        severity: critical
      receiver: 'pagerduty-oncall'
    - match:
        severity: warning
      receiver: 'slack-warning'

inhibit_rules:
  - source_match:
      severity: critical
    target_match:
      severity: warning
    equal: ['alertname', 'cluster']
```

### 알림 품질 지표

- **신호 대 잡음비(SNR)**: Actionable 알림 / 전체 알림
- **MTTR 기여도**: 알림 → 대응 시작까지의 시간
- **목표**: SNR > 80%, 주당 On-Call 알림 < 20건

**관련 풀이:** [08_monitoring_sre 솔루션 - 알림 설계](../solutions/08_monitoring_sre.md#5-알림alerting-설계)

</details>

---

## Q91. 대규모 로그 수집 파이프라인(일 수십 TB)을 설계하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 전체 아키텍처

```
[App/Infra]
    │
    ▼
┌──────────┐    ┌─────────┐    ┌────────────────┐    ┌───────────────┐
│ Fluent   │───→│  Kafka  │───→│  Stream 처리   │───→│ 저장소        │
│ Bit/     │    │ (버퍼)  │    │ (Flink/Logstash│    │ - S3 (장기)   │
│ Fluentd  │    │         │    │  파싱/필터링)  │    │ - ES (검색)   │
└──────────┘    └─────────┘    └────────────────┘    └───────┬───────┘
                                                             │
                                                             ▼
                                                      ┌──────────────┐
                                                      │ Grafana /    │
                                                      │ Kibana 시각화│
                                                      └──────────────┘
```

### 계층별 설계 포인트

| 계층 | 컴포넌트 | 설계 핵심 |
|------|----------|-----------|
| **수집** | Fluent Bit | 경량 에이전트, DaemonSet 배포, 메모리 < 50MB |
| **버퍼링** | Kafka | 수집-처리 디커플링, 파티션으로 병렬처리, 재처리 가능 |
| **처리** | Logstash / Flink | 파싱, 필터링, 보강(enrichment), 구조화 |
| **저장** | S3 + Elasticsearch | 장기 보관(S3) + 실시간 검색(ES) 분리 |
| **시각화** | Kibana / Grafana | 대시보드, 검색, 알림 |

### 핫/웜/콜드 티어링 전략

```
Hot  (0~7일)  : SSD 기반 ES 노드, 빠른 검색
Warm (7~30일) : HDD 기반 ES 노드, 인덱스 축소(Force Merge)
Cold (30~90일): S3 저장, 필요 시 ES Searchable Snapshot으로 조회
Delete (90일+): 보존 기간 만료 후 자동 삭제 (ILM 정책)
```

### Loki 대안 아키텍처

- **Grafana Loki**: 인덱스를 레이블만으로 최소화 → 저장 비용 대폭 절감
- 로그 원문은 S3/GCS에 저장, 레이블 인덱스만 별도 관리
- Elasticsearch 대비 운영 비용 1/10 이하 가능
- 대신 풀텍스트 검색 성능은 ES보다 낮음

**관련 풀이:** [08_monitoring_sre 솔루션 - 로그 파이프라인](../solutions/08_monitoring_sre.md#6-대규모-로그-수집-파이프라인)

</details>

---

## Q92. SLO 기반 알림(Error Budget Burn Rate Alert)을 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### SLI / SLO / SLA 계층 구조

| 개념 | 정의 | 예시 |
|------|------|------|
| **SLI** (Service Level Indicator) | 서비스 품질을 측정하는 지표 | 성공 요청 / 전체 요청 |
| **SLO** (Service Level Objective) | SLI의 목표치 | 가용성 99.9% (월간) |
| **SLA** (Service Level Agreement) | SLO에 법적/비즈니스 페널티를 추가한 계약 | SLO 미달 시 크레딧 환불 |
| **Error Budget** | SLO에서 허용하는 실패 한도 | 99.9% SLO → 월 43.2분 다운타임 허용 |

### Burn Rate 개념

```
Burn Rate = 실제 에러 발생 속도 / 에러 버짓 소비 기준 속도

Burn Rate 1 = 30일에 걸쳐 에러 버짓을 정확히 소진
Burn Rate 2 = 15일 만에 소진 (2배 빠름)
Burn Rate 10 = 3일 만에 소진 (10배 빠름)
```

### Multi-Window Burn Rate Alert

| Window | Burn Rate | 의미 | 대응 |
|--------|-----------|------|------|
| **Fast Burn** (1h/5m) | > 14.4x | 수 시간 내 버짓 소진 | P1: 즉시 대응 (PagerDuty) |
| **Fast Burn** (6h/30m) | > 6x | 하루 내 버짓 소진 | P2: 빠른 대응 (Slack) |
| **Slow Burn** (3d/6h) | > 1x | 주 단위로 버짓 초과 소진 | P3: 티켓 생성 |

```
# Multi-Window 알림 규칙 (Prometheus)
# Fast Burn (1h long window, 5m short window)
- alert: ErrorBudgetFastBurn
  expr: |
    (
      job:sli_errors:ratio_rate1h > (14.4 * 0.001)
      and
      job:sli_errors:ratio_rate5m > (14.4 * 0.001)
    )
  labels:
    severity: critical
```

### Sloth / Pyrra 도구

| 도구 | 특징 |
|------|------|
| **Sloth** | SLO 정의 YAML → Prometheus 알림 규칙 자동 생성 |
| **Pyrra** | Kubernetes-native SLO 관리, CRD 기반, 대시보드 내장 |

**관련 풀이:** [08_monitoring_sre 솔루션 - SLO 기반 운영](../solutions/08_monitoring_sre.md#7-slo-기반-운영error-budget)

</details>

---

## Q93. OpenTelemetry의 아키텍처와 도입 전략을 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### OpenTelemetry 아키텍처

```
┌──────────────────────────────────────┐
│         Application                  │
│  ┌─────────────────────────────┐     │
│  │   OTel SDK                  │     │
│  │  - Traces API/SDK           │     │
│  │  - Metrics API/SDK          │     │
│  │  - Logs API/SDK             │     │
│  │  - Context Propagation      │     │
│  └───────────┬─────────────────┘     │
└──────────────┼───────────────────────┘
               │ OTLP (gRPC/HTTP)
               ▼
┌──────────────────────────────────┐
│      OTel Collector              │
│  ┌──────────┐ ┌──────────┐      │
│  │ Receiver │→│ Processor│      │
│  │ (OTLP,   │ │ (Batch,  │      │
│  │  Jaeger, │ │  Filter, │      │
│  │  Prom)   │ │  Sample) │      │
│  └──────────┘ └────┬─────┘      │
│                     ▼            │
│              ┌──────────┐        │
│              │ Exporter │        │
│              │ (Jaeger, │        │
│              │  Prom,   │        │
│              │  OTLP)   │        │
│              └──────────┘        │
└──────────────────────────────────┘
               │
               ▼
┌─────────────────────────────┐
│  Backend                    │
│  Jaeger / Tempo / Grafana   │
│  Prometheus / Datadog / ... │
└─────────────────────────────┘
```

### 핵심 컴포넌트

| 컴포넌트 | 역할 |
|----------|------|
| **SDK** | 애플리케이션 내 계측(instrumentation) 라이브러리 |
| **Collector** | 텔레메트리 데이터의 수집·처리·전송 파이프라인 |
| **Receiver** | 다양한 포맷(OTLP, Jaeger, Prometheus)으로 데이터 수신 |
| **Processor** | 배치 처리, 필터링, 샘플링, 속성 추가 |
| **Exporter** | 백엔드(Jaeger, Prometheus, 벤더 SaaS)로 데이터 전송 |

### Auto-instrumentation

- **Zero-code 계측**: 코드 수정 없이 에이전트/사이드카로 자동 계측
- **지원 언어**: Java(javaagent), Python(auto-instrumentation), Node.js, .NET, Go(일부)
- **Kubernetes**: OTel Operator가 Pod에 자동으로 사이드카/init 컨테이너 주입

### 도입 전략 (단계적 접근)

```
Phase 1: Traces 도입
  → Auto-instrumentation으로 빠른 성과
  → 핵심 서비스부터 시작

Phase 2: Metrics 통합
  → 기존 Prometheus 메트릭을 OTel로 수집
  → Collector의 Prometheus Receiver 활용

Phase 3: Logs 연동
  → Trace ID를 로그에 주입 (Log Correlation)
  → Traces ↔ Logs 간 자동 연결

Phase 4: 벤더 통합
  → Collector Exporter 교체만으로 백엔드 변경 가능
  → 벤더 Lock-in 방지
```

### 벤더 Lock-in 방지 효과

- OTel이 계측 계층을 표준화 → 백엔드만 교체하면 됨
- Datadog → Grafana Stack, 또는 그 반대로 전환 시 애플리케이션 코드 변경 불필요
- OTLP(OpenTelemetry Protocol)가 업계 표준으로 자리잡는 추세

**관련 풀이:** [08_monitoring_sre 솔루션 - OpenTelemetry](../solutions/08_monitoring_sre.md#8-opentelemetry)

</details>

---

> **관련 자료**
> - [시스템 설계 - 모니터링](../system_design/01_monitoring.md)
> - [08_monitoring_sre 솔루션](../solutions/08_monitoring_sre.md)
