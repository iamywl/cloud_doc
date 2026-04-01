# 멀티리전 & 글로벌 아키텍처

## 등장 배경

초기 클라우드 서비스는 단일 리전(예: AWS 서울 리전)에서 운영하는 것이 일반적이었다. 그러나 서비스가 글로벌화되면서 다음과 같은 문제가 발생했다:

- **물리적 거리에 의한 지연**: 서울에서 미국 사용자에게 서비스하면 네트워크 왕복 시간(RTT)만 ~180ms가 소요된다. 사용자 체감 응답 시간에 서버 처리 시간까지 더하면 수백 ms가 된다. Amazon의 연구에 따르면 100ms의 지연 증가가 매출 1%를 감소시킨다 (출처: Greg Linden, Amazon, 2006).
- **단일 리전 장애 리스크**: 2019년 AWS US-East-1 리전 장애 시 해당 리전에만 의존하던 서비스들이 수시간 동안 중단되었다.
- **데이터 규제(Data Sovereignty)**: EU의 GDPR(General Data Protection Regulation, 일반 데이터 보호 규정)은 EU 시민의 개인정보를 EU 역내에 저장하도록 요구한다. 한국 개인정보보호법도 국외 이전 시 별도 동의를 요구한다.

이러한 문제를 해결하기 위해 여러 지리적 리전에 인프라를 분산 배치하는 **멀티리전 아키텍처**가 등장했다.

---

## 1. 글로벌 아키텍처 유형

### 왜 여러 유형이 존재하는가

글로벌 서비스라고 해서 모두 같은 구조를 가지지 않는다. 데이터 일관성 요구, 비용, 운영 복잡도에 따라 적합한 유형이 다르다.

| 유형 | 구조 | 장점 | 단점 | 적합한 상황 |
|------|------|------|------|-------------|
| **Active-Passive** | 1개 Active 리전 + N개 Standby 리전 | 구현 단순, 데이터 일관성 보장 쉬움 | 리전 장애 시 전환(Failover) 시간 소요 | DR(재해 복구) 목적, 비용 민감 |
| **Active-Active** | 모든 리전이 동시에 트래픽 처리 | 저지연(사용자 가까운 리전), 고가용성 | 데이터 충돌 해결이 복잡 | 글로벌 서비스, 200ms 이내 응답 필요 |
| **Follow-the-Sun** | 시간대별로 Active 리전 전환 | 운영 효율 (야간 리전은 스케일다운) | 전환 자동화 필수 | 24시간 글로벌 고객 지원 |

### Active-Active 아키텍처

모든 리전이 동시에 읽기/쓰기를 처리하는 가장 진보된 형태다. 대신 데이터 충돌 해결이 필수적이다.

```
┌─ 서울 리전 ──────┐    ┌─ 버지니아 리전 ──┐
│  [App Cluster]   │    │  [App Cluster]   │
│  [Local Cache]   │←──→│  [Local Cache]   │
│  [DB Primary]    │    │  [DB Primary]    │
└────────┬─────────┘    └────────┬─────────┘
         │       양방향 복제       │
         └────────────────────────┘
              ↑
         [Global LB]  ← 지연시간 기반 라우팅
              ↑
         [사용자 요청]
```

## 2. 멀티리전 배포 전략

### 데이터 복제 방식

데이터를 여러 리전에 복제하는 방식은 일관성과 지연 사이의 트레이드오프를 결정한다.

| 방식 | 동작 원리 | 지연 | 일관성 | 사용 사례 |
|------|-----------|------|--------|-----------|
| **동기 복제** | 쓰기 요청 시 모든 복제본에 반영 완료 후 응답 | 높음 (리전 간 RTT 추가) | 강한 일관성 | 금융 거래 |
| **비동기 복제** | 쓰기 요청 즉시 응답 후 백그라운드로 복제 | 낮음 | 최종 일관성 (복제 지연 중 불일치 가능) | 소셜 미디어 |
| **반동기 복제** | 최소 1개 이상의 복제본 반영 확인 후 응답 | 중간 | 부분 보장 | 읽기 분산, 일반 트랜잭션 |

### 충돌 해결 전략 (Active-Active)

Active-Active에서 두 리전이 동시에 같은 데이터를 수정하면 충돌이 발생한다. 이를 해결하는 세 가지 전략:

```
1. Last Writer Wins (LWW):
   - 타임스탬프가 가장 최신인 쓰기가 최종 값으로 채택
   - 단순하지만, 밀리초 차이로 먼저 쓴 값이 사라질 수 있음 (데이터 손실 위험)
   - 적합: 프로필 업데이트, 시청 기록 등 최신 값이 중요한 경우

2. CRDT (Conflict-free Replicated Data Types):
   수학적으로 충돌이 불가능하도록 설계된 데이터 구조다.
   어떤 순서로 병합하든 항상 동일한 결과가 보장된다.

   구체적 예시:
   - G-Counter (Grow-only Counter):
     서울 리전: {서울: 5, 버지니아: 0}  → 서울에서 +5
     버지니아 리전: {서울: 0, 버지니아: 3}  → 버지니아에서 +3
     병합 결과: {서울: 5, 버지니아: 3}  → 합계 = 8
     → 각 리전의 카운터를 독립 관리하고, 읽기 시 합산. 충돌이 원천적으로 불가능

   - G-Set (Grow-only Set):
     서울 리전: {A, B}를 추가
     버지니아 리전: {B, C}를 추가
     병합 결과: {A, B, C}  → 합집합. 어떤 순서로 병합해도 결과 동일

   - LWW-Register: 타임스탬프 기반으로 최신 값을 채택하는 단일 값 레지스터

   Redis의 CRDB(Conflict-free Replicated Database)와 
   DynamoDB Global Tables가 내부적으로 CRDT를 사용한다.

3. Application-level 해결:
   - 충돌을 감지하고 사용자에게 선택을 위임
   - Git의 merge conflict처럼, 양쪽 버전을 모두 보여주고 사용자가 결정
   - 가장 정확하지만 구현이 복잡하고 사용자 경험에 영향
```

## 3. Latency 기반 라우팅

### 왜 Latency 기반 라우팅이 필요한가

멀티리전에 인프라를 배치했다면, 사용자 요청을 **가장 가까운(지연이 낮은) 리전**으로 보내야 효과가 있다. 이를 자동으로 처리하는 것이 Latency 기반 라우팅이다.

### DNS 기반 라우팅

```
사용자 (서울) → DNS 쿼리 (api.example.com)
  → Route 53 Latency-based Routing
    → 서울 리전 IP 반환 (서울 사용자에게 가장 낮은 지연)
    → 서울 리전 App으로 요청 전달
```

| 라우팅 정책 | 라우팅 기준 | 사용 사례 |
|-------------|------------|-----------|
| **Latency-based** | AWS가 측정한 네트워크 지연 시간 | 글로벌 서비스의 기본 라우팅 |
| **Geolocation** | 사용자의 국가/대륙 | 규제 준수 (EU 사용자 → EU 리전), 콘텐츠 현지화 |
| **Geoproximity** | 물리적 거리 + 편향값(bias) | 특정 리전으로 트래픽을 더 보내거나 줄일 때 |
| **Weighted** | 관리자가 설정한 가중치 비율 | 점진적 리전 이전 (새 리전에 10% → 50% → 100%) |
| **Failover** | 헬스체크 결과 | Active-Passive DR 구성 |

### CDN과의 연계

**CDN(Content Delivery Network)**은 전 세계 엣지 로케이션에 콘텐츠를 캐싱하여, 사용자와 가장 가까운 위치에서 콘텐츠를 전달하는 서비스다.

```
┌─ Edge Location (서울) ────────────┐
│  CloudFront / Akamai              │
│  - 정적 콘텐츠 캐싱 (이미지, JS, CSS)│
│  - 동적 콘텐츠: Origin 서버로 전달   │
│  - Lambda@Edge로 엣지 컴퓨팅       │
│    (사용자 가까운 위치에서 로직 실행)  │
└───────────────────────────────────┘
```

## 4. 데이터 동기화 패턴

### Cross-Region 데이터 전략

모든 데이터를 모든 리전에 복제하면 비용이 높고 충돌 관리가 복잡해진다. 데이터 유형별로 적합한 전략을 선택하는 것이 중요하다.

```
패턴 1: Global Primary (쓰기 집중)
  - 단일 리전에서만 쓰기, 다른 리전은 Read Replica(읽기 전용 복제본)
  - 쓰기 시 Primary 리전으로 전달되므로 지연 발생
  - 하지만 충돌이 원천적으로 불가능 (쓰기 지점이 하나)
  - 적합: 사용자 프로필, 구독/결제 등 쓰기 빈도가 낮고 일관성이 중요한 데이터

패턴 2: Regional Primary (도메인 분할)
  - 데이터 도메인별로 Primary 리전을 다르게 지정
  - 예: 한국 사용자 데이터는 서울이 Primary, 미국 사용자 데이터는 버지니아가 Primary
  - 각 사용자는 가까운 리전에서 쓰기 → 저지연
  - 도메인별 분리로 충돌 최소화
  - 적합: 사용자별 데이터가 지역적으로 분리 가능한 경우

패턴 3: Multi-Primary (완전 분산)
  - 모든 리전에서 읽기/쓰기 가능
  - CRDT 또는 충돌 해결 로직 필수
  - 가장 복잡하지만, 모든 리전에서 최저 지연으로 쓰기 가능
  - 적합: 글로벌 협업 도구, SNS 좋아요/카운터 등
```

### AWS 글로벌 데이터 서비스

| 서비스 | 글로벌 기능 | 복제 지연 |
|--------|-------------|-----------|
| **Aurora Global DB** | 최대 5개 리전으로 복제, 리전 장애 시 Read Replica를 Primary로 승격 | 1초 미만 (출처: AWS Aurora 문서) |
| **DynamoDB Global Tables** | 멀티리전 Active-Active, LWW 기반 자동 충돌 해결 | 보통 1초 이내 |
| **ElastiCache Global Datastore** | Redis 크로스리전 복제, 읽기 전용 | 보통 1초 이내 |
| **S3 Cross-Region Replication** | 객체 스토리지 리전 간 복제 | 대부분 15분 이내 (SLA 없음) |

## 5. 멀티리전 설계 고려사항

### 네트워크 지연 참고값

```
같은 AZ 내:         < 1ms     (같은 데이터센터 건물 내)
같은 리전 다른 AZ:   1~2ms    (같은 도시 내 다른 데이터센터)
서울 ↔ 도쿄:        ~30ms    (해저 케이블 경유)
서울 ↔ 버지니아:     ~180ms   (태평양 횡단)
서울 ↔ 프랑크푸르트:  ~230ms   (유럽까지)
```

이 값은 네트워크 전파 지연(light propagation delay)에 의한 물리적 하한이다. 실제 애플리케이션 응답 시간은 여기에 서버 처리 시간이 추가된다.

### 체크리스트

| 항목 | 고려 사항 |
|------|-----------|
| **데이터 주권** | GDPR, 개인정보보호법에 따른 데이터 저장 위치 제한. 위반 시 전 세계 매출 4%까지 과징금 (GDPR) |
| **비용** | 리전 간 데이터 전송 비용: AWS 기준 $0.02/GB (같은 대륙) ~ $0.09/GB (대륙 간). 복제 대상 데이터를 최소화해야 함 |
| **복잡성** | 리전 추가 시 운영/모니터링 복잡도가 비선형적으로 증가. 2개 리전 → 1개 복제 경로, 3개 리전 → 3개 복제 경로 |
| **테스트** | 리전 간 장애 시뮬레이션 (Chaos Engineering). Netflix Chaos Monkey가 대표 도구 |
| **배포** | 리전 간 순차 배포 (Canary per Region): 한 리전에서 먼저 배포 검증 후 나머지 리전에 확산 |
| **모니터링** | 글로벌 대시보드, 리전별 SLA(Service Level Agreement) 추적 |

> 멀티리전은 **필요한 만큼만** 구성하는 것이 원칙이다. 대부분의 서비스는 단일 리전 + 다중 AZ(보통 3개 AZ)로 99.99% 가용성을 달성할 수 있다.

### 클라우드별 글로벌 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 글로벌 DB | Aurora Global DB, DynamoDB Global Tables | Cloud Spanner (자동 글로벌 일관성) | Cosmos DB (Multi-region) |
| 글로벌 캐시 | ElastiCache Global Datastore | Memorystore | Azure Cache Global Replication |
| DNS 라우팅 | Route 53 | Cloud DNS | Traffic Manager |
| CDN | CloudFront | Cloud CDN | Azure CDN / Front Door |
| 글로벌 LB | Global Accelerator | Cloud Load Balancing (Global) | Front Door |

### 실무 팁

- Cross-Region 데이터 전송 비용은 일반적으로 $0.02~0.09/GB이므로, 복제 대상 데이터를 최소화. 로그, 임시 데이터는 복제 대상에서 제외
- 멀티리전 구성 시 IaC(Infrastructure as Code, 예: Terraform)로 리전 간 일관된 인프라 배포가 필수. 수동 구성은 리전 간 설정 불일치(Configuration Drift)를 유발한다
- 리전 장애 테스트(Chaos Engineering)를 분기 1회 이상 수행 권장. 실제 장애 발생 시 Failover가 기대대로 동작하는지 검증해야 한다

---

## 참고문헌 (References)

- [Multi-Region Architecture on AWS](https://docs.aws.amazon.com/whitepapers/latest/aws-multi-region-fundamentals/aws-multi-region-fundamentals.html)
- [Multi-Region Web Applications on Google Cloud](https://cloud.google.com/architecture/serving-users-multi-region)
- [Azure Multi-Region Deployment](https://learn.microsoft.com/en-us/azure/architecture/reference-architectures/app-service-web-app/multi-region)
- [Amazon Aurora Global Database](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-global-database.html)
- [CRDT - Conflict-free Replicated Data Types](https://crdt.tech/)
- [GDPR Official Text](https://gdpr.eu/)
