# 관계형 데이터베이스 (RDS / Aurora)

## 등장 배경

클라우드 이전에는 데이터베이스를 운영하려면 서버 하드웨어 구매, OS 설치, DB 엔진 설치, 패치 적용, 백업 스크립트 작성, 복제 구성, 모니터링 설정 등을 직접 수행해야 했다. 이 작업은 DBA(Database Administrator) 전문 인력이 필요했고, 장애 복구에 수 시간이 걸리기도 했다.

**관리형 관계형 데이터베이스 서비스(Managed RDBMS)**는 이러한 운영 부담을 클라우드 제공자가 대신 처리하는 서비스다. AWS RDS(Relational Database Service)는 2009년에 출시되었으며, MySQL, PostgreSQL, Oracle, SQL Server 등의 엔진을 지원한다. Aurora는 2014년에 출시된 AWS 자체 설계 엔진으로, MySQL/PostgreSQL과 호환되면서 스토리지 계층을 클라우드에 최적화하여 성능과 가용성을 대폭 개선했다.

---

## 1. RDS 핵심 아키텍처

### 왜 이런 구조인가

운영 DB에는 세 가지 핵심 요구사항이 있다: (1) 장애 발생 시 자동 복구(고가용성), (2) 읽기 트래픽 증가에 대응(읽기 확장), (3) 대량의 애플리케이션 연결 관리(연결 효율). RDS 아키텍처는 이 세 가지를 각각 Multi-AZ, Read Replica, RDS Proxy로 해결한다.

### 전체 구조

```
[애플리케이션]
      │
      ▼
[RDS Proxy] ─── 연결 풀링 + 장애 조치
      │
      ▼
┌─────────────────────────────────┐
│  Primary Instance (AZ-a)        │
│  [쓰기 + 읽기]                  │
│      │                          │
│      ├── 동기 복제 ──→ Standby (AZ-b)  ← Multi-AZ
│      │                                    (자동 장애 조치)
│      ├── 비동기 복제 ──→ Read Replica 1
│      └── 비동기 복제 ──→ Read Replica 2
│                              (읽기 분산, 최대 15개)
└─────────────────────────────────┘
```

### RDS Proxy: 왜 필요한가

RDS Proxy는 애플리케이션과 DB 사이에 위치하는 **연결 다중화(multiplexing) 계층**이다. 특히 AWS Lambda와 같은 서버리스 환경에서 필수적인데, 그 이유는 다음과 같다:

1. **Lambda 동시 연결 폭주 문제**: Lambda 함수는 요청마다 별도의 실행 환경(컨테이너)에서 동작한다. 트래픽 급증 시 수백~수천 개의 Lambda 인스턴스가 동시에 실행되며, 각각이 DB 연결을 생성한다. MySQL의 기본 `max_connections`는 인스턴스 크기에 따라 수백~수천이므로, Lambda 동시 실행 수가 이를 초과하면 `Too many connections` 오류가 발생한다.

2. **RDS Proxy의 해결 방식**: RDS Proxy는 수천 개의 애플리케이션 연결을 수십~수백 개의 실제 DB 연결로 다중화한다. Lambda가 쿼리를 보내면, Proxy는 이미 열려 있는 DB 연결 중 유휴 상태인 것을 할당하여 쿼리를 실행하고, 완료 후 연결을 풀에 반환한다. 이로써 DB의 실제 연결 수는 안정적으로 유지된다.

3. **장애 조치 시 연결 유지**: Multi-AZ 장애 조치가 발생하면, RDS Proxy는 새 Primary로의 연결을 자동으로 전환한다. 애플리케이션은 재연결 없이 기존 연결을 그대로 사용할 수 있다.

## 2. Multi-AZ vs Read Replica

| 구분 | Multi-AZ | Read Replica |
|------|----------|-------------|
| 목적 | 고가용성 (HA) -- 장애 시 자동 복구 | 읽기 성능 확장 -- 읽기 트래픽 분산 |
| 복제 방식 | 동기 복제 (Primary 커밋 시 Standby에도 기록 완료 확인) | 비동기 복제 (Primary 커밋 후 Replica에 전파, 지연 발생 가능) |
| 장애 조치 | 자동 (DNS CNAME 전환, 60~120초) | 수동 승격 (Read Replica를 새 Primary로 승격하는 명시적 작업 필요) |
| 읽기 트래픽 | Standby는 읽기 불가 (순수 대기 용도) | 읽기 엔드포인트 제공 (SELECT 쿼리 처리) |
| 리전 | 같은 리전 내 다른 AZ | 같은 리전 또는 다른 리전 (Cross-Region) |
| 비용 | Primary와 동일 사양의 인스턴스 비용 발생 | 별도 인스턴스 비용 발생 |

## 3. Aurora 아키텍처 차별점

### 왜 Aurora가 RDS보다 빠르고 안정적인가

일반 RDS는 EBS 볼륨 위에 DB 엔진이 동작하며, 복제는 DB 엔진 레벨에서 처리한다. Aurora는 스토리지 계층을 DB 엔진에서 분리하여 별도의 분산 스토리지 시스템으로 구현했다. 이 설계가 핵심적인 차이를 만든다.

### 스토리지 계층 동작 방식

```
Aurora 스토리지 계층 (공유 분산 스토리지)
┌─────────────────────────────────────────┐
│  6개 복사본 × 3개 AZ = 총 6 copies      │
│                                         │
│  쓰기 쿼럼: 6개 중 4개 확인 → 커밋      │
│  읽기 쿼럼: 6개 중 3개 확인 → 반환      │
│                                         │
│  10GB 단위 Protection Group으로 분산     │
│  자동 확장 (최대 128TB)                  │
│  연속 백업 → S3 (증분, 성능 영향 없음)   │
└─────────────────────────────────────────┘
```

**쿼럼(Quorum)**: 분산 시스템에서 작업을 유효하게 만들기 위해 필요한 최소 동의 노드 수다. Aurora는 쓰기 시 6개 복사본 중 4개의 확인이 필요하고(쓰기 쿼럼), 읽기 시 3개의 확인이 필요하다(읽기 쿼럼). 이 설계로 2개의 복사본이 동시에 장애를 겪어도 쓰기가 가능하고, 3개가 장애를 겪어도 읽기가 가능하다.

**Protection Group**: Aurora는 스토리지를 10GB 단위의 세그먼트(Protection Group)로 나누어 관리한다. 각 세그먼트가 독립적으로 6개 복사본을 유지하므로, 장애 복구 시 전체 볼륨이 아닌 10GB 단위로만 복구하면 된다. 이 덕분에 대용량 DB에서도 복구 시간이 짧다.

### RDS vs Aurora 상세 비교

| 기능 | RDS MySQL/PostgreSQL | Aurora |
|------|---------------------|--------|
| 복제 지연 | 수초 ~ 수분 | 일반적으로 < 100ms (공유 스토리지이므로 데이터 전송이 불필요) |
| 장애 조치 시간 | 60~120초 (DNS 전환 + 새 인스턴스 기동) | 30초 이내 (Reader가 즉시 승격, 스토리지 공유) |
| 읽기 복제본 수 | 최대 5개 (MySQL) | 최대 15개 |
| 스토리지 확장 | 수동 (EBS 볼륨 확장 필요) | 자동 확장 (10GB 단위로 사용량에 따라 증가, 최대 128TB) |
| 백업 영향 | I/O 영향 있음 (스냅샷 생성 시 EBS I/O 사용) | 영향 없음 (스토리지 계층에서 S3로 연속 백업) |
| 비용 | 낮음 | RDS 대비 20~30% 높음 (AWS 가격 비교 기준) |

## 4. Aurora 고급 기능

| 기능 | 설명 |
|------|------|
| Aurora Global Database | 최대 5개 리전에 1초 이내 복제. Primary 리전 장애 시 Secondary 리전을 1분 이내에 승격 가능 |
| Aurora Serverless v2 | 0.5 ACU(Aurora Capacity Unit, vCPU 2개 + 메모리 4GB에 해당) ~ 수백 ACU까지 자동 스케일링. 초 단위로 용량 조정 |
| Aurora Multi-Master | 여러 인스턴스에서 동시 쓰기 가능. 한 인스턴스 장애 시 다른 인스턴스가 즉시 쓰기 처리 (다운타임 0) |
| Aurora Cloning | Copy-on-Write 방식으로 즉시 DB를 복제한다. 원본과 동일 스토리지를 공유하다가, 변경이 발생한 페이지만 별도 복사. 테스트/개발 환경 구축에 적합 |
| Backtrack | 특정 시점으로 즉시 되돌린다 (최대 72시간). 스냅샷 복원과 달리 새 인스턴스를 생성하지 않으므로 수 초 내에 완료 |

## 5. 파라미터 그룹

### 왜 파라미터 그룹이 중요한가

DB 엔진의 동작 방식은 수백 개의 설정 파라미터로 결정된다. RDS는 이 파라미터들을 "파라미터 그룹"이라는 단위로 관리한다.

```
DB Parameter Group → 개별 인스턴스 설정
  예: max_connections, innodb_buffer_pool_size

DB Cluster Parameter Group → 클러스터 전체 설정 (Aurora)
  예: character_set_server, time_zone

주요 튜닝 파라미터:
  innodb_buffer_pool_size: 가용 메모리의 75~80% 권장
    (InnoDB 스토리지 엔진이 데이터와 인덱스를 캐싱하는 메모리 영역.
     이 값이 클수록 디스크 I/O가 줄어든다)

  max_connections: 인스턴스 크기별 자동 설정 (수동 조정 가능)
    (동시에 열 수 있는 DB 연결 수의 상한)

  slow_query_log: 슬로우 쿼리 로깅 활성화
    (설정한 시간(기본 10초)보다 오래 걸리는 쿼리를 기록)

  performance_schema: 성능 분석 활성화
    (쿼리 실행 통계, 대기 이벤트 등을 수집하는 MySQL 내장 모니터링)
```

## 6. 성능 최적화 체크리스트

| 계층 | 최적화 기법 | 상세 |
|------|-----------|------|
| **쿼리** | EXPLAIN 분석, 인덱스 최적화, N+1 문제 해결 | EXPLAIN으로 쿼리 실행 계획을 확인하고, Full Table Scan이 발생하는 쿼리에 적절한 인덱스를 추가한다. ORM에서 흔히 발생하는 N+1 문제(1번의 목록 조회 + N번의 상세 조회)는 JOIN이나 배치 로딩으로 해결 |
| **연결** | RDS Proxy로 연결 풀링 | Lambda 등 서버리스 환경에서 필수. 위 RDS Proxy 섹션 참고 |
| **인스턴스** | Performance Insights로 병목 식별 | 어떤 쿼리가 CPU/IO를 많이 사용하는지, 어떤 대기 이벤트가 발생하는지를 시각적으로 분석 |
| **읽기 분산** | Read Replica + 리더 엔드포인트 | SELECT 쿼리를 Replica로 분산. Aurora는 리더 엔드포인트가 자동으로 여러 Replica에 로드밸런싱 |
| **캐싱** | ElastiCache (Redis)로 반복 쿼리 캐싱 | 동일한 쿼리 결과를 Redis에 캐싱하여 DB 부하를 줄인다 |
| **스토리지** | io2 사용 (높은 IOPS 요구 시), gp3 기본 | IOPS 요구가 16,000을 초과하면 io2 Block Express 고려 |
| **백업** | 자동 백업 + 수동 스냅샷, 리전 간 복사 | 자동 백업(최대 35일 보존)과 수동 스냅샷(무기한 보존)을 병행 |

## 7. RDS vs Aurora 선택 기준

| 상황 | 추천 | 이유 |
|------|------|------|
| 비용이 최우선, 소규모 | RDS (gp3) | Aurora 대비 20~30% 저렴 |
| 높은 가용성, 빠른 장애 조치 | Aurora | 30초 이내 장애 조치, 6-way 복제 |
| 읽기 복제본 5개 이상 필요 | Aurora | 최대 15개, 공유 스토리지로 복제 지연 최소 |
| 서버리스/간헐적 워크로드 | Aurora Serverless v2 | 유휴 시 최소 0.5 ACU까지 축소 |
| 글로벌 서비스, 교차 리전 DR | Aurora Global Database | 1초 이내 교차 리전 복제 |
| Oracle/SQL Server 필요 | RDS | Aurora는 MySQL/PostgreSQL만 지원 |

## 8. 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 관리형 RDBMS | RDS | Cloud SQL | Azure Database |
| 고성능 관계형 | Aurora | AlloyDB | Azure SQL Hyperscale |
| 서버리스 DB | Aurora Serverless v2 | Cloud SQL (Autoscaler) | Azure SQL Serverless |
| 연결 프록시 | RDS Proxy | Cloud SQL Auth Proxy | - |
| 글로벌 복제 | Aurora Global Database | Cloud Spanner | Azure Cosmos DB (SQL API) |

## 실무 팁

- **Aurora Serverless v2 비용**: ACU당 약 $0.12/시간이다. 최소 0.5 ACU로 설정하면 유휴 시 약 $43/월이므로, 개발/스테이징 환경에 적합하다 (프로덕션은 최소 ACU를 높게 설정하여 스케일링 지연을 방지).
- **Performance Insights**: 무료 Tier(7일 보존)를 활성화하면 Top SQL, 대기 이벤트(wait event)를 시각적으로 분석할 수 있다. 예를 들어, `io/aurora_redo_log_flush` 대기가 높으면 쓰기 부하가 큰 것이고, `lock/table/sql/handler` 대기가 높으면 테이블 락 경합이 발생하는 것이다.
- **RDS Proxy와 Lambda 수치 예시**: Lambda 동시 실행 수가 1,000이고 각각이 DB 연결을 생성하면 1,000개 연결이 필요하다. db.r6g.large(max_connections ≈ 1,000)에서는 한계에 도달한다. RDS Proxy를 사용하면 1,000개 Lambda 연결을 실제 DB 연결 50~100개로 다중화할 수 있다.

---

## 참고문헌 (References)

- [Amazon RDS 공식 문서](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/)
- [Amazon Aurora 공식 문서](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/)
- [Amazon RDS Proxy 공식 문서](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html)
- [Google Cloud SQL 문서](https://cloud.google.com/sql/docs)
- [PostgreSQL 공식 문서](https://www.postgresql.org/docs/)
- [MySQL 공식 문서](https://dev.mysql.com/doc/)
- [Aurora 스토리지 아키텍처 백서](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Aurora.Overview.StorageReliability.html)
