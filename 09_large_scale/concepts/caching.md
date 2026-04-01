# 캐싱 전략 (Caching Strategies)

## 등장 배경

초기 웹 서비스는 모든 요청마다 데이터베이스에 직접 쿼리를 보냈다. 데이터베이스는 디스크 기반 저장소이므로 읽기 지연이 수 밀리초~수십 밀리초에 달한다. 사용자가 수천 명일 때는 문제가 없었지만, 트래픽이 초당 수만 건으로 증가하면 DB 커넥션 풀이 고갈되고 응답 시간이 급격히 느려졌다.

이 문제를 해결하기 위해 **자주 읽히는 데이터를 메모리(RAM)에 임시 보관**하는 캐싱 기법이 등장했다. RAM의 접근 지연은 약 100나노초로, 디스크 SSD의 약 100마이크로초(약 1,000배 빠름)보다 훨씬 빠르다. (출처: [Latency Numbers Every Programmer Should Know - Jeff Dean, Google](https://colin-scott.github.io/personal_website/research/interactive_latency.html))

---

## 1. 캐싱이 시스템 부하를 줄이는 원리 (Why)

캐싱의 핵심은 **동일한 데이터에 대한 반복 요청을 메모리에서 즉시 반환**하여 데이터베이스로의 쿼리 수를 줄이는 것이다.

```
캐시 히트율(Hit Rate)이란?
  = 캐시에서 바로 응답한 요청 수 / 전체 요청 수

캐시 히트율 90% → 100개 요청 중 10개만 DB에 도달 → DB 부하 1/10
캐시 히트율 99% → 100개 요청 중 1개만 DB에 도달 → DB 부하 1/100
```

이 수치는 단순 비례 계산이다. 히트율이 높을수록 DB에 도달하는 요청의 비율이 `(1 - 히트율)`로 줄어든다.

---

## 2. 캐싱 전략 비교 (How)

### 읽기 전략

캐시에서 데이터를 어떻게 가져오고, 캐시에 없을 때(Cache Miss) 어떻게 처리할지를 결정하는 전략이다.

| 전략 | 동작 메커니즘 | 장점 | 단점 |
|------|-------------|------|------|
| **Cache-Aside** | 애플리케이션이 먼저 캐시를 조회한다. Cache Miss이면 DB에서 읽어온 뒤 캐시에 저장한다. 캐시 인프라를 애플리케이션이 직접 제어한다. | 범용적. 캐시 장애 시 DB에서 직접 읽는 폴백(fallback)이 가능하다 | 최초 요청 시 반드시 Cache Miss가 발생한다 (Cold Start) |
| **Read-Through** | 캐시 라이브러리가 자동으로 DB를 조회하고 적재한다. 애플리케이션은 캐시에만 요청하면 된다. | 애플리케이션 코드가 단순해진다 | 캐시 인프라에 DB 조회 로직이 결합되어 의존도가 높아진다 |
| **Refresh-Ahead** | 캐시 항목의 TTL(Time To Live, 캐시 유효 기간)이 만료되기 전에 백그라운드 스레드가 미리 데이터를 갱신한다. | 자주 읽히는(Hot) 데이터에서 Cache Miss가 발생하지 않는다 | 실제로 읽히지 않는 데이터까지 갱신하면 리소스가 낭비된다 |

### 쓰기 전략

데이터가 변경될 때 캐시와 DB를 어떤 순서와 방식으로 갱신할지를 결정하는 전략이다.

| 전략 | 동작 메커니즘 | 장점 | 단점 |
|------|-------------|------|------|
| **Write-Through** | 데이터를 캐시에 쓰는 동시에 DB에도 동기적으로 쓴다. 두 쓰기가 모두 완료되어야 응답한다. | 캐시와 DB 데이터가 항상 일치한다 | DB 쓰기 지연이 응답 시간에 그대로 포함된다 |
| **Write-Behind (Write-Back)** | 데이터를 캐시에만 쓰고 즉시 응답한다. 캐시에 쌓인 변경 사항을 일정 간격(예: 1초)이나 일정 건수(예: 100건) 단위로 모아서 DB에 비동기 배치(batch) 기록한다. 이 방식이 빠른 이유는 (1) 클라이언트가 DB 쓰기를 기다리지 않고, (2) 여러 쓰기를 하나의 배치로 묶어 DB I/O 횟수를 줄이기 때문이다. | 쓰기 응답이 메모리 쓰기 수준으로 빠르다 (마이크로초 단위) | **캐시 노드 장애 시 아직 DB에 기록되지 않은 데이터가 유실된다.** 이를 완화하려면 캐시 복제(replication)를 설정하거나, 배치 간격을 짧게 잡아 유실 윈도우를 줄여야 한다 |
| **Write-Around** | DB에만 직접 쓰고, 캐시에는 쓰지 않는다. 해당 캐시 키가 존재하면 무효화(삭제)한다. | 쓰기 로직이 단순하다 | 변경된 데이터를 읽으려면 반드시 Cache Miss가 발생한다 |

---

## 3. Redis vs Memcached (What)

Redis와 Memcached는 모두 메모리 기반 키-값 저장소이지만, 설계 목표가 다르다.

| 구분 | Redis | Memcached |
|------|-------|-----------|
| **자료구조** | String, Hash, List, Set, Sorted Set, Stream 등 다양한 자료구조를 서버 측에서 지원 | Key-Value(문자열-문자열) 매핑만 지원 |
| **영속성** | RDB(주기적 스냅샷)/AOF(모든 쓰기 명령 로깅) 방식으로 디스크 저장 지원 | 미지원. 프로세스 재시작 시 모든 데이터가 유실된다 (순수 캐시 용도) |
| **클러스터** | Redis Cluster가 데이터를 16,384개 해시 슬롯에 자동 분산 | 클라이언트가 해시 함수로 어느 노드에 저장할지 직접 결정 |
| **복제** | Master-Replica 비동기 복제 지원 | 미지원 |
| **Pub/Sub** | 메시지 발행/구독 채널 지원 | 미지원 |
| **메모리 효율** | 자료구조별로 내부 인코딩이 다르며, 작은 객체에 대한 오버헤드가 존재한다 | **Slab Allocation** 방식으로 메모리를 관리한다. Slab Allocation이란 메모리를 미리 고정된 크기의 청크(chunk)로 나누어 할당하는 방식이다. 예를 들어 96B, 120B, 152B 등의 슬랩 클래스를 만들어두고, 100B 데이터가 들어오면 120B 청크에 배치한다. 이렇게 하면 메모리 할당/해제 시 발생하는 단편화(fragmentation)를 줄여 대량의 작은 객체를 효율적으로 저장할 수 있다 |
| **적합 용도** | 세션 관리, 실시간 랭킹, 작업 큐, 분산 락 등 다양한 데이터 처리 | 단순 키-값 캐싱, 대용량 오브젝트 캐싱 |

---

## 4. CDN 캐싱

CDN(Content Delivery Network)은 전 세계에 분산된 Edge 서버에 콘텐츠를 캐싱하여 사용자와 물리적으로 가까운 서버에서 응답하는 네트워크이다.

```
[사용자] → [CDN Edge 서버] → [Origin Shield] → [Origin Server]
               ↑ ~95% 캐시 히트           ↑ 나머지 ~5%만 원본 서버 도달
```

Origin Shield는 CDN Edge와 Origin Server 사이에 위치하는 중간 캐시 계층이다. 여러 Edge 서버가 동일한 콘텐츠를 Origin에 요청하는 대신, Origin Shield 한 곳에서 먼저 캐싱하여 Origin Server의 부하를 추가로 줄인다.

### Cache-Control 헤더 설계

HTTP 응답에 `Cache-Control` 헤더를 설정하여 브라우저와 CDN의 캐시 동작을 제어한다.

| 리소스 유형 | 헤더 | 설명 |
|------------|------|------|
| 해시된 정적 파일 (예: `app.a3f2.js`) | `max-age=31536000, immutable` | 1년 캐시. 파일 내용이 바뀌면 파일명의 해시도 바뀌므로 새 URL로 요청됨 |
| HTML | `no-cache, must-revalidate` | 매 요청마다 서버에 ETag(파일 해시값)를 보내 변경 여부를 확인한 뒤 응답 |
| API 응답 | `s-maxage=60, stale-while-revalidate=30` | CDN에서 60초 캐시. 만료 후 30초 동안은 이전 캐시를 반환하면서 백그라운드에서 새 데이터를 가져옴 |
| 개인정보 | `no-store, private` | 어디에도 캐시하지 않음. 민감 데이터에 필수 |

---

## 5. 캐시 무효화 전략

캐시된 데이터가 원본과 달라지는 것을 방지하기 위해, 적절한 시점에 캐시를 삭제하거나 갱신해야 한다.

| 기법 | 설명 | 적합 상황 |
|------|------|----------|
| **TTL 기반** | 만료 시간을 설정하고, 시간이 지나면 자동 삭제 | 약간의 데이터 불일치를 허용할 수 있는 경우 |
| **이벤트 기반** | 데이터가 변경될 때 애플리케이션이 해당 캐시 키를 즉시 삭제 | 실시간 데이터 정합성이 필요한 경우 |
| **버전/해시 기반** | 파일명에 콘텐츠 해시를 포함 (예: `app.a3f2.js`) | 정적 리소스. 내용이 바뀌면 URL이 달라지므로 자연스럽게 새 캐시가 생성됨 |
| **Surrogate Key** | 캐시 항목에 태그를 부여하고, 태그 단위로 선택적 삭제(Purge) | CDN에서 연관된 캐시를 일괄 삭제할 때 |

### 캐시 스탬피드(Cache Stampede) 방지

캐시 스탬피드(Thundering Herd라고도 부른다)는 인기 데이터의 캐시가 만료되는 순간, 해당 데이터를 요청하는 수천 개의 동시 요청이 모두 DB로 몰려 과부하를 일으키는 현상이다.

```
문제 상황:
  TTL 만료 → 동시에 1,000개 요청이 Cache Miss → 1,000개 DB 쿼리 동시 실행

해결 방법:
1. Mutex Lock: 하나의 요청만 DB 조회를 수행하고, 나머지 요청은 캐시가 갱신될 때까지 짧게 대기
2. Probabilistic Early Expiration: TTL 만료 전에 확률적으로 캐시를 갱신한다.
   갱신 확률 = exp(-TTL_remaining / beta) 형태로, 만료가 가까워질수록 갱신 확률이 높아진다
3. Stale-While-Revalidate: 만료된 캐시를 일단 클라이언트에 반환하고,
   백그라운드 스레드에서 새 데이터를 가져와 캐시를 교체한다
```

---

## 6. 실무 조합 패턴

| 시나리오 | 전략 조합 | 이유 |
|----------|----------|------|
| 상품 목록 (읽기 90%) | Cache-Aside + TTL 60초 | 범용적이며, 60초 이내의 데이터 지연은 상품 목록에서 허용 가능 |
| 실시간 랭킹 | Write-Behind + Redis Sorted Set | 랭킹 점수 갱신이 초당 수천 건 발생하므로 비동기 배치 쓰기로 DB 부하를 줄인다 |
| 사용자 세션 | Write-Through + Read-Through | 세션 데이터는 로그인 상태와 직결되므로 캐시-DB 정합성이 중요하다 |
| 인기 상품 상세 | Cache-Aside + Refresh-Ahead | 인기 상품은 TTL 만료 시 스탬피드 위험이 크므로 만료 전에 미리 갱신한다 |

---

## 실무 팁

- Redis 메모리 사용량은 `maxmemory-policy`를 반드시 설정하라. 기본값은 `noeviction`으로, 메모리가 가득 차면 새로운 쓰기 명령이 에러를 반환한다. 대부분의 캐시 용도에는 `allkeys-lru`(가장 오래 사용되지 않은 키를 삭제)가 적합하다.
- 캐시 키 네이밍 컨벤션을 초기에 정하라. 예: `{서비스}:{엔티티}:{ID}` → `product:detail:12345`
- Redis Cluster 사용 시 multi-key 연산(MGET 등)은 같은 해시 슬롯에 있는 키만 가능하다. 해시 태그(`{tag}`)를 활용하라. 예를 들어 `product:{123}:name`과 `product:{123}:price`는 `{123}`이 같으므로 동일 슬롯에 배치된다.

### 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 관리형 Redis | ElastiCache for Redis | Memorystore for Redis | Azure Cache for Redis |
| 관리형 Memcached | ElastiCache for Memcached | Memorystore for Memcached | - |
| CDN | CloudFront | Cloud CDN | Azure CDN / Front Door |

---

## 참고문헌

- [Amazon ElastiCache Best Practices](https://docs.aws.amazon.com/AmazonElastiCache/latest/red-ug/BestPractices.html)
- [Redis Caching Patterns](https://redis.io/docs/latest/develop/use/client-side-caching/)
- [Google Cloud Memorystore Documentation](https://cloud.google.com/memorystore/docs/redis/overview)
- [AWS Caching Best Practices - Well-Architected](https://aws.amazon.com/caching/best-practices/)
- [Latency Numbers Every Programmer Should Know](https://colin-scott.github.io/personal_website/research/interactive_latency.html)
