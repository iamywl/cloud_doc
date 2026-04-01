# 오토스케일링

## 등장 배경

전통적인 온프레미스 환경에서는 서버 용량을 피크 트래픽에 맞춰 미리 구매해야 했다. 예를 들어 평소 서버 10대면 충분하지만 블랙프라이데이에 100대가 필요하다면, 나머지 364일 동안 90대의 서버가 유휴 상태로 비용을 낭비했다. 반대로 예상보다 트래픽이 급증하면 서버 부족으로 서비스가 다운되었다. 오토스케일링(Auto Scaling)은 이 문제를 해결하기 위해, **실시간 부하에 따라 서버 수를 자동으로 조절**하는 기술로 등장했다. 클라우드 환경에서 서버를 수 분 내에 생성/삭제할 수 있게 되면서 비로소 실용화되었다.

---

## 1. 왜 Scale-Out이 주류인가?

스케일링(scaling)은 서버 자원을 늘려 더 많은 부하를 처리하는 것을 의미한다. 방식은 두 가지다.

| 구분 | Scale-Up (수직 확장) | Scale-Out (수평 확장) |
|------|--------------------|--------------------|
| **방법** | 서버 사양 업그레이드 (CPU/메모리 증설) | 서버 대수 증가 |
| **장점** | 단순, 앱 변경 불필요 | 이론상 무한 확장, 장애 분산 |
| **단점** | 물리적 한계, SPOF(단일 장애 지점) | Stateless 설계 필요 |
| **다운타임** | 필요 (인스턴스 타입 변경 시 재부팅) | 불필요 (새 인스턴스 추가) |
| **비용 모델** | 단일 고사양 서버 | 다수 적정 사양 서버 |

SPOF(Single Point of Failure)는 해당 구성 요소가 장애를 일으키면 전체 시스템이 중단되는 지점을 의미한다. Scale-Up은 서버가 1대이므로 그 자체가 SPOF가 된다. Stateless(무상태)는 서버가 클라이언트의 상태(세션, 파일 등)를 자체적으로 보관하지 않는 설계로, 어떤 서버가 요청을 받아도 동일한 결과를 반환할 수 있어야 한다.

클라우드 환경에서는 Scale-Out이 주류인 이유가 있다. Scale-Up은 서버 사양에 물리적 상한이 있고(현재 EC2 최대 사양: u-24tb1.112xlarge, 메모리 24TB), 사양 변경 시 재부팅이 필요하다. 반면 Scale-Out은 이론상 서버를 무한히 추가할 수 있고, 새 서버를 추가할 때 기존 서버를 중단할 필요가 없다.

---

## 2. Auto Scaling Group (ASG) — 어떻게 동작하는가?

ASG(Auto Scaling Group)는 EC2 인스턴스 그룹을 정의하고, 이 그룹의 인스턴스 수를 자동으로 조절하는 AWS 서비스다.

### 구성 요소

```
ASG 설정:
  ├─ Launch Template (시작 템플릿)
  │   ├─ AMI ID (어떤 이미지로 부팅할지)
  │   ├─ 인스턴스 타입 (또는 Mixed Instance — 여러 타입을 혼합 사용)
  │   ├─ Security Group (네트워크 접근 제어 규칙)
  │   ├─ Key Pair (SSH 접속용 공개키)
  │   └─ User Data (부팅 시 실행할 초기화 스크립트)
  │
  ├─ 용량 설정
  │   ├─ 최소 (Minimum): 항상 유지할 최소 인스턴스 수 (서비스 연속성 보장)
  │   ├─ 최대 (Maximum): 비용 상한 — 이 수를 초과하지 않음
  │   └─ 희망 (Desired): 현재 목표 인스턴스 수 (스케일링 정책이 이 값을 조절)
  │
  ├─ 가용 영역 분배
  │   └─ AZ-a, AZ-b, AZ-c에 균등 분배 → 하나의 AZ 장애 시에도 나머지가 트래픽 처리
  │
  └─ 헬스 체크
      ├─ EC2: 인스턴스 상태 확인 (하드웨어/네트워크 수준)
      └─ ELB: ALB 헬스체크 결과 기반 (애플리케이션 수준, 권장)
```

---

## 3. 스케일링 정책 — 왜 여러 종류가 필요한가?

트래픽 패턴은 다양하다. 점진적으로 증가하는 부하, 매일 반복되는 출퇴근 패턴, 예고 없이 급증하는 바이럴 트래픽 등 각 패턴에 최적의 대응 방식이 다르다. 그래서 AWS는 4가지 스케일링 정책을 제공한다.

### 정책 유형 비교

| 정책 | 동작 원리 | 적합한 상황 |
|------|------|-----------|
| **Target Tracking** | 지정한 지표(예: CPU 60%)를 유지하도록 인스턴스 수를 자동 조절 | 가장 일반적, 설정이 단순 |
| **Step Scaling** | 부하 수준별로 다른 크기의 확장/축소를 정의 | 급격한 트래픽 변동, 세밀한 제어 |
| **Scheduled** | 미리 정한 시간에 인스턴스 수를 변경 | 예측 가능한 패턴 (출퇴근, 이벤트) |
| **Predictive** | 과거 데이터를 ML로 분석하여 미래 부하를 예측하고 사전 확장 | 주기적 패턴 워크로드 |

### Target Tracking 상세

Target Tracking은 가장 많이 사용되는 정책이다. "이 지표를 이 수치로 유지해라"라고 설정하면, ASG가 PID 제어기(비례-적분-미분 제어)와 유사한 방식으로 인스턴스 수를 조절한다.

```
설정 예시:
  지표: Average CPUUtilization
  목표값: 60%

  동작:
    CPU > 60% → 인스턴스 추가 (Scale-Out)
    CPU < 60% → 인스턴스 제거 (Scale-In)
    → ASG가 자동으로 조절 (별도 임계값 설정 불필요)

  사용 가능 지표:
    - ASGAverageCPUUtilization (CPU 사용률)
    - ASGAverageNetworkIn / Out (네트워크 트래픽)
    - ALBRequestCountPerTarget (타겟당 요청 수 — 웹 서비스에 권장)
    - 커스텀 CloudWatch 메트릭 (애플리케이션이 직접 발행하는 지표)
```

### Step Scaling 상세

Step Scaling은 부하 정도에 따라 비례적으로 대응할 수 있다. Target Tracking과 달리 각 임계값 구간마다 추가/제거할 인스턴스 수를 명시적으로 지정한다.

```
단계별 확장 예시:

  CPU 60~70%: +1대
  CPU 70~85%: +2대
  CPU 85~95%: +4대
  CPU > 95%:  +8대 (긴급)

  장점: 부하 정도에 따라 비례적 대응 — 급증 시 빠르게 많은 인스턴스를 추가
  단점: 각 임계값과 추가 수를 직접 설정해야 하므로 튜닝이 필요
```

### Scheduled Scaling 예시

```
B2B SaaS (업무 시간에 트래픽 집중되는 서비스):
  평일 08:30 → Desired: 10대 (사전 확장 — 09시 업무 시작 전에 준비)
  평일 19:00 → Desired: 2대  (축소)
  주말       → Desired: 2대  (최소 유지)

이벤트 대응:
  세일 시작 1시간 전 → Desired: 50대 (사전 확장)
  세일 종료 후       → Target Tracking으로 전환 (자동 축소)
```

### Predictive Scaling

Predictive Scaling은 과거 메트릭 패턴을 ML 모델로 학습하여 **미래 부하를 예측하고 사전에 인스턴스를 확장**한다. Target Tracking은 부하가 실제로 증가한 후에야 반응하지만, Predictive Scaling은 부하 증가 전에 인스턴스를 미리 준비하므로 웜업 시간 동안의 성능 저하를 방지할 수 있다.

```
동작 원리:
  1. 과거 2주간의 CloudWatch 메트릭 데이터를 수집
  2. ML 모델이 향후 48시간의 트래픽 패턴을 예측
  3. 예측된 부하에 맞춰 해당 시점 이전에 인스턴스를 사전 확장
  4. 실제 부하와 예측의 차이를 반영하여 모델을 지속 학습

  장점:
    - Target Tracking보다 먼저 확장하여 웜업 시간을 확보
    - 주기적 패턴 (주간/월간 트래픽 변동)에 효과적

  제한:
    - 예측 불가능한 이벤트 (갑작스러운 바이럴)에는 부적합
    - 최소 24시간 메트릭 데이터가 있어야 예측 모델이 동작
```

---

## 4. 고급 설정

### Warm-up Period — 왜 필요한가?

새 인스턴스가 시작되면 OS 부팅, 애플리케이션 구동, 캐시 로딩 등의 초기화 과정이 필요하다. 이 기간 동안 인스턴스의 CPU/메모리 사용률은 초기화 작업 때문에 비정상적으로 높거나 낮을 수 있다. 만약 이 불안정한 지표를 스케일링 판단에 포함시키면, ASG가 **실제 부하와 무관하게 추가 스케일링을 트리거**하는 오판이 발생한다. Warm-up Period는 새 인스턴스의 지표를 스케일링 계산에서 일시적으로 제외하여, 지표가 실제 서비스 부하를 반영할 때까지 기다리는 설정이다.

```
새 인스턴스 시작 후 안정화 대기 시간:
  → 인스턴스 시작 → 앱 구동 → 캐시 로딩 → 서비스 준비
  → Warm-up 기간 동안 이 인스턴스의 지표를 스케일링 계산에서 제외
  → 초기화 과정의 비정상적 지표로 인한 불필요한 추가 스케일링 방지

  설정: 기본 300초, 앱 구동 시간에 맞게 조정
  예: Spring Boot 앱이 부팅에 120초, 캐시 워밍에 60초 소요 → Warm-up 180초
```

### Cooldown Period — 왜 필요한가?

스케일링 이벤트(인스턴스 추가/제거)가 발생하면, 변경된 용량이 CloudWatch 지표에 반영되기까지 시간이 걸린다. 예를 들어 인스턴스 3대를 추가했는데, 이 인스턴스들이 트래픽을 분산 처리하여 CPU가 내려가기까지 1~2분이 소요된다. 이 지연 기간 동안 ASG가 여전히 "CPU가 높다"고 판단하여 또 인스턴스를 추가하면, **과잉 프로비저닝**이 발생한다. Cooldown Period는 스케일링 이벤트 후 일정 시간 동안 추가 스케일링을 억제하여, **지표가 새로운 용량을 반영한 안정 상태에 도달할 시간**을 확보하는 설정이다.

```
스케일링 활동 후 다음 스케일링까지 대기:
  → Scale-Out 후 새 인스턴스가 부하를 분산하여 지표가 안정화될 시간 확보
  → 불필요한 반복 스케일링(플래핑) 방지
  → 기본 300초

  예: Scale-Out → 300초 대기 → 지표 재평가 → 필요 시 추가 스케일링
```

### Lifecycle Hook

Lifecycle Hook은 인스턴스의 시작/종료 과정에 **커스텀 작업을 삽입**하는 기능이다. 예를 들어 인스턴스가 서비스에 투입되기 전에 최신 코드를 배포하거나, 종료되기 전에 처리 중인 요청을 완료(드레이닝)할 수 있다.

```
인스턴스 시작/종료 시 커스텀 작업 수행:

  시작 Hook:
    Pending → Pending:Wait (인스턴스가 대기 상태로 진입)
      → 애플리케이션 배포
      → 설정 파일 다운로드
      → 캐시 워밍
    → InService (준비 완료 후 서비스 투입)

  종료 Hook:
    Terminating → Terminating:Wait (인스턴스가 종료 대기 상태)
      → 로그 수집/전송
      → 연결 드레이닝 (처리 중인 요청이 완료될 때까지 대기)
      → 서비스 등록 해제 (로드밸런서에서 제거)
    → Terminated

  Timeout: 기본 3600초 (1시간) — 이 시간 내에 완료 신호를 보내야 함
  Heartbeat: 주기적 신호로 timeout 연장 가능
```

---

## 5. 무상태(Stateless) 설계 원칙

Scale-Out이 올바르게 작동하려면, 인스턴스가 언제든 추가/제거되어도 서비스에 영향이 없어야 한다. 이를 위해 인스턴스 내부에 상태(세션, 파일, 캐시 등)를 저장하지 않고 외부 저장소로 분리해야 한다.

```
인스턴스가 언제든 추가/제거 가능하려면:

  세션:  Redis(ElastiCache) / DynamoDB에 저장
         → 사용자가 다른 인스턴스로 라우팅되어도 로그인 상태 유지
  파일:  S3에 저장
         → 인스턴스 종료 시 파일 손실 방지
  로그:  CloudWatch Logs로 중앙화
         → 종료된 인스턴스의 로그도 보존
  설정:  SSM Parameter Store / Secrets Manager
         → 설정 변경 시 모든 인스턴스에 일괄 적용
  캐시:  ElastiCache에 저장
         → 인스턴스 간 캐시 공유

  → 인스턴스는 "교체 가능한 부품"이 되어야 한다
  → Immutable Infrastructure (불변 인프라): 인스턴스를 수정하지 않고, 새로 교체하는 운영 방식
```

---

## 6. 실무 스케일링 전략 조합

```
권장 조합 (웹 서비스):

  기본 정책:
    Target Tracking: CPU 평균 60%
    최소 2대 / 최대 20대

  보조 정책:
    Scheduled: 피크 시간 사전 확장
    Predictive: 과거 패턴 기반 예측

  안전장치:
    Step Scaling: CPU > 85% → 즉시 +4대
    Warm-up: 180초
    Cooldown: 120초

  비용 최적화:
    기본 부하 → Reserved Instance / Savings Plan
    피크 부하 → On-Demand
    배치 작업 → Spot Instance
```

---

## 실무 팁

- Target Tracking의 CPU 목표값은 60~70%가 일반적이다. 너무 낮으면 비용 낭비, 너무 높으면 버스트 대응 여유가 없다
- Warm-up Period는 애플리케이션 부팅 시간 + 캐시 로딩 시간을 합산하여 설정한다 (일반적으로 120~300초)
- ASG 인스턴스 교체 시 Connection Draining(ALB의 Deregistration Delay)을 300초 이상 설정하여 진행 중인 요청 손실을 방지한다
- Scale-In 보호: 중요 인스턴스(리더 노드 등)에 Instance Scale-In Protection을 설정하여 축소 대상에서 제외한다

### 클라우드별 오토스케일링 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| **VM 오토스케일링** | Auto Scaling Group | Managed Instance Group | VM Scale Sets |
| **컨테이너 스케일링** | ECS Service Auto Scaling | GKE HPA/VPA | AKS HPA/VPA |
| **예측 스케일링** | Predictive Scaling | - | Predictive Autoscale |

---

## 참고문헌 (References)

- [AWS Auto Scaling 사용 설명서](https://docs.aws.amazon.com/autoscaling/ec2/userguide/what-is-amazon-ec2-auto-scaling.html)
- [AWS Auto Scaling 모범 사례](https://docs.aws.amazon.com/autoscaling/ec2/userguide/auto-scaling-best-practices.html)
- [AWS Target Tracking Scaling 정책](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-scaling-target-tracking.html)
- [Google Cloud Autoscaler 문서](https://cloud.google.com/compute/docs/autoscaler)
- [Azure VM Scale Sets 문서](https://learn.microsoft.com/ko-kr/azure/virtual-machine-scale-sets/overview)
- [Google SRE Book - Handling Overload](https://sre.google/sre-book/handling-overload/)
