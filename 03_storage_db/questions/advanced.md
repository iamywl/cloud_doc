# 스토리지/데이터베이스 - 고급 문제

---

## Q1. CQRS + Event Sourcing 패턴을 설명하고 적합한 사용 사례를 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

대부분의 서비스에서 읽기와 쓰기의 패턴과 빈도가 다르다. 전자상거래에서 상품 조회(읽기)는 주문(쓰기)보다 100배 이상 많다. 하나의 데이터 모델로 두 가지를 모두 최적화하기 어려워, 쓰기와 읽기를 분리하는 CQRS 패턴이 등장했다. Event Sourcing은 현재 상태 대신 상태 변경 이력을 저장하여 완전한 감사 추적을 제공한다.

### CQRS (Command Query Responsibility Segregation)

**CQRS(명령 조회 책임 분리)**: 쓰기(Command)와 읽기(Query)를 분리하여 각각 독립적으로 최적화하고 확장하는 패턴이다.

- **Write Side**: 정규화된 모델, ACID 트랜잭션으로 데이터 정합성 보장
- **Read Side**: 비정규화된 모델(Materialized View), JOIN 없이 빠른 읽기
- Write → Read 동기화: 이벤트 발행 또는 CDC(Change Data Capture)

### Event Sourcing

**Event Sourcing(이벤트 소싱)**: 현재 상태 대신 **상태 변경 이벤트의 시퀀스**를 저장하는 패턴이다. 현재 상태는 이벤트를 처음부터 순서대로 재생(replay)하여 재구성한다. 이벤트는 불변(immutable)이다.

결합 시:
1. Command → Event 생성 → Event Store 저장
2. Event Store가 Single Source of Truth(유일한 진실의 원천)
3. Event → Projection(변환 로직) → Read Model(비정규화된 읽기용 DB) 갱신
4. 새로운 Read Model을 이벤트 리플레이로 언제든 추가 가능

### 적합한 사례

- 금융/결제 (감사 추적 필수 -- 모든 거래 이력 보존)
- 전자상거래 주문 (복잡한 상태 머신 -- 주문 생성 → 결제 → 배송 → 완료/반품)
- 예약 시스템, IoT 이벤트 (시간 순서가 중요한 도메인)

### 부적합한 경우

- 단순 CRUD (과도한 복잡성 -- 이벤트 스토어, 프로젝션, 스냅샷 관리 오버헤드)
- 강한 실시간 일관성 필수 (Write → Read 동기화에 지연 발생, 최종 일관성)
- 소규모 팀 (이벤트 스키마 진화, 프로젝션 관리 등 학습 곡선이 높음)

</details>

---

## Q2. 2PC와 Saga 패턴을 비교하고, MSA 환경에서의 선택 기준을 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

MSA(Microservices Architecture)에서 각 서비스가 독립 DB를 소유하면서, 하나의 비즈니스 작업이 여러 서비스의 DB에 걸치게 되었다. 로컬 트랜잭션으로는 서비스 간 데이터 일관성을 보장할 수 없어, 분산 트랜잭션 패턴이 필요하다.

### 2PC (Two-Phase Commit)

- **Phase 1 (Prepare)**: Coordinator(코디네이터, 중앙 조율 노드)가 모든 Participant(참여자, 각 서비스 DB)에게 준비 요청. 참여자는 데이터를 임시 저장하고 락을 획득한 뒤 "준비 완료" 응답
- **Phase 2 (Commit/Rollback)**: 전원 준비 완료 시 커밋 명령, 하나라도 실패 시 롤백 명령
- 특징: 강한 일관성(ACID), 블로킹 프로토콜(참여자가 락을 잡고 대기), Coordinator가 SPOF(Single Point of Failure)

### Saga 패턴

- 로컬 트랜잭션 체인 + 실패 시 **보상 트랜잭션(Compensating Transaction)**으로 복구
- **Choreography(안무)**: 이벤트 기반, 각 서비스가 이벤트를 발행/구독. 느슨한 결합이지만 흐름 추적이 어렵다. 3개 이하 서비스의 단순 플로우에 적합
- **Orchestration(지휘)**: 중앙 Orchestrator가 각 서비스에 작업 지시. 흐름 가시성이 높지만 Orchestrator에 의존. 복잡한 워크플로우에 적합

### 비교

| 구분 | 2PC | Saga |
|------|-----|------|
| 일관성 | 강한 일관성 (ACID) | 최종 일관성 (Eventual) |
| 확장성 | 낮음 (락 대기, 참여자 증가 시 성능 저하) | 높음 (각 서비스 독립 실행) |
| 결합도 | 높음 (모든 서비스가 동시에 가용해야 함) | 낮음 (이벤트/메시지 기반 비동기) |
| 장애 처리 | Coordinator SPOF | 보상 트랜잭션으로 복구 |

### MSA에서의 선택

**Saga가 기본 전략**이다. 2PC의 블로킹 특성과 강한 결합은 MSA의 독립 배포/확장 원칙에 위배된다. 강한 일관성이 절대적으로 필요한 극소수 케이스(예: 동일 DB 내의 다중 테이블 트랜잭션)에만 2PC를 고려한다.

</details>

---

## Q3. Outbox 패턴과 CDC를 활용한 데이터 동기화 방법을 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

MSA에서 서비스는 "DB에 데이터 저장"과 "이벤트 발행(Kafka 등)"을 모두 수행해야 한다. 이 두 작업은 서로 다른 시스템(DB와 메시지 브로커)에 대한 것이므로, 하나의 트랜잭션으로 묶을 수 없다. DB 저장 성공 + 이벤트 발행 실패 = 데이터 불일치.

### Outbox 패턴

1. 비즈니스 데이터와 Outbox 테이블에 **하나의 로컬 트랜잭션**으로 동시 저장 (같은 DB이므로 원자성 보장)
2. 별도 프로세스가 Outbox 테이블을 폴링하거나 CDC(Change Data Capture)로 캡처
3. 메시지 브로커(Kafka)로 이벤트 발행
4. 발행 완료 후 Outbox 레코드 처리 완료 표시

### CDC 기반 구현 (Debezium)

**CDC(Change Data Capture)**: DB의 트랜잭션 로그(MySQL binlog, PostgreSQL WAL)를 실시간으로 읽어 변경사항을 캡처하는 기술이다. Outbox 테이블을 주기적으로 폴링하는 것보다 지연이 적고 DB 부하가 낮다.

**Debezium**: 오픈소스 CDC 플랫폼으로, DB 트랜잭션 로그를 Kafka Connect를 통해 Kafka 토픽으로 스트리밍한다. Outbox 테이블의 INSERT를 감지하여 자동으로 이벤트를 발행한다.

### 멱등성 보장

**멱등성(Idempotency)**: 동일한 작업을 여러 번 실행해도 결과가 한 번 실행한 것과 같은 성질이다. 분산 환경에서 이벤트 중복 전달이 불가피하므로, 모든 소비자는 멱등성을 보장해야 한다.

- **방법 1**: 고유 이벤트 ID + 처리 기록 테이블. 이벤트 처리 전에 `processed_events` 테이블에서 해당 ID가 있는지 확인.
- **방법 2**: 조건부 업데이트 (낙관적 락). `WHERE version = ?` 조건으로 UPDATE. version이 불일치하면(다른 처리에서 이미 변경) 영향 행 0 → 이미 처리됨으로 간주.

</details>

---

## Q4. TB~PB 규모의 데이터베이스 마이그레이션 전략을 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

온프레미스 또는 다른 클라우드에서 AWS로 대규모 DB를 마이그레이션할 때, 단순히 데이터를 복사하는 것 이상의 전략이 필요하다. TB 규모는 네트워크로 수 시간~수 일 걸리고, PB 규모는 네트워크로 수 주~수 개월이 걸릴 수 있다. 서비스 중단 시간(다운타임)을 최소화하면서 데이터 정합성을 보장해야 한다.

### 4단계 마이그레이션 전략

| 단계 | 방법 | 대상 규모 | 설명 |
|------|------|----------|------|
| 1. 히스토리 데이터 | Snowball / Snowmobile (물리적 디바이스) | PB급 | AWS가 물리 디바이스를 배송. 데이터를 로드하여 반환하면 S3에 적재 |
| 2. 최근 데이터 | DMS Full Load (네트워크 전송) | TB급 | AWS DMS가 소스 DB에서 전체 데이터를 읽어 대상 DB에 적재 |
| 3. 실시간 변경분 | DMS CDC (Change Data Capture) | 지속 동기화 | Full Load 이후 소스 DB의 변경분을 실시간으로 대상 DB에 반영 |
| 4. 컷오버 | 트래픽 전환, 정합성 검증 | - | 소스와 대상이 동기화된 상태에서 트래픽을 전환 |

### 핵심 판단 기준

네트워크로 전송 시 1주 이상 소요되면 물리적 이동(Snowball)을 병행한다. 예: 100TB를 1Gbps 전용선으로 전송하면 약 9.2일 소요.

### 실무 주의사항

- **소스 DB 부하 최소화**: Production DB 대신 Read Replica에서 데이터를 추출한다
- **인덱스 전략**: 대상 DB에 데이터 로드 시 인덱스를 먼저 삭제하고, 로드 완료 후 인덱스를 재생성하면 적재 속도가 수 배 향상된다
- **역방향 CDC**: 마이그레이션 실패 시 롤백할 수 있도록, 대상 → 소스 방향 CDC도 준비한다
- **정합성 검증**: AWS DMS의 데이터 검증 태스크로 행 수/체크섬을 소스와 대상 간 비교한다
- **컷오버 전략**: Blue-Green(한 번에 전환) 또는 Canary(점진적 전환)로 리스크를 관리한다
- **RTO/RPO 정의**: RTO(Recovery Time Objective, 복구 시간 목표)와 RPO(Recovery Point Objective, 복구 시점 목표)를 사전에 정의하고 이에 맞는 전략을 수립한다

</details>

---

## Q5. 글로벌 서비스의 Multi-Region 데이터베이스 설계 전략을 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

글로벌 서비스는 전 세계 사용자에게 낮은 지연시간을 제공해야 한다. 미국에서 한국 리전의 DB에 쿼리하면 네트워크 RTT(Round Trip Time)만 100~200ms가 소요된다. 또한 특정 리전 장애 시 전체 서비스가 중단되지 않도록 Multi-Region 설계가 필요하다.

### 솔루션 비교

| 솔루션 | 쓰기 모델 | 일관성 | 적합 시나리오 |
|--------|----------|--------|-------------|
| Aurora Global Database | 단일 Primary 리전 | 강한 일관성 (Primary에서 읽기 시) | 쓰기가 한 리전에 집중 + 글로벌 읽기 |
| DynamoDB Global Tables | Active-Active (모든 리전에서 쓰기) | 최종 일관성 (LWW 충돌 해결) | 글로벌 Active-Active, 저지연 필수 |
| CockroachDB | 분산 트랜잭션 | Serializable (가장 강한 격리 수준) | 글로벌 강한 일관성 필수 (금융 등) |

### 데이터 분류 전략

모든 데이터를 모든 리전에 복제하는 것은 비용과 복잡도 측면에서 비효율적이다:
- **글로벌 데이터** (인증 토큰, 사용자 설정): 모든 리전에 복제
- **리전 로컬 데이터** (주문, 로그): 해당 리전에만 저장 (사용자의 가장 가까운 리전에서 처리)
- **규정 준수 데이터** (개인정보): GDPR(EU 일반 데이터 보호 규정) 등에 따라 특정 리전에만 저장

### 충돌 해결

Active-Active 환경에서 같은 데이터를 여러 리전에서 동시에 수정하면 충돌이 발생한다:
- **LWW(Last Writer Wins)**: DynamoDB Global Tables의 기본 전략. 타임스탬프가 가장 최근인 쓰기가 승리. 단순하지만 이전 쓰기가 유실될 수 있다
- **CRDT(Conflict-free Replicated Data Type)**: 자동 충돌 해결 자료구조. Counter, Set 등 특정 자료구조에서 수학적으로 충돌이 발생하지 않도록 설계
- **애플리케이션 레벨**: 비즈니스 로직으로 충돌을 해결한다 (예: 재고 차감은 합산, 사용자 프로필은 최신 값)

### 설계 시 고려사항

- 리전 간 지연시간 (100~300ms RTT)
- 데이터 주권/거주지 요건 (GDPR, 국내 정보통신망법 등)
- 장애 격리와 DR(재해 복구) 전략
- 비용: 교차 리전 데이터 전송 비용 (AWS: $0.02/GB, 리전 간)

</details>

---

## Q6. 샤딩 전략의 종류와 도입 시 고려사항을 상세히 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 등장 배경

단일 DB 서버의 쓰기 처리량과 저장 용량에는 한계가 있다. 읽기는 Read Replica로 분산 가능하지만, 쓰기와 데이터 용량은 단일 서버로 해결할 수 없다. **샤딩(Sharding)**은 데이터를 여러 서버(샤드)에 분산 저장하여 수평 확장하는 기법이다.

### 샤딩 전략 비교

| 전략 | 원리 | 장점 | 단점 |
|------|------|------|------|
| 해시 샤딩 | `hash(key) % N`으로 샤드 결정 | 균등 분포 | 범위 쿼리 불가, 서버 추가 시 전체 재배치 |
| 범위 샤딩 | 키 범위(예: A~F, G~M)로 샤드 분배 | 범위 조회 효율적 | 핫스팟 위험 (특정 범위에 쓰기 집중) |
| 디렉토리 샤딩 | 룩업 테이블로 키→샤드 매핑 관리 | 유연한 배치 | 룩업 테이블이 SPOF, 조회 오버헤드 |
| Consistent Hashing | 해시 링 + 가상 노드 | 노드 추가/삭제 시 최소 재분배(1/N) | 구현 복잡 |

### Consistent Hashing과 가상 노드

**Consistent Hashing**: 키와 노드를 모두 원형 해시 공간(0 ~ 2^32-1)에 배치하고, 키에서 시계 방향으로 가장 가까운 노드에 데이터를 저장한다. 노드 추가/삭제 시 인접 노드의 데이터만 이동하므로, 전체 데이터의 약 1/N만 재배치된다.

**가상 노드(Virtual Node)**: 물리 노드가 적으면 해시 링에서 노드 간 간격이 불균등해져 데이터가 편향된다. 하나의 물리 노드를 해시 링 위의 150~200개 지점에 배치(가상 노드)하면 균등 분배가 가능하다. Cassandra의 기본 가상 노드 수는 256(num_tokens 설정)이다.

### 샤딩 키 선택 5원칙

높은 카디널리티, 균등 분포, 쿼리 패턴 일치, 관련 데이터 Co-location, 불변성

### 도입 시 고려사항

- **크로스 샤드 쿼리**: JOIN/집계가 어렵다. 관련 데이터를 같은 샤드에 배치(Co-location)하거나, CQRS로 읽기 모델을 분리한다
- **리샤딩**: 초기에 충분한 샤드 수를 계획한다. Consistent Hashing을 적용하면 노드 추가 시 최소 재분배로 리샤딩 부담을 줄인다
- **분산 트랜잭션**: 샤드를 넘는 트랜잭션은 Saga 패턴 등으로 처리한다 (2PC는 블로킹으로 비권장)
- **미들웨어**: Vitess(YouTube가 개발한 MySQL 샤딩 미들웨어), ProxySQL 등으로 샤딩 로직을 애플리케이션에서 분리한다
- **모니터링**: 샤드별 데이터 양/쿼리 부하를 모니터링하여 핫스팟을 조기 감지한다
- **백업/복구**: 샤드별 독립 백업을 수행하고, 전체 복원 절차(모든 샤드를 동일 시점으로 복원)를 수립한다

</details>

---

## 참고문헌 (References)

- [Martin Fowler - Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html)
- [Microservices.io - Saga 패턴](https://microservices.io/patterns/data/saga.html)
- [Debezium 공식 문서 - Outbox 패턴](https://debezium.io/documentation/reference/transformations/outbox-event-router.html)
- [AWS DMS 공식 문서](https://docs.aws.amazon.com/dms/latest/userguide/)
- [Vitess 공식 문서 - 샤딩](https://vitess.io/docs/)
- [Apache Cassandra - Virtual Nodes](https://cassandra.apache.org/doc/latest/cassandra/architecture/dynamo.html)
