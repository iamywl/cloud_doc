# 대규모 배치 처리 인프라 설계 예제

## 등장 배경

이커머스, 금융, 미디어 등 데이터 집약적 산업에서는 매일 수억 건의 로그를 분석하여 추천, 사기 탐지, 리포트 등을 생성해야 한다. 이 작업은 실시간이 아닌 **일괄 처리(batch processing)**로 수행하는 것이 효율적이다. 온프레미스 환경에서는 이를 위해 상시 운영되는 대규모 클러스터가 필요했고, 작업이 없는 시간에도 서버 비용이 발생했다. 클라우드에서는 **작업 시간에만 클러스터를 생성하고 완료 후 삭제**하여 비용을 획기적으로 줄일 수 있다. 특히 Spot Instance를 활용하면 비용을 추가로 60~90% 절감할 수 있다.

---

## 시나리오

이커머스 플랫폼에서 매일 1억 건의 주문 로그를 분석하여 개인화 추천, 사기 탐지, 비즈니스 리포트를 생성한다. 매일 새벽 2시에 시작하여 오전 8시까지 완료해야 한다.

---

## 1. 전체 아키텍처

```
[S3: 원본 데이터]
      │
      ▼
┌─── AWS Batch ──────────────────────────────────┐
│                                                 │
│  [Job Queue - Priority]                        │
│  (작업 우선순위 큐 — 높은 우선순위 작업이 먼저  │
│   컴퓨팅 자원을 할당받음)                       │
│      │                                         │
│      ├─→ [추천 분석] ───→ Spot Fleet (r6g)     │
│      │    (Spark on EMR)   64대 × 2시간        │
│      │                                         │
│      ├─→ [사기 탐지] ───→ Spot Fleet (p4d)     │
│      │    (ML Inference)   8대 × 1시간         │
│      │                                         │
│      └─→ [리포트 생성] ─→ Spot Fleet (c7g)     │
│           (Presto Query)   16대 × 30분         │
│                                                 │
└─────────────────────────────────────────────────┘
      │
      ▼
[S3: 결과 저장] → [DynamoDB: 추천 API 서빙용]
                → [QuickSight: BI 대시보드]
                → [SNS: 사기 탐지 알림]
```

AWS Batch: 컨테이너 기반 배치 작업을 정의하고, 작업 큐와 컴퓨팅 환경을 자동 관리하는 서비스. 작업 수에 따라 인스턴스를 자동으로 추가/제거한다.
EMR(Elastic MapReduce): Apache Spark, Hive 등 빅데이터 프레임워크를 관리형으로 제공하는 서비스.
Presto: 분산 SQL 쿼리 엔진. 대용량 데이터를 SQL로 빠르게 분석할 수 있다.
QuickSight: AWS의 BI(Business Intelligence) 시각화/대시보드 서비스.

---

## 2. 컴퓨팅 설계

### 왜 작업별로 다른 인스턴스를 사용하는가?

각 배치 작업은 리소스 요구 패턴이 다르다. 추천 분석(Spark)은 데이터를 메모리에 올려 처리하므로 메모리 집약적이고, 사기 탐지(ML 추론)는 GPU가 필요하며, 리포트 생성(SQL 쿼리)은 CPU 집약적이다. 각 작업에 최적화된 인스턴스를 선택하면 비용 대비 성능을 극대화할 수 있다.

| 작업 | 인스턴스 | 선택 이유 | 수량 |
|------|---------|------|------|
| 추천 분석 (Spark) | r6g.4xlarge | 메모리 집약 (128GB) + Graviton(비용 효율) | 64대 |
| 사기 탐지 (ML) | p4d.24xlarge | GPU 8개 필요 (A100, 대규모 모델 추론) | 8대 |
| 리포트 생성 (SQL) | c7g.2xlarge | CPU 집약 (Presto 쿼리) + Graviton | 16대 |

### Spot Instance 전략 — 왜 배치 처리에 Spot이 적합한가?

배치 처리는 (1) 실시간 응답이 불필요하고, (2) 작업을 재시작하거나 재시도할 수 있으며, (3) 작업 시간에 여유(6시간 윈도우)가 있다. 이 세 조건이 Spot의 "2분 전 회수" 리스크를 감수할 수 있게 만든다.

```
비용 절감 계산:

  On-Demand 기준 (일일):
    r6g.4xlarge × 64대 × 2시간 = $163.84
    p4d.24xlarge × 8대 × 1시간 = $196.08
    c7g.2xlarge × 16대 × 30분  = $4.38
    총: $364.30/일

  Spot 적용 (70% 할인 가정 — 실제 할인율은 인스턴스 타입/AZ/시점에 따라 변동):
    총: $109.29/일

  월간 절감: ($364 - $109) × 30 = $7,650/월
```

### Spot 중단 대응

Spot 인스턴스가 회수되더라도 작업 진행 상태를 보존하고 재시작할 수 있는 전략을 작업 유형별로 설계한다.

```
체크포인트 전략:

  Spark 작업:
    → Shuffle 데이터(중간 집계 결과)를 S3에 저장
    → 중단 시 완료된 파티션(데이터 분할 단위)부터 재시작
    → spark.speculation = true (느린 태스크를 다른 노드에서 재실행하여
      Spot 중단으로 느려진 노드의 영향을 최소화)

  ML 추론:
    → SQS로 작업 큐 관리 (각 추론 요청이 하나의 SQS 메시지)
    → 인스턴스 회수 시, 처리 중이던 메시지의 가시성 타임아웃이 만료되면 큐에 재출현
    → 다른 인스턴스가 자동으로 재처리

  리포트:
    → Presto SQL 쿼리는 멱등성(idempotent) 보장 — 같은 쿼리를 여러 번 실행해도 결과 동일
    → 중단 시 동일 쿼리 재실행
```

---

## 3. 데이터 파이프라인

```
데이터 흐름:

  [주문 로그 (실시간 발생)]
       │
       ▼
  [Kinesis Data Firehose]
  (실시간 스트리밍 데이터를 S3로 자동 전송하는 관리형 서비스)
       │
       ▼
  [S3: Raw Zone]  (Parquet 포맷, 날짜별 파티셔닝)
       │            s3://data-lake/raw/orders/dt=2026-04-01/
       ▼
  [EMR Spark: ETL]
  (ETL: Extract-Transform-Load — 원본 데이터를 정제/변환하여 분석 가능한 형태로 가공)
       │
       ▼
  [S3: Processed Zone]  (정제/집계 완료된 데이터)
       │
       ├──→ [추천 엔진: Spark ML]
       ├──→ [사기 탐지: SageMaker]
       └──→ [리포트: Athena/Presto]

Parquet: 열 기반(columnar) 파일 포맷. 특정 열만 읽을 수 있어 분석 쿼리 성능이 높고,
         압축 효율이 좋아 CSV 대비 저장 공간과 쿼리 비용을 최대 90% 절감한다.
파티셔닝: 데이터를 날짜/카테고리 등의 기준으로 디렉토리를 분리하여 저장.
          쿼리 시 필요한 파티션만 스캔하므로 I/O를 대폭 줄인다.
```

---

## 4. AWS Batch 설정

### Job Definition

```
추천 분석 Job:
  컨테이너:  spark-recommendation:latest (Docker 이미지)
  vCPU:     16
  메모리:    64 GB
  타임아웃:  4시간 (정상 소요 2시간 + 재시도/Spot 중단 대비 2시간 안전 마진)
  재시도:    3회 (실패 시 자동 재실행)

사기 탐지 Job:
  컨테이너:  fraud-detection:latest
  GPU:      8 (p4d.24xlarge의 A100 GPU 8개 사용)
  메모리:    320 GB (GPU 메모리 포함)
  타임아웃:  2시간
  재시도:    2회
```

### Compute Environment

```
Spot Compute Environment (주 사용):
  인스턴스 타입: r6g.4xlarge, r6g.8xlarge, r6i.4xlarge
    → 다중 타입 지정으로 Spot 가용성 향상
  할당 전략: BEST_FIT_PROGRESSIVE
    → 작업 요구사항에 가장 맞는 인스턴스부터 시도하고,
      용량 부족 시 다음으로 적합한 타입으로 자동 전환
  최소 vCPU: 0 (작업 없을 때 인스턴스 0대 → 비용 0)
  최대 vCPU: 2048 (최대 확장 한도)
  Spot 비율: 100% (배치 작업은 중단 허용)

On-Demand Fallback (보조):
  → Spot 용량이 부족하여 작업이 대기 중일 때 자동 전환
  → 최대 vCPU: 512 (비용 상한)
  → 데드라인 준수를 위한 안전장치
```

---

## 5. 스케줄링과 모니터링

### 실행 스케줄

```
EventBridge 스케줄 (cron 기반 트리거):
  02:00 → ETL 작업 시작 (1시간 소요)
  03:00 → 추천 분석 시작 (2시간, ETL 완료 의존)
  03:00 → 사기 탐지 시작 (1시간, ETL과 병렬 실행 가능)
  05:00 → 리포트 생성 시작 (30분, 추천/사기탐지 완료 후)
  05:30 → 결과 배포 (DynamoDB에 추천 데이터 적재, QuickSight 갱신)
  
  08:00 데드라인 → 07:00까지 미완료 시 알림
  → 6시간 윈도우 중 실제 소요 ~3.5시간, 안전 마진 ~2.5시간
```

### 모니터링

```
CloudWatch 대시보드:
  ├─ 작업 진행률 (완료/실행중/대기/실패 건수)
  ├─ Spot 중단 횟수 (회수 빈도 추적)
  ├─ 인스턴스 비용 (실시간 누적)
  └─ 처리 건수 / 소요 시간 (SLA 모니터링)

알림:
  작업 실패 3회 연속 → PagerDuty 긴급 알림 (온콜 엔지니어 호출)
  07:00 미완료 → Slack 경고 (데드라인 1시간 전)
  Spot 용량 부족 → On-Demand 전환 알림 (비용 영향 모니터링)
```

---

## 6. 장애 대응

| 장애 유형 | 대응 |
|---------|------|
| Spot 대량 회수 | On-Demand Fallback으로 자동 전환 + 체크포인트에서 재시작 |
| ETL 실패 | 3회 재시도, 모든 재시도 실패 시 이전 날 데이터로 대체하여 후속 작업 진행 |
| S3 접근 오류 | VPC Endpoint 경유(인터넷 거치지 않음), SDK 레벨 재시도 로직(지수 백오프) |
| 데드라인 초과 위험 | 우선순위 높은 작업(사기 탐지)만 실행, 나머지(리포트)는 지연 처리 |

---

## 7. 비용 요약

| 항목 | On-Demand | Spot 적용 | 월간 비용 |
|------|-----------|----------|----------|
| 추천 분석 | $163/일 | $49/일 | $1,470 |
| 사기 탐지 | $196/일 | $59/일 | $1,770 |
| 리포트 생성 | $4/일 | $1.2/일 | $36 |
| 데이터 전송 | - | - | $200 |
| **총합** | **$10,890** | **$3,476** | **68% 절감** |

(Spot 할인율 70% 가정. 실제 할인율은 인스턴스 타입/AZ/시점에 따라 변동)

---

## 실무 팁

- AWS Batch의 BEST_FIT_PROGRESSIVE 전략은 작업의 vCPU/메모리 요구에 가장 맞는 인스턴스부터 시도하고, 용량 부족 시 다음 타입으로 자동 전환한다. SPOT_CAPACITY_OPTIMIZED와 결합하면 가용 용량이 많은 풀에서 할당되어 회수율이 낮아진다
- Spark 작업에서 `spark.speculation = true`를 설정하면, 느린 태스크(straggler)를 다른 노드에서 재실행하여 Spot 중단 영향을 최소화한다
- Parquet 포맷은 열 기반(columnar) 저장으로, 쿼리가 필요한 열만 읽으므로 Athena/Presto 쿼리 비용을 CSV 대비 최대 90% 절감한다 (출처: AWS Athena 모범 사례)
- 데드라인 기반 작업에서는 SLA 시간의 50%를 안전 마진으로 확보한다 (예: 6시간 윈도우 → 3시간 내 완료 목표)
- EMR Serverless는 Spark/Hive 클러스터를 자동 관리하여 클러스터 프로비저닝/종료 운영 부담을 크게 줄인다

---

## 참고문헌 (References)

- [AWS Batch 사용 설명서](https://docs.aws.amazon.com/batch/latest/userguide/what-is-batch.html)
- [AWS EMR 모범 사례](https://docs.aws.amazon.com/emr/latest/ManagementGuide/emr-plan.html)
- [AWS Spot Instance 배치 처리 모범 사례](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/spot-best-practices.html)
- [Apache Spark 공식 문서 - Tuning](https://spark.apache.org/docs/latest/tuning.html)
- [AWS Well-Architected Framework - 비용 최적화 기둥](https://docs.aws.amazon.com/wellarchitected/latest/cost-optimization-pillar/welcome.html)
