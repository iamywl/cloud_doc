# 데이터 레이크 아키텍처 설계 예제

## 등장 배경

기업의 데이터 분석 요구가 증가하면서, 기존 데이터 웨어하우스(DW)의 한계가 드러났다:

1. **비정형 데이터 저장 불가**: DW는 정형 데이터(테이블)만 저장할 수 있다. 로그 파일, 이미지, 센서 데이터, JSON 등의 비정형/반정형 데이터는 저장이 어렵다.
2. **사전 스키마 정의 필수**: DW에 데이터를 넣으려면 먼저 테이블 스키마를 정의해야 한다. 새로운 분석 요구가 생길 때마다 스키마를 변경하는 작업은 수 주가 걸릴 수 있다.
3. **높은 비용**: DW는 스토리지와 컴퓨팅이 결합되어 있어, 데이터가 증가하면 비싼 DW 노드를 추가해야 한다.

**데이터 레이크(Data Lake)**는 이러한 문제를 해결하기 위해, 모든 종류의 원시(raw) 데이터를 저비용 스토리지(S3)에 먼저 저장하고, 분석 시점에 스키마를 적용하는 아키텍처다. 2010년대 초반 Hadoop 생태계에서 시작되었으며, 클라우드에서는 S3 + Athena/EMR/Glue 조합이 대표적이다.

---

## 1. 데이터 레이크 vs 데이터 웨어하우스

### Schema-on-Read vs Schema-on-Write

- **Schema-on-Write**: 데이터 웨어하우스 방식. 데이터를 저장하기 전에 스키마(테이블 구조)를 정의하고, 데이터를 ETL(Extract, Transform, Load -- 추출, 변환, 적재) 파이프라인으로 변환하여 적재한다. 데이터 품질이 보장되지만, 새로운 분석 요구에 대응이 느리다.
- **Schema-on-Read**: 데이터 레이크 방식. 원시 데이터를 그대로 저장하고, 읽는(쿼리하는) 시점에 스키마를 적용한다. 어떤 형태의 데이터든 즉시 저장할 수 있지만, 데이터 품질 관리를 별도로 해야 한다.

| 구분 | 데이터 레이크 | 데이터 웨어하우스 |
|------|-------------|----------------|
| 데이터 형태 | 원시 데이터 (정형/반정형/비정형) | 정형 데이터 (테이블 구조) |
| 스키마 | Schema-on-Read | Schema-on-Write |
| 저장소 | S3 (TB당 약 $23/월, S3 Standard 기준, AWS S3 Pricing) | Redshift, BigQuery (컴퓨팅 포함 과금) |
| 사용자 | 데이터 엔지니어, 데이터 사이언티스트 | 비즈니스 분석가, BI 팀 |
| 비용 | 저비용 (스토리지와 컴퓨팅 분리) | 상대적 고비용 (컴퓨팅 포함) |

## 2. 전체 아키텍처

### 왜 계층 구조인가

데이터는 수집 → 저장 → 처리 → 소비의 단계를 거친다. 각 단계를 독립적인 계층으로 분리하면, 수집 방식 변경이 처리 로직에 영향을 주지 않고, 소비 도구를 교체해도 저장 계층은 그대로 유지할 수 있다.

```
┌─── 데이터 소스 ───┐
│                   │
│  [RDS/DynamoDB]   │   [애플리케이션 로그]   [IoT 센서]
│  (운영 DB)        │   (CloudWatch)          (Kinesis)
│                   │
└────────┬──────────┘
         │
         ▼
┌─── 수집 계층 (Ingestion) ───────────────────────────┐
│                                                     │
│  [DMS/CDC]      [Kinesis Data Firehose]  [AppFlow]  │
│  (DB 변경분)    (스트리밍 데이터)         (SaaS 데이터)│
│                                                     │
└────────────────────┬────────────────────────────────┘
                     ▼
┌─── 저장 계층 (Storage) ─── S3 Data Lake ────────────┐
│                                                     │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐         │
│  │ Raw Zone │→→│Transform │→→│ Curated  │         │
│  │ (원시)   │  │ Zone     │  │ Zone     │         │
│  │ JSON/CSV │  │ (정제)   │  │ (분석용) │         │
│  │ Parquet  │  │ Parquet  │  │ Parquet  │         │
│  └──────────┘  └──────────┘  └──────────┘         │
│                                                     │
│  [Lake Formation] ← 중앙 접근 제어 + 카탈로그        │
│  [Glue Data Catalog] ← 메타데이터 관리              │
└─────────────────────────────────────────────────────┘
                     │
                     ▼
┌─── 처리 계층 (Processing) ──────────────────────────┐
│                                                     │
│  [Glue ETL]       [EMR]           [Athena]          │
│  (서버리스 ETL)   (Spark/Hadoop)  (서버리스 SQL 쿼리) │
│                                                     │
└────────────────────┬────────────────────────────────┘
                     ▼
┌─── 소비 계층 (Consumption) ─────────────────────────┐
│                                                     │
│  [Redshift]      [QuickSight]     [SageMaker]       │
│  (DW/OLAP)       (BI 대시보드)    (ML 학습)          │
│                                                     │
└─────────────────────────────────────────────────────┘
```

## 3. 저장소 설계 (S3 계층 구조)

### 왜 Zone을 나누는가

원시 데이터를 직접 분석에 사용하면, 데이터 품질 문제(NULL, 중복, 형식 불일치)로 인해 분석 결과를 신뢰할 수 없다. Raw → Transformed → Curated로 단계를 거치면서 데이터 품질을 점진적으로 높인다.

```
s3://company-data-lake/
├── raw/                          ← 원시 데이터 (변경 불가, 불변 보관)
│   ├── rdb/orders/2024/01/15/    ← Hive 스타일 파티셔닝
│   ├── logs/app/2024/01/15/
│   └── iot/sensors/2024/01/15/
│
├── transformed/                  ← 정제된 데이터 (중복 제거, 타입 정리, NULL 처리)
│   ├── orders_cleaned/
│   └── user_events_enriched/
│
├── curated/                      ← 분석용 데이터마트 (비즈니스 로직 적용)
│   ├── daily_sales/              ← 일별 매출 집계
│   └── user_segments/            ← 사용자 세그먼트 분류
│
└── sandbox/                      ← 실험/탐색용 (데이터 사이언티스트용)
    └── data_science/
```

### 파일 포맷 선택

#### 왜 Parquet인가

**Parquet**: Apache에서 개발한 컬럼 기반(columnar) 파일 포맷이다. 행 기반 포맷(CSV, JSON)은 모든 컬럼을 읽어야 하지만, Parquet은 쿼리에 필요한 컬럼만 선택적으로 읽는다(**컬럼 프루닝**, Column Pruning). 또한 같은 컬럼의 값들이 연속 저장되므로 압축 효율이 높다.

| 포맷 | 유형 | 압축 | 컬럼 프루닝 | 적합 용도 |
|------|------|------|-----------|----------|
| CSV/JSON | 행 기반 | 별도 설정 필요 | 불가 (전체 행 읽기) | 원시 데이터 수집 |
| Parquet | 컬럼 기반 | Snappy 내장 (빠른 압축/해제) | 가능 | 분석 쿼리 (Athena, Spark) |
| ORC | 컬럼 기반 | Zlib 내장 (높은 압축률) | 가능 | Hive 워크로드 |
| Avro | 행 기반 | 스키마 내장 | 불가 | 스트리밍, 스키마 진화 |

**Parquet의 스캔 절감 효과와 근거**:

Athena는 스캔한 데이터량 기준으로 과금된다 ($5/TB). CSV 대비 Parquet으로 변환하면 다음 두 가지 이유로 스캔량이 크게 줄어든다:

1. **컬럼 프루닝**: 100개 컬럼 중 5개만 SELECT하면, Parquet은 해당 5개 컬럼 데이터만 읽는다. CSV는 100개 컬럼 전체를 읽어야 한다. → 이 경우만으로 95% 스캔 감소
2. **압축**: Snappy 압축으로 원본 대비 약 75% 크기 감소 (AWS Big Data 블로그 벤치마크 기준)

AWS 공식 문서("Top 10 Performance Tuning Tips for Amazon Athena")에서는 "CSV에서 Parquet으로 변환 시 스캔량을 최대 99%까지 줄일 수 있다"고 명시하고 있다. 실제 절감률은 쿼리 패턴(SELECT하는 컬럼 수)과 데이터 특성(압축률)에 따라 다르지만, 일반적인 분석 쿼리에서 87~99% 범위의 절감이 관측된다.

**권장**: Raw Zone은 원본 포맷 그대로 보존, Transformed/Curated Zone은 **Parquet + Snappy** (Athena/Redshift Spectrum 최적)

## 4. 데이터 거버넌스 (Lake Formation)

### 왜 거버넌스가 필요한가

데이터 레이크에 다양한 팀이 접근하면서, "누가 어떤 데이터를 볼 수 있는가?"라는 접근 제어가 중요해진다. S3 버킷 정책만으로는 테이블/컬럼/행 수준의 세밀한 제어가 어렵다. Lake Formation은 데이터 레이크의 중앙 거버넌스 계층이다.

```
[Lake Formation]
  ├── 데이터 카탈로그: Glue Catalog 연동 (테이블/스키마 메타데이터 관리)
  ├── 접근 제어: 테이블/컬럼/행 수준 권한
  ├── 데이터 공유: 교차 계정 공유 (다른 AWS 계정에 안전하게 데이터 제공)
  └── 감사: CloudTrail 연동 (누가 언제 어떤 데이터에 접근했는지 기록)
```

| 거버넌스 기능 | 설명 |
|-------------|------|
| 컬럼 레벨 보안 | 민감 컬럼(주민번호, 카드번호 등) 접근 제한. 특정 역할만 해당 컬럼 조회 가능 |
| 행 레벨 보안 | 부서별로 자신의 데이터만 조회. 예: 마케팅팀은 마케팅 관련 행만 접근 |
| 태그 기반 접근 제어 | LF-Tag(Lake Formation Tag)로 유연한 권한 관리. 태그에 역할을 매핑하면, 새 테이블 추가 시 태그만 부여하면 권한이 자동 적용 |
| 데이터 필터 | 조건부 접근. 예: 특정 리전의 데이터만 조회 가능 |

## 5. 비용 최적화

| 기법 | 절감 효과 | 동작 원리 |
|------|----------|----------|
| Parquet 변환 | Athena 스캔량 대폭 감소 (위 설명 참조) | 컬럼 프루닝 + Snappy 압축 |
| 파티셔닝 (년/월/일) | 불필요한 데이터 스캔 제거 | WHERE절의 날짜 조건이 파티션 경로와 매칭되면 해당 파티션만 스캔 |
| S3 Lifecycle | Raw 30일 → IA, 90일 → Glacier | 오래된 데이터를 저비용 계층으로 자동 전환 |
| Athena CTAS | 쿼리 결과를 Parquet으로 저장 | CREATE TABLE AS SELECT로 중간 결과를 최적 포맷으로 실체화 |
| Redshift Spectrum | 자주 쓰는 데이터만 Redshift, 나머지 S3 | 핫 데이터(최근 3개월)만 Redshift에, 콜드 데이터는 S3에서 직접 쿼리 |

## 6. 데이터 레이크하우스 패턴

### 왜 레이크하우스가 등장했는가

데이터 레이크는 저비용 저장에는 적합하지만, S3의 파일 기반 특성으로 인해 ACID 트랜잭션을 지원하지 못한다. 동시에 같은 파일을 수정하면 데이터가 깨질 수 있고, 행 단위 UPDATE/DELETE가 불가능하다. 이를 해결하기 위해 오픈 테이블 포맷이 등장했다.

### 오픈 테이블 포맷의 ACID on S3 메커니즘

S3 자체는 ACID를 지원하지 않는다. **Apache Iceberg, Delta Lake, Apache Hudi** 같은 오픈 테이블 포맷은 **메타데이터 파일**을 통해 S3 위에서 ACID를 구현한다. 동작 원리는 다음과 같다:

```
Apache Iceberg의 ACID 메커니즘:

1. 메타데이터 계층 구조:
   [metadata/v1.json] → [manifest-list] → [manifest] → [data files (Parquet)]
   
   - metadata 파일: 테이블의 현재 상태(스냅샷 목록)를 기록
   - manifest-list: 특정 스냅샷에 포함된 manifest 파일 목록
   - manifest: 실제 데이터 파일(Parquet) 경로와 통계 정보

2. 쓰기 트랜잭션 (원자적 커밋):
   a. 새 데이터 파일을 S3에 쓴다 (기존 파일은 건드리지 않음)
   b. 새 manifest 파일을 생성하여 새 데이터 파일을 참조
   c. 새 metadata 파일(v2.json)을 생성하여 새 manifest-list를 참조
   d. metadata 포인터를 v1.json → v2.json으로 원자적으로 교체
      (S3의 PUT 요청은 원자적이므로, 포인터 교체가 원자성을 보장)
   e. 교체 성공 → 트랜잭션 커밋 완료
      교체 실패(다른 트랜잭션이 먼저 교체) → 재시도(낙관적 동시성 제어)

3. 타임 트래블: 이전 스냅샷(v1.json)이 S3에 남아있으므로,
   과거 시점의 데이터를 그대로 조회 가능

Delta Lake도 유사하게 _delta_log/ 디렉터리에 트랜잭션 로그를 기록하여
ACID를 구현한다. Delta Lake는 S3의 조건부 PUT(If-Match)을 활용한다.
```

### 레이크하우스가 제공하는 기능

```
[Apache Iceberg / Delta Lake / Apache Hudi]
    │
    ├── ACID 트랜잭션 on S3 (위 메커니즘)
    ├── 타임 트래블 (과거 시점 쿼리 -- 스냅샷 기반)
    ├── 스키마 진화 (컬럼 추가/변경/삭제를 메타데이터 수준에서 처리)
    ├── 파티션 진화 (기존 데이터 재배치 없이 파티션 변경 가능)
    └── 행 단위 업데이트/삭제 가능 (Copy-on-Write 또는 Merge-on-Read)

→ 데이터 레이크(저비용 S3 저장) + 데이터 웨어하우스(ACID, 행 수준 제어) = 레이크하우스
```

## 7. 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 데이터 레이크 저장소 | S3 | Cloud Storage | ADLS Gen2 |
| 서버리스 쿼리 | Athena | BigQuery | Synapse Serverless |
| ETL | Glue | Dataflow / Dataproc | Data Factory |
| 메타데이터 카탈로그 | Glue Data Catalog | Data Catalog | Purview |
| 데이터 거버넌스 | Lake Formation | Dataplex | Purview |
| 데이터 웨어하우스 | Redshift | BigQuery | Synapse Analytics |
| BI | QuickSight | Looker | Power BI |

## 주의사항

- **Small Files 문제**: 작은 파일(수 KB~수 MB)이 수백만 개 쌓이면 Athena/Spark 쿼리 성능이 급락한다. 각 파일을 열고 메타데이터를 읽는 오버헤드가 실제 데이터 스캔보다 커지기 때문이다. Glue Compaction Job으로 주기적으로 작은 파일을 병합한다 (목표: 파일당 128MB~1GB).
- **파티셔닝 과도 사용**: 파티션이 너무 세분화되면(예: 시간별) 파일 수가 폭증하여 오히려 성능이 저하된다. 쿼리 패턴에 맞는 적정 수준을 유지한다 (예: 일별까지는 일반적으로 OK, 시간별은 데이터 양이 충분한 경우에만).
- **Athena 비용**: 스캔한 데이터량 기준 과금 ($5/TB, AWS Athena Pricing). Parquet 변환 + 파티셔닝을 적용하면 스캔량과 비용을 대폭 절감할 수 있다.

---

## 참고문헌 (References)

- [AWS 데이터 레이크 아키텍처 가이드](https://docs.aws.amazon.com/whitepapers/latest/building-data-lakes/building-data-lake-aws.html)
- [Apache Iceberg 공식 문서](https://iceberg.apache.org/docs/latest/)
- [Delta Lake 공식 문서](https://docs.delta.io/latest/index.html)
- [Google BigQuery 문서](https://cloud.google.com/bigquery/docs)
- [Azure Data Lake Storage 문서](https://learn.microsoft.com/en-us/azure/storage/blobs/data-lake-storage-introduction)
- [AWS - Top 10 Performance Tuning Tips for Athena](https://aws.amazon.com/blogs/big-data/top-10-performance-tuning-tips-for-amazon-athena/)
- [Apache Iceberg - Spec (Table Format)](https://iceberg.apache.org/spec/)
