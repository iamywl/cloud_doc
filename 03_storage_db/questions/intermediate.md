# 스토리지/데이터베이스 - 중급 문제

---

## Q1. DynamoDB의 파티션키 설계 원칙과 핫 파티션 해결 방법을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

DynamoDB는 파티션 키(Partition Key, PK)의 해시값으로 데이터를 물리적 파티션에 분산 저장한다. 각 파티션은 최대 3,000 RCU(Read Capacity Unit) / 1,000 WCU(Write Capacity Unit)의 처리량 한도를 가진다. 파티션키를 잘못 선택하면 특정 파티션에 트래픽이 집중되어 throttling(요청 거부)이 발생한다.

### 파티션키 설계 5원칙

| 원칙 | 설명 |
|------|------|
| 높은 카디널리티 | 고유값이 많은 속성 선택 (user_id: 수백만 > status: 2개) |
| 균등 분포 | 각 파티션에 트래픽이 고르게 분배 (특정 값에 편중되지 않도록) |
| 쿼리 패턴 일치 | 주요 WHERE 조건과 파티션키 일치 (조회 시 파티션 스캔 최소화) |
| 관련 데이터 Co-location | 함께 조회되는 데이터를 같은 파티션에 배치 |
| 불변성 | 변경되지 않는 값 사용 (변경 시 데이터 재배치 필요) |

### 핫 파티션 해결

1. **Write Sharding**: PK에 랜덤 접미사를 추가한다 (예: `2024-01-15#3`). N개 파티션으로 쓰기를 분산하되, 읽기 시에는 0~N-1까지 N개의 Query를 병렬 발행하여 결과를 애플리케이션 레벨에서 병합(merge)한다. 쓰기 처리량은 N배 향상되지만 읽기 복잡도도 N배 증가하는 트레이드오프가 있다.
2. **복합키 설계**: PK=USER#user123, SK=ORDER#날짜#주문ID로 사용자별 분산
3. **GSI 오버로딩**: 하나의 GSI(Global Secondary Index)가 여러 엔티티 타입의 쿼리를 처리

### GSI vs LSI

- **GSI(Global Secondary Index)**: 테이블과 다른 PK로 새로운 인덱스 생성. 내부적으로 별도 테이블에 비동기 복제. 언제든 추가/삭제, 최종 일관성만 지원
- **LSI(Local Secondary Index)**: 테이블과 같은 PK, 다른 SK. 같은 파티션에 저장. 생성 시에만 추가, 강한 일관성 가능, PK당 10GB 제한

</details>

---

## Q2. CAP 정리를 설명하고, CP 시스템과 AP 시스템의 차이를 서술하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### CAP 정리

분산 시스템에서 다음 세 가지를 동시에 만족할 수 없다는 정리다:
- **C(Consistency, 일관성)**: 모든 노드가 동일 시점에 동일 데이터를 반환
- **A(Availability, 가용성)**: 모든 요청에 오류 아닌 응답 반환
- **P(Partition Tolerance, 분할 내성)**: 네트워크 분할(노드 간 통신 단절) 시에도 동작

분산 환경에서 네트워크 분할(P)은 불가피하므로, 실질적 선택은 **CP vs AP**이다.

### CP 시스템 (MongoDB, HBase)

- 네트워크 분할 시 일관성 유지를 위해 일부 요청을 거부한다
- 잘못된 데이터 반환보다 오류 반환이 안전한 경우에 적합하다 (금융, 재고)

### AP 시스템 (Cassandra, DynamoDB)

- 네트워크 분할 시에도 모든 노드가 응답하고, 분할 해소 후 데이터를 동기화한다
- 일시적 불일치가 허용되는 경우에 적합하다 (소셜 피드, 장바구니)

### PACELC 확장

CAP은 장애 상황만 다루지만, PACELC는 정상 상태(Else)에서의 Latency(지연) vs Consistency(일관성) 트레이드오프도 포함한다:
- **PA/EL**: DynamoDB (항상 저지연 우선, 최종 일관성 기본)
- **PC/EC**: MongoDB (항상 일관성 우선, 쓰기 시 과반수 확인)
- **PA/EC**: Cassandra (분할 시 가용성 우선, 정상 시 consistency level로 일관성 수준 조절 가능)

</details>

---

## Q3. Cache-Aside, Write-Through, Write-Behind 캐싱 전략을 비교하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

DB 읽기 지연(1~10ms)을 줄이기 위해 인메모리 캐시(Redis 등)를 도입할 때, 캐시와 DB 간의 데이터 흐름을 어떻게 설계할지가 핵심 의사결정이다. 읽기/쓰기 비율, 일관성 요구, 유실 허용 여부에 따라 전략이 달라진다.

### Cache-Aside (Lazy Loading)

- 읽기: 캐시 확인 → Miss 시 DB 조회 → 캐시 저장 → 반환
- 쓰기: DB 쓰기 → 캐시 무효화 (해당 키 삭제)
- 장점: 필요한 데이터만 캐싱, 구현 간단, 캐시 장애 시 DB에서 서빙
- 단점: 첫 요청 시 Miss(Cold Start), 데이터 불일치 가능 (TTL 만료 전까지)

### Write-Through

- 쓰기: 캐시 쓰기 → 캐시가 DB에 동기 쓰기 → 완료
- 장점: 캐시와 DB 항상 동기화, 읽기 시 Miss 없음
- 단점: 쓰기 지연 증가 (2단계 쓰기), 미사용 데이터도 캐싱

### Write-Behind (Write-Back)

- 쓰기: 캐시에 쓰기 → 즉시 반환 → 비동기 배치로 DB에 쓰기
- 장점: 쓰기 성능 최고, DB 부하 평탄화
- 단점: 캐시 장애 시 데이터 유실 위험, 구현 복잡

### 캐시 스탬피드 방지

인기 키가 만료되는 순간, 동시에 수백~수천 요청이 DB로 몰리는 현상이다. 방지 방법:
- **분산 락 (SETNX)**: `SETNX`(SET if Not eXists)는 키가 없을 때만 값을 설정하는 Redis 원자적 명령이다. 캐시 Miss 시 `SETNX cache_lock:{key} 1 EX 5`로 락을 획득하고, 락을 얻은 하나의 요청만 DB를 조회하여 캐시를 채운다. 나머지 요청은 짧은 대기 후 캐시를 재확인한다.
- **사전 갱신**: TTL 만료 전에 백그라운드에서 미리 캐시를 갱신한다
- **확률적 TTL(Jitter)**: TTL에 랜덤 값을 더해(`60초 ± 10초`) 동시 만료를 방지한다

</details>

---

## Q4. 데이터 레이크와 데이터 웨어하우스의 차이를 설명하고, 데이터 레이크하우스 개념을 서술하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

데이터 웨어하우스(DW)는 정형 데이터 분석에 최적화되었지만, 비정형 데이터(로그, 이미지, JSON)를 저장할 수 없고 비용이 높다. 데이터 레이크는 모든 종류의 원시 데이터를 저비용 스토리지(S3)에 저장하지만, ACID 트랜잭션과 데이터 품질 관리가 부족하다.

| 구분 | 데이터 레이크 | 데이터 웨어하우스 |
|------|-------------|----------------|
| 데이터 형태 | 원시 (정형/반정형/비정형) | 정형 데이터 (테이블) |
| 스키마 | **Schema-on-Read** (읽는 시점에 스키마 적용) | **Schema-on-Write** (저장 전에 스키마를 정의하고 ETL로 변환하여 적재) |
| 저장소 | S3 (TB당 약 $23/월, S3 Standard 기준) | Redshift, BigQuery (컴퓨팅 포함 과금) |
| 사용자 | 데이터 엔지니어, 사이언티스트 | 비즈니스 분석가 |
| 처리 | ETL/ELT (Glue, EMR) | SQL 쿼리 (OLAP) |

### 데이터 레이크하우스

데이터 레이크의 저비용/유연성 + 데이터 웨어하우스의 ACID/성능을 결합한 아키텍처다.

**오픈 테이블 포맷**(Apache Iceberg, Delta Lake, Hudi)을 사용하여 S3 위에서:
- **ACID 트랜잭션**: 메타데이터 파일(스냅샷)의 원자적 교체로 구현. 예: Iceberg는 metadata 포인터를 v1.json → v2.json으로 원자적으로 교체하여 커밋
- **타임 트래블**: 이전 스냅샷이 S3에 남아있으므로 과거 시점 쿼리 가능
- **스키마/파티션 진화**: 기존 데이터 재배치 없이 스키마/파티션 변경
- **행 단위 업데이트/삭제**: Copy-on-Write 또는 Merge-on-Read 방식으로 구현

저장은 S3(Parquet 포맷), 쿼리는 Athena/Spark로 레이크하우스를 구현한다.

</details>

---

## Q5. Replication Lag 문제와 해결 패턴을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### Replication Lag이란

**Replication Lag(복제 지연)**: Read Replica의 비동기 복제에서 Primary DB와 Replica DB 간 데이터 시간차가 발생하는 현상이다. 사용자가 데이터를 쓴 직후 Replica에서 읽으면 이전 값을 반환할 수 있다.

예: 사용자가 프로필 이름을 "Alice" → "Bob"으로 변경 → 즉시 프로필 페이지 조회 → Replica에서 읽으면 아직 "Alice"가 반환될 수 있다.

### 해결 패턴

| 패턴 | 원리 | 트레이드오프 |
|------|------|------------|
| Read-your-writes | 본인이 쓴 데이터는 일정 시간(예: 5초) 동안 Primary에서 읽기 | Primary 부하 증가 |
| 동기식 복제 | Replica 반영 확인 후 커밋 | 쓰기 지연 증가 (Replica 응답 대기) |
| 캐시 선행 기록 | 쓰기 시 캐시(Redis)에도 동시 기록, 읽기 시 캐시 우선 확인 | 캐시 인프라 추가, 일관성 관리 복잡 |
| 버전/타임스탬프 | 읽기 시 "최소 이 버전 이상"을 만족하는 노드 선택 | 구현 복잡, 라우팅 로직 필요 |

### AWS 환경

- **RDS Proxy**: Replica의 Replication Lag을 모니터링하여, 지연이 설정 임계값을 초과한 Replica를 자동으로 읽기 라우팅에서 제외한다
- **Aurora**: 공유 스토리지 아키텍처이므로 Replica가 별도 데이터를 수신할 필요가 없다. 스토리지 계층이 공유되므로 Replication Lag이 일반적으로 100ms 미만이다

</details>

---

## Q6. 정규화와 비정규화의 차이, 그리고 적합한 사용 상황을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

데이터베이스 설계에서 가장 근본적인 의사결정 중 하나다. 정규화는 데이터 중복을 제거하여 일관성을 보장하고, 비정규화는 읽기 성능을 위해 의도적으로 중복을 허용한다.

### 정규화 (Normalization)

데이터 중복을 제거하여 **갱신 이상(Anomaly)**을 방지하는 설계 기법이다.
- **1NF(제1정규형)**: 원자값 보장 -- 하나의 셀에 하나의 값만 저장
- **2NF(제2정규형)**: 부분 함수 종속 제거 -- 복합 PK의 일부에만 의존하는 컬럼을 분리
- **3NF(제3정규형)**: 이행 함수 종속 제거 -- A→B→C에서 A→C 의존 제거

장점: 데이터 일관성, 저장 효율, 쓰기 성능 (단일 위치만 수정)
단점: JOIN 증가로 읽기 성능 저하

### 비정규화 (Denormalization)

읽기 성능을 위해 의도적으로 데이터 중복을 허용하는 설계다.

장점: JOIN 없이 빠른 읽기, 쿼리 단순화
단점: 쓰기 시 다중 업데이트 필요 (중복된 모든 위치를 수정), 일관성 관리 부담

### 선택 기준

| 상황 | 추천 |
|------|------|
| 쓰기 중심, 데이터 일관성 최우선 | 정규화 (RDBMS) |
| 읽기 중심, 성능 최우선 | 비정규화 |
| NoSQL 환경 | 비정규화가 기본 패턴 (JOIN 미지원) |
| CQRS 패턴 | 쓰기 모델은 정규화, 읽기 모델은 비정규화로 분리 |

실무에서는 읽기/쓰기 비율이 10:1 이상이면 비정규화를 적극 고려한다.

</details>

---

## Q7. Connection Pool의 개념과 적정 크기 산정 방법을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### Connection Pool이란

**Connection Pool(연결 풀)**: DB 연결 생성에는 TCP 3-way 핸드셰이크 + TLS 협상 + DB 인증 + 세션 초기화 등 수 밀리초~수십 밀리초의 비용이 든다. 매 쿼리마다 연결을 생성/종료하면 이 오버헤드가 누적된다. 연결 풀은 미리 일정 수의 연결을 생성해두고 재사용하여 이 비용을 없앤다.

### 적정 크기 산정

**HikariCP 경험적 공식 (SSD 환경에 맞게 보정):**

```
원래 공식: pool_size = (core_count * 2) + effective_spindle_count
```

이 공식은 HikariCP 위키에서 제안한 것으로, `spindle_count`는 HDD(하드 디스크 드라이브)의 물리적 디스크 축(spindle) 수를 의미한다. HDD는 기계적 회전으로 데이터를 읽으므로, 디스크 수가 많을수록 병렬 I/O가 가능하여 더 많은 동시 연결을 처리할 수 있었다.

**현대 SSD/NVMe 환경에서의 보정:**

SSD(Solid State Drive)에는 물리적 spindle이 없다. SSD는 HDD 대비 I/O 지연이 10~100배 짧고(HDD: 5~15ms, SSD: 0.1~0.5ms), 병렬 I/O 능력이 훨씬 뛰어나다. 따라서 spindle_count를 그대로 적용하는 것은 적절하지 않다.

SSD 환경에서의 실무적 권장:
```
pool_size = core_count * 2
  - 4코어 DB 서버 → 약 8~10개 연결 적정
  - 8코어 DB 서버 → 약 16~20개 연결 적정

핵심 원칙:
  - 풀이 너무 크면: 컨텍스트 스위칭 + 락 경합으로 오히려 성능 저하
    (PostgreSQL 벤치마크: 96코어 서버에서 pool_size 200 → 50으로 줄였을 때
     TPS가 오히려 향상된 사례, HikariCP 위키 참조)
  - 풀이 너무 작으면: 연결 대기(Connection Wait) 발생
  - 테스트 기반 조정: 부하 테스트로 Connection Wait Time이 0에 가까운
    최소 풀 크기를 찾는 것이 가장 정확
```

### AWS 환경에서의 RDS Proxy

- 수천 개의 앱 연결을 소수의 DB 연결로 다중화(Multiplexing)한다
- Lambda 등 짧은 수명 환경에서 특히 효과적 -- Lambda 인스턴스마다 연결을 생성하면 DB 연결 한도에 빠르게 도달
- 장애 조치 시 애플리케이션 연결을 유지하여 다운타임 감소

### 모니터링 지표

- **Connection Wait Time**: 풀에서 연결을 받기까지 대기 시간 (0에 가까워야 정상)
- **Active Connections**: 현재 사용 중인 연결 수 (풀 크기 대비 비율 확인)
- **Pool Hit Rate**: 풀에서 즉시 연결을 획득한 비율 (> 99% 목표)

</details>

---

## 참고문헌 (References)

- [DynamoDB 파티션키 모범 사례](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html)
- [Martin Fowler - CQRS](https://martinfowler.com/bliki/CQRS.html)
- [Redis 공식 문서 - 캐싱 패턴](https://redis.io/docs/manual/patterns/)
- [Apache Iceberg 공식 문서](https://iceberg.apache.org/docs/latest/)
- [HikariCP - About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing)
- [Redis SETNX 명령어 문서](https://redis.io/commands/setnx/)
