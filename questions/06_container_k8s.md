# 컨테이너·K8s 문제 (Q65~Q75)

> **카테고리**: 컨테이너·쿠버네티스
> **난이도 분포**: 초급(Q65~Q67) / 중급(Q68~Q72) / 고급(Q73~Q75)

---

## Q65. Docker의 핵심 개념(Image, Container, Dockerfile, Registry)을 설명하시오. (초급)

Docker의 4대 핵심 개념인 Image, Container, Dockerfile, Registry의 역할과 관계를 설명하고, 이미지 빌드 최적화 기법을 서술하시오.

<details><summary><b>답안 보기</b></summary>

### 1. Docker 핵심 개념

```
Dockerfile → (docker build) → Image → (docker run) → Container
                                 ↕
                              Registry
```

| 개념 | 설명 |
|------|------|
| **Image** | 애플리케이션 실행에 필요한 모든 것을 포함하는 **불변(Immutable) 패키지**. 레이어(Layer) 기반으로 구성되어 공유·재사용 가능 |
| **Container** | Image를 기반으로 실행된 **격리된 프로세스**. Linux namespace(PID, NET, MNT 등)와 cgroup으로 격리 및 리소스 제한 |
| **Dockerfile** | Image 빌드 명세서. `FROM → RUN → COPY → CMD` 순서로 레이어를 쌓아 이미지 생성 |
| **Registry** | Image 저장소. Docker Hub(공개), Amazon ECR, Google GCR, Harbor(사설) 등 |

### 2. Dockerfile 주요 명령어

```dockerfile
FROM python:3.11-slim          # 베이스 이미지
WORKDIR /app                    # 작업 디렉터리
COPY requirements.txt .         # 의존성 파일 복사
RUN pip install -r requirements.txt  # 패키지 설치
COPY . .                        # 소스코드 복사
EXPOSE 8000                     # 포트 문서화
CMD ["uvicorn", "main:app"]     # 컨테이너 시작 명령
```

### 3. 빌드 최적화 기법

| 기법 | 효과 |
|------|------|
| **멀티스테이지 빌드** | 빌드 의존성을 최종 이미지에서 제거하여 크기 축소 |
| **레이어 캐싱** | 변경 빈도 낮은 명령을 위에 배치하여 빌드 시간 단축 |
| **.dockerignore** | 불필요한 파일을 컨텍스트에서 제외 |
| **최소 베이스 이미지** | `alpine`, `distroless`, `slim` 사용으로 크기·보안 개선 |

```dockerfile
# 멀티스테이지 빌드 예시
FROM golang:1.21 AS builder
WORKDIR /app
COPY . .
RUN CGO_ENABLED=0 go build -o server

FROM gcr.io/distroless/static
COPY --from=builder /app/server /server
CMD ["/server"]
```

</details>

---

## Q66. Kubernetes의 아키텍처(Control Plane, Worker Node)를 설명하시오. (초급)

Kubernetes 클러스터의 Control Plane과 Worker Node 각 구성 요소의 역할을 설명하고, 선언적 모델의 동작 원리를 서술하시오.

<details><summary><b>답안 보기</b></summary>

### 1. K8s 아키텍처 개요

```
┌─────────────────── Control Plane ───────────────────┐
│  ┌──────────┐  ┌──────┐  ┌──────────┐  ┌─────────┐ │
│  │API Server│  │ etcd │  │Scheduler │  │Controller│ │
│  │          │←→│      │  │          │  │ Manager  │ │
│  └────┬─────┘  └──────┘  └──────────┘  └─────────┘ │
└───────┼─────────────────────────────────────────────┘
        │
┌───────┼──── Worker Node ────────────────────────────┐
│  ┌────┴────┐  ┌──────────┐  ┌──────────────────┐   │
│  │ kubelet │  │kube-proxy│  │Container Runtime  │   │
│  │         │  │          │  │  (containerd)     │   │
│  └─────────┘  └──────────┘  └──────────────────┘   │
│  ┌─────┐ ┌─────┐ ┌─────┐                           │
│  │Pod A│ │Pod B│ │Pod C│                            │
│  └─────┘ └─────┘ └─────┘                           │
└─────────────────────────────────────────────────────┘
```

### 2. Control Plane 구성 요소

| 구성 요소 | 역할 |
|-----------|------|
| **API Server** | 모든 요청의 진입점(REST API). 인증·인가·어드미션 컨트롤 처리 |
| **etcd** | 클러스터 전체 상태를 저장하는 분산 Key-Value 스토어 |
| **Scheduler** | 새 Pod를 어느 노드에 배치할지 결정(필터링 → 스코어링) |
| **Controller Manager** | Desired State와 Current State 차이를 감지하여 조정(ReplicaSet, Node, Job 컨트롤러 등) |

### 3. Worker Node 구성 요소

| 구성 요소 | 역할 |
|-----------|------|
| **kubelet** | 노드에서 Pod 생명주기 관리. API Server와 통신하여 Pod Spec 수행 |
| **kube-proxy** | Service에 대한 네트워크 규칙 관리(iptables/IPVS 기반 라우팅) |
| **Container Runtime** | 실제 컨테이너 실행(containerd, CRI-O). CRI 인터페이스 준수 |

### 4. 선언적(Declarative) 모델

```
사용자 → YAML(Desired State) → API Server → etcd 저장
                                     ↓
                              Controller가 감시
                                     ↓
                         Current State ≠ Desired State
                                     ↓
                            자동으로 상태 조정(Reconcile)
```

- **명령적(Imperative)**: "컨테이너 3개 실행하라" → 일회성 명령
- **선언적(Declarative)**: "컨테이너가 3개여야 한다" → 지속적으로 상태 보장

</details>

---

## Q67. Pod, Deployment, Service의 역할과 관계를 설명하시오. (초급)

Kubernetes의 핵심 오브젝트인 Pod, Deployment, Service의 각 역할을 설명하고, 이들이 어떻게 연결되어 동작하는지 관계를 서술하시오.

<details><summary><b>답안 보기</b></summary>

### 1. 각 오브젝트의 역할

| 오브젝트 | 역할 |
|----------|------|
| **Pod** | K8s 최소 배포 단위. 1개 이상의 컨테이너를 포함하며, 같은 네트워크·스토리지를 공유 |
| **Deployment** | Pod의 선언적 관리. 원하는 상태(replicas, image 등)를 정의하면 자동으로 롤링 업데이트·롤백 수행 |
| **Service** | Pod 집합에 대한 안정적인 네트워크 접근점(Stable Endpoint). Pod IP가 변해도 서비스 이름으로 접근 가능 |

### 2. Service 유형

| 유형 | 설명 |
|------|------|
| **ClusterIP** | 클러스터 내부에서만 접근 가능(기본값) |
| **NodePort** | 노드의 특정 포트로 외부 노출(30000~32767) |
| **LoadBalancer** | 클라우드 로드밸런서와 연동하여 외부 노출 |

### 3. 오브젝트 관계

```
Deployment
  └── ReplicaSet (자동 생성)
        └── Pod ──┐
        └── Pod ──┤  ← Label: app=web
        └── Pod ──┘
                  ↑
              Service (Label Selector: app=web)
                  ↑
              외부 트래픽 (Ingress / LoadBalancer)
```

- **Deployment → ReplicaSet**: Deployment가 ReplicaSet을 생성·관리. 이미지 변경 시 새 ReplicaSet 생성
- **ReplicaSet → Pod**: 지정된 replicas 수만큼 Pod 유지
- **Service → Pod**: Label Selector로 대상 Pod를 동적으로 발견(Service Discovery)

### 4. 롤링 업데이트 과정

```
v1 ReplicaSet: ●●● (3/3)     →  ●●○ (2/3)     →  ●○○ (1/3)     →  ○○○ (0/3)
v2 ReplicaSet: ○○○ (0/3)     →  ●○○ (1/3)     →  ●●○ (2/3)     →  ●●● (3/3)
```

- `maxSurge`: 동시에 추가 생성 가능한 Pod 수
- `maxUnavailable`: 동시에 중단 가능한 Pod 수

</details>

---

## Q68. Kubernetes의 스케줄링 메커니즘(Node Affinity, Taint/Toleration)을 설명하시오. (중급)

K8s Scheduler의 동작 방식과 Pod 배치를 제어하는 주요 메커니즘(Node Affinity, Taint/Toleration, Pod Topology Spread, Anti-Affinity)을 설명하시오.

<details><summary><b>답안 보기</b></summary>

### 1. 스케줄링 프로세스

```
새 Pod 생성 요청
      ↓
[Filtering] 배치 불가능한 노드 제외
  - 리소스 부족, Taint 불일치, Affinity 위반 등
      ↓
[Scoring] 후보 노드에 점수 부여
  - 리소스 균형, Affinity 선호도 등
      ↓
최고 점수 노드에 Pod 바인딩
```

### 2. Node Affinity

Pod를 **특정 조건의 노드에 배치**하도록 유도한다.

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:   # 필수(Hard)
      nodeSelectorTerms:
      - matchExpressions:
        - key: topology.kubernetes.io/zone
          operator: In
          values: [ap-northeast-2a]
    preferredDuringSchedulingIgnoredDuringExecution:   # 선호(Soft)
    - weight: 80
      preference:
        matchExpressions:
        - key: node-type
          operator: In
          values: [gpu]
```

### 3. Taint / Toleration

노드가 **특정 Pod만 받아들이도록** 제한한다.

```bash
# 노드에 Taint 설정 (마스터 노드, GPU 전용 등)
kubectl taint nodes gpu-node gpu=true:NoSchedule
```

```yaml
# Pod에 Toleration 설정 (Taint를 허용)
tolerations:
- key: "gpu"
  operator: "Equal"
  value: "true"
  effect: "NoSchedule"
```

| Effect | 동작 |
|--------|------|
| `NoSchedule` | 새 Pod 스케줄링 차단 |
| `PreferNoSchedule` | 가급적 스케줄링 안 함(Soft) |
| `NoExecute` | 기존 Pod도 축출 |

### 4. Pod Anti-Affinity

**같은 종류의 Pod가 동일 노드/존에 집중되지 않도록** 분산 배치한다.

```yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
    - labelSelector:
        matchLabels:
          app: web
      topologyKey: kubernetes.io/hostname
```

### 5. Pod Topology Spread Constraints

**토폴로지 도메인(존, 노드) 간 Pod를 균등 분배**한다.

```yaml
topologySpreadConstraints:
- maxSkew: 1
  topologyKey: topology.kubernetes.io/zone
  whenUnsatisfiable: DoNotSchedule
  labelSelector:
    matchLabels:
      app: web
```

### 6. 메커니즘 비교 요약

| 메커니즘 | 방향 | 주체 | 용도 |
|----------|------|------|------|
| Node Affinity | Pod → Node | Pod | 특정 노드에 끌어당기기 |
| Taint/Toleration | Node → Pod | Node | 특정 Pod만 허용 |
| Pod Anti-Affinity | Pod ↔ Pod | Pod | Pod 간 분산 배치 |
| Topology Spread | Pod ↔ 토폴로지 | Pod | 존/노드 간 균등 분배 |

</details>

---

## Q69. Kubernetes 네트워킹 모델과 Service Mesh를 설명하시오. (중급)

K8s의 네트워킹 모델(CNI, kube-proxy, CoreDNS, Ingress)을 설명하고, Service Mesh(Istio, Cilium)의 개념과 필요성을 서술하시오.

<details><summary><b>답안 보기</b></summary>

### 1. K8s 네트워킹 기본 원칙

K8s는 다음 3가지 네트워킹 요건을 충족해야 한다:
- 모든 Pod는 NAT 없이 다른 Pod와 직접 통신 가능
- 모든 Node는 NAT 없이 모든 Pod와 통신 가능
- Pod가 인식하는 자신의 IP = 다른 Pod가 인식하는 해당 Pod IP

### 2. 네트워킹 구성 요소

```
[외부 트래픽]
     ↓
[Ingress Controller] ← L7 라우팅(호스트/경로 기반)
     ↓
[Service (kube-proxy)] ← L4 로드밸런싱
     ↓
[Pod Network (CNI)] ← Pod 간 통신
     ↓
[CoreDNS] ← 서비스 이름 → ClusterIP 해석
```

| 구성 요소 | 역할 |
|-----------|------|
| **CNI (Container Network Interface)** | Pod 네트워크 구현. Calico(BGP 기반), Cilium(eBPF 기반), Flannel(VXLAN) 등 |
| **kube-proxy** | Service → Pod 라우팅. iptables 또는 IPVS 모드로 동작 |
| **CoreDNS** | 클러스터 내 DNS. `svc-name.namespace.svc.cluster.local` 형식 해석 |
| **Ingress** | HTTP/HTTPS 라우팅. NGINX Ingress Controller, AWS ALB Controller 등 |

### 3. CNI 비교

| CNI | 특징 | 적합 환경 |
|-----|------|-----------|
| **Calico** | BGP 기반 L3 라우팅, NetworkPolicy 지원 | 대규모 클러스터, 온프레미스 |
| **Cilium** | eBPF 기반, L7 가시성, kube-proxy 대체 가능 | 고성능·보안 요구 환경 |
| **Flannel** | VXLAN 오버레이, 단순 구조 | 소규모, 학습용 |

### 4. Service Mesh

마이크로서비스 간 통신을 **인프라 레이어에서 관리**하는 패턴이다.

```
┌──── Pod ──────────┐     ┌──── Pod ──────────┐
│ [App Container]   │     │ [App Container]   │
│       ↕           │────→│       ↕           │
│ [Sidecar Proxy]   │     │ [Sidecar Proxy]   │
└───────────────────┘     └───────────────────┘
         ↕                         ↕
    ┌── Control Plane (Istiod) ──┐
    │  트래픽 관리 / 보안 / 관측  │
    └────────────────────────────┘
```

| 기능 | 설명 |
|------|------|
| **트래픽 관리** | 카나리 배포, 서킷 브레이커, 재시도, 타임아웃 |
| **보안** | mTLS 자동 적용, 서비스 간 인증·인가 |
| **관측성(Observability)** | 분산 트레이싱, 메트릭, 로깅 자동 수집 |

### 5. Istio vs Cilium Service Mesh

| 항목 | Istio | Cilium |
|------|-------|--------|
| 프록시 | Envoy Sidecar | eBPF (커널 레벨) |
| 리소스 오버헤드 | 높음 (Sidecar per Pod) | 낮음 (Sidecar 불필요) |
| L7 기능 | 풍부 | 점진적 확대 중 |
| 성능 | 보통 | 우수 (커널 바이패스) |

</details>

---

## Q70. Helm과 Kustomize를 비교하고, K8s 매니페스트 관리 전략을 설명하시오. (중급)

Helm과 Kustomize의 접근 방식을 비교하고, GitOps와 결합한 매니페스트 관리 전략을 서술하시오.

<details><summary><b>답안 보기</b></summary>

### 1. Helm vs Kustomize 비교

| 항목 | Helm | Kustomize |
|------|------|-----------|
| **접근 방식** | 패키지 매니저(Chart) | 패치 기반 오버레이 |
| **템플릿** | Go 템플릿 (`{{ .Values.xxx }}`) | 순수 YAML (패치/머지) |
| **구조** | Chart = templates + values.yaml | Base + Overlay |
| **버전 관리** | Chart 버전, Release 관리 | Git 브랜치/디렉터리 |
| **학습 곡선** | 높음 (Go 템플릿 문법) | 낮음 (YAML 그대로) |
| **3rd Party** | 풍부한 공개 Chart 생태계 | 직접 작성 필요 |

### 2. Helm Chart 구조

```
my-app/
├── Chart.yaml          # 메타데이터
├── values.yaml         # 기본 설정값
├── values-prod.yaml    # 환경별 오버라이드
└── templates/
    ├── deployment.yaml # {{ .Values.replicas }}
    ├── service.yaml
    └── ingress.yaml
```

```bash
helm install my-app ./my-app -f values-prod.yaml
helm upgrade my-app ./my-app -f values-prod.yaml
helm rollback my-app 1
```

### 3. Kustomize 구조

```
k8s/
├── base/                    # 공통 매니페스트
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   └── service.yaml
└── overlays/
    ├── dev/                 # 개발 환경 패치
    │   ├── kustomization.yaml
    │   └── replicas-patch.yaml
    └── prod/                # 운영 환경 패치
        ├── kustomization.yaml
        └── replicas-patch.yaml
```

```bash
kubectl apply -k overlays/prod/
```

### 4. GitOps와 결합 (ArgoCD)

```
Git Repository (Single Source of Truth)
       ↓ (감시)
┌── ArgoCD ──────────────────────┐
│  Git 상태 vs 클러스터 상태 비교  │
│  차이 감지 시 자동/수동 Sync     │
└──────────────┬─────────────────┘
               ↓
       K8s Cluster에 적용
```

| 조합 | 장점 | 적합 상황 |
|------|------|-----------|
| Helm + ArgoCD | Chart 생태계 활용, 릴리스 관리 | 3rd Party 앱 배포, 복잡한 파라미터화 |
| Kustomize + ArgoCD | 단순하고 투명한 매니페스트 | 자체 앱, 환경별 간단한 차이 관리 |
| Helm + Kustomize | Helm 렌더링 후 Kustomize 패치 | 외부 Chart에 추가 커스터마이징 필요 시 |

</details>

---

## Q71. StatefulSet과 Deployment의 차이를 설명하고, StatefulSet이 필요한 상황을 서술하시오. (중급)

StatefulSet과 Deployment의 동작 차이를 비교하고, StatefulSet이 반드시 필요한 워크로드 유형과 그 이유를 서술하시오.

<details><summary><b>답안 보기</b></summary>

### 1. StatefulSet vs Deployment 비교

| 항목 | Deployment | StatefulSet |
|------|-----------|-------------|
| **Pod 이름** | 랜덤 해시 (`web-5d4f8b7c-abc12`) | 순번 고정 (`db-0`, `db-1`, `db-2`) |
| **생성/삭제 순서** | 병렬(순서 무관) | 순차적(0→1→2 생성, 2→1→0 삭제) |
| **네트워크 ID** | 변경됨(Pod 재생성 시) | Headless Service로 고정 DNS (`db-0.db-svc`) |
| **스토리지** | Pod 삭제 시 PVC 공유 또는 해제 | Pod별 전용 PVC, Pod 삭제해도 유지 |
| **용도** | Stateless 앱(Web, API) | Stateful 앱(DB, Queue, Cache) |

### 2. StatefulSet 네트워크 동작

```yaml
apiVersion: v1
kind: Service
metadata:
  name: db-svc
spec:
  clusterIP: None    # Headless Service
  selector:
    app: db
---
# Pod DNS:
# db-0.db-svc.namespace.svc.cluster.local
# db-1.db-svc.namespace.svc.cluster.local
```

### 3. StatefulSet이 필요한 워크로드

| 워크로드 | 이유 |
|----------|------|
| **DB 클러스터** (PostgreSQL, MySQL) | Primary/Replica 구분, 고유 데이터 볼륨 필요 |
| **Kafka** | 브로커 ID 고정, 파티션-브로커 매핑 유지 |
| **Elasticsearch** | 노드 역할(Master/Data) 구분, 샤드 할당 안정성 |
| **ZooKeeper** | 멤버 ID 기반 쿼럼, 순서 의존 초기화 |
| **Redis Cluster** | 슬롯 할당이 노드 ID에 의존 |

### 4. StatefulSet 업데이트 전략

```yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 2    # index 2 이상만 업데이트 (카나리)
```

- **RollingUpdate**: 역순(N→0)으로 하나씩 업데이트
- **Partition**: 특정 인덱스 이상만 업데이트하여 단계적 롤아웃 가능

</details>

---

## Q72. HPA, VPA, Cluster Autoscaler의 차이와 조합 전략을 설명하시오. (중급)

Kubernetes의 3가지 오토스케일링 메커니즘(HPA, VPA, Cluster Autoscaler)의 차이를 설명하고, 효과적인 조합 전략을 서술하시오.

<details><summary><b>답안 보기</b></summary>

### 1. 3가지 오토스케일링 비교

```
┌───────────────────────────────────────────────┐
│            Cluster Autoscaler (CA)             │
│          노드 수 조정 (인프라 레벨)              │
│  ┌──────────────┐  ┌──────────────┐           │
│  │   Node 1     │  │   Node 2     │  + Node 3 │
│  │ ┌──┐ ┌──┐   │  │ ┌──┐ ┌──┐   │           │
│  │ │P1│ │P2│←HPA│  │ │P3│ │P4│   │           │
│  │ └──┘ └──┘   │  │ └──┘ └──┘   │           │
│  │   ↕ VPA     │  │              │           │
│  └──────────────┘  └──────────────┘           │
└───────────────────────────────────────────────┘
```

| 항목 | HPA | VPA | Cluster Autoscaler |
|------|-----|-----|--------------------|
| **조정 대상** | Pod 수(수평) | Pod 리소스 크기(수직) | 노드 수 |
| **기준 메트릭** | CPU, 메모리, 커스텀 메트릭 | 실제 리소스 사용량 히스토리 | Pending Pod 존재 여부 |
| **적합 워크로드** | Stateless 앱 | 예측 가능한 부하, Stateful 앱 | 클러스터 전체 용량 관리 |
| **주의사항** | 리소스 Request 정확 설정 필요 | HPA와 동시 사용 시 충돌 가능 | 노드 추가에 수 분 소요 |

### 2. HPA 설정 예시

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web-app
  minReplicas: 2
  maxReplicas: 20
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300   # 급격한 축소 방지
```

### 3. 조합 전략

| 전략 | 구성 | 적합 상황 |
|------|------|-----------|
| **HPA + CA** | Pod 수 증가 → 노드 부족 시 CA가 노드 추가 | Stateless 웹 서비스 |
| **VPA + CA** | 리소스 크기 증가 → 노드 부족 시 CA가 노드 추가 | Stateful, 단일 인스턴스 앱 |
| **HPA + VPA** | HPA는 CPU 기준, VPA는 메모리만 조정(충돌 주의) | 제한적 사용 |

### 4. Karpenter (차세대 노드 오토스케일러)

| 항목 | Cluster Autoscaler | Karpenter |
|------|-------------------|-----------|
| 노드 그룹 | ASG 기반, 사전 정의 | 그룹 없이 Pod 요구에 맞춰 직접 프로비저닝 |
| 속도 | 수 분 | 수십 초 |
| 인스턴스 선택 | 고정 타입 | 다양한 타입 자동 선택(Spot, On-Demand 혼합) |
| 통합 | AWS/GCP/Azure | AWS 우선(Azure, GCP 확대 중) |

</details>

---

## Q73. Kubernetes Operator 패턴을 설명하고, 사용 사례를 서술하시오. (고급)

Kubernetes Operator 패턴의 구조(CRD + Custom Controller)와 Reconcile 루프를 설명하고, 대표적인 Operator 사용 사례를 서술하시오.

<details><summary><b>답안 보기</b></summary>

### 1. Operator 패턴 개요

Operator는 **도메인 전문 지식을 코드로 캡슐화**하여 K8s 위에서 복잡한 애플리케이션을 자동 관리하는 패턴이다.

```
┌── Operator = CRD + Custom Controller ──────────────┐
│                                                     │
│  [CRD]                    [Custom Controller]       │
│  사용자 정의 리소스 스펙     Reconcile 루프 실행       │
│  (Desired State)          (Current → Desired 조정)  │
│                                                     │
│  예: PostgresCluster       예: DB 생성, 복제 구성,    │
│      replicas: 3               백업 스케줄 관리       │
└─────────────────────────────────────────────────────┘
```

### 2. CRD (Custom Resource Definition)

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: postgresclusters.postgres-operator.crunchydata.com
spec:
  group: postgres-operator.crunchydata.com
  names:
    kind: PostgresCluster
    plural: postgresclusters
  scope: Namespaced
```

```yaml
# CR (Custom Resource) 사용 예
apiVersion: postgres-operator.crunchydata.com/v1beta1
kind: PostgresCluster
metadata:
  name: my-db
spec:
  postgresVersion: 16
  instances:
  - replicas: 3
    dataVolumeClaimSpec:
      accessModes: [ReadWriteOnce]
      resources:
        requests:
          storage: 100Gi
  backups:
    pgbackrest:
      repos:
      - name: repo1
        schedules:
          full: "0 1 * * 0"    # 매주 일요일 풀 백업
```

### 3. Reconcile 루프

```
                  ┌───────────────┐
           ┌─────│  Watch(감시)   │←────────┐
           │     └───────────────┘          │
           ↓                                │
    ┌──────────────┐                        │
    │ Event 감지    │                        │
    │ (Create/     │                        │
    │  Update/     │                        │
    │  Delete)     │                        │
    └──────┬───────┘                        │
           ↓                                │
    ┌──────────────┐     ┌──────────────┐   │
    │  Reconcile() │────→│ 상태 비교     │   │
    │  함수 호출    │     │ Desired vs   │   │
    └──────────────┘     │ Current      │   │
                         └──────┬───────┘   │
                                ↓           │
                         ┌──────────────┐   │
                         │ 조정 작업     │───┘
                         │ (생성/수정/   │
                         │  삭제/스케일) │
                         └──────────────┘
```

### 4. 대표 Operator 사례

| Operator | 관리 대상 | 자동화 기능 |
|----------|-----------|-------------|
| **CloudNativePG** | PostgreSQL 클러스터 | HA 페일오버, 백업/복구, 롤링 업데이트 |
| **Strimzi** | Apache Kafka | 브로커 관리, 토픽 생성, 사용자 인증 |
| **cert-manager** | TLS 인증서 | Let's Encrypt 자동 발급·갱신 |
| **Prometheus Operator** | 모니터링 스택 | ServiceMonitor CRD로 스크래핑 자동 설정 |
| **ArgoCD** | GitOps 배포 | Git 상태와 클러스터 동기화 |

### 5. Operator 성숙도 모델 (Capability Level)

| Level | 설명 | 예시 |
|-------|------|------|
| 1 - Basic Install | 자동 설치 | Helm 대체 수준 |
| 2 - Seamless Upgrades | 자동 업그레이드 | 버전 마이그레이션 |
| 3 - Full Lifecycle | 백업/복구 | 스토리지 관리 |
| 4 - Deep Insights | 메트릭·알림 통합 | 모니터링 자동 구성 |
| 5 - Auto Pilot | 자동 튜닝·자가 치유 | 완전 자동 운영 |

</details>

---

## Q74. Kubernetes 보안 강화(Pod Security, RBAC, NetworkPolicy)를 종합적으로 설명하시오. (고급)

K8s 보안을 RBAC, Pod Security Standards, NetworkPolicy, Secret 관리, 이미지 보안, 런타임 보안 관점에서 종합적으로 설명하시오.

<details><summary><b>답안 보기</b></summary>

### 1. K8s 보안 계층

```
┌─ 클러스터 보안 ────────────────────────────────────┐
│ ┌─ 인증/인가 ─────────────────────────────────────┐│
│ │  API Server → 인증(AuthN) → 인가(AuthZ/RBAC)   ││
│ │  → Admission Control                            ││
│ └─────────────────────────────────────────────────┘│
│ ┌─ 워크로드 보안 ─────────────────────────────────┐│
│ │  Pod Security Standards / SecurityContext        ││
│ └─────────────────────────────────────────────────┘│
│ ┌─ 네트워크 보안 ─────────────────────────────────┐│
│ │  NetworkPolicy / Service Mesh mTLS              ││
│ └─────────────────────────────────────────────────┘│
│ ┌─ 데이터 보안 ───────────────────────────────────┐│
│ │  Secret 관리 / etcd 암호화 / Sealed Secrets     ││
│ └─────────────────────────────────────────────────┘│
│ ┌─ 런타임 보안 ───────────────────────────────────┐│
│ │  이미지 스캐닝 / Falco / OPA Gatekeeper         ││
│ └─────────────────────────────────────────────────┘│
└────────────────────────────────────────────────────┘
```

### 2. RBAC (Role-Based Access Control)

```yaml
# Role: 네임스페이스 내 권한 정의
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  namespace: production
  name: pod-reader
rules:
- apiGroups: [""]
  resources: ["pods"]
  verbs: ["get", "list", "watch"]
---
# RoleBinding: 사용자/그룹에 Role 할당
kind: RoleBinding
metadata:
  namespace: production
  name: read-pods
subjects:
- kind: ServiceAccount
  name: monitoring-sa
roleRef:
  kind: Role
  name: pod-reader
```

| 리소스 | 범위 | 용도 |
|--------|------|------|
| Role / RoleBinding | 네임스페이스 | 특정 NS 내 권한 |
| ClusterRole / ClusterRoleBinding | 클러스터 전체 | 노드, PV 등 전역 리소스 |

### 3. Pod Security Standards (PSS)

| 수준 | 설명 | 제한 사항 |
|------|------|-----------|
| **Privileged** | 제한 없음 | 시스템 컴포넌트용 |
| **Baseline** | 기본 보안 | hostNetwork, hostPID 차단 |
| **Restricted** | 강화 보안 | root 실행 차단, 읽기 전용 rootFS, 권한 상승 차단 |

```yaml
# SecurityContext 설정 예시
securityContext:
  runAsNonRoot: true
  runAsUser: 1000
  readOnlyRootFilesystem: true
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
```

### 4. NetworkPolicy

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: ["Ingress", "Egress"]
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: frontend
    ports:
    - port: 8080
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: database
    ports:
    - port: 5432
```

- **기본 정책**: NetworkPolicy가 없으면 모든 트래픽 허용(Allow All)
- **Zero Trust**: 기본 Deny 정책 + 필요한 통신만 명시적 허용

### 5. Secret 관리

| 방식 | 설명 |
|------|------|
| K8s Secret | Base64 인코딩(암호화 아님). etcd 암호화 필수 |
| **Sealed Secrets** | 암호화된 Secret을 Git에 저장 가능 |
| **External Secrets Operator** | AWS Secrets Manager, Vault 등 외부 저장소 연동 |
| **HashiCorp Vault** | 동적 시크릿, 자동 로테이션, 감사 로그 |

### 6. 이미지 보안 및 런타임 보안

| 영역 | 도구 | 역할 |
|------|------|------|
| **이미지 스캐닝** | Trivy, Grype | CVE 취약점 탐지 |
| **이미지 서명** | Cosign (Sigstore) | 이미지 무결성 검증 |
| **어드미션 제어** | OPA Gatekeeper, Kyverno | 정책 위반 리소스 배포 차단 |
| **런타임 탐지** | Falco | 비정상 시스템 콜 실시간 탐지(컨테이너 쉘 접속, 파일 변조 등) |

</details>

---

## Q75. Kubernetes 클러스터 업그레이드 전략을 설명하시오. (고급)

K8s 클러스터 업그레이드의 두 가지 전략(In-Place Rolling, Blue/Green)을 비교하고, 업그레이드 시 고려사항(API Deprecation, Addon 호환성, PDB)을 종합적으로 서술하시오.

<details><summary><b>답안 보기</b></summary>

### 1. 업그레이드 전략 비교

| 항목 | In-Place (Rolling) | Blue/Green |
|------|-------------------|------------|
| **방식** | 기존 클러스터에서 노드를 순차 교체 | 새 클러스터 구축 후 트래픽 전환 |
| **다운타임** | 최소(Pod 이동 발생) | 제로(DNS/LB 전환) |
| **롤백** | 어려움(이전 버전 노드 재구성) | 쉬움(이전 클러스터로 전환) |
| **비용** | 낮음(기존 인프라 활용) | 높음(2배 인프라 필요) |
| **복잡도** | 낮음 | 높음(상태 마이그레이션) |

### 2. In-Place Rolling 업그레이드 절차

```
[1단계] Control Plane 업그레이드
  etcd → API Server → Controller Manager → Scheduler
  (한 마이너 버전씩, 예: 1.28 → 1.29)

[2단계] Worker Node 순차 업그레이드
  Node 1: cordon → drain → upgrade → uncordon
  Node 2: cordon → drain → upgrade → uncordon
  Node 3: cordon → drain → upgrade → uncordon

[3단계] Addon 업그레이드
  CoreDNS, CNI, Ingress Controller 등
```

```bash
# 노드 업그레이드 절차
kubectl cordon node-1          # 새 Pod 스케줄링 차단
kubectl drain node-1 \
  --ignore-daemonsets \
  --delete-emptydir-data       # 기존 Pod 축출
# (OS/kubelet 업그레이드 수행)
kubectl uncordon node-1        # 스케줄링 재개
```

### 3. Blue/Green 클러스터 업그레이드

```
┌── Blue (v1.28) ──┐     ┌── Green (v1.29) ──┐
│  현재 운영 중      │     │  새 버전으로 구축   │
│  ← 트래픽         │     │                    │
└──────────────────┘     └──────────────────┘
         ↓ 검증 완료 후 전환
┌── Blue (v1.28) ──┐     ┌── Green (v1.29) ──┐
│  (대기/삭제)      │     │  ← 트래픽          │
└──────────────────┘     └──────────────────┘
```

### 4. 업그레이드 시 핵심 고려사항

#### API Deprecation

```bash
# 사용 중인 deprecated API 확인
kubectl get --raw /metrics | grep apiserver_requested_deprecated_apis

# 도구 활용
pluto detect-helm    # Helm 릴리스에서 deprecated API 탐지
kubent               # 클러스터 내 deprecated API 사용 스캔
```

- K8s는 GA 후 최소 2개 마이너 버전 동안 API 유지
- **v1beta1 → v1 마이그레이션**은 업그레이드 전 필수 완료

#### Addon 호환성

| Addon | 확인 사항 |
|-------|-----------|
| CNI (Calico, Cilium) | K8s 버전별 지원 매트릭스 확인 |
| Ingress Controller | API 버전 호환(networking.k8s.io/v1) |
| CSI Driver | 스토리지 연동 정상 동작 확인 |
| 모니터링 (Prometheus) | 메트릭 엔드포인트 변경 여부 |

#### PDB (PodDisruptionBudget)

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
spec:
  minAvailable: 2          # 최소 2개 Pod 유지
  # 또는 maxUnavailable: 1  # 최대 1개 Pod 중단 허용
  selector:
    matchLabels:
      app: web
```

- PDB는 `kubectl drain` 시 Pod 축출을 제한하여 서비스 가용성 보장
- PDB가 없으면 drain 시 모든 Pod가 동시에 종료될 수 있음

### 5. 업그레이드 체크리스트

```
□ 현재 버전 + 1 마이너 버전으로만 업그레이드 (1.28→1.29, 점프 금지)
□ Deprecated API 사용 여부 확인 (pluto, kubent)
□ etcd 백업 완료
□ Addon/Operator 호환성 매트릭스 확인
□ PDB 설정 확인 (drain 시 서비스 보호)
□ 스테이징 환경에서 사전 검증
□ 롤백 계획 수립
□ 업그레이드 후 Smoke Test 수행
```

</details>
