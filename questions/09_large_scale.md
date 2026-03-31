# 09. 대규모 시스템 (Large Scale Systems) - 문제

> 대규모 트래픽 처리 및 시스템 설계 핵심 개념을 점검하는 Q94~Q102 문제입니다.
> 각 문제의 답안을 토글로 확인할 수 있습니다.

---

## Q94. 캐싱 전략(Cache Aside, Write Through, Write Behind)을 비교하고, 적합한 상황을 서술하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 주요 캐싱 전략 비교

| 전략 | 동작 방식 | 장점 | 단점 |
|------|----------|------|------|
| **Cache Aside (Lazy Loading)** | 읽기 시 캐시 확인 → Miss 시 DB 조회 후 캐시 적재 | 가장 범용적, 필요한 데이터만 캐싱 | 최초 요청 시 Cache Miss, 데이터 불일치 가능 |
| **Write Through** | 쓰기 시 캐시와 DB를 동시에 갱신 | 캐시에 항상 최신 데이터 유지 | 쓰기 지연 증가, 읽히지 않는 데이터도 캐싱 |
| **Write Behind (Write Back)** | 쓰기 시 캐시만 갱신 → 비동기로 DB 반영 | 초고속 쓰기 성능 | 캐시 장애 시 데이터 유실 위험 |

### 추가 전략

| 전략 | 동작 방식 | 적합한 상황 |
|------|----------|------------|
| **Read Through** | 캐시 레이어가 자동으로 DB 조회 및 적재 | 애플리케이션 코드 단순화 |
| **Refresh Ahead** | TTL 만료 전에 백그라운드에서 미리 갱신 | 핫 데이터의 Cache Miss 방지 |

### 적합한 상황
- **Cache Aside**: 읽기 비율이 높은 일반적인 웹 서비스 (가장 보편적)
- **Write Through**: 읽기/쓰기가 균형적이고 데이터 정합성이 중요한 경우
- **Write Behind**: 로그 수집, 조회수 카운터 등 초고속 쓰기가 필요한 경우
- **Refresh Ahead**: 인기 상품 상세 등 핫 데이터가 명확한 경우

**관련 풀이:** [09_large_scale 솔루션 - 캐싱 전략](../solutions/09_large_scale.md#1-캐싱-전략caching-strategy)
**관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)

</details>

---

## Q95. 메시지 큐(Kafka, SQS, RabbitMQ)를 비교하고, 각각 적합한 상황을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 메시지 큐 비교

| 구분 | Apache Kafka | AWS SQS | RabbitMQ |
|------|-------------|---------|----------|
| **유형** | 분산 이벤트 스트리밍 플랫폼 | 완전 관리형 큐 서비스 | AMQP 기반 메시지 브로커 |
| **처리량** | 초당 수백만 메시지 | 거의 무제한 (자동 스케일) | 초당 수만 메시지 |
| **메시지 보존** | 설정 기간 동안 보존 (기본 7일) | 처리 후 삭제 (최대 14일) | ACK 후 삭제 |
| **순서 보장** | 파티션 내 순서 보장 | FIFO 큐에서 보장 (Standard는 미보장) | 큐 단위 FIFO 보장 |
| **컨슈머 모델** | Pull 기반, Consumer Group | Pull 기반 | Push/Pull 모두 지원 |
| **라우팅** | 토픽 + 파티션 | 큐 단위 | Exchange → Binding → Queue (복잡 라우팅) |
| **운영 부담** | 높음 (클러스터 관리) | 없음 (서버리스) | 중간 |

### 적합한 상황
- **Kafka**: 실시간 이벤트 스트리밍, 로그 수집, 대용량 데이터 파이프라인, 이벤트 소싱
- **SQS**: 서버리스 아키텍처, 간단한 비동기 처리, Lambda 트리거, 운영 부담 최소화
- **RabbitMQ**: 복잡한 메시지 라우팅(Topic/Header 기반), 요청-응답 패턴, 우선순위 큐

**관련 풀이:** [09_large_scale 솔루션 - 메시지 큐](../solutions/09_large_scale.md#2-메시지-큐message-queue)
**관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)

</details>

---

## Q96. 대용량 파일 업로드 시스템을 설계하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 핵심 설계 요소

#### 1. Pre-signed URL
```
Client → API Server: 업로드 요청
API Server → S3: Pre-signed URL 생성
API Server → Client: Pre-signed URL 반환
Client → S3: 직접 업로드 (서버 부하 없음)
```
- 서버를 거치지 않고 클라이언트가 S3에 직접 업로드
- 만료 시간 설정으로 보안 확보
- 서버의 네트워크/CPU 부하 제거

#### 2. Multipart Upload
- 대용량 파일을 여러 파트(5MB~5GB)로 분할 업로드
- 각 파트를 병렬로 전송하여 속도 향상
- 완료 후 S3가 자동으로 파트 결합

#### 3. Resumable Upload (이어받기)
- 업로드 중 네트워크 단절 시 이어서 업로드 가능
- 각 파트의 ETag를 추적하여 완료된 파트 스킵
- 클라이언트에서 진행률 표시 가능

#### 4. 후처리 파이프라인
```
S3 Upload → S3 Event → Lambda: 바이러스 스캔 (ClamAV)
                              → Lambda: 메타데이터 추출
                              → Lambda: 썸네일 생성
                              → DynamoDB: 상태 업데이트
```

### 아키텍처 전체 흐름
```
[Client] → API GW → Lambda(Pre-signed URL 생성)
    ↓
[Client] → S3(Multipart Upload)
    ↓ (S3 Event Notification)
[Lambda: 바이러스 스캔] → [Lambda: 트랜스코딩/리사이즈] → [DynamoDB: 완료 기록]
```

**관련 풀이:** [09_large_scale 솔루션 - 대용량 파일 업로드](../solutions/09_large_scale.md#3-대용량-파일-업로드)
**관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)

</details>

---

## Q97. 초대규모 검색 시스템(Elasticsearch)의 아키텍처와 튜닝 전략을 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### Elasticsearch 클러스터 아키텍처

| 노드 유형 | 역할 | 권장 사양 |
|-----------|------|----------|
| **Master Node** | 클러스터 상태 관리, 인덱스 생성/삭제, 샤드 할당 | 3대 (고가용성), 낮은 CPU/메모리 |
| **Data Node** | 데이터 저장 및 검색/집계 수행 | 고 CPU/메모리/디스크, 수평 확장 |
| **Coordinating Node** | 클라이언트 요청 수신, 결과 취합 (Scatter-Gather) | 중간 CPU/메모리, LB 뒤에 배치 |
| **Ingest Node** | 인덱싱 전 데이터 전처리 (파이프라인) | 전처리 부하에 따라 조정 |

### 샤드 설계 원칙
- 샤드 1개당 20~40GB 권장
- Primary 샤드 수는 인덱스 생성 후 변경 불가 → 신중하게 결정
- Replica 샤드로 읽기 성능 및 가용성 확보
- 과도한 샤드 수는 오버헤드 증가 (클러스터 상태 관리 부하)

### 튜닝 전략

| 영역 | 전략 |
|------|------|
| **인덱싱 성능** | Bulk API 사용, refresh_interval 늘리기 (30s), replica 0으로 초기 적재 |
| **검색 성능** | 적절한 매핑(keyword vs text), 캐시 활용, filter context 사용 |
| **ILM (Index Lifecycle Management)** | Hot → Warm → Cold → Delete 단계별 관리 |
| **메모리** | JVM Heap은 물리 메모리의 50% 이하 (최대 31GB), 나머지는 OS 캐시 |

### ILM 정책 예시
```
Hot (SSD, 0~7일) → Warm (HDD, 7~30일) → Cold (Frozen, 30~90일) → Delete (90일+)
```

**관련 풀이:** [09_large_scale 솔루션 - 검색 시스템](../solutions/09_large_scale.md#4-검색-시스템elasticsearch)
**관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)

</details>

---

## Q98. 실시간 데이터 처리 파이프라인(Lambda Architecture vs Kappa Architecture)을 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### Lambda Architecture

```
                    ┌──────────────────────────┐
                    │     Batch Layer          │
  Data Source ──────┤  (Hadoop/Spark Batch)    ├──→ Serving Layer
                    │     → Batch View         │      (Druid/
                    ├──────────────────────────┤       Cassandra)
                    │     Speed Layer          │         ↓
                    │  (Spark Streaming/Flink) ├──→  Query
                    │     → Real-time View     │
                    └──────────────────────────┘
```

- **Batch Layer**: 전체 데이터를 주기적으로 처리하여 정확한 결과 생성
- **Speed Layer**: 최신 데이터를 실시간으로 처리하여 근사 결과 제공
- **Serving Layer**: 두 결과를 병합하여 최종 응답

### Kappa Architecture

```
  Data Source → Message Queue (Kafka) → Stream Processor (Flink) → Serving Layer
                      ↑ 재처리 시 동일 파이프라인에서 replay
```

- 스트림 처리 **단일 파이프라인**으로 모든 처리를 수행
- 재처리가 필요하면 Kafka의 오프셋을 되감아 재실행

### 비교

| 구분 | Lambda Architecture | Kappa Architecture |
|------|--------------------|--------------------|
| **구성** | Batch + Speed + Serving | Stream only |
| **복잡도** | 높음 (2개 파이프라인 유지) | 낮음 (1개 파이프라인) |
| **정확성** | 배치로 최종 정확성 보장 | 스트림 처리의 정확성에 의존 |
| **재처리** | 배치 레이어에서 전체 재처리 | Kafka 오프셋 리플레이 |
| **적합한 경우** | 배치/실시간 요구사항이 다를 때 | 실시간 처리만으로 충분할 때 |

### 실무 선택 기준
- **Lambda**: 금융 정산, 광고 과금 등 정확성이 최우선인 경우
- **Kappa**: 실시간 추천, 이상 탐지, 로그 분석 등 스트림 처리가 주인 경우

**관련 풀이:** [09_large_scale 솔루션 - 데이터 처리 아키텍처](../solutions/09_large_scale.md#5-데이터-처리-아키텍처)
**관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)

</details>

---

## Q99. 글로벌 서비스(DAU 1억)의 전체 아키텍처를 설계하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 전체 아키텍처 개요

```
[사용자] → CloudFront(Edge) → Route 53(지연시간 기반 라우팅)
                ↓
        ┌──────────────────────────────────────┐
        │         리전 A (us-east-1)           │
        │  ALB → ECS/EKS → DynamoDB Global    │
        │         ↕ Kafka MirrorMaker          │
        │         리전 B (ap-northeast-2)       │
        │  ALB → ECS/EKS → DynamoDB Global    │
        └──────────────────────────────────────┘
```

### 계층별 설계

#### 엣지 계층
- **CloudFront**: 정적 콘텐츠 캐싱, Lambda@Edge로 동적 처리
- **Route 53**: 지연시간 기반 라우팅 + 헬스체크 기반 장애 조치
- **WAF**: 엣지에서 DDoS/Bot 차단

#### 리전별 독립 운영 (Cell Architecture)
- 각 리전이 독립적으로 동작하는 **Cell 단위** 설계
- Cell 장애가 전체 시스템으로 전파되지 않음
- Cell 단위 배포 및 롤백 가능

#### 데이터 계층
- **DynamoDB Global Tables**: 리전 간 자동 복제 (수 초 이내)
- **Aurora Global Database**: 리전 간 읽기 복제 (1초 미만 지연)
- **ElastiCache Global Datastore**: 리전 간 Redis 복제

#### 이벤트/메시징
- **Kafka MirrorMaker 2.0**: 리전 간 이벤트 복제
- 각 리전 독립 Kafka 클러스터 + 크로스 리전 미러링

### DAU 1억 규모 산정
- 피크 시 TPS: ~100만 (DAU의 10배 / 86400초 * 피크 계수)
- CDN 캐시 히트율 90% → Origin TPS ~10만
- 리전별 5만 TPS 처리 설계

**관련 풀이:** [09_large_scale 솔루션 - 글로벌 아키텍처](../solutions/09_large_scale.md#6-글로벌-아키텍처)
**관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)

</details>

---

## Q100. 마이크로서비스 환경에서의 분산 트랜잭션과 데이터 일관성 보장 전략을 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 분산 트랜잭션의 문제
마이크로서비스에서는 각 서비스가 독립 DB를 가지므로 단일 ACID 트랜잭션이 불가능하다.

### SAGA 패턴

#### Choreography (이벤트 기반)
```
주문 서비스 → [주문 생성 이벤트] → 결제 서비스 → [결제 완료 이벤트] → 재고 서비스
                                   ↓ 실패 시
                              [결제 실패 이벤트] → 주문 서비스: 보상 트랜잭션 (주문 취소)
```

#### Orchestration (중앙 조율)
```
SAGA Orchestrator → 주문 서비스: 주문 생성
                  → 결제 서비스: 결제 처리
                  → 재고 서비스: 재고 차감
                  ← 실패 시 역순으로 보상 트랜잭션 실행
```

### Transactional Outbox 패턴
```
[서비스 DB]
  ┌──────────────────┐
  │ 비즈니스 테이블    │  ← 하나의 로컬 트랜잭션으로
  │ Outbox 테이블     │  ← 동시에 기록
  └──────────────────┘
         ↓ (CDC / Polling)
  Message Broker (Kafka)
```
- 이벤트 발행과 DB 변경의 원자성을 보장
- Debezium(CDC)으로 Outbox 테이블 변경 감지 → Kafka로 발행

### 멱등성 (Idempotency)
- 동일한 요청을 여러 번 수행해도 결과가 동일하도록 설계
- Idempotency Key를 헤더에 포함하여 중복 처리 방지
- 재시도 시 안전한 시스템 구축의 핵심

### 최종 일관성 (Eventual Consistency)
- 강한 일관성(Strong Consistency) 대신 최종 일관성을 수용
- 일시적 불일치를 허용하되, 결국 모든 서비스의 데이터가 동기화됨

**관련 풀이:** [09_large_scale 솔루션 - 분산 트랜잭션](../solutions/09_large_scale.md#7-분산-트랜잭션)
**관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)

</details>

---

## Q101. 데이터 파이프라인(ETL/ELT)의 설계와 오케스트레이션을 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### ETL vs ELT

| 구분 | ETL (Extract-Transform-Load) | ELT (Extract-Load-Transform) |
|------|------------------------------|------------------------------|
| **변환 위치** | 중간 스테이징 서버에서 변환 | 데이터 웨어하우스 내부에서 변환 |
| **적합한 환경** | 온프레미스, 정형 데이터 | 클라우드 DW (BigQuery, Redshift, Snowflake) |
| **확장성** | 변환 서버의 스케일에 제한 | DW의 컴퓨팅 파워 활용 (MPP) |
| **유연성** | 스키마 사전 정의 필요 | 원본 데이터 보존, 사후 변환 가능 |

### 오케스트레이션 도구

| 도구 | 특징 | 적합한 상황 |
|------|------|------------|
| **Apache Airflow** | DAG 기반 워크플로우, Python 네이티브, 풍부한 Operator | 복잡한 데이터 파이프라인, 다양한 소스 |
| **AWS Step Functions** | 서버리스, 시각적 워크플로우, AWS 네이티브 통합 | AWS 중심 아키텍처, 서버리스 파이프라인 |
| **dbt (data build tool)** | SQL 기반 변환, 테스트/문서화 내장, Git 연동 | ELT의 T(Transform) 단계 전문 |

### 데이터 품질 관리

| 단계 | 검증 항목 | 도구 |
|------|----------|------|
| **스키마 검증** | 컬럼 타입, Null 허용 여부 | Great Expectations, dbt tests |
| **데이터 검증** | 범위, 유일성, 참조 무결성 | dbt tests, Soda |
| **신선도 검증** | 데이터 도착 시간, 지연 감지 | Monte Carlo, Airflow SLA |
| **볼륨 검증** | 예상 레코드 수 대비 이상 탐지 | Custom Airflow checks |

### 파이프라인 설계 원칙
- **멱등성**: 동일 파이프라인 재실행 시 동일 결과
- **점진적 처리**: 전체 재처리 대신 변경분(CDC)만 처리
- **실패 복구**: 재시도 정책, Dead Letter Queue, 알림

**관련 풀이:** [09_large_scale 솔루션 - 데이터 파이프라인](../solutions/09_large_scale.md#8-데이터-파이프라인etlelt)
**관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)

</details>

---

## Q102. CDN 캐시 전략과 캐시 무효화(Invalidation)의 고급 기법을 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### CDN 캐시 전략

#### Cache-Control 헤더 설계

| 디렉티브 | 설명 | 사용 예 |
|----------|------|---------|
| `max-age=31536000` | 1년간 캐시 (불변 리소스) | 해시된 정적 파일 (app.3f2a1b.js) |
| `s-maxage=3600` | CDN에서만 1시간 캐시 | API 응답 (브라우저 캐시와 분리) |
| `no-cache` | 매번 Origin에 재검증 요청 | 자주 변경되는 HTML |
| `no-store` | 캐시 금지 | 개인정보, 인증 페이지 |
| `stale-while-revalidate=60` | 만료 후 60초간 캐시 제공 + 백그라운드 갱신 | 약간의 지연을 허용하는 콘텐츠 |

### 캐시 무효화 고급 기법

#### 1. 파일명 해시 (Cache Busting)
```
app.js → app.3f2a1b.js
style.css → style.a8c9d2.css
```
- 콘텐츠가 변경되면 파일명이 바뀌므로 자동으로 새 캐시 생성
- `max-age=31536000` (1년)과 함께 사용
- 가장 효과적이고 비용이 없는 방법

#### 2. Surrogate Key (태그 기반 무효화)
```
Origin 응답 헤더: Surrogate-Key: product-123 category-electronics
무효화 요청:      PURGE /tag/product-123
```
- 하나의 태그로 관련된 모든 캐시를 선택적 무효화
- Fastly, Varnish 등에서 지원
- 수천 개 URL을 일일이 무효화할 필요 없음

#### 3. Soft Purge
```
일반 Purge: 캐시 즉시 삭제 → 모든 요청이 Origin으로 몰림 (Thundering Herd)
Soft Purge: 캐시를 stale 상태로 전환 → stale 응답 제공하며 백그라운드 갱신
```
- Origin 부하를 분산시키면서 캐시를 갱신
- `stale-while-revalidate`와 유사한 효과

#### 4. 실무 전략 조합
```
정적 파일: 파일명 해시 + max-age=1년
HTML:      no-cache + ETag (매번 재검증)
API 응답:  s-maxage=60 + Surrogate Key + Soft Purge
```

**관련 풀이:** [09_large_scale 솔루션 - CDN 캐시 전략](../solutions/09_large_scale.md#9-cdn-캐시-전략)
**관련 시스템 설계:** [06_large_scale_traffic](../system_design/06_large_scale_traffic.md)

</details>
