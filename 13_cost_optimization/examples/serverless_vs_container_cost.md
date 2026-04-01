# 서버리스 vs 컨테이너 비용 비교 분석

## 난이도: `중급`

## 등장 배경

클라우드에서 백엔드 API를 구축할 때, 크게 두 가지 컴퓨팅 모델을 선택할 수 있다: **서버리스(Serverless)**와 **컨테이너(Container)**. 이 두 모델은 비용 구조가 근본적으로 다르기 때문에, 워크로드 특성에 따라 비용이 수십 배까지 차이날 수 있다.

### WHY: 비용 구조가 다른 엔지니어링 이유

- **서버리스(Lambda)**: 함수가 호출될 때만 컴퓨팅 리소스를 할당하고, 실행이 끝나면 즉시 해제. **사용한 시간(GB-초)과 요청 수에만 과금**되므로 트래픽이 0이면 비용도 0이다. 그러나 요청마다 비용이 선형 증가한다.
- **컨테이너(Fargate)**: Task(컨테이너 인스턴스)가 상시 실행되며, 요청 수와 무관하게 **Task의 vCPU/메모리 x 가동 시간에 과금**된다. 기본 비용이 존재하지만, 요청이 아무리 많아도 Task 수가 동일하면 비용이 같다.

이 차이로 인해 **트래픽이 적으면 Lambda가, 트래픽이 많으면 Fargate가 유리**한 손익분기점(Break-even Point)이 존재한다.

## 1. 시나리오

"DataPlatform" 팀은 REST API 백엔드를 구축하려 한다. 일 평균 요청 100만 건, 피크 시 초당 500 요청이며 평균 응답 시간 200ms이다. Lambda와 ECS Fargate 중 비용 효율적인 선택을 분석한다.

## 2. 아키텍처 비교

```
Option A: 서버리스 (Lambda)

[사용자] → [API Gateway] → [Lambda] → [DynamoDB]
                HTTP API     128MB      온디맨드
                
    과금 포인트:
    ① API Gateway: 요청 수 x $1.00/1M (HTTP API)
    ② Lambda: 요청 수 x $0.20/1M + GB-초 x $0.0000166667
    ③ DynamoDB: 읽기/쓰기 용량 단위

Option B: 컨테이너 (Fargate)

[사용자] → [ALB] → [ECS Fargate] → [DynamoDB]
                    2 Task (0.5vCPU/1GB)  온디맨드
                    + Auto Scaling
                    
    과금 포인트:
    ① ALB: 고정 $16.20/월 + LCU(트래픽 비례)
    ② Fargate: Task 수 x (vCPU + 메모리) x 가동 시간
    ③ DynamoDB: 읽기/쓰기 용량 단위
```

## 3. 비용 산출

### Lambda 비용 (Option A)

```
월간 요청: 30,000,000건 (일 100만 x 30일)
평균 실행 시간: 200ms
메모리: 128MB

요청 비용:
  30M 요청 × $0.20/1M = $6.00
  (첫 1M 무료 제외 시 $5.80)

컴퓨팅 비용 (GB-초 = 할당 메모리 x 실행 시간):
  30M × 0.2초 × (128MB / 1024MB) = 750,000 GB-초
  750,000 × $0.0000166667 = $12.50
  (첫 400,000 GB-초 무료 제외 시 $5.83)

API Gateway (HTTP API):
  30M × $1.00/1M = $30.00
  → API Gateway 비용이 Lambda 자체보다 큰 점에 주의

Lambda 월 합계: ~$42
  내역: API Gateway $30 (71%) + Lambda 요청 $6 (14%) + Lambda 컴퓨팅 $6 (14%)
```

### Fargate 비용 (Option B)

```
최소 2 Task 상시 가동 (가용성 보장 — AZ별 1개)
피크 시 Auto Scaling으로 4 Task까지 확장

Task 스펙: 0.5 vCPU / 1 GB Memory

기본 2 Task (24/7, 730시간/월):
  vCPU: 2 × 0.5 × 730시간 × $0.04048 = $29.55
  메모리: 2 × 1 × 730시간 × $0.004445 = $6.49

피크 추가 2 Task (하루 4시간 피크 × 20영업일 = 80시간):
  vCPU: 2 × 0.5 × 80시간 × $0.04048 = $3.24
  메모리: 2 × 1 × 80시간 × $0.004445 = $0.71

ALB:
  고정: $16.20/월 + LCU(Load Capacity Unit, 트래픽 기반 과금): ~$8.00 = $24.20

Fargate 월 합계: ~$64
  내역: Fargate 기본 $36 (56%) + Fargate 피크 $4 (6%) + ALB $24 (38%)
```

## 4. 트래픽 규모별 비용 비교

| 일 요청 수 | Lambda + API GW | Fargate + ALB | 유리한 옵션 | 비용 비율 |
|-----------|----------------|---------------|-----------|---------|
| 10만 | $2 | $60 | Lambda | Lambda 1/30 |
| 100만 | $42 | $64 | Lambda | Lambda 66% |
| 500만 | $195 | $80 | Fargate | Fargate 41% |
| 1,000만 | $385 | $110 | Fargate | Fargate 29% |
| 5,000만 | $1,920 | $250 | Fargate | Fargate 13% |

**비용 차이의 원인**: Lambda는 요청 수에 비례하여 비용이 선형 증가하지만, Fargate는 Task의 가동 시간에 과금되므로 요청이 늘어도 기본 비용이 크게 변하지 않는다. 단, Fargate는 트래픽이 0이어도 최소 2 Task의 기본 비용($36/월)이 발생한다.

```
비용 손익분기점 (Break-even):

비용($)
  │
  │                          ╱ Lambda (요청 비례 선형 증가)
  │                        ╱
  │                      ╱
  │                    ╱
  │          ────────╱──────── Fargate (Task 비용 + 소폭 스케일링)
  │        ╱────────
  │      ╱
  │    ╱
  │  ╱
  │╱
  └──────────────────────────── 요청 수
        ↑
   약 200~300만 요청/일
   (128MB / 200ms 기준)

손익분기 조건이 변하는 변수:
  → Lambda 메모리 증가 (256MB로 올리면 비용 2배 → 분기점 왼쪽 이동)
  → Lambda 실행 시간 증가 (1초면 비용 5배 → 분기점 왼쪽 이동)
  → Fargate Task 스펙 증가 (1vCPU/2GB면 기본 비용 2배 → 분기점 오른쪽 이동)
```

## 5. 비용 외 고려사항

| 항목 | Lambda | Fargate | 엔지니어링 근거 |
|------|--------|---------|--------------|
| 콜드 스타트 | 있음 (100ms~수 초) | 없음 (상시 가동) | Lambda는 호출 시 실행 환경을 초기화해야 하므로 첫 요청에 지연 발생 |
| 최대 실행 시간 | 15분 | 제한 없음 | Lambda의 최대 타임아웃은 900초(15분)로 제한 |
| 운영 부담 | 최소 (서버 관리 없음) | 컨테이너 이미지/배포 관리 필요 | Lambda는 코드만 배포, Fargate는 Dockerfile+Task Definition 관리 |
| 스케일링 속도 | 즉시 (ms 단위) | 분 단위 (새 Task 시작) | Lambda는 요청마다 실행 환경 생성, Fargate는 컨테이너 Pull+Start 필요 |
| 디버깅 | CloudWatch Logs만 가능 | 컨테이너에 exec 접속 가능 | Fargate는 `ecs exec`으로 실행 중 컨테이너에 셸 접근 가능 |
| VPC 통합 | 추가 설정 필요 (ENI 생성 지연) | 기본 VPC 내 배치 | Lambda VPC 접근 시 초기 ENI 생성에 수초 추가 지연 |
| 비용 예측성 | 변동적 (트래픽 비례) | 기본 비용 예측 가능 | Fargate는 최소 Task 수 x 단가로 하한선 예측 가능 |

## 6. 하이브리드 전략

실무에서는 Lambda와 Fargate를 양자택일하기보다, 워크로드 특성별로 분리하여 혼합 사용하는 것이 비용 최적이다.

```
최적 전략: 워크로드 특성별 분리

[상시 트래픽 API]          [이벤트 기반 처리]
      ↓                         ↓
[ECS Fargate]              [Lambda]
  - CRUD API                - 이미지 리사이징 (S3 이벤트 트리거)
  - 인증/세션 관리           - 알림 발송 (SNS/SQS 트리거)
  - 실시간 검색              - 로그 처리 (CloudWatch 트리거)
  - WebSocket               - 스케줄 배치 (EventBridge cron)
      ↓                         ↓
  Savings Plan 적용         사용량 기반 과금 (유휴 시 비용 0)

비용 최적화 조합:
  Fargate Spot (70%) + Fargate 온디맨드 (30%)
  → Fargate Spot: 잉여 Fargate 용량을 할인 제공, 중단 가능
  → 중단 허용 워크로드에만 Spot 적용 → 추가 40% 절감 가능
```

## 7. 의사결정 가이드

```
서버리스(Lambda) 선택 기준:
  ✅ 일 요청 200만 건 이하
  ✅ 트래픽 변동이 극심 (0 ~ 피크, 이벤트성 트래픽)
  ✅ 이벤트 드리븐 처리 (S3 업로드 → 썸네일 생성 등)
  ✅ 운영 인력 최소화 필요 (서버 관리 제로)
  ✅ 빠른 개발/배포 우선 (코드만 배포)

컨테이너(Fargate) 선택 기준:
  ✅ 일 요청 300만 건 이상 (상시 트래픽)
  ✅ 저지연 필수 (콜드 스타트 불가, P99 < 100ms 요구)
  ✅ 장시간 실행 프로세스 (15분 초과)
  ✅ 기존 컨테이너 앱 마이그레이션 (Docker 이미지 그대로 사용)
  ✅ 비용 예측 가능성 중요 (월간 예산 확정 필요)
```

---

> **결론**: "어떤 것이 더 저렴한가?"보다 "우리 워크로드 특성에 무엇이 적합한가?"가 올바른 질문이다. 손익분기점(일 200~300만 요청, 128MB/200ms 기준)을 기준으로 판단하되, 운영 비용과 개발 생산성도 함께 고려해야 한다. Lambda의 API Gateway 비용이 전체 Lambda 비용의 50% 이상을 차지할 수 있으므로 반드시 포함하여 비교해야 한다.

## 주의사항

```
1. Lambda 비용 계산 시 API Gateway 비용을 빠뜨리지 말 것 (전체 비용의 50~70%)
   → HTTP API($1.00/1M) vs REST API($3.50/1M)도 큰 차이, HTTP API 우선 고려
2. Fargate 비용에 ALB 고정 비용($16/월)이 포함됨을 간과하지 말 것
3. Lambda 콜드 스타트는 P99 지연에 큰 영향 → SLA가 엄격하면 Fargate 고려
   → 콜드 스타트 완화: Provisioned Concurrency 사용 시 상시 비용 발생 (Fargate와 유사한 비용 구조)
4. Fargate Spot은 중단 가능 → 상태 비저장(Stateless) 워크로드에서만 사용
5. 실제 비용은 AWS Pricing Calculator로 자사 트래픽 패턴에 맞춰 시뮬레이션 필수
```

## 참고문헌 (References)

- [AWS Lambda 요금](https://aws.amazon.com/lambda/pricing/)
- [AWS Fargate 요금](https://aws.amazon.com/fargate/pricing/)
- [AWS API Gateway 요금](https://aws.amazon.com/api-gateway/pricing/)
- [AWS Well-Architected - Serverless Application Lens](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/welcome.html)
- [AWS Pricing Calculator](https://calculator.aws/)
