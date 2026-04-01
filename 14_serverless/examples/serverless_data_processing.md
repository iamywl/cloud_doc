# 서버리스 데이터 처리 아키텍처

## 난이도: `고급`

## 등장 배경

모바일 앱에서 발생하는 사용자 행동 이벤트(페이지 조회, 버튼 클릭, 구매 등)를 수집하고 분석하는 데이터 파이프라인은 전통적으로 Kafka + Spark + Elasticsearch 조합으로 구축했다. 이 조합의 문제는 다음과 같다.

1. **인프라 비용**: Kafka 브로커 3대 + Spark 클러스터 3대 + Elasticsearch 3노드 = 최소 9대의 EC2 → 월 $2,000+
2. **운영 복잡도**: Kafka 파티션 리밸런싱, Spark 작업 모니터링, ES 인덱스 관리 등 전문 인력 필요
3. **스케일링 수동**: 이벤트가 2배 증가하면 Kafka 브로커 추가 → 파티션 재분배 → Consumer 재배포

서버리스 데이터 파이프라인은 Kinesis + Lambda + S3 + Athena 조합으로, 인프라 관리 없이 이벤트 수에 비례하여 자동 스케일되며, 월 $123 수준으로 동일 기능을 구현할 수 있다.

핵심 설계 원칙: **실시간 경로(Hot Path)와 배치 경로(Cold Path)를 분리**하여 각각 최적화한다. 실시간 경로는 5분 단위 집계로 대시보드를 갱신하고, 배치 경로는 S3에 Parquet(컬럼 기반 저장 포맷) 형태로 저장하여 저비용 분석을 가능하게 한다.

---

## 1. 시나리오

"AnalyticsPlatform"은 모바일 앱에서 발생하는 사용자 행동 이벤트를 실시간으로 수집, 변환, 저장하고 분석하는 데이터 파이프라인을 서버리스로 구축한다. 일 5,000만 이벤트, 피크 시 초당 2,000건이다.

---

## 2. 전체 아키텍처

```
[모바일 앱 / 웹 앱]
         │
         │ HTTPS (배치 전송, 100건/요청으로 묶어서 전송 → API 호출 횟수 절감)
         ↓
┌─────────────────┐
│ API Gateway     │ ← HTTP API ($1.00/1M) 선택. 이 규모에서 캐싱/WAF 불필요
│ (HTTP API)      │
└────────┬────────┘
         │
         ↓
┌─────────────────┐
│ Lambda:         │ → 스키마 검증 (필수 필드 존재 여부, 타입 확인)
│ 이벤트 수신/검증  │ → 데이터 정규화 (타임스탬프 형식 통일)
└────────┬────────┘ → 유효하지 않은 이벤트는 S3 에러 버킷으로 저장
         │
         ↓
┌─────────────────┐     ┌──────────────────────────┐
│ Kinesis Data    │     │ Lambda: 실시간 집계         │
│ Streams         │────→│ (텀블링 윈도우 5분)          │
│ (4 샤드)        │     │ 샤드에서 배치로 레코드 수신   │
└────────┬────────┘     └──────────┬───────────────┘
         │                        │
         │                        ↓
         │               ┌──────────────────┐
         │               │ DynamoDB          │ ← 5분 단위 집계 결과 저장
         │               │ (실시간 대시보드)   │   (활성 사용자 수, 이벤트 유형별 카운트)
         │               └──────────────────┘
         ↓
┌─────────────────┐
│ Kinesis Data    │ ← Kinesis Data Streams에서 자동으로 데이터를 읽어
│ Firehose        │   S3로 배치 전달하는 서비스
│ (변환 + 배치)    │
└────────┬────────┘
         │ Parquet 변환 + Snappy 압축, 60초 버퍼
         ↓
┌─────────────────┐     ┌──────────────────┐
│ S3 Data Lake    │────→│ Athena           │ ← S3 위의 데이터를 SQL로 직접 쿼리
│ (Parquet 저장)  │     │ (Ad-hoc 쿼리)    │   서버 없이 $5/TB 스캔 비용만
└────────┬────────┘     └──────────────────┘
         │
         ↓
┌─────────────────┐     ┌──────────────────┐
│ Glue Crawler    │────→│ QuickSight       │ ← BI 대시보드 서비스
│ (스키마 카탈로그) │     │ (BI 대시보드)     │
└─────────────────┘     └──────────────────┘
```

---

## 3. 실시간 처리 경로 (Hot Path)

Kinesis Data Streams에서 Lambda로의 이벤트 소스 매핑에 **텀블링 윈도우(Tumbling Window)**를 사용한다. 텀블링 윈도우란 고정 시간 간격(예: 5분)으로 레코드를 모아서 한 번에 Lambda에 전달하는 기능이다. 이를 통해 Lambda 호출 횟수를 줄이고, 윈도우 단위 집계를 효율적으로 수행한다.

```
Kinesis → Lambda (텀블링 윈도우):

[Kinesis Stream]
    │
    ↓ (5분 텀블링 윈도우: 5분간의 레코드를 모아서 전달)
[Lambda: 실시간 집계]
    │
    ├── 5분간 이벤트 유형별 카운트 (page_view: 12,345, button_click: 5,678)
    ├── 5분간 활성 사용자 수 (HyperLogLog 알고리즘으로 근사 계산)
    │   HyperLogLog: 대량의 고유 값 수를 적은 메모리(수 KB)로 추정하는 알고리즘
    │   오차 약 2% 이내로 정확한 카운팅보다 훨씬 효율적
    ├── 5분간 에러율 계산
    └── 이상 탐지: 전 윈도우 대비 200% 증가 시 SNS 알림
    │
    ↓
[DynamoDB: 실시간 메트릭 저장]
    │
    ↓
[API Gateway WebSocket → 대시보드에 실시간 푸시]

텀블링 윈도우 설정:
  EventSourceMapping:
    TumblingWindowInSeconds: 300   ← 5분 = 300초
    BatchSize: 10000               ← 윈도우 내 최대 레코드 수
    ParallelizationFactor: 5       ← 샤드당 5개 Lambda 병렬 처리
    (4 샤드 × 5 = 최대 20개 Lambda 동시 실행)
```

---

## 4. 배치 처리 경로 (Cold Path)

Kinesis Data Firehose(현재 Amazon Data Firehose로 명칭 변경)는 스트림 데이터를 자동으로 S3에 배치 전달하는 서비스이다. 서버 없이 데이터를 Parquet 포맷으로 변환하고, Snappy 압축을 적용하여 저장한다.

```
Kinesis Firehose → S3:

[Kinesis Firehose]
    │
    ├── 변환 Lambda: JSON → 정규화/필터링 (불필요 필드 제거, PII 마스킹)
    ├── 버퍼: 60초 또는 128MB 단위 (먼저 도달하는 조건으로 S3에 전송)
    │   → 버퍼 간격이 짧으면 소파일 문제 발생 (많은 작은 파일 → Athena 스캔 비효율)
    │   → 60~300초가 일반적. 대용량 시 128MB 버퍼로 적절한 파일 크기 유지
    ├── 압축: Snappy (압축률과 속도의 균형)
    └── 포맷: Parquet (컬럼 기반 저장 → Athena 쿼리 시 필요한 컬럼만 읽기)
    │
    ↓
[S3: s3://analytics/year=2026/month=04/day=01/hour=09/]
    │
    ↓
[Glue Crawler] → [Glue Data Catalog]
    │ S3의 파일 구조를 자동 탐색하여 테이블 스키마 등록
    ↓
[Athena 쿼리]
    → "지난 7일간 기능별 사용 빈도는?"
    → "이탈률이 높은 사용자 세그먼트는?"
    → "A/B 테스트 그룹별 전환율 비교"
```

---

## 5. 데이터 스키마와 파티셔닝

### 왜 Parquet + 파티셔닝인가

Athena는 S3를 스캔한 데이터량에 비례하여 과금된다 ($5/TB). 최적화 없이 JSON을 저장하면:
- 1개월 데이터 15억건 × 0.5KB = 750GB → 쿼리 1회에 $3.75

Parquet 포맷 + 시간 기반 파티셔닝 + Snappy 압축을 적용하면:
- Parquet 컬럼 포맷: 필요한 컬럼만 읽기 (전체의 10~20%만 스캔)
- 시간 기반 파티셔닝: WHERE 조건으로 스캔 범위 축소 (1일 = 전체의 1/30)
- Snappy 압축: 데이터 크기 60~70% 축소

최적화 후: 750GB × 20%(컬럼) × 3.3%(1일) × 35%(압축) ≈ 1.7GB → 쿼리 1회에 $0.009
**약 99.7% 비용 절감**

```
이벤트 스키마:
{
  "event_id": "uuid",                      ← 이벤트 고유 식별자
  "event_type": "page_view|button_click|purchase",  ← 이벤트 유형
  "user_id": "user-123",
  "timestamp": "2026-04-01T09:30:00Z",     ← ISO 8601 형식
  "properties": {
    "page": "/products/shoes",
    "device": "iOS",
    "app_version": "2.1.0"
  }
}

S3 파티셔닝 전략:
  s3://analytics/
    ├── year=2026/month=04/day=01/hour=09/   ← Hive 스타일 파티셔닝
    ├── year=2026/month=04/day=01/hour=10/
    └── ...

  Athena 쿼리 예시:
  SELECT event_type, COUNT(*)
  FROM analytics
  WHERE year='2026' AND month='04' AND day='01'
  GROUP BY event_type
  → 파티션 프루닝으로 해당 날짜 폴더만 스캔 (나머지 29일 데이터는 무시)
```

---

## 6. 장애 처리 전략

서버리스 데이터 파이프라인에서 데이터 유실을 방지하려면 각 구간별로 장애 대응 전략을 설계해야 한다.

```
각 구간별 장애 대응:

1. API GW → Lambda (수신):
   → API GW 스로틀링 시: 클라이언트가 429 응답을 받고 지수 백오프로 재시도
   → Lambda 오류 시: DLQ(SQS)로 실패 이벤트 저장 → 후속 Lambda가 DLQ에서 재처리

2. Lambda → Kinesis:
   → PutRecords API는 부분 실패가 가능 (100건 중 3건만 실패)
   → 응답의 FailedRecordCount를 확인하고 실패 레코드만 재시도
   → 전체 재시도 시 성공한 97건이 중복되므로 부분 재시도가 중요

3. Kinesis → Lambda (실시간 집계):
   → BisectBatchOnFunctionError: true
     실패 시 배치를 반으로 나누어 문제 레코드를 격리
   → MaximumRetryAttempts: 3 (기본값 무한 → 반드시 설정)
   → OnFailure Destination → SQS DLQ로 실패 배치 저장

4. Firehose → S3:
   → 변환 Lambda 실패 → S3 에러 버킷에 원본 데이터 자동 저장
     (에러 버킷을 주기적으로 검사하여 재처리)
   → S3 전송 실패 → Firehose 내부적으로 24시간 자동 재시도

5. 모니터링 알림:
   → IteratorAge (Kinesis): 스트림 처리 지연 모니터링.
     이 값이 증가하면 Lambda 처리 속도가 데이터 유입 속도를 따라가지 못하는 것
     → 해결: ParallelizationFactor 증가 또는 샤드 수 추가
   → DLQ 메시지 수: CloudWatch Alarm → 1건이라도 발생하면 즉시 알림
   → Lambda Error Rate: 5% 초과 시 알림 → 코드 버그 또는 외부 서비스 장애 의심
```

---

## 7. 비용 분석

```
일 5,000만 이벤트 기준 월간 비용:

API Gateway (HTTP API):
  50M/일 × 30일 / 100(배치) = 15M 요청/월
  15M × $1.00/1M = $15.00
  (AWS API Gateway 요금 페이지 기준)

Lambda (수신):
  15M 요청 × 100ms × 256MB = 384,000 GB-초
  $0.20/1M × 15 = $3.00 (요청) + $0.0000166667 × 384,000 = $6.40 (실행)
  합계: ~$9.40 (무료 티어 적용 시 더 절감)

Kinesis Data Streams (4 샤드):
  샤드 시간: 4 × $0.015/hr × 730hr = $43.80
  PUT 요청: 50M × 30 / 100(배치) = 15M 레코드 × 25KB 단위 = 375M PUT 단위
  375M × $0.014/1M = $5.25
  합계: ~$49.05

Lambda (실시간 집계, 텀블링 윈도우):
  4 샤드 × 12회/hr(5분 윈도우) × 730hr = 35,040 호출
  → 호출 수가 적으므로 비용 ~$2

Kinesis Firehose:
  50M/일 × 30일 × 0.5KB = 750GB
  750 × $0.029/GB = $21.75

S3 (저장):
  Parquet 압축 후 ~200GB/월
  $0.023/GB × 200 = $4.60

DynamoDB (실시간 대시보드):
  온디맨드 모드: ~$15

Athena:
  Parquet + 파티셔닝으로 스캔 최소화
  주 20회 쿼리 × 2GB/쿼리 = 160GB/월 × $5/TB = ~$0.80
  합계: ~$10/월 (다수 분석가가 사용하는 경우)

합계: ~$127/월

전통적 아키텍처 비교:
  Kafka 브로커 3대 (m5.large)          = $210/월
  Spark 클러스터 3대 (m5.xlarge)        = $420/월
  Elasticsearch 3노드 (r5.large)       = $450/월
  운영/관리 인력 (파트타임)             = $1,000+/월
  합계: $2,000+/월

  서버리스로 ~94% 비용 절감 + 운영 부담 제거
```

---

> **교훈**: 서버리스 데이터 파이프라인은 실시간(Kinesis + Lambda 텀블링 윈도우)과 배치(Firehose + S3 + Athena)를 분리하여 각각 최적화한다. Parquet 포맷과 시간 기반 파티셔닝은 Athena 쿼리 비용을 99% 이상 줄이는 핵심 전략이다. 단, Kinesis 샤드 수와 Lambda 동시성 설정을 피크 트래픽에 맞춰야 하며, 각 구간의 장애 처리(DLQ, BisectBatch, 에러 버킷)를 반드시 설정해야 한다.

## 주의사항

```
1. Kinesis 샤드 수 산정:
   샤드 1개 = 1,000 PUT/초 (최대) = 1MB/초 쓰기
   피크 2,000건/초 → 최소 2샤드 (PUT 기준), 여유분 포함 4샤드 권장
2. Athena 비용: $5/TB 스캔
   → Parquet + 파티셔닝으로 90% 이상 스캔 감소 가능 (AWS Athena 문서 기준)
3. Firehose 버퍼 간격(60~900초):
   → 간격이 짧으면 파일이 작아져 소파일 문제 발생 (Athena 쿼리 성능 저하)
   → 간격이 길면 데이터 신선도가 떨어짐
   → 60~300초 + 128MB 버퍼가 일반적인 설정
4. Lambda 텀블링 윈도우는 Kinesis/DynamoDB Streams에서만 사용 가능 (SQS 미지원)
5. S3 파티셔닝 키는 쿼리 패턴에 맞춰 설계
   → 시간 기반이 가장 일반적 (WHERE year='2026' AND month='04')
   → event_type별 파티셔닝도 검토 (이벤트 유형별 분석이 빈번한 경우)
```

## 멀티 클라우드 데이터 파이프라인 서비스 비교

| 구성 요소 | AWS | Azure | GCP |
|----------|-----|-------|-----|
| 스트리밍 | Kinesis Data Streams | Event Hubs | Pub/Sub |
| 배치 적재 | Kinesis Firehose | Event Hubs Capture | Dataflow |
| 데이터 레이크 | S3 + Athena | Data Lake Storage + Synapse | Cloud Storage + BigQuery |
| 카탈로그 | Glue Data Catalog | Purview | Data Catalog |

## 참고문헌 (References)

- [Amazon Kinesis Data Streams 개발자 안내서](https://docs.aws.amazon.com/streams/latest/dev/introduction.html)
- [Amazon Kinesis Data Firehose 사용 설명서](https://docs.aws.amazon.com/firehose/latest/dev/what-is-this-service.html)
- [Amazon Athena 사용 설명서](https://docs.aws.amazon.com/athena/latest/ug/what-is.html)
- [AWS Glue 개발자 안내서](https://docs.aws.amazon.com/glue/latest/dg/what-is-glue.html)
- [AWS Big Data Blog - Real-time Analytics](https://aws.amazon.com/blogs/big-data/)
