# 데이터 엔지니어링 초급 문제

> 데이터 파이프라인, 스트리밍, 빅데이터 기본 개념을 확인하는 초급 문제입니다.

---

## Q1. ETL과 ELT의 차이를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

온프레미스 시대에는 DW(데이터 웨어하우스)의 컴퓨팅 자원이 제한적이어서, 복잡한 변환 로직을 DW 내부에서 실행하면 분석 쿼리 성능이 저하되었다. 그래서 별도의 변환 서버에서 데이터를 가공한 후 DW에 적재하는 ETL 방식이 표준이었다. 클라우드 DW(BigQuery, Redshift)는 컴퓨팅과 스토리지가 분리되어 변환을 DW 내부에서 처리할 수 있게 되면서 ELT가 등장했다.

### ETL과 ELT의 차이

**ETL(Extract-Transform-Load)** 은 소스에서 데이터를 추출한 후 별도 서버에서 변환하고 DW에 적재하는 방식이다.
**ELT(Extract-Load-Transform)** 는 소스에서 추출한 원본을 DW에 먼저 적재한 후, DW의 SQL 엔진으로 변환하는 방식이다.

| 구분 | ETL | ELT |
|------|-----|-----|
| 순서 | 추출 → **변환** → 적재 | 추출 → 적재 → **변환** |
| 변환 위치 | 별도 처리 서버 (Spark, Glue) | 대상 DW 내부 (SQL) |
| 적합 환경 | 온프레미스, 복잡한 변환 로직 | 클라우드 DW (BigQuery, Redshift) |
| 원본 보관 | 변환된 데이터만 저장 | 원본도 보관 가능 |

**현재 트렌드:** 클라우드 DW의 강력한 컴퓨팅 파워를 활용하는 **ELT**가 주류가 되고 있다. DW에 원본을 적재한 후 SQL로 변환하는 것이 파이프라인 관리가 더 단순하다.

</details>

---

## Q2. 배치 처리와 실시간(스트리밍) 처리의 차이를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 두 가지 방식이 필요한가

데이터의 **허용 지연 시간(latency tolerance)** 에 따라 처리 방식이 달라진다. "어제의 매출 리포트"는 1시간 지연이 허용되지만, "실시간 이상 거래 탐지"는 수 초 이내에 처리해야 한다.

- **배치 처리(Batch Processing)**: 일정 주기(시간/일/주)마다 축적된 데이터를 한꺼번에 처리하는 방식이다.
- **실시간 처리(Stream Processing)**: 이벤트가 발생하는 즉시 연속적으로 처리하는 방식이다.

| 구분 | 배치 처리 | 실시간(스트리밍) 처리 |
|------|----------|-------------------|
| 데이터 처리 시점 | 일정 주기 (시간/일/주) | 이벤트 발생 즉시 |
| 지연시간 | 분~시간 | 밀리초~초 |
| 데이터 크기 | 대량 일괄 처리 | 건별 또는 마이크로배치 |
| 복잡도 | 낮음 | 높음 (순서, 중복, 지연) |
| 비용 | 효율적 | 상시 가동 필요 |
| 예시 | 일별 매출 리포트, DW 적재 | 실시간 대시보드, 이상 탐지 |

**선택 기준:** "데이터가 1시간 늦게 처리되어도 비즈니스에 영향이 없는가?" → 그렇다면 배치가 비용 효율적이다. 실시간이 반드시 필요한 경우에만 스트리밍을 도입한다.

</details>

---

## Q3. 데이터 웨어하우스와 데이터 레이크의 차이를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 두 가지 저장소가 필요한가

**데이터 웨어하우스(Data Warehouse)** 는 여러 소스의 데이터를 분석에 최적화된 정형 구조로 통합한 저장소다. 데이터를 저장하기 전에 스키마를 정의해야 한다(**Schema-on-Write**).

**데이터 레이크(Data Lake)** 는 정형/반정형/비정형 데이터를 원본 그대로 저장하는 중앙 저장소다. 스키마 정의 없이 먼저 저장하고, 읽을 때 스키마를 적용한다(**Schema-on-Read**).

- **Schema-on-Write**: 데이터를 저장하기 전에 컬럼명, 데이터 타입을 먼저 정의하고, 이 스키마에 맞는 데이터만 적재하는 방식이다.
- **Schema-on-Read**: 데이터를 원본 그대로 저장하고, 쿼리(읽기) 시점에 스키마를 적용하는 방식이다.

| 구분 | 데이터 웨어하우스 | 데이터 레이크 |
|------|-----------------|-------------|
| 데이터 형태 | 정제/변환된 정형 데이터 | 원본 그대로 (정형+반정형+비정형) |
| 스키마 | Schema-on-Write (저장 전 정의) | Schema-on-Read (읽을 때 정의) |
| 사용자 | 비즈니스 분석가 | 데이터 엔지니어, 사이언티스트 |
| 비용 | 높음 (컴퓨팅 포함) | 낮음 (스토리지 중심) |
| 쿼리 성능 | 빠름 (최적화된 구조) | 가변적 |
| AWS 서비스 | Redshift | S3 + Athena + Glue |

**현대적 접근:** 데이터 레이크에 원본을 저장하고, 분석에 필요한 데이터만 DW로 적재하는 **레이크하우스(Lakehouse)** 패턴이 주목받고 있다. Delta Lake, Apache Iceberg 같은 오픈 테이블 포맷으로 데이터 레이크에 DW 수준의 ACID 트랜잭션과 스키마 관리를 추가한다.

</details>

---

## Q4. Parquet 파일 포맷이 CSV보다 분석 쿼리에 유리한 이유를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 파일 포맷이 중요한가

동일한 1TB 데이터를 CSV로 저장하면 Athena 쿼리 비용이 $5인데, Parquet로 저장하면 $0.25로 줄어든다. 이 20배 차이는 파일 포맷의 구조적 차이에서 비롯된다.

**Parquet**는 열 기반(Columnar) 파일 포맷으로, Apache에서 개발한 오픈 포맷이다. **CSV**는 행 기반(Row-oriented) 텍스트 포맷이다.

**1. 열 기반 저장 (Columnar Storage)**
- CSV는 행 단위로 저장하여 `SELECT AVG(price) FROM orders` 쿼리 시 모든 열을 읽어야 한다.
- Parquet는 열 단위로 저장하여 price 열만 읽으면 된다. 100개 컬럼 중 3개만 필요하면 I/O가 97% 감소한다.

**2. 효율적 압축**
- 같은 열의 데이터는 유사한 값이 많아 압축 효율이 높다. 예: city 열에 "서울"이 100만 번 반복되면 사전 인코딩(Dictionary Encoding)으로 극도로 압축된다.
- CSV 대비 저장 공간 약 75% 절감

**3. 스키마 내장**
- 파일 자체에 컬럼명, 데이터 타입 정보가 포함되어 있다.
- CSV는 별도 스키마 정의가 필요하다.

**4. 비용 절감 (Athena/BigQuery)**
- Athena, BigQuery는 스캔한 데이터 양에 비례하여 과금된다.
- Parquet는 필요한 열만 스캔하므로 비용이 크게 절감된다.

</details>

---

## Q5. Apache Kafka에서 Topic, Partition, Consumer Group의 관계를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### Kafka란?

**Apache Kafka**는 LinkedIn이 2011년에 오픈소스로 공개한 분산 메시지 브로커다. 이벤트 생산자(Producer)가 보낸 메시지를 임시 저장하고, 소비자(Consumer)가 자신의 속도에 맞춰 가져갈 수 있게 중개한다.

```
Topic (orders): 메시지의 논리적 분류 (주제)
  ├── Partition 0: [msg1][msg4][msg7]...
  ├── Partition 1: [msg2][msg5][msg8]...
  └── Partition 2: [msg3][msg6][msg9]...
```

- **Topic:** 메시지의 카테고리(주제)를 나타내는 논리적 채널이다. 하나의 Topic은 여러 Partition으로 구성된다.
- **Partition:** Topic을 물리적으로 분할한 단위. 파티션 내 메시지는 순서가 보장된다. 파티션 수 = 최대 병렬 소비자 수.
- **Consumer Group:** 같은 그룹의 소비자들은 파티션을 나누어 처리한다. 다른 그룹은 같은 메시지를 독립적으로 소비한다.

```
Consumer Group A (주문 처리):
  Consumer 1 ← Partition 0
  Consumer 2 ← Partition 1, 2

Consumer Group B (분석 적재):  ← 같은 메시지를 독립 소비
  Consumer 3 ← Partition 0, 1, 2
```

파티션이 3개이면 Consumer Group 내 최대 3개의 Consumer만 병렬로 동작할 수 있다. 4번째 Consumer를 추가해도 유휴 상태가 된다.

</details>

---

## Q6. 스타 스키마(Star Schema)의 구성 요소를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 스타 스키마를 사용하는가

데이터 웨어하우스(DW)에서는 운영 DB와 달리 대량 집계 쿼리가 주를 이룬다. OLTP의 정규화(3NF) 구조는 조인이 5~10개 테이블에 걸쳐 발생하여 분석 쿼리 성능이 저하된다. **스타 스키마(Star Schema)** 는 의도적으로 비정규화하여 조인 횟수를 최소화하는 DW의 가장 일반적인 모델링 기법이다.

**1. 팩트 테이블 (Fact Table)**
- 비즈니스 측정값(매출, 수량, 금액)을 저장하는 중심 테이블
- 숫자형 데이터가 대부분이며, 차원 테이블의 FK(Foreign Key, 외래 키)를 포함
- 예: `fact_sales` (sale_id, date_id, product_id, store_id, quantity, amount)

**2. 차원 테이블 (Dimension Table)**
- 팩트 테이블의 컨텍스트를 설명하는 테이블
- 텍스트/분류 데이터가 대부분
- 예: `dim_product` (product_id, name, category, brand)
- 예: `dim_date` (date_id, year, month, quarter, day_of_week)

**이름의 유래:** 중심의 팩트 테이블을 여러 차원 테이블이 둘러싸는 형태가 별(Star) 모양과 유사하다.

**장점:** 조인이 단순하여(팩트 ↔ 차원 1단계 조인) 쿼리 작성과 성능 최적화가 쉽다.

</details>

---

## Q7. MapReduce의 동작 원리를 단어 빈도 계산 예시로 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### MapReduce란?

**MapReduce**는 Google이 2004년 논문으로 발표한 대용량 데이터 병렬 처리 프로그래밍 모델이다. 핵심 아이디어는 "데이터를 여러 노드로 분산하여 각각 처리(Map)한 후 결과를 합치는(Reduce) 것"이다.

입력 데이터: `"hello world hello cloud world hello"`

**1. Map 단계:** 각 단어를 (키, 값) 쌍으로 변환

```
"hello" → (hello, 1)
"world" → (world, 1)
"hello" → (hello, 1)
"cloud" → (cloud, 1)
"world" → (world, 1)
"hello" → (hello, 1)
```

**2. Shuffle & Sort 단계:** 같은 키끼리 그룹화하여 같은 Reducer로 전송

```
hello → [1, 1, 1]
world → [1, 1]
cloud → [1]
```

**3. Reduce 단계:** 각 그룹의 값을 집계

```
hello → 3
world → 2
cloud → 1
```

MapReduce는 이 과정을 여러 노드에서 병렬로 실행하여 대용량 데이터를 처리한다.

### MapReduce vs Spark

현재는 MapReduce 대신 **Apache Spark**가 표준이다. MapReduce는 매 단계의 중간 결과를 디스크(HDFS)에 저장하지만, Spark는 메모리(RAM)에 유지한다. 메모리 대역폭이 디스크 대비 100~500배 빠르기 때문에, Spark는 단순 ETL에서 약 10배, 반복 연산(ML 학습)에서 약 100배 빠른 성능을 보인다(출처: [spark.apache.org](https://spark.apache.org/)).

</details>

---

## 참고문헌

- [Apache Kafka 공식 문서 - 소개](https://kafka.apache.org/intro)
- [Apache Spark 공식 문서 - 개요](https://spark.apache.org/docs/latest/)
- [Amazon Redshift 소개](https://docs.aws.amazon.com/redshift/latest/dg/welcome.html)
- [Google BigQuery 소개](https://cloud.google.com/bigquery/docs/introduction)
- [Apache Parquet 포맷 명세](https://parquet.apache.org/docs/)
