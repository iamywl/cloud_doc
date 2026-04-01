# 이커머스 DB 설계 예제 (RDBMS + NoSQL 혼합)

## 등장 배경

초기 이커머스 시스템은 단일 RDBMS로 모든 데이터를 관리했다. 사용자, 상품, 주문, 장바구니, 검색, 추천까지 하나의 MySQL에 담았다. 트래픽이 적을 때는 문제없었으나, 사용자가 수백만 명으로 성장하면서 한계가 드러났다:

1. **전문검색 성능**: RDBMS의 `LIKE '%키워드%'` 쿼리는 인덱스를 사용할 수 없어 풀 테이블 스캔이 발생한다. 상품 100만 개에서 검색 시 수 초가 걸린다.
2. **장바구니 지연**: 장바구니는 빈번하게 변경되는 임시 데이터인데, RDBMS의 트랜잭션 오버헤드가 불필요하게 크다.
3. **상품 카탈로그 스키마**: 전자제품(CPU, RAM, 화면크기)과 의류(사이즈, 소재, 색상)의 속성이 완전히 다른데, 하나의 고정 스키마로 표현하면 NULL 컬럼이 대량 발생한다.
4. **추천 시스템**: "이 상품을 산 사용자가 함께 산 상품"은 관계 탐색 쿼리인데, RDBMS의 JOIN은 깊이가 깊어질수록 성능이 급락한다.

이러한 문제를 해결하기 위해, 데이터 특성에 맞는 여러 DB를 조합하는 **Polyglot Persistence(다종 영속성)** 아키텍처가 필요하다.

---

## 1. 요구사항 분석

| 기능 | 데이터 특성 | 핵심 요구 | 적합 DB |
|------|-----------|----------|---------|
| 사용자/인증 | 정형, 관계형 | ACID, 일관성 | PostgreSQL |
| 상품 카탈로그 | 반정형, 카테고리별 속성 다양 | 유연한 스키마, 검색 | MongoDB |
| 주문/결제 | 정형, 트랜잭션 | ACID 필수, 감사 추적 | PostgreSQL |
| 장바구니 | 임시, 빈번한 변경 | 저지연, 세션 기반 | Redis |
| 재고 | 정형, 실시간 정합성 | 강한 일관성, 동시성 제어 | PostgreSQL + Redis |
| 상품 검색 | 전문검색, 필터링 | 역색인, 패싯 검색 | Elasticsearch |
| 추천 | 관계 탐색 | 그래프 순회 | Neptune |

## 2. 전체 아키텍처

### 왜 이런 구조인가

각 DB는 특정 데이터 패턴에 최적화되어 있다. PostgreSQL은 트랜잭션과 관계형 데이터에, MongoDB는 유연한 스키마에, Redis는 서브밀리초 지연에, Elasticsearch는 전문검색에 최적이다. Kafka를 이벤트 버스로 사용하여 서비스 간 느슨한 결합을 유지한다.

### 구조

```
┌──────────────────────────────────────────────────────┐
│                    API Gateway                        │
│                        │                              │
│         ┌──────────────┼──────────────┐              │
│         ▼              ▼              ▼              │
│   [사용자 서비스]  [상품 서비스]  [주문 서비스]        │
│         │              │              │              │
│         ▼              ▼              ▼              │
│   [PostgreSQL]    [MongoDB]     [PostgreSQL]         │
│   (사용자/인증)   (상품 카탈로그) (주문/결제/재고)     │
│                        │              │              │
│                        ▼              │              │
│                 [Elasticsearch]       │              │
│                 (상품 검색)            │              │
│                                       ▼              │
│   [Redis]                        [Kafka]             │
│   (장바구니/세션/캐시)            (이벤트 스트림)      │
│                                       │              │
│                                       ▼              │
│                                 [Neptune]            │
│                                 (추천 그래프)         │
└──────────────────────────────────────────────────────┘
```

## 3. DB별 상세 설계

### PostgreSQL - 사용자/주문

#### 왜 PostgreSQL인가

사용자 인증, 주문, 결제, 재고는 데이터 정합성이 절대적으로 중요하다. 잔액이 부족한데 결제가 성공하거나, 재고가 0인데 주문이 생성되면 비즈니스 손실이 발생한다. ACID 트랜잭션을 보장하는 RDBMS가 적합하다.

```sql
[users]                    [orders]
  id (PK)                    id (PK)
  email (UNIQUE)             user_id (FK → users.id)
  password_hash              status (enum: PENDING/PAID/SHIPPED/COMPLETED)
  created_at                 total_amount
                             created_at

[order_items]              [inventory]
  id (PK)                    product_id (PK)
  order_id (FK → orders.id)  quantity       -- 현재 재고 수량
  product_id                 version        -- 낙관적 락용 버전 번호
  quantity                   reserved       -- 예약된 수량 (결제 대기 중)
  price                      updated_at
```

#### 재고 차감 -- 낙관적 락(Optimistic Lock) 메커니즘

**낙관적 락(Optimistic Lock)**: 데이터 충돌이 드물다고 가정하고, 락을 사전에 잡지 않는 동시성 제어 기법이다. 대신 데이터를 읽을 때 버전(version) 필드를 함께 읽고, 수정할 때 해당 버전이 여전히 일치하는지 확인한다.

```sql
-- 동작 과정:
-- 1. 재고를 조회할 때 현재 version을 함께 읽는다
SELECT quantity, version FROM inventory WHERE product_id = 'PROD-001';
-- 결과: quantity=50, version=3

-- 2. 재고를 차감할 때 WHERE 절에 version 조건을 포함한다
UPDATE inventory
SET quantity = quantity - 1,
    version = version + 1       -- 버전을 1 증가시킨다
WHERE product_id = 'PROD-001'
  AND version = 3               -- 읽었을 때의 버전과 일치해야 실행
  AND quantity > 0;             -- 재고가 0 이상이어야 실행

-- 3. 다른 트랜잭션이 먼저 수정하여 version이 4가 되었다면:
--    WHERE 조건 불일치 → UPDATE 영향 행 = 0 → 애플리케이션에서 감지
--    → 재시도 (최대 3회, 지수 백오프: 100ms → 200ms → 400ms)
```

**비관적 락(Pessimistic Lock, `SELECT ... FOR UPDATE`)과의 차이**: 비관적 락은 읽는 시점에 행을 잠가서 다른 트랜잭션이 대기하게 한다. 동시 접근이 많으면 대기 시간이 길어져 처리량이 떨어진다. 낙관적 락은 충돌 시 재시도하므로, 충돌 빈도가 낮은 환경(대부분의 이커머스)에서 더 높은 처리량을 제공한다.

### MongoDB - 상품 카탈로그

#### 왜 MongoDB인가

전자제품의 속성(CPU, RAM, 화면크기)과 의류의 속성(사이즈, 소재, 색상)은 완전히 다르다. RDBMS에서는 모든 가능한 속성을 컬럼으로 만들어야 하므로 대부분이 NULL이 된다. MongoDB는 JSON 문서 구조이므로, 카테고리별로 다른 속성을 자유롭게 저장할 수 있다.

```json
{
  "_id": "PROD-001",
  "name": "노트북 X1",
  "category": "electronics",
  "price": 1500000,
  "attributes": {
    "cpu": "M3 Pro",
    "ram": "16GB",
    "storage": "512GB SSD"
  },
  "variants": [
    {"color": "silver", "sku": "X1-SLV", "stock": 50},
    {"color": "black", "sku": "X1-BLK", "stock": 30}
  ],
  "reviews_summary": {
    "avg_rating": 4.5,
    "count": 234
  }
}
```

- 카테고리별 속성이 다름 → `attributes` 필드에 자유 구조로 저장
- 변형(variants)을 **내장 문서(Embedded Document)**로 저장 → 상품 조회 시 단일 쿼리로 모든 정보 획득 (JOIN 불필요)

### Redis - 장바구니/캐시

#### 왜 Redis인가

장바구니는 사용자가 페이지를 이동할 때마다 읽고 쓰는 데이터다. RDBMS에 저장하면 매번 트랜잭션 오버헤드가 발생한다. Redis는 인메모리(DRAM)에 저장하므로 서브밀리초 지연으로 읽기/쓰기가 가능하다.

```
장바구니 (Hash 자료구조):
  HSET cart:user123 "PROD-001" '{"qty":2,"price":1500000}'
  HSET cart:user123 "PROD-002" '{"qty":1,"price":50000}'
  EXPIRE cart:user123 604800  (TTL 7일 -- 7일간 비활성 장바구니 자동 삭제)

상품 캐시 (String 자료구조):
  SET product:PROD-001 '{...}' EX 3600  (TTL 1시간 캐시)

재고 카운터 (Atomic 연산):
  DECR inventory:PROD-001
  -- Redis의 DECR은 원자적(atomic)이므로 동시 요청에서도 정확한 차감 보장
  -- Redis의 재고 값은 PostgreSQL과 주기적으로 동기화한다 (최종 일관성)
```

## 4. 데이터 동기화

### 왜 동기화가 필요한가

각 서비스가 독립된 DB를 사용하므로, 한 서비스에서 발생한 변경이 다른 서비스의 DB에 자동으로 반영되지 않는다. Kafka를 이벤트 버스로 사용하여 비동기로 동기화한다.

```
[상품 서비스]
  MongoDB ──Change Stream──→ Kafka ──→ Elasticsearch (검색 인덱스 갱신)
          (MongoDB의 oplog 기반        ──→ Redis (캐시 무효화/갱신)
           실시간 변경 캡처)           ──→ Neptune (추천 그래프 갱신)

[주문 서비스]
  PostgreSQL ──Debezium CDC──→ Kafka ──→ 분석 DB (주문 통계)
             (WAL 기반 변경 캡처)       ──→ 알림 서비스 (주문 확인 이메일)

데이터 일관성 모델: 최종 일관성 (Eventual Consistency)
  MongoDB 변경 → Kafka 전파 → Elasticsearch 반영까지 수초~수십초 소요
  이 기간 동안 검색 결과와 실제 데이터가 일시적으로 불일치할 수 있다
```

## 5. 성능 최적화 포인트

| 영역 | 전략 | 상세 |
|------|------|------|
| 상품 목록 | Redis에 인기 상품 캐시, MongoDB 읽기 복제본 | 캐시 Hit 시 서브밀리초, Miss 시 MongoDB Replica에서 조회 |
| 검색 | Elasticsearch에 역색인 + 자동완성 | 역색인(Inverted Index): 단어 → 문서 매핑으로 전문검색 최적화 |
| 주문 생성 | Saga 패턴으로 분산 트랜잭션 처리 | 주문 → 결제 → 재고 차감을 순차 실행, 실패 시 보상 트랜잭션 |
| 재고 | Redis 원자적 연산 + PostgreSQL 최종 동기화 | DECR로 실시간 차감, 주기적으로 PostgreSQL과 정합성 검증 |
| 장바구니 | Redis (인증 사용자) + Cookie (비인증 사용자) | 비인증 사용자는 브라우저 Cookie에 장바구니 저장, 로그인 시 Redis로 병합 |
| 읽기 부하 | CQRS: 쓰기는 PostgreSQL, 읽기는 비정규화 뷰 | 주문 내역 조회용 비정규화 테이블을 별도로 유지 |

## 6. 주의사항

- **낙관적 락 재시도**: version 불일치로 UPDATE 영향 행이 0이면 재시도 로직을 수행한다. 최대 3회 재시도 + 지수 백오프(100ms, 200ms, 400ms)를 적용하여 과도한 재시도로 인한 부하를 방지한다.
- **Redis 장바구니 영속성**: Redis는 기본적으로 인메모리이므로 장애 시 데이터가 유실될 수 있다. RDB(주기적 스냅샷) 또는 AOF(Append Only File, 모든 쓰기 명령을 로그로 기록)를 활성화하거나, 중요한 장바구니는 PostgreSQL에도 비동기로 백업한다.
- **Elasticsearch 동기화 지연**: Change Stream/CDC 기반 동기화는 수초~수십초의 지연이 발생한다. UI에서 "검색 결과가 최신 정보와 다를 수 있습니다"라는 안내를 제공하거나, 상품 상세 페이지에서는 항상 MongoDB 원본을 조회한다.
- **MongoDB 인덱스**: 카테고리별 자주 쿼리되는 속성에는 복합 인덱스를 반드시 생성한다 (예: `{category: 1, price: 1}`). 인덱스가 없으면 Collection Scan(전체 문서 순회)이 발생하여 성능이 급락한다.

---

## 참고문헌 (References)

- [Martin Fowler - Polyglot Persistence](https://martinfowler.com/bliki/PolyglotPersistence.html)
- [MongoDB 공식 문서 - 데이터 모델링](https://www.mongodb.com/docs/manual/data-modeling/)
- [Redis 공식 문서 - 데이터 타입](https://redis.io/docs/data-types/)
- [Elasticsearch 공식 문서](https://www.elastic.co/guide/en/elasticsearch/reference/current/index.html)
- [Debezium CDC 공식 문서](https://debezium.io/documentation/)
