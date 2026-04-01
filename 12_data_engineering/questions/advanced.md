# 데이터 엔지니어링 고급 문제

> 대규모 데이터 아키텍처 설계 및 고급 데이터 엔지니어링에 대한 문제입니다.

---

## Q1. 일 10억 건의 이벤트를 처리하는 실시간 분석 파이프라인을 설계하시오. 수집부터 시각화까지 전체 아키텍처를 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 이 규모가 도전적인가

일 10억 건은 단순해 보이지만, 피크 시간(평균의 5배)까지 고려하면 초당 약 58,000건을 안정적으로 처리해야 한다. 이벤트 평균 크기가 1KB이면 일 약 1TB의 데이터가 유입되며, 이를 실시간 집계, 이상 탐지, 장기 아카이브라는 세 가지 용도로 동시에 처리해야 한다.

### 요구사항 분석

```
일 10억 건 = 초당 약 11,574건 (평균)
피크 시간: 평균의 5배 = 초당 약 58,000건
이벤트 평균 크기: 1KB → 일 약 1TB
```

### 아키텍처

```
[수집]               [스트리밍]           [처리]              [서빙]
App SDK ────────→  MSK (Kafka)  ────→  Flink (KDA)  ────→  OpenSearch
  │                 12 Broker          8 KPU              (실시간 검색)
  │                 24 Partition       │                     │
  │                 │                  ├── 실시간 집계 ──→  Redis
  │                 │                  │   (Tumbling 10s)   (대시보드)
  │                 │                  │                     │
  │                 │                  └── S3 아카이브  ──→  Athena
  └─ Kinesis Agent  └─ 7일 보관            (Parquet)       (Ad-hoc)
     (서버 로그)                                              │
                                                           Redshift
                                                          (DW 적재)
```

### 핵심 설계 포인트

**1. 수집 계층:** SDK에서 클라이언트 사이드 배칭(100건 또는 1초마다 일괄 전송)하여 네트워크 효율화. 실패 시 로컬 버퍼에 저장 후 재전송하여 이벤트 유실을 방지한다.

**2. Kafka 용량 산정:**
- 파티션: 24개 (피크 처리량 58,000건/s x 1KB = 약 58MB/s, 파티션당 ~10MB/s 기준)
- 브로커: 12대 (Replication Factor 3 고려, 24 파티션 x 3 복제 = 72 파티션 리더+팔로워를 12대에 분산)
- 디스크: 7일 보관 x 1TB/일 = 7TB x 3(복제) = 21TB

**3. Flink 처리:**
- 실시간 집계: 10초 **Tumbling Window**(고정 크기 겹치지 않는 윈도우)로 카운트/합계 계산
- **CEP(Complex Event Processing)**: 여러 이벤트의 시간적/논리적 패턴을 감지하여 이상 패턴 탐지 (부정 결제, 봇 트래픽)
- S3 Sink: Parquet 포맷, 시간별 파티셔닝

**4. 서빙 티어:**
- 실시간 대시보드: Redis (5초 갱신) -- 인메모리 저장소로 밀리초 읽기 응답
- 로그 검색: OpenSearch (30일 Hot, 이후 Cold) -- 역인덱스 기반 전문 검색
- 심층 분석: Athena (S3 Parquet 직접 쿼리) -- 서버리스, 스캔 데이터 양 비례 과금
- 정기 리포트: Redshift (야간 배치 적재)

**5. 비용 최적화:**
- Kafka: Reserved 인스턴스로 브로커 비용 약 30% 절감(출처: [AWS Savings Plans](https://aws.amazon.com/savingsplans/))
- S3: Parquet 압축으로 저장 비용 약 75% 절감 (CSV 대비, 출처: [AWS Athena 성능 튜닝 가이드](https://docs.aws.amazon.com/athena/latest/ug/performance-tuning.html))
- Athena: 파티셔닝 + 컬럼 프루닝으로 쿼리 비용 90% 절감

</details>

---

## Q2. 레거시 데이터 웨어하우스(온프레미스 Oracle)를 클라우드 기반 현대적 데이터 플랫폼으로 마이그레이션하는 전략을 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 클라우드 DW로 전환하는가

온프레미스 Oracle DW는 수억 원의 라이선스 비용, 전용 하드웨어 유지보수, 용량 증설 시 수 주~수 개월의 리드타임이 필요하다. 클라우드 DW는 분 단위 프로비저닝, 사용량 기반 과금, 자동 확장을 제공한다.

### 마이그레이션 로드맵

```
Phase 1: 평가 (4주)
  → 현행 DW 워크로드 분석 (쿼리 패턴, 데이터 양, 사용자)
  → 대상 서비스 선정 (Redshift vs BigQuery vs Snowflake)
  ↓
Phase 2: 병행 운영 (8~12주)
  → Oracle → S3 데이터 레이크 (DMS CDC로 실시간 복제)
  → S3 → Redshift 적재 파이프라인 구축
  → 기존 리포트를 새 DW에서 재현, 결과 비교 검증
  ↓
Phase 3: 전환 (4주)
  → BI 도구를 새 DW로 연결 전환
  → Oracle 읽기 전용 전환 (Fallback 대비)
  ↓
Phase 4: 최적화 (지속)
  → 클라우드 네이티브 기능 활용 (Materialized View, Spectrum)
  → Oracle 해지
```

### 핵심 과제와 해결 방안

| 과제 | 해결 방안 |
|------|----------|
| Oracle 전용 SQL (PL/SQL) | AWS SCT(Schema Conversion Tool)로 자동 변환 + 수동 보정. SCT는 PL/SQL 프로시저를 Redshift SQL로 변환하되, 변환 불가 항목을 리포트로 제공한다 |
| 대용량 초기 데이터 이관 | Snowball(물리 디바이스) 또는 Direct Connect 이용 (수 TB~PB). 네트워크 전송 시 100Mbps 회선으로 100TB 전송에 약 93일 소요되므로, 대용량은 물리 전송이 필수 |
| 실시간 동기화 | **DMS CDC**(Database Migration Service Change Data Capture)로 Oracle 트랜잭션 로그를 실시간 캡처하여 S3에 복제 |
| 기존 ETL 스크립트 전환 | 단계적 Glue/Airflow로 재작성 |
| 성능 검증 | 주요 쿼리 벤치마크 (Oracle vs Redshift 응답시간 비교) |
| 조직 저항 | PoC로 효과 입증, 교육 프로그램 운영 |

### 대상 아키텍처

```
[데이터 소스]        [데이터 레이크]      [DW]          [서빙]
Oracle (CDC) ──→    S3 Raw Zone   ──→  Redshift  ──→  QuickSight
RDS (CDC)    ──→    S3 Cleansed   ──→  (RA3)     ──→  Tableau
SaaS API     ──→    S3 Curated                    ──→  Jupyter
```

**핵심 원칙:** Big Bang 전환이 아닌 **병행 운영 후 점진적 전환**으로 위험을 최소화한다.

</details>

---

## Q3. Lambda Architecture와 Kappa Architecture의 차이를 설명하고, 각각 적합한 사용 사례를 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 두 아키텍처가 등장했는가

실시간과 배치 처리를 결합하는 방법에 대한 두 가지 접근 방식이다. Lambda Architecture는 2012년 Nathan Marz(Storm 개발자)가 제안했고, Kappa Architecture는 2014년 Jay Kreps(Kafka 공동 창시자)가 Lambda의 복잡성을 비판하며 제안했다.

### Lambda Architecture

```
                ┌── Batch Layer (Spark/EMR) ──→ [Batch View]──┐
[데이터 소스] ──┤                                              ├→ [서빙 Layer]
                └── Speed Layer (Flink) ──────→ [RT View]────┘

- Batch Layer: 전체 데이터를 주기적으로 재처리 (정확성)
- Speed Layer: 실시간 데이터를 즉시 처리 (속도)
- 서빙 Layer: 두 결과를 병합하여 제공
```

### Kappa Architecture

```
[데이터 소스] ──→ [Stream Layer (Flink)] ──→ [서빙 Layer]
                        │
                   모든 처리를 스트리밍으로 통합
                   재처리 시: Kafka에서 이벤트 재생(Replay)
```

**이벤트 재생(Replay)** 이란 Kafka에 보관된 과거 이벤트를 처음부터 다시 읽어서 처리하는 것이다. Kafka의 데이터 보관 기간을 충분히 길게 설정하면, 로직 변경 시 과거 데이터를 재처리할 수 있다.

### 비교

| 구분 | Lambda | Kappa |
|------|--------|-------|
| 처리 레이어 | Batch + Speed (2개) | Stream만 (1개) |
| 코드 관리 | 동일 로직을 2곳에 구현 (배치: Spark, 실시간: Flink) | 단일 코드베이스 |
| 복잡도 | 높음 (이중 파이프라인 유지보수) | 낮음 (단일 파이프라인) |
| 재처리 | Batch Layer에서 전체 재처리 | Kafka Replay로 재처리 |
| 정확성 | Batch가 주기적으로 보정 (높음) | 스트리밍 처리 정확성에 의존 |

### 적합 사례

**Lambda 적합:**
- 배치와 실시간 결과의 정합성이 중요한 경우 (금융 정산: 실시간 잔액은 Speed Layer, 일일 정산은 Batch Layer가 보정)
- 기존 배치 파이프라인이 있고 실시간을 추가하는 경우
- 복잡한 ML 모델 학습 (배치) + 실시간 추론 조합

**Kappa 적합:**
- 순수 이벤트 드리븐 시스템 (이벤트 소싱)
- 운영 단순성이 우선인 경우
- 재처리가 빈번한 경우 (Kafka Replay 활용)
- 최신 스트리밍 프레임워크(Flink)로 배치도 처리 가능한 경우

**실무 추세:** Flink 등 현대 프레임워크가 배치/스트리밍 통합 처리를 지원하면서 **Kappa Architecture가 선호**되고 있다. 단, 대규모 재처리 성능은 여전히 Spark 배치가 유리한 경우가 있다.

</details>

---

## Q4. 대규모 조직에서 데이터 메시(Data Mesh)를 도입할 때의 기술적/조직적 과제와 해결 방안을 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 데이터 메시가 필요한가: Conway's Law

**Conway's Law(콘웨이의 법칙)** 는 "시스템의 구조는 그것을 설계한 조직의 커뮤니케이션 구조를 반영한다"는 원칙이다. 중앙 데이터팀이 모든 도메인 데이터를 관리하는 조직 구조에서는, 모든 데이터가 하나의 모놀리식 데이터 플랫폼을 거쳐야 한다. 이는 애플리케이션에서 모놀리스가 MSA로 전환된 것과 같은 확장성 문제를 데이터 영역에서 재현한다.

**데이터 메시(Data Mesh)** 는 데이터의 소유권을 각 도메인 팀에 분산시키는 아키텍처 패러다임이다(2019년, Zhamak Dehghani 제안).

### 기술적 과제

| 과제 | 설명 | 해결 방안 |
|------|------|----------|
| **셀프서브 플랫폼 구축** | 도메인 팀이 독립적으로 파이프라인을 구축할 수 있는 플랫폼 필요 | Terraform 모듈, Airflow 템플릿, 자동화된 프로비저닝 |
| **데이터 프로덕트 표준** | 도메인 간 데이터 호환성 보장 | 전사 스키마 레지스트리, **데이터 계약(Data Contract)** -- 스키마, SLA, 품질 기준을 코드로 정의한 명세 |
| **교차 도메인 쿼리** | 여러 도메인의 데이터를 조합한 분석 | 데이터 카탈로그 + 공유 쿼리 레이어 (Athena/Trino) |
| **데이터 계보 추적** | 도메인 분산 시 전체 Lineage 파악 어려움 | OpenLineage + DataHub으로 자동 계보 수집 |
| **중복 데이터** | 각 도메인이 독립적으로 데이터를 관리하면 중복 발생 | 데이터 프로덕트 카탈로그로 중복 감지, 참조 정책 |

### 조직적 과제

| 과제 | 설명 | 해결 방안 |
|------|------|----------|
| **역량 부족** | 도메인 팀에 데이터 엔지니어링 역량 없음 | 임베디드 데이터 엔지니어 배치(각 도메인 팀에 1~2명 파견), 교육 프로그램 |
| **소유권 저항** | "데이터는 데이터팀 일" 인식 | 경영진 스폰서십, 인센티브 구조 변경 |
| **거버넌스 혼란** | 분산 관리로 표준 무시 우려 | **연합 거버넌스(Federated Governance)** 위원회: 전사 표준(포맷, 명명, 보안)은 중앙, 세부 구현은 도메인에 위임 |
| **점진적 전환** | Big Bang 전환 시 혼란 | 1~2개 파일럿 도메인으로 시작, 성공 사례 확산 |

### 도입 로드맵

```
Phase 1 (3개월): 플랫폼 기반 구축
  → 셀프서브 인프라 템플릿, 카탈로그 구축

Phase 2 (3개월): 파일럿 도메인 (1~2개)
  → 데이터 성숙도가 높은 도메인부터 시작
  → 데이터 프로덕트 첫 사례 구축

Phase 3 (6개월): 확산 (3~5개 도메인)
  → 파일럿 성공 사례 기반 확산
  → 연합 거버넌스 본격 운영

Phase 4 (지속): 성숙
  → 전사 도메인 적용, 플랫폼 고도화
```

### 데이터 메시 적합성 판단

```
적합:
  - 조직 규모 100명+ (다수 도메인)
  - 중앙 데이터팀 병목이 심각 (요청 대기열 3~4주)
  - 도메인별 데이터 전문성이 존재

부적합:
  - 소규모 조직 (중앙 집중형이 커뮤니케이션 비용 낮아 효율적)
  - 데이터 엔지니어링 역량이 전사적으로 부족
  - 데이터 관련 문화/인식이 미성숙
```

</details>

---

## Q5. CDC(Change Data Capture) 기반 실시간 데이터 파이프라인을 설계하고, OLTP DB와 분석 시스템 간의 데이터 동기화 전략을 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 왜 CDC가 필요한가

전통적인 배치 ETL은 OLTP DB에서 분석 시스템으로 데이터를 복사할 때 주기적으로 전체 또는 변경분을 쿼리한다. 이 방식은 시간 단위 지연이 발생하고, 대량 쿼리가 운영 DB에 부하를 준다.

**CDC(Change Data Capture)** 란 데이터베이스의 변경 사항(INSERT, UPDATE, DELETE)을 실시간으로 캡처하여 다른 시스템에 전파하는 기술이다. 운영 DB의 트랜잭션 로그(MySQL binlog, PostgreSQL WAL)를 읽어서 변경 이벤트를 스트리밍으로 전달하므로, 운영 DB에 추가 쿼리 부하를 주지 않으면서 초 단위 동기화가 가능하다.

```
전통적 방식:              CDC 방식:
  DB → 배치 ETL → DW      DB → 트랜잭션 로그 → 스트리밍 → DW
  (시간 단위 지연)          (초 단위 지연)
  (DB에 쿼리 부하)          (DB 부하 최소)
```

### 아키텍처

```
[소스 DB]              [CDC]              [스트리밍]          [타겟]
┌──────────┐      ┌──────────┐       ┌──────────┐      ┌──────────┐
│ Aurora   │      │ Debezium │       │ MSK      │      │ Redshift │
│ MySQL    │─────►│ Connector│──────►│ (Kafka)  │─────►│ (DW)     │
│          │ WAL/ │          │       │          │      │          │
│ RDS      │ binlog│         │       │          │─────►│ S3       │
│ PostgreSQL│     └──────────┘       │          │      │ (레이크) │
└──────────┘                         │          │─────►│ DynamoDB │
                                     └──────────┘      │ (서빙)  │
                                                        └──────────┘
```

**Debezium**은 오픈소스 CDC 플랫폼으로, MySQL binlog, PostgreSQL WAL, MongoDB oplog 등의 트랜잭션 로그를 읽어 Kafka 토픽으로 변경 이벤트를 발행한다.

### CDC 구현 방식 비교

| 방식 | 원리 | 장점 | 단점 |
|------|------|------|------|
| **Log-based (Debezium)** | DB 트랜잭션 로그(binlog/WAL) 읽기 | DB 부하 최소, 모든 변경(INSERT/UPDATE/DELETE) 캡처 | 로그 포맷이 DB 엔진마다 다름 |
| **Query-based** | 주기적 쿼리 (timestamp 기반 WHERE 조건) | 구현 단순 | DELETE 감지 불가, 쿼리 자체가 DB 부하 |
| **Trigger-based** | DB 트리거로 변경 캡처 | 즉시 캡처 | DB 성능 영향 큼 (모든 DML에 트리거 실행) |
| **AWS DMS** | AWS 관리형 CDC 서비스 | 운영 부담 없음 | 세밀한 제어 어려움, 스키마 변경 대응 제한적 |

### Debezium CDC 이벤트 구조

```json
{
  "before": {"id": 1, "name": "김철수", "address": "서울"},
  "after":  {"id": 1, "name": "김철수", "address": "부산"},
  "source": {
    "connector": "mysql",
    "db": "ecommerce",
    "table": "customers",
    "ts_ms": 1712000000000
  },
  "op": "u"  // c=create, u=update, d=delete, r=read(snapshot)
}
```

`before`는 변경 전 행의 상태, `after`는 변경 후 상태를 담는다. `op` 필드로 변경 유형을 구분한다.

### 동기화 전략

**1. 초기 스냅샷 + 실시간 CDC**
```
Phase 1: 전체 스냅샷 (DMS Full Load 또는 mysqldump)
Phase 2: 스냅샷 이후 변경분 CDC 적용
→ 빈틈 없는 동기화
```

스냅샷 시작 시점의 binlog 위치를 기록하고, 스냅샷 완료 후 해당 위치부터 CDC를 시작하면 누락 없이 동기화된다.

**2. 타겟별 적재 전략**
- **Redshift:** Kafka → S3 (Parquet) → COPY 명령 (마이크로배치 5분). COPY는 S3에서 Redshift로 대량 적재하는 전용 명령어로, INSERT보다 10배 이상 빠르다
- **DynamoDB:** Kafka → Lambda → DynamoDB (건별 실시간)
- **S3 데이터 레이크:** Kafka → Firehose → S3 (Parquet, 시간별 파티셔닝)

**3. 스키마 진화 대응**
- **Schema Registry**로 스키마 버전 관리. Schema Registry란 데이터 스키마의 버전 이력을 중앙에서 관리하는 서비스다
- 컬럼 추가: 자동 반영 (하위 호환)
- 컬럼 삭제/타입 변경: 파이프라인 수동 업데이트 필요

</details>

---

## 참고문헌

- [Debezium CDC 공식 문서](https://debezium.io/documentation/reference/stable/connectors/)
- [Data Mesh Architecture 공식 사이트](https://www.datamesh-architecture.com/)
- [Apache Flink - Batch and Streaming Unified](https://nightlies.apache.org/flink/flink-docs-stable/)
- [AWS DMS - CDC 설정 가이드](https://docs.aws.amazon.com/dms/latest/userguide/CHAP_Task.CDC.html)
- [Netflix Tech Blog - Kappa Architecture 적용 사례](https://netflixtechblog.com/keystone-real-time-stream-processing-platform-a3ee651812a)
- [Melvin Conway - How Do Committees Invent? (Conway's Law 원문, 1968)](http://www.melconway.com/Home/Committees_Paper.html)
