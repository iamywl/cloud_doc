# Helm & Operator 패턴

## 등장 배경

K8s 애플리케이션은 Deployment, Service, ConfigMap, Ingress 등 **여러 YAML 파일의 조합**으로 구성된다. 하나의 앱을 배포하는데 5~10개의 YAML 파일을 수동으로 관리해야 하며, dev/staging/prod 환경마다 값(replica 수, 이미지 태그 등)이 달라야 한다. 이를 수작업으로 관리하면 오류가 빈번하고 재사용이 어렵다.

**Helm**은 이 문제를 **패키지 매니저(차트)** 로 해결했다. 여러 YAML을 하나의 차트로 묶고, 환경별 값만 변경하여 배포한다.

**Operator 패턴**은 더 복잡한 문제를 해결한다. 데이터베이스 클러스터의 페일오버, 백업, 버전 업그레이드 같은 **도메인 전문 지식이 필요한 운영 작업**은 단순한 YAML 배포로는 자동화할 수 없다. Operator는 CRD(Custom Resource Definition)와 Custom Controller를 사용하여 운영 전문가의 지식을 코드로 구현하고 K8s 네이티브 방식으로 자동화한다.

---

## 1. Helm 차트

**Helm**: K8s 애플리케이션의 **패키지 매니저**이다. apt(Debian), brew(macOS)처럼, 복잡한 K8s 애플리케이션을 하나의 패키지(차트)로 설치/업그레이드/롤백할 수 있다.

**차트(Chart)**: Helm의 패키지 단위. 관련된 K8s 리소스 템플릿과 기본 설정값을 포함하는 디렉토리 구조이다.

### Helm 구조

```
mychart/
├── Chart.yaml          # 차트 메타데이터 (이름, 버전)
├── values.yaml         # 기본 설정값
├── templates/          # K8s 매니페스트 템플릿
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── ingress.yaml
│   ├── configmap.yaml
│   ├── _helpers.tpl    # 재사용 가능한 템플릿 함수
│   └── NOTES.txt       # 설치 후 안내 메시지
└── charts/             # 의존 차트
```

### 왜 템플릿이 필요한가

동일한 앱을 dev에서는 replica 1개, prod에서는 5개로 배포해야 한다면, 별도의 YAML 파일을 만드는 대신 **values.yaml의 값만 변경**하면 된다.

### Go 템플릿 예시

```yaml
# templates/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}-{{ .Chart.Name }}
spec:
  replicas: {{ .Values.replicaCount }}
  template:
    spec:
      containers:
      - name: {{ .Chart.Name }}
        image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
        resources:
          {{- toYaml .Values.resources | nindent 12 }}
```

```yaml
# values.yaml (기본값)
replicaCount: 3
image:
  repository: nginx
  tag: "1.25"
resources:
  requests:
    cpu: "250m"
    memory: "128Mi"
```

`{{ .Values.replicaCount }}`는 values.yaml의 `replicaCount` 값을 참조한다. `-f prod.yaml`로 환경별 values 파일을 오버라이드할 수 있다.

### Helm 명령어

```bash
helm install my-app ./mychart              # 설치
helm upgrade my-app ./mychart              # 업그레이드
helm rollback my-app 1                     # 롤백 (리비전 1)
helm install my-app ./mychart -f prod.yaml # 환경별 값 오버라이드
helm template ./mychart                     # 렌더링 확인 (dry-run)
helm list                                   # 설치된 릴리스 목록
```

---

## 2. Helm vs Kustomize

### 왜 두 가지 도구가 존재하는가

Helm은 Go 템플릿으로 YAML을 생성하므로 강력하지만, 템플릿 문법이 순수 YAML이 아니어서 `kubectl apply`로 직접 적용할 수 없다. **Kustomize**는 순수 YAML을 유지하면서 패치/오버레이 방식으로 환경별 차이를 관리한다. `kubectl apply -k`로 별도 도구 없이 사용할 수 있다.

| 항목 | Helm | Kustomize |
|------|------|-----------|
| 방식 | Go 템플릿 기반 | 패치/오버레이 기반 |
| 파라미터화 | values.yaml | 전략적 병합 패치 (Strategic Merge Patch) |
| 순수 YAML | X (템플릿 문법) | O (순수 YAML 유지) |
| 패키지 관리 | Chart Repository (ArtifactHub에 수천 개 공개 차트) | 없음 |
| 의존성 관리 | O (chart dependencies) | X |
| kubectl 통합 | 별도 CLI | `kubectl apply -k` 내장 |
| 적합 상황 | 재사용 가능한 공개 패키지, 복잡한 파라미터 | 환경별 설정 오버레이, 단순한 구조 |

### Kustomize 구조

```
base/
├── deployment.yaml     # 기본 매니페스트
├── service.yaml
└── kustomization.yaml

overlays/
├── dev/
│   ├── kustomization.yaml  # base 참조 + dev 패치
│   └── replica-patch.yaml
└── prod/
    ├── kustomization.yaml  # base 참조 + prod 패치
    └── replica-patch.yaml
```

**Strategic Merge Patch(전략적 병합 패치)**: base YAML과 패치 YAML을 병합할 때, 리스트 항목을 name 등의 키로 식별하여 지능적으로 병합하는 방식이다. 단순 덮어쓰기가 아니라 기존 필드를 유지하면서 변경할 필드만 패치한다.

---

## 3. Operator 패턴

### 왜 Operator가 필요한가

Helm으로 PostgreSQL을 배포할 수는 있지만, Primary 장애 시 자동 페일오버, 정기 백업 스케줄링, 마이너 버전 롤링 업그레이드 같은 **Day-2 운영**은 Helm으로 자동화할 수 없다. 이러한 작업에는 "Primary가 죽으면 가장 최신 WAL을 가진 Replica를 승격한다" 같은 도메인 전문 지식이 필요하다.

**Operator 패턴**: **CRD(Custom Resource Definition)** 로 도메인 특화 리소스를 정의하고, **Custom Controller**가 Reconcile Loop로 해당 리소스의 원하는 상태를 자동으로 유지하는 K8s 확장 패턴이다.

**CRD(Custom Resource Definition)**: K8s API를 확장하여 사용자 정의 리소스 타입을 생성하는 메커니즘이다. `kind: PostgresCluster` 같은 새로운 리소스를 정의할 수 있다.

### 핵심 개념

```
┌── CRD (Custom Resource Definition) ──┐
│  apiVersion: db.example.com/v1       │
│  kind: PostgresCluster               │  ← "무엇을" 정의
│  spec:                               │
│    replicas: 3                       │
│    version: "16"                     │
│    backup:                           │
│      schedule: "0 2 * * *"           │
└──────────────────────────────────────┘
         ↓ Watch
┌── Custom Controller ─────────────────┐
│  Reconcile Loop:                     │  ← "어떻게" 구현
│  1. CRD 변경 감지                    │
│  2. Desired vs Current 비교          │
│  3. 차이 조정 (Pod/PVC/ConfigMap)    │
│     - Primary Pod 생성               │
│     - Replica Pod 생성               │
│     - 페일오버 자동 처리             │
│     - 백업 CronJob 생성             │
└──────────────────────────────────────┘
```

### Reconcile Loop

**Reconcile Loop**: CRD의 변경 이벤트를 Watch하고, 원하는 상태와 현재 상태의 차이를 조정하는 무한 루프이다. K8s 내장 컨트롤러(ReplicaSet Controller)와 동일한 패턴의 확장이다.

```
     ┌────────────────┐
     │   Watch Event  │ ← CRD 변경 감지
     └───────┬────────┘
             ↓
     ┌────────────────┐
     │  Desired State │ ← CRD spec에서 읽기
     │  vs            │
     │  Current State │ ← 실제 리소스 상태
     └───────┬────────┘
             ↓
      차이 있음?
      ├─ Yes → 조정 작업 수행 → 재큐잉 (일정 시간 후 다시 확인)
      └─ No  → 완료 (다음 이벤트 대기)
```

---

## 4. 대표 Operator 사례

| Operator | 관리 대상 | 자동화하는 운영 작업 |
|----------|-----------|---------------------|
| **CloudNativePG** | PostgreSQL | HA 구성, 자동 페일오버, WAL 기반 PITR 백업, 마이너 버전 롤링 업데이트 |
| **Strimzi** | Kafka | 브로커 클러스터 관리, 토픽/사용자 CRD, 롤링 업데이트 |
| **cert-manager** | TLS 인증서 | Let's Encrypt 자동 발급, 만료 전 자동 갱신 |
| **Prometheus Operator** | Prometheus | 모니터링 스택 관리, ServiceMonitor CRD로 수집 대상 선언적 정의 |
| **ArgoCD** | GitOps | Git 레포지토리 → 클러스터 자동 동기화 |
| **Crossplane** | 클라우드 리소스 | AWS RDS, S3 등을 CRD로 선언적 관리 |

---

## 5. Operator 개발 프레임워크

| 프레임워크 | 언어 | 특징 |
|------------|------|------|
| **kubebuilder** | Go | K8s SIG에서 공식 관리, K8s 표준 컨트롤러 빌드 도구 |
| **Operator SDK** | Go/Ansible/Helm | Red Hat에서 관리, Helm 차트를 Operator로 래핑 가능 |
| **Metacontroller** | Any (Webhook) | 경량, 언어 무관. Controller 로직을 HTTP 웹훅으로 구현 |
| **KUDO** | YAML | 선언적 Operator 정의. 코딩 없이 Operator 생성 가능 |

### Operator 성숙도 모델

Operator의 자동화 수준을 5단계로 분류한다. 이 모델은 OperatorHub.io에서 Operator의 성숙도를 평가하는 기준이다.

| 레벨 | 이름 | 구현 기준 | 예시 |
|------|------|-----------|------|
| **Level 1** | 기본 설치 | Helm install과 동등. CRD로 설치 파라미터를 정의하고, Controller가 기본 리소스(Deployment, Service)를 생성 | `kubectl apply -f postgres.yaml`로 3노드 클러스터 생성 |
| **Level 2** | 업그레이드 | 롤링 업데이트, 설정 변경을 자동 처리. CRD spec 변경 시 Controller가 순차적으로 Pod를 업데이트 | PostgreSQL 16.1 → 16.2 마이너 업그레이드를 Replica → Primary 순서로 자동 수행 |
| **Level 3** | 전체 라이프사이클 | 백업/복구, 장애 감지/페일오버를 자동 처리. 운영자의 수동 개입 없이 데이터 보호와 서비스 연속성 보장 | Primary 장애 시 10초 내 자동 페일오버, 일일 자동 백업, PITR(시점 복구) 지원 |
| **Level 4** | 메트릭 기반 | Prometheus 메트릭을 수집하고, 성능 지표에 따라 자동 튜닝. 알림 규칙 내장 | 쿼리 응답 시간 증가 감지 → shared_buffers 자동 조정, connection pool 크기 자동 조절 |
| **Level 5** | 자동 파일럿 | 워크로드 패턴 학습, 예측 기반 리소스 조정, 이상 감지 및 자동 대응. 완전 자율 운영 | 트래픽 패턴 학습으로 피크 전 미리 스케일아웃, 디스크 사용량 예측으로 자동 확장 |

현재 대부분의 프로덕션 Operator(CloudNativePG, Strimzi 등)는 **Level 3~4** 수준이다. Level 5는 아직 이론적 수준에 가깝다.

---

## 6. CRD 설계 모범 사례

| 원칙 | 설명 | 왜 필요한가 |
|------|------|------------|
| **API 그룹 사용** | `db.example.com/v1` 형식으로 충돌 방지 | 여러 Operator가 같은 클러스터에 설치될 때 리소스 이름 충돌 방지 |
| **상태 서브리소스** | `.status`로 현재 상태 리포팅 | spec(원하는 상태)과 status(현재 상태)를 분리하여 Reconcile Loop의 입력/출력을 명확히 함 |
| **Validation** | OpenAPI Schema로 입력 검증 | 잘못된 CRD 값(예: replicas: -1)을 API Server 수준에서 차단 |
| **Printer Columns** | `kubectl get` 시 유용한 정보 표시 | `kubectl get postgrescluster`에서 STATUS, REPLICAS, AGE 등 표시 |
| **Finalizer** | 삭제 전 정리 작업 보장 (외부 리소스 해제) | CRD 삭제 시 연결된 외부 리소스(S3 버킷, DNS 레코드)를 먼저 정리 |
| **버전 관리** | v1alpha1 → v1beta1 → v1 단계적 안정화 | API 변경 시 기존 사용자의 호환성 보장. Conversion Webhook으로 버전 변환 |

---

### 실무 팁

| 권장 사항 | 이유 |
|-----------|------|
| Helm Chart 업그레이드 전 반드시 `helm diff upgrade`로 변경 사항 확인 (helm-diff 플러그인) | 예상치 못한 리소스 삭제/변경 방지 |
| values.yaml에 민감 정보를 포함하지 말 것 (helm-secrets 플러그인 또는 External Secrets 사용) | Git에 커밋 시 평문 노출 |
| Operator 도입 전 직접 관리 대비 운영 복잡도 감소 효과를 평가 | Operator 자체도 관리 대상. 단순한 Stateless 앱에는 Deployment로 충분 |
| OperatorHub.io에서 검증된 Operator를 우선 선택 | 커뮤니티 검증, 성숙도 모델 확인 가능 |
| DB Operator(CloudNativePG, Strimzi 등)는 거의 필수 | 페일오버, 백업 등 수동 운영의 복잡도와 위험도가 높음 |

---

## 참고문헌 (References)

- [Helm Documentation](https://helm.sh/docs/)
- [Kustomize Documentation](https://kustomize.io/)
- [Operator Pattern - Kubernetes](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/)
- [OperatorHub.io - Community Operators](https://operatorhub.io/)
- [kubebuilder - Official Documentation](https://book.kubebuilder.io/)
- [Operator Capability Levels - OperatorFramework](https://sdk.operatorframework.io/docs/overview/operator-capabilities/)
