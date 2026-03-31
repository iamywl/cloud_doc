# 컨테이너·K8s 솔루션 가이드

> **관련 문제**: [Q65~Q75 컨테이너·K8s 문제](../questions/06_container_k8s.md)
> **관련 시스템 설계**: [컨테이너와 오케스트레이션](../system_design/11_container_orchestration.md)

---

## 목차

- [1. Docker 기초](#1-docker-기초)
- [2. K8s 아키텍처](#2-k8s-아키텍처)
- [3. 워크로드 관리](#3-워크로드-관리)
- [4. 네트워킹](#4-네트워킹)
- [5. 스케일링](#5-스케일링)
- [6. 보안](#6-보안)
- [7. 운영](#7-운영)

---

## 1. Docker 기초

> 관련 문제: [Q65](#q65-docker-핵심-개념) | 관련 설계: [Docker 핵심 개념](../system_design/11_container_orchestration.md#docker-핵심-개념)

### 1.1 컨테이너의 본질

컨테이너는 VM이 아니라 **격리된 프로세스**이다. Linux 커널의 두 가지 기능을 활용한다:

| 커널 기능 | 역할 | 예시 |
|-----------|------|------|
| **namespace** | 리소스 격리 | PID(프로세스), NET(네트워크), MNT(파일시스템), UTS(호스트이름) |
| **cgroup** | 리소스 제한 | CPU, 메모리, I/O 사용량 상한 설정 |

VM과의 핵심 차이는 [컨테이너와 오케스트레이션 - VM vs 컨테이너](../system_design/11_container_orchestration.md) 참조.

### 1.2 Image와 레이어 구조

Docker Image는 **읽기 전용 레이어의 스택**으로 구성된다. Dockerfile의 각 명령(FROM, RUN, COPY 등)이 하나의 레이어를 생성하며, 레이어는 이미지 간 공유되어 저장 공간과 빌드 시간을 절약한다.

```
Container Layer (R/W) ← 실행 시 추가되는 쓰기 가능 레이어
─────────────────────
Layer 4: CMD         (R/O)
Layer 3: COPY . .    (R/O)
Layer 2: RUN pip install (R/O)
Layer 1: FROM python:3.11-slim (R/O)
```

### 1.3 빌드 최적화 전략

**레이어 캐싱 원칙**: 변경이 적은 명령을 위에, 자주 변경되는 명령을 아래에 배치한다. 한 레이어가 변경되면 그 아래 모든 레이어의 캐시가 무효화된다.

**멀티스테이지 빌드**: 빌드 도구(컴파일러, 패키지 매니저)는 빌드 단계에만 사용하고, 최종 이미지에는 실행 바이너리만 포함하여 이미지 크기를 대폭 줄인다.

**최소 베이스 이미지 선택**:
- `scratch`: 빈 이미지 (Go 정적 바이너리용)
- `distroless`: 런타임만 포함 (셸 없음, 보안 강화)
- `alpine`: ~5MB 경량 Linux (musl libc 호환성 주의)
- `slim`: Debian 기반 경량 (범용)

---

## 2. K8s 아키텍처

> 관련 문제: [Q66](#q66-k8s-아키텍처), [Q67](#q67-pod-deployment-service) | 관련 설계: [Kubernetes (K8s)](../system_design/11_container_orchestration.md#kubernetes-k8s)

### 2.1 Control Plane의 역할

K8s 클러스터의 "두뇌" 역할을 하는 Control Plane은 4개의 핵심 컴포넌트로 구성된다.

**API Server**는 모든 통신의 중심점이다. kubectl, kubelet, 컨트롤러 등 모든 구성 요소가 API Server를 통해 통신하며, 인증(AuthN) → 인가(AuthZ) → Admission Control의 3단계 요청 처리 파이프라인을 실행한다.

**etcd**는 클러스터의 모든 상태 데이터를 저장하는 분산 Key-Value 스토어이다. Raft 합의 알고리즘으로 일관성을 보장하며, API Server만이 etcd에 직접 접근한다.

**Scheduler**는 새 Pod를 최적의 노드에 배치한다. 필터링(배치 불가 노드 제외) → 스코어링(후보 노드 순위 매기기) 2단계로 동작하며, [Q68 스케줄링 메커니즘](#q68-스케줄링-메커니즘)에서 상세히 다룬다.

**Controller Manager**는 여러 컨트롤러(ReplicaSet, Node, Job 등)를 실행하여 Desired State와 Current State의 차이를 지속적으로 조정한다. 이 Reconcile 패턴은 [Q73 Operator 패턴](#q73-operator-패턴)의 기반이 된다.

### 2.2 선언적 모델과 Reconciliation

K8s의 핵심 철학은 **선언적(Declarative) 관리**이다. 사용자는 "무엇이 되어야 하는지(Desired State)"를 YAML로 정의하고, K8s가 "어떻게 만들 것인지"를 자동으로 처리한다.

이 패턴의 장점:
- **자가 치유(Self-healing)**: Pod 장애 시 자동 재생성
- **멱등성(Idempotency)**: 같은 YAML을 여러 번 적용해도 동일 결과
- **GitOps 친화적**: YAML 파일을 Git으로 관리 가능 → [Q70 Helm/Kustomize + GitOps](#q70-매니페스트-관리-전략) 참조

### 2.3 핵심 오브젝트 관계

Pod, Deployment, Service는 K8s에서 가장 빈번히 사용되는 3대 오브젝트이다.

**관계 흐름**: `Deployment → ReplicaSet → Pod ← Service(Label Selector)`

- Deployment는 ReplicaSet을 자동 생성하여 Pod 수와 버전을 관리
- Service는 Label Selector로 대상 Pod를 동적 발견 (서비스 디스커버리)
- 이미지 업데이트 시 Deployment가 새 ReplicaSet을 생성하여 롤링 업데이트 수행

Service 유형별 용도는 [K8s 핵심 오브젝트](../system_design/11_container_orchestration.md#k8s-핵심-오브젝트) 참조.

---

## 3. 워크로드 관리

> 관련 문제: [Q68](#q68-스케줄링-메커니즘), [Q70](#q70-매니페스트-관리-전략), [Q71](#q71-statefulset-vs-deployment), [Q73](#q73-operator-패턴)

### 3.1 스케줄링 메커니즘

<a id="q68-스케줄링-메커니즘"></a>

Pod 배치를 제어하는 4가지 메커니즘은 서로 다른 방향에서 작동한다:

| 메커니즘 | 핵심 질문 | 사용 시나리오 |
|----------|-----------|---------------|
| **Node Affinity** | "이 Pod는 어디에 가야 하나?" | GPU 노드에 ML Pod 배치 |
| **Taint/Toleration** | "이 노드는 누구를 받을 것인가?" | 전용 노드 격리 (DB, 시스템) |
| **Pod Anti-Affinity** | "같은 Pod끼리 떨어져야 하나?" | HA를 위한 존 분산 배치 |
| **Topology Spread** | "전체적으로 균등하게 분배되었나?" | 존 간 균형 잡힌 분산 |

실무에서는 이들을 조합한다. 예를 들어 DB Pod에 Node Affinity(SSD 노드) + Pod Anti-Affinity(다른 AZ) + Toleration(DB 전용 Taint)을 함께 적용한다.

### 3.2 매니페스트 관리 전략

<a id="q70-매니페스트-관리-전략"></a>

**Helm**은 패키지 매니저 접근으로 Go 템플릿 기반의 파라미터화를 제공하며, 풍부한 공개 Chart 생태계가 강점이다. **Kustomize**는 패치 기반으로 순수 YAML을 유지하면서 환경별 오버레이를 적용한다.

GitOps 도구인 **ArgoCD**와 결합하면 Git 저장소를 Single Source of Truth로 사용하여 클러스터 상태를 자동 동기화할 수 있다. CI/CD 파이프라인과의 통합은 [CI/CD와 DevOps](../system_design/13_cicd_devops.md) 참조.

### 3.3 StatefulSet의 필요성

<a id="q71-statefulset-vs-deployment"></a>

Deployment는 모든 Pod를 동일하게(interchangeable) 취급하지만, StatefulSet은 각 Pod에 **고유 ID(이름, 네트워크, 스토리지)**를 부여한다. DB 클러스터처럼 Primary/Replica 구분이 필요하거나, Kafka처럼 브로커 ID가 고정되어야 하는 워크로드에 필수적이다.

StatefulSet의 순차적 생성/삭제 보장은 의존성 있는 초기화(예: ZooKeeper 쿼럼 형성)에 중요하며, Pod별 전용 PVC는 데이터 영속성을 보장한다.

### 3.4 Operator 패턴

<a id="q73-operator-패턴"></a>

Operator는 **CRD(Custom Resource Definition) + Custom Controller**로 구성되어, 도메인 전문 지식(DB 관리, 인증서 갱신 등)을 K8s 네이티브 방식으로 자동화한다.

핵심은 **Reconcile 루프**이다. Controller가 CRD 리소스를 감시(Watch)하며, Desired State와 Current State의 차이를 감지하면 자동으로 조정 작업을 수행한다. 이는 K8s 내장 컨트롤러(ReplicaSet Controller 등)와 동일한 패턴의 확장이다.

대표 사례:
- **CloudNativePG**: PostgreSQL HA 클러스터 자동 관리 (페일오버, 백업, 롤링 업데이트)
- **Strimzi**: Kafka 클러스터 운영 자동화
- **cert-manager**: Let's Encrypt 등 TLS 인증서 자동 발급·갱신

Operator 개발 프레임워크로는 **kubebuilder**와 **Operator SDK**가 대표적이다.

---

## 4. 네트워킹

> 관련 문제: [Q69](#q69-네트워킹과-service-mesh) | 관련 설계: [네트워킹 기초](../system_design/08_networking.md), [로드 밸런서](../system_design/02_load_balancer.md)

### 4.1 K8s 네트워킹 모델

<a id="q69-네트워킹과-service-mesh"></a>

K8s는 "모든 Pod가 NAT 없이 직접 통신 가능"이라는 Flat Network 모델을 채택한다. 이를 구현하는 CNI(Container Network Interface) 플러그인은 선택에 따라 성능과 기능이 크게 달라진다.

**Calico**는 BGP 기반 L3 라우팅으로 오버레이 없이 고성능 통신을 제공하며, 강력한 NetworkPolicy를 지원한다. **Cilium**은 eBPF를 활용하여 커널 레벨에서 패킷을 처리하므로 kube-proxy를 완전히 대체할 수 있고, L7 가시성과 보안 기능이 뛰어나다.

### 4.2 서비스 디스커버리와 라우팅

클러스터 내부의 서비스 디스커버리는 **CoreDNS**가 담당한다. Service 생성 시 `<svc-name>.<namespace>.svc.cluster.local` 형식의 DNS 레코드가 자동 생성되며, Pod는 서비스 이름만으로 통신할 수 있다.

외부 트래픽 유입은 **Ingress**가 담당한다. HTTP/HTTPS 레벨의 호스트·경로 기반 라우팅을 제공하며, TLS 종료(termination)도 처리한다. 이는 [로드 밸런서](../system_design/02_load_balancer.md)의 L7 로드밸런싱에 해당한다.

### 4.3 Service Mesh

마이크로서비스 간 통신이 복잡해지면 Service Mesh가 필요해진다. 트래픽 관리(카나리, 서킷 브레이커), 보안(mTLS), 관측성(분산 트레이싱)을 애플리케이션 코드 변경 없이 인프라 레이어에서 제공한다.

**Istio**는 Envoy Sidecar 프록시를 각 Pod에 주입하여 모든 트래픽을 가로채는 방식이다. 기능이 풍부하지만 리소스 오버헤드가 크다. **Cilium Service Mesh**는 eBPF를 사용하여 Sidecar 없이 커널에서 직접 처리하므로 오버헤드가 적다.

모니터링 및 관측성과의 연계는 [모니터링](../system_design/01_monitoring.md) 참조.

---

## 5. 스케일링

> 관련 문제: [Q72](#q72-오토스케일링) | 관련 설계: [오토스케일링과 서버리스](../system_design/09_autoscaling_serverless.md)

### 5.1 3단계 오토스케일링

<a id="q72-오토스케일링"></a>

K8s의 오토스케일링은 3개 레이어에서 작동한다:

1. **HPA (Horizontal Pod Autoscaler)**: Pod 수를 조정하는 수평 스케일링. CPU/메모리 사용률 또는 커스텀 메트릭(RPS, 큐 길이 등) 기반으로 동작한다. Stateless 워크로드에 가장 적합하다.

2. **VPA (Vertical Pod Autoscaler)**: Pod의 리소스 Request/Limit을 조정하는 수직 스케일링. 실제 사용량 히스토리를 분석하여 적정 크기를 추천하거나 자동 적용한다. 단, Pod 재시작이 필요하므로 HPA와 동시 사용 시 충돌에 주의해야 한다.

3. **Cluster Autoscaler (CA)**: 노드 수를 조정하는 클러스터 레벨 스케일링. Pending Pod(스케줄링 불가)가 발생하면 노드를 추가하고, 유휴 노드를 제거한다.

### 5.2 Karpenter

Karpenter는 기존 Cluster Autoscaler의 한계를 극복한 차세대 노드 프로비저너이다. Node Group/ASG 없이 Pod의 요구사항을 직접 분석하여 최적의 인스턴스 타입을 선택하고, 수십 초 만에 노드를 프로비저닝한다. Spot/On-Demand 인스턴스 혼합과 Consolidation(기존 노드를 더 효율적인 노드로 교체)도 자동으로 수행한다.

오토스케일링의 상세 개념과 서버리스와의 비교는 [오토스케일링과 서버리스](../system_design/09_autoscaling_serverless.md) 참조.

---

## 6. 보안

> 관련 문제: [Q74](#q74-k8s-보안-강화) | 관련 설계: [보안](../system_design/10_security.md)

### 6.1 K8s 보안 심층 방어

<a id="q74-k8s-보안-강화"></a>

K8s 보안은 **심층 방어(Defense in Depth)** 원칙에 따라 여러 계층에서 적용해야 한다.

**인증·인가 계층**: API Server에 대한 접근을 RBAC으로 제어한다. 최소 권한 원칙(Least Privilege)에 따라 각 서비스 어카운트에 필요한 최소한의 권한만 부여한다. ClusterRole은 가급적 피하고, 네임스페이스 단위의 Role을 사용한다.

**워크로드 계층**: Pod Security Standards(PSS)로 컨테이너의 권한을 제한한다. Restricted 수준에서는 root 실행 차단, 읽기 전용 rootFS, 권한 상승 차단 등을 강제한다. SecurityContext를 모든 Pod에 명시적으로 설정하는 것이 권장된다.

**네트워크 계층**: NetworkPolicy로 Pod 간 통신을 제한한다. 기본적으로 모든 통신을 차단(Default Deny)하고 필요한 통신만 명시적으로 허용하는 Zero Trust 접근이 이상적이다. Service Mesh의 mTLS와 결합하면 통신 암호화도 보장된다.

**데이터 계층**: K8s Secret은 Base64 인코딩일 뿐 암호화가 아니므로, etcd 암호화를 반드시 활성화해야 한다. 운영 환경에서는 External Secrets Operator나 HashiCorp Vault를 사용하여 Secret을 외부에서 관리하는 것이 권장된다.

**런타임 계층**: Trivy/Grype로 이미지 취약점을 CI 단계에서 스캔하고, OPA Gatekeeper/Kyverno로 정책 위반 배포를 차단하며, Falco로 런타임에서 비정상 활동(컨테이너 내 셸 접속, 민감 파일 접근 등)을 실시간 탐지한다.

보안의 전반적인 개념은 [보안 설계](../system_design/10_security.md) 참조.

---

## 7. 운영

> 관련 문제: [Q75](#q75-클러스터-업그레이드) | 관련 설계: [재해 복구](../system_design/14_disaster_recovery.md), [고가용성](../system_design/03_high_availability.md)

### 7.1 클러스터 업그레이드 전략

<a id="q75-클러스터-업그레이드"></a>

**In-Place Rolling**: 기존 클러스터에서 Control Plane → Worker Node 순으로 순차 업그레이드한다. 비용 효율적이지만, 문제 발생 시 롤백이 복잡하다. EKS, GKE 등 관리형 서비스에서는 Control Plane 업그레이드를 자동 처리해준다.

**Blue/Green**: 새 버전의 클러스터를 별도 구축한 뒤 트래픽을 전환한다. 제로 다운타임과 즉각적 롤백이 가능하지만, 일시적으로 2배의 인프라 비용이 발생하고, Stateful 워크로드의 데이터 마이그레이션이 복잡하다.

### 7.2 업그레이드 핵심 고려사항

**API Deprecation**: K8s는 매 릴리스마다 API를 변경할 수 있다. 업그레이드 전 `pluto`나 `kubent` 도구로 deprecated API 사용 여부를 확인하고, 매니페스트를 사전에 마이그레이션해야 한다.

**Addon 호환성**: CNI, Ingress Controller, CSI Driver, 모니터링 도구 등 모든 Addon의 K8s 버전 호환성 매트릭스를 확인해야 한다. 특히 CRD를 사용하는 Operator는 API 변경에 민감하다.

**PDB (PodDisruptionBudget)**: `kubectl drain` 시 Pod 축출을 제한하여 서비스 가용성을 보장한다. `minAvailable` 또는 `maxUnavailable`을 설정하여, 업그레이드 중에도 최소한의 Pod가 항상 실행되도록 보장한다.

**버전 건너뛰기 금지**: K8s는 한 마이너 버전 단위로만 업그레이드를 지원한다(예: 1.28 → 1.29). 1.28 → 1.30 같은 점프 업그레이드는 지원되지 않는다.

고가용성 설계와의 연관은 [고가용성](../system_design/03_high_availability.md) 참조. 재해 복구 계획은 [재해 복구](../system_design/14_disaster_recovery.md) 참조.

---

## 관련 문서 링크 모음

| 문서 | 관련 주제 |
|------|-----------|
| [컨테이너와 오케스트레이션](../system_design/11_container_orchestration.md) | Docker, K8s 기본 개념, 배포 전략 |
| [오토스케일링과 서버리스](../system_design/09_autoscaling_serverless.md) | HPA, VPA, CA, Karpenter |
| [네트워킹 기초](../system_design/08_networking.md) | CNI, DNS, 네트워크 모델 |
| [로드 밸런서](../system_design/02_load_balancer.md) | Service, Ingress, L4/L7 라우팅 |
| [보안](../system_design/10_security.md) | RBAC, 네트워크 보안, 시크릿 관리 |
| [모니터링](../system_design/01_monitoring.md) | 관측성, Service Mesh 메트릭 |
| [CI/CD와 DevOps](../system_design/13_cicd_devops.md) | GitOps, ArgoCD, Helm/Kustomize |
| [고가용성](../system_design/03_high_availability.md) | HA 설계, PDB, 존 분산 |
| [재해 복구](../system_design/14_disaster_recovery.md) | 클러스터 백업, 롤백 전략 |
