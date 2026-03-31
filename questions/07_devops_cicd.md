# 07. DevOps·CI/CD - 문제

> DevOps 문화, CI/CD 파이프라인, IaC, 배포 전략 등 핵심 개념을 점검하는 Q76~Q85 문제입니다.
> 각 문제의 답안을 토글로 확인할 수 있습니다.

---

## Q76. CI/CD의 개념과 각 단계를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### CI (Continuous Integration)

개발자들이 코드를 **자주 병합**(하루 수회)하고, 병합 시마다 **자동 빌드와 테스트**를 수행하여 통합 문제를 조기에 발견하는 프랙티스이다.

### CD (Continuous Delivery)

CI를 통과한 코드가 **항상 배포 가능한 상태**를 유지하도록 하는 것이다. 프로덕션 배포는 수동 승인 후 진행한다.

### CD (Continuous Deployment)

Delivery에서 한 단계 더 나아가, 모든 테스트를 통과하면 **자동으로 프로덕션에 배포**되는 것이다.

### 파이프라인 단계

```
Push → 빌드 → 단위 테스트 → 통합 테스트 → 보안 스캔 → 스테이징 배포 → E2E 테스트 → 프로덕션 배포
```

| 단계 | 목적 | 도구 예시 |
|------|------|----------|
| **빌드** | 코드 컴파일, 이미지 생성 | Docker Build, Maven, Gradle |
| **단위 테스트** | 개별 함수/모듈 검증 | JUnit, pytest, Jest |
| **통합 테스트** | 모듈 간 상호작용 검증 | Testcontainers, WireMock |
| **보안 스캔** | 취약점, 시크릿 탐지 | Trivy, SonarQube, Snyk |
| **스테이징** | 프로덕션 유사 환경 검증 | Kubernetes Namespace |
| **E2E 테스트** | 사용자 시나리오 전체 검증 | Cypress, Playwright |
| **프로덕션** | 실제 서비스 배포 | ArgoCD, Spinnaker |

**관련 풀이:** [07_devops_cicd 솔루션 - CI/CD 파이프라인](../solutions/07_devops_cicd.md#1-cicd-파이프라인)
| [시스템설계 - CI/CD DevOps](../system_design/13_cicd_devops.md)

</details>

---

## Q77. Git 브랜칭 전략(Git Flow, GitHub Flow, Trunk-Based)을 비교하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### 브랜칭 전략 비교

| 구분 | Git Flow | GitHub Flow | Trunk-Based |
|------|----------|-------------|-------------|
| **브랜치 수** | main, develop, feature, release, hotfix | main + feature | main + short-lived feature |
| **복잡도** | 높음 (엄격한 규칙) | 낮음 (PR 기반 간단) | 낮음 |
| **배포 주기** | 릴리즈 단위 | PR 머지 시 | 지속적 (하루 수회) |
| **코드 리뷰** | 릴리즈 브랜치에서 | PR 필수 | PR + Feature Flag |
| **적합한 팀** | 릴리즈 주기가 긴 프로젝트 | 중소규모 SaaS | 대규모 팀, 빠른 배포 |

### 각 전략의 핵심

- **Git Flow**: `develop` → `release` → `main` 의 엄격한 흐름. 버전 관리가 명확하지만 복잡하다.
- **GitHub Flow**: `main`에서 feature 브랜치를 따고 PR로 머지. 단순하고 실용적이다.
- **Trunk-Based**: `main`에 직접 커밋하거나 매우 짧은 브랜치 사용. **Feature Flag**로 미완성 기능을 숨긴다.

**관련 풀이:** [07_devops_cicd 솔루션 - 브랜칭 전략](../solutions/07_devops_cicd.md#2-브랜칭-전략)

</details>

---

## Q78. Infrastructure as Code(IaC)의 개념과 Terraform의 핵심 워크플로우를 설명하시오. `초급`

<details>
<summary><b>답안 보기</b></summary>

### IaC란?

인프라를 **코드로 정의**하고, 버전 관리, 코드 리뷰, 자동화된 테스트를 적용하여 인프라를 관리하는 방법론이다.

### Terraform 핵심 워크플로우

```
Write → Init → Plan → Apply → State
```

| 단계 | 설명 |
|------|------|
| **Write** | `.tf` 파일로 인프라를 선언적으로 정의 |
| **Init** | Provider 플러그인 다운로드, Backend 초기화 |
| **Plan** | 현재 상태와 코드를 비교하여 변경 사항 미리보기 |
| **Apply** | Plan 결과를 실제 인프라에 적용 |
| **State** | 실제 인프라와 코드 간의 매핑 정보를 저장 |

### State 관리

- **원격 Backend**: S3 + DynamoDB Lock으로 팀 협업 시 동시 수정 방지
- **State 잠금**: DynamoDB를 이용한 Lock 메커니즘
- **모듈화**: 재사용 가능한 모듈로 VPC, EKS 등을 패키지화

```hcl
terraform {
  backend "s3" {
    bucket         = "my-tf-state"
    key            = "prod/terraform.tfstate"
    region         = "ap-northeast-2"
    dynamodb_table = "tf-lock"
    encrypt        = true
  }
}
```

**관련 풀이:** [07_devops_cicd 솔루션 - IaC/Terraform](../solutions/07_devops_cicd.md#3-iacterraform)
| [시스템설계 - CI/CD DevOps](../system_design/13_cicd_devops.md)

</details>

---

## Q79. GitOps의 원칙과 ArgoCD를 활용한 배포 파이프라인을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### GitOps 4대 원칙

| 원칙 | 설명 |
|------|------|
| **선언적 (Declarative)** | 시스템 상태를 선언적으로 기술 |
| **Git = SSOT** | Git 저장소가 Single Source of Truth |
| **PR로 변경** | 모든 변경은 PR을 통해 승인 후 반영 |
| **자동 동기화** | Git 상태와 클러스터 상태를 자동으로 일치시킴 |

### ArgoCD 핵심 기능

- **Self-Healing**: 수동 변경(kubectl edit 등)을 감지하고 Git 상태로 자동 복원
- **App of Apps 패턴**: 하나의 ArgoCD Application이 다른 Application들을 관리

```yaml
# App of Apps 예시
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: app-of-apps
spec:
  source:
    repoURL: https://github.com/org/gitops-repo
    path: apps/
  destination:
    server: https://kubernetes.default.svc
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
```

### 배포 파이프라인

```
코드 Push → CI(빌드/테스트/이미지) → GitOps Repo 업데이트(PR) → ArgoCD 감지 → 클러스터 동기화
```

**관련 풀이:** [07_devops_cicd 솔루션 - GitOps](../solutions/07_devops_cicd.md#4-gitops)
| [시스템설계 - CI/CD DevOps](../system_design/13_cicd_devops.md)

</details>

---

## Q80. Blue/Green, Canary, Rolling 배포 전략을 비교하고, 선택 기준을 서술하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### 배포 전략 비교

| 구분 | Rolling | Blue/Green | Canary |
|------|---------|------------|--------|
| **방식** | 인스턴스를 점진적으로 교체 | 새 환경을 구성 후 트래픽 전환 | 소수 트래픽으로 먼저 검증 |
| **롤백 속도** | 느림 (재배포 필요) | **즉시** (트래픽 스위치) | 빠름 (트래픽 비율 조정) |
| **리소스 비용** | 기존 인프라 활용 | **2배 비용** (두 환경 유지) | 소폭 추가 |
| **다운타임** | 없음 (점진적) | 없음 | 없음 |
| **검증 수준** | 낮음 | 중간 | **높음** (점진적 검증) |
| **복잡도** | 낮음 | 중간 | 높음 |

### 선택 기준

- **Rolling**: 리소스 제약이 있고, 빠른 롤백이 덜 중요한 경우
- **Blue/Green**: 즉시 롤백이 필수이고, 비용 여유가 있는 경우 (DB 마이그레이션 주의)
- **Canary**: 대규모 사용자 대상 서비스에서 점진적 검증이 필요한 경우

### Canary 배포 흐름 예시

```
5% 트래픽 → 메트릭 관찰(15분) → 25% → 관찰(30분) → 50% → 관찰(1시간) → 100%
         ↘ 이상 감지 시 즉시 0%로 롤백
```

**관련 풀이:** [07_devops_cicd 솔루션 - 배포 전략](../solutions/07_devops_cicd.md#5-배포-전략)
| [시스템설계 - CI/CD DevOps](../system_design/13_cicd_devops.md)

</details>

---

## Q81. Terraform State 관리의 중요성과 모범 사례를 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### State란?

Terraform이 관리하는 **실제 인프라와 코드 간의 매핑 정보**를 저장하는 파일(`terraform.tfstate`)이다. State 없이는 Terraform이 어떤 리소스를 관리하고 있는지 알 수 없다.

### 모범 사례

| 사례 | 설명 |
|------|------|
| **원격 Backend** | S3 + DynamoDB로 팀 공유 및 동시 수정 방지 |
| **암호화** | State에 민감 정보(비밀번호 등)가 포함되므로 반드시 암호화 |
| **분리** | 환경별(dev/staging/prod), 서비스별로 State 파일 분리 |
| **Lock** | DynamoDB Lock으로 동시 Apply 방지 |
| **Import** | 기존 수동 생성 리소스를 `terraform import`로 State에 반영 |
| **Drift Detection** | 수동 변경 감지를 위해 정기적으로 `terraform plan` 실행 |

### State 분리 전략

```
terraform/
├── network/        # VPC, Subnet (변경 빈도 낮음)
│   └── terraform.tfstate
├── database/       # RDS, ElastiCache
│   └── terraform.tfstate
└── application/    # ECS, ALB (변경 빈도 높음)
    └── terraform.tfstate
```

> State 간 참조는 `terraform_remote_state` data source 또는 **SSM Parameter Store**를 활용한다.

**관련 풀이:** [07_devops_cicd 솔루션 - IaC/Terraform](../solutions/07_devops_cicd.md#3-iacterraform)

</details>

---

## Q82. Chaos Engineering의 개념과 실천 방법을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### Chaos Engineering이란?

시스템에 **의도적으로 장애를 주입**하여 약점을 발견하고, 실제 장애 발생 전에 복원력(Resilience)을 검증하는 방법론이다. Netflix의 **Chaos Monkey**에서 시작되었다.

### 실천 단계

1. **정상 상태 정의** - 시스템의 정상 동작을 측정 가능한 지표로 정의
2. **가설 수립** - "서버 1대가 죽어도 서비스는 정상 동작할 것이다"
3. **실험 설계** - 장애 시나리오와 범위(Blast Radius) 결정
4. **실험 실행** - 제어된 환경에서 장애 주입
5. **결과 분석** - 가설 검증, 약점 발견, 개선

### 주요 도구

| 도구 | 특징 |
|------|------|
| **AWS FIS** | AWS 네이티브, EC2/ECS/RDS 장애 주입 |
| **Litmus Chaos** | Kubernetes 네이티브, CRD 기반 |
| **Gremlin** | SaaS, 다양한 장애 유형 지원 |
| **Chaos Monkey** | Netflix OSS, 랜덤 인스턴스 종료 |

### 장애 주입 유형

- **인프라**: 인스턴스 종료, AZ 장애, 디스크 가득참
- **네트워크**: 지연(Latency), 패킷 손실, DNS 장애
- **애플리케이션**: 의존 서비스 타임아웃, 메모리 누수

**관련 풀이:** [07_devops_cicd 솔루션 - Chaos Engineering](../solutions/07_devops_cicd.md#6-chaos-engineering)

</details>

---

## Q83. Feature Flag 시스템의 설계와 활용 방안을 설명하시오. `중급`

<details>
<summary><b>답안 보기</b></summary>

### Feature Flag란?

**코드 배포와 기능 릴리즈를 분리**하는 기법이다. 코드는 배포하되, 기능의 활성화 여부를 런타임에 플래그로 제어한다.

### 활용 방안

| 용도 | 설명 |
|------|------|
| **점진적 릴리즈** | 사용자 1% → 10% → 50% → 100% 순차 노출 |
| **A/B 테스트** | 사용자 그룹별 다른 기능 제공, 지표 비교 |
| **킬 스위치** | 장애 발생 시 특정 기능을 즉시 비활성화 |
| **Trunk-Based 개발** | 미완성 기능을 숨긴 채 main에 머지 |

### 시스템 설계

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│  관리 UI     │ ──→ │  Flag Store  │ ←── │  Application │
│ (설정/변경)  │     │ (DB/Cache)   │     │  (SDK 조회)  │
└──────────────┘     └──────────────┘     └──────────────┘
```

- **평가 로직**: 사용자 ID, 비율, 세그먼트(국가, 플랜) 기반 분기
- **캐싱**: SDK 레벨 캐시로 지연 최소화
- **감사 로그**: 누가 언제 플래그를 변경했는지 추적

### 주요 도구

LaunchDarkly, Unleash, Flagsmith, AWS AppConfig

> **주의**: 사용하지 않는 플래그는 기술 부채가 되므로 정기적으로 정리(clean-up)해야 한다.

**관련 풀이:** [07_devops_cicd 솔루션 - Feature Flag](../solutions/07_devops_cicd.md#7-feature-flag)

</details>

---

## Q84. SRE(Site Reliability Engineering)의 핵심 개념(SLI/SLO/SLA, Error Budget)을 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### SLI / SLO / SLA

| 개념 | 정의 | 예시 |
|------|------|------|
| **SLI** (Service Level Indicator) | 서비스 품질을 측정하는 **지표** | 요청 성공률, p99 지연시간 |
| **SLO** (Service Level Objective) | SLI에 대한 **목표값** | 성공률 99.95%, p99 < 200ms |
| **SLA** (Service Level Agreement) | SLO를 기반으로 한 **계약** (위반 시 보상) | 99.9% 가용성 보장, 위반 시 크레딧 |

### Error Budget

```
Error Budget = 1 - SLO
```

- SLO가 99.95%이면 Error Budget은 **0.05%** (월 약 21.9분)
- Budget이 남으면 → 새 기능 배포, 실험 가능
- Budget 소진 시 → 배포 동결, 안정성 작업에 집중

### SRE 핵심 프랙티스

| 프랙티스 | 설명 |
|----------|------|
| **Toil 제거** | 반복적 수작업을 자동화하여 제거 |
| **On-Call** | 교대 근무 체계로 장애 대응, 에스컬레이션 정책 수립 |
| **포스트모템** | 장애 후 Blameless 분석으로 재발 방지 |
| **용량 계획** | SLO 기반으로 인프라 규모를 결정 |

**관련 풀이:** [07_devops_cicd 솔루션 - SRE](../solutions/07_devops_cicd.md#8-sre)
| [시스템설계 - CI/CD DevOps](../system_design/13_cicd_devops.md)

</details>

---

## Q85. 포스트모템(Post-Mortem) 문화와 작성법을 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### Blameless 포스트모템

장애 발생 후 **개인을 비난하지 않고**(Blameless), 시스템과 프로세스의 개선점을 찾는 문화이다. 심리적 안전감이 전제되어야 진정한 원인 분석이 가능하다.

### 포스트모템 작성 구조

| 섹션 | 내용 |
|------|------|
| **요약** | 무엇이, 언제, 얼마나 영향을 미쳤는지 |
| **타임라인** | 분 단위로 사건 경과를 기록 |
| **근본 원인 (5 Whys)** | "왜?"를 5번 반복하여 근본 원인 도출 |
| **영향 범위** | 영향받은 사용자 수, 매출 손실 등 |
| **대응 과정** | 감지 → 대응 → 복구 과정과 소요 시간 |
| **액션 아이템** | 구체적 개선 과제 (담당자, 기한 명시) |
| **교훈** | 잘한 점, 부족한 점, 행운이었던 점 |

### 5 Whys 예시

```
서비스 장애 발생
  ← Why? DB 커넥션 풀 고갈
    ← Why? 슬로우 쿼리가 커넥션을 점유
      ← Why? 인덱스 없는 테이블 풀스캔
        ← Why? 스키마 리뷰 프로세스 부재
          ← Why? DB 변경 사항이 코드 리뷰에 포함되지 않음
```

### 액션 아이템 원칙

- **구체적**: "모니터링 강화" (X) → "DB 커넥션 풀 사용률 80% 알림 추가" (O)
- **담당자 지정**: 각 아이템에 오너 할당
- **기한 설정**: P0(1주 내), P1(1개월 내), P2(분기 내)
- **추적**: 다음 포스트모템에서 이전 액션 아이템 이행 여부 확인

**관련 풀이:** [07_devops_cicd 솔루션 - SRE](../solutions/07_devops_cicd.md#8-sre)

</details>
