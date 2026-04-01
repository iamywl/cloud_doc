# K8s 네트워킹

## 등장 배경

Docker의 기본 네트워킹은 단일 호스트 내에서만 동작한다. 여러 노드에 걸친 컨테이너 간 통신을 위해서는 포트 매핑, NAT, 프록시 등 복잡한 설정이 필요했다. 컨테이너 수가 수십 개를 넘으면 포트 충돌 관리만으로도 운영 부담이 커졌다.

Kubernetes는 이 문제를 **"모든 Pod가 NAT 없이 고유한 IP로 서로 직접 통신할 수 있어야 한다"** 는 단순한 네트워킹 모델로 해결했다. 이 모델 덕분에 애플리케이션은 동일 호스트든 다른 호스트든 상대 Pod의 IP로 직접 접속할 수 있어, 기존 네트워크 프로그래밍 방식을 그대로 사용할 수 있다. 이를 구현하는 실제 네트워킹 로직은 **CNI(Container Network Interface) 플러그인**이 담당한다.

---

## 1. K8s 네트워킹 모델

**핵심 규칙**: 모든 Pod가 NAT 없이 서로 직접 통신 가능 (Flat Network)

**Flat Network**: 모든 Pod가 동일한 주소 공간에 있어 라우팅만으로 직접 통신이 가능한 네트워크 구조. 각 Pod는 클러스터 전체에서 고유한 IP를 할당받는다.

```
┌─ Node 1 ─────────────┐   ┌─ Node 2 ─────────────┐
│ Pod A (10.244.1.2)    │   │ Pod C (10.244.2.2)    │
│ Pod B (10.244.1.3)    │   │ Pod D (10.244.2.3)    │
│        ↕               │   │        ↕               │
│   [CNI Plugin]        │←→│   [CNI Plugin]        │
└───────────────────────┘   └───────────────────────┘
        ↕ Pod 간 직접 통신 (NAT 없음) ↕
```

### 왜 Pod마다 IP를 부여하는가

컨테이너마다 IP를 부여하면 하나의 Pod 내 여러 컨테이너가 포트 충돌이 발생한다. Pod 단위로 IP를 부여하면 Pod 내 컨테이너는 localhost로 통신하고, Pod 간 통신은 고유 IP로 하여 포트 충돌 없이 단순한 네트워크 구조를 유지할 수 있다.

---

## 2. Service 유형

### 왜 Service가 필요한가

Pod의 IP는 Pod가 재생성될 때마다 변경된다. 클라이언트가 매번 새로운 Pod IP를 알아내야 한다면 운영이 불가능하다. **Service**는 Pod 집합에 대한 고정된 접근점(안정적인 IP와 DNS)을 제공하고, 트래픽을 자동으로 로드밸런싱한다.

| 유형 | 접근 범위 | IP | 사용 사례 |
|------|-----------|-----|-----------|
| **ClusterIP** | 클러스터 내부 | 가상 IP | 서비스 간 통신 |
| **NodePort** | 외부 (노드IP:포트) | 노드 IP | 개발/테스트 |
| **LoadBalancer** | 외부 (클라우드 LB) | 외부 IP | 프로덕션 외부 노출 |
| **ExternalName** | 외부 DNS CNAME | 없음 | 외부 서비스 참조 |

### Service 동작 원리

```
Client → Service (ClusterIP: 10.96.0.5:80)
  → kube-proxy (iptables/IPVS)
    → Pod A (10.244.1.2:8080)  ← 라운드 로빈
    → Pod B (10.244.1.3:8080)
    → Pod C (10.244.2.2:8080)
```

- **Label Selector**: Key-Value 쌍으로 대상 Pod를 동적으로 선택하는 메커니즘. `app: web` 레이블이 있는 모든 Pod를 자동으로 백엔드로 등록.
- Pod가 생성/삭제되어도 Service IP는 고정
- **Headless Service** (clusterIP: None): 가상 IP를 할당하지 않고, DNS 쿼리 시 개별 Pod IP를 직접 반환한다. StatefulSet에서 각 Pod에 직접 접근해야 할 때 사용한다.

---

## 3. Ingress

### 왜 Ingress가 필요한가

LoadBalancer Service를 사용하면 서비스마다 별도의 클라우드 로드밸런서가 생성되어 비용이 증가한다. 10개 서비스 = 10개 LB. **Ingress**는 하나의 로드밸런서로 여러 서비스를 호스트/경로 기반으로 라우팅하여 비용과 관리 복잡성을 줄인다.

**Ingress**: HTTP/HTTPS 레벨(L7)의 라우팅 규칙을 정의하는 K8s 리소스이다. Ingress 자체는 규칙 정의일 뿐이고, 실제 트래픽 처리는 **Ingress Controller**(Nginx, AWS ALB, Traefik 등)가 수행한다.

```
[인터넷]
    ↓
[Ingress Controller] (Nginx / AWS ALB / Traefik)
    ↓ 호스트/경로 기반 라우팅
┌───────────────────────────────────┐
│ api.example.com → API Service    │
│ www.example.com → Web Service    │
│ www.example.com/admin → Admin Svc│
└───────────────────────────────────┘
```

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
spec:
  tls:
  - hosts: ["example.com"]
    secretName: tls-secret
  rules:
  - host: api.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: api-svc
            port:
              number: 80
```

### Gateway API (Ingress 후속)

**Gateway API**: Ingress의 한계를 해결하기 위해 Kubernetes SIG Network에서 개발한 차세대 라우팅 API이다.

Ingress의 한계:
- HTTP/HTTPS만 지원 (TCP/UDP 불가)
- 고급 기능은 Ingress Controller마다 다른 Annotation에 의존 (비표준)
- 인프라 관리자와 개발자의 역할 분리가 불가능

Gateway API의 해결:
- **GatewayClass → Gateway → HTTPRoute** 3계층 구조
  - **GatewayClass**: 인프라 관리자가 LB 구현을 정의 (AWS ALB, Istio 등)
  - **Gateway**: 클러스터 관리자가 리스너, TLS 설정을 정의
  - **HTTPRoute**: 개발자가 호스트/경로 라우팅 규칙을 정의
- TCP/UDP 라우팅, 트래픽 분할(가중치), 헤더 변환 등 고급 기능을 표준 API로 지원

---

## 4. NetworkPolicy

### 왜 NetworkPolicy가 필요한가

K8s의 기본 네트워크 모델에서는 모든 Pod가 서로 통신할 수 있다. 이는 편리하지만 보안상 위험하다. DB Pod에 웹 프론트엔드가 직접 접근할 수 있고, 한 Pod가 침해되면 클러스터 내 모든 Pod에 접근 가능하다. **NetworkPolicy**는 Pod 간 통신을 제어하는 방화벽 규칙이다.

```yaml
# 기본 모든 Ingress 차단 (Zero Trust)
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
spec:
  podSelector: {}       # 모든 Pod에 적용
  policyTypes: ["Ingress"]
  # ingress 규칙 없음 → 모든 인바운드 차단
```

```yaml
# 특정 Pod만 허용
spec:
  podSelector:
    matchLabels:
      app: db
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: api        # api Pod만 접근 허용
    ports:
    - port: 5432
```

> **중요**: NetworkPolicy는 CNI 플러그인이 지원해야 동작한다. Calico, Cilium은 지원, Flannel은 미지원. Flannel을 사용 중이면 NetworkPolicy를 정의해도 적용되지 않으므로, 보안이 필요하다면 Calico나 Cilium으로 교체해야 한다.

---

## 5. CoreDNS

### 왜 DNS 기반 서비스 디스커버리가 필요한가

Service의 ClusterIP는 숫자(예: 10.96.0.5)이므로 기억하기 어렵고 변경될 수 있다. **CoreDNS**는 클러스터 내부 **서비스 디스커버리**를 담당하는 DNS 서버이다. 서비스 이름만으로 접근할 수 있게 한다.

```
DNS 형식: <service>.<namespace>.svc.cluster.local

예시:
order-svc.default.svc.cluster.local → 10.96.0.5 (ClusterIP)
web-0.web-headless.default.svc.cluster.local → 10.244.1.2 (Pod IP)
```

| 쿼리 유형 | 대상 | 반환 |
|-----------|------|------|
| Service | ClusterIP Service | ClusterIP (A 레코드) |
| Headless Service | StatefulSet Pod | 개별 Pod IP 목록 (A 레코드 여러 개) |
| ExternalName | 외부 서비스 | CNAME 레코드 |

같은 네임스페이스에서는 `order-svc`만으로 접근 가능하다. 다른 네임스페이스에서는 `order-svc.default`처럼 네임스페이스를 명시해야 한다.

---

## 6. CNI (Container Network Interface)

### 왜 여러 CNI가 존재하는가

K8s는 "모든 Pod가 직접 통신 가능"이라는 규칙만 정의하고, 실제 네트워크 구현은 CNI 플러그인에 위임한다. 환경(온프레미스/클라우드)과 요구사항(성능/보안/단순성)에 따라 최적의 구현 방식이 다르기 때문에 여러 CNI가 존재한다.

**CNI(Container Network Interface)**: K8s가 컨테이너 네트워크를 설정/해제할 때 호출하는 표준 플러그인 인터페이스이다.

| CNI | 방식 | 특징 | 적합 환경 |
|-----|------|------|-----------|
| **Calico** | BGP L3 라우팅 | 고성능, 강력한 NetworkPolicy | 온프레미스, 대규모 |
| **Cilium** | eBPF 커널 레벨 | kube-proxy 대체, L7 가시성 | 최신 클러스터, 보안 중시 |
| **Flannel** | VXLAN 오버레이 | 단순, 경량 | 소규모, 학습용 |
| **AWS VPC CNI** | VPC 네이티브 | Pod에 VPC IP 할당 | EKS |

### Cilium의 eBPF가 iptables보다 빠른 이유

**eBPF(Extended Berkeley Packet Filter)**: Linux 커널 내부에서 사용자 정의 프로그램을 안전하게 실행할 수 있는 기술이다. 네트워크 패킷을 커널 공간에서 직접 처리하므로 유저 공간으로의 컨텍스트 스위칭이 불필요하다.

```
기존 (kube-proxy + iptables):
  패킷 도착 → iptables 규칙 체인을 위에서 아래로 순차 매칭
  Service 100개 × 백엔드 Pod 10개 = 1,000개 규칙을 순차 검사
  → 시간 복잡도 O(n), 규칙이 많을수록 지연 증가
  → Service 5,000개 환경에서 규칙 업데이트에 수 초 소요
     (전체 iptables 테이블을 재작성해야 하므로)

Cilium (eBPF):
  패킷 도착 → 커널 eBPF 해시 맵에서 즉시 매칭
  → 시간 복잡도 O(1), Service 수에 무관하게 일정한 성능
  → 규칙 업데이트 시 변경된 엔트리만 수정
  + kube-proxy 불필요 (Cilium이 직접 Service 구현)
  + L7 프로토콜 가시성 (HTTP 경로/메서드, gRPC, Kafka 토픽별 정책)
```

**O(1)의 원리**: eBPF는 해시 맵(hash map) 자료구조를 사용한다. Service의 ClusterIP와 포트를 키로, 백엔드 Pod 목록을 값으로 저장한다. 해시 맵 조회는 데이터 수에 관계없이 일정 시간이 걸리므로 O(1)이다. 반면 iptables는 규칙을 연결 리스트처럼 순차 매칭하므로 O(n)이다.

---

## 7. Service Mesh

### 왜 Service Mesh가 필요한가

MSA(Microservices Architecture)에서 서비스 수가 늘어나면, 각 서비스에 재시도 로직, 서킷 브레이커, TLS 인증서 관리, 분산 트레이싱 코드를 개별적으로 구현해야 한다. **Service Mesh**는 이러한 통신 관련 기능을 애플리케이션 코드에서 분리하여 인프라 레이어에서 처리한다.

| 기능 | 설명 | 왜 애플리케이션에 넣지 않는가 |
|------|------|-------------------------------|
| **트래픽 관리** | 카나리 배포, 서킷 브레이커, 재시도 | 모든 서비스에 동일한 로직을 중복 구현해야 하고, 언어/프레임워크마다 다르게 구현해야 함 |
| **보안** | mTLS (서비스 간 암호화), 인증/인가 | 수백 개 서비스의 인증서 관리/갱신을 각 팀이 수동으로 할 수 없음 |
| **관측성** | 분산 트레이싱, 메트릭, 액세스 로그 | 코드 변경 없이 모든 서비스 간 통신을 자동으로 관측 |

**mTLS(Mutual TLS)**: 서버뿐 아니라 클라이언트도 인증서를 제시하여 양방향으로 신원을 검증하고 통신을 암호화하는 프로토콜이다.

| 솔루션 | 방식 | 장점 | 단점 |
|--------|------|------|------|
| **Istio** | Envoy Sidecar | 기능 풍부 (트래픽 분할, 장애 주입, 인증 등) | Pod마다 Sidecar가 추가되어 CPU/메모리 오버헤드 (Pod당 약 50~100MB 메모리) |
| **Linkerd** | Rust Sidecar | 경량(약 10MB/proxy), 단순한 운영 | 기능이 Istio보다 제한적 |
| **Cilium** | eBPF (Sidecar 없음) | Sidecar 없이 커널에서 처리하여 최저 오버헤드 | 비교적 새로운 프로젝트로 기능이 성장 중 |

---

## 8. 실무 팁

| 상황 | 권장 조치 | 이유 |
|------|-----------|------|
| Service 수 1,000개 이상 | iptables → IPVS 모드 전환 | iptables O(n) 순차 매칭으로 패킷 지연 증가. IPVS O(1) 해시 매칭으로 성능 유지 |
| EKS VPC CNI IP 고갈 | `ENABLE_PREFIX_DELEGATION=true` 설정 | ENI당 IP 수를 /28 prefix로 확장하여 16배 증가 (예: m5.large에서 29→249개 IP) |
| Ingress Controller 선택 | 클러스터당 1개로 시작, 트래픽 증가 시 IngressClass별 분리 | 불필요한 복잡성 방지 |
| NetworkPolicy 도입 | 먼저 Audit 모드로 동작 확인 후 Enforce로 전환 | 잘못된 정책으로 서비스 장애 발생 방지 |

---

## 참고문헌 (References)

- [Kubernetes Networking Model](https://kubernetes.io/docs/concepts/services-networking/)
- [Cilium Documentation](https://docs.cilium.io/en/stable/)
- [Calico Documentation](https://docs.tigera.io/calico/latest/about/)
- [Gateway API - Kubernetes](https://gateway-api.sigs.k8s.io/)
- [Istio Service Mesh](https://istio.io/latest/docs/concepts/what-is-istio/)
- [eBPF - What is eBPF?](https://ebpf.io/what-is-ebpf/)
- [Scaling Kubernetes Networking With EndpointSlices (Kubernetes Blog)](https://kubernetes.io/blog/2020/09/02/scaling-kubernetes-networking-with-endpointslices/)
