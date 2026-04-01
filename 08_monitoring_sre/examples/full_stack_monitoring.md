# 풀스택 모니터링 시스템 구축 예제

## 등장 배경

전통적으로 모니터링은 인프라 계층(CPU, 메모리, 디스크)에 집중되었다. 그러나 인프라가 정상이어도 애플리케이션 버그로 서비스가 장애를 일으킬 수 있고, 애플리케이션이 정상이어도 비즈니스 지표(주문량, 결제 성공률)가 급락할 수 있다. 하나의 계층만 보면 다른 계층의 문제를 놓치게 된다.

**풀스택 모니터링**은 인프라 / 애플리케이션 / 비즈니스의 3계층을 모두 관측하여, 어느 계층에서 문제가 시작되었는지 빠르게 특정할 수 있게 한다.

## 시나리오

Kubernetes 기반 이커머스 서비스의 인프라/애플리케이션/비즈니스 3계층 모니터링 시스템을 구축한다.

## 전체 아키텍처: 데이터 흐름

```
┌─────────────────────────────────────────────────┐
│                  Grafana (통합 대시보드)           │
│  [인프라] [APM] [비즈니스] [SLO] [알림 현황]       │
└──────┬──────────┬──────────┬────────────────────┘
       │          │          │
┌──────▼───┐ ┌───▼────┐ ┌───▼──────┐
│Prometheus│ │ Tempo  │ │  Loki   │
│ (Metrics)│ │(Traces)│ │ (Logs)  │
└──────┬───┘ └───┬────┘ └───┬─────┘
       │         │          │
┌──────▼─────────▼──────────▼─────┐
│       OTel Collector             │
│  (통합 수집/처리/라우팅)          │
└──────┬───────────────────────────┘
       │
┌──────▼───────────────────────────┐
│  Kubernetes Cluster              │
│  [API Server] [Payment] [User]   │
│  [node_exporter] [kube-state]    │
└──────────────────────────────────┘
```

**왜 OTel Collector를 중간에 두는가**: 각 백엔드(Prometheus, Tempo, Loki)로 직접 전송하면 애플리케이션이 각 백엔드의 프로토콜을 알아야 한다. Collector가 중간에서 데이터를 수신하고, 적절한 백엔드로 라우팅하므로 애플리케이션은 OTLP 프로토콜 하나만 사용하면 된다.

## 1계층: 인프라 모니터링

### 왜 인프라 모니터링이 기본인가

서비스의 기반이 되는 노드(서버), 네트워크, 스토리지가 정상이어야 애플리케이션이 동작한다. 노드의 디스크가 가득 차면 애플리케이션 로그도, DB도 멈추게 된다.

### Helm으로 kube-prometheus-stack 설치

kube-prometheus-stack은 Prometheus + Grafana + AlertManager + node_exporter + kube-state-metrics를 한 번에 설치하는 Helm Chart이다.

```bash
helm repo add prometheus-community \
  https://prometheus-community.github.io/helm-charts

helm install monitoring prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace \
  --set prometheus.prometheusSpec.retention=30d \
  --set prometheus.prometheusSpec.storageSpec.volumeClaimTemplate.spec.resources.requests.storage=100Gi
```

### 핵심 인프라 메트릭

| 대상 | 메트릭 | 알림 기준 | 알림 이유 |
|------|--------|-----------|----------|
| CPU | `node_cpu_seconds_total` | > 85% (10분 지속) | 오토스케일링 한계에 근접 |
| 메모리 | `node_memory_AvailableBytes` | 가용 < 10% | OOM Kill 직전 상태 |
| 디스크 | `node_filesystem_avail_bytes` | 24시간 내 고갈 예측 | predict_linear()로 사전 감지 |
| Pod | `kube_pod_status_phase` | CrashLoopBackOff 감지 | 애플리케이션 반복 충돌 |
| 네트워크 | `node_network_receive_bytes` | 비정상 트래픽 급증 | DDoS 또는 시스템 이상 |

## 2계층: 애플리케이션 모니터링 (APM)

### 왜 인프라만으로 부족한가

CPU, 메모리가 정상이어도 애플리케이션 레벨에서 DB 커넥션 풀 고갈, 느린 외부 API 호출, 잘못된 비즈니스 로직 등의 문제가 발생할 수 있다. 이를 감지하려면 애플리케이션 수준의 메트릭(응답시간, 에러율, 처리량)이 필요하다.

### OTel Auto-instrumentation 설정

Kubernetes Operator를 통해 Pod에 자동으로 OTel 계측 코드를 주입할 수 있다.

```yaml
apiVersion: opentelemetry.io/v1alpha1
kind: Instrumentation
metadata:
  name: auto-instrumentation
  namespace: production
spec:
  exporter:
    endpoint: http://otel-collector:4317  # OTel Collector의 gRPC 수신 포트
  propagators:
    - tracecontext   # W3C Trace Context 표준으로 Trace ID 전파
    - baggage        # 사용자 정의 키-값 쌍 전파
  python:
    image: ghcr.io/open-telemetry/opentelemetry-operator/autoinstrumentation-python:latest
```

### 4 Golden Signals 대시보드

Google SRE Book에서 제시한 4가지 핵심 신호(Latency, Traffic, Errors, Saturation)를 PromQL로 구현한다.

```promql
# 1. Latency (P99 응답시간)
# histogram_quantile: Histogram 버킷 데이터로 99번째 백분위 응답시간 추정
histogram_quantile(0.99,
  sum(rate(http_request_duration_seconds_bucket{app="api"}[5m])) by (le))

# 2. Traffic (RPS, 초당 요청 수)
sum(rate(http_requests_total{app="api"}[5m]))

# 3. Errors (에러율: 5xx 응답의 비율)
sum(rate(http_requests_total{app="api",status=~"5.."}[5m]))
/ sum(rate(http_requests_total{app="api"}[5m]))

# 4. Saturation (CPU 포화도: 실제 사용량 / 설정된 한계)
sum(rate(container_cpu_usage_seconds_total{pod=~"api.*"}[5m]))
/ sum(kube_pod_container_resource_limits{pod=~"api.*",resource="cpu"})
```

## 3계층: 비즈니스 모니터링

### 왜 비즈니스 메트릭이 필요한가

에러율이 0%이고 응답시간이 빠르더라도, 결제 PG사와의 연동 문제로 결제 성공률이 떨어질 수 있다. 또는 프론트엔드 버그로 장바구니 이탈률이 급증할 수 있다. 기술 메트릭만으로는 **비즈니스 영향**을 파악할 수 없다.

```
커스텀 메트릭으로 비즈니스 지표 추적:

주문 처리량:   order_completed_total (Counter) — 완료된 주문 수 누적
결제 성공률:   payment_success_total / payment_total — 결제 시도 대비 성공 비율
장바구니 이탈: cart_abandoned_total (Counter) — 장바구니에 담고 결제하지 않은 건 수
검색 응답시간: search_duration_seconds (Histogram) — 검색 결과 반환까지 걸린 시간 분포
```

| 비즈니스 메트릭 | 알림 기준 | 의미 |
|----------------|-----------|------|
| 주문량 | 전주 대비 50% 하락 | 시스템 장애의 간접 신호 (기술 알림이 놓친 문제) |
| 결제 성공률 | < 95% | PG사 연동 문제 또는 결제 로직 버그 |
| 검색 지연 | P99 > 1초 | 검색 엔진(Elasticsearch 등) 성능 저하 |

## 알림 체계

```yaml
# AlertManager 라우팅: 심각도와 팀에 따라 다른 채널로 전송
route:
  receiver: 'slack-info'
  routes:
    - match: { severity: critical }
      receiver: 'pagerduty'        # P1: 전화 호출
    - match: { severity: warning }
      receiver: 'slack-warning'    # P2/P3: Slack 알림
    - match: { team: business }
      receiver: 'slack-business'   # 비즈니스 메트릭: 비즈니스팀 채널
```

## Grafana 대시보드 구성

```
Overview Dashboard (첫 화면): 전체 서비스 상태를 한눈에 파악
  ├─ 서비스 건전성 맵 (Green/Yellow/Red): 각 서비스의 SLO 달성 상태
  ├─ SLO 현황 (Error Budget 잔량): 버짓 소진 속도 시각화
  ├─ 최근 인시던트 목록: 활성/해결된 인시던트
  └─ 핵심 비즈니스 메트릭: 주문량, 결제 성공률 실시간 표시

서비스별 Drill-down: Overview에서 특정 서비스 클릭 시 상세 대시보드로 이동
  ├─ 4 Golden Signals: Latency, Traffic, Errors, Saturation
  ├─ Pod/Container 리소스: 개별 Pod의 CPU/메모리/재시작 횟수
  ├─ 최근 배포 마커: 대시보드 위에 배포 시점을 표시하여 배포 전후 비교
  └─ 관련 로그/트레이스 링크: 클릭 한 번으로 Loki/Tempo로 이동
```

## 비용 최적화

| 전략 | 방법 | 효과 | 근거 |
|------|------|------|------|
| 메트릭 카디널리티 제한 | 불필요한 레이블 제거 (user_id 등) | 시계열 수 감소 → TSDB 저장 비용 절감 | Prometheus 권장: 레이블당 고유값 < 1,000 |
| 로그 레벨 필터링 | 프로덕션 DEBUG 로그 제거 | 30~50% 로그 볼륨 감소 | DEBUG가 전체 로그의 30~50% 차지 (Grafana Labs 사례) |
| Trace 샘플링 | Tail-based 10% (에러는 100%) | 트레이스 저장 비용 ~90% 절감 | 정상 요청의 90%를 저장하지 않음 |
| 데이터 보존 기간 | Hot 7일 / Warm 30일 / Cold 90일 | 스토리지 비용 최적화 | SSD → HDD → S3 계층 이동 |

## 실무 팁

```
1. kube-prometheus-stack 시작 권장
   - 설치 즉시 30개 이상의 사전 구성된 Grafana 대시보드 제공
     (Node Exporter, K8s 클러스터, Pod 리소스, CoreDNS 등)
   - 커스텀 대시보드는 이 기본 대시보드 위에 추가하는 것이 효율적

2. OTel Collector는 Agent + Gateway 2계층 구성 권장
   - Agent (DaemonSet): 각 노드에서 수집 → 로컬 버퍼링, 초기 필터링
   - Gateway (Deployment): 중앙에서 처리/라우팅 → 샘플링, 백엔드 전송
   - Agent에서 샘플링하면 Agent→Gateway 간 네트워크 트래픽 절감

3. 비용 최적화 실무 벤치마크
   - DEBUG 로그 제거: 로그 비용 30~50% 절감
   - Trace Tail-based 10% 샘플링: 트레이스 비용 ~90% 절감
   - 메트릭 카디널리티 1만 이하 유지: Prometheus TSDB 안정 운영 기준
```

---

> **관련 자료**: [Observability 개념](../concepts/observability.md) | [Prometheus/Grafana](../concepts/prometheus_grafana.md)

---

## 참고문헌 (References)

- [kube-prometheus-stack Helm Chart](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack)
- [OpenTelemetry Collector 공식 문서](https://opentelemetry.io/docs/collector/)
- [Grafana Loki - Getting Started](https://grafana.com/docs/loki/latest/get-started/)
- [Grafana Tempo - Getting Started](https://grafana.com/docs/tempo/latest/getting-started/)
- [Google SRE Book - 4 Golden Signals](https://sre.google/sre-book/monitoring-distributed-systems/#xref_monitoring_golden-signals)
