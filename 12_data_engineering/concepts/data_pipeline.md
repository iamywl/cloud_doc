# 데이터 파이프라인 설계

## 등장 배경

초기 데이터 처리 환경에서는 DBA가 SQL 스크립트를 cron으로 실행하여 운영 DB의 데이터를 분석용 DB로 복사했다. 이 방식에는 심각한 문제가 있었다.

- **작업 간 의존성 관리 불가**: A 테이블 적재가 실패해도 B 테이블 집계가 실행되어 잘못된 결과가 생성되었다
- **실패 시 수동 복구**: 어떤 단계에서 실패했는지 파악하고 수동으로 재실행해야 했다
- **스케줄 충돌**: 여러 cron 작업이 동시에 실행되면서 DB 부하가 급증하는 문제가 반복되었다
- **재현 불가**: 동일한 입력에 대해 항상 같은 결과를 보장하지 못했다

이러한 문제를 해결하기 위해 **데이터 파이프라인(Data Pipeline)** 개념이 등장했다. 데이터 파이프라인이란 데이터를 소스에서 추출하여 변환하고 목적지에 적재하는 일련의 자동화된 워크플로우를 의미한다. 작업 간 의존성, 실패 처리, 재실행, 모니터링을 체계적으로 관리할 수 있다.

---

## 1. ETL vs ELT: 왜 변환 위치가 달라졌는가

### 왜 (Why): 클라우드 DW의 컴퓨팅 파워 변화

온프레미스 시대에는 데이터 웨어하우스(DW)의 컴퓨팅 자원이 제한적이었다. DW는 저장과 쿼리에 특화되어 있었고, 복잡한 변환 로직을 DW 내부에서 실행하면 분석 쿼리 성능이 저하되었다. 그래서 **별도의 변환 서버**에서 데이터를 가공한 후 DW에 적재하는 ETL 방식이 표준이었다.

그러나 BigQuery, Redshift, Snowflake 같은 클라우드 DW는 **컴퓨팅과 스토리지가 분리**되어 있다. 변환 작업을 위해 컴퓨팅 자원을 별도로 스케일 아웃할 수 있으므로, 원본 데이터를 먼저 적재하고 DW 내부에서 SQL로 변환하는 ELT 방식이 가능해졌다.

### 어떻게 (How): 데이터 흐름의 차이

```
ETL (Extract → Transform → Load)
  [소스] ──추출──→ [변환 서버] ──변환──→ [적재] ──→ [DW]
  전통적 방식, 변환 후 적재

ELT (Extract → Load → Transform)
  [소스] ──추출──→ [적재] ──→ [DW] ──변환──→ [결과 테이블]
  클라우드 시대, 적재 후 DW에서 변환
```

- **ETL(Extract-Transform-Load)**: 소스에서 데이터를 추출한 후, 별도 서버(예: Spark 클러스터)에서 변환을 수행하고, 변환된 결과만 DW에 적재하는 방식이다.
- **ELT(Extract-Load-Transform)**: 소스에서 추출한 원본 데이터를 DW에 먼저 적재한 후, DW의 SQL 엔진을 사용해 변환하는 방식이다.

### 무엇 (What): 구체적 비교

| 구분 | ETL | ELT |
|------|-----|-----|
| 변환 위치 | 중간 서버 (Spark, Glue) | 대상 DW 내부 (SQL) |
| 적합 환경 | 온프레미스, 복잡한 변환 | 클라우드 DW (Redshift, BigQuery) |
| 확장성 | 변환 서버 확장 필요 | DW의 컴퓨팅 파워 활용 |
| 데이터 보관 | 변환된 데이터만 저장 | 원본 데이터도 보관 (데이터 레이크) |
| 비용 | 별도 컴퓨팅 비용 | DW 쿼리 비용 |

---

## 2. 데이터 파이프라인 아키텍처 패턴

### 왜 두 가지 패턴이 필요한가

데이터의 **허용 지연 시간(latency tolerance)** 에 따라 파이프라인 패턴이 달라진다. "어제의 매출 리포트"는 1시간 지연이 허용되지만, "실시간 이상 거래 탐지"는 수 초 이내에 처리해야 한다. 이 요구사항 차이가 배치 파이프라인과 실시간 파이프라인을 구분짓는다.

### 배치 파이프라인

배치 파이프라인(Batch Pipeline)은 일정 주기(시간/일/주)마다 축적된 데이터를 한꺼번에 처리하는 방식이다. 스케줄러가 정해진 시간에 작업을 트리거한다.

```
[데이터 소스]                [처리]              [저장/분석]
┌──────────┐            ┌──────────┐        ┌──────────┐
│ RDS      │──추출──→   │ AWS Glue │──변환→ │ Redshift │
│ S3 파일  │            │ (Spark)  │        │ S3 (결과)│
│ API 응답 │            │          │        │ Athena   │
└──────────┘            └──────────┘        └──────────┘
      ↑                      ↑
  스케줄러: Airflow / Step Functions / EventBridge
```

### 실시간 파이프라인

실시간 파이프라인(Streaming Pipeline)은 이벤트가 발생하는 즉시 처리하는 방식이다. 메시지 브로커(Kafka, Kinesis 등)가 소스와 처리기 사이에서 이벤트를 버퍼링하고 전달한다.

```
[데이터 소스]            [스트리밍]           [처리/저장]
┌──────────┐        ┌──────────┐        ┌──────────┐
│ 앱 이벤트 │──────→│ Kinesis  │──────→│ Lambda   │
│ IoT 센서  │       │ / Kafka  │       │ Flink    │
│ CDC 로그  │       │          │       │ → DynamoDB│
└──────────┘        └──────────┘        └──────────┘
```

CDC(Change Data Capture)란 데이터베이스의 INSERT, UPDATE, DELETE 같은 변경 사항을 실시간으로 감지하여 다른 시스템에 전파하는 기술이다.

---

## 3. 오케스트레이션 도구: 왜 필요하고 어떻게 동작하는가

### 왜 (Why): cron의 한계

단순한 cron 스케줄링은 "매일 2시에 스크립트를 실행한다" 수준의 기능만 제공한다. 그러나 실제 파이프라인에서는 다음이 필요하다.

- 작업 A가 성공한 후에만 작업 B를 실행 (의존성 관리)
- 작업 C가 실패하면 3회 재시도 후 알림 발송 (에러 처리)
- 2024년 1월~3월 데이터를 소급 재처리 (백필)
- 현재 어떤 작업이 실행 중이고 어디서 실패했는지 확인 (모니터링)

**오케스트레이션 도구(Orchestration Tool)** 는 이러한 작업 간 의존성, 스케줄링, 에러 처리, 모니터링을 통합 관리하는 소프트웨어다.

### 어떻게 (How): DAG 기반 실행

대부분의 오케스트레이션 도구는 **DAG(Directed Acyclic Graph, 방향 비순환 그래프)** 로 워크플로우를 정의한다. DAG는 작업(Task) 간의 실행 순서와 의존 관계를 그래프로 표현한 것이며, "비순환"이란 A→B→C→A 같은 순환 의존이 허용되지 않는다는 의미다.

### Apache Airflow

```python
# Airflow DAG 예시
from airflow import DAG
from airflow.providers.amazon.aws.operators.glue import GlueJobOperator

with DAG('daily_etl', schedule='0 2 * * *') as dag:
    extract = GlueJobOperator(
        task_id='extract_data',
        job_name='extract-from-rds',
    )
    transform = GlueJobOperator(
        task_id='transform_data',
        job_name='transform-sales',
    )
    load = GlueJobOperator(
        task_id='load_to_redshift',
        job_name='load-redshift',
    )
    extract >> transform >> load
```

### AWS Step Functions

```json
{
  "StartAt": "ExtractData",
  "States": {
    "ExtractData": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:...:extract",
      "Next": "TransformData"
    },
    "TransformData": {
      "Type": "Task",
      "Resource": "arn:aws:glue:...",
      "Next": "LoadData"
    },
    "LoadData": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:...:load",
      "End": true
    }
  }
}
```

### 도구 비교

| 도구 | 유형 | 장점 | 단점 |
|------|------|------|------|
| **Airflow** | 오픈소스 (MWAA) | 풍부한 Operator, 커뮤니티 | 운영 복잡도 |
| **Step Functions** | AWS 관리형 | 서버리스, AWS 통합 | AWS 종속 |
| **Prefect** | 오픈소스/SaaS | 현대적 API, 동적 DAG | 생태계 작음 |
| **Dagster** | 오픈소스 | 데이터 자산 중심, 테스트 용이 | 학습 곡선 |

---

## 4. 배치 vs 실시간: 선택 기준

| 구분 | 배치 처리 | 실시간(스트리밍) |
|------|----------|----------------|
| 지연시간 | 분~시간 | 밀리초~초 |
| 데이터 크기 | 대량 일괄 처리 | 건별 또는 마이크로배치 |
| 복잡도 | 낮음 | 높음 (순서, 중복, 지연 처리) |
| 비용 | 효율적 (리소스 공유) | 상시 가동 비용 |
| 적합 사례 | 일/주/월 리포트, DW 적재 | 실시간 대시보드, 이상 탐지 |

**선택 기준**: "데이터가 1시간 늦게 처리되어도 비즈니스에 영향이 없는가?" 그렇다면 배치가 비용 효율적이다. 실시간이 반드시 필요한 경우에만 스트리밍을 도입한다.

### Lambda Architecture (배치 + 실시간 결합)

**Lambda Architecture**란 동일한 데이터를 배치 레이어와 스피드 레이어에서 각각 처리하여 결과를 병합하는 아키텍처 패턴이다. 배치 레이어는 전체 데이터를 주기적으로 재처리하여 정확성을 보장하고, 스피드 레이어는 최신 데이터를 즉시 처리하여 지연을 줄인다.

```
                    ┌─ Batch Layer (Spark) ──→ [Batch View]──┐
[데이터 소스] ──→   │                                        ├→ [서빙 Layer]
                    └─ Speed Layer (Flink) ──→ [RT View] ───┘
```

---

## 5. 데이터 품질 관리

### 왜 (Why): 잘못된 데이터가 의사결정을 오염시킨다

"매출이 전월 대비 30% 하락했다"는 리포트가 경영진에게 전달되었는데, 실제 원인이 파이프라인 장애로 일부 데이터가 누락된 것이라면 잘못된 의사결정으로 이어진다. 데이터 품질 검증은 이러한 문제를 파이프라인 단계에서 사전에 차단한다.

### 어떻게 (How): 검증 차원과 자동화

| 차원 | 설명 | 검증 방법 |
|------|------|----------|
| **완전성** | 누락 데이터 없는가 | NULL 비율 체크, 행 수 비교 |
| **정확성** | 값이 올바른가 | 범위 검증, 참조 무결성 |
| **일관성** | 시스템 간 데이터 일치 | 소스-타겟 행 수/합계 비교 |
| **적시성** | 제시간에 도착하는가 | SLA 모니터링, 지연 알림 |
| **유일성** | 중복이 없는가 | 키 기준 중복 행 검출 |

```python
# Great Expectations 예시
import great_expectations as gx
validator = context.get_validator(...)
validator.expect_column_values_to_not_be_null("order_id")
validator.expect_column_values_to_be_between("price", 0, 1000000)
validator.expect_table_row_count_to_be_between(10000, 500000)
```

**Great Expectations**는 데이터 품질 검증을 코드로 정의하고 자동 실행하는 오픈소스 프레임워크다. 파이프라인의 Transform과 Load 사이에 "품질 게이트"로 배치하여, 검증 실패 시 적재를 차단한다.

---

## 6. 멱등성(Idempotency): 파이프라인 안정성의 핵심

**멱등성(Idempotency)** 이란 동일한 연산을 여러 번 수행해도 결과가 한 번 수행한 것과 동일한 성질을 말한다.

### 왜 중요한가

파이프라인은 다양한 이유로 재실행된다: 네트워크 오류로 실패한 작업 재시도, 데이터 오류 발견 후 과거 날짜 재처리(백필), 스케줄러 오작동으로 인한 중복 실행 등. 멱등성이 보장되지 않으면 재실행할 때마다 데이터가 중복 적재되거나 집계값이 달라진다.

### 구체적 예시

```sql
-- 멱등하지 않은 방식: 실행할 때마다 행이 추가됨
INSERT INTO daily_sales (date, amount)
SELECT '2026-04-01', SUM(amount) FROM orders WHERE order_date = '2026-04-01';

-- 멱등한 방식: 여러 번 실행해도 결과가 동일
DELETE FROM daily_sales WHERE date = '2026-04-01';
INSERT INTO daily_sales (date, amount)
SELECT '2026-04-01', SUM(amount) FROM orders WHERE order_date = '2026-04-01';

-- 또는 UPSERT 활용
INSERT INTO daily_sales (date, amount)
SELECT '2026-04-01', SUM(amount) FROM orders WHERE order_date = '2026-04-01'
ON CONFLICT (date) DO UPDATE SET amount = EXCLUDED.amount;
```

첫 번째 방식은 2번 실행하면 같은 날짜의 행이 2개 생긴다. 두 번째 방식은 먼저 해당 날짜의 기존 데이터를 삭제한 후 삽입하므로, 몇 번을 실행해도 결과가 동일하다.

---

## 7. 클라우드별 파이프라인 서비스 매핑

| 역할 | AWS | GCP | Azure |
|------|-----|-----|-------|
| ETL/ELT 엔진 | AWS Glue (Spark) | Dataflow (Beam) | Data Factory |
| 오케스트레이션 | MWAA (Airflow), Step Functions | Cloud Composer (Airflow) | Data Factory Pipelines |
| 서버리스 쿼리 | Athena | BigQuery | Synapse Serverless |
| 데이터 카탈로그 | Glue Data Catalog | Data Catalog | Purview |

### 실무 팁

- Airflow DAG는 **execution_date** 기반으로 동작하므로, 백필(과거 날짜 재처리) 시 날짜 파라미터를 하드코딩하지 않고 `{{ ds }}` 템플릿을 사용한다.
- Great Expectations 품질 검증은 파이프라인의 Transform과 Load 사이에 게이트로 배치하여, 품질 미달 시 적재를 차단한다.
- 파이프라인의 모든 단계는 멱등성을 보장하도록 설계한다. DELETE + INSERT 패턴 또는 파티션 덮어쓰기(overwrite) 방식을 사용하면 재실행과 백필이 안전해진다.

---

## 참고문헌

- [Apache Airflow 공식 문서](https://airflow.apache.org/docs/apache-airflow/stable/index.html)
- [AWS Glue 개발자 가이드](https://docs.aws.amazon.com/glue/latest/dg/what-is-glue.html)
- [Google Cloud Dataflow 문서](https://cloud.google.com/dataflow/docs/overview)
- [Great Expectations 문서](https://docs.greatexpectations.io/docs/)
