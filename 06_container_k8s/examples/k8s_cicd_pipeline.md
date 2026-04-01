# K8s 기반 CI/CD 파이프라인 예제

## 등장 배경

전통적인 배포 방식에서는 개발자가 서버에 SSH로 접속하여 코드를 배포하거나, 스크립트를 수동으로 실행했다. 이 방식은 "누가, 언제, 무엇을 배포했는지" 추적이 어렵고, 환경마다 다른 결과가 발생하며, 롤백이 복잡했다.

**CI/CD(Continuous Integration / Continuous Delivery)** 파이프라인은 코드 변경부터 프로덕션 배포까지의 전 과정을 자동화한다. **GitOps**는 여기서 한 걸음 더 나아가, **Git 저장소를 Single Source of Truth(유일한 진실의 원천)** 로 사용한다. 클러스터의 원하는 상태를 Git에 저장하고, ArgoCD 같은 도구가 Git과 클러스터를 자동으로 동기화한다. 이렇게 하면 Git 이력 = 배포 이력이 되어 감사 추적이 완벽해지고, `git revert`로 즉시 롤백할 수 있다.

---

## 시나리오

GitHub 코드 변경부터 K8s 프로덕션 배포까지의 완전한 CI/CD 파이프라인을 구축한다. GitOps 방식으로 ArgoCD를 사용한다.

---

## 1. 전체 파이프라인

### 왜 CI와 CD를 분리하는가

CI(빌드/테스트)와 CD(배포)를 분리하는 이유는 **관심사의 분리**이다. CI는 "이미지가 안전하고 올바른지" 검증하고, CD는 "이미지를 어디에 어떻게 배포할지" 결정한다. 두 단계를 분리하면 동일한 이미지를 dev/staging/prod에 순차 배포할 수 있다.

```
┌─ CI (GitHub Actions) ──────────────────────────┐
│                                                 │
│ ① 코드 Push → ② 테스트 → ③ 빌드 → ④ 스캔     │
│                   │          │         │        │
│              단위 테스트   Docker    Trivy      │
│              통합 테스트   Build     이미지 스캔 │
│              린팅         Push ECR   서명(cosign)│
└────────────────────────────┬────────────────────┘
                             │ ⑤ 매니페스트 업데이트
                             ↓
┌─ GitOps Repo ──────────────────────────────────┐
│  base/deployment.yaml  (image tag 업데이트)     │
└────────────────────────────┬────────────────────┘
                             │ ⑥ ArgoCD 감지
                             ↓
┌─ CD (ArgoCD) ─────────────────────────────────┐
│ ⑦ Sync → K8s 클러스터에 배포                   │
│    dev → staging → production (승인)           │
└────────────────────────────────────────────────┘
```

### 왜 앱 코드와 매니페스트를 별도 레포로 분리하는가

앱 코드 레포에 K8s 매니페스트를 함께 두면, 코드 변경 없이 설정(replica 수, 환경변수)만 변경할 때도 앱 CI가 트리거된다. 별도 GitOps 레포를 사용하면:
- 인프라 변경만 독립적으로 관리/배포 가능
- 여러 앱의 매니페스트를 하나의 레포에서 중앙 관리 가능
- ArgoCD가 감시할 레포가 명확함

---

## 2. CI 파이프라인 (GitHub Actions)

```yaml
# .github/workflows/ci.yaml
name: CI Pipeline
on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v4
    - name: Run Tests
      run: |
        go test ./... -coverprofile=coverage.out
        go vet ./...
    - name: Lint
      uses: golangci/golangci-lint-action@v4

  build-and-push:
    needs: test
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    steps:
    - uses: actions/checkout@v4
    
    - name: Configure AWS
      uses: aws-actions/configure-aws-credentials@v4
      with:
        role-to-assume: ${{ secrets.AWS_ROLE_ARN }}
    
    - name: Login to ECR
      uses: aws-actions/amazon-ecr-login@v2
    
    - name: Build & Push
      env:
        IMAGE: 123456789.dkr.ecr.ap-northeast-2.amazonaws.com/myapp
        TAG: ${{ github.sha }}
      run: |
        docker build -t $IMAGE:$TAG .
        docker push $IMAGE:$TAG
    
    - name: Scan Image
      uses: aquasecurity/trivy-action@master
      with:
        image-ref: ${{ env.IMAGE }}:${{ env.TAG }}
        severity: 'CRITICAL,HIGH'
        exit-code: '1'
    
    - name: Update GitOps Repo
      run: |
        # GitOps 레포의 이미지 태그 업데이트
        git clone https://github.com/org/k8s-manifests.git
        cd k8s-manifests
        kustomize edit set image myapp=$IMAGE:$TAG
        git commit -am "chore: update image to $TAG"
        git push
```

**`TAG: ${{ github.sha }}`를 사용하는 이유**: Git 커밋 해시는 고유하고 변경 불가능하므로, 어떤 코드 버전이 배포되었는지 정확히 추적할 수 있다. `latest` 태그는 동일한 이름으로 다른 이미지가 덮어쓰일 수 있어 추적이 불가능하다.

**`exit-code: '1'`의 의미**: Trivy가 CRITICAL 또는 HIGH 취약점을 발견하면 CI를 실패시킨다. 이렇게 하면 취약한 이미지가 프로덕션에 배포되는 것을 파이프라인 단계에서 차단할 수 있다.

---

## 3. GitOps 레포 구조

```
k8s-manifests/
├── base/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   ├── service.yaml
│   └── hpa.yaml
├── overlays/
│   ├── dev/
│   │   ├── kustomization.yaml
│   │   └── replicas-patch.yaml    # replicas: 1
│   ├── staging/
│   │   ├── kustomization.yaml
│   │   └── replicas-patch.yaml    # replicas: 2
│   └── prod/
│       ├── kustomization.yaml
│       └── replicas-patch.yaml    # replicas: 5
└── argocd/
    ├── app-dev.yaml
    ├── app-staging.yaml
    └── app-prod.yaml
```

**base/**: 모든 환경에 공통인 기본 매니페스트. **overlays/**: 환경별 차이(replica 수, 리소스 크기, 도메인 등)를 패치 파일로 관리. Kustomize가 base + overlay를 병합하여 최종 매니페스트를 생성한다.

---

## 4. ArgoCD 설정

**ArgoCD**: K8s 전용 GitOps CD 도구이다. Git 저장소를 지속적으로 감시하고, 클러스터의 현재 상태를 Git에 정의된 상태와 자동으로 동기화한다.

```yaml
# argocd/app-prod.yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: myapp-prod
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/org/k8s-manifests.git
    targetRevision: main
    path: overlays/prod
  destination:
    server: https://kubernetes.default.svc
    namespace: production
  syncPolicy:
    automated:
      prune: true           # 삭제된 리소스 정리
      selfHeal: true        # 수동 변경 자동 복구
    syncOptions:
    - CreateNamespace=true
    retry:
      limit: 3
      backoff:
        duration: 5s
        maxDuration: 3m
```

**prune: true**: Git에서 삭제된 리소스(예: 더 이상 사용하지 않는 ConfigMap)를 클러스터에서도 자동 삭제한다.

**selfHeal: true**: 누군가 `kubectl edit`으로 직접 클러스터를 변경하면, ArgoCD가 Git의 상태로 자동 복원한다. Git이 유일한 진실의 원천이므로 수동 변경을 허용하지 않는다.

### ArgoCD Auto Sync vs 수동 Sync — 결정 기준

| 환경 | Auto Sync | 승인 | 전략 |
|------|-----------|------|------|
| dev | O | 불필요 | 즉시 배포 |
| staging | O | 불필요 | 자동 배포 + E2E 테스트 |
| prod | X | 필수 | 수동 Sync (승인 후) |

**결정 기준 — 팀 규모와 배포 빈도에 따른 가이드**:

| 상황 | Auto Sync 권장 여부 | 이유 |
|------|---------------------|------|
| 소규모 팀 (5명 이하), 일 1~2회 배포 | prod도 Auto Sync 가능 | 변경 범위가 작고 파악이 쉬움. 빠른 피드백 루프 중요 |
| 중규모 팀 (5~20명), 일 5회 이상 배포 | staging Auto Sync, prod 수동 | 변경이 빈번하므로 staging에서 충분히 검증 후 prod에 수동 적용 |
| 대규모 팀 (20명 이상), 다수 서비스 | staging/prod 모두 수동 또는 승인 게이트 | 동시 변경으로 인한 충돌 위험. 변경 추적과 승인 프로세스 필수 |
| 규제 환경 (금융, 의료) | prod 반드시 수동 + 감사 로그 | 배포 승인 기록이 컴플라이언스 요구사항. 자동 배포는 감사 요건 미충족 |

핵심 원칙: **롤백 비용이 낮고 블래스트 반경(blast radius)이 작은 환경**에서 Auto Sync를 사용하고, **롤백 비용이 높거나 영향 범위가 큰 환경**에서는 수동 Sync와 승인 게이트를 사용한다.

---

## 5. 배포 전략 구현

### Canary 배포 (Argo Rollouts)

**Argo Rollouts**: ArgoCD와 함께 사용하는 점진적 배포 도구이다. 새 버전에 트래픽을 단계적으로 늘리면서 메트릭을 자동 분석하여 안전한 배포를 보장한다.

**Canary 배포**: 새 버전에 소량의 트래픽(예: 10%)만 전달하여 실사용자 환경에서 검증한 후, 문제가 없으면 점진적으로 100%까지 늘리는 전략이다.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp
spec:
  replicas: 10
  strategy:
    canary:
      steps:
      - setWeight: 10        # 10% 트래픽 → 새 버전
      - pause: {duration: 5m} # 5분 관찰
      - analysis:             # 자동 메트릭 분석
          templates:
          - templateName: success-rate
      - setWeight: 50        # 50% 트래픽
      - pause: {duration: 10m}
      - setWeight: 100       # 100% 전환 완료
```

### Analysis Template (자동 롤백)

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: success-rate
spec:
  metrics:
  - name: success-rate
    interval: 60s
    successCondition: result[0] > 0.99  # 99% 이상
    provider:
      prometheus:
        address: http://prometheus:9090
        query: |
          rate(http_requests_total{status=~"2.."}[5m])
          /
          rate(http_requests_total[5m])
```

**동작 방식**: 60초마다 Prometheus에서 성공률을 조회한다. 2xx 응답 비율이 99% 미만이면 분석 실패로 판정되어 **자동 롤백**이 실행된다. 이렇게 하면 새 버전에 버그가 있어도 전체 사용자에게 영향이 가기 전에 자동으로 이전 버전으로 복구된다.

---

## 6. 시크릿 관리

### 왜 시크릿을 별도로 관리해야 하는가

GitOps에서는 모든 것을 Git에 저장하지만, 시크릿(비밀번호, API 키)은 Git에 평문으로 저장하면 보안 위협이 된다. 시크릿만 별도 경로로 관리해야 한다.

```
┌─ 개발자 ─┐     ┌─ Sealed Secrets ─┐     ┌─ K8s Cluster ─┐
│ 평문     │────→│ 암호화된 Secret  │────→│ 복호화된      │
│ Secret   │     │ (Git에 안전 저장)│     │ K8s Secret    │
└──────────┘     └──────────────────┘     └───────────────┘

또는

┌─ External Secrets Operator ─┐
│ ExternalSecret (CRD)         │
│   → AWS Secrets Manager      │──→ K8s Secret 자동 생성
│   → HashiCorp Vault          │
└──────────────────────────────┘
```

**Sealed Secrets**: 공개키로 암호화하여 Git에 저장. 클러스터 내 컨트롤러만 비밀키로 복호화 가능. Git에 시크릿을 안전하게 저장할 수 있다.

**External Secrets Operator**: 시크릿 자체를 Git에 저장하지 않고, 외부 시크릿 관리 서비스(Vault, AWS SM)에서 자동 동기화. 시크릿 로테이션도 자동 처리.

---

## 7. 파이프라인 모니터링

### 왜 파이프라인 자체를 모니터링해야 하는가

CI/CD 파이프라인의 성능은 개발팀의 생산성과 직결된다. 빌드가 30분 걸리면 개발자가 빠른 피드백을 받지 못하고, 배포 실패율이 높으면 신뢰도가 떨어져 배포 빈도가 줄어든다.

**DORA 메트릭**: Google DevOps Research and Assessment 팀이 정의한 소프트웨어 딜리버리 성능을 측정하는 4가지 핵심 지표이다.

| 지표 | 목표 | 측정 방법 | Elite 팀 기준 (DORA 2023 보고서) |
|------|------|-----------|-------------------------------|
| 배포 빈도 | 일 N회 | ArgoCD Sync 횟수 | 일 여러 회 (On-demand) |
| 리드 타임 | < 30분 | 커밋 → 프로덕션 배포 | 1시간 미만 |
| 실패율 | < 5% | 배포 후 롤백 비율 | 5% 미만 |
| MTTR | < 15분 | 장애 감지 → 복구 | 1시간 미만 |

> DORA 메트릭 4가지를 추적하여 CI/CD 파이프라인의 성숙도를 측정한다. Elite 팀 기준은 Google의 Accelerate State of DevOps Report(2023) 기준이다.

---

## 참고문헌 (References)

- [ArgoCD Documentation](https://argo-cd.readthedocs.io/en/stable/)
- [Argo Rollouts - Progressive Delivery](https://argoproj.github.io/argo-rollouts/)
- [GitOps - Weaveworks](https://www.weave.works/technologies/gitops/)
- [GitHub Actions Documentation](https://docs.github.com/en/actions)
- [DORA Metrics - Google Cloud DevOps](https://cloud.google.com/devops)
- [Accelerate State of DevOps Report 2023](https://cloud.google.com/devops/state-of-devops)
- [Sealed Secrets - Bitnami](https://sealed-secrets.netlify.app/)
