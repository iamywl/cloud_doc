# 데이터 레이크

## 등장 배경

2000년대 후반, 기업의 데이터는 기존 데이터 웨어하우스(DW)로는 감당할 수 없는 상황에 이르렀다.

- **비정형 데이터 증가**: 클릭스트림 로그, 이미지, 동영상, IoT 센서 데이터 등은 정형 스키마에 맞지 않아 DW에 적재할 수 없었다. DW는 사전에 테이블 스키마를 정의한 후에만 데이터를 저장할 수 있었기 때문이다.
- **스키마 사전 정의의 비용**: 데이터를 DW에 적재하려면 먼저 스키마를 설계하고 ETL 파이프라인을 구축해야 하는데, 이 과정에 수 주가 소요되었다. "데이터를 일단 모아두고 나중에 분석 방법을 결정하자"는 요구에 대응할 수 없었다.
- **비용 문제**: DW는 컴퓨팅과 스토리지가 결합된 고비용 시스템이어서, 원본 데이터를 전부 보관하기에는 비용이 과도했다.

**데이터 레이크(Data Lake)** 는 이러한 문제를 해결하기 위해 등장한 중앙 저장소다. 구조화(정형), 반구조화(JSON, XML), 비구조화(이미지, 동영상) 데이터를 **원본 그대로** 저장하며, 스키마 정의 없이 데이터를 먼저 적재하고 읽을 때 스키마를 적용하는 방식(Schema-on-Read)을 사용한다.

---

## 1. Schema-on-Read vs Schema-on-Write: 핵심 차이

### 왜 (Why): 데이터 활용 방법을 저장 시점에 결정할 수 없는 경우가 있다

**Schema-on-Write**는 데이터를 저장하기 전에 스키마(컬럼명, 데이터 타입, 제약 조건)를 먼저 정의하고, 이 스키마에 맞는 데이터만 적재하는 방식이다. 데이터 웨어하우스가 이 방식을 사용한다. 장점은 저장된 데이터의 구조와 품질이 보장된다는 것이고, 단점은 새로운 데이터 소스를 추가할 때마다 스키마 설계와 ETL 개발이 선행되어야 한다는 것이다.

**Schema-on-Read**는 데이터를 원본 그대로 저장하고, 쿼리(읽기) 시점에 스키마를 적용하는 방식이다. 데이터 레이크가 이 방식을 사용한다. JSON 파일을 S3에 그대로 올린 후, Athena에서 쿼리할 때 `CREATE EXTERNAL TABLE`로 컬럼 매핑을 정의하는 것이 전형적인 예다.

### 어떻게 (How): 엔지니어링 관점의 차이

| 관점 | Schema-on-Write (DW) | Schema-on-Read (Data Lake) |
|------|----------------------|---------------------------|
| 저장 시 | 스키마 정의 → 데이터 변환 → 적재 | 원본 그대로 적재 |
| 읽기 시 | 이미 구조화되어 있어 즉시 쿼리 | 쿼리 시 스키마 매핑 적용 (Athena EXTERNAL TABLE 등) |
| 적재 속도 | 느림 (변환 필요) | 빠름 (변환 불필요) |
| 쿼리 성능 | 빠름 (최적화된 구조) | 가변적 (데이터 포맷/품질에 의존) |
| 유연성 | 낮음 (스키마 변경 비용 큼) | 높음 (동일 데이터를 다른 스키마로 해석 가능) |

---

## 2. 데이터 레이크 vs 데이터 웨어하우스

| 구분 | 데이터 레이크 | 데이터 웨어하우스 |
|------|-------------|-----------------|
| 저장 방식 | 객체 스토리지(S3)에 원본 파일 저장. 파일 포맷은 JSON, CSV, Parquet 등 다양 | 전용 DW 엔진의 내부 스토리지에 정제된 정형 데이터 저장 |
| 스키마 | Schema-on-Read | Schema-on-Write |
| 데이터 유형 | 정형+반정형+비정형 | 정형 데이터 |
| 스토리지 비용 | S3 Standard: ~$0.023/GB/월 | Redshift RA3: ~$0.024/GB/월이지만 컴퓨팅 비용이 추가 |
| 쿼리 성능 | 가변적. Parquet + 파티셔닝 적용 시 DW에 근접 | 빠름. 인덱스, 분산키, 정렬키로 최적화 |
| 사용자 | 데이터 사이언티스트, 엔지니어 | 분석가, 비즈니스 사용자 |
| 위험 | 거버넌스 없이는 데이터 늪(Data Swamp)으로 전락 | 유연성 부족, 높은 비용 |

**현대적 접근: 레이크하우스(Lakehouse)** -- 데이터 레이크에 원본을 저장하되, Delta Lake/Iceberg 같은 오픈 테이블 포맷으로 ACID 트랜잭션과 스키마 관리를 추가하여 DW 수준의 신뢰성을 제공하는 패턴이다.

---

## 3. 데이터 레이크 아키텍처

### 계층 구조 (Zone): 왜 데이터를 계층별로 분리하는가

데이터 레이크에 모든 데이터를 한 곳에 뒤섞어 저장하면, "이 Parquet 파일은 정제된 것인지 원본인지", "이 데이터를 비즈니스 의사결정에 써도 되는지" 알 수 없게 된다. 계층(Zone)을 나누는 이유는 **데이터의 신뢰도와 가공 수준을 구분**하기 위해서다.

```
┌────────────────────────────────────────────────┐
│                  S3 Data Lake                   │
├──────────┬──────────┬──────────┬───────────────┤
│  Raw     │ Cleansed │ Curated  │  Sandbox      │
│  Zone    │  Zone    │  Zone    │  Zone         │
├──────────┼──────────┼──────────┼───────────────┤
│ 원본     │ 정제된    │ 비즈니스 │ 탐색/실험용   │
│ 데이터   │ 데이터    │ 집계 결과│ (데이터 과학) │
│          │          │          │               │
│ JSON     │ Parquet  │ Parquet  │ 자유 형식     │
│ CSV      │ (타입O)  │ (집계됨) │               │
│ 로그     │          │          │               │
└──────────┴──────────┴──────────┴───────────────┘
     ↑           ↑           ↑
   수집        Glue ETL    Glue ETL
```

- **Raw Zone**: 소스 시스템의 데이터를 변환 없이 원본 그대로 저장한다. 이후 ETL 로직이 변경되더라도 원본에서 재처리할 수 있다.
- **Cleansed Zone**: 타입 변환, NULL 처리, 중복 제거 등 기본 정제를 마친 데이터를 Parquet 포맷으로 저장한다.
- **Curated Zone**: 비즈니스 규칙이 적용된 집계 결과(일별 매출, 월별 리텐션 등)를 저장한다. BI 도구가 직접 조회하는 계층이다.
- **Sandbox Zone**: 데이터 사이언티스트가 자유롭게 탐색/실험하는 공간이다.

### S3 버킷 네이밍 규칙 예시

```
s3://company-datalake-raw/
  ├── database/orders/year=2026/month=04/
  ├── logs/application/2026/04/01/
  └── external/partner-api/2026/04/

s3://company-datalake-cleansed/
  ├── orders/year=2026/month=04/  (Parquet, 파티셔닝)
  └── users/year=2026/month=04/

s3://company-datalake-curated/
  ├── daily-sales-summary/
  └── monthly-retention-report/
```

---

## 4. AWS Lake Formation

```
┌─────────────────────────────────────────┐
│           AWS Lake Formation             │
│                                         │
│  ┌──────────┐  ┌──────────┐  ┌───────┐ │
│  │ 데이터    │  │ 보안/    │  │ 데이터 │ │
│  │ 수집/등록 │  │ 접근제어 │  │ 카탈로그│ │
│  └──────────┘  └──────────┘  └───────┘ │
│        ↕              ↕           ↕     │
│  ┌──────────────────────────────────┐   │
│  │         S3 Data Lake             │   │
│  └──────────────────────────────────┘   │
└─────────────────────────────────────────┘
         │              │
    ┌────┴────┐    ┌────┴────┐
    │ Athena  │    │ Redshift │
    │ (쿼리)  │    │ Spectrum │
    └─────────┘    └─────────┘
```

### Lake Formation 핵심 기능

| 기능 | 설명 |
|------|------|
| **Blueprint** | RDS, CloudTrail 등에서 자동 데이터 수집 |
| **세밀한 접근제어** | 테이블, 컬럼, 행 레벨 권한 관리 |
| **데이터 카탈로그** | Glue Data Catalog 기반 메타데이터 관리 |
| **교차 계정 공유** | 다른 AWS 계정에 데이터 공유 |

---

## 5. 오픈 테이블 포맷: 데이터 레이크에 ACID를 가져오다

### 왜 (Why): 데이터 레이크의 근본적 한계

S3에 Parquet 파일을 직접 저장하는 방식은 다음과 같은 한계가 있었다.
- **ACID 트랜잭션 불가**: 파일 쓰기 중 실패하면 절반만 쓰인 손상된 파일이 남는다
- **동시 쓰기 충돌**: 두 작업이 같은 파티션에 동시에 쓰면 데이터가 손상될 수 있다
- **행 단위 삭제/수정 불가**: Parquet 파일 전체를 다시 써야 한다

오픈 테이블 포맷(Delta Lake, Iceberg, Hudi)은 S3 위에 **메타데이터 레이어**를 추가하여 이 문제를 해결한다. 실제 데이터는 여전히 S3의 Parquet 파일이지만, 어떤 파일이 유효한지를 추적하는 매니페스트 파일(manifest/log)을 관리하여 트랜잭션을 구현한다.

| 기능 | Delta Lake | Apache Iceberg | Apache Hudi |
|------|-----------|---------------|-------------|
| 개발사 | Databricks | Netflix/Apple | Uber |
| ACID 트랜잭션 | O | O | O |
| 타임 트래블 | O | O | O |
| 스키마 진화 | O | O | O |
| Upsert/Delete | O | O | O (핵심 기능) |
| AWS 통합 | EMR, Glue | Athena, EMR | EMR, Glue |

### Delta Lake 예시

```python
# Delta Lake로 Upsert (Merge)
from delta.tables import DeltaTable

delta_table = DeltaTable.forPath(spark, "s3://lake/orders")
delta_table.alias("target").merge(
    new_data.alias("source"),
    "target.order_id = source.order_id"
).whenMatchedUpdateAll() \
 .whenNotMatchedInsertAll() \
 .execute()

# 타임 트래블 (과거 시점 데이터 조회)
df = spark.read.format("delta") \
    .option("timestampAsOf", "2026-03-31") \
    .load("s3://lake/orders")
```

---

## 6. 데이터 거버넌스: 데이터 늪 방지의 핵심

### 왜 (Why): 거버넌스 없는 데이터 레이크는 데이터 늪(Data Swamp)이 된다

데이터 늪이란 누가 어떤 데이터를 올렸는지, 이 데이터가 신뢰할 수 있는지, 어떤 의미인지 아무도 모르는 상태의 데이터 레이크를 말한다. Raw Zone에 JSON 파일 수만 개가 쌓여 있는데 카탈로그도 없고 소유자도 불명이면, 데이터가 아무리 많아도 활용할 수 없다.

### 거버넌스 핵심 요소

| 요소 | 설명 | 도구 |
|------|------|------|
| **카탈로그** | 데이터 자산 검색 및 메타데이터 | Glue Catalog, DataHub |
| **계보 (Lineage)** | 데이터 원본~최종 사용까지 추적 | OpenLineage, Marquez |
| **품질** | 데이터 정확성/완전성 검증 | Great Expectations, Deequ |
| **접근 제어** | 누가 어떤 데이터에 접근 가능한지 | Lake Formation, Ranger |
| **보안** | 암호화, 마스킹, 감사 로그 | Macie, CloudTrail |

### 데이터 카탈로그 구조

```
Glue Data Catalog:
  └── Database: ecommerce
       ├── Table: raw_orders
       │    ├── Column: order_id (bigint)
       │    ├── Column: customer_id (bigint)
       │    ├── Column: amount (decimal)
       │    ├── Partition: year=2026/month=04
       │    └── Location: s3://lake-raw/orders/
       └── Table: curated_daily_sales
            ├── Column: date (date)
            ├── Column: total_sales (decimal)
            └── Location: s3://lake-curated/daily-sales/
```

---

## 7. 클라우드별 데이터 레이크 서비스 매핑

| 역할 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 오브젝트 스토리지 | S3 | Cloud Storage | Blob Storage (ADLS Gen2) |
| 데이터 레이크 관리 | Lake Formation | Dataplex | Purview + Synapse |
| 카탈로그 | Glue Data Catalog | Data Catalog | Purview |
| 서버리스 쿼리 | Athena | BigQuery (External Table) | Synapse Serverless SQL |
| ETL 엔진 | Glue (Spark) | Dataproc (Spark) | Synapse Spark Pool |

### 실무 팁

- 오픈 테이블 포맷(Iceberg, Delta Lake, Hudi) 도입 시 **Iceberg**가 현재 업계 표준으로 수렴 중이다. AWS Athena, EMR, Redshift Spectrum 모두 Iceberg를 네이티브 지원한다.
- S3 데이터 레이크의 **비용 최적화**는 Lifecycle 정책으로 자동화한다. Raw Zone은 30일 후 IA, 90일 후 Glacier Instant Retrieval, 365일 후 Glacier Deep Archive로 전환하는 것이 일반적이다.
- 데이터 레이크에 **소형 파일(Small File)** 이 과다 생성되면 쿼리 성능이 급격히 저하된다. S3 API는 파일별로 GET 요청을 보내므로, 1MB 파일 1,000개보다 1GB 파일 1개가 훨씬 효율적이다. Spark의 `coalesce`나 Iceberg의 `rewrite_data_files`로 파일을 주기적으로 컴팩션한다.
- Parquet 파일의 적정 크기는 **128MB~1GB** 사이이다. 이보다 작으면 파일 메타데이터 오버헤드가 증가하고, 크면 단일 파일 처리 시 병렬성이 감소한다.

---

## 참고문헌

- [AWS Lake Formation 개발자 가이드](https://docs.aws.amazon.com/lake-formation/latest/dg/what-is-lake-formation.html)
- [Apache Iceberg 공식 문서](https://iceberg.apache.org/docs/latest/)
- [Google Cloud Dataplex 개요](https://cloud.google.com/dataplex/docs/overview)
- [Azure Data Lake Storage Gen2 소개](https://learn.microsoft.com/ko-kr/azure/storage/blobs/data-lake-storage-introduction)
- [Netflix - 데이터 레이크에서 Apache Iceberg 도입 사례](https://netflixtechblog.com/apache-iceberg-at-netflix-6ec459834ec7)
