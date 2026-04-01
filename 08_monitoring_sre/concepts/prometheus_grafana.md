# Prometheus & Grafana

## 등장 배경

2012년 이전, 모니터링 도구는 크게 두 가지 문제를 안고 있었다.

**문제 1: 정적 설정의 한계.** Nagios, Zabbix 같은 전통 모니터링 도구는 감시 대상 서버의 IP 주소를 설정 파일에 수동으로 등록해야 했다. 그러나 Kubernetes 환경에서는 Pod(컨테이너 단위)가 수시로 생성되고 삭제되며 IP가 매번 바뀐다. 서버 목록을 수동으로 관리하는 것이 불가능해졌다.

**문제 2: 시계열 데이터 처리의 비효율.** 기존 관계형 데이터베이스(MySQL 등)에 메트릭을 저장하면, "최근 5분간 초당 요청 수 증가율"같은 시계열 쿼리가 느리고 비효율적이었다.

SoundCloud에서 2012년에 개발을 시작한 **Prometheus**는 이 두 문제를 해결하기 위해 설계되었다. Service Discovery(동적 대상 자동 탐지)와 TSDB(Time Series Database, 시계열 데이터 전용 저장소)를 내장하여, 클라우드 네이티브 환경에 최적화된 모니터링을 제공한다. 2016년 CNCF에 합류한 두 번째 프로젝트(첫 번째는 Kubernetes)이다.

**Grafana**는 Prometheus가 수집한 데이터를 시각화하는 대시보드 도구이다. Prometheus 자체 UI는 간단한 그래프만 제공하므로, 운영 환경에서는 Grafana로 다양한 차트/알림/드릴다운 대시보드를 구성한다.

## Prometheus 아키텍처: 데이터 흐름

Prometheus는 **Pull 방식**으로 동작한다. 모니터링 대상이 데이터를 보내는 것(Push)이 아니라, Prometheus 서버가 대상의 HTTP 엔드포인트(`/metrics`)를 주기적으로 요청(Scrape)하여 데이터를 가져온다.

```
[Targets: App/Node/DB]
        │ (Pull: HTTP GET /metrics, 기본 15초 간격)
        ▼
┌─────────────────────────┐
│   Prometheus Server      │
│  ┌─────────────────┐    │
│  │ Service Discovery│    │  ← K8s API, Consul, 파일 등에서 대상 자동 탐지
│  │ Scraper          │    │  ← /metrics 엔드포인트를 주기적으로 HTTP GET
│  │ TSDB (로컬 디스크)│    │  ← 2시간 단위 블록으로 저장, 기본 15일 보존
│  │ Rule Engine      │    │  ← Recording Rules(사전 계산) / Alerting Rules(알림 조건)
│  └─────────────────┘    │
└──────────┬──────────────┘
           │ PromQL (Prometheus Query Language)
     ┌─────┴──────┐
     ▼            ▼
┌─────────┐  ┌──────────────┐
│ Grafana │  │ AlertManager │
│ (시각화) │  │ (알림 라우팅)  │
└─────────┘  └──────┬───────┘
                    ▼
           Slack / PagerDuty / Email
```

**Pull 방식의 이점**: 스크래핑 실패 자체가 "대상이 다운됨"을 의미하므로, 별도의 헬스체크 없이 대상 상태를 파악할 수 있다.

## Exporter: 메트릭을 노출하는 어댑터

Exporter(익스포터)는 Prometheus가 이해하는 형식(`/metrics` HTTP 엔드포인트)으로 메트릭을 변환하여 노출하는 프로그램이다. 모니터링 대상이 직접 Prometheus 형식을 지원하지 않을 때 사용한다.

| Exporter | 대상 | 주요 메트릭 |
|----------|------|------------|
| **node_exporter** | Linux 서버 | CPU, 메모리, 디스크, 네트워크 (OS 커널에서 수집) |
| **kube-state-metrics** | K8s 오브젝트 | Pod 상태, Deployment Replica 수, Job 성공/실패 |
| **mysqld_exporter** | MySQL | 쿼리 성능, 커넥션 수, InnoDB 버퍼 풀 히트율 |
| **redis_exporter** | Redis | 메모리 사용량, 캐시 히트율, 커넥션 수 |
| **blackbox_exporter** | 외부 엔드포인트 | HTTP 응답 코드/시간, DNS 해석 시간, TCP 연결 성공 여부 |

## PromQL 핵심 문법: 왜 이런 함수가 필요한가

PromQL(Prometheus Query Language)은 시계열 데이터를 질의하기 위한 전용 언어이다.

### 기본 개념

```promql
# 즉시 벡터 (Instant Vector): 현재 시점의 값 하나를 반환
up{job="api-server"}
# → api-server의 현재 상태 (1=정상, 0=다운)

# 범위 벡터 (Range Vector): 지정 시간 범위의 값 목록을 반환
http_requests_total[5m]
# → 최근 5분간의 http_requests_total 값 목록
# 범위 벡터는 단독으로 그래프에 표시할 수 없고, rate() 등의 함수에 입력으로 사용
```

### 핵심 함수와 계산 원리

| 함수 | 계산 원리 | 왜 필요한가 | 입력 |
|------|----------|------------|------|
| `rate()` | 범위 내 첫 값과 마지막 값의 차이를 시간(초)으로 나눔. Counter 리셋(재시작)을 자동 보정 | Counter는 누적값이라 그 자체로는 의미가 없음. "초당 몇 건 증가하는가"를 알아야 현재 부하를 파악 가능 | 범위 벡터 |
| `irate()` | 범위 내 **마지막 두 데이터 포인트**만 사용하여 순간 증가율 계산 | rate()는 범위 전체 평균이라 짧은 스파이크가 희석됨. irate()는 가장 최근 변화를 반영하여 급격한 변화를 포착 | 범위 벡터 |
| `increase()` | rate()와 동일한 로직이지만, 초당이 아닌 **범위 전체의 절대 증가량** 반환 | "최근 1시간 동안 총 몇 건의 에러가 발생했는가" 같은 절대 수치가 필요할 때 | 범위 벡터 |
| `histogram_quantile()` | Histogram 버킷(구간) 데이터를 선형 보간(interpolation)하여 백분위값을 추정. 예: 0.99를 입력하면 "전체 요청의 99%가 이 시간 이내에 완료됨"을 의미하는 값을 반환 | 평균 응답시간이 100ms여도 상위 1% 사용자는 5초를 경험할 수 있음. P99로 최악 사례를 파악해야 사용자 경험을 보장 | Histogram 버킷 |
| `avg_over_time()` | 범위 내 값들의 산술 평균 | Gauge 메트릭의 시간 구간 평균을 볼 때 사용 | 범위 벡터 |
| `predict_linear()` | 범위 내 데이터를 선형 회귀(최소자승법)하여 미래 값을 예측 | "현재 추세로 디스크가 언제 가득 차는가"를 사전에 알림으로 받기 위해 | 범위 벡터 |

### 실전 PromQL 예시

```promql
# 초당 요청 증가율 (Counter에는 반드시 rate() 사용)
rate(http_requests_total[5m])

# HTTP 에러율 계산: 5xx 응답의 비율
sum(rate(http_requests_total{status=~"5.."}[5m]))
/ sum(rate(http_requests_total[5m]))

# P99 응답시간 (Histogram 버킷 데이터 → 백분위 추정)
histogram_quantile(0.99,
  sum(rate(http_request_duration_seconds_bucket[5m])) by (le))
# le(less than or equal): Histogram 버킷의 상한값 레이블

# 메모리 사용률 (%)
(1 - node_memory_AvailableBytes / node_memory_MemTotal_bytes) * 100

# 24시간 내 디스크 고갈 예측
predict_linear(node_filesystem_avail_bytes[6h], 24*3600) < 0
```

## Alerting Rules 설정

알림 규칙은 PromQL 표현식이 특정 조건을 충족할 때 AlertManager로 알림을 전송한다. `for` 필드는 조건이 지정 시간 동안 지속되어야 알림을 발생시키는 대기 시간으로, 일시적 스파이크에 의한 오탐(false positive)을 방지한다.

```yaml
groups:
  - name: api-alerts
    rules:
      - alert: HighErrorRate
        expr: |
          sum(rate(http_requests_total{status=~"5.."}[5m]))
          / sum(rate(http_requests_total[5m])) > 0.01
        for: 5m    # 5분 연속 조건 충족 시에만 알림 발생
        labels:
          severity: critical
        annotations:
          summary: "API 에러율 1% 초과"
          runbook_url: "https://wiki/runbook/high-error-rate"

      - alert: DiskWillFull
        expr: |
          predict_linear(node_filesystem_avail_bytes[6h], 24*3600) < 0
        for: 30m
        labels:
          severity: warning
        annotations:
          summary: "24시간 내 디스크 고갈 예상"
```

## Grafana 대시보드 설계

Grafana 대시보드는 "위에서 아래로, 개요에서 상세로" 설계한다.

| 패널 | 목적 | PromQL |
|------|------|--------|
| 에러율 | 서비스 건전성의 가장 직접적 지표 | `rate(http_errors[5m]) / rate(http_total[5m])` |
| P99 응답시간 | 최악의 사용자 경험 파악 | `histogram_quantile(0.99, ...)` |
| RPS | 현재 트래픽 추세와 이상 트래픽 감지 | `sum(rate(http_total[5m]))` |
| CPU/메모리 | 리소스 포화도 (스케일아웃 필요 여부 판단) | `node_cpu_seconds_total`, `node_memory_*` |
| Pod 상태 | K8s 오브젝트 건전성 | `kube_pod_status_phase` |

## Recording Rules: 왜 필요한가

**Recording Rules(기록 규칙)**은 복잡한 PromQL 쿼리를 주기적으로 사전 계산하여 새로운 시계열로 저장하는 기능이다.

### 문제 상황

Grafana 대시보드에서 에러율 패널을 열 때마다 다음 쿼리가 실행된다고 가정하자:
```
sum(rate(http_requests_total{status=~"5.."}[5m])) by (job)
/ sum(rate(http_requests_total[5m])) by (job)
```

이 쿼리는 `http_requests_total`의 모든 시계열(수천~수만 개)을 읽어서 rate()를 계산하고, 집계한다. 대시보드를 10명이 동시에 열면 동일한 무거운 계산이 10번 반복된다. 시계열 수가 많을수록 쿼리 응답 시간이 길어져 대시보드 로딩이 수십 초 이상 걸릴 수 있다.

### 해결: 사전 계산

```yaml
# 15초마다 쿼리를 실행하여 결과를 새로운 시계열로 저장
groups:
  - name: api-recording
    rules:
      - record: job:http_requests:rate5m
        expr: sum(rate(http_requests_total[5m])) by (job)
      - record: job:http_errors:ratio5m
        expr: |
          sum(rate(http_requests_total{status=~"5.."}[5m])) by (job)
          / sum(rate(http_requests_total[5m])) by (job)
```

이제 대시보드에서는 `job:http_errors:ratio5m`만 조회하면 된다. 원본 수만 개 시계열 대신, 사전 계산된 소수의 시계열만 읽으므로 **대시보드 로딩 시간이 5~10배 개선**된다 (Prometheus 공식 문서 Recording Rules 섹션 권장 사항 기준).

## 대규모 확장: Prometheus의 한계와 해결

Prometheus는 단일 서버로 동작하며, 로컬 디스크에 데이터를 저장한다. 이로 인해 두 가지 한계가 발생한다:
1. **저장 용량 제한**: 로컬 디스크 크기에 의존 (기본 15일 보존)
2. **글로벌 뷰 부재**: 여러 클러스터에 각각 Prometheus가 있으면 통합 쿼리 불가

| 솔루션 | 접근법 | 특징 |
|--------|--------|------|
| **Thanos** | 기존 Prometheus에 Sidecar를 추가하여 데이터를 Object Storage(S3 등)에 업로드 | 기존 Prometheus 변경 최소화, 글로벌 쿼리 지원 |
| **Cortex/Mimir** | 애플리케이션이 Remote Write로 중앙 서버에 전송 | 멀티테넌시(여러 팀이 하나의 시스템 공유) 네이티브 지원, 수평 확장 무제한 |
| **VictoriaMetrics** | Prometheus 호환 API 제공 | 동일 데이터 대비 메모리/디스크 사용량이 Prometheus의 1/3~1/5 수준 (VictoriaMetrics 공식 벤치마크 기준) |

### Thanos 아키텍처

```
[Prometheus + Sidecar] ──→ [Object Storage (S3/GCS)]
         │                         ↑
         └──→ [Thanos Query] ──→ [Thanos Store Gateway]
                    ↓               (Object Storage의 과거 데이터를 쿼리)
              [Grafana]  ← 글로벌 뷰 (모든 클러스터의 현재+과거 데이터 통합 쿼리)
```

## 실무 팁

```
1. rate()와 irate()의 사용 구분
   - rate(): 지정 범위의 평균 증가율 → 알림(Alerting)에 적합 (일시적 스파이크를 무시하고 추세 반영)
   - irate(): 마지막 두 데이터 포인트의 순간 증가율 → 대시보드에 적합 (실시간 변화를 즉시 반영)
   - 알림에 irate()를 사용하면 짧은 스파이크에 오탐이 빈번하게 발생

2. Prometheus 보존 기간과 디스크 용량 계산
   - 로컬 TSDB: 15~30일 (디스크 비용 고려)
   - 장기 저장: Thanos/Mimir로 Object Storage 활용
   - 용량 추정: 1만 시계열 × 15초 간격 × 30일 ≈ 약 10GB
     (Prometheus 공식 문서 Storage 섹션의 추정 공식: bytes_per_sample ≈ 1~2 bytes)

3. Recording Rules로 대시보드 성능 최적화
   - 대시보드에서 자주 사용하는 복잡한 쿼리를 Recording Rule로 사전 계산
   - 대시보드 로딩 시간 5~10배 개선 가능
   - 네이밍 컨벤션: level:metric:operations (예: job:http_requests:rate5m)
```

---

> **관련 자료**: [Observability](observability.md) | [알림/인시던트](alerting_incident.md)

---

## 참고문헌 (References)

- [Prometheus 공식 문서](https://prometheus.io/docs/introduction/overview/)
- [PromQL 쿼리 가이드](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Grafana 대시보드 설계 Best Practices](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/)
- [Thanos 공식 문서](https://thanos.io/tip/thanos/getting-started.md/)
- [Grafana Mimir 공식 문서](https://grafana.com/docs/mimir/latest/)
- [VictoriaMetrics 벤치마크](https://docs.victoriametrics.com/articles/comparing-agents.html)
