# 컴퓨팅 (Computing) 문제

> AWS 컴퓨팅 서비스(EC2, Lambda, ECS/EKS, Fargate 등)에 대한 이해를 평가하는 문제입니다.

---

## Q14. EC2 인스턴스 유형(패밀리)의 종류와 각각의 적합한 워크로드를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### EC2 인스턴스 패밀리

| 패밀리 | 대표 시리즈 | 특성 | 적합한 워크로드 |
|--------|-----------|------|----------------|
| 범용 (General Purpose) | M, T | vCPU/메모리 균형 | 웹서버, 소규모 DB, 개발환경 |
| 컴퓨팅 최적화 (Compute Optimized) | C | 고성능 CPU | 배치 처리, 과학 연산, 게임서버, 인코딩 |
| 메모리 최적화 (Memory Optimized) | R, X | 대용량 메모리 | 인메모리 DB (Redis), SAP HANA, 실시간 분석 |
| 스토리지 최적화 (Storage Optimized) | I, D | 고속 로컬 스토리지 | NoSQL DB, 데이터 웨어하우스, 분산 파일시스템 |
| 가속 컴퓨팅 (Accelerated Computing) | P, G, Inf | GPU/추론 칩 | ML 학습, 그래픽 렌더링, 영상 트랜스코딩 |

### T 시리즈 Burstable 특성

```
T 시리즈 CPU 크레딧 메커니즘:

  평소(유휴)       → CPU 크레딧 축적
  부하 발생 시     → 축적된 크레딧 소비하여 버스트
  크레딧 소진 시   → 베이스라인 성능으로 제한 (Unlimited 모드 제외)

  T3 예시:
  - 베이스라인: 20~30% CPU
  - 버스트: 최대 100% CPU (크레딧 소비)
  - Unlimited 모드: 크레딧 초과 시 추가 과금으로 버스트 유지
```

**인스턴스 네이밍 규칙**: `m5.xlarge` = 패밀리(m) + 세대(5) + 크기(xlarge)

</details>

---

## Q15. Spot Instance, Reserved Instance, On-Demand의 차이와 비용 최적화 전략을 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 구매 옵션 비교

| 구분 | On-Demand | Reserved Instance (RI) | Savings Plan | Spot Instance |
|------|-----------|----------------------|--------------|---------------|
| 할인율 | 기준 가격 | 최대 72% | 최대 72% | 최대 90% |
| 약정 | 없음 | 1년/3년 | 1년/3년 | 없음 |
| 중단 위험 | 없음 | 없음 | 없음 | 2분 전 통보 후 회수 가능 |
| 유연성 | 최고 | 낮음 (인스턴스 고정) | 중간 (패밀리/리전 유연) | 높음 |
| 적합 용도 | 단기/예측불가 워크로드 | 24/7 안정 워크로드 | 다양한 컴퓨팅 사용 | 배치, CI/CD, 내결함성 작업 |

### 비용 최적화 전략

```
워크로드별 구매 옵션 매핑:

  기본 부하 (24/7 상시 운영)  → Reserved Instance / Savings Plan
  피크 부하 (예측 불가 트래픽) → On-Demand
  배치/비동기 작업            → Spot Instance
  개발/테스트 환경            → Spot + On-Demand 혼합

비용 최적화 조합 예시:
  ┌─────────────────────────────────┐
  │ ████████████  RI (기본 부하 70%) │
  │ ████         On-Demand (피크 20%)│
  │ ██           Spot (배치 10%)     │
  └─────────────────────────────────┘
```

**Spot 중단 대응**: Spot Fleet, 다중 인스턴스 타입/AZ 분산, 체크포인트 저장

</details>

---

## Q16. AMI(Amazon Machine Image)의 역할과 Golden AMI 전략을 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### AMI란?

EC2 인스턴스를 시작하기 위한 템플릿으로, OS + 소프트웨어 + 설정이 포함된 이미지이다.

```
AMI 구성 요소:
  - 루트 볼륨 스냅샷 (OS + 설치된 소프트웨어)
  - 시작 권한 (공개/비공개/특정 계정)
  - 블록 디바이스 매핑 (EBS 볼륨 구성)
```

### Golden AMI 전략

조직의 보안/운영 표준을 반영한 사전 구성 AMI를 만들어 모든 인스턴스의 기반으로 사용하는 전략이다.

```
Golden AMI에 포함할 항목:
  - 최신 보안 패치가 적용된 OS
  - 공통 에이전트 (CloudWatch Agent, SSM Agent, 보안 에이전트)
  - 하드닝 설정 (불필요 포트 차단, SSH 키 정책 등)
  - 조직 표준 설정 (로깅, 모니터링, 태그 정책)

자동 빌드 파이프라인 (Packer 활용):
  [Packer 템플릿] → [기본 AMI 시작]
         ↓
  [보안 패치 적용] → [에이전트 설치]
         ↓
  [테스트 (Inspector 스캔)] → [Golden AMI 등록]
         ↓
  [이전 AMI 폐기(Deprecate)]
```

**주기적 갱신**: 월 1회 이상 재빌드하여 보안 패치 최신 상태 유지

</details>

---

## Q17. 오토스케일링의 동작 원리를 설명하고, 스케일링 정책을 설계하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### Auto Scaling Group (ASG) 구성 요소

```
ASG 핵심 설정:
  - Launch Template: 인스턴스 사양 정의 (AMI, 타입, SG, UserData)
  - 최소 / 최대 / 희망(Desired) 인스턴스 수
  - 가용 영역(AZ) 분배
  - 헬스 체크: EC2 또는 ELB 기반
```

### 스케일링 정책 유형

| 정책 | 동작 방식 | 사용 시나리오 |
|------|----------|-------------|
| Target Tracking | 목표 지표 유지 (예: CPU 평균 60%) | 가장 일반적, 자동 조정 |
| Step Scaling | 임계값 초과 정도에 따라 단계별 확장 | 급격한 트래픽 변동 |
| Scheduled Scaling | 특정 시간에 예약 확장/축소 | 예측 가능한 패턴 (출퇴근, 이벤트) |
| Predictive Scaling | ML 기반 트래픽 예측 후 선제 확장 | 주기적 패턴이 있는 워크로드 |

### 고급 설정

```
Warm-up Period (워밍업):
  - 새 인스턴스가 안정화될 때까지 스케일링 지표에서 제외
  - 애플리케이션 기동 + 캐시 워밍 시간 고려 (예: 300초)

Cooldown Period (쿨다운):
  - 스케일링 활동 후 다음 스케일링까지 대기 시간
  - 지표 안정화 방지용 (기본 300초)

Lifecycle Hook:
  [인스턴스 시작] → Pending:Wait → (초기화 스크립트 실행) → InService
  [인스턴스 종료] → Terminating:Wait → (로그 수집/연결 드레이닝) → Terminated
```

### 스케일링 정책 설계 예시 (웹 서비스)

```
기본 정책:
  - Target Tracking: CPU 평균 60% 유지
  - 최소 2대 / 최대 20대 / 희망 4대

보조 정책:
  - Scheduled: 월~금 09:00 → 희망 8대, 18:00 → 희망 4대
  - Predictive: 과거 2주 패턴 기반 선제 확장

안전장치:
  - Step Scaling: CPU > 85% → 즉시 4대 추가
  - Warm-up: 180초, Cooldown: 120초
```

</details>

---

## Q18. EBS 볼륨 유형별 특성과 선택 기준을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### EBS 볼륨 유형 비교

| 유형 | 카테고리 | 최대 IOPS | 최대 처리량 | 비용 | 주요 용도 |
|------|---------|-----------|-----------|------|----------|
| gp3 | 범용 SSD | 16,000 | 1,000 MB/s | 낮음 | 대부분의 워크로드 (기본 권장) |
| gp2 | 범용 SSD | 16,000 | 250 MB/s | 중간 | 레거시 (gp3로 전환 권장) |
| io2 Block Express | 프로비저닝 SSD | 256,000 | 4,000 MB/s | 높음 | 고성능 DB (Oracle, SAP HANA) |
| st1 | 처리량 최적화 HDD | 500 | 500 MB/s | 낮음 | 빅데이터, 로그 처리, DW |
| sc1 | 콜드 HDD | 250 | 250 MB/s | 최저 | 아카이브, 비활성 데이터 |

### 선택 기준 의사결정

```
볼륨 선택 플로우:

  부팅 볼륨인가?
    → Yes: gp3 (SSD만 부팅 가능)

  높은 IOPS 필요? (> 16,000)
    → Yes: io2 Block Express

  순차 읽기/쓰기 위주?
    → Yes + 자주 접근: st1
    → Yes + 드물게 접근: sc1

  그 외 일반 워크로드
    → gp3 (IOPS와 처리량 독립 설정 가능)
```

### gp3 vs gp2 핵심 차이

```
gp2: IOPS가 볼륨 크기에 비례 (3 IOPS/GB, 최소 100)
     → 높은 IOPS가 필요하면 큰 볼륨을 구매해야 함

gp3: IOPS와 처리량을 독립적으로 설정
     → 기본 3,000 IOPS / 125 MB/s 포함
     → 추가 IOPS/처리량만 별도 과금 → 비용 최적화
```

**Multi-Attach**: io2만 지원, 동일 AZ 내 최대 16개 인스턴스에 동시 연결 가능

</details>

---

## Q19. Lambda의 Cold Start 문제를 설명하고, 해결 방안을 서술하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### Cold Start란?

Lambda 함수가 처음 호출되거나 유휴 상태 후 호출될 때, 실행 환경을 새로 생성하면서 발생하는 지연 시간이다.

```
Cold Start 발생 과정:

  [요청 수신]
      ↓
  [실행 환경 생성] ← Cold Start 구간
  [코드 다운로드]   ← (수백 ms ~ 수 초)
  [런타임 초기화]   ←
  [핸들러 외부 코드 실행] ←
      ↓
  [핸들러 실행] ← Warm Start 시 여기서부터 시작
      ↓
  [응답 반환]

Cold Start 시간 요인:
  - 런타임: Java/C# (수 초) > Python/Node.js (수백 ms)
  - 패키지 크기: 클수록 다운로드/로딩 시간 증가
  - VPC 연결: ENI 생성 추가 지연 (개선됨)
  - 메모리 할당량: 적으면 CPU도 적어 초기화 느림
```

### 해결 방안

| 방안 | 설명 | 효과 |
|------|------|------|
| Provisioned Concurrency | 미리 N개 실행 환경을 warm 상태로 유지 | Cold Start 완전 제거 (비용 발생) |
| SnapStart | JVM 스냅샷으로 Java 초기화 단축 | Java Cold Start 10배 개선 |
| 함수 경량화 | 불필요 의존성 제거, 레이어 분리 | 다운로드/로딩 시간 단축 |
| 런타임 선택 | Python/Node.js 등 경량 런타임 사용 | 초기화 시간 최소화 |
| 메모리 증가 | 메모리 ↑ = CPU ↑ = 초기화 빨라짐 | 전체 실행 시간 단축 |
| 워밍 스케줄 | EventBridge로 주기적 호출하여 warm 유지 | 간단하지만 불안정 |

### Provisioned Concurrency 설정 전략

```
Application Auto Scaling 연동:
  - Target Tracking: 사용률 70% 유지
  - Scheduled: 피크 시간대 미리 확보
  - 비용: 항상 실행 환경 유지 → On-Demand 대비 추가 과금

권장 조합:
  피크 시간  → Provisioned Concurrency (예: 100)
  비피크     → 일반 On-Demand (Cold Start 허용)
```

</details>

---

## Q20. 컨테이너 실행 환경: ECS vs EKS vs Fargate를 비교하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 핵심 비교

| 구분 | ECS | EKS | Fargate |
|------|-----|-----|---------|
| 오케스트레이터 | AWS 자체 | Kubernetes (오픈소스) | 해당 없음 (실행 엔진) |
| 제어 플레인 | AWS 관리 | AWS 관리 (K8s API) | 해당 없음 |
| 데이터 플레인 | EC2 또는 Fargate | EC2 또는 Fargate | 서버리스 (AWS 관리) |
| 학습 곡선 | 낮음 | 높음 (K8s 지식 필요) | 가장 낮음 |
| 이식성 | AWS 종속 | 멀티 클라우드 가능 | AWS 종속 |
| 비용 | EC2 비용만 | EC2 + 클러스터 비용 ($0.10/hr) | vCPU+메모리 기반 과금 |
| 적합 대상 | AWS 올인 팀 | K8s 경험 팀, 멀티클라우드 | 운영 최소화 원하는 팀 |

### 아키텍처 구조

```
ECS 구조:
  [ECS Cluster]
    ├─ [Service] → [Task Definition] → [Task(컨테이너)]
    ├─ [EC2 인스턴스] ← 데이터 플레인 (직접 관리)
    └─ [Fargate]     ← 데이터 플레인 (서버리스)

EKS 구조:
  [EKS Cluster]
    ├─ [Control Plane] → AWS 관리형 (etcd, API Server 등)
    ├─ [Managed Node Group] ← EC2 기반
    ├─ [Fargate Profile]    ← 서버리스
    └─ [Karpenter]          ← 자동 노드 프로비저닝

Fargate (실행 모드):
  - ECS + Fargate: Task 단위 서버리스
  - EKS + Fargate: Pod 단위 서버리스
  → 서버 관리 불필요, 패치/스케일링 자동
```

### 선택 가이드

```
AWS 단독 사용 + 단순한 컨테이너 운영  → ECS + Fargate
K8s 에코시스템 활용 + 멀티클라우드     → EKS
운영 인력 최소 + 소규모 서비스         → Fargate (ECS 또는 EKS)
비용 최적화 + 대규모 클러스터          → EKS + EC2 (Karpenter)
```

</details>

---

## Q21. Graviton(ARM) 프로세서의 특성과 마이그레이션 전략을 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### Graviton 프로세서 특성

```
AWS Graviton (ARM 아키텍처):
  - Graviton2: x86 대비 최대 40% 가성비 향상
  - Graviton3: Graviton2 대비 25% 성능 향상, 60% 에너지 절감
  - Graviton4: 최신 세대, 더 높은 성능

성능/비용 이점:
  - 동일 사양 대비 약 20% 저렴한 가격
  - 동일 가격 대비 약 25% 높은 성능
  - 와트당 성능 최대 60% 우수 (탄소 절감)
```

### 호환성 확인

```
호환 가능:
  ✅ 인터프리터 언어 (Python, Node.js, Ruby) → 대부분 즉시 호환
  ✅ Go, Rust, Java → ARM 네이티브 빌드 지원
  ✅ 컨테이너 → multi-arch 이미지 빌드로 대응

주의 필요:
  ⚠️ C/C++ 네이티브 바이너리 → ARM용 재컴파일 필요
  ⚠️ x86 전용 라이브러리 의존 → 대체 라이브러리 확인
  ⚠️ 상용 소프트웨어 → ARM 지원 여부 확인
```

### 마이그레이션 전략

```
1단계: 호환성 평가
  - 애플리케이션 의존성 목록 확인
  - ARM 미지원 바이너리/라이브러리 식별

2단계: Multi-Arch 빌드 구성
  Docker Buildx 활용:
    docker buildx build --platform linux/amd64,linux/arm64 -t myapp:latest .

3단계: 점진적 전환
  - 개발/테스트 환경에서 먼저 검증
  - 카나리 배포로 프로덕션 일부 전환
  - 성능/안정성 확인 후 전체 전환

4단계: ASG 혼합 구성
  - Mixed Instance Policy로 x86 + ARM 병행
  - 문제 발생 시 x86으로 즉시 롤백 가능
```

</details>

---

## Q22. 서버리스 아키텍처로 전체 웹 서비스를 구성하는 방안과 한계를 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 서버리스 웹 서비스 아키텍처

```
┌─────────────────────────────────────────────────┐
│                   클라이언트                      │
└────────────────────┬────────────────────────────┘
                     ↓
┌─────────────────────────────────────────────────┐
│  CloudFront (CDN) + S3 (정적 호스팅)             │
│  → React/Vue SPA, 정적 자산                      │
└────────────────────┬────────────────────────────┘
                     ↓
┌─────────────────────────────────────────────────┐
│  Amazon Cognito (인증/인가)                       │
│  → 회원가입, 로그인, JWT 토큰 발급               │
└────────────────────┬────────────────────────────┘
                     ↓
┌─────────────────────────────────────────────────┐
│  API Gateway (REST/HTTP API)                     │
│  → 요청 라우팅, 인증 검증, 스로틀링              │
└────────────────────┬────────────────────────────┘
                     ↓
┌─────────────────────────────────────────────────┐
│  Lambda (비즈니스 로직)                           │
│  → CRUD, 데이터 처리, 외부 API 연동              │
└───────┬──────────┬──────────┬───────────────────┘
        ↓          ↓          ↓
   [DynamoDB]  [S3 파일]  [SQS/SNS/EventBridge]
   (데이터)    (스토리지)   (비동기 처리/이벤트)
```

### 서버리스의 한계

| 한계 | 설명 | 완화 방안 |
|------|------|----------|
| Cold Start | 초기 응답 지연 | Provisioned Concurrency |
| 실행 시간 제한 | Lambda 최대 15분 | Step Functions로 분할 |
| 상태 관리 | 함수 간 상태 공유 어려움 | DynamoDB/ElastiCache 활용 |
| 벤더 종속 (Lock-in) | AWS 서비스에 강하게 결합 | 서버리스 프레임워크 추상화 |
| 동시성 제한 | 리전당 기본 1,000 동시 실행 | 할당량 증가 요청 |
| 디버깅 어려움 | 분산 환경 추적 복잡 | X-Ray, CloudWatch Insights |
| 비용 예측 | 사용량 기반이라 예측 어려움 | 예산 알림, 비용 모니터링 |

### 서버리스가 적합한/부적합한 경우

```
적합:
  ✅ 이벤트 기반 처리 (파일 업로드 → 변환)
  ✅ API 백엔드 (CRUD 위주)
  ✅ 트래픽 변동이 큰 서비스 (0 → 대규모)
  ✅ 마이크로서비스 (기능별 독립 배포)

부적합:
  ❌ 장시간 실행 작업 (> 15분)
  ❌ WebSocket 상시 연결 (비용 비효율)
  ❌ 고성능 컴퓨팅 (GPU, 대용량 메모리)
  ❌ 레거시 모놀리식 마이그레이션
```

</details>

---

## Q23. Bare Metal vs VM vs Container vs Serverless의 격리 수준과 오버헤드를 비교하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 가상화 수준별 비교

| 구분 | Bare Metal | VM | Container | Serverless |
|------|-----------|-----|-----------|------------|
| 격리 수준 | 물리적 (최고) | OS 수준 (강함) | 프로세스 수준 (보통) | 함수 수준 (강함*) |
| 오버헤드 | 없음 | 높음 (Hypervisor + Guest OS) | 낮음 (공유 커널) | 중간 (관리형 환경) |
| 부팅 시간 | 수 분 | 수십 초 ~ 수 분 | 수 초 | 수백 ms (Warm) |
| 리소스 효율 | 100% | 70~85% | 90~95% | 사용량 비례 |
| 밀도 | 1 앱/서버 | 수십 VM/서버 | 수백 컨테이너/서버 | 무제한 (관리형) |
| 관리 부담 | 최고 (HW 포함) | 높음 (OS 관리) | 중간 (런타임 관리) | 최저 (코드만) |

### 격리 기술 스택

```
Bare Metal:
  [App] → [OS] → [Hardware]
  → 물리적 격리, 하드웨어 직접 접근, 최고 성능

VM (Hypervisor):
  [App] → [Guest OS] → [Hypervisor] → [Host OS] → [Hardware]
  → Type 1: Xen, KVM (AWS Nitro)
  → Type 2: VirtualBox, VMware Workstation

Container:
  [App] → [Container Runtime] → [Host OS] → [Hardware]
  → 리눅스 커널 기능: namespace(격리) + cgroup(리소스 제한)
  → 커널 공유 → 커널 취약점 시 탈출 위험

Serverless (Firecracker MicroVM):
  [Function] → [MicroVM] → [Host]
  → VM 수준 격리 + 컨테이너 수준 속도
```

### 강화된 컨테이너 격리 기술

| 기술 | 방식 | 특성 |
|------|------|------|
| gVisor | 사용자 공간 커널 (Sentry) | 시스템콜 필터링, 호환성 이슈 가능 |
| Kata Containers | 경량 VM 내부에서 컨테이너 실행 | VM 격리 + 컨테이너 경험, 오버헤드 약간 증가 |
| Firecracker | MicroVM (AWS Lambda/Fargate 사용) | 125ms 부팅, 5MB 메모리, VM 수준 격리 |

```
격리 수준 강도:
  Bare Metal > VM ≥ Firecracker > Kata > gVisor > 일반 컨테이너

부팅 속도:
  일반 컨테이너 > Firecracker > gVisor > Kata > VM > Bare Metal
```

</details>

---

## Q24. Placement Group의 종류와 사용 시나리오를 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### Placement Group 종류

| 유형 | 배치 방식 | 특성 | 사용 시나리오 |
|------|----------|------|-------------|
| Cluster | 동일 AZ, 동일 랙 근접 배치 | 최저 지연, 높은 네트워크 처리량 (10Gbps+) | HPC, 금융 거래, 분산 학습 |
| Spread | AZ 내 서로 다른 하드웨어에 분산 | 최대 7개/AZ, 하드웨어 장애 격리 | 고가용성 필수 소규모 인스턴스 |
| Partition | AZ 내 파티션(랙 그룹) 단위 분산 | 파티션별 독립 랙, 대규모 분산 시스템 | HDFS, HBase, Cassandra, Kafka |

### 배치 시각화

```
Cluster Placement Group:
  ┌─── 동일 랙 / 동일 AZ ───┐
  │ [EC2] [EC2] [EC2] [EC2]  │  ← 초저지연 네트워크
  │ [EC2] [EC2] [EC2] [EC2]  │
  └──────────────────────────┘
  장점: 10Gbps+ 네트워크, 최저 지연
  단점: 랙 장애 시 전체 영향, 단일 AZ

Spread Placement Group:
  AZ-1          AZ-2          AZ-3
  ┌─랙A─┐     ┌─랙C─┐     ┌─랙E─┐
  │[EC2] │     │[EC2] │     │[EC2] │
  └──────┘     └──────┘     └──────┘
  ┌─랙B─┐     ┌─랙D─┐     ┌─랙F─┐
  │[EC2] │     │[EC2] │     │[EC2] │
  └──────┘     └──────┘     └──────┘
  장점: 하드웨어 장애 완전 격리
  단점: AZ당 최대 7개 인스턴스

Partition Placement Group:
  AZ-1
  ┌─파티션1─┐  ┌─파티션2─┐  ┌─파티션3─┐
  │[EC2]    │  │[EC2]    │  │[EC2]    │
  │[EC2]    │  │[EC2]    │  │[EC2]    │
  │[EC2]    │  │[EC2]    │  │[EC2]    │
  └─────────┘  └─────────┘  └─────────┘
  (독립 랙)     (독립 랙)     (독립 랙)
  장점: 파티션 간 장애 격리 + 대규모 확장
  단점: 파티션 내부는 장애 공유 가능
```

### 선택 가이드

```
초저지연 + 고대역폭 필요?        → Cluster
소규모 + 하드웨어 장애 격리?     → Spread
대규모 분산 시스템 + 랙 인식?    → Partition
```

**주의**: Placement Group은 생성 후 유형 변경 불가, 인스턴스 추가 시 용량 부족 오류 가능 (동일 인스턴스 타입 사용 권장)

</details>
