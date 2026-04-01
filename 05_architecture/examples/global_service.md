# 글로벌 서비스 아키텍처 설계 예제

## 등장 배경

단일 리전(예: AWS 서울)에서만 운영되는 서비스가 글로벌 사용자를 대상으로 확장할 때, 다음과 같은 문제에 직면한다:

- **물리적 지연**: 서울 서버에서 미국 사용자에게 응답하면 네트워크 왕복(RTT)만 ~180ms. 여기에 서버 처리 시간을 더하면 200ms를 초과하여 사용자 체감 속도가 크게 저하된다.
- **단일 리전 장애**: 리전 전체 장애 시 글로벌 서비스가 완전히 중단된다.
- **데이터 규제**: GDPR(EU 일반 데이터 보호 규정)은 EU 시민의 개인정보를 EU 역내에 저장하도록 요구한다.

이 예제는 이러한 문제를 멀티리전 아키텍처로 해결하는 방법을 다룬다.

---

## 시나리오

한국, 미국, 유럽에 사용자가 분포한 동영상 스트리밍 서비스를 글로벌 아키텍처로 설계한다. 각 리전에서 200ms 이내 응답을 보장해야 한다.

## 1. 글로벌 아키텍처 구성

```
                    [Route 53]
                  Latency-based      ← 사용자에게 가장 가까운(지연이 낮은) 리전으로 라우팅
                    Routing
            ┌─────────┼─────────┐
            ↓         ↓         ↓
     ┌──────────┐┌──────────┐┌──────────┐
     │ 서울     ││ 버지니아 ││ 프랑크   │
     │ (ap-ne-2)││ (us-e-1) ││ (eu-w-1) │
     │          ││          ││          │
     │ [App]   ││ [App]   ││ [App]   │
     │ [Cache] ││ [Cache] ││ [Cache] │
     │ [DB-R]  ││ [DB-P]  ││ [DB-R]  │
     └──────────┘└──────────┘└──────────┘
         ↑            ↑           ↑
         └──── Aurora Global DB ──┘
              (비동기 복제 < 1초)
```

**Route 53 Latency-based Routing**: AWS가 전 세계 네트워크 지연을 주기적으로 측정하여, 사용자의 DNS 쿼리에 가장 낮은 지연을 가진 리전의 IP를 반환한다.

**Aurora Global DB**: AWS의 관계형 DB 서비스. 하나의 Primary 리전(버지니아)에서 쓰기를 처리하고, 다른 리전에 1초 이내로 비동기 복제한다 (출처: AWS Aurora Global Database 문서).

## 2. 데이터 분류 및 저장 전략

모든 데이터를 모든 리전에 복제하면 비용과 복잡도가 급증한다. 데이터 유형별로 적합한 전략을 선택하는 것이 핵심이다.

| 데이터 유형 | 전략 | 이유 |
|-------------|------|------|
| **사용자 프로필** | Global Primary (버지니아에서만 쓰기) | 쓰기 빈도 낮음(프로필 수정은 드묾), 일관성 중요 (결제 정보 포함) |
| **시청 기록** | Regional Primary (사용자 위치 기반) | 한국 사용자의 시청 기록은 서울이 Primary → 저지연 쓰기. 최종 일관성 허용 |
| **콘텐츠 메타데이터** | Global Read Replica | 읽기 빈도 매우 높음(매 요청마다 조회), 변경은 드묾(콘텐츠 등록 시에만) |
| **구독/결제** | Global Primary (단일 리전에서만 쓰기) | 강한 일관성 필수. 두 리전에서 동시에 결제하면 이중 과금 위험 |
| **추천 데이터** | 리전별 독립 생성 | 지역별 시청 패턴이 다름. 리전 간 동기화 불필요 |

### 캐싱 전략

캐싱을 3개 계층으로 구성하여, 요청이 Origin(원본 서버)까지 도달하는 비율을 최소화한다.

```
Layer 1: CloudFront (글로벌 엣지, 사용자와 가장 가까운 위치)
  - 동영상 스트리밍: HLS/DASH 세그먼트(수 초 단위 영상 조각) 캐싱
  - 썸네일/포스터: 장기 캐싱 (변경 빈도 낮음)
  - 캐시 적중률 목표: 95%+ → Origin 전송 비용 95% 절감

Layer 2: ElastiCache (리전별 Redis, 애플리케이션과 같은 리전)
  - 콘텐츠 메타데이터: TTL 5분 (변경 시 최대 5분 내 반영)
  - 사용자 세션: TTL 30분 (로그인 상태 유지)
  - 추천 결과: TTL 1시간 (추천 모델 갱신 주기에 맞춤)

Layer 3: Application Cache (Pod 내부 메모리, 네트워크 호출 불필요)
  - 설정 값, 피처 플래그: TTL 1분
  - 가장 빠르지만 Pod 재시작 시 사라짐
```

## 3. 동영상 스트리밍 흐름

```
1. 재생 요청
   사용자(서울) → CloudFront 서울 엣지 → 가장 가까운 엣지 로케이션에서 처리

2. 콘텐츠 전달
   ┌─ 캐시 HIT (95% 목표) → 엣지에서 바로 스트리밍 (지연 최소)
   └─ 캐시 MISS (5%)     → Origin(S3)에서 가져온 후 엣지에 캐싱 → 스트리밍

3. Origin 구성 (S3에 원본 영상 저장)
   ┌── S3 (서울) ──── 원본 영상 업로드 위치
   ├── S3 (버지니아) ── Cross-Region Replication (자동 복제)
   └── S3 (프랑크) ─── Cross-Region Replication (자동 복제)
   
   CloudFront Origin Group:
     Primary: 사용자에게 가장 가까운 리전의 S3
     Fallback: 다른 리전의 S3 (Primary S3 장애 시 자동 전환)
```

## 4. 리전별 서비스 구성

### 각 리전 공통 스택

모든 리전에 동일한 구조를 배포한다. IaC(Infrastructure as Code, 예: Terraform)로 리전 간 일관성을 보장한다.

```
┌─ Region Stack ────────────────────────┐
│  [ALB] → [EKS Cluster]               │
│           ├─ API Service (x5 Pod)     │  ← 핵심 API 처리
│           ├─ Recommendation (x3 Pod)  │  ← ML 기반 추천
│           ├─ Search Service (x3 Pod)  │  ← Elasticsearch 연동
│           └─ Streaming Service (x5 Pod)│  ← 영상 메타데이터, 재생 URL 생성
│                                       │
│  [ElastiCache Redis Cluster]          │  ← 세션, 메타데이터 캐싱
│  [Aurora Read Replica / Primary]      │  ← 버지니아만 Primary, 나머지 Read Replica
│  [Elasticsearch] (검색)               │  ← 콘텐츠 검색
│  [S3] (영상 원본)                     │  ← 영상 파일 저장
│  [Kafka / MSK] (이벤트)              │  ← 서비스 간 비동기 이벤트
└───────────────────────────────────────┘
```

## 5. 장애 대응 (Failover)

### 리전 장애 시나리오

**Failover(장애 전환)**란 운영 중인 리전에 장애가 발생했을 때, 트래픽을 정상 리전으로 자동 전환하는 과정이다.

```
서울 리전 장애 발생:
1. Route 53 헬스체크 실패 감지 (~30초)
   → Route 53이 30초 간격으로 서울 리전의 /health 엔드포인트를 호출
   → 연속 3회 실패 시 Unhealthy로 판정

2. DNS TTL 만료 후 트래픽 자동 전환
   → 서울 리전 IP가 DNS 응답에서 제외됨
   → DNS TTL(보통 60초)이 만료되면 클라이언트가 새 IP를 받음

3. 서울 사용자 → 도쿄 또는 버지니아로 라우팅
   → Latency-based Routing에 의해 차선의 리전으로 자동 전환

4. Aurora Global DB: Read Replica → Primary 승격 (~1분)
   → 서울이 Read Replica였으므로 영향 없음
   → 만약 Primary(버지니아) 장애 시, 다른 리전의 Replica를 Primary로 승격

RTO(Recovery Time Objective, 복구 시간 목표): < 5분
RPO(Recovery Point Objective, 복구 시점 목표): < 1초 (비동기 복제 지연)
```

### Failover 자동화

| 단계 | 자동화 도구 | 동작 |
|------|-------------|------|
| 감지 | Route 53 Health Check | 30초 간격 HTTP 헬스체크 |
| DNS 전환 | Route 53 Failover Policy | Unhealthy 리전을 DNS에서 자동 제외 |
| DB 승격 | Aurora Global DB | Read Replica를 Primary로 자동 승격 (약 1분) |
| 알림 | CloudWatch + PagerDuty | 운영팀에 즉시 통보 (Slack, 전화) |

## 6. 데이터 규제 준수

글로벌 서비스에서 데이터 규제는 법적 의무이며, 위반 시 막대한 과징금이 부과될 수 있다.

| 규제 | 요구사항 | 대응 | 위반 시 제재 |
|------|----------|------|-------------|
| **GDPR** (EU) | EU 시민의 개인정보(PII)를 EU 역내에 저장 | 프랑크푸르트 리전에 EU 사용자 PII 격리 저장 | 전 세계 매출의 최대 4% 과징금 |
| **CCPA** (미국 캘리포니아) | 사용자의 데이터 삭제 요청 권리 보장 | 글로벌 삭제 파이프라인 구축 (모든 리전에서 삭제) | 건당 $2,500~$7,500 벌금 |
| **개인정보보호법** (한국) | 국외 이전 시 사전 동의 필요 | 서울 리전 우선 저장, 동의 기반으로만 이전 | 전체 매출의 최대 3% 과징금 |

```
데이터 격리 구현:
EU 사용자 → Route 53 Geolocation 라우팅 → 프랑크푸르트 리전
  → EU 전용 DB에만 PII(이름, 이메일, 결제정보) 저장
  → Cross-Region 복제 시 PII 필드를 마스킹하거나 복제 대상에서 제외
  → 비PII 데이터(시청 기록 등)만 글로벌 복제
```

## 7. 비용 최적화

멀티리전은 비용이 높으므로, 각 항목별 최적화 전략이 중요하다.

| 항목 | 전략 | 절감 효과 | 근거 |
|------|------|-----------|------|
| 데이터 전송 | CloudFront 캐시 적중률 95%+ 달성 | Origin 전송 비용 95% 감소 | 캐시에서 직접 응답하면 Origin S3까지 요청이 가지 않음 |
| 컴퓨팅 | 비피크 시간대(새벽 2~8시) 스케일다운 | 30~40% 절감 | HPA Min Replicas를 시간대별 조절 |
| 스토리지 | 비인기 콘텐츠를 S3 IA(Infrequent Access)/Glacier로 이전 | 스토리지 비용 60% 절감 | S3 Standard $0.023/GB vs Glacier $0.004/GB |
| 리전 간 복제 | 필수 데이터만 선별 복제 (로그, 임시 데이터 제외) | 전송 비용 최소화 | Cross-Region 전송 $0.02~0.09/GB |
| 트랜스코딩 | Spot Instance(여유 용량 EC2) 활용 | 컴퓨팅 비용 70% 절감 | Spot은 On-Demand 대비 60~90% 저렴 (중단 가능하지만 트랜스코딩은 재시도 가능) |

---

## 참고문헌 (References)

- [AWS Multi-Region Fundamentals](https://docs.aws.amazon.com/whitepapers/latest/aws-multi-region-fundamentals/aws-multi-region-fundamentals.html)
- [Serving Users from Multiple Regions - Google Cloud](https://cloud.google.com/architecture/serving-users-multi-region)
- [Amazon Aurora Global Database](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-global-database.html)
- [GDPR Compliance - AWS](https://aws.amazon.com/compliance/gdpr-center/)
- [Amazon CloudFront - Developer Guide](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Introduction.html)
