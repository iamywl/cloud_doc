# 스토리지·데이터베이스 문제 (Q25–Q38)

---

## Q25 (초급)

> S3의 스토리지 클래스를 설명하고, 비용 최적화 전략을 서술하시오.

<details><summary><b>답안 보기</b></summary>

**1. S3 스토리지 클래스 분류**

| 클래스 | 용도 | 가용성 | 최소 보관 기간 | 검색 비용 |
|--------|------|--------|---------------|----------|
| Standard | 자주 접근하는 데이터 | 99.99% | 없음 | 없음 |
| Standard-IA | 비빈번 접근, 즉시 필요 | 99.9% | 30일 | 있음 (GB당) |
| One Zone-IA | 비빈번 접근, 단일 AZ | 99.5% | 30일 | 있음 |
| Glacier Instant Retrieval | 분기 1회 접근, 밀리초 검색 | 99.9% | 90일 | 있음 |
| Glacier Flexible Retrieval | 연 1~2회, 분~시간 검색 | 99.99% | 90일 | 있음 |
| Glacier Deep Archive | 규제 보관용, 12~48시간 검색 | 99.99% | 180일 | 있음 |
| Intelligent-Tiering | 접근 패턴 예측 불가 | 99.9% | 없음 | 모니터링 비용 |

**2. 비용 최적화 전략**

**(1) Lifecycle Policy**
- 객체 생성 후 일정 기간이 지나면 자동으로 저비용 클래스로 전환하는 규칙을 설정한다.
- 예: 생성 후 30일 → Standard-IA, 90일 → Glacier Flexible, 365일 → Deep Archive
- 만료(Expiration) 규칙으로 불필요한 객체를 자동 삭제할 수 있다.

**(2) S3 Analytics – Storage Class Analysis**
- 버킷 또는 접두사별로 접근 패턴을 분석하여 IA 전환 시점을 추천받는다.
- 30일 이상 관찰 데이터를 기반으로 Lifecycle Policy 설정에 활용한다.

**(3) Intelligent-Tiering**
- 접근 패턴이 불규칙한 데이터에 적합하다.
- 30일 미접근 → Infrequent Access 계층, 90일 미접근 → Archive Instant Access 계층으로 자동 이동한다.
- 검색 비용이 없고 소액의 모니터링 비용만 발생한다.

**(4) 추가 절감 방안**
- 불완전 멀티파트 업로드 자동 삭제 (Lifecycle 규칙)
- 이전 버전 객체에 별도 Lifecycle 적용 (버전 관리 활성화 시)
- S3 Inventory로 전체 객체 목록을 주기적으로 확인하여 불필요한 데이터 식별

</details>

---

## Q26 (초급)

> RDBMS와 NoSQL의 차이를 설명하고, 각각 적합한 상황을 서술하시오.

<details><summary><b>답안 보기</b></summary>

**1. 핵심 차이 비교**

| 구분 | RDBMS | NoSQL |
|------|-------|-------|
| 스키마 | 정형 스키마 (DDL로 정의) | 유연한 스키마 (Schemaless) |
| 트랜잭션 | ACID 보장 | BASE (Basically Available, Soft state, Eventually consistent) |
| 확장 방식 | 수직 확장 (Scale-Up) 중심 | 수평 확장 (Scale-Out) 용이 |
| 조인 | 네이티브 JOIN 지원 | 제한적이거나 미지원 |
| 데이터 모델 | 테이블 (행/열) | 다양한 모델 |

**2. NoSQL 유형별 특성**

| 유형 | 대표 제품 | 데이터 모델 | 적합한 사용처 |
|------|----------|------------|-------------|
| Key-Value | Redis, DynamoDB | 키-값 쌍 | 캐싱, 세션, 실시간 리더보드 |
| Document | MongoDB, Couchbase | JSON/BSON 문서 | CMS, 사용자 프로필, 카탈로그 |
| Column-Family | Cassandra, HBase | 컬럼 패밀리 | IoT, 시계열, 대규모 쓰기 |
| Graph | Neo4j, Amazon Neptune | 노드/엣지 | 소셜 네트워크, 추천, 사기 탐지 |

**3. 적합한 상황**

**(1) RDBMS를 선택해야 하는 경우**
- 복잡한 관계와 JOIN이 빈번한 데이터 (ERP, 주문/결제 시스템)
- 강한 트랜잭션 일관성이 필수 (금융, 재고 관리)
- 데이터 구조가 명확하고 변경이 적은 경우

**(2) NoSQL을 선택해야 하는 경우**
- 대규모 쓰기/읽기가 필요하고 수평 확장이 중요한 경우
- 데이터 구조가 자주 변경되거나 비정형인 경우
- 지연시간이 극도로 낮아야 하는 경우 (캐싱, 세션)

**(3) 혼합(Polyglot Persistence) 전략**
- 실무에서는 단일 DB가 아니라 데이터 특성에 맞게 여러 DB를 조합하여 사용한다.
- 예: PostgreSQL(주문) + Redis(세션/캐시) + Elasticsearch(검색)

</details>

---

## Q27 (초급)

> Redis와 Memcached의 차이를 설명하시오.

<details><summary><b>답안 보기</b></summary>

**1. 핵심 비교**

| 구분 | Redis | Memcached |
|------|-------|-----------|
| 자료구조 | String, List, Set, Sorted Set, Hash, Stream 등 다양 | String (Key-Value) 단일 구조 |
| 영속성 | RDB 스냅샷, AOF 로그로 디스크 저장 가능 | 메모리 전용, 재시작 시 데이터 소멸 |
| 복제 | Master-Replica 복제 지원, Redis Sentinel/Cluster | 복제 미지원 |
| 스레딩 | 기본 싱글 스레드 (I/O 멀티스레딩 6.0+) | 멀티 스레드 |
| 클러스터링 | Redis Cluster (자동 샤딩, 페일오버) | 클라이언트 측 샤딩만 가능 |
| 기능 | Pub/Sub, Lua 스크립팅, 트랜잭션, TTL | 단순 캐싱에 집중 |

**2. Redis를 선택하는 경우**
- 다양한 자료구조가 필요한 경우 (Sorted Set으로 리더보드, List로 큐)
- 데이터 영속성이 필요한 경우 (장애 후 복구)
- 고가용성이 필요한 경우 (Sentinel, Cluster)
- Pub/Sub 메시징이 필요한 경우

**3. Memcached를 선택하는 경우**
- 단순 캐싱만 필요하고 멀티 스레드로 높은 처리량이 필요한 경우
- 메모리 효율이 중요한 경우 (메타데이터 오버헤드가 적음)
- 대용량 객체(1MB 이상)를 캐싱하는 경우

**4. 실무 동향**
- 대부분의 신규 프로젝트에서는 Redis를 선택하는 추세이다.
- AWS ElastiCache는 Redis와 Memcached 모두 지원하며, 기능 풍부함과 고가용성 측면에서 Redis를 권장한다.

</details>

---

## Q28 (중급)

> CAP 정리를 설명하고, 실제 데이터베이스 시스템에 적용하여 서술하시오.

<details><summary><b>답안 보기</b></summary>

**1. CAP 정리 개요**

분산 시스템에서 다음 세 가지 속성을 동시에 모두 만족할 수 없으며, 최대 두 가지만 보장할 수 있다는 정리이다.

| 속성 | 설명 |
|------|------|
| Consistency (일관성) | 모든 노드가 같은 시점에 동일한 데이터를 반환 |
| Availability (가용성) | 모든 요청에 대해 (장애가 아닌) 응답을 반환 |
| Partition Tolerance (분할 내성) | 네트워크 분할이 발생해도 시스템이 계속 동작 |

실제 분산 환경에서 네트워크 분할(P)은 불가피하므로, **CP 또는 AP 중 선택**하는 것이 현실적인 결정이다.

**2. CP 시스템 (일관성 + 분할 내성)**

- **MongoDB**: 네트워크 분할 시 Primary가 없는 Replica Set은 쓰기를 거부하고, 과반수 노드가 새 Primary를 선출할 때까지 대기한다.
- **HBase**: ZooKeeper를 통해 Region Server 장애를 감지하고, 일관성을 위해 해당 Region의 요청을 일시 거부한다.
- 특징: 일관성이 보장되지만, 분할 중 일부 요청이 실패할 수 있다.

**3. AP 시스템 (가용성 + 분할 내성)**

- **Cassandra**: 네트워크 분할 시에도 모든 노드가 읽기/쓰기를 수락한다. 분할 해소 후 Anti-Entropy(Merkle Tree), Read Repair, Hinted Handoff로 데이터를 동기화한다.
- **DynamoDB**: 최종 일관성(Eventually Consistent) 읽기가 기본이며, 분할 중에도 가용성을 유지한다. 강한 일관성 읽기 옵션도 제공한다.
- 특징: 항상 응답하지만, 노드 간 데이터가 일시적으로 불일치할 수 있다.

**4. 실무 적용 기준**

| 시나리오 | 선택 | 이유 |
|---------|------|------|
| 금융 거래, 재고 관리 | CP | 잘못된 데이터보다 오류 반환이 안전 |
| 소셜 미디어 피드, 좋아요 수 | AP | 일시적 불일치보다 서비스 중단이 더 큰 문제 |
| 장바구니 | AP | 최종 일관성으로 충분, 가용성 우선 |

</details>

---

## Q29 (중급)

> 데이터베이스 샤딩 전략을 설명하고, 샤딩 키 선택 기준을 서술하시오.

<details><summary><b>답안 보기</b></summary>

**1. 샤딩 전략**

**(1) 해시 기반 샤딩 (Hash Sharding)**
- 샤딩 키를 해시 함수에 입력하여 샤드를 결정한다. (예: `hash(user_id) % N`)
- 장점: 데이터가 균등하게 분포된다.
- 단점: 범위 조회가 불가능하고, 샤드 수 변경 시 대규모 데이터 재분배가 필요하다.

**(2) 범위 기반 샤딩 (Range Sharding)**
- 샤딩 키의 값 범위에 따라 샤드를 할당한다. (예: `user_id 1~100만 → Shard 1`)
- 장점: 범위 조회(날짜별, 지역별)가 효율적이다.
- 단점: 특정 범위에 데이터가 집중되면 핫스팟이 발생한다.

**(3) 디렉토리 기반 샤딩 (Directory Sharding)**
- 별도의 룩업 테이블(매핑 서비스)이 샤딩 키와 샤드의 관계를 관리한다.
- 장점: 유연한 분배 정책, 샤드 재배치가 용이하다.
- 단점: 룩업 테이블이 SPOF(단일 장애 지점)이 될 수 있다.

**(4) Consistent Hashing**
- 해시 링 위에 노드와 데이터를 배치하여, 노드 추가/삭제 시 최소한의 데이터만 재분배한다.
- 가상 노드(Virtual Node)를 사용해 데이터 분포를 더욱 균등하게 만든다.
- DynamoDB, Cassandra 등에서 채택한 방식이다.

**2. 샤딩 키 선택 기준**

| 기준 | 설명 |
|------|------|
| 높은 카디널리티 | 값의 종류가 충분히 많아야 샤드 간 균등 분배 가능 |
| 균등 분포 | 특정 값에 데이터가 몰리지 않아야 함 |
| 쿼리 패턴 일치 | 가장 빈번한 쿼리가 단일 샤드에서 처리 가능해야 함 |
| 데이터 함께 배치 | 관련 데이터가 같은 샤드에 위치 (Co-location) |
| 변경 불가 | 샤딩 키 값이 변경되면 데이터 이동이 필요하므로 불변 값 권장 |

**3. 실무 예시**

- 멀티테넌트 SaaS: `tenant_id`를 샤딩 키로 사용하여 테넌트별 격리
- 소셜 서비스: `user_id`로 샤딩하여 사용자별 데이터를 같은 샤드에 배치
- 시계열 데이터: `timestamp + device_id` 복합 키로 시간 범위 쿼리와 균등 분배를 동시에 달성

</details>

---

## Q30 (중급)

> Read Replica의 복제 지연(Replication Lag) 문제와 해결 방안을 설명하시오.

<details><summary><b>답안 보기</b></summary>

**1. 복제 지연의 개념**

Primary(마스터)에 쓰여진 데이터가 Read Replica에 반영되기까지의 시간차를 말한다. 비동기 복제(Asynchronous Replication)를 사용하면 수 밀리초에서 수 초까지 지연이 발생할 수 있다.

**2. 문제 상황**

- 사용자가 데이터를 쓴 직후 읽었는데, 아직 Replica에 반영되지 않아 이전 데이터가 조회된다.
- 예: 프로필 수정 → 즉시 확인 → 이전 프로필이 표시됨

**3. 해결 방안**

**(1) Read-your-writes Consistency**
- 사용자가 직접 쓴 데이터는 일정 시간(예: 5초) 동안 Primary에서 읽도록 라우팅한다.
- 세션 기반으로 마지막 쓰기 타임스탬프를 추적하여 구현한다.

**(2) 동기식 복제 (Synchronous Replication)**
- Primary가 최소 1개의 Replica에 데이터가 반영된 것을 확인한 후 커밋을 완료한다.
- 지연 문제를 근본적으로 해결하지만, 쓰기 성능이 저하된다.
- 예: PostgreSQL의 `synchronous_commit`, MySQL의 Semi-Synchronous Replication

**(3) 캐시 활용**
- 쓰기 시 캐시(Redis)에도 동시에 기록하고, 읽기 시 캐시를 먼저 확인한다.
- 캐시 TTL 동안은 최신 데이터를 보장하며, TTL 후에는 Replica에 이미 반영되어 있다.

**(4) 버전/타임스탬프 기반**
- 쓰기 응답에 버전 번호 또는 타임스탬프를 포함한다.
- 읽기 시 해당 버전 이상의 데이터를 반환할 수 있는 Replica를 선택하거나, 불가능하면 Primary에서 읽는다.

**(5) RDS Proxy / 미들웨어 활용**
- RDS Proxy가 Replication Lag을 모니터링하여, 지연이 큰 Replica를 자동으로 라우팅에서 제외한다.

**4. 트레이드오프**

| 방안 | 일관성 | 성능 영향 | 복잡도 |
|------|--------|----------|--------|
| Read-your-writes | 본인 데이터만 보장 | 낮음 | 중간 |
| 동기식 복제 | 강한 일관성 | 쓰기 지연 증가 | 낮음 |
| 캐시 활용 | 캐시 TTL 내 보장 | 추가 인프라 필요 | 중간 |
| 버전/타임스탬프 | 정밀한 제어 가능 | 로직 복잡 | 높음 |

</details>

---

## Q31 (중급)

> DynamoDB의 설계 원칙과 단일 테이블 설계(Single Table Design)를 설명하시오.

<details><summary><b>답안 보기</b></summary>

**1. DynamoDB 핵심 구성 요소**

| 요소 | 설명 |
|------|------|
| Partition Key (PK) | 해시 기반으로 데이터가 저장될 파티션을 결정하는 필수 키 |
| Sort Key (SK) | 같은 PK 내에서 데이터를 정렬하는 선택적 키 |
| GSI (Global Secondary Index) | PK/SK와 다른 속성으로 쿼리할 수 있는 글로벌 보조 인덱스 |
| LSI (Local Secondary Index) | 같은 PK에 대해 다른 정렬 기준을 제공하는 로컬 보조 인덱스 |

**2. 설계 원칙: "접근 패턴 먼저"**

- RDBMS처럼 ERD를 먼저 그리는 것이 아니라, **어떤 쿼리가 필요한지(접근 패턴)**를 먼저 정의한다.
- 모든 접근 패턴을 나열한 후, 이를 만족하도록 PK/SK/GSI를 설계한다.
- DynamoDB는 유연한 쿼리가 불가능하므로, 설계 시점에 모든 접근 패턴을 반영해야 한다.

**3. 단일 테이블 설계 (Single Table Design)**

하나의 테이블에 여러 엔티티(사용자, 주문, 상품 등)를 함께 저장하는 패턴이다.

```
PK              | SK              | 속성
----------------|-----------------|------------------
USER#u001       | PROFILE         | name, email
USER#u001       | ORDER#o001      | amount, status
USER#u001       | ORDER#o002      | amount, status
PRODUCT#p001    | DETAIL          | name, price
ORDER#o001      | PRODUCT#p001    | quantity
```

**(1) 장점**
- 관련 데이터를 하나의 쿼리로 조회 (PK = USER#u001 → 프로필 + 모든 주문)
- 테이블 수가 줄어 관리가 단순하다
- 프로비저닝된 용량을 효율적으로 사용한다

**(2) 단점**
- 설계 복잡도가 높고 직관적이지 않다
- 새로운 접근 패턴 추가 시 GSI 추가 또는 데이터 재구성이 필요할 수 있다

**4. GSI 오버로딩**

- GSI의 PK/SK에 여러 엔티티 타입의 속성을 매핑하여 하나의 GSI로 다양한 쿼리를 처리한다.
- 예: GSI1PK = `email` (사용자 조회), GSI1PK = `status` (주문 상태별 조회)

</details>

---

## Q32 (중급)

> 데이터베이스 인덱스의 동작 원리(B-Tree, LSM-Tree)를 설명하시오.

<details><summary><b>답안 보기</b></summary>

**1. B-Tree 인덱스**

**(1) 구조**
- 균형 잡힌 트리 구조로, 루트 → 브랜치 → 리프 노드로 구성된다.
- 리프 노드가 실제 데이터 포인터(또는 데이터 자체)를 보유한다.
- 모든 리프 노드는 같은 깊이에 위치하여 O(log N) 검색 성능을 보장한다.

**(2) 동작**
- 읽기: 루트에서 리프까지 트리를 순회하여 빠르게 검색한다.
- 쓰기: 해당 리프 노드를 찾아 제자리에서 업데이트(in-place update)한다.
- 범위 조회: 리프 노드가 연결 리스트로 연결되어 있어 순차 스캔이 효율적이다.

**(3) 특성**
- **읽기 최적화**: 데이터가 정렬되어 있어 검색, 범위 쿼리가 빠르다.
- 쓰기 시 랜덤 I/O가 발생하여 쓰기 성능이 상대적으로 느리다.
- **대표 사용처**: MySQL(InnoDB), PostgreSQL 등 대부분의 RDBMS

**2. LSM-Tree (Log-Structured Merge-Tree)**

**(1) 구조**
- 메모리의 MemTable과 디스크의 SSTable(Sorted String Table)로 구성된다.
- 쓰기가 먼저 WAL(Write-Ahead Log)과 MemTable에 기록되고, MemTable이 가득 차면 디스크로 플러시(Flush)된다.
- 백그라운드에서 Compaction을 수행하여 여러 SSTable을 병합한다.

**(2) 동작**
- 쓰기: MemTable에 순차적으로 기록 (순차 I/O → 매우 빠름)
- 읽기: MemTable → 최신 SSTable → 오래된 SSTable 순서로 검색한다. Bloom Filter로 불필요한 SSTable 검색을 줄인다.
- Compaction: 중복/삭제된 데이터를 제거하고 SSTable을 병합한다.

**(3) 특성**
- **쓰기 최적화**: 모든 쓰기가 순차 I/O로 처리되어 쓰기 처리량이 높다.
- 읽기 시 여러 SSTable을 확인해야 하므로 읽기 지연이 상대적으로 높다 (Read Amplification).
- Compaction 과정에서 I/O 부하가 발생할 수 있다 (Write Amplification).
- **대표 사용처**: Cassandra, RocksDB, LevelDB, HBase

**3. 비교 요약**

| 구분 | B-Tree | LSM-Tree |
|------|--------|----------|
| 최적화 방향 | 읽기 | 쓰기 |
| I/O 패턴 | 랜덤 I/O (쓰기) | 순차 I/O (쓰기) |
| 읽기 성능 | 빠름 (단일 트리 순회) | 상대적 느림 (다단계 검색) |
| 쓰기 성능 | 상대적 느림 | 빠름 |
| 공간 효율 | 높음 (in-place 업데이트) | 낮음 (Compaction 전 중복) |
| 적합 워크로드 | 읽기 중심 (OLTP) | 쓰기 중심 (로그, IoT, 시계열) |

</details>

---

## Q33 (중급)

> Connection Pool의 필요성과 적절한 크기 산정 방법을 설명하시오.

<details><summary><b>답안 보기</b></summary>

**1. Connection Pool의 필요성**

데이터베이스 연결(Connection)은 TCP 핸드셰이크, 인증, 세션 초기화 등의 과정이 필요하여 생성 비용이 높다. 매 요청마다 연결을 생성/해제하면 다음 문제가 발생한다.

- 연결 생성에 수십~수백 ms 소요 → 응답 지연 증가
- 동시 요청 급증 시 DB의 최대 연결 수를 초과 → 연결 거부
- 빈번한 연결/해제로 DB 리소스(메모리, CPU) 낭비

Connection Pool은 미리 일정 수의 연결을 생성하여 보관하고, 애플리케이션이 재사용하게 한다.

**2. 적절한 크기 산정**

**(1) HikariCP 공식 (경험적 가이드)**

```
pool_size = (core_count * 2) + effective_spindle_count
```

- `core_count`: DB 서버의 CPU 코어 수
- `effective_spindle_count`: 디스크 스핀들 수 (SSD의 경우 보통 1로 간주)
- 예: 4코어 DB 서버 → (4 * 2) + 1 = 9개 정도가 적정

이 공식은 DB 서버 기준이며, 이보다 과도하게 크게 설정하면 오히려 성능이 저하된다. 커넥션이 많으면 컨텍스트 스위칭, 캐시 미스, 락 경합이 증가하기 때문이다.

**(2) 애플리케이션 측 고려사항**
- 동시 처리 스레드 수 이상으로 풀 크기를 설정할 필요가 없다.
- 여러 애플리케이션 인스턴스가 하나의 DB를 공유하면 전체 풀 크기의 합이 DB의 `max_connections`를 초과하지 않아야 한다.

**3. RDS Proxy**

- AWS RDS Proxy는 애플리케이션과 DB 사이에서 Connection Pooling을 관리한다.
- Lambda처럼 짧은 수명의 연결이 대량 발생하는 환경에서 특히 효과적이다.
- 수천 개의 애플리케이션 연결을 소수의 DB 연결로 다중화(Multiplexing)한다.
- 페일오버 시 기존 연결을 유지하여 애플리케이션의 다운타임을 줄인다.

**4. 모니터링 지표**

| 지표 | 의미 |
|------|------|
| Active Connections | 현재 사용 중인 연결 수 |
| Idle Connections | 대기 중인 연결 수 |
| Wait Count / Wait Time | 풀에서 연결을 대기한 횟수/시간 |
| Timeout Count | 연결 대기 시간 초과 횟수 |

Wait Time이 증가하면 풀 크기를 늘리거나 쿼리를 최적화해야 한다.

</details>

---

## Q34 (고급)

> CQRS + Event Sourcing 패턴을 설명하고, 적합한 서비스를 서술하시오.

<details><summary><b>답안 보기</b></summary>

**1. CQRS (Command Query Responsibility Segregation)**

쓰기(Command)와 읽기(Query)의 모델과 저장소를 분리하는 아키텍처 패턴이다.

```
[Client] ─── 쓰기 명령 ──→ [Command Model] ──→ [Write DB]
                                                    │ 이벤트
                                                    ↓
[Client] ←── 조회 응답 ←── [Query Model]  ←── [Read DB / 뷰]
```

- Command Model: 비즈니스 로직과 유효성 검증을 담당한다.
- Query Model: 조회에 최적화된 비정규화된 뷰를 제공한다.
- 쓰기와 읽기를 각각 독립적으로 확장할 수 있다.

**2. Event Sourcing**

상태(State)를 직접 저장하는 대신, 상태 변경 이벤트를 순서대로 저장하는 패턴이다.

```
[이벤트 스토어]
  ┌─ OrderCreated { orderId: 1, items: [...] }
  ├─ PaymentReceived { orderId: 1, amount: 50000 }
  ├─ ItemShipped { orderId: 1, trackingNo: "..." }
  └─ OrderCompleted { orderId: 1 }

현재 상태 = 이벤트를 순서대로 리플레이(Replay)한 결과
```

- 모든 변경 이력이 보존되어 감사(Audit)와 디버깅이 용이하다.
- 특정 시점의 상태를 재구성(Time Travel)할 수 있다.
- 이벤트 리플레이로 Read Model을 재생성하거나 새로운 뷰를 추가할 수 있다.

**3. CQRS + Event Sourcing 결합**

- Command가 이벤트를 생성 → Event Store에 저장 → 이벤트가 Read Model을 업데이트
- 이벤트 스토어가 단일 진실 공급원(Single Source of Truth)이 된다.
- 읽기 모델은 이벤트를 구독하여 다양한 형태(RDB, Elasticsearch, 캐시)로 투영(Projection)한다.

**4. 적합한 서비스**

| 서비스 | 이유 |
|--------|------|
| 금융/결제 시스템 | 모든 거래 이력 추적, 감사 필수 |
| 전자상거래 주문 | 주문 상태 변경 이력 관리, 복잡한 워크플로우 |
| 예약 시스템 | 예약 변경/취소 이력, 충돌 해결 |
| 게임 (리플레이) | 이벤트 리플레이로 게임 재현 |
| IoT 이벤트 처리 | 대량 이벤트 수집, 다양한 뷰 생성 |

**5. 주의사항**
- 최종 일관성(Eventual Consistency)을 수용해야 한다.
- 이벤트 스키마 진화(Schema Evolution) 관리가 필요하다.
- 단순 CRUD 서비스에는 과도한 복잡성이므로, 도메인 복잡도가 높은 서비스에만 적용해야 한다.

</details>

---

## Q35 (고급)

> 분산 트랜잭션 처리 방법(2PC, SAGA)을 비교하고, MSA 환경에서의 선택 기준을 서술하시오.

<details><summary><b>답안 보기</b></summary>

**1. 2PC (Two-Phase Commit)**

분산 시스템에서 모든 참여자가 동일한 커밋/롤백 결정을 내리도록 보장하는 프로토콜이다.

```
[코디네이터]
    │
    ├── Phase 1 (Prepare): 모든 참여자에게 "커밋 가능?" 질의
    │     [참여자 A] → "Yes"
    │     [참여자 B] → "Yes"
    │
    └── Phase 2 (Commit): 모두 "Yes"이면 커밋 지시, 하나라도 "No"이면 롤백
          [참여자 A] → Commit
          [참여자 B] → Commit
```

- 장점: 강한 일관성(ACID) 보장
- 단점: 코디네이터가 SPOF, 참여자가 락을 유지하여 블로킹 발생, 지연시간 증가, 확장성 제한

**2. SAGA 패턴**

긴 트랜잭션을 로컬 트랜잭션의 연속으로 분해하고, 실패 시 보상 트랜잭션(Compensating Transaction)으로 롤백하는 패턴이다.

```
[주문 생성] → [결제 처리] → [재고 차감] → [배송 요청]
     ↑ 보상         ↑ 보상         ↑ 보상
[주문 취소] ← [결제 취소] ← [재고 복원]
```

**(1) Choreography 방식**
- 각 서비스가 이벤트를 발행하고 다음 서비스가 구독하여 처리한다.
- 장점: 중앙 조율자 불필요, 느슨한 결합
- 단점: 흐름 추적이 어렵고 순환 종속성 위험

**(2) Orchestration 방식**
- 중앙 오케스트레이터가 각 단계를 순서대로 호출한다.
- 장점: 흐름이 명확, 복잡한 워크플로우 관리 용이
- 단점: 오케스트레이터의 단일 장애 지점 가능성

**3. 비교**

| 구분 | 2PC | SAGA |
|------|-----|------|
| 일관성 | 강한 일관성 (ACID) | 최종 일관성 (Eventual) |
| 결합도 | 높음 (동기, 블로킹) | 낮음 (비동기, 논블로킹) |
| 확장성 | 제한적 | 높음 |
| 복잡도 | 프로토콜 자체는 단순 | 보상 트랜잭션 설계 복잡 |
| 장애 처리 | 코디네이터 SPOF | 보상 트랜잭션으로 복구 |
| 지연시간 | 높음 (락 유지) | 낮음 (로컬 트랜잭션) |

**4. MSA 환경에서의 선택 기준**

| 상황 | 선택 | 이유 |
|------|------|------|
| 서비스 간 강한 일관성 필수 | 2PC | 금융 정산 등 부분 완료 불가 |
| 서비스가 독립적으로 배포/확장 필요 | SAGA | 느슨한 결합으로 독립성 유지 |
| 고성능/고가용성 필요 | SAGA | 블로킹 없이 높은 처리량 |
| 트랜잭션 참여자가 많음 | SAGA | 2PC는 참여자 증가 시 성능 급감 |

MSA 환경에서는 서비스 자율성과 확장성을 위해 **SAGA를 기본 전략**으로 채택하고, 정말 강한 일관성이 필요한 극소수 케이스에만 2PC를 고려하는 것이 일반적이다.

</details>

---

## Q36 (고급)

> 대규모 데이터 마이그레이션(TB~PB) 전략을 서술하시오.

<details><summary><b>답안 보기</b></summary>

**1. 온라인 마이그레이션: AWS DMS (Database Migration Service)**

- 소스 DB에서 타겟 DB로 데이터를 지속적으로 복제하는 서비스이다.
- Full Load + CDC(Change Data Capture)로 초기 데이터를 복사한 후 실시간 변경분을 동기화한다.
- 동종(MySQL → MySQL) 및 이종(Oracle → PostgreSQL) 마이그레이션 모두 지원한다.
- SCT(Schema Conversion Tool)로 스키마를 자동 변환할 수 있다.

**장점**: 무중단 마이그레이션 가능, 검증 후 컷오버
**한계**: 네트워크 대역폭에 의존, TB 규모 이상에서 시간 소요 증가

**2. 오프라인 마이그레이션: Snowball / Snowmobile**

| 디바이스 | 용량 | 적합 규모 |
|---------|------|----------|
| Snowball Edge | 80TB | 수십 TB ~ 수백 TB |
| Snowmobile | 100PB | 수백 TB ~ 엑사바이트 |

- 물리적 디바이스에 데이터를 복사하여 AWS로 운송한다.
- 네트워크로 전송하면 수주~수개월 걸리는 규모에 적합하다.
- 판단 기준: 네트워크로 1주 이상 걸리면 Snowball 고려

**3. 하이브리드 전략 (대규모 마이그레이션의 실무)**

```
Phase 1: 히스토리 데이터 (PB급)
  → Snowball/Snowmobile로 물리 이동

Phase 2: 최근 데이터 (TB급)
  → DMS Full Load로 네트워크 전송

Phase 3: 실시간 변경분
  → DMS CDC로 지속 동기화

Phase 4: 검증 & 컷오버
  → 데이터 정합성 검증 후 트래픽 전환
```

**4. 마이그레이션 시 고려사항**

**(1) 데이터 검증**
- 행 수 비교, 체크섬 비교, 샘플링 비교를 병행한다.
- AWS DMS 데이터 검증 태스크를 활용한다.

**(2) 성능 최적화**
- 소스 DB 부하 최소화: 읽기 전용 Replica에서 추출
- 병렬 로드: 테이블/파티션 단위로 병렬 마이그레이션
- 인덱스 후생성: 타겟에서 데이터 로드 후 인덱스를 생성하면 속도가 향상된다.

**(3) 컷오버 전략**
- 블루/그린: 새 DB와 기존 DB를 동시 운영하다가 트래픽 전환
- 롤백 계획: 역방향 CDC를 설정하여 문제 시 원복 가능하게 준비

**(4) 암호화 및 보안**
- 전송 중 암호화(TLS), 저장 시 암호화(KMS)
- Snowball은 자체 암호화 제공

</details>

---

## Q37 (고급)

> 글로벌 서비스를 위한 데이터베이스 전략(Multi-Region)을 설명하시오.

<details><summary><b>답안 보기</b></summary>

**1. Multi-Region DB의 필요성**

- 글로벌 사용자에게 낮은 지연 시간을 제공 (가까운 리전에서 읽기/쓰기)
- 리전 장애 시에도 서비스를 지속하는 재해 복구(DR)
- 데이터 주권 규정 준수 (GDPR 등 특정 지역에 데이터 저장 요구)

**2. 주요 솔루션**

**(1) Amazon Aurora Global Database**
- 하나의 Primary 리전에서 쓰기, 최대 5개 Secondary 리전에 1초 미만의 지연으로 복제
- Secondary 리전은 읽기 전용이며, 장애 시 1분 이내에 Primary로 승격 가능
- 적합: 하나의 리전에서 쓰기가 집중되고 글로벌 읽기가 필요한 경우

**(2) DynamoDB Global Tables**
- 다중 리전에서 Active-Active 읽기/쓰기를 지원한다.
- 각 리전에서 독립적으로 쓰기가 가능하며, 마지막 쓰기 우선(Last Writer Wins)으로 충돌을 해결한다.
- 밀리초 단위의 글로벌 복제 지연
- 적합: 글로벌 Active-Active 쓰기가 필요하고 최종 일관성을 허용하는 경우

**(3) CockroachDB**
- 분산 SQL 데이터베이스로 글로벌 트랜잭션(Serializable Isolation)을 지원한다.
- 데이터를 지역별로 핀닝(Geo-Partitioning)하여 지연을 최소화한다.
- 적합: 글로벌 분산 환경에서도 강한 일관성이 필요한 경우

**3. 아키텍처 패턴**

| 패턴 | 쓰기 | 읽기 | 일관성 | 복잡도 |
|------|------|------|--------|--------|
| Single-Primary + Read Replica | 단일 리전 | 글로벌 | 강한 (쓰기) | 낮음 |
| Active-Active (Multi-Master) | 글로벌 | 글로벌 | 최종 일관성 | 높음 |
| Partitioned by Region | 각 리전 자체 데이터 | 각 리전 | 리전 내 강한 | 중간 |

**4. 설계 시 고려사항**

- **충돌 해결**: Active-Active에서 동일 데이터의 동시 쓰기 시 충돌 전략 (LWW, 애플리케이션 레벨 해결)
- **지연 vs 일관성**: 리전 간 복제 지연을 허용할 수 있는지, 강한 일관성이 필요한지 판단
- **데이터 분류**: 글로벌 데이터(사용자 인증)와 리전 로컬 데이터(주문)를 분류하여 전략을 다르게 적용
- **규정 준수**: GDPR 등 데이터 거주지 요건에 따라 특정 리전에 데이터 저장을 제한
- **비용**: 리전 간 데이터 전송 비용, 복제본 유지 비용을 고려

</details>

---

## Q38 (고급)

> 시계열 데이터베이스의 특성과 선택 기준을 설명하시오.

<details><summary><b>답안 보기</b></summary>

**1. 시계열 데이터의 특성**

- 타임스탬프를 기본 키/인덱스로 사용한다.
- 쓰기가 압도적으로 많고 (Append-only), 업데이트/삭제가 거의 없다.
- 최근 데이터에 대한 조회가 빈번하고, 오래된 데이터는 집계/다운샘플링 후 보관한다.
- 시간 범위 기반 쿼리와 집계(평균, 합계, 백분위수)가 핵심이다.

**2. 주요 시계열 데이터베이스**

| DB | 특성 | 적합 사용처 |
|----|------|-----------|
| InfluxDB | 자체 쿼리 언어(Flux/InfluxQL), 고성능 쓰기, 오픈소스 | IoT 센서, 애플리케이션 메트릭 |
| TimescaleDB | PostgreSQL 확장, 완전한 SQL 지원 | SQL 생태계 활용 필요 시, 기존 PostgreSQL 운영팀 |
| Amazon Timestream | 서버리스, 자동 계층화(최근→메모리, 과거→마그네틱) | AWS 환경, IoT Core/Kinesis 연동 |
| Prometheus | Pull 기반 메트릭 수집, PromQL | Kubernetes 모니터링, 인프라 메트릭 |

**3. 공통 최적화 기법**

**(1) 시간 기반 파티셔닝**
- 데이터를 시간 단위(일/주)로 파티셔닝하여, 오래된 파티션을 통째로 삭제하거나 저비용 스토리지로 이동한다.

**(2) 다운샘플링(Downsampling)**
- 오래된 데이터를 집계하여 해상도를 낮춘다.
- 예: 1초 간격 → 1주 후 1분 평균 → 1개월 후 1시간 평균

**(3) 압축**
- 시계열 특화 압축(Delta Encoding, Gorilla Compression)으로 저장 공간을 크게 절감한다.
- 연속된 타임스탬프의 차이값(delta)만 저장하는 방식이 대표적이다.

**(4) 보존 정책(Retention Policy)**
- 데이터 보존 기간을 설정하여 자동 만료/삭제한다.

**4. 선택 기준**

| 기준 | 고려사항 |
|------|---------|
| 쿼리 언어 | SQL 필요 → TimescaleDB, 전용 언어 허용 → InfluxDB |
| 운영 모델 | 서버리스 원함 → Timestream, 자체 운영 → InfluxDB/TimescaleDB |
| 에코시스템 | Kubernetes 모니터링 → Prometheus, AWS IoT → Timestream |
| 확장성 | 클러스터링 → InfluxDB Enterprise, TimescaleDB 멀티노드 |
| 기존 인프라 | PostgreSQL 운영팀 → TimescaleDB (학습 비용 최소화) |
| 장기 보관 | 자동 계층화 필요 → Timestream, S3 연동 → 범용 |

</details>
