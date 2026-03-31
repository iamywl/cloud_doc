# 스토리지·데이터베이스 해설 (Q25–Q38)

> 관련 개념서: [데이터베이스 설계와 확장](../system_design/12_database.md) | [대용량 트래픽 처리](../system_design/06_large_scale_traffic.md) | [재해 복구](../system_design/14_disaster_recovery.md) | [클라우드 컴퓨팅 기초](../system_design/07_cloud_fundamentals.md)

---

## 1. 클라우드 스토리지 개념

### 1.1 S3 스토리지 클래스 체계 {#s3-storage-classes}

**[Q25 관련]**

S3는 접근 빈도와 검색 지연 요구에 따라 6+1개의 스토리지 클래스를 제공한다. 핵심은 **접근 빈도가 낮을수록 저장 비용은 낮지만 검색 비용과 최소 보관 기간이 증가**한다는 트레이드오프이다.

```
접근 빈도 높음 ←──────────────────────────→ 접근 빈도 낮음
  Standard → Standard-IA → One Zone-IA → Glacier Instant → Glacier Flexible → Deep Archive
  (즉시)     (즉시)         (즉시)        (밀리초)          (분~시간)           (12~48시간)

  저장 비용 높음 ←──────────────────────────→ 저장 비용 낮음
```

**비용 최적화의 핵심 도구:**

| 도구 | 역할 |
|------|------|
| Lifecycle Policy | 시간 경과에 따른 자동 클래스 전환 및 만료 삭제 |
| S3 Analytics | 접근 패턴 분석으로 최적 전환 시점 추천 |
| Intelligent-Tiering | 접근 패턴을 예측할 수 없는 데이터에 대한 자동 계층화 |
| S3 Inventory | 전체 객체 목록 감사로 불필요한 데이터 식별 |

> 참고: 클라우드 비용 최적화는 [클라우드 컴퓨팅 기초 - CAPEX/OPEX](../system_design/07_cloud_fundamentals.md)의 연장선에 있다.

---

## 2. 데이터베이스 기초 개념

### 2.1 RDBMS vs NoSQL {#rdbms-vs-nosql}

**[Q26 관련]** | 개념서: [데이터베이스 설계와 확장 - RDBMS vs NoSQL](../system_design/12_database.md#rdbms-vs-nosql)

세 가지 축에서 차이를 이해해야 한다:

1. **스키마**: RDBMS는 정형 스키마(DDL)로 데이터 무결성을 보장하고, NoSQL은 유연한 스키마로 빠른 개발과 스키마 진화를 지원한다.
2. **트랜잭션**: RDBMS는 ACID를 보장하고, NoSQL은 BASE 모델로 최종 일관성을 허용하며 가용성을 높인다.
3. **확장**: RDBMS는 수직 확장(Scale-Up)이 중심이고, NoSQL은 수평 확장(Scale-Out)에 유리하게 설계되어 있다.

NoSQL의 네 가지 유형은 각각 다른 데이터 모델과 접근 패턴에 최적화되어 있다:

| 유형 | 핵심 강점 | 대표 제품 |
|------|----------|----------|
| Key-Value | 초저지연 단순 조회 | Redis, DynamoDB |
| Document | 유연한 JSON 구조 | MongoDB, Couchbase |
| Column-Family | 대규모 분산 쓰기 | Cassandra, HBase |
| Graph | 관계 탐색 | Neo4j, Neptune |

실무에서는 **Polyglot Persistence**(데이터 특성별 DB 조합)가 일반적이다.

> 참고: DB 선택 가이드는 [데이터베이스 선택 가이드](../system_design/12_database.md)의 표를 참조한다.

### 2.2 Redis vs Memcached {#redis-vs-memcached}

**[Q27 관련]**

네 가지 핵심 차이:

| 축 | Redis | Memcached |
|----|-------|-----------|
| **자료구조** | String, List, Set, Sorted Set, Hash, Stream 등 | String만 |
| **영속성** | RDB/AOF로 디스크 저장 가능 | 순수 인메모리, 휘발성 |
| **복제** | Master-Replica, Sentinel, Cluster | 미지원 (클라이언트 샤딩만) |
| **스레딩** | 싱글 스레드 기반 (6.0+ I/O 멀티스레딩) | 멀티 스레드 |

Redis는 "데이터 구조 서버"로서 다양한 유즈케이스(캐싱, 큐, 리더보드, 세션, Pub/Sub)를 지원하며, Memcached는 단순 캐싱에 특화되어 있다. 신규 프로젝트에서는 대부분 Redis를 선택한다.

> 참고: 캐싱 전략은 [대용량 트래픽 처리](../system_design/06_large_scale_traffic.md)에서 다룬다.

---

## 3. 분산 데이터베이스 이론

### 3.1 CAP 정리 {#cap-theorem}

**[Q28 관련]** | 개념서: [데이터베이스 설계와 확장 - CAP 정리](../system_design/12_database.md#cap-정리)

분산 시스템에서 Consistency, Availability, Partition Tolerance 세 가지를 동시에 만족할 수 없다. 네트워크 분할(P)은 분산 환경에서 불가피하므로, 실질적인 선택은 **CP(일관성 우선) vs AP(가용성 우선)**이다.

**CP 시스템** (MongoDB, HBase):
- 네트워크 분할 시 일관성을 위해 일부 요청을 거부한다.
- 잘못된 데이터를 반환하는 것보다 오류를 반환하는 것이 안전한 경우에 적합 (금융, 재고).

**AP 시스템** (Cassandra, DynamoDB):
- 네트워크 분할 시에도 모든 노드가 응답하며, 분할 해소 후 데이터를 동기화한다.
- 서비스 중단보다 일시적 불일치가 허용되는 경우에 적합 (소셜 피드, 장바구니).

### 3.2 샤딩 전략과 샤딩 키 {#sharding}

**[Q29 관련]** | 개념서: [데이터베이스 설계와 확장 - 샤딩](../system_design/12_database.md#데이터베이스-확장-전략)

| 전략 | 원리 | 장점 | 단점 |
|------|------|------|------|
| 해시 샤딩 | `hash(key) % N` | 균등 분포 | 범위 쿼리 불가, 리샤딩 비용 |
| 범위 샤딩 | 키 범위로 분배 | 범위 조회 효율 | 핫스팟 위험 |
| 디렉토리 샤딩 | 룩업 테이블 관리 | 유연한 배치 | 룩업 테이블이 SPOF |
| Consistent Hashing | 해시 링 + 가상 노드 | 노드 추가/삭제 시 최소 재분배 | 구현 복잡 |

**샤딩 키 선택 5원칙**: 높은 카디널리티, 균등 분포, 쿼리 패턴 일치, 관련 데이터 Co-location, 불변성

> 참고: 샤딩의 상세 장단점과 도입 시 고려사항은 [데이터베이스 설계와 확장 - 문제 2](../system_design/12_database.md)를 참조한다.

### 3.3 Replication Lag 해결 {#replication-lag}

**[Q30 관련]**

Read Replica의 비동기 복제에서 발생하는 지연 문제를 해결하는 네 가지 패턴:

| 패턴 | 원리 | 트레이드오프 |
|------|------|------------|
| Read-your-writes | 본인이 쓴 데이터는 일정 시간 Primary에서 읽기 | Primary 부하 증가 |
| 동기식 복제 | Replica 반영 확인 후 커밋 | 쓰기 지연 증가 |
| 캐시 선행 기록 | 쓰기 시 캐시에도 동시 기록 | 캐시 인프라 추가 |
| 버전/타임스탬프 | 읽기 시 최소 버전을 만족하는 노드 선택 | 구현 복잡도 높음 |

AWS 환경에서는 **RDS Proxy**가 Replication Lag을 모니터링하여 지연이 큰 Replica를 자동으로 라우팅에서 제외한다.

> 참고: Read Replica는 [데이터베이스 확장 전략](../system_design/12_database.md#데이터베이스-확장-전략)에서 다루며, 고가용성 관점에서는 [고가용성 구축](../system_design/03_high_availability.md)을 참조한다.

---

## 4. 데이터베이스 설계와 내부 구조

### 4.1 DynamoDB 단일 테이블 설계 {#dynamodb-single-table}

**[Q31 관련]**

DynamoDB 설계의 핵심 원칙은 **"접근 패턴 먼저 정의, 그 다음 테이블 설계"**이다. RDBMS처럼 ERD를 먼저 그리고 쿼리를 나중에 작성하는 방식과 정반대이다.

**단일 테이블 설계(Single Table Design)**는 여러 엔티티를 하나의 테이블에 저장하여 관련 데이터를 하나의 Query 호출로 조회하는 패턴이다.

핵심 구성 요소:
- **PK(Partition Key)**: 데이터 분산의 기준. 높은 카디널리티 필요.
- **SK(Sort Key)**: 같은 PK 내 데이터 정렬. 다양한 엔티티 타입을 구분하는 데 활용.
- **GSI(Global Secondary Index)**: 다른 접근 패턴을 위한 보조 인덱스. GSI 오버로딩으로 하나의 GSI가 여러 쿼리를 처리.

> 참고: DynamoDB는 [CAP 정리](#cap-theorem)에서 AP 시스템에 해당하며, [샤딩](#sharding)에서 Consistent Hashing을 내부적으로 사용한다.

### 4.2 인덱스 동작 원리: B-Tree vs LSM-Tree {#index-internals}

**[Q32 관련]**

| 구분 | B-Tree | LSM-Tree |
|------|--------|----------|
| 최적화 | 읽기 | 쓰기 |
| 쓰기 방식 | In-place update (랜덤 I/O) | Append to MemTable (순차 I/O) |
| 읽기 방식 | 단일 트리 순회 (빠름) | MemTable + 다단계 SSTable 검색 |
| 공간 효율 | 높음 | Compaction 전 중복 존재 |
| 대표 DB | MySQL(InnoDB), PostgreSQL | Cassandra, RocksDB, LevelDB |
| 적합 워크로드 | OLTP (읽기 중심) | 로그, IoT, 시계열 (쓰기 중심) |

B-Tree는 정렬된 트리 구조로 O(log N) 검색을 보장하며, LSM-Tree는 모든 쓰기를 순차 I/O로 처리하여 쓰기 처리량을 극대화한다. LSM-Tree의 읽기 성능은 Bloom Filter로 보완한다.

### 4.3 Connection Pool과 크기 산정 {#connection-pool}

**[Q33 관련]**

DB 연결 생성 비용(TCP 핸드셰이크 + 인증 + 세션 초기화)이 높으므로 연결을 재사용하는 Connection Pool이 필수이다.

**HikariCP 경험적 공식:**
```
pool_size = (core_count * 2) + effective_spindle_count
```

- 예: 4코어 DB 서버 → 약 9~10개가 적정
- 풀이 너무 크면 컨텍스트 스위칭과 락 경합으로 오히려 성능 저하

**AWS 환경에서는 RDS Proxy**가 수천 개의 애플리케이션 연결을 소수의 DB 연결로 다중화하여 Lambda 등 짧은 수명 환경에서 특히 효과적이다.

> 참고: Connection Pool 고갈은 [대용량 트래픽 처리](../system_design/06_large_scale_traffic.md)에서 다루는 서킷 브레이커 패턴과 함께 고려해야 한다.

---

## 5. 고급 데이터 아키텍처 패턴

### 5.1 CQRS + Event Sourcing {#cqrs-event-sourcing}

**[Q34 관련]** | 개념서: [데이터베이스 설계와 확장 - CQRS](../system_design/12_database.md#데이터베이스-확장-전략)

**CQRS**는 쓰기(Command)와 읽기(Query)를 분리하여 각각 독립적으로 최적화하고 확장하는 패턴이다.

**Event Sourcing**은 현재 상태 대신 상태 변경 이벤트의 시퀀스를 저장하는 패턴이다. 현재 상태는 이벤트를 리플레이(Replay)하여 재구성한다.

둘을 결합하면:
- Command → Event 생성 → Event Store 저장 → Event 구독 → Read Model 투영(Projection)
- Event Store가 단일 진실 공급원(Single Source of Truth)
- 새로운 Read Model(뷰)을 이벤트 리플레이로 언제든 추가 가능

**적합한 서비스**: 금융/결제(감사 추적), 전자상거래 주문(복잡한 상태 머신), 예약 시스템, IoT 이벤트

**부적합한 경우**: 단순 CRUD 서비스에는 과도한 복잡성. 최종 일관성과 이벤트 스키마 진화 관리가 부담.

> 참고: Event Sourcing의 이벤트 스트림은 [CI/CD와 DevOps](../system_design/13_cicd_devops.md)에서 다루는 이벤트 기반 파이프라인 개념과 연결된다.

### 5.2 분산 트랜잭션: 2PC vs SAGA {#distributed-transactions}

**[Q35 관련]**

| 구분 | 2PC (Two-Phase Commit) | SAGA |
|------|----------------------|------|
| 일관성 | 강한 일관성 (ACID) | 최종 일관성 |
| 동작 방식 | Prepare → Commit/Rollback (동기, 블로킹) | 로컬 트랜잭션 체인 + 보상 트랜잭션 (비동기) |
| 장애 처리 | 코디네이터 SPOF | 보상 트랜잭션으로 복구 |
| 확장성 | 낮음 (참여자 증가 시 성능 급감) | 높음 |
| 결합도 | 높음 | 낮음 (느슨한 결합) |

**MSA 환경에서의 선택**: SAGA가 기본 전략이다. 서비스 자율성과 확장성을 위해 느슨한 결합이 필수이며, 2PC의 블로킹 특성은 MSA의 독립 배포/확장 원칙에 위배된다. 강한 일관성이 반드시 필요한 극소수 케이스에만 2PC를 고려한다.

SAGA의 두 가지 구현 방식:
- **Choreography**: 이벤트 기반, 느슨한 결합, 단순한 플로우에 적합
- **Orchestration**: 중앙 조율자, 복잡한 워크플로우에 적합

> 참고: MSA의 서비스 간 통신 패턴은 [컨테이너와 오케스트레이션](../system_design/11_container_orchestration.md)과 함께 이해해야 한다.

---

## 6. 대규모 데이터 운영

### 6.1 TB~PB 데이터 마이그레이션 {#data-migration}

**[Q36 관련]**

| 단계 | 방법 | 대상 규모 |
|------|------|----------|
| 히스토리 데이터 | Snowball / Snowmobile (물리 이동) | PB급 |
| 최근 데이터 | DMS Full Load (네트워크) | TB급 |
| 실시간 변경분 | DMS CDC (Change Data Capture) | 지속 동기화 |
| 검증 & 컷오버 | 데이터 정합성 확인 후 트래픽 전환 | - |

**핵심 판단 기준**: 네트워크로 전송 시 1주 이상 소요되면 물리적 이동(Snowball)을 병행한다.

**실무 주의사항**:
- 소스 DB 부하 최소화를 위해 Read Replica에서 추출
- 타겟 DB에 인덱스를 데이터 로드 후 생성 (로드 속도 향상)
- 역방향 CDC를 설정하여 롤백 가능하게 준비
- DMS 데이터 검증 태스크로 행 수/체크섬 비교

> 참고: 마이그레이션 전략은 [하이브리드 클라우드 전략 - 6R 마이그레이션](../system_design/05_hybrid_cloud.md)과 직접 연결된다. 컷오버 전략은 [재해 복구](../system_design/14_disaster_recovery.md)의 RTO/RPO 개념을 적용한다.

### 6.2 글로벌 Multi-Region 데이터베이스 {#multi-region-db}

**[Q37 관련]**

| 솔루션 | 쓰기 모델 | 일관성 | 적합 시나리오 |
|--------|----------|--------|-------------|
| Aurora Global Database | 단일 Primary 리전 | 강한 일관성 | 쓰기 집중 리전 + 글로벌 읽기 |
| DynamoDB Global Tables | Active-Active (모든 리전) | 최종 일관성 (LWW) | 글로벌 Active-Active |
| CockroachDB | 분산 트랜잭션 | Serializable | 글로벌 강한 일관성 |

설계 시 **데이터 분류**가 핵심이다:
- 글로벌 데이터(인증, 설정): 모든 리전에 복제
- 리전 로컬 데이터(주문, 로그): 해당 리전에만 저장
- 규정 준수 데이터(개인정보): GDPR 등에 따라 특정 리전에 제한

> 참고: Multi-Region 전략은 [고가용성 구축](../system_design/03_high_availability.md)의 Active-Active/Standby 개념과 [재해 복구 - Multi-Site](../system_design/14_disaster_recovery.md)의 연장선이다.

### 6.3 시계열 데이터베이스 {#time-series-db}

**[Q38 관련]**

시계열 데이터의 네 가지 핵심 특성:
1. 타임스탬프 기반 인덱스
2. Append-only (쓰기 집중, 업데이트/삭제 거의 없음)
3. 최근 데이터 조회 빈번, 오래된 데이터는 집계 후 보관
4. 시간 범위 쿼리와 집계 연산이 핵심

**선택 기준 매트릭스:**

| 요구사항 | 추천 DB |
|---------|---------|
| 완전한 SQL 지원 + PostgreSQL 생태계 | TimescaleDB |
| 최고 쓰기 성능 + 전용 쿼리 언어 허용 | InfluxDB |
| AWS 서버리스 + 자동 계층화 | Amazon Timestream |
| Kubernetes 모니터링 + PromQL | Prometheus |

공통 최적화 기법: 시간 기반 파티셔닝, 다운샘플링(Downsampling), 시계열 특화 압축(Delta/Gorilla), 보존 정책(Retention Policy)

> 참고: 시계열 DB는 [모니터링 시스템 구축](../system_design/01_monitoring.md)의 메트릭 수집/저장과 직접 연결된다. Prometheus는 해당 문서에서 상세히 다룬다.

---

## 개념 간 연결 지도

```
[S3 스토리지 클래스] ← 비용 최적화 → [클라우드 기초 (CAPEX/OPEX)]
         │
         ↓
[RDBMS vs NoSQL] ←→ [CAP 정리] ←→ [샤딩 전략]
         │                │              │
         ↓                ↓              ↓
   [인덱스 내부구조]   [Replication Lag]  [Consistent Hashing]
   (B-Tree/LSM-Tree)   [Read Replica]    [DynamoDB 설계]
         │                │
         ↓                ↓
   [Connection Pool] → [대용량 트래픽 처리]
         │
         ↓
[CQRS + Event Sourcing] ←→ [분산 트랜잭션 (2PC/SAGA)]
         │                         │
         ↓                         ↓
[데이터 마이그레이션] ← DR → [Multi-Region DB] → [고가용성]
         │
         ↓
   [시계열 DB] ←→ [모니터링]
```

---

## 관련 개념서 링크 모음

| 개념서 | 관련 문제 |
|--------|----------|
| [데이터베이스 설계와 확장](../system_design/12_database.md) | Q26, Q28, Q29, Q30, Q31, Q32, Q34 |
| [대용량 트래픽 처리](../system_design/06_large_scale_traffic.md) | Q27, Q33 |
| [고가용성 구축](../system_design/03_high_availability.md) | Q30, Q37 |
| [재해 복구](../system_design/14_disaster_recovery.md) | Q36, Q37 |
| [하이브리드 클라우드 전략](../system_design/05_hybrid_cloud.md) | Q36 |
| [모니터링 시스템 구축](../system_design/01_monitoring.md) | Q38 |
| [클라우드 컴퓨팅 기초](../system_design/07_cloud_fundamentals.md) | Q25 |
| [컨테이너와 오케스트레이션](../system_design/11_container_orchestration.md) | Q35 |
| [CI/CD와 DevOps](../system_design/13_cicd_devops.md) | Q34 |
