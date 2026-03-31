# 컴퓨팅 (Computing) 솔루션 가이드

> 이 문서는 [컴퓨팅 문제](../questions/02_computing.md) Q14~Q24에 대한 개념 정리와 심화 해설입니다.

---

## 1. EC2 인스턴스

> 관련 문제: [Q14 - 인스턴스 유형](#ec2-인스턴스-패밀리) | [Q16 - AMI와 Golden AMI](#ami와-golden-ami-전략) | [Q24 - Placement Group](#placement-group)

### EC2 인스턴스 패밀리

EC2 인스턴스 패밀리는 워크로드의 리소스 요구사항에 따라 최적화된 하드웨어 조합을 제공한다.

```
인스턴스 네이밍 규칙:
  m5a.2xlarge
  │││  └── 크기 (nano ~ metal)
  ││└── 추가 속성 (a=AMD, g=Graviton, n=네트워크강화, d=로컬NVMe)
  │└── 세대 (숫자가 클수록 최신)
  └── 패밀리 (범용:M/T, 컴퓨팅:C, 메모리:R/X, 스토리지:I/D, 가속:P/G)
```

#### 패밀리별 상세

| 패밀리 | 시리즈 | vCPU:메모리 비율 | 핵심 특성 | 대표 워크로드 |
|--------|--------|----------------|----------|-------------|
| 범용 | M7i, M7g | 1:4 | 균형 잡힌 리소스 | 웹/앱 서버, 소규모 DB |
| 범용 (버스트) | T3, T3a | 1:4 (가변) | CPU 크레딧 기반 버스트 | 개발환경, 마이크로서비스 |
| 컴퓨팅 최적화 | C7i, C7g | 1:2 | 고성능 CPU | 배치 처리, HPC, 인코딩 |
| 메모리 최적화 | R7i, X2idn | 1:8 ~ 1:16 | 대용량 메모리 | 인메모리 DB, SAP HANA |
| 스토리지 최적화 | I4i, D3 | 고속 NVMe/대용량 HDD | 높은 순차/랜덤 I/O | NoSQL, 데이터 웨어하우스 |
| 가속 컴퓨팅 | P5, G5, Inf2 | GPU/추론 칩 탑재 | 병렬 연산 | ML 학습, 추론, 렌더링 |

#### T 시리즈 CPU 크레딧 상세

```
크레딧 축적/소비 메커니즘:

  베이스라인 (t3.medium = 20%):
    사용 < 20%  → 크레딧 축적 (시간당 24 크레딧)
    사용 = 20%  → 크레딧 변동 없음
    사용 > 20%  → 크레딧 소비 (버스트)

  모드 선택:
    Standard 모드: 크레딧 소진 → 베이스라인으로 제한
    Unlimited 모드: 크레딧 소진 → 추가 과금으로 버스트 유지
                    (vCPU-시간당 $0.05 추가)

  주의: Unlimited 모드에서 지속적으로 버스트하면
        상위 인스턴스(m5 등)보다 비쌀 수 있음
```

### AMI와 Golden AMI 전략

AMI(Amazon Machine Image)는 EC2 인스턴스의 부팅 가능한 이미지 템플릿이다.

```
Golden AMI 파이프라인 (Packer + CI/CD):

  ┌─────────────┐     ┌──────────────┐     ┌──────────────┐
  │ Packer 템플릿 │ →  │  빌드 실행     │ →  │  테스트 검증   │
  │ (HCL/JSON)   │     │ - OS 패치     │     │ - Inspector  │
  │              │     │ - 에이전트 설치 │     │ - CIS 벤치마크│
  │              │     │ - 하드닝       │     │ - 부팅 테스트  │
  └─────────────┘     └──────────────┘     └──────┬───────┘
                                                   ↓
  ┌─────────────┐     ┌──────────────┐     ┌──────────────┐
  │ 이전 AMI 폐기 │ ←  │ Launch Template│ ←  │ AMI 등록      │
  │ (Deprecate)  │     │ 자동 업데이트   │     │ + 태그 지정   │
  └─────────────┘     └──────────────┘     └──────────────┘

Golden AMI 포함 항목:
  - 최신 보안 패치 OS (Amazon Linux 2023 / Ubuntu)
  - CloudWatch Agent (메트릭/로그 수집)
  - SSM Agent (원격 관리, 패치 자동화)
  - 보안 에이전트 (EDR, 취약점 스캐너)
  - CIS 하드닝 적용 (불필요 서비스 제거, 방화벽 설정)
```

### Placement Group

인스턴스의 물리적 배치 전략을 제어하여 네트워크 성능 또는 장애 격리를 최적화한다.

| 유형 | 목적 | 제약 | 대표 사례 |
|------|------|------|----------|
| Cluster | 초저지연 네트워크 | 단일 AZ, 랙 장애 위험 | MPI 기반 HPC, 분산 ML 학습 |
| Spread | 하드웨어 장애 격리 | AZ당 최대 7 인스턴스 | 고가용성 마스터 노드, ZooKeeper |
| Partition | 대규모 분산 장애 격리 | AZ당 최대 7 파티션 | HDFS, Cassandra, Kafka 브로커 |

> 참고: [오토스케일링과 서버리스](../system_design/09_autoscaling_serverless.md) - ASG와 Placement Group 연동

---

## 2. 비용 최적화

> 관련 문제: [Q15 - 구매 옵션과 비용 전략](#구매-옵션-상세)

### 구매 옵션 상세

```
비용 구조 비교 (m5.xlarge 기준, us-east-1 예시):

  On-Demand:     $0.192/hr  (기준가)
  1년 RI (전납):  $0.120/hr  (37% 할인)
  3년 RI (전납):  $0.077/hr  (60% 할인)
  Savings Plan:  $0.077/hr  (유연한 RI, 동일 할인)
  Spot:          $0.019/hr  (최대 90% 할인, 변동)
```

#### Savings Plan vs Reserved Instance

| 비교 항목 | Reserved Instance | Compute Savings Plan |
|----------|------------------|---------------------|
| 적용 범위 | 특정 인스턴스 타입/리전 | 모든 인스턴스 + Fargate + Lambda |
| 유연성 | 낮음 (Convertible RI로 완화) | 높음 (패밀리/리전/OS 변경 가능) |
| 할인율 | 최대 72% | 최대 66% |
| 권장 | 안정적이고 변경 없는 워크로드 | 다양한 컴퓨팅을 사용하는 환경 |

#### Spot Instance 안정적 활용 전략

```
Spot 중단 대응 아키텍처:

  [Spot Fleet / ASG Mixed Instance Policy]
    ├─ 다중 인스턴스 타입 (m5.xlarge, m5a.xlarge, m4.xlarge)
    ├─ 다중 AZ 분산
    ├─ Capacity-Optimized 할당 전략
    └─ On-Demand Fallback (Spot 부족 시)

  체크포인트 저장:
    - 2분 전 중단 알림 → S3에 작업 상태 저장
    - 재시작 시 마지막 체크포인트부터 재개
    - SQS 작업 큐: 실패한 작업 자동 재처리
```

> 참고: [오토스케일링과 서버리스](../system_design/09_autoscaling_serverless.md) - ASG Mixed Instance Policy

---

## 3. 오토스케일링

> 관련 문제: [Q17 - 오토스케일링 정책 설계](#스케일링-정책-심화)

### 스케일링 정책 심화

#### Target Tracking vs Step Scaling 선택 기준

```
Target Tracking:
  - 목표: "CPU 평균 60% 유지"
  - ASG가 자동으로 스케일 인/아웃 조절
  - 가장 간단하고 대부분의 경우 권장
  - 단점: 급격한 트래픽 급증에 반응 느림

Step Scaling:
  - 세밀한 제어: "CPU 70% → +2대, 85% → +4대, 95% → +8대"
  - 트래픽 급증 시 빠른 대응 가능
  - 설정 복잡, 튜닝 필요

권장 조합:
  기본: Target Tracking (CPU 60%)
  보조: Step Scaling (CPU 85% 이상 긴급 확장)
  예약: Scheduled (알려진 피크 대비)
  예측: Predictive (주기적 패턴이 있으면 추가)
```

#### Lifecycle Hook 활용

```
시작 시 (Launching):
  [인스턴스 생성] → Pending:Wait
    → 애플리케이션 배포 완료 대기
    → 헬스 체크 통과 확인
    → 서비스 등록 (Service Discovery)
  → InService

종료 시 (Terminating):
  [종료 결정] → Terminating:Wait
    → 연결 드레이닝 (ALB에서 제거, 기존 요청 완료 대기)
    → 로그/메트릭 수집 및 전송
    → 서비스 등록 해제
  → Terminated

Timeout: 기본 3600초 (1시간), 최대 48시간
Heartbeat: 주기적으로 생존 신호 전송하여 timeout 연장
```

> 참고: [오토스케일링과 서버리스](../system_design/09_autoscaling_serverless.md) - 오토스케일링 동작 흐름 및 정책 유형 상세

---

## 4. 스토리지 (EBS)

> 관련 문제: [Q18 - EBS 볼륨 유형](#ebs-볼륨-심화)

### EBS 볼륨 심화

#### IOPS vs 처리량 이해

```
IOPS (Input/Output Operations Per Second):
  - 초당 읽기/쓰기 작업 횟수
  - 랜덤 I/O에 중요 (DB 트랜잭션, OLTP)

처리량 (Throughput, MB/s):
  - 초당 전송 데이터량
  - 순차 I/O에 중요 (로그 기록, 빅데이터 분석, 백업)

관계:
  처리량 = IOPS × I/O 크기
  예: 3,000 IOPS × 256KB = 750 MB/s
```

#### gp3 비용 최적화 사례

```
시나리오: 500GB 볼륨, 5,000 IOPS, 250 MB/s 필요

gp2:
  - 500GB = 1,500 IOPS (부족, 볼륨 확대 필요)
  - 1,667GB 필요 (5,000 IOPS ÷ 3 IOPS/GB)
  - 비용: 1,667GB × $0.10 = $166.7/월

gp3:
  - 500GB 기본 = 3,000 IOPS + 125 MB/s
  - 추가: 2,000 IOPS ($0.005 × 2,000 = $10)
  - 추가: 125 MB/s ($0.04 × 125 = $5)
  - 비용: 500GB × $0.08 + $10 + $5 = $55/월

  → gp3가 67% 저렴
```

#### EBS 스냅샷과 운영

```
스냅샷 특성:
  - 증분 백업: 변경된 블록만 저장 → 빠르고 저렴
  - S3에 저장 (99.999999999% 내구성)
  - 리전 간 복사 가능 → DR 전략에 활용
  - 암호화된 볼륨 → 암호화된 스냅샷 자동 생성

Fast Snapshot Restore (FSR):
  - 스냅샷에서 복원한 볼륨의 초기 성능 저하 방지
  - AZ당 활성화, 추가 비용 발생
```

---

## 5. 서버리스

> 관련 문제: [Q19 - Lambda Cold Start](#lambda-심화) | [Q22 - 서버리스 아키텍처](#서버리스-아키텍처-설계)

### Lambda 심화

#### 실행 환경 생명주기

```
┌─── Cold Start ──────────────────────────────┐
│ 1. 실행 환경 생성 (컨테이너 프로비저닝)       │
│ 2. 배포 패키지 다운로드 (S3/ECR)             │
│ 3. 런타임 부트스트랩 (Python/Node/Java 초기화)│
│ 4. Init 코드 실행 (핸들러 외부 코드)          │
└─────────────────────────────────────────────┘
         ↓
┌─── Warm Invocation (재사용) ──────────────┐
│ 5. 핸들러 실행                             │
│ 6. 응답 반환                               │
│ (이후 동일 환경에서 5-6 반복)               │
└────────────────────────────────────────────┘
         ↓ (유휴 시간 경과)
     실행 환경 폐기 → 다음 요청 시 Cold Start
```

#### SnapStart (Java 최적화)

```
기존 Java Cold Start:
  JVM 시작 → 클래스 로딩 → DI 프레임워크 초기화 → 핸들러 준비
  → 수 초 ~ 10초+

SnapStart 동작:
  배포 시: Init 코드 실행 → Firecracker 스냅샷 저장 (메모리 + 디스크)
  호출 시: 스냅샷 복원 → 핸들러 즉시 실행
  → Cold Start 10배 이상 개선

주의 사항:
  - 고유 값(Random seed, 연결 객체)은 afterRestore 훅에서 재초기화
  - 현재 Java 11/17 Corretto 런타임 지원
```

### 서버리스 아키텍처 설계

```
전형적인 서버리스 웹 서비스 구성:

  프론트엔드:
    CloudFront → S3 (정적 호스팅)
    → React/Vue SPA

  인증:
    Amazon Cognito → JWT 토큰 발급/검증
    → 소셜 로그인 (Google, Apple), MFA 지원

  API:
    API Gateway (HTTP API) → Lambda
    → REST 또는 WebSocket API
    → 캐싱, 스로틀링, API Key 관리

  데이터:
    DynamoDB (메인 DB) → DAX (캐시)
    S3 (파일 스토리지)
    Aurora Serverless (RDB 필요 시)

  비동기 처리:
    EventBridge → SQS → Lambda
    Step Functions (워크플로우 오케스트레이션)
```

> 참고: [오토스케일링과 서버리스](../system_design/09_autoscaling_serverless.md) - Lambda 동시성 관리 및 서버리스 패턴 상세

---

## 6. 컨테이너

> 관련 문제: [Q20 - ECS vs EKS vs Fargate](#컨테이너-서비스-선택-가이드) | [Q21 - Graviton 마이그레이션](#graviton-마이그레이션)

### 컨테이너 서비스 선택 가이드

```
의사결정 트리:

  Kubernetes가 필요한가?
  ├─ Yes: K8s 에코시스템/멀티클라우드/기존 K8s 경험
  │   └─ EKS
  │       ├─ 서버 관리 원함 → EKS + Managed Node Group
  │       ├─ 서버 관리 불필요 → EKS + Fargate
  │       └─ 비용 최적화 → EKS + Karpenter (자동 노드 프로비저닝)
  │
  └─ No: AWS 네이티브로 충분
      └─ ECS
          ├─ 서버 관리 원함 → ECS + EC2
          └─ 서버 관리 불필요 → ECS + Fargate
```

#### ECS 핵심 개념 매핑

```
Docker 개념        → ECS 개념
docker-compose.yml → Task Definition
docker run         → Task
docker service     → ECS Service
docker swarm       → ECS Cluster
```

#### EKS vs ECS 운영 비교

| 항목 | ECS | EKS |
|------|-----|-----|
| 서비스 메시 | App Mesh | Istio, Linkerd |
| 서비스 디스커버리 | Cloud Map | CoreDNS |
| 시크릿 관리 | Secrets Manager 연동 | K8s Secrets + External Secrets |
| CI/CD | CodePipeline/CodeDeploy | ArgoCD, Flux |
| 모니터링 | CloudWatch Container Insights | Prometheus + Grafana |
| IAM | Task Role | IRSA (IAM Roles for Service Accounts) |

> 참고: [컨테이너와 오케스트레이션](../system_design/11_container_orchestration.md) - 컨테이너 기본 개념 및 K8s 아키텍처 상세
> 참고: [컨테이너/K8s 문제](../questions/06_container_k8s.md) | [컨테이너/K8s 솔루션](../solutions/06_container_k8s.md)

### Graviton 마이그레이션

#### 아키텍처별 전환 난이도

```
쉬움 (즉시 전환 가능):
  ✅ Python, Node.js, Ruby 앱 → 런타임이 ARM 지원
  ✅ Java 앱 (JVM 기반) → JVM이 ARM 네이티브 지원
  ✅ Go 앱 → GOARCH=arm64로 크로스 컴파일
  ✅ 컨테이너 → multi-arch 이미지 빌드

보통 (테스트 필요):
  ⚠️ .NET Core → ARM 지원하나 일부 라이브러리 확인 필요
  ⚠️ PHP → 확장 모듈 호환성 확인

어려움 (재컴파일/대체 필요):
  ❌ C/C++ 네이티브 바이너리 → ARM용 재빌드
  ❌ x86 어셈블리 코드 포함 → 아키텍처별 분기 필요
  ❌ 상용 SW (x86 전용 라이선스) → 벤더 확인
```

#### Multi-Arch 컨테이너 빌드

```dockerfile
# Dockerfile (동일 파일로 양 아키텍처 빌드)
FROM --platform=$TARGETPLATFORM node:20-alpine
WORKDIR /app
COPY . .
RUN npm install --production
CMD ["node", "server.js"]
```

```bash
# Docker Buildx로 multi-arch 빌드 및 푸시
docker buildx create --use
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t myrepo/myapp:latest \
  --push .
```

```
ASG Mixed Instance Policy로 점진적 전환:

  Phase 1: x86 100%
  Phase 2: x86 80% + Graviton 20% (카나리)
  Phase 3: x86 50% + Graviton 50% (검증)
  Phase 4: Graviton 100% (완전 전환)

  롤백: 가중치 조정으로 x86 즉시 복귀 가능
```

---

## 7. 가상화 수준

> 관련 문제: [Q23 - Bare Metal vs VM vs Container vs Serverless](#가상화-격리-기술-상세)

### 가상화 격리 기술 상세

```
격리 수준 스펙트럼:

  강한 격리 ←─────────────────────────→ 약한 격리
  Bare Metal → VM → MicroVM → Kata → gVisor → Container

  빠른 시작 ←─────────────────────────→ 느린 시작
  Container → MicroVM → gVisor → Kata → VM → Bare Metal
```

#### AWS Nitro System과 Firecracker

```
AWS Nitro System:
  - 네트워킹, 스토리지, 보안을 전용 하드웨어로 오프로드
  - Hypervisor 오버헤드 최소화 → Bare Metal에 가까운 성능
  - Nitro Enclaves: 격리된 연산 환경 (기밀 컴퓨팅)

Firecracker MicroVM:
  - AWS가 오픈소스로 개발한 경량 VMM
  - Lambda와 Fargate의 기반 기술
  - 특성:
    · 부팅 시간: < 125ms
    · 메모리 오버헤드: < 5MB/VM
    · 초당 150+ MicroVM 생성 가능
  - VM 수준 격리 + 컨테이너 수준 속도/밀도
```

#### 격리 기술 비교 매트릭스

| 기술 | 격리 메커니즘 | 부팅 시간 | 메모리 오버헤드 | 호환성 | 사용처 |
|------|-------------|----------|---------------|--------|--------|
| VM (KVM/Xen) | 하드웨어 가상화 | 수십 초 | 수백 MB | 최고 | EC2, 일반 클라우드 |
| Firecracker | 경량 VM (KVM 기반) | <125ms | <5MB | 제한적 (최소 커널) | Lambda, Fargate |
| gVisor | 유저스페이스 커널 | 수 초 | 수십 MB | 중간 (시스템콜 제한) | GKE Sandbox |
| Kata Containers | VM + 컨테이너 결합 | 수 초 | 수십 MB | 높음 (표준 OCI) | 보안 중요 컨테이너 |
| runc (기본) | namespace + cgroup | 수백 ms | ~1MB | 최고 | 일반 Docker/K8s |

> 참고: [컨테이너와 오케스트레이션](../system_design/11_container_orchestration.md) - VM vs 컨테이너 격리 비교
> 참고: [오토스케일링과 서버리스](../system_design/09_autoscaling_serverless.md) - Lambda 실행 환경(Firecracker) 상세

---

## 부록: 개념 간 연결 맵

```
EC2 인스턴스 (Q14, Q16, Q24)
  ├─ 비용 최적화 (Q15) ← RI, Spot, Savings Plan
  ├─ 오토스케일링 (Q17) ← ASG, 스케일링 정책
  │   └─ → system_design/09_autoscaling_serverless.md
  ├─ EBS 스토리지 (Q18) ← 볼륨 유형, IOPS
  └─ Placement Group (Q24) ← Cluster/Spread/Partition

서버리스 (Q19, Q22)
  ├─ Lambda Cold Start (Q19) ← Provisioned Concurrency, SnapStart
  ├─ 서버리스 아키텍처 (Q22) ← CloudFront+S3, API GW+Lambda
  └─ → system_design/09_autoscaling_serverless.md

컨테이너 (Q20, Q21)
  ├─ ECS vs EKS vs Fargate (Q20) ← 서비스 비교
  ├─ Graviton 마이그레이션 (Q21) ← ARM, multi-arch
  ├─ → system_design/11_container_orchestration.md
  ├─ → questions/06_container_k8s.md
  └─ → solutions/06_container_k8s.md

가상화 수준 (Q23)
  ├─ Bare Metal / VM / Container / Serverless 비교
  ├─ Firecracker, gVisor, Kata Containers
  └─ → system_design/11_container_orchestration.md
```
