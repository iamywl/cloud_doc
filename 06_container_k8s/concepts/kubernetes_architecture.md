# Kubernetes 아키텍처

## 등장 배경

Docker가 단일 서버에서 컨테이너를 실행하는 문제를 해결했지만, 수십~수천 대의 서버에서 수백 개의 컨테이너를 운영하려면 새로운 문제가 발생했다:

- 어떤 서버에 컨테이너를 배치할 것인가? (스케줄링)
- 컨테이너가 죽으면 누가 다시 시작하는가? (자가 치유)
- 서버 추가/제거 시 컨테이너를 어떻게 재배치하는가? (오케스트레이션)
- 여러 서버에 걸친 컨테이너 간 네트워크를 어떻게 구성하는가?

Google은 내부적으로 **Borg**라는 컨테이너 오케스트레이션 시스템을 10년 이상 운영하며 이 문제들을 해결해왔다. 2014년 Google은 Borg의 설계 경험을 바탕으로 **Kubernetes(K8s)** 를 오픈소스로 공개했고, 2015년 CNCF(Cloud Native Computing Foundation)에 기증했다. Kubernetes는 "원하는 상태(Desired State)를 선언하면, 시스템이 자동으로 현재 상태를 맞춰가는" **선언적 오케스트레이션** 모델을 채택하여 대규모 컨테이너 운영을 자동화했다.

---

## 1. 전체 구조

```
┌──────────────── Control Plane ─────────────────┐
│ ┌───────────┐ ┌──────┐ ┌──────────┐ ┌────────┐│
│ │API Server │ │ etcd │ │Scheduler │ │Ctrl Mgr││
│ │(진입점)   │←→│(저장)│ │(배치결정)│ │(상태유지)│
│ └─────┬─────┘ └──────┘ └──────────┘ └────────┘│
└───────┼────────────────────────────────────────┘
        │ kubelet 통신
┌───────┼──────── Worker Node 1 ─────────────────┐
│ ┌─────┴─────┐ ┌──────────┐ ┌─────────────────┐│
│ │  kubelet  │ │kube-proxy│ │Container Runtime││
│ │(Pod 관리) │ │(네트워크)│ │  (containerd)   ││
│ └───────────┘ └──────────┘ └─────────────────┘│
│ ┌──────┐ ┌──────┐ ┌──────┐                    │
│ │ Pod  │ │ Pod  │ │ Pod  │                    │
│ └──────┘ └──────┘ └──────┘                    │
└────────────────────────────────────────────────┘
```

**Control Plane**: 클러스터의 두뇌. 모든 의사 결정(스케줄링, 상태 조정, 인증/인가)을 수행하는 구성 요소 집합이다.

**Worker Node**: 실제로 컨테이너(Pod)가 실행되는 서버이다.

---

## 2. Control Plane 구성 요소

### API Server

**API Server**: 클러스터 내 모든 구성 요소와 외부 사용자(kubectl)가 통신하는 **유일한 진입점**이다. RESTful API를 제공하며, etcd에 대한 유일한 접근점이다.

- **모든 통신의 중심점**: kubectl, kubelet, 컨트롤러 모두 API Server 경유
- 요청 처리 파이프라인: **인증(AuthN) → 인가(AuthZ) → Admission Control**
  - **인증(AuthN, Authentication)**: 요청자가 누구인지 확인 (인증서, 토큰, OIDC 등)
  - **인가(AuthZ, Authorization)**: 요청자가 해당 작업을 할 권한이 있는지 확인 (RBAC)
  - **Admission Control**: 요청 내용이 정책에 맞는지 검증/변경 (예: 리소스 제한 강제, default 값 주입)
- 수평 확장 가능 (다중 인스턴스). 각 인스턴스는 stateless이며, etcd만 공유 스토리지로 사용

### etcd

**etcd**: 분산 Key-Value 스토어로, 클러스터의 **모든 상태 데이터**(Deployment 정의, Pod 목록, ConfigMap 등)를 저장한다.

- **Raft 합의 알고리즘**으로 일관성 보장
- Watch 기능으로 변경 감지 — 특정 키가 변경되면 API Server에 즉시 알림
- **홀수 개 노드** 운영 (3개 또는 5개, 과반수 합의)
- 정기 백업 필수 (etcd snapshot)

#### Raft 합의 알고리즘의 동작 원리

**Raft**: 분산 시스템에서 여러 노드가 동일한 데이터 상태를 유지하도록 보장하는 합의 알고리즘이다. etcd가 3개 또는 5개 노드를 사용하는 이유는 Raft의 **쿼럼(Quorum)** 메커니즘 때문이다.

**쿼럼(Quorum)**: 데이터 쓰기가 성공으로 인정되기 위해 동의해야 하는 최소 노드 수. `(N/2)+1`로 계산된다.

| 노드 수 | 쿼럼 (과반수) | 허용 가능한 장애 노드 수 |
|---------|--------------|----------------------|
| 3 | 2 | 1대 장애까지 정상 동작 |
| 5 | 3 | 2대 장애까지 정상 동작 |
| 7 | 4 | 3대 장애까지 정상 동작 |

**왜 홀수인가**: 짝수 노드(예: 4개)는 쿼럼이 3이므로 장애 허용이 1대뿐이다. 3개 노드와 같은 내결함성인데 비용만 더 들기 때문에 홀수가 효율적이다.

**Raft 투표 과정**:

```
1. Leader Election (리더 선출):
   - 모든 노드는 Follower로 시작
   - 일정 시간(election timeout, 150~300ms) 동안 Leader의 heartbeat가 없으면
     Follower가 Candidate로 전환하여 다른 노드에 투표 요청
   - 과반수(쿼럼) 득표 시 Leader로 확정

2. Log Replication (로그 복제):
   - 클라이언트 쓰기 요청 → Leader가 수신
   - Leader가 로그 엔트리를 Follower들에게 전파
   - 과반수 Follower가 로그 확인 응답 → Leader가 커밋 확정
   - 커밋된 데이터만 클라이언트에 응답

3. Safety (안전성):
   - 네트워크 분할(split brain) 시에도 하나의 파티션만 쿼럼을 충족하므로
     데이터 불일치가 발생하지 않음
```

이 메커니즘 덕분에 etcd 3노드 클러스터에서 1대가 죽어도 나머지 2대가 쿼럼을 형성하여 클러스터가 정상 동작한다. 하지만 2대가 동시에 죽으면 쿼럼(2)을 충족하지 못해 쓰기가 불가능해지고, 클러스터 전체가 읽기 전용 상태가 된다.

### Scheduler

**Scheduler**: 새로 생성된 Pod를 어떤 Worker Node에 배치할지 결정하는 구성 요소이다.

Pod를 최적의 노드에 배치하는 2단계 프로세스:

```
1. 필터링 (Filtering): 배치 불가 노드 제외
   - 리소스 부족 노드
   - Taint가 있고 Toleration이 없는 노드
   - NodeAffinity 불일치 노드

2. 스코어링 (Scoring): 후보 노드 순위
   - 리소스 균형 분배
   - Pod Anti-Affinity 만족도
   - 데이터 지역성
```

#### Scheduler 스코어링 계산 예시

스코어링은 여러 플러그인이 각각 0~100점을 부여하고, 가중치를 곱해 합산한다.

**예시**: Pod가 CPU 500m, 메모리 256Mi를 요청. 후보 노드 A, B, C가 필터링을 통과한 상황.

| 스코어링 플러그인 | 가중치 | 노드 A | 노드 B | 노드 C |
|-------------------|--------|--------|--------|--------|
| **LeastRequestedPriority** (리소스 여유) | 1 | 70점 (CPU 30% 사용중) | 50점 (CPU 50% 사용중) | 90점 (CPU 10% 사용중) |
| **BalancedResourceAllocation** (CPU/메모리 균형) | 1 | 80점 (CPU/메모리 비율 유사) | 40점 (CPU 높고 메모리 낮음) | 60점 (약간 불균형) |
| **InterPodAntiAffinity** (같은 앱 분산) | 2 | 100점 (같은 앱 없음) | 0점 (같은 앱 3개) | 50점 (같은 앱 1개) |

최종 점수:
- 노드 A: 70×1 + 80×1 + 100×2 = **350점** (선택)
- 노드 B: 50×1 + 40×1 + 0×2 = **90점**
- 노드 C: 90×1 + 60×1 + 50×2 = **250점**

이 예시에서 노드 A가 최고점이므로 Pod는 노드 A에 배치된다. 스코어링 플러그인과 가중치는 Scheduler Configuration에서 커스터마이징할 수 있다.

### Controller Manager

**Controller Manager**: 여러 컨트롤러를 하나의 프로세스로 실행하는 구성 요소이다. 각 컨트롤러는 **Desired State(원하는 상태)와 Current State(현재 상태)의 차이를 감지하고 자동으로 조정**한다.

| 컨트롤러 | 역할 |
|----------|------|
| ReplicaSet | Pod 수를 원하는 상태로 유지 |
| Node | 노드 상태 모니터링, 비정상 노드 처리 |
| Job | 일회성 작업 완료 보장 |
| Endpoint | Service와 Pod 매핑 관리 |
| ServiceAccount | 네임스페이스별 기본 SA 생성 |

---

## 3. Worker Node 구성 요소

### kubelet

**kubelet**: 각 Worker Node에서 실행되며, API Server로부터 PodSpec(Pod의 정의)을 수신하여 컨테이너를 실행하고 상태를 보고하는 에이전트이다.

- 노드에서 **Pod 라이프사이클 관리**
- API Server에서 PodSpec 수신 → 컨테이너 실행/상태 보고
- **Liveness Probe**: 컨테이너 정상 동작 여부 (실패 시 재시작)
- **Readiness Probe**: 트래픽 수신 준비 여부 (실패 시 Service에서 제외)
- **Startup Probe**: 초기 시작 시간이 긴 컨테이너용

### kube-proxy

**kube-proxy**: Service 오브젝트의 네트워크 규칙을 각 노드에 구현하는 구성 요소이다. 클라이언트가 Service의 가상 IP로 요청하면, kube-proxy가 설정한 규칙에 따라 실제 Pod로 트래픽이 라우팅된다.

- **Service의 네트워크 규칙** 관리
- iptables 또는 IPVS 모드로 트래픽 라우팅
- ClusterIP, NodePort, LoadBalancer 구현

#### iptables 모드 vs IPVS 모드 — 선택 기준

| 항목 | iptables 모드 | IPVS 모드 |
|------|--------------|-----------|
| 동작 방식 | 패킷이 iptables 규칙 체인을 **순차적으로** 매칭 | 커널의 IPVS(IP Virtual Server) 해시 테이블에서 **O(1)** 매칭 |
| Service 당 규칙 수 | Service N개 × Backend Pod M개의 규칙 생성 | 해시 테이블 엔트리로 관리 |
| 규칙 업데이트 | 전체 iptables 규칙을 재작성 (Service 추가 시 모든 체인 업데이트) | 변경된 엔트리만 업데이트 |
| 성능 | Service 수 1,000개 이하에서 적합 | Service 수 1,000개 이상 시 권장 |
| 로드밸런싱 알고리즘 | 랜덤 (확률 기반) | rr(라운드 로빈), lc(최소 연결), sh(소스 해시) 등 선택 가능 |

**선택 기준**: 대부분의 클러스터(Service 수백 개 이하)에서는 iptables 모드로 충분하다. Service가 1,000개를 넘거나, 연결 기반 로드밸런싱(최소 연결 등)이 필요하면 IPVS 모드로 전환한다. IPVS 모드는 `kube-proxy --proxy-mode=ipvs`로 설정한다.

### Container Runtime

**Container Runtime**: kubelet이 컨테이너를 생성/삭제하기 위해 호출하는 소프트웨어이다.

- **containerd**: Docker에서 분리된 표준 런타임 (K8s 기본)
- **CRI-O**: K8s 전용 경량 런타임
- CRI(Container Runtime Interface) 표준 준수. CRI는 kubelet과 컨테이너 런타임 사이의 gRPC 인터페이스로, 런타임 구현을 교체할 수 있게 한다.

---

## 4. 선언적 모델 (Declarative Model)

### 왜 선언적 모델인가

명령형(Imperative) 방식("이 서버에 nginx를 3개 실행해라")은 현재 상태를 추적해야 하고, 중간에 실패하면 일부만 적용되는 문제가 있다. 선언적(Declarative) 방식은 "nginx가 3개 실행되어야 한다"라고 원하는 상태만 기술하면, 시스템이 현재 상태와의 차이를 자동으로 파악하고 조정한다.

```yaml
# "무엇이 되어야 하는지" 정의
apiVersion: apps/v1
kind: Deployment
spec:
  replicas: 3          # 3개 Pod 유지
  template:
    spec:
      containers:
      - name: web
        image: nginx:1.25
        resources:
          requests:
            cpu: "500m"
            memory: "256Mi"
```

### Reconciliation Loop

**Reconciliation Loop(조정 루프)**: K8s의 핵심 동작 원리. 각 컨트롤러가 끊임없이 "원하는 상태"와 "현재 상태"를 비교하고, 차이가 있으면 자동으로 조정하는 무한 루프이다.

```
Desired State (YAML) ←── 비교 ──→ Current State (실제)
                          │
                    차이 발견 시
                          ↓
                   자동 조정 (Reconcile)
                   - Pod 부족 → 생성
                   - Pod 과잉 → 삭제
                   - 이미지 변경 → 롤링 업데이트
```

**핵심 철학**:
- **자가 치유**: Pod 장애 시 자동 재생성
- **멱등성(Idempotency)**: 같은 YAML을 여러 번 적용해도 동일 결과. 멱등성이란 동일한 연산을 여러 번 수행해도 결과가 달라지지 않는 성질이다.
- **GitOps 친화**: YAML을 Git으로 버전 관리 가능

---

## 5. 클러스터 통신 흐름

`kubectl apply`로 Deployment를 생성할 때의 전체 흐름:

```
1. kubectl apply → API Server (YAML 전송)
2. API Server → 인증/인가/Admission Control 통과
3. API Server → etcd (Deployment, ReplicaSet, Pod 상태 저장)
4. Scheduler → API Server를 Watch하다 Unscheduled Pod 감지
5. Scheduler → 필터링/스코어링 후 노드 선택 → API Server에 바인딩 결과 기록
6. kubelet → API Server를 Watch하다 자신의 노드에 배정된 Pod 감지
7. kubelet → containerd에 컨테이너 생성 요청
8. containerd → runc로 실제 컨테이너 프로세스 시작
9. kube-proxy → Service의 네트워크 규칙 설정
10. Controller Manager → 지속적으로 Desired vs Current State 모니터링
```

---

## 6. 고가용성 Control Plane

### 왜 HA 구성이 필요한가

Control Plane이 단일 노드에서 실행되면, 해당 노드 장애 시 새 Pod 생성, 스케줄링, 상태 조정이 모두 불가능해진다. 이미 실행 중인 Pod는 계속 동작하지만, 장애 복구나 스케일링이 불가능해진다.

```
프로덕션 HA 구성:
- API Server: 3개 인스턴스 + Load Balancer (stateless이므로 수평 확장)
- etcd: 3~5개 노드 클러스터 (Raft 합의)
- Scheduler: Leader Election (1개만 활성, 나머지 대기)
- Controller Manager: Leader Election (1개만 활성, 나머지 대기)
```

**Leader Election**: Scheduler와 Controller Manager는 여러 인스턴스가 동시에 동작하면 충돌이 발생한다(예: 같은 Pod를 두 번 생성). 이를 방지하기 위해 하나의 리더만 활성화하고, 리더가 죽으면 다른 인스턴스가 자동으로 리더 역할을 인수한다.

관리형 K8s(EKS/GKE/AKS)에서는 Control Plane HA를 **자동으로 제공**한다.

---

## 7. 클라우드별 관리형 K8s 서비스

| 항목 | AWS EKS | GCP GKE | Azure AKS |
|------|---------|---------|-----------|
| Control Plane 비용 | $0.10/hr (~$73/월) | 무료 (Standard) / $0.10/hr (Enterprise) | 무료 |
| Auto Mode | EKS Auto Mode | GKE Autopilot | AKS Automatic |
| 노드 자동 관리 | Karpenter / Managed Node Groups | Node Auto-provisioning | Node Autoprovision |
| 최대 노드 | 5,000 | 15,000 | 5,000 |
| 최대 Pod/노드 | 110 (VPC CNI) | 110 | 250 |

비용 정보 출처: 각 클라우드 공식 가격 페이지 (2025년 기준). EKS는 2024년 6월부터 Extended Support 비용이 추가되었으며, GKE Standard 모드는 2025년 기준 무료이나 Enterprise 모드에는 관리비가 부과된다.

### 실무 팁

- etcd 백업은 관리형 서비스(EKS/GKE)에서 자동 처리되나, 자체 클러스터 운영 시 6시간 간격 스냅샷 필수
- API Server 요청 지연이 높아지면 etcd 디스크 I/O가 원인인 경우가 많음 (SSD 사용 권장, etcd 공식 문서는 99th 백분위 fsync 지연 10ms 이하를 권장)
- 프로덕션 클러스터는 최소 3개 AZ에 걸쳐 Worker Node를 분산 배치

---

## 참고문헌 (References)

- [Kubernetes Official Documentation](https://kubernetes.io/docs/concepts/overview/)
- [Kubernetes Components](https://kubernetes.io/docs/concepts/overview/components/)
- [Amazon EKS Documentation](https://docs.aws.amazon.com/eks/latest/userguide/what-is-eks.html)
- [Google Kubernetes Engine Documentation](https://cloud.google.com/kubernetes-engine/docs/concepts/kubernetes-engine-overview)
- [Azure Kubernetes Service Documentation](https://learn.microsoft.com/en-us/azure/aks/intro-kubernetes)
- [Raft Consensus Algorithm - Diego Ongaro, John Ousterhout (Stanford)](https://raft.github.io/)
- [etcd Hardware Recommendations](https://etcd.io/docs/v3.5/op-guide/hardware/)
- [Large-scale cluster management at Google with Borg (EuroSys 2015)](https://research.google/pubs/pub43438/)
