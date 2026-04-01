# NoSQL 데이터베이스

## 등장 배경

2000년대 중반, 웹 서비스의 규모가 급격히 성장하면서 기존 RDBMS의 한계가 드러났다. 소셜 네트워크, 검색 엔진, 전자상거래 등의 서비스는 수억 명의 사용자가 동시에 접속하며, 데이터 구조가 서비스마다 다르고, 초당 수십만 건의 쓰기를 처리해야 했다. RDBMS는 다음과 같은 이유로 이 요구를 충족하기 어려웠다:

1. **수직 확장의 한계**: RDBMS는 JOIN, 트랜잭션, 외래키 등의 기능이 단일 서버 내에서 동작하도록 설계되었다. 서버 사양을 높이는 수직 확장(Scale-Up)에는 물리적 한계가 있다.
2. **고정 스키마의 비유연성**: ALTER TABLE로 수억 행의 테이블 스키마를 변경하면 수 시간이 걸릴 수 있다. 빠르게 변화하는 서비스에 적합하지 않다.
3. **쓰기 확장의 어려움**: 읽기는 Read Replica로 분산할 수 있지만, 쓰기는 단일 Primary에 집중된다.

**NoSQL(Not Only SQL)**은 이러한 문제를 해결하기 위해 RDBMS의 일부 기능(JOIN, 강한 일관성, 고정 스키마)을 포기하는 대신, 수평 확장(Scale-Out), 유연한 스키마, 높은 쓰기 처리량을 제공하는 데이터베이스 범주다. Google의 Bigtable(2006), Amazon의 Dynamo(2007) 논문이 NoSQL 운동의 시발점이 되었다.

---

## 1. DynamoDB 핵심 아키텍처

### 왜 DynamoDB가 이런 구조인가

DynamoDB는 Amazon Dynamo 논문의 설계 원칙 -- "항상 쓸 수 있어야 한다(always writable)" -- 을 바탕으로 만들어졌다. 모든 데이터를 **파티션 키(Partition Key, PK)**의 해시값으로 분산 저장하여, 특정 서버에 부하가 집중되지 않도록 한다.

### 아키텍처 상세

```
[애플리케이션]
      │
      ▼
[DynamoDB API Endpoint]
      │
      ▼
┌───────────────────────────────────────┐
│  파티션 관리 (자동)                     │
│                                       │
│  [Partition 1]  [Partition 2]  [...]  │
│   PK hash→A~F   PK hash→G~M          │
│                                       │
│  각 파티션: 3개 AZ에 복제              │
│  파티션당: 3,000 RCU / 1,000 WCU      │
└───────────────────────────────────────┘
```

**파티션(Partition)**: DynamoDB의 물리적 저장 단위다. 각 파티션은 최대 10GB의 데이터를 저장하며, 3개의 AZ에 복제된다. 파티션 키의 해시값에 따라 데이터가 어떤 파티션에 저장될지 결정된다.

**RCU/WCU**: Read Capacity Unit / Write Capacity Unit. DynamoDB의 처리량 단위다. 1 RCU = 4KB 항목 1회 강한 일관성 읽기/초, 1 WCU = 1KB 항목 1회 쓰기/초. 각 파티션은 최대 3,000 RCU + 1,000 WCU를 처리할 수 있다.

## 2. 파티션키 설계 원칙

### 왜 파티션키 설계가 중요한가

DynamoDB의 성능은 파티션 간 트래픽 균등 분배에 달려 있다. 파티션키를 잘못 선택하면 특정 파티션에 트래픽이 집중되는 **핫 파티션(Hot Partition)** 문제가 발생하고, 해당 파티션의 3,000 RCU / 1,000 WCU 한도에 도달하여 throttling(요청 거부)이 발생한다.

| 원칙 | 설명 | 좋은 예 | 나쁜 예 |
|------|------|---------|---------|
| 높은 카디널리티 | 고유값이 많아야 여러 파티션에 균등 분산 | user_id (수백만) | status (active/inactive, 2개) |
| 균등 분포 | 트래픽이 특정 키에 쏠리지 않아야 함 | order_id | date (특정 날짜에 집중) |
| 쿼리 패턴 일치 | 주요 조회 조건과 파티션키가 일치해야 함 | tenant_id (SaaS 환경) | random UUID (범위 조회 불가) |

### 핫 파티션 해결 기법: Write Sharding

```
문제: PK = "2024-01-15" → 해당 날짜 파티션에 트래픽 집중

해결: Write Sharding (쓰기 분산)
  PK = "2024-01-15#" + random(0~9)
  → 10개 파티션으로 쓰기를 분산

  읽기 시 10개 파티션을 모두 쿼리하여 병합하는 과정:
  1. 애플리케이션이 PK = "2024-01-15#0" ~ "2024-01-15#9"까지
     10개의 Query 요청을 병렬로 발행한다
  2. 각 쿼리는 해당 파티션의 데이터를 반환한다
  3. 애플리케이션 레벨에서 10개 결과를 병합(merge)한다
  4. 정렬이 필요하면 Sort Key 기준으로 병합 정렬(merge sort)을 수행한다

  트레이드오프:
  - 쓰기 처리량: 1,000 WCU → 10,000 WCU (10배 향상)
  - 읽기 복잡도: Query 1회 → 10회 (10배 증가, 단 병렬 실행으로 지연은 유사)
  - 비용: 읽기 RCU 소비 10배 증가

해결 2: 복합키 설계
  PK = "USER#user123", SK = "ORDER#2024-01-15#order456"
  → 사용자별 파티션 분산 + Sort Key(SK)로 시간 범위 조회 가능
```

## 3. GSI / LSI 비교

**GSI(Global Secondary Index)**: 테이블의 파티션키/정렬키와 다른 속성으로 새로운 인덱스를 생성하는 기능이다. 내부적으로는 원본 테이블의 데이터를 새로운 키 구조로 복제한 별도의 테이블이 만들어진다.

**LSI(Local Secondary Index)**: 테이블과 같은 파티션키를 사용하되, 정렬키만 다른 인덱스다. 원본 테이블과 같은 파티션에 저장되므로 강한 일관성 읽기가 가능하다.

| 구분 | GSI (Global Secondary Index) | LSI (Local Secondary Index) |
|------|-----------------------------|-----------------------------|
| 파티션키 | 테이블과 **다른** PK 사용 가능 | 테이블과 **같은** PK |
| 정렬키 | 테이블과 다른 SK | 테이블과 **다른** SK |
| 생성 시점 | 언제든 추가/삭제 가능 | 테이블 생성 시에만 정의 가능 |
| 용량 제한 | 없음 | PK당 10GB (파티션 크기 제한) |
| 일관성 | 최종 일관성만 (비동기 복제) | 강한 일관성 가능 |
| RCU/WCU | 별도 프로비저닝 (추가 비용) | 테이블과 공유 |

### GSI 오버로딩 패턴

```
테이블: PK=EntityID, SK=SortKey, GSI1PK, GSI1SK

사용자 엔티티:  PK="USER#1", SK="PROFILE", GSI1PK="EMAIL#a@b.com"
주문 엔티티:    PK="USER#1", SK="ORDER#001", GSI1PK="STATUS#SHIPPED"

→ 하나의 GSI로 이메일 검색과 상태별 조회를 모두 처리
→ GSI 수를 최소화하여 비용을 절감하는 Single Table Design 기법
```

## 4. DocumentDB (MongoDB 호환)

### 왜 DocumentDB가 별도로 필요한가

DynamoDB는 파티션키 기반의 단순한 접근 패턴에 최적화되어 있다. 반면, 복잡한 조건 쿼리(중첩 JSON 필드 검색, 배열 내 요소 필터링)나 집계 파이프라인(GROUP BY, SUM, AVG 등)이 필요한 워크로드에는 적합하지 않다. DocumentDB는 MongoDB의 풍부한 쿼리 언어를 사용할 수 있는 관리형 서비스다.

| 항목 | DynamoDB | DocumentDB |
|------|----------|------------|
| 데이터 모델 | Key-Value / Document | Document (JSON) |
| 쿼리 | PK/SK 기반, 제한적 필터 | MongoDB 쿼리 언어 (풍부한 집계) |
| 스키마 | 유연 (속성별 타입 혼재) | 유연 (JSON 구조) |
| 확장 | 자동 파티셔닝 (수평 확장) | 최대 15 읽기 복제본 (수직+읽기 확장) |
| 트랜잭션 | TransactWriteItems (25개 항목) | 다중 문서 ACID 트랜잭션 |
| 적합 용도 | 초대규모, 단순 접근 패턴 | 복잡한 쿼리, MongoDB 마이그레이션 |

## 5. Redis / ElastiCache

### 왜 인메모리 DB가 필요한가

디스크 기반 DB의 읽기 지연은 일반적으로 1~10ms다. 세션 관리, 실시간 리더보드, 분산 락처럼 서브밀리초(< 1ms) 지연이 필요한 워크로드에는 DRAM(Dynamic Random Access Memory, 주기억장치)에 데이터를 저장하는 인메모리 DB가 필요하다. Redis는 오픈소스 인메모리 데이터 구조 서버이며, ElastiCache는 AWS의 Redis/Memcached 관리형 서비스다.

### Redis 핵심 자료구조와 용도

| 자료구조 | 내부 구현 | 용도 | 예시 |
|---------|----------|------|------|
| String | SDS(Simple Dynamic String) | 캐싱, 카운터 | 세션, 페이지 뷰 수 |
| Hash | Ziplist (작을 때) / Hashtable (클 때) | 객체 저장 | 사용자 프로필 |
| List | Quicklist (압축 연결 리스트) | 큐, 최근 활동 | 작업 큐, 뉴스피드 |
| Set | Hashtable | 고유 집합, 관계 | 태그, 좋아요 사용자 |
| Sorted Set | Skip List + Hashtable | 랭킹, 스코어보드 | 리더보드, 타임라인 |
| Stream | Radix Tree | 이벤트 스트리밍 | 로그, 메시지 큐 |

### ElastiCache 클러스터 모드

```
클러스터 모드 비활성화:
  [Primary] ──→ [Replica 1]
             ──→ [Replica 2]
  단일 샤드, 최대 5 복제본
  데이터 용량 = 단일 노드 메모리 (최대 ~400GB)

클러스터 모드 활성화:
  [Shard 1: Primary + Replicas] ← 해시 슬롯 0~5460
  [Shard 2: Primary + Replicas] ← 해시 슬롯 5461~10922
  [Shard 3: Primary + Replicas] ← 해시 슬롯 10923~16383
  최대 500 노드, 수평 확장 가능
```

**해시 슬롯(Hash Slot)**: Redis Cluster는 키 공간을 16,384개의 슬롯으로 나눈다. 키의 CRC16 해시값을 16384로 나눈 나머지가 해당 키의 슬롯 번호다. 각 샤드가 슬롯 범위를 담당하므로, 샤드를 추가하면 일부 슬롯만 이동하여 재분배가 최소화된다.

## 6. NoSQL 선택 가이드

| 요구사항 | 추천 DB | 이유 |
|---------|---------|------|
| 밀리초 지연, 초대규모 서버리스 | DynamoDB | 자동 파티셔닝, 서버리스 완전 관리 |
| 복잡한 JSON 쿼리, 집계 파이프라인 | DocumentDB | MongoDB 호환 쿼리 언어 |
| 서브밀리초 캐싱, 세션, 리더보드 | ElastiCache (Redis) | DRAM 기반 인메모리 |
| 대규모 분산 쓰기 (IoT, 로그) | Keyspaces (Cassandra 호환) | 쓰기 최적화 LSM-Tree 구조 |
| 관계 탐색 (소셜, 추천, 사기탐지) | Neptune (그래프) | 그래프 순회 알고리즘 네이티브 지원 |
| 원장/감사 (불변 이력) | QLDB | 암호학적 검증 가능한 변경 이력 |

## 7. DynamoDB 비용 최적화

| 용량 모드 | 특징 | 적합 상황 |
|----------|------|----------|
| 프로비저닝 | WCU/RCU 사전 설정, Reserved Capacity 적용 가능 | 예측 가능한 트래픽 (Reserved 적용 시 최대 77% 절감) |
| 온디맨드 | 요청당 과금, 자동 확장 | 불규칙한 트래픽, 신규 서비스 (트래픽 패턴 파악 전) |

- **DAX (DynamoDB Accelerator)**: DynamoDB 전용 인메모리 캐시 계층. 읽기 지연을 밀리초에서 마이크로초로 줄인다. DynamoDB API와 호환되므로 애플리케이션 코드 변경이 최소화된다.
- **TTL(Time To Live)**: 항목에 만료 시간을 설정하면 DynamoDB가 자동으로 삭제한다. 삭제에 대한 WCU 비용이 발생하지 않는다.
- **글로벌 테이블**: 멀티리전 Active-Active 복제. 각 리전의 테이블에 독립적으로 읽기/쓰기가 가능하며, 변경사항이 다른 리전으로 자동 전파된다.

## 8. 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| Key-Value / Document | DynamoDB | Firestore / Bigtable | Cosmos DB |
| Document (MongoDB 호환) | DocumentDB | MongoDB Atlas (GCP) | Cosmos DB (MongoDB API) |
| 인메모리 캐시 | ElastiCache | Memorystore | Azure Cache for Redis |
| 그래프 DB | Neptune | - | Cosmos DB (Gremlin API) |
| Wide-Column | Keyspaces (Cassandra) | Bigtable | Cosmos DB (Cassandra API) |

## 주의사항

- **DynamoDB 온디맨드 비용**: 트래픽이 예측 가능하면 프로비저닝 + Reserved Capacity가 최대 77% 저렴하다 (AWS 공식 가격 비교 기준). 서비스 초기에 온디맨드로 시작하여 트래픽 패턴을 파악한 후, 프로비저닝으로 전환하는 것이 일반적이다.
- **GSI 비용**: GSI는 별도 WCU/RCU를 소비한다. 원본 테이블에 쓸 때마다 GSI에도 복제 쓰기가 발생하므로, GSI 수가 늘어날수록 쓰기 비용이 선형으로 증가한다. Single Table Design으로 GSI 수를 최소화하는 것이 권장된다.
- **Redis 메모리 관리**: `maxmemory-policy`를 반드시 설정해야 한다. 기본값 `noeviction`은 메모리가 가득 차면 모든 쓰기를 거부한다. 캐시 용도로 사용할 경우 `allkeys-lru`(가장 오래 사용되지 않은 키를 제거)가 일반적이다.

---

## 참고문헌 (References)

- [Amazon DynamoDB 공식 문서](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/)
- [DynamoDB 모범 사례 - 파티션키 설계](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html)
- [Amazon Dynamo 논문 (2007)](https://www.allthingsdistributed.com/files/amazon-dynamo-sosp2007.pdf)
- [Redis 공식 문서](https://redis.io/docs/)
- [Amazon ElastiCache 공식 문서](https://docs.aws.amazon.com/AmazonElastiCache/latest/red-ug/)
- [Google Cloud Firestore 문서](https://cloud.google.com/firestore/docs)
