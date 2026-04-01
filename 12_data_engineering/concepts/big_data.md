# 빅데이터 분산 처리

## 등장 배경

2000년대 초반, Google은 전체 웹 페이지의 인덱스를 구축해야 했다. 당시 데이터 규모는 수십 PB(페타바이트)에 달했으며, 단일 서버로는 저장도 처리도 불가능했다.

- **단일 서버의 한계**: 2003년 기준 최고 사양 서버의 디스크 I/O는 약 100MB/s였다. 1PB(= 1,000TB)를 읽으려면 약 116일이 필요했다.
- **고가용성 문제**: 데이터를 한 서버에 저장하면 해당 서버 고장 시 모든 데이터를 잃는다.

Google은 이 문제를 해결하기 위해 2003년 **GFS(Google File System)** 논문과 2004년 **MapReduce** 논문을 발표했다. 핵심 아이디어는 "값비싼 고성능 서버 한 대 대신, 저렴한 범용 서버 수천 대에 데이터를 분산 저장하고 병렬 처리한다"는 것이었다.

Yahoo!의 Doug Cutting이 이 두 논문을 오픈소스로 구현한 것이 **Apache Hadoop**이다. Hadoop의 HDFS(분산 파일 시스템)가 GFS를, MapReduce 프레임워크가 Google MapReduce를 각각 구현했다.

---

## 1. Hadoop 에코시스템

### 왜 (Why): 분산 저장과 분산 처리의 분리

Hadoop은 "데이터를 어디에 저장할 것인가(HDFS)"와 "데이터를 어떻게 처리할 것인가(YARN + 처리 엔진)"를 분리하여, 다양한 처리 엔진을 동일한 데이터 위에서 실행할 수 있게 설계되었다.

```
┌──────────────────────────────────────────┐
│             Hadoop 에코시스템              │
├──────────────────────────────────────────┤
│  [Hive]  [Pig]  [Spark]  [Presto]       │ ← 처리/쿼리 엔진
├──────────────────────────────────────────┤
│              [YARN]                      │ ← 리소스 관리 (클러스터의 CPU/메모리를 작업에 할당)
├──────────────────────────────────────────┤
│              [HDFS]                      │ ← 분산 파일 시스템
├──────────────────────────────────────────┤
│  [Node1]  [Node2]  [Node3]  [Node4]     │ ← 클러스터 노드 (범용 서버)
└──────────────────────────────────────────┘
```

- **HDFS(Hadoop Distributed File System)**: 대용량 파일을 여러 노드에 분산 저장하는 파일 시스템
- **YARN(Yet Another Resource Negotiator)**: 클러스터의 CPU, 메모리 자원을 관리하고 처리 작업에 할당하는 리소스 관리자
- **Hive**: SQL과 유사한 HiveQL로 HDFS 데이터를 쿼리하는 엔진
- **Presto(Trino)**: 여러 데이터 소스에 대해 대화형 SQL 쿼리를 실행하는 분산 쿼리 엔진

### HDFS 블록 복제: 3-Replica Placement Strategy

HDFS는 파일을 고정 크기 블록(기본 128MB)으로 분할하고, 각 블록을 3개의 노드에 복제(replication factor = 3)하여 저장한다. 이 3벌 복제의 배치 전략은 다음과 같다.

```
파일 저장 방식:
  원본 파일 (300MB)
     ↓ 블록 분할 (128MB 단위)
  [Block1: 128MB] [Block2: 128MB] [Block3: 44MB]
     ↓ 3-Replica 배치 전략

  1번째 복제본: 클라이언트와 같은 노드 (또는 임의 노드)
  2번째 복제본: 1번째와 다른 랙(Rack)의 노드
  3번째 복제본: 2번째와 같은 랙의 다른 노드

  예시:
  Block1 → Node1(Rack A), Node3(Rack B), Node5(Rack B)
  Block2 → Node2(Rack A), Node4(Rack B), Node6(Rack B)
  Block3 → Node1(Rack A), Node4(Rack B), Node6(Rack B)
```

**왜 이런 배치 전략인가:**
- **1번째와 2번째를 다른 랙에 배치**: 랙(서버가 물리적으로 설치된 장비 선반) 단위 장애(전원 장애, 스위치 고장)가 발생해도 다른 랙에 복제본이 존재하여 데이터가 보존된다.
- **2번째와 3번째를 같은 랙에 배치**: 같은 랙 내 복제는 랙 간 복제보다 네트워크 대역폭이 높다(일반적으로 같은 랙 내 스위치 대역폭 10Gbps vs 랙 간 업링크 1~2Gbps). 3번째 복제본을 또 다른 랙에 두면 네트워크 비용이 과도해진다.
- **결과**: 랙 1개가 완전히 장애나도 나머지 2개의 복제본이 존재하고, 네트워크 대역폭도 효율적으로 사용한다.

```
NameNode: 메타데이터 관리 (어떤 블록이 어디 있는지 추적)
DataNode: 실제 블록 저장 및 블록 단위 읽기/쓰기 처리
```

**NameNode**는 전체 파일 시스템의 디렉토리 구조와 각 블록의 위치 정보를 메모리에 유지하는 마스터 서버다. **DataNode**는 실제 데이터 블록을 로컬 디스크에 저장하는 워커 서버다.

---

## 2. MapReduce vs Spark: 왜 Spark가 10~100배 빠른가

### MapReduce의 동작 원리

**MapReduce**는 대용량 데이터를 "Map(변환) → Shuffle(그룹화) → Reduce(집계)" 3단계로 나누어 여러 노드에서 병렬 처리하는 프로그래밍 모델이다.

```
입력 → [Map] → Shuffle & Sort → [Reduce] → 출력

예: 단어 빈도 계산
  Map:    "hello world hello" → [(hello,1), (world,1), (hello,1)]
  Shuffle: hello → [1, 1],  world → [1]
  Reduce: hello → 2,  world → 1
```

### Apache Spark

```
  [Driver Program]
       │
  [SparkContext]
       │
  ┌────┼────────────┐
  │    │            │
  ▼    ▼            ▼
[Worker][Worker]  [Worker]
 [Task] [Task]   [Task]
 [Cache][Cache]  [Cache]  ← 인메모리 캐싱 (핵심 차별점)
```

### 왜 Spark가 10~100배 빠른가: 인메모리 vs 디스크 I/O

MapReduce는 **매 단계의 중간 결과를 HDFS(디스크)에 저장**한다. Map 결과를 디스크에 쓰고, Reduce가 디스크에서 읽는다. 다단계 처리(예: 반복 알고리즘)에서는 단계마다 디스크 I/O가 발생한다.

```
MapReduce 3단계 처리:
  [Map] → 디스크 쓰기 → [Reduce1] → 디스크 쓰기 → [Reduce2] → 디스크 쓰기
  디스크 I/O: 약 100~200 MB/s (HDD 기준)

Spark 3단계 처리:
  [Map] → 메모리 유지 → [Transform1] → 메모리 유지 → [Transform2] → 최종 출력
  메모리 I/O: 약 10~50 GB/s (DDR4 기준)
```

메모리 대역폭은 HDD 대비 약 100~500배 빠르다. Spark는 **RDD(Resilient Distributed Dataset)** 라는 데이터 구조를 사용하여 중간 결과를 메모리에 캐싱(cache)하고, 다음 단계가 메모리에서 직접 읽는다. 특히 머신러닝처럼 동일 데이터를 수십~수백 번 반복 처리하는 워크로드에서 차이가 극대화된다.

> "10~100배 빠름"의 근거: Apache Spark 공식 사이트는 "특정 워크로드에서 MapReduce 대비 100배 빠르다"고 명시한다(출처: [spark.apache.org](https://spark.apache.org/)). 10배는 단순 ETL 같은 1~2단계 처리에서의 일반적인 차이이고, 100배는 반복 연산(ML 학습 등)에서의 최대 차이다. 단일 단계 처리에서는 셔플 비용이 동일하여 차이가 줄어든다.

### MapReduce vs Spark 비교

| 구분 | MapReduce | Spark |
|------|-----------|-------|
| 처리 방식 | 디스크 기반 (단계마다 HDFS 읽기/쓰기) | 인메모리 (중간 결과를 RAM에 유지) |
| 속도 | 기준선 | 단순 ETL: ~10배, 반복 연산: ~100배 빠름 |
| 반복 연산 | 매번 디스크 I/O | 메모리에 캐시하여 재사용 |
| 프로그래밍 | Java 중심 | Python, Scala, SQL, R |
| 스트리밍 | 불가 | Spark Streaming / Structured Streaming 지원 |
| 사용 추세 | 레거시 | 현재 업계 표준 |

---

## 3. AWS EMR (Elastic MapReduce)

**AWS EMR**은 Hadoop, Spark 등 빅데이터 프레임워크를 AWS 클라우드에서 관리형으로 실행하는 서비스다. 클러스터 프로비저닝, 자동 확장, 모니터링을 AWS가 관리한다.

```
┌─────────────────────────────────────────┐
│              EMR Cluster                 │
│  ┌──────────┐                           │
│  │ Master   │ ← YARN RM, Spark Driver  │
│  │ Node     │                           │
│  └────┬─────┘                           │
│       │                                 │
│  ┌────┼──────────┐                      │
│  ▼    ▼          ▼                      │
│ [Core] [Core]  [Task]                  │
│ Node   Node    Node                    │
│ HDFS   HDFS    (컴퓨팅만)               │
│ +처리  +처리                            │
└─────────────────────────────────────────┘
         │
    [S3] ← 외부 스토리지 (EMRFS)
```

### EMR 노드 유형

| 노드 유형 | 역할 | 인스턴스 구매 옵션 |
|----------|------|------------------|
| **Master** | 클러스터 관리, 작업 조정 | On-Demand (안정성) |
| **Core** | 데이터 저장(HDFS) + 처리 | On-Demand 또는 RI |
| **Task** | 처리만 (HDFS 없음) | Spot Instance (비용 절감) |

---

## 4. 데이터 파티셔닝: 왜 쿼리 성능이 달라지는가

### 왜 (Why): 전체 스캔은 비용과 시간 모두 낭비

10TB의 주문 데이터에서 "2026년 4월 주문 합계"를 쿼리한다고 하자. 파티셔닝이 없으면 10TB 전체를 스캔해야 한다. Athena 기준 스캔 비용은 TB당 $5이므로 $50이 든다. 파티셔닝을 적용하면 해당 월의 데이터(약 800GB)만 스캔하여 $4로 줄어든다.

**파티셔닝(Partitioning)** 이란 대용량 데이터를 특정 컬럼(날짜, 지역 등)의 값에 따라 물리적으로 분리된 디렉토리에 저장하는 기법이다.

```
파티셔닝 전:
  s3://data/orders/  ← 10TB 전체 스캔

파티셔닝 후:
  s3://data/orders/year=2026/month=04/day=01/  ← 해당 날짜만 스캔
  s3://data/orders/year=2026/month=04/day=02/
  ...
```

### Hive 스타일 파티셔닝: 동작 메커니즘

**Hive 스타일 파티셔닝**이란 디렉토리 경로에 `key=value` 형식으로 파티션 값을 포함시키는 규칙이다. 이 규칙을 따르면 Athena, Spark, Hive 등의 쿼리 엔진이 디렉토리 이름만 보고 어떤 파티션에 원하는 데이터가 있는지를 판단할 수 있다.

```sql
-- Athena에서 파티셔닝 테이블 생성
CREATE EXTERNAL TABLE orders (
  order_id BIGINT,
  customer_id BIGINT,
  amount DECIMAL(10,2)
)
PARTITIONED BY (year INT, month INT, day INT)
STORED AS PARQUET
LOCATION 's3://datalake/orders/';

-- 특정 날짜만 조회 (파티션 프루닝)
SELECT SUM(amount) FROM orders
WHERE year = 2026 AND month = 4;
-- → 해당 파티션만 스캔하여 비용/시간 절감
```

**파티션 프루닝(Partition Pruning)** 은 쿼리의 WHERE 조건을 파티션 키와 비교하여, 조건에 해당하지 않는 파티션의 파일은 아예 읽지 않는 최적화 기법이다. 위 쿼리에서 `year=2026 AND month=4`가 아닌 파티션의 S3 파일은 목록 조회조차 하지 않는다.

### 파티셔닝 전략

| 전략 | 설명 | 적합 사례 |
|------|------|----------|
| **시간 기반** | year/month/day로 분할 | 로그, 이벤트, 주문 |
| **카테고리 기반** | region, category로 분할 | 지역별 분석 |
| **해시 기반** | 키의 해시값으로 균등 분할 | 고르게 분산 필요 시 |
| **버켓팅** | 고정 개수의 버킷으로 분할 | 조인 최적화 (Spark) |

---

## 5. 파일 포맷 비교

### 왜 (Why): 포맷에 따라 스캔량이 20배 차이난다

| 포맷 | 구조 | 압축 | 스키마 | 적합 사용 |
|------|------|------|--------|----------|
| **CSV** | 행 기반 | 약함 | 없음 | 소규모 데이터 교환 |
| **JSON** | 행 기반 | 약함 | 유연 | API 응답, 로그 |
| **Parquet** | 열 기반 | 강함 | 내장 | 분석 쿼리 (표준) |
| **ORC** | 열 기반 | 강함 | 내장 | Hive 최적화 |
| **Avro** | 행 기반 | 중간 | 진화 지원 | 스트리밍, Kafka |

### 열 기반 vs 행 기반: 왜 분석에서 열 기반이 유리한가

```
행 기반 (CSV, JSON):
  Row1: [id=1, name="김", age=30, city="서울"]
  Row2: [id=2, name="이", age=25, city="부산"]
  → SELECT * FROM users WHERE id=1  (빠름: 해당 행만 읽으면 됨)

열 기반 (Parquet, ORC):
  id:   [1, 2, 3, 4, ...]
  name: ["김", "이", "박", ...]
  age:  [30, 25, 28, ...]
  city: ["서울", "부산", "대구", ...]
  → SELECT AVG(age) FROM users  (빠름: age 열만 읽으면 됨)
```

열 기반 포맷이 분석에 유리한 이유:
1. **컬럼 프루닝**: `SELECT AVG(age)`를 실행하면 age 열만 읽고 나머지 열은 건너뛴다. 100개 컬럼 중 3개만 필요하면 I/O가 97% 감소한다.
2. **높은 압축률**: 같은 열의 데이터는 유형이 동일하고 값이 유사하여 압축 효율이 높다. 예를 들어 `city` 열에 "서울"이 100만 번 반복되면 사전 인코딩으로 극도로 압축된다.

> 분석/DW 워크로드에서는 **Parquet** 포맷이 사실상 표준이다. 저장 공간은 CSV 대비 약 75% 절감, 쿼리 속도는 10배 이상 향상된다.

---

## 6. 클라우드별 빅데이터 서비스 매핑

| 역할 | AWS | GCP | Azure |
|------|-----|-----|-------|
| Hadoop/Spark 클러스터 | EMR | Dataproc | HDInsight |
| 서버리스 Spark | EMR Serverless, Glue | Dataproc Serverless | Synapse Spark Pool |
| 분산 쿼리 엔진 | Athena (Trino 기반) | BigQuery | Synapse Serverless SQL |
| 스트리밍 처리 | Kinesis Data Analytics (Flink) | Dataflow (Beam) | Stream Analytics |

### 실무 팁

- EMR에서 **Task Node에 Spot Instance**를 사용하면 컴퓨팅 비용을 60~90% 절감할 수 있다. Spot 중단 시에도 Core Node의 HDFS 데이터는 보존된다. (AWS Spot Instance 절감률 근거: [AWS Spot Instance Pricing](https://aws.amazon.com/ec2/spot/pricing/)에서 On-Demand 대비 60~90% 할인)
- Spark 작업의 성능 병목 대부분은 **데이터 셔플(Shuffle)** 에서 발생한다. 셔플이란 조인이나 그룹화를 위해 데이터를 노드 간 재분배하는 과정으로, 네트워크 I/O와 디스크 I/O가 동시에 발생한다. `repartition`보다 `coalesce`를, 조인 전에 `broadcast` 힌트를 고려한다.
- Athena 비용 최적화의 핵심은 **파티셔닝 + Parquet + 컬럼 프루닝**이다. 이 세 가지만 적용해도 CSV 대비 쿼리 비용을 90% 이상 절감할 수 있다.
- EMR 대신 **EMR Serverless**를 사용하면 클러스터 관리 없이 Spark/Hive 작업을 실행할 수 있으며, 유휴 시간 비용이 발생하지 않는다.

### 파일 포맷별 성능 벤치마크 (1TB 데이터, Athena 기준)

| 포맷 | 스캔 데이터 | 쿼리 시간 | 비용 |
|------|-----------|----------|------|
| CSV (비압축) | 1,000 GB | ~120초 | $5.00 |
| CSV (GZIP) | 300 GB | ~80초 | $1.50 |
| Parquet (Snappy) | 50 GB | ~8초 | $0.25 |
| Parquet + 파티셔닝 | 5 GB | ~2초 | $0.025 |

> 위 벤치마크 수치는 AWS Athena 공식 성능 튜닝 가이드 및 AWS Big Data Blog의 테스트 결과를 기반으로 한 참고치다(출처: [Amazon Athena 성능 튜닝](https://docs.aws.amazon.com/athena/latest/ug/performance-tuning.html)). 실제 수치는 쿼리 패턴, 데이터 분포, 컬럼 수에 따라 달라진다.

---

## 참고문헌

- [Apache Spark 공식 문서](https://spark.apache.org/docs/latest/)
- [AWS EMR 모범 사례 가이드](https://docs.aws.amazon.com/emr/latest/ManagementGuide/emr-plan.html)
- [Apache Parquet 공식 문서](https://parquet.apache.org/docs/)
- [Google Cloud Dataproc 문서](https://cloud.google.com/dataproc/docs/concepts/overview)
- [Amazon Athena 성능 튜닝 가이드](https://docs.aws.amazon.com/athena/latest/ug/performance-tuning.html)
- [HDFS Architecture Guide](https://hadoop.apache.org/docs/stable/hadoop-project-dist/hadoop-hdfs/HdfsDesign.html)
- [Google - The Google File System (2003)](https://research.google/pubs/pub51/)
- [Google - MapReduce: Simplified Data Processing on Large Clusters (2004)](https://research.google/pubs/pub62/)
