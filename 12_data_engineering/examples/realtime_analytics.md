# 실시간 분석 파이프라인 설계 예제

## 등장 배경

전통적인 분석 시스템은 배치 파이프라인으로 구축되었다. 하루치 데이터를 새벽에 ETL로 처리하고, 다음 날 아침 BI 도구에서 리포트를 확인하는 방식이었다. 그러나 이커머스, 핀테크, 광고 플랫폼 등에서는 배치 처리의 지연이 직접적인 매출 손실로 이어지는 상황이 발생했다.

- **이상 거래 탐지**: 부정 결제를 다음 날 배치에서 발견하면 이미 정산이 완료된 후다. 결제 시점에 10초 이내로 탐지해야 차단할 수 있다.
- **실시간 매출 대시보드**: 프로모션 실행 중 매출 추이를 5초 단위로 확인해야 비용 대비 효과를 즉시 판단하고 예산을 조정할 수 있다.
- **동적 가격 조정**: 항공권, 숙박, 라이드셰어 서비스에서는 실시간 수요 데이터를 기반으로 가격을 초 단위로 조정한다.

이러한 요구사항에 대응하기 위해 **실시간 분석 파이프라인**이 등장했다. 이 문서에서는 이커머스 플랫폼의 실시간 매출 대시보드와 이상 거래 탐지 시스템을 구체적으로 설계한다.

---

## 시나리오

이커머스 플랫폼에서 실시간 매출 대시보드와 이상 거래 탐지 시스템을 구축한다.
- 일 주문량 50만 건 (피크 시 초당 100건)
- 대시보드 갱신 주기: 5초
- 이상 거래 탐지 지연: 10초 이내

---

## 1. 전체 아키텍처

### 왜 이런 구조인가

이 아키텍처는 세 가지 서로 다른 지연 시간 요구사항을 동시에 충족해야 한다.
- **실시간 집계** (5초 주기): Flink가 Tumbling Window로 매 5초마다 카테고리별/지역별 매출을 집계하여 Redis에 저장한다
- **이상 탐지** (10초 이내): Flink CEP가 이벤트 패턴을 분석하여 의심 거래를 즉시 알린다
- **장기 분석** (사후): 모든 원본 이벤트를 S3에 Parquet로 아카이브하여 Athena로 Ad-hoc 분석한다

```
[데이터 소스]          [스트리밍]           [처리]              [서빙]
┌────────────┐     ┌────────────┐     ┌────────────┐     ┌────────────┐
│ 주문 서비스 │     │            │     │ Flink      │     │ OpenSearch │
│ (이벤트)   │────►│   MSK      │────►│ (KDA)      │────►│ (대시보드) │
│            │     │  (Kafka)   │     │            │     │            │
│ 결제 서비스 │────►│            │────►│ ┌────────┐ │     │ Redis      │
│ (이벤트)   │     │ 3 Broker   │     │ │실시간   │ │────►│ (실시간   │
│            │     │ 6 Partition│     │ │집계     │ │     │  카운터)   │
│ 사용자 행동 │────►│            │     │ └────────┘ │     │            │
│ (클릭스트림)│     │            │────►│ ┌────────┐ │     │ SNS/Lambda │
└────────────┘     └────────────┘     │ │이상탐지 │ │────►│ (알림)    │
                                      │ └────────┘ │     │            │
                                      │            │────►│ S3         │
                                      │ ┌────────┐ │     │ (아카이브) │
                                      │ │아카이브 │ │     └────────────┘
                                      │ └────────┘ │
                                      └────────────┘
                                                         ┌────────────┐
                                                         │ Grafana    │
                                                         │ (시각화)   │
                                                         └────────────┘
```

**MSK(Managed Streaming for Apache Kafka)** 는 AWS에서 관리하는 Kafka 서비스다. **KDA(Kinesis Data Analytics)** 는 AWS에서 관리하는 Apache Flink 서비스다.

---

## 2. 데이터 흐름 상세

### 주문 이벤트 스키마

```json
{
  "event_id": "evt-20260401-abc123",
  "event_type": "ORDER_COMPLETED",
  "timestamp": "2026-04-01T14:30:00.123Z",
  "order": {
    "order_id": "ORD-12345",
    "customer_id": "CUST-6789",
    "items": [
      {"product_id": "P001", "category": "전자제품", "qty": 1, "price": 150000}
    ],
    "total_amount": 150000,
    "payment_method": "CARD",
    "region": "서울"
  }
}
```

### Kafka 토픽 설계

```
Topic: orders.completed
  Partitions: 6 (Key: customer_id 해시)
  Retention: 7일
  Replication Factor: 3

Topic: payments.processed
  Partitions: 6 (Key: order_id 해시)
  Retention: 7일

Topic: clickstream.events
  Partitions: 12 (Key: session_id 해시)
  Retention: 3일
```

**왜 Partition 수가 6인가**: 피크 시 초당 100건 x 평균 1KB = 100KB/s로, 1개 파티션으로도 처리량은 충분하다. 그러나 Consumer 수를 최대 6개까지 병렬 확장할 수 있도록 여유를 둔 것이다. 파티션 수는 늘릴 수 있지만 줄일 수 없으므로 초기에 적절한 여유를 확보한다.

**왜 Replication Factor가 3인가**: Broker 3대 중 1대가 장애나도 나머지 2대에 복제본이 존재하여 데이터 유실 없이 서비스가 지속된다.

---

## 3. Flink 처리 로직

### 실시간 매출 집계 (Tumbling Window)

**Tumbling Window**는 고정 크기의 겹치지 않는 시간 윈도우로, 여기서는 5초마다 윈도우를 닫고 해당 구간의 매출 합계를 출력한다.

```python
# PyFlink 예시
orders = env.from_source(kafka_source, ...)

# 5초 윈도우로 카테고리별 매출 집계
category_sales = orders \
    .key_by(lambda x: x['order']['items'][0]['category']) \
    .window(TumblingEventTimeWindows.of(Time.seconds(5))) \
    .aggregate(SumAggregate('total_amount'))

# 결과를 Redis에 적재 (대시보드용)
category_sales.add_sink(redis_sink)
```

### 이상 거래 탐지 (CEP 패턴)

**CEP(Complex Event Processing)** 는 여러 이벤트의 시간적/논리적 패턴을 감지하는 기술이다. 단일 이벤트의 조건 필터링(예: "금액 50만원 이상")이 아니라, 시간 순서로 연결된 복수 이벤트의 관계를 분석한다.

```
패턴: "같은 고객이 1분 이내 3건 이상 고액(50만원+) 결제"

  이벤트 흐름:
  [CUST-100: 60만원] → [CUST-100: 80만원] → [CUST-100: 55만원]
        T=0초              T=20초               T=45초
                    └──── 1분 이내 3건 ────┘
                              ↓
                    [Alert: 이상 거래 의심]
```

CEP 엔진의 동작 과정:
1. customer_id로 key_by하여 같은 고객의 이벤트를 같은 처리기로 라우팅
2. 고액 결제(50만원+) 이벤트가 도착하면 상태 머신을 시작하고 1분 타이머를 설정
3. 1분 이내에 같은 고객의 고액 결제가 3건 누적되면 패턴 매칭 성공 → 알림 발생
4. 1분이 경과하면 해당 상태를 폐기

---

## 4. 서빙 레이어

### 실시간 대시보드 데이터 구조 (Redis)

**Redis**는 인메모리 키-값 저장소로, 밀리초 단위 읽기 응답 시간을 제공하여 실시간 대시보드의 데이터 소스로 적합하다.

```
# 실시간 매출 (5초마다 갱신)
KEY: realtime:sales:total          VALUE: 1523400000
KEY: realtime:sales:category:전자제품  VALUE: 452000000
KEY: realtime:sales:region:서울      VALUE: 387000000

# 실시간 주문 카운터
KEY: realtime:orders:count          VALUE: 12453
KEY: realtime:orders:avg_amount     VALUE: 122300

# 시간별 추이 (Sorted Set)
KEY: hourly:sales:2026-04-01
  SCORE: 1400 (14시)  MEMBER: 152340000
  SCORE: 1500 (15시)  MEMBER: 178920000
```

### Grafana 대시보드 패널 구성

```
┌─────────────────────────────────────────────┐
│          실시간 매출 대시보드                   │
├──────────────┬──────────────┬───────────────┤
│  금일 총 매출  │  실시간 주문수 │  평균 주문금액   │
│ ₩15.2억      │  12,453건    │  ₩122,300     │
├──────────────┴──────────────┴───────────────┤
│  [시간대별 매출 추이 그래프]                    │
│  ████████████████░░░░░░░░░                  │
├─────────────────────┬───────────────────────┤
│ 카테고리별 매출 비중   │  지역별 매출 히트맵     │
│ 전자제품  ████ 30%   │  서울 ████ 25%        │
│ 패션     ███  22%    │  경기 ███  18%        │
│ 식품     ██   15%    │  부산 ██   12%        │
└─────────────────────┴───────────────────────┘
```

---

## 5. 장애 대응 및 복원력

| 장애 시나리오 | 대응 방식 | 동작 원리 |
|-------------|----------|----------|
| Kafka Broker 1대 장애 | Replication Factor 3으로 자동 복구 | 리더 파티션이 다른 Broker로 자동 전환(Leader Election) |
| Flink Job 실패 | Checkpoint에서 자동 재시작 | 마지막 체크포인트의 상태로 복원 후 해당 오프셋부터 재처리 |
| Redis 장애 | ElastiCache Multi-AZ 자동 Failover | 대기 복제본이 수 초 내 Primary로 승격 |
| 소비자 지연 (Lag 증가) | Consumer 스케일 아웃 (파티션 수까지) | 파티션을 새 Consumer에 재할당(Rebalancing) |

---

## 6. 비용 산정

| 구성 요소 | 사양 | 월 비용 (예상) |
|----------|------|--------------|
| MSK (3 Broker) | kafka.m5.large | $800 |
| KDA (Flink) | 4 KPU | $1,200 |
| ElastiCache (Redis) | r6g.large x 2 | $500 |
| OpenSearch | r6g.large x 3 | $900 |
| S3 아카이브 | ~500GB/월 | $12 |
| **합계** | | **~$3,400/월** |

> 위 비용은 us-east-1 리전 기준 On-Demand 가격이다. Reserved Instance 적용 시 약 30% 절감 가능하다(출처: [AWS 가격 계산기](https://calculator.aws/)).

---

## 7. 주의사항

- Kafka의 **파티션 키를 customer_id로 설정**하면 특정 고객의 주문이 많을 때 파티션 핫스팟이 발생할 수 있다. 핫스팟이란 특정 파티션에만 데이터가 집중되어 해당 Consumer에 부하가 몰리는 현상이다. 고객 ID + 날짜 조합 등으로 키를 분산시킨다.
- Flink의 **Checkpoint 간격**이 너무 짧으면(< 30초) 체크포인트 오버헤드로 처리량이 감소한다. 체크포인트 시 State를 원격 저장소(S3)에 직렬화하여 쓰는 I/O가 발생하기 때문이다. 일반적으로 1~5분 간격이 권장된다.
- Redis에 저장하는 실시간 데이터에는 반드시 **TTL(Time To Live)을 설정**하여 메모리 누수를 방지한다. TTL이란 키가 자동 삭제되는 만료 시간이다.
- CEP 이상 탐지 패턴은 **오탐율(False Positive Rate)** 을 지속적으로 모니터링하고, 임계값을 운영 데이터 기반으로 조정한다. 오탐율이란 정상 거래를 이상 거래로 잘못 판단하는 비율이다.

---

## 참고문헌

- [Apache Kafka 공식 문서 - 토픽 설계](https://kafka.apache.org/documentation/#topicconfigs)
- [Apache Flink CEP 라이브러리](https://nightlies.apache.org/flink/flink-docs-stable/docs/libs/cep/)
- [Amazon MSK 개발자 가이드](https://docs.aws.amazon.com/msk/latest/developerguide/what-is-msk.html)
- [Amazon Kinesis Data Analytics (Flink) 가이드](https://docs.aws.amazon.com/managed-flink/latest/java/what-is.html)
