# 컨테이너/K8s - 중급 문제

> 스케줄링, 네트워킹, 오토스케일링, 스토리지, 매니페스트 관리

---

### Q1. K8s 스케줄링 메커니즘(Node Affinity, Taint/Toleration, Pod Anti-Affinity)을 설명하시오. `중급`

**키워드**: 노드 선택, 전용 노드, HA 분산, Topology Spread

<details><summary>답안 보기</summary>

#### 왜 기본 스케줄링만으로 부족한가

기본 Scheduler는 리소스 여유가 있는 노드에 Pod를 배치한다. 그러나 실무에서는 "GPU 노드에만 ML Pod를 배치", "DB 전용 노드에는 DB Pod만 허용", "같은 앱의 Pod를 서로 다른 AZ에 분산" 같은 세밀한 제어가 필요하다.

| 메커니즘 | 핵심 질문 | 사용 사례 | 동작 방식 |
|----------|-----------|-----------|-----------|
| **Node Affinity** | Pod가 어디에 가야 하나? | GPU 노드에 ML Pod | 노드의 레이블을 조건으로 배치 가능 노드를 제한 |
| **Taint/Toleration** | 노드가 누구를 받을 것인가? | DB 전용 노드 격리 | 노드에 Taint(오염)를 설정하면, 해당 Toleration(허용)이 있는 Pod만 배치 가능 |
| **Pod Anti-Affinity** | 같은 Pod끼리 떨어져야 하나? | AZ 분산 배치 (HA) | 같은 레이블의 Pod가 이미 있는 노드/AZ를 피하여 배치 |
| **Topology Spread** | 전체적으로 균등 분배되었나? | 존 간 균형 분산 | maxSkew 값으로 토폴로지 간 Pod 수 차이의 최대값을 제한 |

**실무 조합 예시** (DB Pod):
- Node Affinity: SSD 노드에만 배치 (`disktype: ssd` 레이블)
- Taint/Toleration: `app=db:NoSchedule` (DB 전용 노드에 다른 Pod 배치 차단)
- Pod Anti-Affinity: 다른 AZ에 분산 배치 (`topologyKey: topology.kubernetes.io/zone`)

```yaml
# Taint 설정: 노드에 오염(Taint)을 추가
kubectl taint nodes db-node-1 app=db:NoSchedule

# Toleration: 이 Pod만 해당 Taint를 허용
tolerations:
- key: "app"
  operator: "Equal"
  value: "db"
  effect: "NoSchedule"
```

**Taint Effect 종류**:
- `NoSchedule`: Toleration 없는 새 Pod 배치 차단 (기존 Pod 유지)
- `NoExecute`: Toleration 없는 기존 Pod도 축출
- `PreferNoSchedule`: 가능하면 배치하지 않되, 다른 노드가 없으면 허용

</details>

---

### Q2. K8s 네트워킹 모델과 CNI를 설명하시오. `중급`

**키워드**: Flat Network, Calico, Cilium, eBPF, NetworkPolicy

<details><summary>답안 보기</summary>

#### 왜 K8s가 독자적인 네트워킹 모델을 정의했는가

Docker의 기본 네트워킹은 단일 호스트 내에서만 동작하며, 다중 호스트 통신에는 포트 매핑과 NAT가 필요했다. K8s는 "모든 Pod가 NAT 없이 고유 IP로 직접 통신 가능"이라는 단순한 모델을 정의하여, 애플리케이션이 네트워크 위치를 신경 쓰지 않게 했다.

이를 구현하는 **CNI(Container Network Interface)** 비교:

| CNI | 방식 | 특징 | 적합 환경 |
|-----|------|------|-----------|
| **Calico** | BGP L3 라우팅 | 고성능, 강력한 NetworkPolicy | 온프레미스, 대규모 |
| **Cilium** | eBPF 커널 레벨 | kube-proxy 대체, L7 가시성 | 최신 클러스터, 보안 중시 |
| **Flannel** | VXLAN 오버레이 | 단순, 경량, **NetworkPolicy 미지원** | 소규모, 학습용 |
| **AWS VPC CNI** | VPC 네이티브 | Pod에 VPC IP 할당 (EKS) | EKS 환경 |

#### Cilium eBPF가 iptables보다 빠른 이유

**eBPF(Extended Berkeley Packet Filter)**: Linux 커널 내부에서 사용자 정의 프로그램을 안전하게 실행하는 기술이다.

```
기존 kube-proxy + iptables:
  패킷 → iptables 규칙 체인을 위에서 아래로 순차 매칭
  Service 100개 × Backend Pod 10개 = 약 1,000개 규칙을 순서대로 검사
  → 시간 복잡도 O(n), 규칙이 많을수록 지연 증가
  → 규칙 업데이트 시 전체 iptables 테이블을 재작성

Cilium eBPF:
  패킷 → 커널 eBPF 해시 맵(hash map)에서 즉시 매칭
  Service ClusterIP+포트를 키로, 백엔드 Pod 목록을 값으로 저장
  → 시간 복잡도 O(1), Service 수에 무관하게 일정한 성능
  → 변경된 엔트리만 업데이트
```

**iptables → IPVS/Cilium 전환 기준**: Service 수 1,000개 이하에서는 iptables로 충분. 1,000개 초과 시 IPVS 모드 또는 Cilium으로 전환 검토.

**NetworkPolicy**: Pod 간 통신을 제어하는 방화벽 규칙. Default Deny(모든 통신 차단) + 필요한 통신만 화이트리스트로 허용하는 방식이 권장된다. **Flannel은 NetworkPolicy를 지원하지 않으므로** 보안이 필요하면 Calico/Cilium을 사용해야 한다.

</details>

---

### Q3. HPA, VPA, Cluster Autoscaler의 차이와 적용 방안을 설명하시오. `중급`

**키워드**: 수평/수직 스케일링, Metrics Server, Karpenter

<details><summary>답안 보기</summary>

#### 왜 3가지 레벨의 오토스케일링이 필요한가

트래픽 급증 시 Pod만 늘려도 노드에 빈 자리가 없으면 Pending 상태가 된다. Pod 레벨(HPA/VPA)과 클러스터 레벨(CA/Karpenter) 오토스케일링이 함께 동작해야 한다.

| 레이어 | 도구 | 조정 대상 | 기준 | 반응 시간 |
|--------|------|-----------|------|-----------|
| **Pod 수평** | HPA | Pod 수 | CPU, 메모리, 커스텀 메트릭 | 15~30초 |
| **Pod 수직** | VPA | Pod 리소스 Request/Limit | 사용량 히스토리 | Pod 재시작 필요 |
| **클러스터** | CA/Karpenter | 노드 수 | Pending Pod 발생 | CA: 30~60초, Karpenter: 수십 초 |

**HPA 스케일링 공식**:
```
desiredReplicas = ceil(currentReplicas × (currentMetricValue / desiredMetricValue))
```
예: 현재 3개 Pod, 평균 CPU 80%, 목표 60%이면: `ceil(3 × (80/60)) = ceil(4.0) = 4개`

**VPA 모드**: Off(추천만), Initial(새 Pod만), Auto(재시작 포함)

#### HPA와 VPA 동시 사용 시 충돌 문제와 해결

**같은 메트릭(CPU)으로 HPA+VPA를 동시 사용하면 충돌**한다:
- HPA가 Pod를 늘리면 Pod당 CPU 사용률이 떨어짐
- VPA가 "CPU를 적게 쓰니 Request를 줄이자"라고 판단
- Request가 줄면 사용률이 올라가 HPA가 다시 반응 → 피드백 루프

**권장 조합**:

| 조합 | HPA 메트릭 | VPA 역할 | 적합 상황 |
|------|-----------|----------|-----------|
| HPA만 (일반) | CPU/메모리 | 사용 안 함 | 일반 Stateless 앱 |
| HPA + VPA (이상적) | **커스텀 메트릭** (RPS, 큐 길이) | CPU/메모리 자동 조정 | 트래픽 기반 스케일링 |
| HPA + VPA Off | CPU/메모리 | **추천값만 참고** | 리소스 Request 적정화 |

**Karpenter vs Cluster Autoscaler**: Karpenter는 Node Group 없이 Pod 요구사항을 직접 분석하여 최적 인스턴스를 수십 초 내에 프로비저닝. Consolidation으로 유휴 노드를 자동 제거하여 비용 최적화.

</details>

---

### Q4. StatefulSet과 Deployment의 차이와 적합한 사용 사례를 설명하시오. `중급`

**키워드**: 고유 ID, Headless Service, Pod별 PVC, 순차 생성

<details><summary>답안 보기</summary>

#### 왜 Deployment만으로 부족한가

Deployment의 Pod는 모두 동일하고 교체 가능(fungible)하다. DB 클러스터처럼 각 인스턴스가 **고유한 ID, 전용 저장소, 고정된 네트워크 주소**를 가져야 하는 워크로드에는 StatefulSet이 필요하다.

| 구분 | Deployment | StatefulSet |
|------|------------|-------------|
| Pod 이름 | 랜덤 (web-abc123) | 순서 (web-0, web-1) |
| 네트워크 ID | Pod 재생성 시 변경됨 | **Headless Service**로 고정 (web-0.svc.ns.svc.cluster.local) |
| 스토리지 | 공유 PVC (또는 PVC 없음) | **Pod별 전용 PVC** (volumeClaimTemplates) |
| 생성/삭제 | 병렬 | 순차 (0→1→2 생성, 2→1→0 삭제) |
| 교체 가능성 | 동일 취급 (어떤 Pod든 같음) | 각각 고유 (Primary, Replica 구분) |

**Headless Service**: `clusterIP: None`으로 설정한 Service. 가상 IP 없이 DNS 쿼리 시 개별 Pod IP를 직접 반환한다. `web-0.web-headless.default.svc.cluster.local → Pod IP`

**StatefulSet 적합 워크로드**:

| 워크로드 | 왜 StatefulSet이 필요한가 |
|----------|--------------------------|
| DB 클러스터 | Primary(web-0)/Replica(web-1,2) 구분. Pod별 전용 데이터 볼륨 필요 |
| Kafka | 브로커 ID가 고정되어야 파티션 리더/팔로워 관계 유지 |
| ZooKeeper | 쿼럼 형성 시 각 노드가 고유 myid로 식별. 순차 초기화 필수 |
| Elasticsearch | 노드별 데이터 디렉토리가 고정되어야 샤드 데이터 유실 방지 |

**Deployment 적합**: Stateless API 서버, 웹 프론트엔드 등 모든 Pod가 동일한 워크로드

</details>

---

### Q5. PV, PVC, StorageClass의 관계와 동적 프로비저닝을 설명하시오. `중급`

**키워드**: 바인딩, Access Mode, Reclaim Policy, WaitForFirstConsumer

<details><summary>답안 보기</summary>

#### 왜 PV/PVC/StorageClass 3계층 구조인가

**관심사의 분리**: 개발자는 "얼마나 큰 스토리지가 필요한지"(PVC)만 알면 되고, 관리자는 "어떤 스토리지를 어떻게 프로비저닝할지"(StorageClass)를 정의한다. 실제 스토리지 생성은 CSI 드라이버가 자동으로 처리한다.

```
Pod → PVC (스토리지 요청) → PV (실제 스토리지) ← StorageClass (자동 생성)
```

| 개념 | 역할 | 관리 주체 |
|------|------|-----------|
| **PV** | 실제 스토리지 리소스 (EBS, EFS 등) | 자동(StorageClass) 또는 관리자 수동 |
| **PVC** | 사용자의 스토리지 요청 (크기, Access Mode) | 개발자 |
| **StorageClass** | 프로비저너 + 파라미터 정의 (gp3, io2 등) | 클러스터 관리자 |

**동적 프로비저닝**: PVC 생성 시 StorageClass가 PV를 자동 생성. 관리자가 PV를 미리 만들 필요 없음.

#### Access Mode — 스토리지 유형별 지원

| 스토리지 | RWO | ROX | RWX | 이유 |
|----------|-----|-----|-----|------|
| **EBS/Azure Disk** (블록) | O | X | X | 블록 디바이스는 한 번에 하나의 인스턴스에만 연결 |
| **EFS/Azure Files** (파일) | O | O | O | NFS/SMB 프로토콜로 여러 노드에서 동시 접근 가능 |
| **Ceph RBD** (블록) | O | O | X | 블록 스토리지 |
| **CephFS/NFS** (파일) | O | O | O | 분산/네트워크 파일시스템 |

**여러 Pod에서 동시 읽기/쓰기(RWX)가 필요하면** 파일 스토리지(EFS, Azure Files)를 사용해야 한다.

**Volume Binding Mode**:
- `Immediate`: PVC 생성 시 즉시 바인딩. AZ 불일치 위험
- `WaitForFirstConsumer`: Pod 스케줄링 시 바인딩 (AZ 일치 보장, **권장**)

**Reclaim Policy**: `Retain`(PVC 삭제 후 PV 유지, **프로덕션**), `Delete`(함께 삭제, 개발)

</details>

---

### Q6. Helm과 Kustomize를 비교하고, GitOps에서의 활용을 설명하시오. `중급`

**키워드**: 템플릿, 패치, ArgoCD, 환경별 설정

<details><summary>답안 보기</summary>

#### 왜 두 도구가 공존하는가

**Helm**은 Go 템플릿으로 강력한 파라미터화와 패키지 관리(Chart Repository)를 제공하지만, 순수 YAML이 아니어서 직접 `kubectl apply`할 수 없다. **Kustomize**는 순수 YAML을 유지하면서 패치 방식으로 환경별 차이를 관리하며, `kubectl apply -k`로 바로 사용할 수 있다.

| 항목 | Helm | Kustomize |
|------|------|-----------|
| 방식 | Go 템플릿 기반 파라미터화 | 패치/오버레이 기반 (Strategic Merge Patch) |
| 순수 YAML | X (템플릿 문법: `{{ .Values.replicas }}`) | O (순수 YAML 유지) |
| 패키지 관리 | Chart Repository (ArtifactHub에 수천 개 공개 차트) | 없음 |
| kubectl 통합 | 별도 CLI 필요 | `kubectl apply -k` 내장 |
| 적합 상황 | 재사용 가능한 공개 패키지, 복잡한 파라미터 | 환경별 설정 오버레이, 단순한 구조 |

**GitOps + ArgoCD 연계**:
1. **Git 저장소를 Single Source of Truth(유일한 진실의 원천)로 사용**
2. ArgoCD가 Git 변경 감지 → 클러스터 자동 동기화 (3분 간격 폴링 또는 Webhook)
3. 수동 변경(kubectl edit) 시 자동 복원 (Self-heal)
4. Git 이력 = 배포 이력 (감사 추적). `git revert`로 즉시 롤백 가능

ArgoCD는 Helm과 Kustomize를 모두 지원한다. Kustomize + ArgoCD 조합이 GitOps에서 가장 많이 사용된다(순수 YAML 유지 + Git 기반 관리).

</details>

---

### Q7. Ingress와 Gateway API의 차이를 설명하시오. `중급`

**키워드**: L7 라우팅, TLS 종료, Ingress Controller, HTTPRoute

<details><summary>답안 보기</summary>

#### 왜 Gateway API가 등장했는가

Ingress는 2015년에 설계되어 HTTP/HTTPS만 지원하고, 고급 기능(트래픽 분할, 헤더 변환)은 Ingress Controller마다 다른 **비표준 Annotation**에 의존한다. 이는 이식성을 해치고, Nginx에서 Traefik으로 교체 시 모든 Annotation을 재작성해야 하는 문제가 있었다.

| 항목 | Ingress | Gateway API |
|------|---------|-------------|
| 지원 프로토콜 | HTTP/HTTPS만 | HTTP, gRPC, TCP, UDP |
| 구조 | Ingress (단일 리소스) | GatewayClass→Gateway→Route (3계층) |
| 역할 분리 | 없음 (모든 설정이 하나에) | 인프라(GatewayClass)와 앱(Route) 분리 |
| 트래픽 분할 | 미지원 (Annotation 의존) | 네이티브 지원 (가중치 기반 Canary 등) |
| 헤더 변환 | Annotation 의존 | 네이티브 지원 |

Gateway API의 **3계층 역할 분리**:

```
GatewayClass (인프라 관리자): 어떤 LB 구현 사용 (AWS ALB, Istio, Envoy)
    ↓
Gateway (클러스터 관리자): 리스너(포트), TLS 인증서 설정
    ↓
HTTPRoute (개발자): 호스트/경로 라우팅 규칙
```

이 분리 덕분에 개발자는 라우팅 규칙만 관리하고, 인프라 관리자가 LB 구현과 TLS를 관리한다. Ingress에서는 하나의 리소스에 모든 설정이 섞여 있어 역할 분리가 불가능했다.

</details>

---

## 참고문헌 (References)

- [Scheduling, Preemption and Eviction - Kubernetes](https://kubernetes.io/docs/concepts/scheduling-eviction/)
- [Horizontal Pod Autoscaling - Algorithm Details](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/#algorithm-details)
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Gateway API - Kubernetes SIG Network](https://gateway-api.sigs.k8s.io/)
- [Helm vs Kustomize - CNCF Blog](https://www.cncf.io/blog/)
- [eBPF - What is eBPF?](https://ebpf.io/what-is-ebpf/)
