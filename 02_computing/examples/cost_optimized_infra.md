# 비용 최적화 컴퓨팅 인프라 설계 예제

## 등장 배경

스타트업은 제한된 예산으로 빠르게 서비스를 출시하고 성장시켜야 한다. 전통적인 온프레미스 방식은 초기 서버 구매 비용이 높아 스타트업에 부담이 컸다. 클라우드는 초기 투자 없이 사용량에 비례한 과금(pay-as-you-go)을 제공하지만, 아키텍처를 잘못 설계하면 불필요한 비용이 빠르게 누적된다. 이 예제에서는 **월 $5,000 예산 내에서 DAU(일일 활성 사용자) 10만 명 규모의 모바일 앱 백엔드**를 운영하는 비용 최적화 전략을 설계한다.

---

## 시나리오

스타트업이 월 $5,000 예산으로 B2C 모바일 앱 백엔드를 운영한다. DAU 10만 명, 비용 효율성이 최우선이며, 트래픽은 주간에 집중된다.

---

## 1. 전체 아키텍처

### 왜 이 아키텍처인가?

비용 최적화의 핵심 원칙은 (1) 유휴 시간에 과금되지 않는 서버리스 우선, (2) 상시 구동이 필요한 컴포넌트만 최소 사양으로 운영, (3) 관리형 서비스를 활용하여 운영 인력 비용 절감이다.

```
                [CloudFront + S3]
                (정적 자산 CDN: 프리 티어 범위 내 거의 무료)
                      │
                [API Gateway]
                (HTTP API — REST API 대비 71% 저렴)
                      │
         ┌────────────┼────────────┐
         │            │            │
   [Lambda]     [ECS Fargate]  [Spot Fleet]
   (이벤트)     (API 서버)      (배치)
         │            │            │
         └────────────┼────────────┘
                      │
         ┌────────────┼────────────┐
         │            │            │
   [DynamoDB]   [Aurora]      [ElastiCache]
   (On-Demand)  (Serverless)  (t4g.small)
```

API Gateway HTTP API: REST API 대비 기능이 간소화된(인증/변환 기능 제한) 대신 요금이 71% 저렴한 API 관리 서비스. 대부분의 REST/WebSocket 워크로드에 충분하다.
Fargate: EC2 인스턴스를 직접 관리하지 않고 컨테이너만 정의하면 AWS가 인프라를 자동 관리하는 서버리스 컨테이너 실행 엔진.

---

## 2. 계층별 비용 최적화

### 프론트엔드 (정적 콘텐츠)

```
CloudFront + S3 정적 호스팅:
  React SPA(Single Page Application) + 이미지/영상을 S3에 저장하고
  CloudFront CDN으로 전 세계 엣지 로케이션에서 제공

  비용:
    S3: $0.023/GB 저장 + $0.09/GB 전송 (us-east-1)
    CloudFront: $0.085/GB (아시아 엣지 로케이션)
    → 월 100GB 전송 기준: ~$10/월

  최적화 기법:
    → S3 Intelligent-Tiering: 접근 패턴에 따라 자동으로 스토리지 클래스 전환
      (자주 접근하는 데이터는 Standard, 30일 미접근 시 Infrequent Access로 이동)
    → CloudFront 캐싱: 동일 콘텐츠 요청의 90%를 엣지에서 응답 → Origin(S3) 요청 감소
    → gzip/Brotli 압축: 텍스트 기반 자산(HTML/CSS/JS) 전송량 60% 감소
```

### API 서버

```
혼합 전략: Fargate (상시 API) + Lambda (이벤트 처리)

  왜 혼합하는가?
  → 상시 트래픽이 있는 메인 API는 Fargate가 비용 효율적 (Cold Start 없음)
  → 간헐적으로 발생하는 이벤트(이미지 리사이즈 등)는 Lambda가 유리 (유휴 비용 0)

  Fargate (메인 API):
    Task 정의: 0.5 vCPU + 1GB 메모리
    상시 2개 Task (최소 가용성 — 1개 Task 장애 시에도 서비스 유지)
    피크 시 최대 8개 Task (ECS Service Auto Scaling / HPA로 자동 확장)
    비용: 2 Task × $0.04/hr × 730hr = $58/월

  Lambda (이벤트 처리):
    이미지 리사이즈, 푸시 알림, 결제 웹훅 처리
    비용: 100만 요청 × 200ms 평균 실행시간 × 128MB = ~$3/월
    (Lambda 프리 티어: 월 100만 요청 + 40만 GB-초 무료)

  API Gateway (HTTP API):
    REST API 대비 71% 저렴 (출처: AWS API Gateway 요금 페이지)
    100만 요청: $1/월
```

### 데이터베이스

```
Aurora Serverless v2:
  트래픽에 따라 자동으로 용량이 조절되는 관리형 MySQL/PostgreSQL 호환 DB.
  용량 단위는 ACU(Aurora Capacity Unit)이며, 1 ACU = 약 2GB 메모리 + 상응하는 CPU 성능의 조합이다.

  최소 0.5 ACU, 최대 8 ACU로 설정
  → 야간 (트래픽 최소): 0.5 ACU ($0.06/hr) = $1.44/일
  → 주간 (트래픽 집중): 평균 2 ACU ($0.24/hr) = $3.84/일
  → 월간: ~$130

비교:
  Aurora Provisioned (db.r6g.large — 고정 사양):
    $0.26/hr × 730hr = $190/월 (24시간 고정 과금)
  
  Aurora Serverless v2:
    야간 자동 축소 → ~$130/월 (32% 절감)
    → DAU 10만 수준에서 야간 트래픽이 주간의 10% 미만인 서비스에 효과적
```

---

## 3. 인스턴스 비용 최적화

### Graviton 전환 — 왜 ARM인가?

AWS Graviton은 ARM 아키텍처 기반 프로세서로, x86 대비 전력 효율이 높아 동일 성능을 더 저렴하게 제공한다. 인터프리터 언어(Python, Node.js, Ruby)와 JIT 컴파일 언어(Java)는 별도 재컴파일 없이 바로 ARM에서 실행 가능하다.

```
x86 → Graviton 전환 효과:

  Before: m6i.large (Intel x86)
    $0.096/hr × 730hr = $70/월

  After: m7g.large (Graviton3 ARM)
    $0.082/hr × 730hr = $60/월
    → 14% 비용 절감 + 최대 25% 성능 향상
    (출처: AWS Graviton 프로세서 페이지 — Graviton3 기준,
     SPECjbb, SPEC CPU 2017 등 벤치마크에서 측정)

적용 대상:
  ✅ Node.js API 서버: 즉시 전환 (ARM 네이티브 실행)
  ✅ Python 배치 스크립트: 즉시 전환
  ✅ 컨테이너: Docker Buildx로 Multi-arch 빌드 (amd64 + arm64 동시 지원)
  ⚠️ C/C++ 네이티브 바이너리: ARM용 재컴파일 필요
```

### Right-Sizing

Right-Sizing은 실제 사용량 대비 과잉 프로비저닝된 인스턴스를 적정 크기로 줄이는 과정이다. AWS Compute Optimizer가 CloudWatch 지표를 분석하여 자동으로 추천한다.

```
Compute Optimizer 분석 결과 예시:

  API 서버 (m6i.xlarge → m7g.large):
    CPU 평균: 15% → Over-provisioned (vCPU 4개 중 대부분 유휴)
    메모리 평균: 30% → Over-provisioned
    → 절반 크기 + Graviton 전환으로 $40/월 절감

  Redis (r6g.large → t4g.small):
    메모리 사용: 800MB / 13GB (6% 사용)
    → 대폭 Over-provisioned
    → t4g.small (2GB 메모리)로 전환, $100/월 절감
    → t4g는 버스트 모델이지만, Redis 캐시 용도로 CPU 사용이 낮으므로 적합
```

---

## 4. 스케줄 기반 최적화

개발/테스트 환경은 업무 시간에만 필요하므로, 비업무 시간에 자동으로 중지하여 비용을 73% 절감한다.

```
개발/테스트 환경:
  업무 시간 (09~18시, 평일)만 운영:
    EventBridge Rule → Lambda 함수 트리거
    → 09:00: EC2 Start, RDS Start
    → 18:00: EC2 Stop, RDS Stop

  월간 운영 시간: 9hr × 22일 = 198hr (730hr 대비 73% 절감)

  절감:
    개발 EC2 3대: $70 × 3 × 73% = $153/월
    개발 RDS:     $130 × 73% = $95/월
    총: $248/월 절감
```

---

## 5. 비용 모니터링 체계

비용 최적화는 일회성이 아닌 지속적 활동이다. 예산 초과를 사전에 감지하고, 유휴 리소스를 정기적으로 식별해야 한다.

```
┌─ 예산 알림 ──────────────────────────┐
│ AWS Budgets:                         │
│   월 $5,000 예산 설정                 │
│   80% ($4,000) 도달 → Slack 경고     │
│   100% ($5,000) 도달 → 이메일 + Slack│
│   예측 초과 (현재 추세 기반) → 즉시 알림│
└──────────────────────────────────────┘

┌─ 비용 최적화 자동화 ──────────────────┐
│ Lambda + EventBridge:                │
│   매일: 유휴 리소스 탐지 알림          │
│     (미사용 EIP, 저활용 EBS 볼륨 등)  │
│   매주: Compute Optimizer 추천 리포트 │
│   매월: RI/SP 추천 분석               │
└──────────────────────────────────────┘
```

---

## 6. 월간 비용 내역

| 서비스 | 구성 | 월간 비용 |
|--------|------|----------|
| CloudFront + S3 | 정적 호스팅 | $15 |
| API Gateway | HTTP API | $5 |
| ECS Fargate | API 서버 (2~8 Task) | $120 |
| Lambda | 이벤트 처리 | $5 |
| Aurora Serverless | 0.5~8 ACU | $130 |
| DynamoDB | On-Demand 과금 | $50 |
| ElastiCache | t4g.small | $30 |
| CloudWatch | 로그/메트릭 | $20 |
| 데이터 전송 | 리전 내/외 | $25 |
| **총합** | | **$400/월** |

(us-east-1 기준 추정값. 실제 비용은 트래픽 패턴과 데이터 양에 따라 변동)

---

## 7. 성장 단계별 전략

서비스가 성장하면 아키텍처와 비용 구조도 변해야 한다. 각 단계에서 최적의 아키텍처가 다르다.

| 단계 | DAU | 아키텍처 | 월간 비용 |
|------|-----|---------|----------|
| **초기** | ~10만 | Fargate + Serverless | $400 |
| **성장** | 10~50만 | Fargate + RI + Spot | $1,500 |
| **확장** | 50~200만 | EKS + RI + Graviton | $3,500 |
| **대규모** | 200만+ | EKS + Multi-Region | $8,000+ |

```
성장 단계별 전환 트리거:

  Fargate 비용 > 동일 워크로드의 EC2 비용
    → ECS on EC2 또는 EKS로 전환 (인스턴스를 직접 관리하는 대신 비용 절감)
  
  단일 DB 성능 한계 도달 (쿼리 지연 증가, CPU 포화)
    → Aurora Read Replica(읽기 전용 복제본) 추가 또는 DynamoDB Sharding

  단일 리전 지연 한계 (해외 사용자 응답 시간 >200ms)
    → 멀티 리전 + Global Accelerator(AWS 글로벌 네트워크 경유로 지연 단축)

  비용 예측 가능한 상시 워크로드 확보
    → RI / Savings Plan 도입 (1년 약정으로 최대 72% 절감)
```

---

## 실무 팁

- API Gateway HTTP API는 REST API 대비 71% 저렴하며, JWT 인증, CORS, 라우팅 등 대부분의 기능을 지원한다. WAF 연동이나 API 키 사용량 제한이 필요한 경우에만 REST API를 사용한다 (출처: AWS API Gateway 요금 페이지)
- Aurora Serverless v2의 최소 ACU(0.5 ACU)는 약 1GB 메모리 + 상응하는 CPU 성능을 제공한다. 야간 트래픽이 적은 서비스에서 자동 축소로 큰 비용 절감 효과가 있다
- Fargate Spot은 일반 Fargate 대비 최대 70% 할인이며, 비필수 태스크(배치, 분석)에 적합하다. 회수 시 120초 전 SIGTERM이 전송된다
- S3 Intelligent-Tiering은 월 $0.0025/1,000 오브젝트의 모니터링 비용이 발생한다. 소형 파일이 매우 많은 경우(예: 수백만 개의 1KB 파일) 모니터링 비용이 저장 비용을 초과할 수 있으므로, 이 경우 수동 Lifecycle 정책이 유리하다
- CloudFront + S3 정적 호스팅의 월 1TB 전송 비용: 약 $85 (아시아 리전 기준, CloudFront 요금 페이지 참고)

---

## 참고문헌 (References)

- [AWS Well-Architected Framework - 비용 최적화 기둥](https://docs.aws.amazon.com/wellarchitected/latest/cost-optimization-pillar/welcome.html)
- [AWS Compute Optimizer 사용 설명서](https://docs.aws.amazon.com/compute-optimizer/latest/ug/what-is-compute-optimizer.html)
- [AWS Fargate 요금](https://aws.amazon.com/fargate/pricing/)
- [AWS Aurora Serverless v2 사용 설명서](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2.html)
- [AWS API Gateway 요금 비교](https://aws.amazon.com/api-gateway/pricing/)
- [Martin Fowler - Serverless Architectures](https://martinfowler.com/articles/serverless.html)
