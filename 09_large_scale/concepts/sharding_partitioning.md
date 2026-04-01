# 샤딩과 파티셔닝 (Sharding & Partitioning)

## 등장 배경

서비스가 성장하면 단일 데이터베이스 서버의 한계에 직면한다. 데이터가 수억 건으로 늘어나면 테이블 스캔이 느려지고, 쓰기 요청이 초당 수천 건을 넘으면 단일 서버의 디스크 I/O와 CPU가 한계에 도달한다. 읽기 부하는 Read Replica(읽기 전용 복제본)를 추가하여 분산할 수 있지만, **쓰기 부하와 데이터 크기 문제는 단일 서버로는 해결할 수 없다.**

이 문제를 해결하기 위해 **데이터를 여러 서버에 분산 저장하는 샤딩(Sharding)**이 등장했다. 각 서버(샤드)가 전체 데이터의 일부만 담당하므로, 샤드를 추가할수록 저장 용량과 쓰기 처리량을 늘릴 수 있다.

---

## 1. 수직 분할 vs 수평 분할 (What)

데이터를 분할하는 방식은 크게 두 가지이다.

**수직 분할(Vertical Partitioning)**: 하나의 테이블을 **컬럼 단위**로 나눈다. 자주 접근하는 컬럼과 드물게 접근하는 컬럼을 분리한다.
```
users 테이블 → users_core (id, name, email)       ← 매 요청마다 조회
             → users_profile (id, bio, avatar, address) ← 프로필 페이지에서만 조회
```

**수평 분할(Horizontal Partitioning / Sharding)**: 하나의 테이블을 **행(row) 단위**로 나눈다. 각 샤드가 전체 행의 일부를 담당한다.
```
users 테이블 → Shard 1 (user_id 1~100만)
             → Shard 2 (user_id 100만~200만)
             → Shard 3 (user_id 200만~300만)
```

| 구분 | 수직 분할 | 수평 분할 (샤딩) |
|------|----------|----------------|
| 분할 기준 | 컬럼 단위 | 행(row) 단위 |
| 확장성 | 제한적 (컬럼 수에 한계) | 샤드 추가로 무제한 확장 가능 |
| 복잡도 | 낮음 (조인만 추가) | 높음 (라우팅, 크로스 샤드 조인 문제) |
| 적합 시점 | 초기 최적화, 테이블 크기 줄이기 | 단일 DB로 감당할 수 없는 데이터/트래픽 규모 |

---

## 2. 샤딩 전략 (How)

### 범위 기반 샤딩 (Range-Based)

샤딩 키(Shard Key, 데이터를 어느 샤드에 배치할지 결정하는 컬럼)의 값 범위로 분할한다.

```
user_id 1~100만       → Shard A
user_id 100만~200만    → Shard B
user_id 200만~300만    → Shard C
```

| 장점 | 단점 |
|------|------|
| 범위 쿼리(`WHERE user_id BETWEEN 50만 AND 80만`)가 단일 샤드에서 효율적으로 처리됨 | **핫스팟(Hotspot) 발생 가능**: 최신 user_id가 Shard C에 집중되어 쓰기 부하가 편중됨 |
| 구현이 단순하고 직관적 | 시간이 지나면 샤드 간 데이터 크기 불균형이 커짐 |

### 해시 기반 샤딩 (Hash-Based)

샤딩 키에 해시 함수를 적용하여 샤드를 결정한다.

```
shard = hash(user_id) % N

hash(123) % 4 = 3 → Shard 3
hash(456) % 4 = 0 → Shard 0
```

| 장점 | 단점 |
|------|------|
| 해시 함수가 값을 균등 분배하므로 핫스팟이 발생하지 않음 | 범위 쿼리 불가. `WHERE user_id BETWEEN ...`는 모든 샤드를 스캔해야 함 |
| | **샤드 추가 시 대규모 리밸런싱**: N이 4→5로 바뀌면 `hash(key) % 4`와 `hash(key) % 5`의 결과가 대부분 달라져, 약 80%의 키가 다른 샤드로 이동해야 한다 |

### 디렉토리 기반 샤딩

별도의 **Lookup Table(조회 테이블)**에 "키 → 샤드" 매핑을 저장한다.

```
┌──────────────────┐
│ Lookup Table     │
│ user_id → shard  │
│ 123    → Shard A │
│ 456    → Shard B │
└──────────────────┘
```

| 장점 | 단점 |
|------|------|
| 유연한 매핑. 특정 키를 임의의 샤드로 배치 가능 | Lookup Table 자체가 SPOF(Single Point of Failure, 단일 장애점)가 됨 |
| 리밸런싱 시 Lookup Table만 수정하면 됨 | 모든 쿼리에 Lookup Table 조회가 추가됨 |

### 리스트 기반 샤딩

이산값(구분이 명확한 값)을 기준으로 분할한다.

```
region = "KR" → Shard Korea
region = "US" → Shard US
region = "EU" → Shard EU
```

지역, 카테고리 등 이산값 기반으로 분할할 때 적합하다. 데이터 규제(GDPR 등)에 의해 특정 지역 데이터를 해당 지역 서버에 저장해야 할 때도 사용된다.

---

## 3. Consistent Hashing

### 왜 필요한가?

일반 해시 기반 샤딩(`hash(key) % N`)의 치명적 문제는 **샤드 추가/제거 시 거의 모든 데이터가 재배치**된다는 점이다. 4대 → 5대로 확장하면 약 80%의 키 위치가 변경되어, 대규모 데이터 마이그레이션이 필요하다.

**Consistent Hashing**은 이 문제를 해결한다. 샤드 추가/제거 시 **전체 데이터의 약 1/N만 이동**하면 된다.

### 동작 원리

데이터 키와 노드를 **동일한 해시 링(hash ring, 0 ~ 2^32 범위의 원형 공간)**에 배치한다. 각 키는 해시 링에서 시계 방향으로 가장 가까운 노드에 저장된다.

```
해시 링 (0 ~ 2^32):

        Node A (위치: 0)
       /          \
  Node D (270)    Node B (90)
       \          /
        Node C (180)

key1 → hash = 45 → 시계방향으로 가장 가까운 노드 = Node B
key2 → hash = 200 → 시계방향으로 가장 가까운 노드 = Node D

Node E를 위치 135에 추가하면:
  → 기존에 Node C(180)가 담당하던 키 중 90~135 범위의 키만 Node E로 이동
  → Node A, B, D가 담당하는 키는 전혀 영향 없음
```

### 가상 노드 (Virtual Nodes) - 왜 필요하고 어떻게 동작하는가?

물리 노드 3개를 해시 링에 배치하면, 노드 간 간격이 불균등해질 수 있다. 예를 들어 Node A가 해시 링의 60%를 담당하고, Node B와 C가 각각 20%만 담당하면 데이터가 A에 집중된다. 또한 노드 하나가 제거되면 그 노드가 담당하던 모든 키가 인접 노드 하나에 몰린다.

**가상 노드**는 하나의 물리 노드를 해시 링 위의 여러 지점에 배치하는 기법이다.

```
물리 노드 3개 × 가상 노드 100개 = 해시 링 위에 300개 지점

NodeA-v1(10), NodeA-v2(80), NodeA-v3(150), ...
NodeB-v1(30), NodeB-v2(95), NodeB-v3(170), ...
NodeC-v1(50), NodeC-v2(110), NodeC-v3(200), ...

효과:
1. 데이터 분포 균등화: 300개 지점이 링에 분산되므로, 각 물리 노드가 담당하는 
   범위가 전체의 약 1/3에 수렴한다
2. 노드별 성능 차이 반영: 고사양 노드에 더 많은 가상 노드를 할당하면
   자연스럽게 더 많은 데이터를 처리하게 된다
3. 노드 제거 시 부하 분산: 한 노드가 제거되면 그 노드의 가상 노드들이 사라지고,
   각 가상 노드가 담당하던 키는 해시 링 위의 다음 노드(서로 다른 물리 노드)에 분산된다
```

---

## 4. 샤딩의 도전 과제

### 크로스 샤드 쿼리

크로스 샤드 쿼리(Cross-shard Query)란 여러 샤드에 분산된 데이터를 결합해야 하는 쿼리이다. **이것이 샤딩의 가장 큰 비용이다.**

```
문제: SELECT * FROM orders JOIN users ON orders.user_id = users.id
  → users는 user_id 기반 Shard A에, orders는 order_id 기반 Shard B에 분산

왜 심각한가:
  1. 네트워크 비용: 여러 샤드에 쿼리를 보내고 결과를 수집해야 한다
  2. 지연 시간 증가: 가장 느린 샤드의 응답을 기다려야 한다 (tail latency)
  3. 정렬/집계 복잡도: 각 샤드 결과를 애플리케이션에서 병합해야 한다
  4. 트랜잭션 불가: 여러 샤드에 걸친 ACID 트랜잭션은 지원되지 않거나 
     2PC(Two-Phase Commit)로 인해 성능이 크게 저하된다

해결:
  1. 같은 샤드 키 사용: users와 orders 모두 user_id로 샤딩하면 
     같은 사용자의 데이터가 같은 샤드에 위치한다
  2. 비정규화: orders 테이블에 user_name 등 필요한 정보를 중복 저장하여 
     JOIN 자체를 없앤다
  3. 애플리케이션 레벨 조인: 각 샤드에서 데이터를 가져와 애플리케이션에서 병합한다
```

### 글로벌 유니크 ID

여러 샤드에서 동시에 데이터를 생성할 때, 전체적으로 고유한 ID를 보장해야 한다.

| 방식 | 설명 | 순서 보장 |
|------|------|----------|
| UUID v4 | 128비트 랜덤 값. 충돌 확률은 약 10^-18 수준으로 실질적으로 0 | X (랜덤이므로 정렬 불가) |
| Snowflake ID | 64비트: 41비트 타임스탬프 + 10비트 머신ID + 12비트 시퀀스. Twitter에서 설계 | O (타임스탬프 기반 대략적 정렬) |
| DB Sequence | 별도 시퀀스 서버에서 순차 발급 | O (단, 시퀀스 서버가 SPOF) |
| ULID | UUID와 호환되면서 타임스탬프를 앞에 배치하여 정렬 가능 | O |

### 리밸런싱

샤드를 추가할 때 기존 데이터를 새 샤드로 이동해야 한다. 서비스 중단 없이 진행하는 절차는 다음과 같다.

```
1. 새 샤드 준비 (인프라 프로비저닝)
2. 이중 쓰기 시작 (기존 샤드 + 신규 샤드에 동시에 쓰기)
3. 기존 데이터를 신규 샤드로 백그라운드 마이그레이션
4. 읽기 라우팅을 신규 샤드로 전환
5. 이중 쓰기 중단, 기존 샤드에서 이전 데이터 삭제
```

---

## 5. 클라우드 네이티브 샤딩

| 서비스 | 파티셔닝 방식 | 특징 |
|--------|-------------|------|
| **DynamoDB** | 파티션 키 기반 자동 분할 | 완전 관리형. 파티션 키 설계가 곧 성능 설계 |
| **Aurora** | Read Replica 분산 | 쓰기는 단일 노드, 읽기만 분산. 샤딩 없이 읽기 확장 |
| **Vitess** | MySQL 샤딩 미들웨어 | YouTube에서 사용. Kubernetes 네이티브 |
| **CockroachDB** | 자동 Range 분할 | 분산 SQL. 데이터가 특정 범위를 초과하면 자동으로 분할 및 리밸런싱 |
| **MongoDB** | 샤드 키 기반 자동 분할 | 해시 샤딩/범위 샤딩 모두 지원 |

---

## 6. 샤딩 도입 판단 기준

샤딩은 운영 복잡도를 크게 높이므로, 다른 방법을 먼저 검토해야 한다.

```
샤딩 전 먼저 검토:
  1. 읽기 부하 → Read Replica 추가 (읽기 분산)
  2. 쓰기 부하 → 캐싱(Write-Behind), 비동기 처리(메시지 큐)
  3. 데이터 크기 → 오래된 데이터 아카이빙, 테이블 파티셔닝
  4. 위 방법으로 해결 불가 → 샤딩 도입

샤딩은 최후의 수단이다. 크로스 샤드 쿼리, 분산 트랜잭션, 리밸런싱 등
운영 복잡도가 크게 증가한다.
```

---

## 주의사항

- 샤드 키 선택이 가장 중요하다. 카디널리티(Cardinality, 고유 값의 수)가 낮은 키(예: 국가 코드 = 약 200개)를 샤드 키로 사용하면 데이터 편중이 심해진다. 높은 카디널리티와 균등 분포를 갖는 키(예: user_id)를 선택하라.
- DynamoDB의 파티션 키 설계 시 핫 파티션을 피하려면 Write Sharding(키에 랜덤 접미사 추가)을 고려하라. 단, 읽기 시 Scatter-Gather(모든 접미사 변형에 대해 쿼리 후 병합)가 필요해진다.
- 크로스 샤드 JOIN이 필요한 쿼리는 애플리케이션 레벨에서 처리하거나, CQRS(Command Query Responsibility Segregation, 쓰기/읽기 모델을 분리하는 패턴) 패턴으로 읽기 전용 비정규화 뷰를 구성하라.

### 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 자동 파티셔닝 DB | DynamoDB | Cloud Spanner / Bigtable | Cosmos DB |
| 관리형 MySQL 샤딩 | Aurora | Cloud SQL | Azure SQL Hyperscale |
| 분산 SQL | Aurora Limitless | Cloud Spanner | Cosmos DB (PostgreSQL) |

---

## 참고문헌

- [AWS DynamoDB Partition Key Design](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html)
- [Google Cloud Spanner Schema Design](https://cloud.google.com/spanner/docs/schema-design)
- [Vitess - Scalable MySQL Sharding](https://vitess.io/docs/)
- [Martin Fowler - Database Sharding](https://martinfowler.com/articles/patterns-of-distributed-systems/fixed-partitions.html)
- [Twitter Snowflake ID (GitHub)](https://github.com/twitter-archive/snowflake)
