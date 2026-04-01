# 데이터베이스 DR 전략 구현 예제

## 등장 배경

데이터베이스는 서비스에서 가장 복구가 어려운 구성 요소다. 웹/앱 서버는 상태가 없으므로(Stateless) 새 인스턴스를 기동하면 되지만, 데이터베이스는 **디스크에 저장된 데이터의 일관성을 유지하면서 복구**해야 하기 때문이다.

2020년 10월 Google Cloud의 Cloud SQL 장애에서는 복제 설정 오류로 인해 일부 고객의 데이터가 교차리전 복제본에 반영되지 않아 데이터 손실이 발생했다. 이 사례는 **DB 유형별로 적합한 DR 전략이 다르며, 복제 방식과 복제 지연을 정확히 이해해야 한다**는 교훈을 남겼다.

이 예제에서는 금융 서비스 플랫폼의 다양한 데이터베이스에 대해 각각 적합한 DR 전략을 구현한다.

---

## 시나리오

금융 서비스 플랫폼의 다양한 데이터베이스에 대해 각각 적합한 DR 전략을 구현한다.

---

## 1. 데이터베이스별 DR 전략 매핑

### 왜 DB마다 다른 전략이 필요한가?

DB마다 데이터의 비즈니스 중요도, 쓰기 패턴, 허용 가능한 손실량이 다르다. 거래 DB는 1건의 트랜잭션도 손실하면 안 되지만(RPO 0), 분석 DW는 24시간 전 데이터까지 복구해도 비즈니스에 큰 영향이 없다. 모든 DB에 동일한 DR을 적용하면 비용이 불필요하게 증가한다.

```
┌──────────────────────────────────────────────────────┐
│                     데이터베이스 DR 전략                │
├───────────────┬──────────┬──────────┬────────────────┤
│     DB        │   RPO    │   RTO    │   DR 전략       │
├───────────────┼──────────┼──────────┼────────────────┤
│ 거래 DB       │   0      │  < 1분   │ Aurora Global  │
│ (Aurora)      │          │          │ + Multi-AZ     │
├───────────────┼──────────┼──────────┼────────────────┤
│ 세션/캐시     │  수 초    │  < 1분   │ ElastiCache    │
│ (Redis)       │          │          │ Global DS      │
├───────────────┼──────────┼──────────┼────────────────┤
│ 이벤트 로그   │  < 1시간  │  < 1시간 │ DynamoDB       │
│ (DynamoDB)    │          │          │ Global Tables  │
├───────────────┼──────────┼──────────┼────────────────┤
│ 분석 DW       │  < 24시간 │  < 4시간 │ Redshift       │
│ (Redshift)    │          │          │ Snapshot + CRR │
└───────────────┴──────────┴──────────┴────────────────┘
```

---

## 2. Aurora Global Database 구현

### 왜 Aurora Global Database인가?

거래 DB는 RPO 0(데이터 손실 없음)을 요구한다. Aurora Global Database는 스토리지 레벨 복제를 사용하여 **복제 지연을 1초 미만**(일반적으로 100ms 미만)으로 유지한다. 일반 RDS Read Replica의 논리 복제(SQL 재생 방식)는 복제 지연이 수 초~수 분이지만, Aurora는 물리적 블록 단위 복제이므로 훨씬 빠르다.

### 아키텍처

```
서울 리전 (Primary)                  도쿄 리전 (Secondary)
┌────────────────────┐            ┌────────────────────┐
│ Aurora Cluster     │            │ Aurora Cluster     │
│ ┌───────────────┐  │  스토리지   │ ┌───────────────┐  │
│ │ Writer        │  │  레벨 복제  │ │ Reader        │  │
│ │ (r6g.2xlarge) │──┼───────────►│ │ (r6g.xlarge)  │  │
│ └───────────────┘  │  < 1초 지연 │ └───────────────┘  │
│ ┌───────────────┐  │            │                    │
│ │ Reader x2     │  │            │  장애 시:           │
│ └───────────────┘  │            │  → Writer로 승격    │
└────────────────────┘            └────────────────────┘
```

### Terraform 구성 핵심

```hcl
resource "aws_rds_global_cluster" "main" {
  global_cluster_identifier = "finance-global-db"
  engine                    = "aurora-mysql"
  engine_version            = "8.0.mysql_aurora.3.04.0"
  storage_encrypted         = true
}

# Primary Cluster (서울)
resource "aws_rds_cluster" "primary" {
  provider                  = aws.seoul
  cluster_identifier        = "finance-primary"
  global_cluster_identifier = aws_rds_global_cluster.main.id
  engine                    = "aurora-mysql"
  master_username           = "admin"
  master_password           = var.db_password
  backup_retention_period   = 35
  preferred_backup_window   = "18:00-19:00"  # KST 03:00
}

# Secondary Cluster (도쿄)
resource "aws_rds_cluster" "secondary" {
  provider                  = aws.tokyo
  cluster_identifier        = "finance-dr"
  global_cluster_identifier = aws_rds_global_cluster.main.id
  engine                    = "aurora-mysql"
}
```

### Failover 실행 (관리형)

두 가지 Failover 방식의 엔지니어링적 차이:

```bash
# 계획된 Failover (데이터 손실 없음, 약 1분)
# → 내부 동작: 복제 지연이 0이 될 때까지 대기 → Primary 쓰기 중지 → 역할 교체
aws rds failover-global-cluster \
  --global-cluster-identifier finance-global-db \
  --target-db-cluster-identifier finance-dr

# 비계획 Failover (긴급, RPO 수 초)
# → 내부 동작: Secondary를 Global Cluster에서 즉시 분리 → 독립 Writer로 승격
# → 복제 지연분(보통 < 1초) 데이터 손실 가능
aws rds remove-from-global-cluster \
  --global-cluster-identifier finance-global-db \
  --db-cluster-identifier finance-dr
# → Secondary가 독립 클러스터로 승격
```

---

## 3. DynamoDB Global Tables 구현

### 왜 DynamoDB Global Tables인가?

이벤트 로그는 양쪽 리전에서 동시에 쓰기가 발생할 수 있다(예: 서울에서 로그인 이벤트, 도쿄에서 결제 이벤트). DynamoDB Global Tables는 **다중 마스터(Multi-Master) 복제**를 지원하여 양쪽 모두에서 읽기/쓰기가 가능하고, Failover 절차가 별도로 필요 없다.

```
서울 리전                              도쿄 리전
┌──────────────────┐               ┌──────────────────┐
│ events-table     │◄── 양방향 ──►│ events-table     │
│ (Read/Write)     │    복제       │ (Read/Write)     │
│                  │   수 초 이내  │                  │
└──────────────────┘               └──────────────────┘

특징:
- 다중 마스터 (양쪽 모두 Read/Write 가능)
- Last-Writer-Wins 충돌 해결: 두 리전에서 같은 항목을 동시에 수정하면,
  타임스탬프가 더 늦은 쓰기가 최종 값이 된다. 먼저 쓴 데이터는 유실될 수 있으므로,
  충돌이 우려되는 경우 Conditional Write(조건부 쓰기: 특정 조건이 충족될 때만
  쓰기를 수행하는 DynamoDB 기능)를 사용해야 한다.
- 별도 Failover 절차 불필요 (자동)
```

---

## 4. Redshift 스냅샷 기반 DR

### 왜 스냅샷 기반인가?

분석 DW(Data Warehouse)는 RPO 24시간이 허용되므로 실시간 복제가 불필요하다. Redshift는 Aurora처럼 교차리전 실시간 복제를 지원하지 않으므로, 스냅샷(특정 시점의 클러스터 상태를 캡처한 것)을 교차리전으로 복사하는 방식이 적합하다.

```
서울 리전 (Primary)                    도쿄 리전 (DR)
┌──────────────────┐               ┌──────────────────┐
│ Redshift Cluster │               │   (대기)          │
│ 3 x ra3.xlplus   │               │                  │
└────────┬─────────┘               └──────────────────┘
         │
    자동 스냅샷 (8시간 간격)
         │
         ▼
┌──────────────────┐    교차리전    ┌──────────────────┐
│ S3 (서울)        │────복사────→ │ S3 (도쿄)        │
│ 스냅샷 저장       │              │ 스냅샷 사본       │
└──────────────────┘              └──────────────────┘

장애 시: 도쿄에서 스냅샷으로 클러스터 복원 (1~4시간)
         복원 시간은 클러스터 크기에 비례: 10TB 기준 약 2~4시간
```

---

## 5. DR 검증 쿼리

### 왜 정합성 검증이 필요한가?

복제가 정상적으로 동작하는지는 메트릭만으로 확인하기 어렵다. 복제 지연이 0이라고 표시되더라도 특정 테이블이나 행이 누락되어 있을 수 있다. 직접 데이터를 비교하여 검증해야 한다.

```sql
-- 서울/도쿄 Aurora 데이터 정합성 확인
-- 서울 (Primary)
SELECT COUNT(*) as row_count,
       MAX(updated_at) as latest_update,
       MD5(GROUP_CONCAT(id ORDER BY id)) as checksum
FROM transactions
WHERE created_at >= DATE_SUB(NOW(), INTERVAL 1 HOUR);

-- 도쿄 (Secondary) - 동일 쿼리 실행 후 결과 비교
-- row_count 차이: 복제 지연으로 인한 누락 행 수
-- latest_update 차이: RPO 실측치 (가장 최근 복제된 데이터의 시점 차이)
-- checksum 차이: 데이터 내용의 불일치 여부
```

---

## 6. 모니터링 대시보드

| 메트릭 | 정상 범위 | Warning | Critical |
|--------|----------|---------|----------|
| Aurora 복제 지연 | < 100ms | > 1초 | > 5초 |
| DynamoDB 복제 지연 | < 1초 | > 5초 | > 30초 |
| Redshift 스냅샷 경과시간 | < 8시간 | > 12시간 | > 24시간 |
| ElastiCache 복제 지연 | < 100ms | > 500ms | > 2초 |

> Warning/Critical 임계값 설정 근거: RPO 목표에서 역산한다. 예를 들어 Aurora의 RPO가 1분이면 복제 지연이 5초를 넘으면 이미 위험 신호이므로 Critical로 설정한다.

---

## 7. 클라우드별 DB DR 서비스 비교

| DB 유형 | AWS | GCP | Azure |
|---------|-----|-----|-------|
| 관계형 (교차리전 복제) | Aurora Global Database | Cloud Spanner (Multi-Region) | Azure SQL Geo-Replication |
| 관계형 (Multi-AZ HA) | RDS Multi-AZ | Cloud SQL HA | Azure SQL Zone-Redundant |
| 키-값 NoSQL | DynamoDB Global Tables | Firestore Multi-Region | Cosmos DB (Multi-Region Write) |
| 인메모리 캐시 | ElastiCache Global Datastore | Memorystore (Cross-Region) | Azure Cache for Redis Geo-Replication |
| 분석 DW | Redshift Snapshot CRR | BigQuery (Multi-Region Dataset) | Synapse Geo-Backup |

### 실무 팁

- Aurora Global Database의 **Managed Planned Failover**는 RPO 0을 보장하지만, 약 1~2분간 쓰기가 중단된다. 이는 복제 지연이 0이 될 때까지 대기하고 Writer 역할을 전환하는 데 걸리는 시간이다. 이 시간 동안의 쓰기 요청을 SQS 큐에 저장했다가 Failover 완료 후 재처리하는 큐잉 전략이 필요하다.
- DynamoDB Global Tables의 **Last-Writer-Wins**는 동시 쓰기 시 데이터 유실이 가능하다. 예를 들어 서울에서 잔액을 1000→800으로, 도쿄에서 동시에 1000→700으로 변경하면 최종 값이 800 또는 700 중 하나가 된다(올바른 값인 500이 아님). 충돌이 우려되는 경우 Conditional Write(조건부 쓰기)를 사용한다.
- Redshift 스냅샷 복원 시간은 클러스터 크기에 비례한다. 10TB 클러스터의 경우 복원에 2~4시간이 소요될 수 있다 (AWS 공식 문서 기준).

---

## 참고문헌

- [Aurora Global Database Failover 가이드](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-global-database-disaster-recovery.html)
- [DynamoDB Global Tables 설명서](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GlobalTables.html)
- [Google Cloud Spanner Multi-Region 구성](https://cloud.google.com/spanner/docs/instance-configurations#multi-region)
- [Azure SQL Database Geo-Replication](https://learn.microsoft.com/ko-kr/azure/azure-sql/database/active-geo-replication-overview)
