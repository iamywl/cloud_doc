# 로그 분석 시스템 설계 예제

## 등장 배경

모놀리식 애플리케이션 시대에는 로그가 단일 서버의 `/var/log/` 디렉토리에 저장되어, `grep`과 `tail -f` 명령으로 충분히 분석할 수 있었다. 그러나 MSA(Microservice Architecture)로 전환되면서 상황이 근본적으로 달라졌다.

- **로그 분산**: 마이크로서비스 20개가 각각 독립된 컨테이너에서 실행되면, 하나의 사용자 요청이 5~10개 서비스를 거치며 로그가 분산된다. "결제 실패"의 원인을 찾으려면 API Gateway, 주문 서비스, 결제 서비스, 외부 PG 연동 서비스의 로그를 시간 순서대로 조합해야 한다.
- **컨테이너 수명 제한**: Kubernetes Pod는 재시작되거나 스케일다운되면 로컬 파일시스템의 로그가 삭제된다. 장애 분석을 위해 로그를 영구 저장소에 별도 수집해야 한다.
- **데이터량 증가**: 서비스 수 x 인스턴스 수가 늘면서 일 로그량이 수백 GB에 달하게 되었다.

이러한 환경에서 **중앙 집중식 로그 분석 시스템**이 필수가 되었다. 모든 서비스의 로그를 하나의 저장소로 수집하고, 통합 검색/분석/알림을 제공하는 시스템이다.

---

## 시나리오

MSA 기반 서비스(마이크로서비스 20개)의 로그를 중앙 집중 수집하고, 검색/분석/알림을 제공하는 시스템을 설계한다.
- 일 로그량: 500GB
- 로그 보관: 핫(30일) / 콜드(1년)
- 검색 응답시간: < 5초

---

## 1. 전체 아키텍처

### 왜 이런 구조인가

로그 분석 시스템의 핵심 과제는 "대량의 로그를 저비용으로 장기 보관하면서, 최신 로그에 대해서는 빠른 검색을 보장"하는 것이다. 이를 위해 **Hot-Warm-Cold 계층**을 사용하여 로그의 나이에 따라 스토리지 티어를 전환한다.

```
[로그 소스]              [수집]              [저장/분석]          [서빙]
┌────────────┐      ┌──────────┐       ┌──────────────┐    ┌──────────┐
│ EKS Pods   │      │ Fluent   │       │              │    │ Kibana / │
│ (stdout)   │─────►│ Bit      │──────►│ OpenSearch   │───►│ OSD      │
│            │      │ (DaemonSet)│      │ (Hot: 30일)  │    │ (검색/   │
│ App Logs   │      │          │       │              │    │  시각화)  │
│ Access Logs│      └──────────┘       └──────┬───────┘    └──────────┘
│ Error Logs │                                │
└────────────┘                                │ 30일 후
                                              ▼
┌────────────┐      ┌──────────┐       ┌──────────────┐
│ ALB        │      │ Kinesis  │       │ S3           │
│ Access Log │─────►│ Firehose │──────►│ (Cold: 1년)  │
│            │      │          │       │ Parquet 변환  │
│ CloudTrail │─────►│          │       └──────┬───────┘
│ VPC Flow   │      └──────────┘              │
└────────────┘                                ▼
                                       ┌──────────────┐
                                       │ Athena       │
                                       │ (Ad-hoc 쿼리)│
                                       └──────────────┘
```

- **Fluent Bit**: 경량 로그 수집 에이전트. 각 노드에 DaemonSet으로 배포되어 Pod의 stdout 로그를 수집한다. Fluentd보다 메모리 사용량이 약 1/10 수준(~10MB)으로 적다.
- **OpenSearch**: Elasticsearch 기반 오픈소스 검색/분석 엔진. 로그를 역인덱스(Inverted Index)로 저장하여 전문 검색이 가능하다.
- **Kinesis Firehose**: AWS 관리형 스트리밍 전송 서비스. S3, OpenSearch 등으로 데이터를 자동 전송한다.

---

## 2. 로그 수집 레이어

### Fluent Bit DaemonSet 구성

**DaemonSet**이란 Kubernetes 클러스터의 모든 노드에 하나의 Pod를 자동 배포하는 방식이다. 새 노드가 추가되면 자동으로 Fluent Bit Pod도 생성된다.

```yaml
# Fluent Bit ConfigMap
apiVersion: v1
kind: ConfigMap
metadata:
  name: fluent-bit-config
data:
  fluent-bit.conf: |
    [SERVICE]
        Flush         5
        Log_Level     info

    [INPUT]
        Name              tail
        Tag               kube.*
        Path              /var/log/containers/*.log
        Parser            docker
        Mem_Buf_Limit     50MB
        Refresh_Interval  10

    [FILTER]
        Name                kubernetes
        Match               kube.*
        Merge_Log           On
        K8S-Logging.Parser  On

    [OUTPUT]
        Name            opensearch
        Match           kube.*
        Host            opensearch.internal
        Port            443
        TLS             On
        Index           app-logs-%Y.%m.%d
        Type            _doc
```

### 로그 구조화 (Structured Logging)

**구조화된 로그(Structured Logging)** 란 로그를 일관된 JSON 형식으로 출력하는 방식이다. 비구조화된 텍스트 로그(`[ERROR] 2026-04-01 Payment failed for order 12345`)는 파싱 규칙을 별도로 작성해야 하지만, JSON 로그는 필드별 자동 인덱싱과 검색이 가능하다.

```json
{
  "timestamp": "2026-04-01T14:30:00.123Z",
  "level": "ERROR",
  "service": "payment-service",
  "trace_id": "abc-123-def-456",
  "span_id": "span-789",
  "message": "Payment gateway timeout",
  "context": {
    "order_id": "ORD-12345",
    "gateway": "pg-a",
    "timeout_ms": 5000
  },
  "kubernetes": {
    "pod": "payment-service-7d8f9-abc12",
    "namespace": "production",
    "node": "ip-10-0-1-100"
  }
}
```

**trace_id**는 분산 트레이싱에서 하나의 요청을 추적하기 위한 고유 식별자다. 사용자의 하나의 요청이 API Gateway → 주문 서비스 → 결제 서비스를 거칠 때, 모든 서비스가 같은 trace_id를 로그에 포함시켜 나중에 전체 흐름을 추적할 수 있다.

---

## 3. 인덱스 전략 (OpenSearch)

### 인덱스 생명주기 관리 (ISM): 왜 계층을 나누는가

일 500GB 로그를 30일간 SSD에 보관하면 500GB x 30 = 15TB의 SSD 스토리지가 필요하다. 하지만 실제로 최근 7일 로그가 검색의 90% 이상을 차지한다. 나머지 23일의 데이터를 위해 비싼 SSD를 유지하는 것은 비효율적이다.

**ISM(Index State Management)** 은 인덱스의 나이에 따라 자동으로 스토리지 티어를 전환하는 정책이다.

```
┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐
│   Hot    │───►│  Warm    │───►│  Cold    │───►│  Delete  │
│ (0~7일)  │    │ (7~30일) │    │ (S3로)  │    │ (1년 후) │
│          │    │          │    │          │    │          │
│ SSD      │    │ HDD      │    │ S3+Athena│    │ 삭제     │
│ Replica:1│    │ Replica:0│    │          │    │          │
└──────────┘    └──────────┘    └──────────┘    └──────────┘
```

- **Hot (0~7일)**: SSD에 저장, Replica 1로 고가용성 확보. 빠른 검색 보장.
- **Warm (7~30일)**: HDD로 이동, Replica 0으로 전환하여 스토리지 비용 50% 절감. 검색 가능하지만 응답 시간이 다소 느림.
- **Cold (30일~1년)**: OpenSearch에서 삭제, S3에 Parquet로 아카이브. Athena로 Ad-hoc 쿼리 가능. 비용 80% 이상 절감.
- **Delete (1년 후)**: S3에서도 삭제하거나 Glacier Deep Archive로 이동.

### 인덱스 패턴

```
일별 인덱스 (일 로그량 기준):
  app-logs-2026.04.01  (인덱스 크기 ~50GB)
  app-logs-2026.04.02
  ...

서비스별 인덱스 (서비스별 분석 시):
  payment-logs-2026.04.01
  order-logs-2026.04.01
```

---

## 4. 알림 및 이상 탐지

### OpenSearch Alerting 규칙

```
알림 규칙 1: 에러율 급증
  조건: 5분간 ERROR 로그 > 100건 AND 이전 5분 대비 5배 증가
  액션: Slack #ops-alert 채널 알림

알림 규칙 2: 특정 서비스 비정상
  조건: 특정 서비스 로그가 5분간 0건 (로그 유실 의심)
  액션: PagerDuty 호출

알림 규칙 3: 보안 이벤트
  조건: "Unauthorized" 또는 "Forbidden" 키워드 > 50건/분
  액션: Slack #security 채널 + 보안팀 이메일
```

### 유용한 검색 쿼리 패턴

```
# 특정 주문의 전체 흐름 추적 (trace_id)
trace_id: "abc-123-def-456" | sort @timestamp asc

# 최근 1시간 에러 Top 10 (서비스별)
level: "ERROR" | stats count() by service | sort -count | head 10

# 응답시간 P99 추이
service: "api-gateway" | stats percentile(response_time, 99) by bin(5m)
```

**P99(99th percentile)** 이란 전체 요청의 99%가 이 값 이하의 응답시간을 가진다는 의미다. P99가 5초라면 100건 중 99건은 5초 이내에 응답했다는 뜻이다.

---

## 5. 비용 최적화

| 구성 요소 | 전략 | 예상 절감 |
|----------|------|----------|
| Hot → Warm 전환 | 7일 후 저비용 노드 이동 | 40% |
| 30일 후 S3 아카이브 | OpenSearch에서 삭제, S3+Athena | 80% |
| Parquet 변환 | JSON → Parquet (S3 저장 시) | 70% 스토리지 절감 |
| 불필요 필드 제거 | 인덱싱 전 debug 로그 필터링 | 30% |
| Replica 조정 | Warm 이후 Replica 0으로 | 50% 스토리지 |

### 월 비용 예상

| 구성 요소 | 사양 | 월 비용 |
|----------|------|--------|
| OpenSearch (Hot) | r6g.xlarge x 3 | $1,800 |
| OpenSearch (Warm) | ultrawarm.medium x 2 | $600 |
| S3 (Cold 아카이브) | ~5TB/월 | $120 |
| Kinesis Firehose | 500GB/일 처리 | $500 |
| **합계** | | **~$3,020/월** |

> 위 비용은 us-east-1 리전 기준 On-Demand 가격이다(출처: [AWS 가격 계산기](https://calculator.aws/)). Hot-Warm-Cold 전략 미적용 시 OpenSearch만으로 월 $6,000+ 가 되므로, 계층화로 약 50% 절감 효과가 있다.

---

## 6. 분산 트레이싱 연동

### 왜 (Why): 로그만으로는 분산 시스템의 병목을 찾기 어렵다

로그에서 "Payment timeout" 에러를 발견해도, 이 에러가 payment-service 자체의 문제인지, upstream인 order-service의 지연 때문인지, 외부 PG API의 응답 지연인지를 로그만으로 파악하기 어렵다. **분산 트레이싱**은 하나의 요청이 각 서비스를 거치는 경로와 소요 시간을 시각화하여 병목 지점을 정확히 찾아준다.

```
로그 분석과 분산 트레이싱을 trace_id로 연결:

[Kibana 로그 검색]
  ERROR: "Payment timeout" (trace_id: abc-123)
       ↓ trace_id 클릭
[Jaeger/X-Ray 분산 트레이싱]
  api-gateway (50ms)
    └── order-service (120ms)
         └── payment-service (5000ms TIMEOUT) ← 병목 지점
              └── external-pg-api (응답 없음)
```

---

## 7. 클라우드별 로그 분석 서비스 매핑

| 역할 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 로그 수집 | Kinesis Firehose, CloudWatch Logs | Cloud Logging | Azure Monitor Logs |
| 검색/분석 | OpenSearch Service | Cloud Logging (쿼리) | Log Analytics (KQL) |
| 시각화 | OpenSearch Dashboards, Grafana | Looker, Data Studio | Azure Workbooks |
| APM/트레이싱 | X-Ray | Cloud Trace | Application Insights |

### 실무 팁

- OpenSearch의 **Hot-Warm-Cold 아키텍처**는 비용 최적화의 핵심이다. 최근 7일은 SSD(Hot), 7~30일은 HDD(Warm), 이후는 S3(Cold)로 자동 이동시킨다.
- 로그의 **샘플링**을 적극 활용한다. DEBUG 로그를 100% 수집하면 비용이 급증한다. 프로덕션에서는 INFO 이상만 수집하고, DEBUG는 필요 시 동적으로 활성화한다.
- **구조화된 로그(Structured Logging)** 는 선택이 아닌 필수다. JSON 형태의 로그는 파싱 비용을 줄이고 검색 성능을 크게 향상시킨다.
- 일 로그량 500GB 기준 OpenSearch 비용은 월 약 $3,000이지만, **불필요 필드 제거 + Warm 전환 + S3 아카이브**로 50% 이상 절감 가능하다.

---

## 참고문헌

- [Amazon OpenSearch Service 모범 사례](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/bp.html)
- [Fluent Bit 공식 문서](https://docs.fluentbit.io/manual/)
- [Google Cloud Logging 문서](https://cloud.google.com/logging/docs/overview)
- [Azure Monitor Logs 개요](https://learn.microsoft.com/ko-kr/azure/azure-monitor/logs/data-platform-logs)
