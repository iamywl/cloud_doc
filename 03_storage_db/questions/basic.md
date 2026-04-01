# 스토리지/데이터베이스 - 초급 문제

---

## Q1. S3 스토리지 클래스의 종류와 선택 기준을 설명하시오. `초급`

각 스토리지 클래스의 특징, 접근 지연시간, 최소 보관 기간을 비교하고 비용 최적화 전략을 서술하시오.

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

S3에 저장하는 모든 데이터의 접근 빈도가 동일하지 않다. 오늘 업로드한 파일은 자주 조회되지만, 1년 전 파일은 거의 조회되지 않는다. 모든 데이터를 가장 비싼 Standard 클래스에 저장하면 비용이 불필요하게 높아진다. S3 스토리지 클래스는 접근 빈도에 따라 저장 비용을 최적화하는 기능이다.

### 스토리지 클래스 비교

| 클래스 | 첫 바이트 지연 | 최소 보관 | 핵심 용도 |
|--------|-------------|----------|----------|
| Standard | ms | 없음 | 활성 데이터, 웹 호스팅 |
| Intelligent-Tiering | ms | 없음 | 접근 패턴 예측 불가 |
| Standard-IA | ms | 30일 | 비빈번 접근, 즉시 필요 |
| One Zone-IA | ms | 30일 | 재생성 가능한 비빈번 데이터 |
| Glacier Instant | ms | 90일 | 분기 1회 접근 아카이브 |
| Glacier Flexible | 분~시간 | 90일 | 연간 접근 아카이브 |
| Deep Archive | 12~48시간 | 180일 | 규제 장기 보관 |

**첫 바이트 지연(First Byte Latency)**: 객체를 요청한 시점부터 첫 번째 바이트가 도착하기까지의 시간이다. Standard~Glacier Instant까지는 밀리초 단위로 즉시 접근 가능하지만, Glacier Flexible은 복원 요청 후 수 분~수 시간, Deep Archive는 12~48시간이 소요된다.

### 비용 최적화 전략

1. **Lifecycle Policy**: 시간 경과에 따라 자동으로 저비용 클래스로 전환한다 (예: 30일 → IA, 90일 → Glacier).
2. **S3 Analytics**: 버킷의 접근 패턴을 분석하여 최적 전환 시점을 추천한다 (30일 이상의 분석 기간 필요).
3. **Intelligent-Tiering**: 접근 패턴 예측이 불가능한 데이터에 적용하면, 접근 빈도에 따라 자동으로 계층을 이동한다 (모니터링 비용: 객체 1,000개당 $0.0025/월).
4. 불완전 멀티파트 업로드 자동 정리(AbortIncompleteMultipartUpload), 이전 버전 별도 Lifecycle 적용으로 불필요한 스토리지 비용을 제거한다.

</details>

---

## Q2. EBS 볼륨 유형의 차이와 선택 기준을 설명하시오. `초급`

gp3, io2, st1, sc1의 특성을 비교하고 각각 적합한 워크로드를 서술하시오.

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

EC2 인스턴스에 연결하는 네트워크 블록 스토리지인 EBS(Elastic Block Store)는 워크로드마다 다른 I/O 패턴에 최적화된 여러 볼륨 유형을 제공한다. IOPS(초당 I/O 연산 수)가 중요한 DB 워크로드와 처리량(MB/s)이 중요한 로그 분석 워크로드는 서로 다른 볼륨 유형이 적합하다.

| 유형 | IOPS 최대 | 처리량 최대 | 적합 워크로드 |
|------|----------|-----------|-------------|
| gp3 | 16,000 | 1,000 MB/s | 범용 (부팅 디스크, 일반 DB) |
| io2 Block Express | 256,000 | 4,000 MB/s | 고성능 DB (Oracle, SAP HANA) |
| st1 | 500 | 500 MB/s | 순차 읽기 (빅데이터, 로그) |
| sc1 | 250 | 250 MB/s | 콜드 데이터 아카이브 |

### gp3 vs gp2 핵심 차이

- **gp2**: 크기 비례 IOPS(3 IOPS/GB) + 버스트 크레딧 모델. 볼륨이 기본 IOPS 이상으로 사용하면 크레딧을 소비하고, 크레딧이 0이 되면 기본 IOPS(볼륨 크기 × 3)로 제한되어 성능이 급락한다. 예: 100GB gp2는 기본 300 IOPS이지만 버스트 시 3,000 IOPS까지 가능하고, 크레딧 소진 시 300 IOPS로 하락한다.
- **gp3**: 크기 무관하게 기본 3,000 IOPS + 125 MB/s를 제공한다. IOPS와 처리량을 독립적으로 추가 구매할 수 있다. 크레딧 개념이 없으므로 성능이 예측 가능하다.
- 대부분의 경우 gp3가 비용 효율적이다 (gp2 대비 평균 20% 절감, AWS 공식 블로그 기준).

### 스냅샷

- **증분(Incremental) 백업**: 첫 스냅샷은 전체 볼륨, 이후는 변경된 블록만 저장한다. 내부적으로 S3에 저장된다.
- 다른 AZ/리전으로 복원 가능, AMI(Amazon Machine Image, EC2 부팅 이미지) 생성에 활용
- **Fast Snapshot Restore**: 스냅샷 복원 시 즉시 최대 성능을 제공한다 (기본적으로는 첫 접근 시 S3에서 블록을 가져오는 지연 발생).

</details>

---

## Q3. RDS Multi-AZ와 Read Replica의 차이를 설명하시오. `초급`

각각의 목적, 복제 방식, 장애 조치 동작을 비교하시오.

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

운영 DB에는 두 가지 핵심 요구사항이 있다: (1) 장애 시 빠른 복구(고가용성), (2) 증가하는 읽기 트래픽 처리(읽기 확장). Multi-AZ와 Read Replica는 각각 이 두 가지를 해결한다.

| 구분 | Multi-AZ | Read Replica |
|------|----------|-------------|
| **목적** | 고가용성 (HA) -- 장애 시 자동 복구 | 읽기 성능 확장 -- 읽기 트래픽 분산 |
| **복제** | 동기 복제 (Primary 커밋 시 Standby에도 기록 완료 확인) | 비동기 복제 (Primary 커밋 후 Replica에 전파, 지연 발생 가능) |
| **장애 조치** | 자동 (DNS CNAME 전환, 60~120초) | 수동 승격 필요 (Read Replica를 새 Primary로 명시적 승격) |
| **읽기 트래픽** | Standby는 읽기 불가 (순수 대기 용도) | 읽기 엔드포인트 제공 (SELECT 쿼리 처리) |
| **리전** | 같은 리전 내 다른 AZ | 같은/다른 리전 가능 (Cross-Region) |
| **비용** | Primary와 동일 사양 비용 발생 | 별도 인스턴스 비용 발생 |

### 핵심 포인트

- Multi-AZ는 **가용성**을 위한 것이고, Read Replica는 **성능**을 위한 것이다
- 두 가지를 조합하여 사용할 수 있다 (Multi-AZ Primary + Read Replica)
- Read Replica는 최대 5개(RDS) 또는 15개(Aurora) 생성 가능
- Cross-Region Read Replica는 DR(재해 복구) 목적으로도 활용 가능

</details>

---

## Q4. RDBMS와 NoSQL의 차이점과 각각 적합한 사용 사례를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

RDBMS(Relational Database Management System, 관계형 데이터베이스)는 1970년대부터 발전한 데이터 저장 기술로, 데이터를 정형 테이블에 저장하고 SQL로 조회한다. NoSQL(Not Only SQL)은 2000년대 웹 규모 서비스의 요구(수평 확장, 유연한 스키마, 대규모 쓰기)를 충족하기 위해 등장했다.

| 구분 | RDBMS | NoSQL |
|------|-------|-------|
| 스키마 | 정형 스키마 (DDL로 사전 정의) | 유연한 스키마 (JSON 등 자유 구조) |
| 트랜잭션 | ACID 보장 (원자성, 일관성, 격리성, 내구성) | BASE (최종 일관성, 기본적 가용) |
| 확장 | 수직 확장 (Scale-Up, 서버 사양 증가) | 수평 확장 (Scale-Out, 서버 수 증가) |
| 조인 | 네이티브 JOIN 지원 | 제한적/미지원 (비정규화로 해결) |

### NoSQL 유형별 적합 사례

- **Key-Value (Redis, DynamoDB)**: 캐싱, 세션, 리더보드 -- 키로 빠르게 값을 조회
- **Document (MongoDB)**: CMS, 상품 카탈로그, 사용자 프로필 -- 카테고리별 속성이 다른 데이터
- **Column-Family (Cassandra)**: IoT, 시계열, 대규모 쓰기 -- 쓰기에 최적화된 LSM-Tree(Log-Structured Merge-Tree) 구조
- **Graph (Neo4j, Neptune)**: 소셜 네트워크, 추천, 사기 탐지 -- 엔티티 간 관계 탐색

### RDBMS 선택 상황

- 복잡한 관계와 JOIN이 빈번한 경우 (ERP, 주문/결제)
- 강한 트랜잭션 일관성이 필수인 경우 (금융, 재고)
- 데이터 구조가 명확하고 변경이 적은 경우

</details>

---

## Q5. S3 버저닝과 복제(Replication)의 개념과 용도를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 버저닝 (Versioning)

**왜 필요한가**: 운영 환경에서 실수로 파일을 덮어쓰거나 삭제하는 사고를 방지한다.

- 동일 키에 대해 모든 버전을 보존하는 기능이다
- DELETE 시 **Delete Marker**(삭제 표시 객체)만 생성되고, 이전 버전은 보존된다. Delete Marker가 최신 버전이 되므로 GET 요청 시 404를 반환하지만, 버전 ID를 지정하면 이전 데이터를 복구할 수 있다.
- **MFA Delete**: 버전 삭제 시 MFA(Multi-Factor Authentication) 인증을 요구하여 실수 및 악의적 삭제를 방지한다
- 활성화 후 비활성화 불가 (일시 중지만 가능)

### 복제 (Replication)

**왜 필요한가**: 단일 리전의 3개 AZ 복제는 내구성을 보장하지만, 리전 전체 장애(자연재해)나 다른 리전 사용자의 지연 문제는 해결하지 못한다.

| 유형 | 범위 | 용도 |
|------|------|------|
| SRR (Same-Region Replication) | 같은 리전 | 로그 집계, 계정 간 복제 |
| CRR (Cross-Region Replication) | 다른 리전 | DR(재해 복구), 지연시간 감소, 컴플라이언스 |

### 핵심 포인트

- 복제는 소스/대상 모두 버저닝 활성화 필수
- 기존 객체는 S3 Batch Replication으로 별도 복제 (새로 생성되는 객체만 자동 복제)
- **S3 RTC(Replication Time Control)**: 99.99%의 객체를 15분 내에 복제 완료하는 것을 SLA로 보장 (추가 비용)
- 복제 설정은 접두사/태그 단위로 세밀하게 적용 가능

</details>

---

## Q6. EFS와 EBS의 차이를 설명하고 각각 적합한 사용 사례를 서술하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

EBS(Elastic Block Store)는 네트워크 블록 스토리지로, 하나의 EC2 인스턴스에 연결하는 가상 디스크다. EFS(Elastic File System)는 NFS v4.1 프로토콜 기반의 공유 파일 시스템으로, 여러 EC2가 동시에 같은 파일에 접근해야 하는 경우에 사용한다.

| 구분 | EBS | EFS |
|------|-----|-----|
| 유형 | 블록 스토리지 | 파일 스토리지 (NFS) |
| 연결 | 단일 EC2 (io2 Multi-Attach 예외) | 여러 EC2 동시 마운트 (수천 개) |
| 크기 | 고정 (수동 확장 필요) | 자동 확장 (사용량 기반, 페타바이트까지) |
| 지연시간 | 서브밀리초 (동일 AZ 네트워크) | 밀리초 (AZ 간 네트워크 경유) |
| AZ | 단일 AZ (해당 AZ 내 EC2만 연결) | 멀티 AZ (각 AZ에 마운트 타겟 생성) |
| 비용 | 프로비저닝한 크기 기준 과금 | 사용한 용량 기준 과금 |

### 적합한 사용 사례

- **EBS**: OS 부팅 디스크, 단일 인스턴스 DB, 고성능 I/O 워크로드 (서브밀리초 지연 필요)
- **EFS**: 여러 인스턴스에서 공유 파일 접근 (CMS, 웹 콘텐츠, ML 학습 데이터 공유)
- **EFS IA**: Lifecycle 정책으로 비빈번 접근 파일을 자동 전환하여 최대 92% 비용 절감 (Standard 대비 스토리지 비용 기준)

</details>

---

## Q7. Redis의 주요 자료구조와 각각의 활용 사례를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

Redis(Remote Dictionary Server)는 2009년 Salvatore Sanfilippo가 개발한 오픈소스 인메모리 데이터 구조 서버다. DRAM(Dynamic Random Access Memory)에 데이터를 저장하여 서브밀리초 지연으로 읽기/쓰기를 처리한다. 단순한 Key-Value 저장을 넘어 다양한 자료구조를 네이티브로 지원하는 것이 특징이다.

| 자료구조 | 특성 | 활용 사례 |
|---------|------|----------|
| String | 단순 키-값, 원자적 증감(INCR/DECR) | 캐싱, 카운터, 세션 |
| Hash | 필드-값 쌍의 집합 (객체 저장에 최적) | 사용자 프로필, 설정 |
| List | 삽입 순서 유지, 양방향 삽입/삭제 | 작업 큐(LPUSH/RPOP), 최근 활동 로그 |
| Set | 고유값 집합, 집합 연산(합집합, 교집합) | 태그, 좋아요 사용자, 중복 제거 |
| Sorted Set | 스코어(점수) 기반 정렬, O(log N) 삽입 | 리더보드, 타임라인 |
| Stream | 이벤트 스트리밍, 소비자 그룹(Consumer Group) | 로그 수집, 경량 메시지 큐 |

### Redis vs Memcached

| 항목 | Redis | Memcached |
|------|-------|-----------|
| 자료구조 | 다양 (6종 이상) | String만 |
| 영속성 | RDB(주기적 스냅샷)/AOF(모든 쓰기 로깅) | 순수 인메모리 (재시작 시 데이터 손실) |
| 복제 | Master-Replica, Cluster 모드 | 미지원 |
| 사용 | 다목적 (캐시, 큐, 리더보드, 분산 락) | 단순 캐싱 전용 |

신규 프로젝트에서는 대부분 Redis를 선택한다. Memcached는 멀티스레드 아키텍처로 코어 수에 비례하는 성능을 제공하므로, 단순 캐싱에 극한의 처리량이 필요한 경우에만 고려한다.

</details>

---

## Q8. Aurora와 RDS의 차이점을 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

RDS(Relational Database Service)는 MySQL, PostgreSQL 등의 오픈소스 엔진을 AWS가 관리형으로 제공하는 서비스다. Aurora는 2014년에 출시된 AWS 자체 설계 엔진으로, MySQL/PostgreSQL과 호환되면서 스토리지 계층을 클라우드에 최적화하여 성능과 가용성을 크게 개선했다.

### 핵심 차이: 스토리지 아키텍처

RDS는 EBS 볼륨을 스토리지로 사용하며, 복제는 DB 엔진 레벨에서 처리한다. Aurora는 별도의 분산 스토리지 시스템을 사용하여, 데이터를 6개 복사본(3개 AZ)으로 자동 분산 저장한다.

| 항목 | RDS | Aurora |
|------|-----|--------|
| 스토리지 | EBS 기반 (단일 AZ) | 공유 분산 스토리지 (6 copies/3 AZ) |
| 복제 지연 | 수초~수분 (비동기 복제 전파) | < 100ms (공유 스토리지이므로 데이터 전송 불필요) |
| 장애 조치 | 60~120초 (DNS 전환 + 새 인스턴스 기동) | 30초 이내 (Reader 즉시 승격, 스토리지 공유) |
| 읽기 복제본 | 최대 5개 | 최대 15개 |
| 스토리지 확장 | 수동 (EBS 볼륨 크기 조정) | 자동 (10GB 단위 증가, 최대 128TB) |
| 백업 | I/O 영향 있음 (EBS 스냅샷) | 영향 없음 (스토리지 계층에서 S3로 연속 백업) |
| 비용 | 낮음 | RDS 대비 20~30% 높음 (AWS 가격 비교 기준) |

### Aurora 고급 기능

- **Global Database**: 최대 5개 리전에 1초 이내 복제
- **Serverless v2**: 0.5~수백 ACU(Aurora Capacity Unit) 자동 스케일링
- **Backtrack**: 특정 시점으로 즉시 되돌리기 (최대 72시간, 새 인스턴스 생성 불필요)
- **Cloning**: Copy-on-Write 방식으로 즉시 DB 복제 (스냅샷 없이)

### 선택 기준

- 비용 최우선, 소규모 → RDS
- 고가용성, 성능, 자동 확장 → Aurora
- Oracle/SQL Server 필요 → RDS (Aurora는 MySQL/PostgreSQL만 지원)

</details>

---

## 참고문헌 (References)

- [Amazon S3 스토리지 클래스](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html)
- [Amazon EBS 볼륨 유형](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volume-types.html)
- [Amazon RDS 공식 문서](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/)
- [Amazon Aurora 공식 문서](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/)
- [Redis 공식 문서 - 데이터 타입](https://redis.io/docs/data-types/)
