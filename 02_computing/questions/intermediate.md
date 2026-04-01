# 컴퓨팅 중급 문제

> 오토스케일링, Spot 전략, 서버리스, 컨테이너 등 심화 개념을 점검하는 문제입니다.

---

## Q1. 오토스케일링 정책 4가지(Target Tracking, Step, Scheduled, Predictive)를 비교하고, 웹 서비스에 적합한 조합을 설계하시오. `중급`

<details>
<summary>답안 보기</summary>

### 왜 여러 정책이 필요한가?

트래픽 패턴은 단일하지 않다. 점진적 증감, 매일 반복되는 패턴, 예고 없는 급증이 동시에 존재하며, 각 패턴에 최적인 대응 방식이 다르다.

| 정책 | 동작 원리 | 적합한 상황 |
|------|------|-----------|
| **Target Tracking** | 지정한 지표(예: CPU 60%)를 유지하도록 인스턴스 수를 자동 조절 | 일반적인 자동 조절, 설정 단순 |
| **Step Scaling** | 부하 수준별로 다른 크기의 확장/축소를 명시적으로 정의 | 급격한 트래픽 급증, 세밀 제어 |
| **Scheduled** | 미리 정한 시간에 인스턴스 수 변경 | 예측 가능한 패턴 (출퇴근, 이벤트) |
| **Predictive** | 과거 2주 메트릭을 ML로 분석하여 향후 48시간 부하 예측, 사전 확장 | 주기적 트래픽 패턴 |

### 웹 서비스 권장 조합

```
기본:    Target Tracking (CPU 60% 또는 ALBRequestCountPerTarget)
보조:    Scheduled (출퇴근 시간 사전 확장 — 인스턴스 웜업 시간 확보)
안전장치: Step Scaling (CPU > 85% → +4대 — 급증 긴급 대응)
예측:    Predictive (주간 패턴 학습 — Scheduled보다 세밀한 요일별 변동 반영)

설정:
  최소 2대 / 최대 20대
  Warm-up: 180초 (앱 구동 + 캐시 로딩 시간. 이 기간 동안 새 인스턴스의 지표를
           스케일링 계산에서 제외하여, 초기화 과정의 비정상 지표로 인한 오판 방지)
  Cooldown: 120초 (스케일링 후 다음 스케일링까지 대기. 새 인스턴스가 부하를
            분산하여 지표가 안정화될 시간을 확보, 과잉 프로비저닝 방지)
```

4가지를 조합하면: 평상시 Target Tracking이 자동 조절하고, 예측 가능한 패턴은 Scheduled/Predictive가 선제 대응하며, 급증은 Step Scaling이 긴급 확장한다.

</details>

---

## Q2. Spot Instance를 안정적으로 활용하기 위한 전략을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### Spot이 저렴한 이유와 회수 메커니즘

Spot Instance는 AWS 데이터센터의 유휴 용량(On-Demand/RI로 점유되지 않은 서버)을 최대 90% 할인으로 제공한다. 단, 해당 용량 풀(인스턴스 타입 + AZ 조합)에 On-Demand/RI 수요가 증가하여 **유휴 용량이 부족해지면 2분 전 통보 후 회수**한다. 이것이 AWS의 용량 관리(capacity management) 메커니즘이다.

### 핵심 전략 4가지

**1. 다양화 (Diversification) — 회수 빈도 낮추기**
```
다중 인스턴스 타입: m5.xlarge, m5a.xlarge, m4.xlarge, m6i.xlarge
  → 각 타입은 별도의 용량 풀이므로, 한 풀이 회수되어도 다른 풀에서 확보 가능
다중 AZ: AZ-a, AZ-b, AZ-c
  → AZ별로 용량 풀이 독립적
할당 전략: Capacity-Optimized
  → 가용 용량이 가장 많은 풀에서 할당 → 회수 가능성 최소화
  (출처: AWS Spot Instance Advisor)
```

**2. On-Demand Fallback — 서비스 연속성 보장**
```
ASG Mixed Instance Policy:
  On-Demand 비율: 20% (기본 가용성 보장, 항상 유지)
  Spot 비율: 80% (비용 절감)
  Spot 부족 시 → On-Demand로 자동 전환
```

**3. 체크포인트 저장 — 작업 손실 최소화**
```
2분 전 중단 통보 (메타데이터 API 또는 EventBridge 이벤트)
  → S3에 작업 상태(체크포인트) 저장
재시작 시 → 최신 체크포인트부터 재개
  → 최대 손실 = 마지막 체크포인트 이후 작업량
```

**4. SQS 작업 큐 — 자동 재처리**
```
작업 단위를 SQS 메시지로 관리
  → 워커가 메시지를 가져와 처리(가시성 타임아웃 설정)
인스턴스 회수 시:
  → 처리 중이던 메시지의 가시성 타임아웃 만료
  → 메시지가 큐에 재출현
  → 다른 인스턴스가 자동 재처리
```

| Spot 적합 (중단 허용) | Spot 부적합 (중단 불가) |
|------|--------|
| CI/CD 빌드 | 운영 DB 서버 |
| 배치 처리 | 실시간 결제 시스템 |
| ML 학습 (체크포인트) | Stateful 애플리케이션 (세션을 로컬에 저장) |
| 테스트 환경 | SLA가 엄격한 서비스 |

</details>

---

## Q3. Savings Plan과 Reserved Instance의 차이와 선택 기준을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### 왜 Savings Plan이 추가되었는가?

RI는 특정 인스턴스 타입과 리전에 고정되므로, 아키텍처를 변경(인스턴스 타입 변경, Fargate 전환 등)하면 할인이 적용되지 않는 문제가 있었다. 2019년 AWS는 **컴퓨팅 서비스나 인스턴스 타입에 관계없이 시간당 약정 금액만 설정하면 할인을 받는** Savings Plan을 도입했다.

| 비교 | Reserved Instance | Compute Savings Plan |
|------|------------------|---------------------|
| **범위** | 특정 인스턴스 타입/리전 | EC2 + Fargate + Lambda 모든 컴퓨팅 |
| **유연성** | 낮음 (Convertible RI로 부분 완화) | 높음 (패밀리/리전/OS 변경 자유) |
| **할인율** | 최대 72% | 최대 66% |
| **관리** | 인스턴스별 매칭 필요 | 시간당 약정 금액만 설정 |

### 선택 기준

```
인스턴스 타입이 고정되고 변경 계획 없음?
  → EC2 Instance Savings Plan (최대 72%, RI와 동일 할인율)

다양한 컴퓨팅(EC2+Fargate+Lambda) 사용 또는 아키텍처 변경 가능성?
  → Compute Savings Plan (최대 66%, 유연성 최고)

인스턴스 패밀리 변경 가능성?
  → Convertible RI (패밀리 변경 가능, 최대 66%) 또는 Compute Savings Plan

1년 미만 프로젝트?
  → On-Demand (약정 불필요 — 약정 시 중도 해지 불가)
```

Cost Explorer의 RI/SP 추천 기능은 과거 사용 패턴을 분석하여 최적 약정 금액과 예상 절감액을 자동으로 계산한다. 최소 2주 사용 데이터가 필요하다.

</details>

---

## Q4. Lambda Cold Start 문제와 해결 방안을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### Cold Start란 무엇이고 왜 발생하는가?

Lambda는 요청이 오면 실행 환경(컨테이너)을 생성하여 함수를 실행한다. 실행 환경이 이미 존재하면(Warm Start) 즉시 핸들러가 실행되지만, 새로 생성해야 할 때(Cold Start)는 환경 생성, 코드 다운로드, 런타임 초기화에 추가 시간이 소요된다.

```
Cold Start 과정 (각 단계에서 지연 발생):
  실행 환경 생성 → 코드 패키지 다운로드 → 런타임 초기화(JVM, Node 등) → Init 코드 실행
  (수백ms ~ 수초)

Warm Start:
  핸들러 즉시 실행 (기존 환경 재사용, 추가 지연 없음)
```

### Cold Start 영향 요인

| 요인 | 영향 |
|------|------|
| 런타임 | Java/C# (JVM/.NET 초기화로 수초) > Python/Node.js (인터프리터 시작이 가벼워 수백ms) |
| 패키지 크기 | 클수록 S3에서 다운로드/메모리 로딩 시간 증가 |
| VPC 연결 | ENI(가상 네트워크 인터페이스) 생성 지연 (과거 수 초, 현재 Hyperplane 도입으로 크게 개선) |
| 메모리 할당 | 메모리 설정이 적으면 비례적으로 CPU도 적어 초기화가 느려짐 |

### 해결 방안

| 방안 | 효과 | 비용 |
|------|------|------|
| **Provisioned Concurrency** | 지정한 수의 실행 환경을 항상 Warm 유지 → Cold Start 완전 제거 | 상시 과금 (유휴 시에도) |
| **SnapStart** (Java 전용) | Init 코드 실행 결과를 스냅샷으로 캐싱 → Cold Start 10배 개선 | 무료 |
| **함수 경량화** | 불필요한 의존성 제거, 패키지 크기 축소 → 로딩 시간 단축 | 무료 |
| **경량 런타임** | Java 대신 Python/Node.js 사용 → 초기화 최소화 | 무료 |
| **메모리 증가** | Lambda는 메모리에 비례하여 CPU를 할당 → 초기화 속도 향상 | 약간 증가 |

Provisioned Concurrency: Lambda가 지정한 수의 실행 환경을 미리 생성하고 유지한다. 요청이 오면 이미 초기화된 환경에서 즉시 실행되므로 Cold Start가 발생하지 않는다. 결제 API처럼 지연에 민감한 서비스에 사용한다.

</details>

---

## Q5. ECS vs EKS vs Fargate를 비교하고 선택 기준을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### 왜 컨테이너 오케스트레이션이 필요한가?

컨테이너를 프로덕션에서 운영하려면 배포, 스케일링, 네트워킹, 헬스체크, 롤링 업데이트 등을 자동화해야 한다. 이를 관리하는 것이 컨테이너 오케스트레이터(orchestrator)다. AWS는 자체 오케스트레이터(ECS)와 업계 표준인 Kubernetes 기반 오케스트레이터(EKS)를 제공한다. Fargate는 오케스트레이터가 아닌 실행 엔진으로, ECS 또는 EKS와 함께 사용된다.

| 구분 | ECS | EKS | Fargate |
|------|-----|-----|---------|
| **역할** | AWS 자체 오케스트레이터 | Kubernetes 관리형 서비스 | 서버리스 컨테이너 실행 엔진 |
| **학습 곡선** | 낮음 (AWS 콘솔 중심) | 높음 (K8s 지식 필요) | 가장 낮음 (인프라 관리 없음) |
| **이식성** | AWS 종속 | 멀티 클라우드 이식 가능 | AWS 종속 |
| **비용** | EC2 비용만 | EC2 + $0.10/hr(클러스터) | vCPU+메모리 시간당 과금 |
| **운영 부담** | 중간 | 높음 (노드 관리, 업그레이드) | 가장 낮음 |

### 선택 가이드

```
Kubernetes가 필요한가? (멀티클라우드, K8s 에코시스템 활용, 팀이 K8s 경험 보유)
  ├─ Yes → EKS
  │   ├─ EC2 비용 최적화 필요 → EKS + Managed Node Group (RI/Spot 활용 가능)
  │   └─ 서버 관리 최소화 → EKS + Fargate (노드 관리 불필요)
  │
  └─ No → AWS 네이티브로 충분
      └─ ECS
          ├─ 비용 최적화 → ECS + EC2 (RI/Spot 활용 가능)
          └─ 운영 최소화 → ECS + Fargate (서버 관리 불필요)
```

비용이 적고 운영 인력이 적으면 ECS + Fargate, K8s 경험이 있는 팀이라면 EKS가 적합하다. Fargate는 노드 관리가 불필요하지만 EC2 대비 약 20~30% 비싸므로, 대규모에서는 ECS/EKS + EC2가 비용 효율적이다.

</details>

---

## Q6. Graviton(ARM) 프로세서의 이점과 마이그레이션 전략을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### 왜 AWS가 자체 프로세서를 만들었는가?

AWS는 Intel/AMD 프로세서를 사용하면서 벤더 의존성과 가격 협상력 한계를 경험했다. 2018년부터 ARM 아키텍처 기반으로 자체 프로세서(Graviton)를 개발하여, 전력 효율을 높이고 비용을 낮출 수 있게 되었다. ARM은 RISC(Reduced Instruction Set Computing) 아키텍처로, x86(CISC)보다 명령어가 단순하여 전력 소비가 적다.

### Graviton 이점

| 항목 | x86 대비 |
|------|---------|
| **가격** | 약 20% 저렴 (동일 사양 기준) |
| **성능** | 동일 가격 대비 최대 25% 향상 |
| **에너지** | 최대 60% 절감 (Graviton3 기준) |

(출처: AWS re:Invent 2021 발표, [AWS Graviton 프로세서 페이지](https://aws.amazon.com/ec2/graviton/) — SPECjbb 2015, SPEC CPU 2017 등 벤치마크에서 측정. 실제 성능은 워크로드에 따라 변동)

### 호환성

```
즉시 전환 가능 (재컴파일 불필요):
  ✅ Python, Node.js, Ruby (인터프리터 언어 — ARM 네이티브 인터프리터 사용)
  ✅ Java, Go (JIT 컴파일/크로스 컴파일 지원)
  ✅ 컨테이너 (Docker Buildx로 Multi-arch 빌드)

주의 필요:
  ⚠️ C/C++ 네이티브 바이너리 → ARM(aarch64)용 재컴파일 필요
  ⚠️ x86 전용 라이브러리 (일부 상용 소프트웨어) → ARM 지원 여부 확인
```

### 마이그레이션 단계

1. **호환성 평가** → ARM 미지원 의존성(바이너리, 라이브러리) 식별
2. **Multi-arch 빌드 구성** → Docker Buildx로 amd64 + arm64 동시 빌드
3. **개발/테스트 먼저 검증** → Graviton 인스턴스에서 기능/성능 테스트
4. **ASG Mixed Instance로 카나리 전환** → 80% x86 + 20% Graviton으로 시작, 문제 없으면 비율 증가
5. **성능 확인 후 100% 전환**

</details>

---

## Q7. 서버리스 아키텍처가 적합한 워크로드와 부적합한 워크로드를 구분하시오. `중급`

<details>
<summary>답안 보기</summary>

### 서버리스란?

서버리스(serverless)는 서버가 없는 것이 아니라, **서버 관리를 클라우드 제공자에게 위임**하는 아키텍처다. 사용자는 코드만 작성하고, 인프라 프로비저닝, 스케일링, 패칭은 AWS가 자동으로 처리한다. 대표적으로 AWS Lambda, Fargate, Aurora Serverless 등이 있다.

### 적합한 워크로드

| 워크로드 | 이유 |
|---------|------|
| REST API (CRUD) | API Gateway + Lambda로 즉시 구현, 유휴 비용 0 |
| 이벤트 처리 | S3 업로드 → Lambda → 이미지 변환 (이벤트 드리븐 네이티브) |
| 스케줄 작업 | cron 대체: EventBridge → Lambda (서버 상시 운영 불필요) |
| 트래픽 변동이 극심한 서비스 | 0 → 대규모 자동 확장, 유휴 비용 0 |
| 챗봇/웹훅 | 간헐적 요청, 이벤트 드리븐에 적합 |

### 부적합한 워크로드

| 워크로드 | 이유 |
|---------|------|
| 장시간 실행 (>15분) | Lambda 최대 실행 시간 15분 제한 |
| 상시 고트래픽 | 요청당 과금이므로, 일정 규모 이상에서 EC2가 비용 효율적 |
| 고성능 컴퓨팅 (GPU) | Lambda는 GPU/고사양 리소스 미지원 |
| WebSocket 상시 연결 | 연결 유지 비용이 비효율적 |
| 초저지연 (P99 <10ms) | Cold Start로 인해 일관된 초저지연 보장 어려움 |

### 비용 전환점 분석

```
서버리스 비용: 요청 수 × 실행시간 × 메모리 단가
EC2 비용:     인스턴스 수 × 시간당 비용 × 24 × 30

일반적 기준 (평균 실행시간 200ms, 128MB 메모리):
  → 월 200만 요청 미만: 서버리스(Lambda)가 저렴
  → 월 2,000만 요청 이상: EC2가 저렴
  → 정확한 전환점은 실행 시간과 메모리 사용량에 따라 변동

핵심: 트래픽 변동이 크면 Lambda가 유리 (유휴 비용 0)
      트래픽이 안정적이면 EC2가 유리 (고정 비용으로 대량 처리)
```

</details>

---

## 참고문헌 (References)

- [AWS Auto Scaling 사용 설명서](https://docs.aws.amazon.com/autoscaling/ec2/userguide/what-is-amazon-ec2-auto-scaling.html)
- [AWS Spot Instance 모범 사례](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/spot-best-practices.html)
- [AWS Spot Instance Advisor](https://aws.amazon.com/ec2/spot/instance-advisor/)
- [AWS Lambda Cold Start 최적화](https://docs.aws.amazon.com/lambda/latest/dg/provisioned-concurrency.html)
- [AWS ECS vs EKS 선택 가이드](https://docs.aws.amazon.com/decision-guides/latest/containers-on-aws-how-to-choose/containers-on-aws-how-to-choose.html)
- [AWS Graviton 프로세서 소개](https://aws.amazon.com/ec2/graviton/)
- [Martin Fowler - Serverless Architectures](https://martinfowler.com/articles/serverless.html)
