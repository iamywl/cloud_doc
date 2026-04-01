# 모니터링/SRE - 중급 문제

---

## Q1. PromQL을 활용하여 HTTP 에러율, P99 응답시간, 디스크 고갈 예측 쿼리를 작성하시오. `중급`

<details>
<summary>답안 보기</summary>

### 왜 PromQL이 필요한가

Prometheus에 저장된 시계열 데이터(시간순으로 기록된 수치)를 조회하고 계산하려면 전용 쿼리 언어가 필요하다. SQL이 관계형 데이터베이스의 쿼리 언어이듯, PromQL은 시계열 데이터베이스의 쿼리 언어이다.

### HTTP 에러율

```promql
# 5xx 에러율 (최근 5분 범위)
sum(rate(http_requests_total{status=~"5.."}[5m]))
/ sum(rate(http_requests_total[5m]))
```

**작동 원리**:
- `http_requests_total`은 Counter(누적 증가값). 그 자체로는 "총 100만 건"이라는 누적값일 뿐 현재 부하를 알 수 없음
- `rate([5m])`: 최근 5분간 값의 변화를 시간(초)으로 나누어 "초당 증가율"을 계산. Counter 리셋(서비스 재시작)도 자동 보정
- `status=~"5.."`: 정규식으로 500, 502, 503 등 5xx 상태코드를 모두 매칭
- `sum()`: 모든 인스턴스/엔드포인트를 합산

### P99 응답시간

```promql
# Histogram 기반 P99 계산
histogram_quantile(0.99,
  sum(rate(http_request_duration_seconds_bucket[5m])) by (le))
```

**작동 원리**:
- `http_request_duration_seconds_bucket`: Histogram이 사전 정의된 구간(버킷)별로 요청 수를 기록. 예: 50ms 이하 1000건, 100ms 이하 1500건, 200ms 이하 1800건...
- `le`(less than or equal): 각 버킷의 상한값 레이블
- `histogram_quantile(0.99, ...)`: 버킷 데이터를 선형 보간(두 버킷 경계 사이를 직선으로 연결)하여 99번째 백분위값을 추정. "전체 요청의 99%가 이 시간 이내에 완료됨"을 의미
- 주의: Histogram은 정확한 값이 아닌 추정치이므로, 버킷 경계를 적절히 설정해야 정확도가 높아짐

### 디스크 고갈 예측

```promql
# 24시간 내 디스크 고갈 예측 (선형 회귀)
predict_linear(node_filesystem_avail_bytes[6h], 24*3600) < 0
```

**작동 원리**:
- `node_filesystem_avail_bytes[6h]`: 최근 6시간의 디스크 가용 공간 데이터
- `predict_linear(..., 24*3600)`: 6시간 데이터를 최소자승법(가장 잘 맞는 직선 찾기)으로 선형 회귀하여, 24시간(86,400초) 후 예상값을 계산
- `< 0`: 예상값이 0 미만이면 = 24시간 내 디스크 고갈 예상 → 알림 발생

</details>

---

## Q2. 분산 트레이싱의 Context Propagation 메커니즘과 Sampling 전략을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### Context Propagation이란

서비스 A가 서비스 B를 호출할 때, **Trace ID(요청 전체 식별자)와 Span ID(현재 작업 식별자)를 HTTP 헤더로 전달**하는 메커니즘이다. 이것이 없으면 각 서비스의 추적 데이터가 별개로 존재하여 하나의 요청 경로로 연결할 수 없다.

### W3C Trace Context 표준

W3C(World Wide Web Consortium)가 2020년에 표준화한 HTTP 헤더 형식이다. 이전에는 Zipkin(B3 헤더), AWS X-Ray(X-Amzn-Trace-Id) 등이 각자 다른 형식을 사용하여 도구 간 호환이 불가능했다.

```
HTTP Header:
  traceparent: 00-<trace-id>-<span-id>-<flags>
  예: traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

  각 필드 의미:
    00       → 프로토콜 버전
    4bf9...  → 128비트 Trace ID (이 요청의 전체 여정을 식별)
    00f0...  → 64비트 Span ID (현재 서비스의 작업을 식별)
    01       → 플래그 (01=샘플링 대상, 00=샘플링 제외)

전달 프로토콜별 방식:
  gRPC: Metadata 필드에 동일 형식
  Kafka/RabbitMQ: 메시지 헤더에 Trace Context 삽입
```

### Sampling 전략 비교: Head-based vs Tail-based

핵심 차이는 **"샘플링 결정을 언제 내리는가"**이다.

**Head-based Sampling (요청 시작 시 결정)**:
1. 첫 서비스(API Gateway)에서 난수 생성 → 설정 비율(예: 10%) 이내면 샘플링 대상
2. traceparent 헤더의 플래그를 01로 설정하여 이후 모든 서비스에 전달
3. 장점: 구현 단순, 오버헤드 거의 없음 (난수 1회)
4. 단점: 결정 시점에 에러/지연 여부를 알 수 없음 → 에러 요청도 90%가 버려질 수 있음

**Tail-based Sampling (요청 완료 후 결정)**:
1. 모든 서비스가 모든 Span을 OTel Collector로 일단 전송
2. Collector가 Trace ID별로 모든 Span을 메모리에 버퍼링 (30초~수 분)
3. Trace 완성 후 분석: 에러 발생, 응답시간 > 임계값 등 조건 확인
4. 장점: 에러/고지연 요청을 100% 수집 가능
5. 단점: Collector에 높은 메모리 요구, 네트워크 트래픽 증가

| 전략 | 결정 시점 | 장점 | 단점 |
|------|-----------|------|------|
| **Head-based** | 요청 시작 시 | 구현 간단, 오버헤드 낮음 | 중요 트레이스 누락 |
| **Tail-based** | 요청 완료 후 | 에러/고지연만 수집 | 메모리 필요, 구현 복잡 |
| **Adaptive** | 트래픽 기반 동적 조절 | 비용 제어 | 설정 복잡 |

**실무 권장**: 일반 트래픽은 Head-based 1~10%, 에러/고지연은 Tail-based 100% 수집

</details>

---

## Q3. Alert Fatigue의 원인과 방지 전략 4가지를 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### Alert Fatigue란

**Alert Fatigue(알림 피로)**란 과도한 알림으로 인해 엔지니어가 알림에 둔감해져, 중요한 알림까지 무시하게 되는 현상이다. PagerDuty의 2023 보고서에 따르면 알림의 33%가 대응이 불필요한 노이즈였다.

### 원인

- 너무 민감한 임계값 (CPU 70%에 알림 → 피크 시간마다 발생)
- 원인(Cause) 기반 알림 (CPU, 메모리 → 서비스가 정상이어도 발생)
- 동일 원인의 중복/관련 알림을 묶지 않음 (노드 다운 → Pod 알림 10개 동시 발생)
- Actionable하지 않은 알림 (확인만 하고 할 수 있는 조치가 없음)

### 방지 전략 4가지

**1. 그룹핑 (Grouping)**: 동일 원인 알림을 하나로 묶기

```
작동 원리: AlertManager의 group_by 설정으로 동일 레이블값의 알림을 묶음
  group_by: ['alertname', 'cluster', 'namespace']
  → 10개 Pod가 동시에 OOM이면 "OOMKilled 10건" 이라는 1개 알림으로 통합
  group_wait: 30초 동안 추가 알림을 기다려서 한 번에 전송
```

**2. 억제 (Inhibition)**: 상위 알림 발생 시 하위 알림을 자동 차단

```
작동 원리: AlertManager의 inhibit_rules로 인과관계를 정의
  source_match: alertname=NodeDown (트리거 조건)
  target_match_re: alertname=Pod.* (억제 대상)
  equal: ['node'] (같은 노드의 Pod만 억제)
  → 노드 다운 1건만 알림, 해당 노드의 Pod 알림 20건은 자동 억제
```

**3. 무음 (Silence)**: 계획된 작업 시 임시 비활성화

```
사용 시점: 예정된 배포, 인프라 점검, 노드 교체 작업
설정: AlertManager UI 또는 API에서 시간/라벨 조건으로 Silence 생성
주의: 반드시 만료 시간을 설정하여 영구 무음 방지
```

**4. 정기 리뷰**: 월 1회 알림 품질 분석

```
분석 대상:
  - 미대응 알림: 아무도 반응하지 않은 알림 → 불필요할 가능성
  - 반복 알림: 매주 같은 알림 → 근본 원인 해결 필요
  - 오탐 비율: SNR(Signal-to-Noise Ratio) 80% 이상 목표
```

**품질 지표**: SNR > 80%, 주당 On-Call 알림 < 2건/교대 (Google SRE Workbook 권장)

</details>

---

## Q4. Error Budget의 개념과 Burn Rate 기반 알림의 동작 원리를 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### Error Budget이란

```
Error Budget = 1 - SLO

SLO 99.95% → Error Budget 0.05%
  = 월 43,200분 × 0.05% = 21.6분 허용 다운타임
  = 월 1억 요청 × 0.05% = 50,000건 에러 허용
```

### 왜 Error Budget 방식이 효과적인가

전통적으로 개발팀(빠른 배포)과 운영팀(안정성 유지)의 갈등은 **판단 기준이 주관적**이라서 해결이 어려웠다. Error Budget은 이를 **객관적 숫자로 전환**한다:
- Budget 충분 → "에러 여유가 있으니 새 기능 배포 허용"
- Budget 부족 → "여유가 없으니 안정화 우선"
감정이 아닌 데이터로 의사결정하여 팀 간 갈등을 해소한다.

### Burn Rate란

```
Burn Rate = 실제 에러 소비 속도 / 정상 소비 속도
Burn Rate 1 = 30일에 걸쳐 Error Budget을 정확히 소진하는 속도
Burn Rate 10 = 정상의 10배 빠른 속도 → 3일에 Budget 소진
```

### Multi-Window 알림: 왜 두 개의 윈도우를 사용하는가

단일 윈도우만 사용하면 과거의 짧은 스파이크가 윈도우에 포함되어 오탐이 발생한다. **Long Window(추세 확인) + Short Window(현재 상태 확인)**을 AND 조건으로 결합하면 오탐을 90% 이상 줄일 수 있다 (Google SRE Workbook 기준).

| 윈도우 조합 | Burn Rate | 의미 | 심각도 |
|------------|-----------|------|--------|
| 1h + 5m | > 14.4x | 약 2일에 Budget 전부 소진 | P1 Critical |
| 6h + 30m | > 6x | 약 5일에 Budget 전부 소진 | P2 Warning |
| 3d + 6h | > 1x | 30일 내 Budget 초과 소진 (느린 소진) | P3 Ticket |

**동작 방식**:
- Long Window (1시간)에서 Burn Rate > 14.4x: "최근 1시간 추세가 위험" 확인
- AND Short Window (5분)에서도 Burn Rate > 14.4x: "지금 이 순간에도 여전히 위험" 확인
- 두 조건 모두 충족해야 알림 → 이미 해결된 과거 스파이크에 의한 오탐 방지

</details>

---

## Q5. 대규모 로그 파이프라인(일 수십 TB)의 아키텍처를 설계하시오. `중급`

<details>
<summary>답안 보기</summary>

### 왜 대규모 파이프라인 설계가 필요한가

소규모 환경에서는 Fluent Bit → Elasticsearch 직접 연결로 충분하다. 그러나 일 수십 TB의 로그를 처리해야 할 때는, 수집/버퍼링/처리/저장의 각 단계를 분리하지 않으면 한 단계의 장애가 전체를 멈추게 한다.

### 아키텍처

```
[App/Infra] → [Fluent Bit] → [Kafka] → [처리 계층] → [저장소]
  로그 생성    수집 에이전트    버퍼링    파싱/필터     분리 저장
```

### 계층별 설계와 선택 이유

| 계층 | 구성 | 왜 이 구성인가 |
|------|------|---------------|
| 수집 | Fluent Bit (DaemonSet) | 경량 (<50MB 메모리). 각 노드에서 로그 파일을 읽어 Kafka로 전송 |
| 버퍼 | Kafka (파티션 병렬) | 수집-처리 계층을 디커플링. 처리 계층이 느려져도 로그 유실 없음. 장애 시 재처리 가능 |
| 처리 | Logstash 또는 Vector | 파싱(비정형→구조화), 필터링(DEBUG 제거), PII 마스킹(개인정보 보호) |
| 저장 | ES(실시간 검색) + S3(장기 보관) | 실시간 검색이 필요한 최근 로그는 ES에, 장기 보관은 S3에 분리 |

### 티어링 전략: 왜 계층화하는가

로그 데이터는 시간이 지남에 따라 검색 빈도가 급감한다 (최근 1일 로그가 전체 검색의 80% 이상). 모든 데이터를 SSD에 보관하면 비용이 과다하므로, 검색 빈도에 따라 스토리지를 계층화한다.

```
Hot  (0~7일)  : SSD 노드. 원본 인덱스 그대로 유지. 가장 빠른 검색
Warm (7~30일) : HDD 노드. Force Merge 수행 (여러 세그먼트를 하나로 병합하여 검색 효율화, 읽기 전용)
Cold (30~90일): S3 Searchable Snapshot (인덱스를 S3에 저장하면서도 검색 가능, 로컬 디스크 미사용)
```

- **Force Merge**: Elasticsearch는 데이터를 여러 세그먼트(디스크 파일)에 나누어 저장. Warm 계층에서는 더 이상 새 데이터가 유입되지 않으므로 세그먼트를 하나로 병합하여 디스크 공간 회수 + 검색 성능 향상
- **ILM (Index Lifecycle Management)**: "7일 경과 → Warm 이동, 30일 경과 → Cold 전환, 90일 → 삭제" 같은 정책을 한 번 설정하면 자동 실행

</details>

---

## Q6. OpenTelemetry의 단계적 도입 전략을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### 왜 단계적 도입이 필요한가

OTel을 한 번에 전면 도입하면, 3축(Metrics/Logs/Traces) 모두의 파이프라인을 동시에 변경해야 하므로 위험이 크다. 가장 영향이 적고 효과가 높은 것부터 시작하여 점진적으로 확장하는 것이 실무에서 권장된다.

### 4단계 도입 전략

| 단계 | 대상 | 방법 | 기대 효과 |
|------|------|------|-----------|
| Phase 1 | Traces | Auto-instrumentation 적용 | 코드 변경 없이 서비스 간 병목 파악 가능. 가장 빠르게 가치를 얻을 수 있음 |
| Phase 2 | Metrics | OTel Collector에 Prometheus Receiver 추가 | 기존 Prometheus 메트릭을 OTel로 통합. 기존 대시보드 유지 |
| Phase 3 | Logs | Trace ID를 로그에 자동 주입 (Log Correlation) | 3축 연결 완성: 메트릭→트레이스→로그 원클릭 이동 |
| Phase 4 | 벤더 통합 | Collector의 Exporter 설정만 변경하여 백엔드 교체 | 벤더 Lock-in 방지. 코드 수정 없이 백엔드 변경 |

### 핵심 가치: 벤더 중립

```
기존 방식:
  [App] --Datadog SDK--> [Datadog]
  (Datadog → Jaeger 변경 시: 애플리케이션 코드의 SDK 교체 + 테스트 + 배포 필요)

OTel 방식:
  [App] --OTel SDK--> [Collector] --Exporter--> [Datadog]
  (Datadog → Jaeger 변경 시: Collector의 Exporter 설정 1줄 변경)
```

### Phase 1 상세: Auto-instrumentation이 왜 첫 단계인가

- 코드 변경 없이 Kubernetes Operator가 Pod에 자동으로 계측 코드를 주입
- Java(바이트코드 조작), Python(monkey-patching), Node.js(require hook) 등 언어별 메커니즘 활용
- 즉시 서비스 간 호출 관계, 응답시간, 에러 현황을 Waterfall View로 확인 가능
- 기존 모니터링 시스템에 영향 없이 병행 운영 가능

</details>

---

## Q7. Prometheus 대규모 확장 솔루션(Thanos, Mimir)을 비교하시오. `중급`

<details>
<summary>답안 보기</summary>

### 왜 확장이 필요한가

Prometheus는 단일 서버 아키텍처이므로 두 가지 한계가 있다:
1. **저장 용량**: 로컬 디스크에 의존 (기본 15일 보존)
2. **글로벌 뷰**: 여러 클러스터에 각각 Prometheus가 있으면 통합 쿼리가 불가능

### 솔루션 비교

| 항목 | Thanos | Cortex/Mimir | VictoriaMetrics |
|------|--------|-------------|-----------------|
| 접근법 | 기존 Prometheus에 Sidecar(보조 컨테이너) 추가 | Remote Write(Prometheus가 중앙 서버에 데이터 전송)로 분산 저장 | Prometheus 호환 API를 제공하는 독립 시스템 |
| 기존 환경 변경 | 최소 (Sidecar 1개 추가) | Remote Write 설정 추가 | Remote Write 설정 추가 |
| 멀티테넌시 | 제한적 | 네이티브 지원 (여러 팀/서비스가 하나의 시스템 공유) | 지원 |
| 장기 저장 | Object Storage (S3/GCS) | Object Storage | 로컬 + 리모트 |
| 글로벌 쿼리 | Thanos Query가 여러 Prometheus를 통합 쿼리 | 내장 | 내장 |
| 운영 복잡도 | 중간 (Sidecar, Query, Store, Compactor 컴포넌트) | 높음 (분산 시스템 운영 경험 필요) | 낮음 (단일 바이너리 가능) |
| 성능 특성 | Prometheus와 동일 | 대규모에 최적화 | 동일 데이터 대비 디스크 1/3~1/5 수준 (공식 벤치마크) |

### 선택 가이드

- **기존 Prometheus를 최소한으로 변경**: Thanos (Sidecar만 추가)
- **대규모 멀티테넌시, SaaS 환경**: Mimir (Grafana Cloud의 백엔드)
- **단순성과 성능 우선**: VictoriaMetrics (운영 부담 최소)

</details>

---

## 참고문헌 (References)

- [Prometheus PromQL 문서](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Google SRE Workbook - Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)
- [OpenTelemetry 도입 가이드](https://opentelemetry.io/docs/getting-started/)
- [Thanos 공식 문서](https://thanos.io/tip/thanos/getting-started.md/)
- [Grafana Loki LogQL 문서](https://grafana.com/docs/loki/latest/query/)
- [W3C Trace Context 표준](https://www.w3.org/TR/trace-context/)
