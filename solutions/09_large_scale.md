# 09. 대규모 시스템 (Large Scale Systems) - 솔루션

> Q94~Q102에 대한 개념 정리와 풀이입니다.
> 각 개념은 상호 연결되어 있으며, 관련 문서로의 링크를 통해 깊이 있는 학습이 가능합니다.

---

## 목차

1. [캐싱 전략 (Caching Strategy)](#1-캐싱-전략caching-strategy)
2. [메시지 큐 (Message Queue)](#2-메시지-큐message-queue)
3. [대용량 파일 업로드](#3-대용량-파일-업로드)
4. [검색 시스템 (Elasticsearch)](#4-검색-시스템elasticsearch)
5. [데이터 처리 아키텍처](#5-데이터-처리-아키텍처)
6. [글로벌 아키텍처](#6-글로벌-아키텍처)
7. [분산 트랜잭션](#7-분산-트랜잭션)
8. [데이터 파이프라인 (ETL/ELT)](#8-데이터-파이프라인etlelt)
9. [CDN 캐시 전략](#9-cdn-캐시-전략)

---

## 1. 캐싱 전략(Caching Strategy)

> **관련 문제:** [Q94](../questions/09_large_scale.md#q94-캐싱-전략cache-aside-write-through-write-behind을-비교하고-적합한-상황을-서술하시오-중급)
> **관련 시스템 설계:** [06_large_scale_traffic - 캐싱](../system_design/06_large_scale_traffic.md)

### 캐싱 전략의 분류

캐싱 전략은 **읽기 전략**과 **쓰기 전략**으로 나뉜다. 시스템의 읽기/쓰기 비율과 데이터 정합성 요구사항에 따라 적합한 조합을 선택해야 한다.

### 읽기 전략

#### Cache Aside (Lazy Loading)
가장 범용적인 전략이다. 애플리케이션이 먼저 캐시를 조회하고, Cache Miss 시 DB에서 읽어 캐시에 적재한다.

```
1. App → Cache: GET key       (Cache Hit → 반환)
2. App → DB:    SELECT ...     (Cache Miss)
3. App → Cache: SET key value  (캐시 적재)
```

- **장점**: 필요한 데이터만 캐싱, 캐시 장애 시 DB로 폴백 가능
- **단점**: 최초 요청 시 지연, 캐시와 DB 간 데이터 불일치 가능 (TTL로 완화)

#### Read Through
캐시 레이어가 자체적으로 DB 조회를 수행한다. 애플리케이션은 항상 캐시에만 요청하면 된다.

- **장점**: 애플리케이션 코드가 단순해짐
- **단점**: 캐시 라이브러리/인프라가 Read Through를 지원해야 함

#### Refresh Ahead
TTL 만료 **전에** 백그라운드에서 미리 캐시를 갱신한다.

- **장점**: 핫 데이터의 Cache Miss를 원천적으로 방지
- **단점**: 예측이 빗나가면 불필요한 DB 부하 발생

### 쓰기 전략

#### Write Through
쓰기 시 캐시와 DB를 **동기적으로** 갱신한다.

- **장점**: 캐시에 항상 최신 데이터 보장
- **단점**: 쓰기 레이턴시 증가, 읽히지 않는 데이터도 캐싱

#### Write Behind (Write Back)
캐시에만 즉시 쓰고, DB 반영은 **비동기**로 처리한다.

- **장점**: 초고속 쓰기 성능, DB 부하 분산
- **단점**: 캐시 장애 시 데이터 유실 위험

### 실무 조합 패턴

| 시나리오 | 추천 조합 |
|----------|----------|
| 일반 웹 서비스 (읽기 80%+) | Cache Aside + TTL |
| 세션 저장소 | Write Through + Read Through |
| 실시간 카운터/랭킹 | Write Behind + Refresh Ahead |
| 상품 상세 (핫 데이터) | Cache Aside + Refresh Ahead |

> **함께 보기:** [CDN 캐시 전략](#9-cdn-캐시-전략)에서 CDN 레벨의 캐싱도 확인하세요.

---

## 2. 메시지 큐(Message Queue)

> **관련 문제:** [Q95](../questions/09_large_scale.md#q95-메시지-큐kafka-sqs-rabbitmq를-비교하고-각각-적합한-상황을-설명하시오-중급)
> **관련 시스템 설계:** [06_large_scale_traffic - 비동기 처리](../system_design/06_large_scale_traffic.md)

### 메시지 큐의 역할

메시지 큐는 서비스 간 **비동기 통신**을 가능하게 하여 결합도를 낮추고, 부하를 완충(Buffering)하며, 장애 격리를 제공한다.

### Apache Kafka

분산 이벤트 **스트리밍 플랫폼**으로, 메시지를 설정 기간 동안 보존하는 것이 핵심 특징이다.

- **아키텍처**: Topic → Partition → Consumer Group
- **강점**: 초당 수백만 메시지 처리, 메시지 리플레이, 이벤트 소싱
- **사용 사례**: 로그 수집, 실시간 스트리밍, 이벤트 기반 아키텍처, 데이터 파이프라인
- **주의**: 클러스터 운영 부담이 크므로, 관리형 서비스(MSK, Confluent Cloud) 권장

### AWS SQS

AWS 완전 관리형 메시지 큐로, **운영 부담이 없는** 것이 최대 장점이다.

- **Standard Queue**: 거의 무제한 처리량, 순서 보장 안 됨, 최소 1회 전달
- **FIFO Queue**: 순서 보장, 정확히 1회 전달, 초당 3,000 메시지 제한
- **사용 사례**: Lambda 트리거, 서버리스 아키텍처, 간단한 작업 큐
- **주의**: 메시지 보존 최대 14일, 스트리밍/리플레이 불가

### RabbitMQ

AMQP 프로토콜 기반의 전통적인 메시지 브로커로, **복잡한 라우팅**이 강점이다.

- **Exchange 유형**: Direct, Topic, Fanout, Headers
- **강점**: 유연한 라우팅, 우선순위 큐, 요청-응답 패턴, 다양한 프로토콜 지원
- **사용 사례**: 복잡한 메시지 라우팅, RPC 패턴, 레거시 시스템 통합
- **주의**: 대용량 스트리밍에는 부적합, 메시지 보존 기능 제한

### 선택 가이드

```
"관리형 + 서버리스?"         → SQS
"고처리량 + 이벤트 스트리밍?" → Kafka
"복잡한 라우팅 + RPC?"       → RabbitMQ
```

> **함께 보기:** [분산 트랜잭션](#7-분산-트랜잭션)에서 Outbox 패턴과 메시지 큐의 조합을 확인하세요.
> **함께 보기:** [데이터 처리 아키텍처](#5-데이터-처리-아키텍처)에서 Kafka를 활용한 스트리밍 파이프라인을 확인하세요.

---

## 3. 대용량 파일 업로드

> **관련 문제:** [Q96](../questions/09_large_scale.md#q96-대용량-파일-업로드-시스템을-설계하시오-중급)
> **관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)

### 설계 원칙

대용량 파일 업로드에서 가장 중요한 원칙은 **서버를 경유하지 않는 것**이다. 클라이언트가 스토리지에 직접 업로드하도록 설계하여 서버의 네트워크 대역폭과 CPU를 절약한다.

### Pre-signed URL

서버가 S3에 대한 임시 접근 권한이 포함된 URL을 생성하여 클라이언트에게 전달한다.

```
1. Client → API: POST /upload/initiate (파일명, 크기, MIME 타입)
2. API → S3: GeneratePresignedUrl (PUT, 만료시간=15분)
3. API → Client: { presignedUrl, uploadId }
4. Client → S3: PUT (Pre-signed URL로 직접 업로드)
5. Client → API: POST /upload/complete (uploadId)
```

- 보안: URL에 서명 포함, 만료 시간 설정, 파일 크기/타입 제한 가능
- 성능: 서버는 URL 생성만 담당, 실제 전송은 Client ↔ S3 직접

### Multipart Upload

5GB 이상 파일은 반드시 Multipart Upload를 사용해야 한다.

- 파일을 5MB~5GB 단위의 파트로 분할
- 각 파트를 **병렬**로 업로드하여 전송 속도 향상
- 모든 파트 완료 후 `CompleteMultipartUpload` API로 결합
- 실패한 파트만 재전송하면 되므로 **Resumable Upload** 구현 가능

### 바이러스 스캔 및 후처리

업로드 완료 후 S3 Event Notification을 통해 자동 후처리 파이프라인을 실행한다.

| 단계 | 처리 내용 | 구현 |
|------|----------|------|
| 바이러스 스캔 | ClamAV 등으로 악성코드 검사 | Lambda + ClamAV Layer |
| 메타데이터 추출 | 파일 크기, 해상도, 포맷 등 | Lambda + ffprobe/ExifTool |
| 변환/리사이즈 | 썸네일 생성, 트랜스코딩 | Lambda / MediaConvert |
| 상태 관리 | 업로드 상태를 DB에 기록 | DynamoDB / RDS |

> **함께 보기:** [CDN 캐시 전략](#9-cdn-캐시-전략)에서 업로드된 파일의 CDN 배포 전략을 확인하세요.

---

## 4. 검색 시스템(Elasticsearch)

> **관련 문제:** [Q97](../questions/09_large_scale.md#q97-초대규모-검색-시스템elasticsearch의-아키텍처와-튜닝-전략을-서술하시오-고급)
> **관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)

### 클러스터 아키텍처

Elasticsearch는 분산 검색/분석 엔진으로, 클러스터를 구성하는 노드의 역할을 분리하여 성능과 안정성을 확보한다.

#### 노드 역할 분리

| 노드 유형 | 역할 | 배치 전략 |
|-----------|------|----------|
| **Master-eligible** | 클러스터 상태 관리 (인덱스 메타, 샤드 배치) | 3대 (쿼럼), 전용 인스턴스로 격리 |
| **Data** | 데이터 저장, 인덱싱, 검색 수행 | Hot/Warm/Cold 티어로 분리 |
| **Coordinating** | 요청 라우팅, Scatter-Gather, 결과 병합 | LB 뒤에 배치, 무상태 |
| **Ingest** | 인덱싱 전 문서 전처리 (파이프라인) | 전처리 부하에 따라 독립 배치 |

### 샤드 설계

- **Primary 샤드**: 데이터의 수평 분할 단위, 인덱스 생성 후 변경 불가
- **Replica 샤드**: Primary의 복제본, 읽기 분산 + 장애 복구
- **권장 크기**: 샤드당 20~40GB
- **과도한 샤드 수의 문제**: Master 노드 부하 증가, 메모리 소비, 검색 지연

### 인덱싱 성능 튜닝

| 전략 | 설명 |
|------|------|
| **Bulk API** | 단건 인덱싱 대신 벌크 요청 (1,000~5,000건 단위) |
| **refresh_interval** | 기본 1초 → 초기 적재 시 30초 이상 또는 -1 (비활성화) |
| **Replica 0** | 초기 대량 적재 시 Replica를 0으로 설정 후 완료 후 복원 |
| **Translog flush** | `index.translog.flush_threshold_size`를 1GB로 확대 |

### ILM (Index Lifecycle Management)

시간 경과에 따라 인덱스를 비용 효율적으로 관리하는 정책이다.

```
Hot (NVMe SSD)  →  Warm (SSD)      →  Cold (HDD)     →  Delete
0~7일            7~30일              30~90일            90일+
쓰기+읽기 활발    읽기만, 샤드 축소   거의 조회 안 됨    삭제
```

> **함께 보기:** [데이터 파이프라인](#8-데이터-파이프라인etlelt)에서 Elasticsearch로의 데이터 수집 파이프라인을 확인하세요.

---

## 5. 데이터 처리 아키텍처

> **관련 문제:** [Q98](../questions/09_large_scale.md#q98-실시간-데이터-처리-파이프라인lambda-architecture-vs-kappa-architecture을-설명하시오-고급)
> **관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)

### Lambda Architecture

Nathan Marz가 제안한 아키텍처로, **배치 처리의 정확성**과 **실시간 처리의 속도**를 모두 확보한다.

#### 3개 레이어

| 레이어 | 역할 | 기술 스택 |
|--------|------|----------|
| **Batch Layer** | 전체 데이터를 주기적으로 처리 → 정확한 배치 뷰 생성 | Hadoop, Spark Batch, Hive |
| **Speed Layer** | 최신 데이터를 실시간 처리 → 근사치의 실시간 뷰 생성 | Spark Streaming, Flink, Storm |
| **Serving Layer** | 배치 뷰 + 실시간 뷰를 병합하여 쿼리 서빙 | Druid, Cassandra, HBase |

#### 장단점
- **장점**: 배치로 최종 정확성 보장, 실시간으로 속도 확보
- **단점**: 2개 파이프라인의 유지보수 부담, 동일 로직을 배치/스트림에서 이중 구현

### Kappa Architecture

Jay Kreps(Kafka 창시자)가 제안한 아키텍처로, **스트림 처리 단일 파이프라인**으로 모든 것을 처리한다.

#### 핵심 아이디어
- 모든 데이터를 Kafka에 저장 (장기 보존)
- 스트림 처리로 실시간 결과 생성
- 재처리가 필요하면 Kafka 오프셋을 되감아 **동일한 파이프라인**으로 재실행
- 배치 처리는 "스트림 처리의 특수한 경우"로 간주

#### 장단점
- **장점**: 단일 파이프라인으로 유지보수 용이, 코드 중복 제거
- **단점**: 스트림 처리 엔진의 정확성에 의존, 대규모 재처리 시 비용

### 선택 기준

| 기준 | Lambda | Kappa |
|------|--------|-------|
| 배치/실시간 로직이 다른 경우 | 적합 | 부적합 |
| 운영 단순성 우선 | 부적합 | 적합 |
| 정확성이 최우선 (금융/과금) | 적합 | 보완 필요 |
| 실시간 처리가 주 사용 사례 | 과도함 | 적합 |

> **함께 보기:** [메시지 큐](#2-메시지-큐message-queue)에서 Kafka의 상세 특성을 확인하세요.
> **함께 보기:** [데이터 파이프라인](#8-데이터-파이프라인etlelt)에서 ETL/ELT 오케스트레이션을 확인하세요.

---

## 6. 글로벌 아키텍처

> **관련 문제:** [Q99](../questions/09_large_scale.md#q99-글로벌-서비스dau-1억의-전체-아키텍처를-설계하시오-고급)
> **관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)
> **관련 네트워킹:** [01_networking - GSLB](../questions/01_networking.md)

### DAU 1억 규모의 설계 사고

#### 트래픽 산정
- DAU 1억 x 평균 요청 10회 = 일 10억 요청
- 초당 평균: ~11,500 RPS
- 피크 시 10배: ~115,000 RPS
- CDN 캐시 히트율 90% 적용: Origin ~11,500 RPS

### Cell Architecture (리전별 독립)

각 리전을 독립적인 **Cell**로 설계하여, 하나의 Cell 장애가 전체로 전파되지 않도록 한다.

```
┌─ Cell A (us-east-1) ─────────────┐
│  ALB → ECS → Aurora → ElastiCache │
│  Kafka → Consumer                 │
└───────────────────────────────────┘
          ↕ 크로스 리전 복제
┌─ Cell B (ap-northeast-2) ────────┐
│  ALB → ECS → Aurora → ElastiCache │
│  Kafka → Consumer                 │
└───────────────────────────────────┘
```

### 엣지 계층

| 컴포넌트 | 역할 |
|----------|------|
| **CloudFront** | 정적 콘텐츠 캐싱, Lambda@Edge로 A/B 테스트, 지역별 리다이렉트 |
| **Route 53** | 지연시간 기반 라우팅으로 최적 리전 선택, 헬스체크 기반 장애 조치 |
| **AWS Shield + WAF** | 엣지에서 DDoS 및 악성 트래픽 차단 |

### 데이터 복제 전략

| 서비스 | 복제 방식 | 지연 시간 |
|--------|----------|----------|
| **DynamoDB Global Tables** | Active-Active, 리전 간 자동 복제 | ~1초 |
| **Aurora Global Database** | 1 Writer + N Reader 리전 | <1초 |
| **ElastiCache Global Datastore** | Active-Passive, 자동 복제 | <1초 |
| **Kafka MirrorMaker 2.0** | Topic 레벨 리전 간 미러링 | 수 초 |

### 데이터 일관성 고려사항
- 글로벌 서비스에서 **강한 일관성**은 물리적으로 불가능 (빛의 속도 제한)
- **최종 일관성**을 기본으로, 결제 등 핵심 트랜잭션만 단일 리전에서 처리
- Conflict Resolution: Last Writer Wins (DynamoDB) 또는 CRDT

> **함께 보기:** [CDN 캐시 전략](#9-cdn-캐시-전략)에서 엣지 캐싱 상세를 확인하세요.
> **함께 보기:** [분산 트랜잭션](#7-분산-트랜잭션)에서 글로벌 환경의 데이터 일관성 전략을 확인하세요.

---

## 7. 분산 트랜잭션

> **관련 문제:** [Q100](../questions/09_large_scale.md#q100-마이크로서비스-환경에서의-분산-트랜잭션과-데이터-일관성-보장-전략을-서술하시오-고급)
> **관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)
> **관련 컨테이너:** [11_container_orchestration](../system_design/11_container_orchestration.md)

### 왜 분산 트랜잭션이 필요한가?

마이크로서비스에서는 각 서비스가 자체 DB(Database per Service)를 가지므로, 여러 서비스에 걸친 비즈니스 로직을 단일 ACID 트랜잭션으로 처리할 수 없다.

### SAGA 패턴

분산 트랜잭션을 **일련의 로컬 트랜잭션**으로 분해하고, 실패 시 **보상 트랜잭션(Compensating Transaction)**을 실행하여 롤백하는 패턴이다.

#### Choreography 방식
- 각 서비스가 이벤트를 발행하고 구독하여 자율적으로 진행
- **장점**: 중앙 조율자 없이 느슨한 결합
- **단점**: 플로우 파악이 어려움, 순환 의존 위험

#### Orchestration 방식
- 중앙 Orchestrator가 각 서비스에 명령을 보내고 결과를 수집
- **장점**: 플로우가 명확, 모니터링 용이
- **단점**: Orchestrator가 단일 장애점이 될 수 있음

### Transactional Outbox 패턴

이벤트 발행과 DB 변경의 **원자성**을 보장하는 패턴이다.

1. 비즈니스 데이터와 Outbox 테이블에 하나의 로컬 트랜잭션으로 기록
2. 별도 프로세스(CDC 또는 Polling)가 Outbox 테이블을 읽어 메시지 브로커로 발행
3. **Debezium** (CDC 도구)으로 Outbox 변경 감지 → Kafka 발행이 일반적

### 멱등성 (Idempotency)

네트워크 재시도, 메시지 중복 등으로 동일 요청이 여러 번 도달할 수 있으므로, **동일 요청을 여러 번 실행해도 결과가 같도록** 설계해야 한다.

| 구현 방법 | 설명 |
|-----------|------|
| **Idempotency Key** | 클라이언트가 고유 키를 생성, 서버가 중복 체크 |
| **자연 멱등 연산** | SET (덮어쓰기), DELETE (이미 없으면 무시) |
| **조건부 업데이트** | UPDATE ... WHERE version = N (낙관적 잠금) |

### 최종 일관성 (Eventual Consistency)

- 분산 환경에서 강한 일관성을 포기하고, **시간이 지나면 모든 노드가 동일한 상태에 도달**하는 모델
- CAP 정리에 따라 네트워크 파티션 상황에서 가용성(A)과 일관성(C) 사이의 트레이드오프
- 사용자 경험 관점에서 "내가 쓴 것은 바로 읽힌다(Read-your-writes)"를 보장하는 것이 중요

> **함께 보기:** [메시지 큐](#2-메시지-큐message-queue)에서 Outbox 패턴과 함께 사용하는 Kafka를 확인하세요.
> **함께 보기:** [글로벌 아키텍처](#6-글로벌-아키텍처)에서 글로벌 환경의 일관성 전략을 확인하세요.

---

## 8. 데이터 파이프라인(ETL/ELT)

> **관련 문제:** [Q101](../questions/09_large_scale.md#q101-데이터-파이프라인etlelt의-설계와-오케스트레이션을-설명하시오-고급)
> **관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)
> **관련 CI/CD:** [13_cicd_devops](../system_design/13_cicd_devops.md)

### ETL vs ELT

전통적인 **ETL**은 데이터를 추출(Extract) → 외부에서 변환(Transform) → 적재(Load)하는 방식이고, 현대적인 **ELT**는 추출 → 적재 → 데이터 웨어하우스 내부에서 변환하는 방식이다.

#### ELT가 주목받는 이유
- 클라우드 DW(BigQuery, Redshift, Snowflake)의 **MPP(Massively Parallel Processing)** 활용
- 원본 데이터를 보존하므로 새로운 분석 요구사항에 유연하게 대응
- 변환 로직을 SQL로 작성할 수 있어 분석가도 직접 참여 가능

### 오케스트레이션 도구

#### Apache Airflow
- DAG(Directed Acyclic Graph) 기반 워크플로우 정의
- Python으로 파이프라인 작성, 풍부한 Operator(AWS, GCP, DB 등)
- Scheduler + Worker + Web UI 구성
- **적합**: 복잡한 의존성, 다양한 외부 시스템 연동

#### AWS Step Functions
- 서버리스 상태 머신, JSON/YAML로 워크플로우 정의
- Lambda, ECS, Glue 등 AWS 서비스와 네이티브 통합
- 시각적 모니터링, 자동 재시도/에러 핸들링
- **적합**: AWS 중심 아키텍처, 서버리스 파이프라인

#### dbt (data build tool)
- SQL 기반 데이터 변환 프레임워크
- 모델 간 의존성 관리, 자동 문서화, 데이터 테스트 내장
- Git 기반 버전 관리, CI/CD 연동
- **적합**: ELT의 Transform 단계 전문, Analytics Engineering

### 데이터 품질 관리

데이터 파이프라인에서 품질 관리는 **신뢰할 수 있는 데이터 기반 의사결정**의 핵심이다.

| 검증 유형 | 내용 | 도구/방법 |
|-----------|------|----------|
| **스키마 검증** | 컬럼 타입, Null 허용, 필수 필드 | Great Expectations, dbt schema tests |
| **데이터 검증** | 값 범위, 유일성, 참조 무결성 | dbt tests, Soda Core |
| **신선도 검증** | 데이터 도착 시간, 지연 탐지 | Airflow SLA, Monte Carlo |
| **볼륨 검증** | 예상 대비 레코드 수 이상 탐지 | Custom checks, anomaly detection |

### 파이프라인 설계 원칙

1. **멱등성**: 동일 실행을 반복해도 결과가 동일 (MERGE/UPSERT 사용)
2. **점진적 처리 (Incremental)**: 전체 재처리 대신 변경분만 처리 (CDC, 워터마크)
3. **실패 복구**: 자동 재시도, Dead Letter Queue, 부분 실패 처리
4. **관측성**: 실행 로그, 메트릭, 데이터 리니지 추적

> **함께 보기:** [데이터 처리 아키텍처](#5-데이터-처리-아키텍처)에서 Lambda/Kappa Architecture를 확인하세요.
> **함께 보기:** [검색 시스템](#4-검색-시스템elasticsearch)에서 데이터 수집 후 Elasticsearch 인덱싱을 확인하세요.

---

## 9. CDN 캐시 전략

> **관련 문제:** [Q102](../questions/09_large_scale.md#q102-cdn-캐시-전략과-캐시-무효화invalidation의-고급-기법을-설명하시오-고급)
> **관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)
> **관련 네트워킹:** [01_networking - CDN](../questions/01_networking.md)

### Cache-Control 헤더 전략

CDN 캐시의 핵심은 **Cache-Control 헤더를 콘텐츠 유형에 따라 정밀하게 설정**하는 것이다.

| 콘텐츠 유형 | Cache-Control | 이유 |
|------------|---------------|------|
| 해시된 정적 파일 (app.3f2a1b.js) | `max-age=31536000, immutable` | 파일명에 해시 포함, 변경 시 새 URL |
| HTML (index.html) | `no-cache` 또는 `max-age=0, must-revalidate` | 항상 최신 버전을 가리키는 진입점 |
| API 응답 | `s-maxage=60, stale-while-revalidate=30` | CDN에서 1분 캐시, 브라우저 캐시와 분리 |
| 개인 데이터 | `private, no-store` | CDN에 절대 캐싱하지 않음 |

### 캐시 무효화 기법

#### 파일명 해시 (Cache Busting)
가장 효과적이고 비용이 없는 방법이다.

- 빌드 시 파일 콘텐츠의 해시를 파일명에 포함
- 콘텐츠 변경 → 해시 변경 → 새 URL → CDN에서 자연스럽게 새 캐시 생성
- HTML 파일이 새 URL을 참조하므로, HTML만 no-cache로 설정하면 됨

#### Surrogate Key (태그 기반 무효화)
여러 URL에 공통 태그를 부여하고, 태그 단위로 일괄 무효화하는 기법이다.

```
# Origin 응답 시 태그 부여
Surrogate-Key: product-123 category-electronics homepage-featured

# 상품 정보 변경 시 관련 캐시 일괄 무효화
POST /purge { "surrogate_key": "product-123" }
→ 상품 상세, 카테고리 목록, 홈페이지 등 관련 모든 캐시 무효화
```

- Fastly, Varnish, Cloudflare(Cache-Tag) 등에서 지원
- URL 기반 무효화 대비 **정밀하고 효율적**

#### Soft Purge

일반 Purge가 캐시를 즉시 삭제하여 Origin에 트래픽이 몰리는(Thundering Herd) 문제를 해결한다.

- 캐시를 삭제하지 않고 **stale 상태**로 전환
- 첫 번째 요청만 Origin으로 가고, 나머지는 stale 응답으로 서빙
- 백그라운드에서 Origin 응답을 받아 캐시 갱신

### 실무 종합 전략

```
[빌드 파이프라인]
  webpack → 정적 파일에 contenthash 추가
  → S3에 업로드 (max-age=1년)
  → HTML만 no-cache로 설정

[API 캐싱]
  Origin → Surrogate-Key 헤더 부여
  CDN → s-maxage=60 + stale-while-revalidate=30
  데이터 변경 시 → Soft Purge by Surrogate Key

[모니터링]
  Cache Hit Ratio 추적 (목표 >90%)
  Origin 부하 모니터링
  무효화 요청 빈도 추적
```

> **함께 보기:** [캐싱 전략](#1-캐싱-전략caching-strategy)에서 애플리케이션 레벨 캐싱을 확인하세요.
> **함께 보기:** [글로벌 아키텍처](#6-글로벌-아키텍처)에서 CloudFront를 활용한 엣지 전략을 확인하세요.
