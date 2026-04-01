# 데이터 엔지니어링 중급 문제

> 데이터 파이프라인 설계, 스트리밍 처리, DW 최적화에 대한 중급 문제입니다.

---

## Q1. Kafka와 Kinesis 중 어떤 상황에서 어떤 서비스를 선택해야 하는지 비교 분석하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 두 서비스가 공존하는가

둘 다 실시간 스트리밍 데이터를 처리하는 메시지 브로커(생산자와 소비자 사이에서 메시지를 중개하는 시스템)이지만, 설계 철학이 다르다. Kafka는 오픈소스 생태계와 높은 처리량을 중시하고, Kinesis는 AWS 네이티브 통합과 운영 편의성을 중시한다.

### Kafka (Amazon MSK) 선택 시나리오

- 이미 Kafka 생태계(Connect, Streams)를 활용 중인 경우
- 장기 데이터 보관이 필요한 경우 (무제한 보관 가능)
- 높은 처리량이 필요한 경우 (파티션당 수십 MB/s)
- 멀티 클라우드 또는 하이브리드 환경
- 이벤트 소싱(Event Sourcing), CQRS 패턴 구현 시

### Kinesis 선택 시나리오

- AWS 네이티브 서비스와의 통합이 우선인 경우 (Lambda, Firehose)
- 운영 부담을 최소화하고 싶은 경우 (완전 관리형)
- 소~중규모 스트리밍 (수백 MB/s 이하)
- 빠른 구축이 필요한 경우

### 비교 요약

| 기준 | Kafka (MSK) | Kinesis |
|------|------------|---------|
| 처리량 | 파티션당 수십 MB/s (매우 높음) | 샤드당 1MB/s 쓰기 제한 |
| 운영 부담 | 중간 (MSK) ~ 높음 (자체 관리) | 매우 낮음 (완전 관리형) |
| 생태계 | 풍부 (Connect, Streams, Schema Registry) | AWS 서비스 중심 (Firehose, Lambda) |
| 비용 모델 | 인스턴스 기반 (고정) | PUT 횟수 기반 (종량) |
| 벤더 종속 | 낮음 (오픈소스) | 높음 (AWS 전용) |
| End-to-End 지연 | < 10ms | ~200ms |

> 처리량 수치 근거: Kafka 파티션당 수십 MB/s는 Confluent 벤치마크 기준, Kinesis 샤드당 1MB/s는 AWS 공식 제한(출처: [AWS Kinesis 제한](https://docs.aws.amazon.com/streams/latest/dev/service-sizes-and-limits.html)).

**이벤트 소싱(Event Sourcing)** 이란 시스템의 상태 변경을 이벤트의 시퀀스로 저장하는 패턴이다. **CQRS(Command Query Responsibility Segregation)** 는 데이터의 쓰기(Command)와 읽기(Query)를 별도 모델로 분리하는 패턴이다.

</details>

---

## Q2. 데이터 파이프라인에서 "정확히 한 번(Exactly-Once)" 처리가 어려운 이유와 실무적 해결 방안을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 Exactly-Once가 근본적으로 어려운가

분산 시스템에서 메시지 전송과 처리 확인(ACK)은 별개의 네트워크 호출이다. 이 두 단계를 원자적(all-or-nothing)으로 수행할 수 없기 때문에 문제가 발생한다.

```
Producer → Broker → Consumer → 처리 → ACK

문제 시나리오:
1. Consumer가 메시지를 처리 완료
2. ACK를 보내기 직전 Consumer 프로세스 장애 발생
3. Broker는 ACK를 받지 못해 메시지를 재전송
4. → 동일 메시지가 두 번 처리됨 (중복)
```

네트워크 분할, 프로세스 장애 등이 언제든 발생할 수 있어 "처리"와 "확인"을 원자적으로 수행하는 것이 근본적으로 어렵다.

### 실무적 해결 방안

**방법 1: 멱등성 (Idempotency) + At-Least-Once** -- 가장 현실적인 접근

**멱등성(Idempotency)** 이란 동일한 연산을 여러 번 수행해도 결과가 한 번 수행한 것과 동일한 성질이다.

```sql
-- 멱등하지 않은 INSERT: 3번 실행하면 3개 행 생성
INSERT INTO orders (id, amount) VALUES (123, 50000);

-- 멱등한 UPSERT: 3번 실행해도 1개 행만 존재
INSERT INTO orders (id, amount) VALUES (123, 50000)
ON CONFLICT (id) DO NOTHING;
```

각 메시지에 고유 ID(event_id)를 부여하고, 처리 시 "이미 처리한 ID인가?" 확인한다. 중복 수신되어도 결과가 동일하도록 설계한다.

**방법 2: Kafka Transactions**
- Producer/Consumer 트랜잭션으로 원자적 처리
- Kafka 내부적으로는 Exactly-Once 보장
- 외부 시스템(DB) 연동 시에는 멱등성 추가 필요

**방법 3: Flink Checkpoint + Two-Phase Commit**
- Flink의 Checkpoint 메커니즘으로 상태 복구
- 외부 Sink에 Two-Phase Commit(준비→커밋 2단계 트랜잭션) 적용

**실무 원칙:** "시스템 전체를 Exactly-Once로 설계하되, 각 컴포넌트는 At-Least-Once + 멱등성으로 구현한다."

</details>

---

## Q3. 데이터 레이크가 "데이터 늪(Data Swamp)"으로 전락하는 원인과 방지 방안을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 데이터 늪이란

**데이터 늪(Data Swamp)** 이란 거버넌스(관리 체계)가 없어서 어떤 데이터가 있는지, 신뢰할 수 있는지, 누가 관리하는지 아무도 모르는 상태의 데이터 레이크를 말한다.

### 데이터 늪의 증상

- 어떤 데이터가 있는지 아무도 모름
- 데이터의 의미와 신뢰도를 알 수 없음
- 중복 데이터가 여러 경로로 저장됨
- 접근 권한이 관리되지 않음
- 오래된 데이터가 정리되지 않고 누적

### 원인과 방지 방안

| 원인 | 방지 방안 |
|------|----------|
| 메타데이터 부재 | **데이터 카탈로그** 의무화 (Glue Catalog, DataHub). 카탈로그란 데이터의 위치, 스키마, 소유자, 설명을 중앙에서 관리하는 레지스트리다 |
| 스키마 미관리 | **Schema Registry** 도입, 스키마 진화 규칙 수립 |
| 품질 미검증 | **데이터 품질 검증** 자동화 (Great Expectations). 파이프라인에 품질 게이트를 넣어 검증 실패 시 적재를 차단한다 |
| 소유자 불명 | **데이터 소유자(Owner)** 의무 지정 |
| 접근 제어 부재 | **Lake Formation**으로 세밀한 접근 제어 |
| 무분별한 적재 | **계층 구조(Zone)** 적용: Raw → Cleansed → Curated |
| 보관 정책 없음 | **Lifecycle 정책**: 오래된 데이터 아카이브/삭제 |

### 최소 거버넌스 체크리스트

```
[ ] 모든 데이터셋에 소유자(owner) 태그 필수
[ ] 데이터 카탈로그에 등록된 데이터만 사용 허용
[ ] 파이프라인마다 품질 검증 단계 포함
[ ] S3 Lifecycle 정책 적용 (90일 → IA, 365일 → Glacier)
[ ] 분기 1회 미사용 데이터 정리
```

</details>

---

## Q4. Redshift에서 분산 키(DISTKEY)와 정렬 키(SORTKEY)의 역할과 설정 기준을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 분산 키와 정렬 키가 필요한가

Redshift는 **MPP(Massively Parallel Processing)** 아키텍처로, 데이터를 여러 노드에 분산 저장하고 병렬 처리한다. 분산 키와 정렬 키는 "어떤 데이터를 어떤 노드에 배치할 것인가"와 "노드 내에서 어떤 순서로 저장할 것인가"를 결정하여 불필요한 데이터 이동과 스캔을 최소화한다.

### 분산 키 (DISTKEY)

노드 간 데이터 분산 방식을 결정한다. 조인 시 데이터 재분배(**Shuffle**: 조인 키가 다른 노드에 있으면 네트워크를 통해 데이터를 재배치하는 과정)를 최소화하는 것이 목적이다.

| 분산 방식 | 설명 | 적합 사례 |
|----------|------|----------|
| **KEY** | 특정 컬럼 해시값으로 분산 | 자주 조인하는 컬럼 (FK) |
| **EVEN** | 라운드 로빈 균등 분산 | 조인이 없는 테이블 |
| **ALL** | 모든 노드에 전체 복사 | 작은 차원 테이블 (< 수 MB) |

**설정 기준:** 가장 빈번한 JOIN의 조인 키를 DISTKEY로 설정한다. 팩트 테이블과 차원 테이블에 같은 DISTKEY를 설정하면 같은 노드에서 조인이 처리되어 Shuffle이 발생하지 않는다.

### 정렬 키 (SORTKEY)

디스크에 데이터를 저장하는 순서를 결정한다. WHERE 절의 범위 조건에서 불필요한 블록을 건너뛰는(**Zone Map**: 각 디스크 블록의 최소/최대값을 기록한 메타데이터) 것이 목적이다.

| 정렬 방식 | 설명 | 적합 사례 |
|----------|------|----------|
| **COMPOUND** | 지정 순서대로 정렬 | 첫 번째 키로 자주 필터링 |
| **INTERLEAVED** | 모든 키에 동등한 가중치 | 여러 컬럼으로 동등하게 필터링 |

**설정 기준:** `WHERE date BETWEEN ...` 같은 범위 검색에 자주 사용되는 컬럼을 SORTKEY로 설정한다. 시계열 데이터의 경우 타임스탬프가 대표적이다.

```sql
-- 예시: 주문 팩트 테이블
CREATE TABLE fact_orders (
  order_id     BIGINT,
  customer_id  INT,
  product_id   INT,
  order_date   DATE,
  amount       DECIMAL(10,2)
)
DISTKEY(customer_id)       -- customer 테이블과 조인 최적화
COMPOUND SORTKEY(order_date, product_id);  -- 날짜 범위 필터 최적화
```

</details>

---

## Q5. 스트리밍 처리에서 윈도잉(Windowing)의 세 가지 유형과 각각의 사용 사례를 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 윈도잉이 필요한가

배치 처리에서는 "어제의 데이터"처럼 데이터의 범위가 명확하다. 그러나 스트리밍 데이터는 끝 없이 계속 흘러온다. "평균 주문 금액"을 계산하려면 "어디서부터 어디까지의 평균인가?"라는 경계가 필요하다. **윈도잉(Windowing)** 은 무한한 스트림 데이터를 유한한 시간 구간으로 나누어 집계를 가능하게 하는 기법이다.

### 1. Tumbling Window (고정 윈도우)

```
|----W1----|----W2----|----W3----|
0         5         10        15 (분)
```

- 고정 크기, **겹침 없음**
- 각 이벤트는 정확히 하나의 윈도우에 속함
- 동작: 정확히 5분마다 윈도우를 닫고 집계 결과를 출력
- **사용 사례:** 매 5분 주문 건수 집계, 분당 에러 횟수 카운트

### 2. Sliding Window (슬라이딩 윈도우)

```
|------W1------|
   |------W2------|
      |------W3------|
0    2    4    6    8   10 (분)
크기=6분, 슬라이드=2분
```

- 고정 크기, **겹침 있음** (슬라이드 간격만큼)
- 하나의 이벤트가 여러 윈도우에 속할 수 있음
- 동작: 2분마다 새 윈도우를 시작하되, 각 윈도우는 6분치 데이터를 포함
- **사용 사례:** 최근 10분 이동 평균, 최근 1시간 트렌드 분석

### 3. Session Window (세션 윈도우)

```
|--S1--|   |S2|   |----S3----|
활동  갭   활동 갭  활동
```

- **크기가 가변적** (갭 기준으로 분리)
- 일정 시간 비활동(갭, Gap) 후 새 세션 시작
- 동작: 이벤트가 지정된 시간(예: 30분) 동안 도착하지 않으면 세션을 종료
- **사용 사례:** 사용자 세션 분석, 방문당 페이지뷰 계산

### 비교 요약

| 유형 | 크기 | 겹침 | 트리거 | 사용 사례 |
|------|------|------|--------|----------|
| Tumbling | 고정 | 없음 | 시간 경과 | 주기적 집계 |
| Sliding | 고정 | 있음 | 슬라이드 간격 | 이동 평균 |
| Session | 가변 | 없음 | 비활동 갭 | 사용자 행동 |

</details>

---

## Q6. Apache Airflow의 DAG(Directed Acyclic Graph) 개념과 데이터 파이프라인 오케스트레이션에서의 역할을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 Airflow가 필요한가

데이터 파이프라인은 단순한 스크립트 실행이 아니라, 여러 작업 간의 의존성 관리, 실패 처리, 스케줄링, 모니터링이 필요하다. cron은 "매일 2시에 실행"은 가능하지만, "A 작업이 성공한 후에만 B를 실행하고, 실패 시 3회 재시도 후 Slack 알림"은 불가능하다.

### DAG란?

**DAG(Directed Acyclic Graph, 방향 비순환 그래프)** 는 작업(Task) 간의 의존 관계와 실행 순서를 정의한 것이다. "방향(Directed)"이란 실행 순서가 있다는 뜻이고, "비순환(Acyclic)"이란 A→B→C→A 같은 순환 의존이 허용되지 않는다는 뜻이다.

```
DAG 예시: daily_sales_etl
  [extract_orders] → [extract_products] → [join_data] → [load_to_redshift]
                                             ↑
  [extract_customers] ───────────────────────┘

  extract_orders, extract_products, extract_customers는 병렬 실행 가능
  join_data는 세 작업 모두 완료 후 실행
  load_to_redshift는 join_data 완료 후 실행
```

### Airflow의 핵심 역할

| 역할 | 설명 |
|------|------|
| **스케줄링** | cron 표현식으로 정기 실행 (매일 2시, 매주 월요일 등) |
| **의존성 관리** | 작업 간 실행 순서와 조건 정의 |
| **재시도/알림** | 실패 시 자동 재시도, Slack/이메일 알림 |
| **백필(Backfill)** | 과거 날짜에 대한 일괄 재처리. execution_date 기반으로 "2024년 1월~3월 데이터 재처리" 같은 작업을 자동으로 수행 |
| **모니터링** | 웹 UI에서 실행 상태, 로그, 이력 확인 |

### 핵심 구성 요소

| 구성 요소 | 역할 |
|----------|------|
| **DAG** | 파이프라인 전체 워크플로우 정의 |
| **Task** | DAG 내 개별 작업 단위 |
| **Operator** | Task의 실행 방식 (BashOperator, PythonOperator, GlueJobOperator 등) |
| **Scheduler** | DAG 스케줄에 따라 Task 실행을 트리거 |
| **Worker** | 실제 Task를 실행하는 프로세스 |

**AWS 관리형:** Amazon MWAA(Managed Workflows for Apache Airflow)로 운영 부담 없이 Airflow를 사용할 수 있다.

</details>

---

## 참고문헌

- [Apache Kafka vs Amazon Kinesis 비교 (AWS 블로그)](https://docs.aws.amazon.com/msk/latest/developerguide/what-is-msk.html)
- [Apache Airflow 공식 문서 - DAG 개념](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html)
- [Amazon Redshift DISTKEY/SORTKEY 설계 가이드](https://docs.aws.amazon.com/redshift/latest/dg/c_best-practices-sort-key.html)
- [AWS Lake Formation 데이터 거버넌스](https://docs.aws.amazon.com/lake-formation/latest/dg/what-is-lake-formation.html)
