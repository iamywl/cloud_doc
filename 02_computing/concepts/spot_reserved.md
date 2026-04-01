# 구매 옵션과 비용 최적화

## 등장 배경

EC2 On-Demand 요금은 사용한 만큼만 과금되어 편리하지만, 24시간 365일 운영하는 워크로드에는 비용이 크다. 동시에 AWS 데이터센터에는 고객이 사용하지 않는 유휴 서버 용량이 항상 존재한다. AWS는 이 두 가지 문제를 동시에 해결하기 위해 다양한 구매 옵션을 도입했다. **장기 약정**을 통해 수요를 예측 가능하게 만드는 대가로 할인을 제공하는 Reserved Instance / Savings Plan, 그리고 **유휴 용량을 저렴하게 제공**하되 용량이 필요해지면 회수하는 Spot Instance가 그것이다.

---

## 1. 왜 구매 옵션이 다양한가?

워크로드의 특성(가동 시간, 중단 허용 여부, 사양 변경 빈도)에 따라 최적의 비용 구조가 다르다. 하나의 요금 모델로는 모든 워크로드를 효율적으로 수용할 수 없기 때문에 AWS는 4가지 주요 구매 옵션을 제공한다.

| 구분 | On-Demand | Reserved Instance | Savings Plan | Spot Instance |
|------|-----------|------------------|--------------|---------------|
| **할인율** | 기준가 | 최대 72% | 최대 66% | 최대 90% |
| **약정** | 없음 | 1년/3년 | 1년/3년 | 없음 |
| **중단 위험** | 없음 | 없음 | 없음 | 2분 전 통보 후 회수 |
| **유연성** | 최고 | 낮음 | 중간 | 높음 |
| **결제** | 초당 과금 | 전납/부분납/후납 | 시간당 약정 금액 | 변동 시장가 |

---

## 2. Reserved Instance (RI) 상세

### 왜 할인이 가능한가?

AWS는 데이터센터 용량을 계획할 때 고객의 미래 수요를 예측해야 한다. RI를 통해 고객이 1~3년간 특정 인스턴스를 사용하겠다고 약정하면, AWS는 그만큼의 용량을 안정적으로 확보할 수 있다. 이 수요 예측 가능성의 대가로 최대 72%의 할인을 제공한다.

### RI 유형

| 유형 | 변경 가능 범위 | 할인율 |
|------|-------------|--------|
| **Standard RI** | 불가 (AZ, 크기만 조정) | 최대 72% |
| **Convertible RI** | 패밀리/OS/테넌시 변경 가능 | 최대 66% |

Standard RI는 유연성이 낮은 대신 할인율이 높고, Convertible RI는 약정 기간 중에 인스턴스 타입을 변경할 수 있어 유연하지만 할인율이 상대적으로 낮다.

### 결제 옵션별 할인율

```
m5.xlarge 기준 (1년 약정, us-east-1, Linux):

  On-Demand:                $0.192/hr (기준)
  전체 선납 (All Upfront):   $0.120/hr (37% 할인)
  부분 선납 (Partial):       $0.130/hr (32% 할인)
  선납 없음 (No Upfront):    $0.140/hr (27% 할인)

3년 약정 시:
  전체 선납:                $0.077/hr (60% 할인)

(출처: AWS EC2 요금 페이지 — 실제 요금은 리전 및 시점에 따라 변동)
```

선납 비율이 높을수록 할인율이 커지는 이유는, AWS가 선수금을 받으면 현금 흐름이 안정되어 인프라 투자 계획을 더 효율적으로 수립할 수 있기 때문이다.

### RI 활용 전략

```
적합한 워크로드:
  ✅ 24/7 상시 운영 서비스 (웹, API, DB)
  ✅ 최소 부하(Baseline) 구간 — 항상 N대는 필요한 기본 용량
  ✅ 사양 변경이 거의 없는 안정적 워크로드

부적합:
  ❌ 개발/테스트 환경 (사용 시간 불규칙)
  ❌ 인스턴스 타입이 자주 변경되는 워크로드
  ❌ 1년 미만 프로젝트
```

---

## 3. Savings Plan

### 왜 RI 외에 Savings Plan이 추가되었는가?

RI는 특정 인스턴스 타입과 리전에 고정되므로, 인스턴스 타입을 변경하거나 Fargate/Lambda 같은 다른 컴퓨팅 서비스로 전환하면 할인이 적용되지 않는다. 클라우드 환경에서 아키텍처 변경은 빈번하므로, AWS는 2019년에 **사용하는 컴퓨팅 서비스나 인스턴스 타입에 관계없이 시간당 약정 금액만 설정하면 할인을 받는** Savings Plan을 도입했다.

### RI vs Savings Plan

| 비교 | Reserved Instance | Compute Savings Plan |
|------|------------------|---------------------|
| **범위** | 특정 인스턴스 타입/리전 | 모든 컴퓨팅 (EC2+Fargate+Lambda) |
| **유연성** | 낮음 | 높음 (패밀리/리전/OS 변경 가능) |
| **할인율** | 최대 72% | 최대 66% |
| **관리** | 인스턴스별 매핑 필요 | 시간당 약정 금액만 설정 |

### Savings Plan 유형

```
1. Compute Savings Plan:
   → EC2, Fargate, Lambda 모두 적용
   → 리전, 패밀리, OS 자유롭게 변경해도 할인 유지
   → 최대 66% 할인

2. EC2 Instance Savings Plan:
   → 특정 리전의 특정 패밀리에 적용 (예: us-east-1의 M 패밀리)
   → 크기, OS는 유연하게 변경 가능
   → 최대 72% 할인 (Standard RI와 동일)

권장: 다양한 컴퓨팅 서비스를 사용하거나 아키텍처 변경 가능성이 있으면 Compute Savings Plan
      고정된 워크로드이고 최대 할인이 필요하면 EC2 Instance Savings Plan
```

---

## 4. Spot Instance

### 왜 AWS가 인스턴스를 회수하는가? (Spot 동작 원리)

AWS 데이터센터에는 RI나 On-Demand로 점유되지 않은 유휴 서버 용량이 있다. Spot Instance는 이 **유휴 용량을 최대 90% 할인**으로 제공하는 것이다. 그러나 이 용량은 원래 다른 고객의 On-Demand/RI 수요를 위한 것이므로, 해당 용량이 필요해지면 AWS는 Spot 인스턴스를 회수한다. 회수는 AWS의 용량 관리(capacity management) 메커니즘의 일부로, **해당 용량 풀(pool)의 On-Demand/RI 수요가 증가하여 가용 용량이 부족해질 때** 발생한다.

```
Spot 회수 과정:
  1. AWS가 특정 용량 풀(인스턴스 타입 + AZ 조합)의 유휴 용량을 Spot으로 제공
  2. 해당 풀에 On-Demand/RI 수요가 증가하여 유휴 용량이 부족해짐
  3. AWS가 Spot 인스턴스에 2분 전 회수 통보를 전송
  4. 2분 후 인스턴스 회수 (Terminate / Stop / Hibernate 중 사전 선택한 동작)

중단 통보 확인 방법:
  메타데이터 API:
    curl http://169.254.169.254/latest/meta-data/spot/instance-action
  EventBridge:
    EC2 Spot Instance Interruption Warning 이벤트를 수신하여 자동 대응
```

### Spot 안정적 활용 전략

Spot의 핵심 리스크는 회수이므로, 회수 빈도를 낮추고 회수 시 영향을 최소화하는 전략이 필요하다.

```
1. 다양화 (Diversification):
   → 다중 인스턴스 타입: m5.xlarge, m5a.xlarge, m4.xlarge
     (한 풀이 회수되어도 다른 풀에서 확보)
   → 다중 AZ: AZ-a, AZ-b, AZ-c
     (AZ별로 용량 풀이 독립적)
   → 할당 전략: Capacity-Optimized (가용 용량이 가장 많은 풀에서 할당 → 회수 가능성 최소화)

2. Spot Fleet / ASG Mixed Instance Policy:
   → On-Demand + Spot 혼합 운영 (예: 20% On-Demand + 80% Spot)
   → Spot 부족 시 On-Demand로 자동 전환하여 서비스 연속성 보장

3. 체크포인트 저장:
   → 2분 전 중단 알림 수신
   → S3에 작업 상태(체크포인트) 저장
   → 새 인스턴스에서 마지막 체크포인트부터 재개

4. SQS 작업 큐:
   → 작업 단위를 SQS 메시지로 관리
   → 인스턴스 회수 시 미완료 작업의 가시성 타임아웃이 만료되면 큐에 재출현
   → 다른 인스턴스가 자동으로 재처리
```

### Spot 적합/부적합 워크로드

| 적합 (중단 허용) | 부적합 (중단 불가) |
|------|--------|
| CI/CD 빌드 | 운영 DB 서버 |
| 배치 처리 | 실시간 결제 시스템 |
| 데이터 분석 | Stateful 애플리케이션 |
| ML 학습 (체크포인트 활용) | SLA가 엄격한 서비스 |
| 테스트 환경 | 단일 인스턴스 운영 |

---

## 5. 비용 최적화 종합 전략

### 왜 구매 옵션을 혼합하는가?

대부분의 서비스는 "항상 필요한 기본 부하" + "예측 불가능한 피크 부하" + "비동기 배치 작업"이 혼합되어 있다. 각 구간의 특성에 맞는 구매 옵션을 적용하면 비용을 최소화할 수 있다.

### 워크로드별 매핑

```
┌─────────────────────────────────────────┐
│          트래픽 / 부하 그래프           │
│                                         │
│      ╱╲      ╱╲╱╲                      │
│  ───╱──╲────╱────╲───── On-Demand      │
│ ╱╲╱    ╲╱╲╱      ╲╱╲                   │
│─────────────────────── Savings Plan    │
│ ████████████████████                    │
│ ████████████████████  Reserved Instance│
│ ████████████████████  (Baseline)       │
└─────────────────────────────────────────┘
```

| 구간 | 구매 옵션 | 비중 |
|------|----------|------|
| 기본 부하 (24/7 상시) | RI / Savings Plan | 60~70% |
| 피크 부하 (예측 불가) | On-Demand | 10~20% |
| 배치/비동기 작업 | Spot Instance | 10~20% |

### 비용 모니터링 도구

| 도구 | 용도 |
|------|------|
| **Cost Explorer** | 비용 추이 분석, RI/SP 구매 추천 생성 |
| **Budgets** | 예산 초과 시 알림 설정 (SNS/이메일) |
| **Compute Optimizer** | CloudWatch 지표 기반 인스턴스 Right-Sizing 추천 |
| **Trusted Advisor** | 유휴 리소스(미사용 EIP, 저활용 인스턴스 등) 식별 |
| **CUR (Cost and Usage Report)** | S3로 내보내는 가장 상세한 비용 데이터, Athena로 분석 가능 |

---

## 6. Right-Sizing

Right-Sizing은 인스턴스 사양을 실제 사용량에 맞게 적정 수준으로 조절하는 과정이다. 과잉 프로비저닝(over-provisioning)된 인스턴스를 줄이면 성능 저하 없이 비용을 절감할 수 있다.

```
Right-Sizing 프로세스:

  1. CloudWatch 메트릭 2주 이상 수집
     → CPU, 메모리(CloudWatch Agent 필요), 네트워크, 디스크 I/O

  2. Compute Optimizer 추천 분석
     → Over-provisioned: CPU/메모리 사용률이 지속적으로 낮음 → 다운사이징 추천
     → Under-provisioned: CPU/메모리가 지속적으로 높음 → 업사이징 추천

  3. 단계적 적용
     → 개발 환경 먼저 적용하여 성능 영향 확인
     → 모니터링 후 프로덕션 적용

  4. Graviton 전환 검토
     → 동일 사양 대비 약 20% 저렴
     → 동일 가격 대비 최대 25% 높은 성능
       (출처: AWS Graviton 프로세서 페이지 — Graviton3 기준,
        SPECjbb 2015 등 벤치마크에서 측정)
```

---

## 실무 팁

- Spot 인스턴스 회수 빈도: AWS의 Spot Instance Advisor에 따르면 인스턴스 타입별 회수율은 5% 미만부터 20% 이상까지 편차가 크다. Capacity-Optimized 할당 전략을 사용하면 가용 용량이 많은 풀에서 할당되므로 회수 빈도가 유의미하게 감소한다 (출처: [AWS Spot Instance Advisor](https://aws.amazon.com/ec2/spot/instance-advisor/))
- Cost Explorer의 RI/Savings Plan 추천은 최소 2주 사용 데이터가 누적된 후 검토한다 (데이터 부족 시 추천 정확도 저하)
- Savings Plan은 RI와 동시에 적용 가능하며, RI가 먼저 매칭된 후 잔여 비용에 SP가 적용된다
- 조직 통합 결제(Consolidated Billing)에서 RI/SP 공유를 활용하면 한 계정의 유휴 할인을 다른 계정이 사용할 수 있다

### 클라우드별 비용 최적화 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| **할인 약정** | RI / Savings Plan | CUD (Committed Use Discount) | Reserved VM Instances |
| **스팟/선점형** | Spot Instance | Preemptible / Spot VM | Spot VM |
| **비용 분석** | Cost Explorer | Billing Reports | Cost Management |
| **사이징 추천** | Compute Optimizer | Recommender | Azure Advisor |

---

## 참고문헌 (References)

- [AWS EC2 구매 옵션 비교](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-purchasing-options.html)
- [AWS Savings Plans 사용 설명서](https://docs.aws.amazon.com/savingsplans/latest/userguide/what-is-savings-plans.html)
- [AWS Spot Instance 모범 사례](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/spot-best-practices.html)
- [AWS Spot Instance Advisor](https://aws.amazon.com/ec2/spot/instance-advisor/)
- [Google Cloud CUD 문서](https://cloud.google.com/compute/docs/instances/committed-use-discounts-overview)
- [Azure Reserved VM Instances 문서](https://learn.microsoft.com/ko-kr/azure/cost-management-billing/reservations/save-compute-costs-reservations)
