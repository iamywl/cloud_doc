# 클라우드 비용 관리 도구

## 등장 배경

클라우드 초기에는 AWS 계정의 월말 청구서를 확인하는 것이 비용 관리의 전부였다. 그러나 서비스 수가 증가하고(AWS만 200개 이상), 멀티 계정·멀티 리전 환경이 보편화되면서 "어떤 팀이, 어떤 프로젝트에서, 얼마를 쓰고 있는지" 파악하는 것 자체가 불가능해졌다.

이 문제는 **비용 가시성(Cost Visibility)** 부재에서 시작된다. 가시성이 없으면 최적화 대상을 식별할 수 없고, 예산을 통제할 수 없으며, 비용 이상을 감지할 수 없다. AWS는 이를 해결하기 위해 비용 분석(Cost Explorer), 예산 관리(Budgets), 최적화 권고(Trusted Advisor, Compute Optimizer) 도구를 단계적으로 출시했다. 이 도구들은 모두 **비용 할당 태그(Cost Allocation Tags)**를 기반으로 동작하므로, 태그 전략이 모든 비용 관리의 출발점이 된다.

## 1. WHY: 비용 관리 도구가 필요한 엔지니어링 이유

클라우드 비용 관리가 어려운 기술적 이유는 다음과 같다:

1. **과금 단위의 다양성**: EC2는 초 단위, Lambda는 요청+GB-초, S3는 저장량+요청수로 과금되어 단일 기준으로 비교가 불가능
2. **리소스 수명주기 비가시성**: API 한 번으로 생성된 리소스가 누구에 의해 언제 만들어졌는지 추적이 안 됨
3. **공유 비용 배분의 복잡성**: NAT Gateway, ALB 등 여러 팀이 공유하는 리소스의 비용을 공정하게 나눠야 함
4. **비용 발생의 지연성**: 리소스 생성 시점과 비용 반영 시점에 최대 24시간 차이 발생

이 문제들을 도구 없이 수동으로 해결하려면 CUR(Cost & Usage Report, AWS가 제공하는 시간별 상세 비용 데이터 파일) 원본 데이터를 직접 분석해야 하는데, 대규모 환경에서는 월 수십 GB에 달하는 CSV/Parquet 파일을 처리해야 한다.

## 2. HOW: AWS 비용 관리 도구 체계

```
비용 관리 도구 체계와 데이터 흐름:

┌─────────────────────────────────────────────┐
│              AWS Billing Console             │
│    (모든 비용 데이터의 원천 소스)               │
├──────────┬──────────┬──────────┬────────────┤
│  Cost    │ AWS      │ Trusted  │ Compute    │
│ Explorer │ Budgets  │ Advisor  │ Optimizer  │
├──────────┼──────────┼──────────┼────────────┤
│ 비용 분석 │ 예산 관리 │ 최적화   │ 인스턴스   │
│ 트렌드   │ 알림     │ 권고     │ 적정화     │
│          │          │          │            │
│ 과거 데이터│ 임계값   │ 5개 영역 │ ML 기반    │
│ 기반 분석 │ 기반 액션│ 모범사례 │ 메트릭 분석│
└──────────┴──────────┴──────────┴────────────┘
         │
    ┌────┴────┐
    │ 비용 할당 │ ← 모든 도구의 공통 기반
    │  태그    │
    └─────────┘
```

도구 도입 순서는 **가시성 확보(Cost Explorer) → 예산 통제(Budgets) → 최적화 실행(Optimizer/Advisor)** 이 순서가 권장된다. 가시성 없이 최적화를 시도하면 효과 측정이 불가능하고, 예산 없이 운영하면 비용 폭주를 사후에야 발견하게 된다.

## 3. WHAT: 각 도구의 상세 기능

### 3-1. Cost Explorer

Cost Explorer는 AWS 비용 데이터를 시각화하고 패턴을 분석하는 도구이다. 내부적으로 Billing Console의 원본 데이터를 집계(Aggregation)하여 다양한 차원(서비스, 리전, 계정, 태그)으로 슬라이싱(Slicing, 데이터를 특정 기준으로 분류하여 보는 것)한다.

| 기능 | 설명 | 기술적 동작 |
|------|------|-----------|
| 비용 시각화 | 일별/월별 비용 트렌드 그래프 | Billing 데이터를 시간축으로 집계 |
| 필터링 | 서비스, 리전, 계정, 태그별 필터 | CUR 데이터의 다차원 인덱싱 |
| 그룹화 | 서비스/인스턴스 타입/태그별 그룹핑 | GROUP BY 연산 |
| 예측 | 향후 12개월 비용 예측 | 과거 데이터 기반 시계열 예측 모델 |
| RI/SP 권고 | 사용 패턴 기반 예약 인스턴스 구매 권고 | 사용량의 일관성(Steady State)을 분석하여 약정 대상 식별 |
| RI 활용률 | 예약 인스턴스 사용률/커버리지 리포트 | 구매한 RI 대비 실제 매칭된 사용량 비율 계산 |

```
활용 사례:
  → "지난 3개월간 EC2 비용이 가장 높은 리전은?" (리전별 필터 + 정렬)
  → "팀별 비용 추이를 태그 기반으로 비교" (Team 태그로 그룹핑)
  → "이번 달 비용이 전월 대비 30% 증가한 원인 분석" (서비스별 증감 비교)
  → "RI 구매 시 예상 절감액 시뮬레이션" (RI 권고 탭에서 약정 기간/결제 옵션별 비교)
```

### 3-2. AWS Budgets

AWS Budgets는 설정한 임계값(Threshold)에 도달하면 알림을 보내거나 자동 액션을 실행하는 예산 관리 도구이다. 내부적으로 Billing 데이터를 실시간에 가까운 주기(약 8~12시간 지연)로 모니터링한다.

```
예산 유형:

1. 비용 예산      → 월/분기/연 단위 비용 상한 설정
2. 사용량 예산    → 특정 서비스 사용량 임계값 설정 (예: EC2 시간, S3 GB)
3. RI 활용률 예산 → RI 사용률이 임계값 이하면 알림 (예: 80% 미만이면 경고)
4. SP 활용률 예산 → Savings Plan 활용률 모니터링

알림 액션 (임계값 초과 시 자동 실행):
  → SNS 알림 (이메일, SMS, Slack 연동)
  → IAM 정책 적용 (리소스 생성 차단 — 특정 IAM 역할에 Deny 정책 첨부)
  → EC2/RDS 인스턴스 중지
  → 예산 80%, 100%, 120% 도달 시 단계별 알림
```

### 3-3. Trusted Advisor

Trusted Advisor는 AWS 모범 사례(Best Practices)를 기준으로 계정 상태를 자동 점검하고 권고사항을 제공하는 도구이다. 5개 카테고리에서 계정의 리소스 설정을 스캔하여 개선점을 제시한다.

| 카테고리 | 점검 항목 예시 | 점검 원리 |
|---------|-------------|---------|
| **비용 최적화** | 유휴 EC2/RDS, 미사용 EBS/EIP, 낮은 RI 활용률 | CloudWatch 메트릭 + 리소스 상태 API 조회 |
| **성능** | 높은 사용률 인스턴스, CloudFront 최적화 | 메트릭 임계값 기반 판단 |
| **보안** | 공개 S3 버킷, 보안 그룹 과도한 개방, MFA 미설정 | IAM/S3/SG 정책 스캔 |
| **내결함성** | AZ 분산, 백업 미설정, Route53 헬스 체크 | 아키텍처 구성 분석 |
| **서비스 한도** | 서비스 한도 80% 이상 도달 항목 | Service Quotas API 조회 |

> Business/Enterprise Support 플랜에서 전체 점검 항목 이용 가능. Basic/Developer 플랜에서는 핵심 보안 점검과 서비스 한도 점검만 제공.

### 3-4. Compute Optimizer

Compute Optimizer는 CloudWatch 메트릭(CPU, 메모리, 네트워크, 디스크 I/O)을 **머신러닝(ML) 모델**로 분석하여 인스턴스의 최적 사이즈를 권고하는 도구이다. 단순 평균이 아닌 사용량의 분포(Distribution)와 패턴을 학습하여 권고 정확도를 높인다.

```
Compute Optimizer 동작 파이프라인:

[CloudWatch 메트릭 수집 (최소 14일, 권장 30일 이상)]
         ↓
[ML 기반 사용 패턴 분석 — 평균/피크/분포 모두 고려]
         ↓
[최적 인스턴스 타입 권고 — 최대 3개 후보 제시]
         ↓
[비용/성능 영향 시뮬레이션 — 현재 vs 권고안 비용 비교]

지원 리소스:
  → EC2 인스턴스 (패밀리/사이즈 권고)
  → EBS 볼륨 (타입/사이즈/IOPS 권고)
  → Lambda 함수 (메모리 사이즈 권고)
  → ECS on Fargate (CPU/메모리 권고)
  → Auto Scaling Group (설정 권고)

권고 등급:
  Under-provisioned  → 리소스 부족, 성능 이슈 가능
  Over-provisioned   → 리소스 과잉, 비용 낭비
  Optimized          → 현재 설정이 적정
```

## 4. 비용 할당 태그 (Cost Allocation Tags)

비용 할당 태그는 AWS 리소스에 키-값 쌍(Key-Value Pair)의 메타데이터를 부여하여 비용을 팀/프로젝트/환경별로 추적하는 기능이다. 태그 없이는 "이번 달 EC2 비용 $10,000 중 어떤 팀이 얼마를 쓴 것인지" 구분할 수 없다.

```
태그 전략:

필수 태그:
  Environment : prod / staging / dev        ← 환경 구분
  Team        : platform / backend / data   ← 팀별 비용 추적
  Project     : project-alpha / project-beta ← 프로젝트별 ROI 분석
  Owner       : team-lead@company.com        ← 리소스 책임자 식별
  CostCenter  : CC-1001                      ← 재무 정산 코드

태그 기반 비용 분석 원리:
  CUR 데이터에 태그가 컬럼으로 포함됨
  → Cost Explorer에서 태그별 그룹핑 = SQL의 GROUP BY Team 연산
  → 팀/프로젝트별 비용 파악이 가능해짐

태그 강제 정책:
  → AWS Organizations SCP로 태그 없는 리소스 생성 차단
    (SCP: Service Control Policy, 조직 수준에서 허용/차단 정책을 강제하는 기능)
  → AWS Config Rule로 미태깅 리소스 감지 → 자동 알림
  → Tag Editor로 기존 리소스 일괄 태깅
```

## 5. 멀티 클라우드 비용 도구 비교

| 기능 | AWS | Azure | GCP |
|------|-----|-------|-----|
| 비용 분석 | Cost Explorer | Cost Management | Billing Reports |
| 예산/알림 | Budgets | Budgets | Budget Alerts |
| 권고 | Trusted Advisor | Advisor | Recommender |
| 적정화 | Compute Optimizer | Advisor | Recommender |
| 서드파티 | CloudHealth, Spot.io, Kubecost, Infracost |

서드파티 도구는 멀티 클라우드 환경에서 단일 대시보드로 비용을 통합 관리할 때 유용하다. Kubecost는 Kubernetes 환경에서 네임스페이스/Pod 수준의 비용 할당을, Infracost는 Terraform 코드 변경 시 비용 영향을 PR 단계에서 미리 보여준다.

---

> **핵심 정리**: 비용 관리 도구는 **가시성 확보(Cost Explorer) → 예산 통제(Budgets) → 최적화 실행(Optimizer/Advisor)** 순서로 단계적으로 도입한다. 태그 전략은 모든 도구의 기반이 되므로 가장 먼저 수립해야 한다.

## 실무 팁

```
1. Cost Explorer는 활성화 후 데이터 수집까지 24시간 소요
2. Budgets 알림은 최소 80%, 100%, 120% 3단계로 설정
3. 태그 미부착 리소스는 AWS Config Rule로 자동 감지 → Slack 알림
4. 서드파티 도구(Kubecost, Infracost)는 IaC/K8s 환경에서 특히 유용
5. CUR(Cost & Usage Report)은 상세 분석의 핵심 → S3 + Athena 연동 권장
   (CUR은 시간별 리소스 수준 비용 데이터를 제공하여 Cost Explorer보다 세밀한 분석 가능)
```

## 참고문헌 (References)

- [AWS Cost Explorer 사용 설명서](https://docs.aws.amazon.com/cost-management/latest/userguide/ce-what-is.html)
- [AWS Budgets 사용 설명서](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html)
- [AWS Trusted Advisor](https://docs.aws.amazon.com/awssupport/latest/user/trusted-advisor.html)
- [AWS Compute Optimizer](https://docs.aws.amazon.com/compute-optimizer/latest/ug/what-is-compute-optimizer.html)
- [Azure Cost Management](https://learn.microsoft.com/en-us/azure/cost-management-billing/)
- [GCP Cloud Billing Reports](https://cloud.google.com/docs/billing/reports)
