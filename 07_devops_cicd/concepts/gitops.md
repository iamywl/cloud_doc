# GitOps

## 등장 배경

CI/CD 파이프라인이 보편화되면서 배포 자동화는 이루어졌지만, 새로운 문제들이 등장했다:

1. **CI 서버에 과도한 권한 집중**: 전통적 Push 모델에서는 Jenkins나 GitHub Actions 같은 CI 서버가 `kubectl apply`를 실행하기 위해 Kubernetes 클러스터의 admin 자격증명을 보유해야 했다. CI 서버가 해킹되면 모든 클러스터에 대한 통제권을 잃는다.
2. **실제 상태와 선언 상태의 불일치**: 누군가 `kubectl edit`으로 프로덕션 Deployment의 replica 수를 직접 변경하면, Git에는 기록이 남지 않고, 다음 배포 때까지 아무도 모른다.
3. **감사 추적의 어려움**: 배포 이력이 CI 서버 로그에 분산되어 있어 "2주 전에 누가 어떤 변경을 프로덕션에 배포했는가?"를 추적하기 어렵다.

2017년 Weaveworks가 "GitOps"라는 용어를 만들고, **Git 저장소를 단일 진실 원천(Single Source of Truth)으로 사용하여 인프라와 애플리케이션의 선언적 상태를 관리하는 운영 모델**을 제안했다. 이후 CNCF OpenGitOps 프로젝트가 원칙을 표준화했다.

## GitOps 원칙 — 왜 이런 원칙이 필요한가 (Why)

| 원칙 | 설명 | 해결하는 문제 |
|------|------|---------------|
| **선언적 (Declarative)** | 시스템의 원하는 상태(Desired State)를 코드로 기술 | "어떤 명령을 실행했는지" 대신 "어떤 상태여야 하는지"를 기록하여 재현 가능 |
| **버전 관리 (Versioned)** | 모든 변경은 Git에 기록, 감사 추적 가능 | 변경 이력이 CI 로그에 흩어지는 문제 해결 |
| **자동 적용 (Automated)** | 승인된 변경은 자동으로 시스템에 반영 | 수동 kubectl apply에 의한 실수 방지 |
| **자동 복원 (Self-Healing)** | 실제 상태가 Git과 다르면 자동으로 복원 | 수동 변경에 의한 드리프트 방지 |

**Desired State**란 Kubernetes 매니페스트(Deployment, Service, ConfigMap 등의 YAML 파일)로 기술된 "시스템이 이 상태여야 한다"는 선언이다.

## Push vs Pull 배포 모델 (How)

### Push 모델의 보안 문제 — Trust Domain 개념

**Trust Domain(신뢰 도메인)**이란 동일한 보안 경계 내에서 서로 신뢰할 수 있는 시스템들의 집합이다.

```
Push 모델 (전통적 CI/CD):
  [CI Server] --kubectl apply--> [Kubernetes Cluster]

  보안 문제:
  - CI 서버는 "외부 시스템"이다 (클러스터의 Trust Domain 바깥에 위치)
  - CI 서버에 클러스터 admin 자격증명(kubeconfig)을 저장해야 한다
  - CI 서버가 침해되면 공격자가 클러스터에 임의의 워크로드를 배포할 수 있다
  - 네트워크 경로: 외부(CI) → 내부(클러스터)로 인바운드 접근이 필요하다
```

```
Pull 모델 (GitOps):
  [Git Repo] <--감시-- [ArgoCD/Flux] --동기화--> [Kubernetes Cluster]

  보안 강화:
  - ArgoCD는 클러스터 내부에서 실행된다 (클러스터의 Trust Domain 내부)
  - 클러스터 자격증명이 외부로 나가지 않는다
  - ArgoCD는 Git 저장소를 "읽기만" 한다 (Git read-only 권한이면 충분)
  - 네트워크 경로: 내부(ArgoCD) → 외부(Git)로 아웃바운드만 필요하다
  - CI 서버가 침해되어도 클러스터에 직접 접근할 수 없다
```

핵심 차이: Push 모델은 클러스터 자격증명을 외부에 노출해야 하지만, Pull 모델은 클러스터 내부 에이전트가 외부 Git을 읽기만 하므로 **자격증명의 노출 범위(attack surface)가 크게 줄어든다**.

## ArgoCD 아키텍처

```
┌─────────────┐         ┌──────────────────┐
│  Git Repo   │←──감시──│  ArgoCD Server   │
│ (매니페스트) │         │  ┌────────────┐  │
└─────────────┘         │  │ Controller │  │──→ K8s Cluster
      ↑                 │  │ Repo Server│  │    (자동 동기화)
      │ PR              │  │ API Server │  │
┌─────┴───────┐         │  └────────────┘  │
│  CI Server  │         └──────────────────┘
│ (이미지 빌드)│               │
└─────────────┘         ┌──────┴──────┐
                        │  ArgoCD UI  │
                        │ (시각화/관리)│
                        └─────────────┘
```

**ArgoCD**는 Kubernetes 클러스터 내에서 실행되는 GitOps 도구로, Git 저장소의 매니페스트와 클러스터의 실제 상태를 지속적으로 비교하여 자동으로 동기화한다. Argo 프로젝트의 일부로, CNCF graduated 프로젝트이다.

### ArgoCD 핵심 기능

| 기능 | 설명 |
|------|------|
| **Self-Healing** | 수동 변경(kubectl edit) 감지 후 Git 상태로 복원 |
| **App of Apps** | 하나의 Application이 다른 Application들을 관리 (계층적 배포) |
| **멀티 클러스터** | 여러 클러스터를 단일 ArgoCD로 관리 |
| **RBAC** | 프로젝트/팀 단위 접근 제어 |
| **Sync Wave** | 배포 순서 제어 (DB → Backend → Frontend) |
| **Hook** | PreSync, PostSync 작업 (DB 마이그레이션 등) |

### Self-Healing의 동작 원리 — Kubernetes Controller Watch 메커니즘

Self-Healing이 가능한 이유는 Kubernetes의 **Controller 패턴**과 **Watch API** 때문이다.

동작 순서:
1. ArgoCD의 Application Controller는 Kubernetes API Server에 **Watch 요청**을 보낸다. Watch는 특정 리소스(Deployment, Service 등)의 변경 이벤트를 실시간 스트리밍으로 수신하는 Kubernetes API 기능이다.
2. 누군가 `kubectl edit deployment api-server`로 replica를 3→5로 변경하면, API Server가 이 변경 이벤트를 ArgoCD Controller에 즉시 전달한다.
3. ArgoCD Controller는 이 변경을 감지하고 Git 저장소의 매니페스트(replica: 3)와 비교한다.
4. 차이가 발견되면 Git의 상태(replica: 3)를 다시 클러스터에 적용하여 수동 변경을 되돌린다.

이 과정은 폴링(주기적 확인)이 아니라 이벤트 기반이므로 변경 감지가 수 초 이내에 이루어진다. 기본 설정에서 ArgoCD는 Git 저장소를 3분 간격으로 폴링하지만, 클러스터 내부 변경은 Watch를 통해 즉시 감지한다.

## Flux 아키텍처

**FluxCD**는 ArgoCD와 함께 대표적인 GitOps 도구로, CNCF graduated 프로젝트이다. ArgoCD가 중앙 집중형이라면 Flux는 분산형 구조이다.

```
FluxCD 구성요소:
  - Source Controller: Git/Helm/OCI 리포지토리 감시
  - Kustomize Controller: Kustomize 매니페스트 적용
  - Helm Controller: Helm 차트 릴리즈 관리
  - Notification Controller: 알림 전송
```

| 비교 | ArgoCD | Flux |
|------|--------|------|
| UI | 풍부한 웹 UI | CLI 중심 (Weave GitOps UI) |
| 멀티테넌시 | Project 기반 | Namespace 기반 |
| 설치 방식 | 중앙 집중형 | 분산형 (네임스페이스별) |
| Helm 지원 | Application CRD | HelmRelease CRD |

## GitOps 저장소 구조

```
gitops-repo/
├── apps/                    # 애플리케이션 매니페스트
│   ├── api-server/
│   │   ├── base/            # 공통 설정 (Kustomize base)
│   │   │   ├── deployment.yaml
│   │   │   ├── service.yaml
│   │   │   └── kustomization.yaml
│   │   └── overlays/        # 환경별 오버레이 (base를 상속받아 환경별 차이만 정의)
│   │       ├── dev/
│   │       ├── staging/
│   │       └── prod/
│   └── web-frontend/
├── infra/                   # 인프라 구성요소 (클러스터 공통)
│   ├── cert-manager/
│   ├── ingress-nginx/
│   └── monitoring/
└── clusters/                # 클러스터별 설정 (어떤 앱을 어떤 클러스터에 배포할지)
    ├── dev-cluster/
    └── prod-cluster/
```

**Kustomize**란 Kubernetes 매니페스트를 환경별로 커스터마이징하는 도구이다. base에 공통 설정을 두고, overlay에서 환경별 차이(replica 수, 리소스 제한 등)만 덮어쓴다.

## 선언적 배포와 자동 동기화

```yaml
# ArgoCD Application 예시
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: api-server
spec:
  source:
    repoURL: https://github.com/org/gitops-repo
    path: apps/api-server/overlays/prod
    targetRevision: main
  destination:
    server: https://kubernetes.default.svc
    namespace: production
  syncPolicy:
    automated:
      prune: true        # Git에서 삭제된 리소스 자동 제거
      selfHeal: true     # 수동 변경 자동 복원
    syncOptions:
      - CreateNamespace=true
```

## 이미지 업데이트 자동화

```
CI에서 새 이미지 빌드 후 GitOps Repo의 매니페스트를 자동 업데이트:

방법 1: CI가 직접 Git 커밋 (Image Updater 불필요)
  - CI 파이프라인에서 kustomize edit set image 실행 후 git push
방법 2: ArgoCD Image Updater (자동 이미지 태그 감지)
  - 컨테이너 레지스트리를 주기적으로 폴링하여 새 태그 발견 시 자동 업데이트
방법 3: Flux Image Automation Controller
  - Image Policy로 태그 규칙을 정의하여 자동 업데이트
```

## 주의사항

```
1. Git 저장소 접근 권한 = 클러스터 배포 권한
   → GitOps 저장소에 대한 Branch Protection, CODEOWNERS 필수
   → main 브랜치에 직접 push를 차단하고 PR 리뷰를 강제해야 한다

2. Secrets는 Git에 평문으로 저장하면 안 됨
   → Sealed Secrets: 공개키로 암호화하여 Git에 저장, 클러스터 내에서만 복호화
   → SOPS: 암호화 키(KMS 등)로 YAML 파일의 값 부분만 암호화
   → External Secrets Operator: AWS Secrets Manager 등 외부 저장소에서 런타임에 조회

3. ArgoCD Self-Healing이 활성화되면 kubectl로 직접 변경한 내용이 되돌려짐
   → 팀에 반드시 사전 공지하고, 긴급 시 Sync 일시 중단
   → ArgoCD UI에서 Application의 Auto-Sync를 일시적으로 비활성화 가능

4. 대규모 환경 도구 선택 가이드
   - 풍부한 UI + 멀티클러스터 → ArgoCD
   - 경량 + 분산 관리 → Flux
   - ArgoCD + 고급 배포(Canary, Blue/Green) → Argo Rollouts 조합
```

---

> **관련 자료**: [IaC](iac.md) | [배포 전략](deployment_strategies.md)

---

## 참고문헌 (References)

- [ArgoCD 공식 문서](https://argoproj.github.io/cd/)
- [Flux 공식 문서](https://fluxcd.io/docs/)
- [GitOps 원칙 - OpenGitOps (CNCF)](https://opengitops.dev/)
- [Argo Rollouts 공식 문서](https://argoproj.github.io/rollouts/)
- [Weaveworks GitOps 가이드](https://www.weave.works/technologies/gitops/)
