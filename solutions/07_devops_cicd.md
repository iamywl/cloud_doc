# 07. DevOps·CI/CD - 솔루션

> Q76~Q85 문제에 대한 개념 정리와 심화 풀이입니다.
> 관련 문제: [07_devops_cicd 문제](../questions/07_devops_cicd.md)
> 관련 시스템설계: [13_cicd_devops](../system_design/13_cicd_devops.md)

---

## 목차

1. [CI/CD 파이프라인](#1-cicd-파이프라인) — Q76
2. [브랜칭 전략](#2-브랜칭-전략) — Q77
3. [IaC/Terraform](#3-iacterraform) — Q78, Q81
4. [GitOps](#4-gitops) — Q79
5. [배포 전략](#5-배포-전략) — Q80
6. [Chaos Engineering](#6-chaos-engineering) — Q82
7. [Feature Flag](#7-feature-flag) — Q83
8. [SRE](#8-sre) — Q84, Q85

---

## 1. CI/CD 파이프라인

> 관련 문제: [Q76](../questions/07_devops_cicd.md#q76-cicd의-개념과-각-단계를-설명하시오-초급)
> 관련 설계: [시스템설계 - CI/CD DevOps](../system_design/13_cicd_devops.md)

### 핵심 개념

CI/CD는 소프트웨어를 **빠르고 안전하게** 사용자에게 전달하기 위한 자동화 프랙티스이다.

```
           CI                          CD (Delivery)            CD (Deployment)
┌─────────────────────────┐  ┌─────────────────────────┐  ┌──────────────────┐
│ Push → Build → Test     │→ │ Stage → QA → 승인 대기   │→ │ 자동 프로덕션 배포 │
└─────────────────────────┘  └─────────────────────────┘  └──────────────────┘
```

### 파이프라인 상세 단계

| 단계 | Gate 조건 | 실패 시 동작 |
|------|----------|-------------|
| **코드 푸시** | Lint, Commit 규칙 | PR 머지 차단 |
| **빌드** | 컴파일 성공, 이미지 빌드 | 파이프라인 중단 |
| **단위 테스트** | 커버리지 80% 이상 | 파이프라인 중단 |
| **통합 테스트** | API 계약 검증 | 파이프라인 중단 |
| **보안 스캔** | Critical 취약점 0건 | 파이프라인 중단 또는 알림 |
| **스테이징 배포** | 헬스체크 통과 | 롤백 |
| **E2E 테스트** | 핵심 시나리오 통과 | 스테이징 롤백 |
| **프로덕션 배포** | 승인 + 카나리 검증 | 자동 롤백 |

### CI/CD 도구 비교

| 도구 | 특징 |
|------|------|
| **GitHub Actions** | GitHub 네이티브, YAML 워크플로우, 마켓플레이스 |
| **GitLab CI** | GitLab 통합, Auto DevOps |
| **Jenkins** | 확장성, 플러그인 생태계, 자체 호스팅 |
| **ArgoCD** | Kubernetes GitOps, 선언적 CD |

---

## 2. 브랜칭 전략

> 관련 문제: [Q77](../questions/07_devops_cicd.md#q77-git-브랜칭-전략git-flow-github-flow-trunk-based을-비교하시오-초급)

### Git Flow

```
main ─────●─────────────────────●───── (릴리즈만)
           \                   /
develop ────●───●───●───●───●── (통합 브랜치)
              \   /       \   /
feature/A ─────●           │
                    feature/B ───●
```

- **장점**: 릴리즈/핫픽스가 명확히 분리됨
- **단점**: 브랜치가 많아 복잡, 머지 충돌 빈번
- **적합**: 릴리즈 주기가 긴 프로젝트 (모바일 앱, 패키지 소프트웨어)

### GitHub Flow

```
main ─────●─────●─────●───── (항상 배포 가능)
           \   /       \   /
feature ────●    fix ───●
         (PR+Review)  (PR+Review)
```

- **장점**: 단순, PR 기반 코드 리뷰가 자연스러움
- **단점**: 복잡한 릴리즈 관리에는 부적합
- **적합**: SaaS, 웹 서비스

### Trunk-Based Development

```
main ─────●──●──●──●──●──●── (직접 커밋 또는 매우 짧은 브랜치)
           │  │           │
           └──┘           └── Feature Flag로 미완성 기능 제어
```

- **장점**: 빠른 통합, CI/CD와 최적 궁합
- **단점**: Feature Flag 관리 필요, 높은 테스트 성숙도 요구
- **적합**: 대규모 팀, 하루 수회 배포 → [Feature Flag](#7-feature-flag) 참조

---

## 3. IaC/Terraform

> 관련 문제: [Q78](../questions/07_devops_cicd.md#q78-infrastructure-as-codeiac의-개념과-terraform의-핵심-워크플로우를-설명하시오-초급), [Q81](../questions/07_devops_cicd.md#q81-terraform-state-관리의-중요성과-모범-사례를-설명하시오-중급)
> 관련 설계: [시스템설계 - CI/CD DevOps](../system_design/13_cicd_devops.md)

### IaC의 이점

| 이점 | 설명 |
|------|------|
| **버전 관리** | 인프라 변경 이력을 Git으로 추적 |
| **재현성** | 동일한 코드로 동일한 환경을 반복 생성 |
| **코드 리뷰** | 인프라 변경에 PR 리뷰 프로세스 적용 |
| **자동화** | CI/CD 파이프라인에서 자동 적용 → [CI/CD 파이프라인](#1-cicd-파이프라인) 참조 |

### Terraform 워크플로우 상세

```
         ┌───────┐    ┌──────┐    ┌──────┐    ┌───────┐
         │ Write │ →  │ Init │ →  │ Plan │ →  │ Apply │
         └───────┘    └──────┘    └──────┘    └───────┘
              │                        │            │
              ▼                        ▼            ▼
         .tf 파일               변경 사항 미리보기   실제 반영
                                                    │
                                                    ▼
                                              ┌───────────┐
                                              │   State   │
                                              │ (tfstate) │
                                              └───────────┘
```

### State 관리 모범 사례

1. **원격 Backend**: S3 + DynamoDB Lock
2. **암호화**: `encrypt = true` + KMS
3. **환경 분리**: dev / staging / prod 별도 State
4. **서비스 분리**: network / database / application 별도 State
5. **Lock**: DynamoDB로 동시 Apply 방지
6. **Import**: `terraform import`로 기존 리소스 관리
7. **Drift Detection**: 정기 `terraform plan`으로 수동 변경 감지

### IaC 도구 비교

| 도구 | 언어 | 특징 |
|------|------|------|
| **Terraform** | HCL | 멀티 클라우드, 선언적 |
| **Pulumi** | TypeScript/Python 등 | 범용 언어 사용 가능 |
| **CloudFormation** | JSON/YAML | AWS 네이티브 |
| **CDK** | TypeScript/Python 등 | CloudFormation 생성기 |

---

## 4. GitOps

> 관련 문제: [Q79](../questions/07_devops_cicd.md#q79-gitops의-원칙과-argocd를-활용한-배포-파이프라인을-설명하시오-중급)
> 관련 설계: [시스템설계 - CI/CD DevOps](../system_design/13_cicd_devops.md)

### GitOps vs 전통적 CI/CD

| 구분 | 전통적 CI/CD | GitOps |
|------|-------------|--------|
| **배포 방식** | Push (CI가 kubectl apply) | Pull (ArgoCD가 Git 감시) |
| **진실의 원천** | CI 서버 | Git 저장소 |
| **권한** | CI에 클러스터 접근 권한 필요 | ArgoCD만 클러스터 내부에서 동작 |
| **감사** | CI 로그 | Git 커밋 히스토리 |

### ArgoCD 아키텍처

```
┌─────────────┐          ┌──────────────┐
│  Git Repo   │ ←──감시── │   ArgoCD     │
│ (Manifests) │          │ (Controller) │
└─────────────┘          └──────┬───────┘
       ↑                        │
       │ PR                     ▼ Sync
┌──────┴──────┐          ┌──────────────┐
│  CI Server  │          │  Kubernetes  │
│ (이미지 빌드)│          │  Cluster     │
└─────────────┘          └──────────────┘
```

### App of Apps 패턴

하나의 "루트" Application이 `apps/` 디렉토리 내의 다른 Application 매니페스트를 관리한다. 새 서비스를 추가하려면 `apps/` 디렉토리에 YAML 파일을 추가하면 된다.

### Self-Healing

- 누군가 `kubectl edit`으로 수동 변경하면, ArgoCD가 Git 상태와 불일치를 감지
- `syncPolicy.automated.selfHeal: true` 설정 시 자동으로 Git 상태로 복원

---

## 5. 배포 전략

> 관련 문제: [Q80](../questions/07_devops_cicd.md#q80-bluegreen-canary-rolling-배포-전략을-비교하고-선택-기준을-서술하시오-중급)
> 관련 설계: [시스템설계 - CI/CD DevOps](../system_design/13_cicd_devops.md)

### Rolling 배포

```
[v1][v1][v1][v1]  →  [v2][v1][v1][v1]  →  [v2][v2][v1][v1]  →  [v2][v2][v2][v2]
```

- 한 번에 일부 인스턴스만 교체 (`maxSurge`, `maxUnavailable` 설정)
- Kubernetes의 기본 배포 전략

### Blue/Green 배포

```
[Blue - v1] ← 트래픽       [Blue - v1]
[Green - v2] (대기)    →   [Green - v2] ← 트래픽 전환
```

- 두 환경을 완전히 준비한 후 로드밸런서/DNS로 트래픽 전환
- 롤백 = 트래픽을 다시 Blue로 전환 (즉시)

### Canary 배포

```
[v1 - 95%] ──→ [v1 - 75%] ──→ [v1 - 50%] ──→ [v2 - 100%]
[v2 -  5%]     [v2 - 25%]     [v2 - 50%]
```

- Istio, Flagger, Argo Rollouts 등으로 트래픽 비율 제어
- 메트릭 기반 자동 프로모션/롤백 가능 → [SRE SLI/SLO](#8-sre)와 연계

### 선택 기준 매트릭스

| 기준 | Rolling | Blue/Green | Canary |
|------|---------|------------|--------|
| 즉시 롤백 필요 | X | **O** | O |
| 비용 제약 | **O** | X | O |
| 점진적 검증 필요 | X | X | **O** |
| DB 스키마 변경 | 주의 | 주의 | 주의 |
| 구현 복잡도 | 낮음 | 중간 | 높음 |

---

## 6. Chaos Engineering

> 관련 문제: [Q82](../questions/07_devops_cicd.md#q82-chaos-engineering의-개념과-실천-방법을-설명하시오-중급)

### Chaos Engineering 원칙

1. **정상 상태에 대한 가설 수립** — 정상 지표(SLI)를 먼저 정의 → [SRE](#8-sre) 참조
2. **실제 환경 이벤트 반영** — 실제로 발생할 수 있는 장애를 시뮬레이션
3. **프로덕션에서 실험** — 가능하면 프로덕션에서, Blast Radius를 제한하여
4. **자동화** — 지속적으로 실험을 반복

### 도구별 장애 주입 방식

| 도구 | 대상 | 장애 유형 |
|------|------|----------|
| **AWS FIS** | EC2, ECS, RDS, 네트워크 | 인스턴스 중지, CPU 부하, 네트워크 단절 |
| **Litmus Chaos** | Kubernetes Pod/Node | Pod Kill, Network Loss, Disk Fill |
| **Gremlin** | 멀티 플랫폼 | CPU/메모리/디스크/네트워크/프로세스 |

### 실천 로드맵

```
1단계: Game Day (수동, 사전 공지)
  ↓
2단계: 자동화된 실험 (CI/CD에 통합)
  ↓
3단계: 프로덕션 지속적 실험 (Chaos as a Service)
```

> Chaos Engineering 결과 발견된 약점은 [포스트모템](#8-sre) 형태로 기록하고 개선한다.

---

## 7. Feature Flag

> 관련 문제: [Q83](../questions/07_devops_cicd.md#q83-feature-flag-시스템의-설계와-활용-방안을-설명하시오-중급)

### 코드 배포 vs 기능 릴리즈

```
기존: 코드 배포 = 기능 릴리즈 (동시에 발생)
Feature Flag: 코드 배포 ≠ 기능 릴리즈 (분리)
```

이 분리를 통해 [Trunk-Based Development](#2-브랜칭-전략)과 [Canary 배포](#5-배포-전략)를 더 효과적으로 수행할 수 있다.

### Flag 유형

| 유형 | 수명 | 용도 |
|------|------|------|
| **릴리즈 플래그** | 단기 | 점진적 롤아웃 후 제거 |
| **실험 플래그** | 중기 | A/B 테스트 후 제거 |
| **운영 플래그** | 장기 | 킬 스위치, 유지보수 모드 |
| **권한 플래그** | 영구 | 프리미엄 기능 접근 제어 |

### 설계 고려사항

| 항목 | 설명 |
|------|------|
| **평가 성능** | SDK 레벨 캐싱, 로컬 평가 (네트워크 호출 최소화) |
| **일관성** | 동일 사용자에게 동일 결과 (해시 기반 버켓팅) |
| **감사** | 플래그 변경 이력 추적, 알림 |
| **정리** | 사용하지 않는 플래그 정기 제거 (기술 부채 방지) |

### 도구

- **LaunchDarkly**: SaaS, 엔터프라이즈 기능 풍부
- **Unleash**: 오픈소스, 셀프호스팅
- **Flagsmith**: 오픈소스/SaaS
- **AWS AppConfig**: AWS 네이티브, Feature Flag + 설정 관리

---

## 8. SRE

> 관련 문제: [Q84](../questions/07_devops_cicd.md#q84-sresite-reliability-engineering의-핵심-개념slislosla-error-budget을-설명하시오-고급), [Q85](../questions/07_devops_cicd.md#q85-포스트모템post-mortem-문화와-작성법을-설명하시오-고급)
> 관련 설계: [시스템설계 - CI/CD DevOps](../system_design/13_cicd_devops.md)

### SLI → SLO → SLA 계층 구조

```
SLA (고객 계약)    "99.9% 가용성 보장, 위반 시 크레딧 제공"
  ↑ 기반
SLO (내부 목표)    "99.95% 가용성 목표" (SLA보다 엄격하게 설정)
  ↑ 기반
SLI (측정 지표)    "성공 요청 수 / 전체 요청 수"
```

### 주요 SLI 유형

| SLI | 측정 방법 | 일반적 SLO |
|-----|----------|-----------|
| **가용성** | 성공 응답 / 전체 요청 | 99.9% ~ 99.99% |
| **지연시간** | p50, p99 응답 시간 | p99 < 200ms |
| **처리량** | 초당 처리 요청 수 | > 10,000 RPS |
| **에러율** | 5xx 응답 / 전체 응답 | < 0.1% |

### Error Budget 운영

```
월간 총 시간: 43,200분 (30일)
SLO 99.95% → Error Budget = 0.05% = 21.6분

사용 현황:
├── 배포 장애 (5분)
├── 네트워크 이슈 (3분)
└── 남은 Budget: 13.6분

Budget 잔여 → 새 기능 배포 가능
Budget 소진 → 배포 동결, 안정성 개선에 집중
```

### Error Budget 정책

- **Budget 충분** → 공격적 기능 개발, 실험적 배포 허용
- **Budget 50% 소진** → 배포 빈도 축소, 안정성 작업 병행
- **Budget 소진** → 배포 동결(Feature Freeze), 안정화 Sprint
- → [배포 전략](#5-배포-전략)과 [Chaos Engineering](#6-chaos-engineering)으로 Budget 관리

### Toil 제거

Toil은 수작업이며, 자동화 가능하고, 반복적이고, 서비스 성장에 비례해 증가하는 작업이다.

- SRE 팀은 업무 시간의 **50% 이하**를 Toil에 사용해야 한다 (Google SRE 원칙)
- 나머지는 엔지니어링(자동화, 도구 개발)에 투자

### 포스트모템 (Blameless Post-Mortem)

#### 원칙

- **비난 금지(Blameless)**: 개인이 아닌 시스템/프로세스에 집중
- **투명성**: 전사 공유하여 동일 장애 재발 방지
- **후속 조치**: 액션 아이템을 반드시 추적 완료

#### 작성 템플릿

```markdown
## 포스트모템: [장애 제목]

### 요약
- 일시: YYYY-MM-DD HH:MM ~ HH:MM (KST)
- 영향: 사용자 N명, 에러율 X%, 매출 손실 Y원
- 심각도: SEV-1

### 타임라인
| 시각 | 이벤트 |
|------|--------|
| 14:00 | 배포 시작 |
| 14:05 | 에러율 증가 알림 |
| 14:10 | 롤백 결정 |
| 14:15 | 서비스 정상 복구 |

### 근본 원인 (5 Whys)
1. Why: ...
2. Why: ...
3. Why: ...
4. Why: ...
5. Why: (근본 원인)

### 액션 아이템
| 우선순위 | 항목 | 담당자 | 기한 |
|----------|------|--------|------|
| P0 | ... | @name | 1주 내 |
| P1 | ... | @name | 1개월 내 |

### 교훈
- 잘한 점: ...
- 부족한 점: ...
- 행운이었던 점: ...
```

#### On-Call 체계

```
1차 대응 (5분 이내) → 에스컬레이션 (15분 이내) → 인시던트 커맨더 지정
     ↓                       ↓                        ↓
  자동 알림              팀 리드 호출              전사 커뮤니케이션
```

---

## 참고 링크

- [07_devops_cicd 문제](../questions/07_devops_cicd.md)
- [시스템설계 - CI/CD DevOps](../system_design/13_cicd_devops.md)
