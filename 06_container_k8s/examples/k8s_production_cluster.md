# 프로덕션 K8s 클러스터 설계 예제

## 등장 배경

개발/테스트 환경의 K8s 클러스터는 단일 노드에서도 동작하지만, 프로덕션 환경에서는 **고가용성(HA), 보안, 관측성, 비용 효율**을 모두 고려한 설계가 필요하다. 노드 장애, AZ(가용 영역) 장애, 트래픽 급증 등에도 서비스가 중단되지 않아야 하며, 동시에 비피크 시간에는 불필요한 리소스 비용을 줄여야 한다.

이 예제에서는 실제 프로덕션 요구사항(10,000 RPS 처리)을 기반으로 EKS 클러스터 설계를 단계별로 다룬다.

---

## 시나리오

트래픽 피크 시 10,000 RPS를 처리하는 웹 서비스를 위한 프로덕션 EKS 클러스터를 설계한다.

---

## 1. 클러스터 아키텍처

### 왜 멀티 AZ 구성이 필요한가

단일 AZ에 모든 노드를 배치하면, 해당 AZ 장애 시 서비스 전체가 중단된다. AWS는 연간 몇 차례 AZ 단위 장애가 발생한 사례가 있다(2019년 us-east-1 AZ 장애 등). 최소 3개 AZ에 노드를 분산하면, 1개 AZ가 완전히 다운되어도 나머지 2개 AZ로 서비스를 유지할 수 있다.

```
┌─ VPC ──────────────────────────────────────────┐
│                                                 │
│  ┌─ AZ-a ──────┐ ┌─ AZ-b ──────┐ ┌─ AZ-c ──┐ │
│  │ Public SN    │ │ Public SN    │ │ Public SN│ │
│  │ [NAT GW]    │ │ [NAT GW]    │ │ [NAT GW] │ │
│  │ [ALB]       │ │             │ │          │ │
│  ├──────────────┤ ├──────────────┤ ├──────────┤ │
│  │ Private SN   │ │ Private SN   │ │ Private  │ │
│  │ [Worker x3] │ │ [Worker x3] │ │[Worker x3]│ │
│  │ [Worker x2] │ │ [Worker x2] │ │[Worker x2]│ │
│  ├──────────────┤ ├──────────────┤ ├──────────┤ │
│  │ DB SN        │ │ DB SN        │ │ DB SN    │ │
│  │ [Aurora]    │ │ [Aurora]    │ │          │ │
│  └──────────────┘ └──────────────┘ └──────────┘ │
│                                                 │
│  [EKS Control Plane - AWS 관리]                 │
└─────────────────────────────────────────────────┘
```

**Public Subnet**: 인터넷과 직접 통신 가능한 서브넷. NAT Gateway, ALB 등 외부 접근이 필요한 리소스를 배치.

**Private Subnet**: 인터넷에서 직접 접근 불가한 서브넷. Worker Node를 배치하여 보안 강화. 외부 통신은 NAT Gateway를 경유.

---

## 2. 노드 그룹 설계

### 왜 노드 그룹을 분리하는가

모든 워크로드를 동일한 노드에 배치하면, 시스템 컴포넌트(CoreDNS, 모니터링)와 앱 워크로드가 리소스를 경합한다. 노드 그룹을 용도별로 분리하면 격리와 스케일링을 독립적으로 관리할 수 있다.

| 노드 그룹 | 인스턴스 타입 | 용도 | 스케일링 |
|-----------|-------------|------|----------|
| **system** | m6i.large (x3) | CoreDNS, 모니터링 | 고정 (항상 3개) |
| **app** | c6i.xlarge (3~15) | API/웹 서비스 | Karpenter (트래픽 연동) |
| **worker** | m6i.xlarge (2~10) | 백그라운드 작업 | Karpenter (큐 깊이 연동) |
| **spot** | c6i/m6i (혼합) | 비핵심 배치 작업 | Karpenter + Spot |

### Karpenter 설정

**Karpenter**: AWS에서 개발한 K8s 노드 오토스케일러이다. 기존 Cluster Autoscaler와 달리 Node Group 없이 Pod의 요구사항(CPU, 메모리, GPU, 아키텍처)을 직접 분석하여 최적의 인스턴스 타입을 **수십 초 내에** 프로비저닝한다.

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values: ["on-demand", "spot"]
      - key: node.kubernetes.io/instance-type
        operator: In
        values: ["c6i.large", "c6i.xlarge", "m6i.large", "m6i.xlarge"]
  limits:
    cpu: "100"
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
```

#### `limits.cpu: "100"` 의 의미와 산정 근거

`limits.cpu: "100"`은 이 NodePool이 프로비저닝할 수 있는 **총 CPU 코어 수의 상한**이다. 이 값은 다음과 같이 산정한다:

1. **피크 워크로드 계산**: 10,000 RPS 처리 시 Pod당 500m CPU, 최대 20개 Pod = 10 CPU
2. **시스템 오버헤드**: kubelet, kube-proxy, CNI 등 노드당 약 0.5 CPU
3. **여유 마진**: 버스트 트래픽, 롤링 업데이트 시 추가 Pod 수용을 위해 2~3배 여유
4. **안전장치**: 설정 오류나 HPA 폭주로 인한 무한 노드 생성을 방지하는 **하드 리미트**

100 CPU는 c6i.xlarge(4 vCPU) 기준 약 25대에 해당한다. 실제 운영에서는 비용 모니터링과 함께 조정한다. 초기에는 보수적으로 설정하고, 워크로드 패턴을 파악한 후 증감한다.

**consolidationPolicy: WhenEmptyOrUnderutilized**: 노드에 Pod가 없거나 활용률이 낮을 때 노드를 자동 제거하여 비용을 절감한다.

---

## 3. 워크로드 배포 구성

```
[ALB Ingress Controller]
        ↓
[Ingress] → api.example.com
        ↓
[Service (ClusterIP)]
        ↓
[Deployment: api-server]
  replicas: 5 (min 3, max 20)
  resources:
    requests: cpu 500m, mem 512Mi
    limits:   cpu 1000m, mem 1Gi
  probes:
    liveness:  /health (10s 간격)
    readiness: /ready (5s 간격)
  strategy:
    rollingUpdate:
      maxSurge: 25%
      maxUnavailable: 0   # 무중단 보장
```

**maxUnavailable: 0의 의미**: 롤링 업데이트 중 기존 Pod를 먼저 종료하지 않고, 새 Pod가 Ready 상태가 된 후에만 기존 Pod를 종료한다. 서비스 가용 Pod 수가 줄어들지 않으므로 무중단 배포가 보장된다.

### Pod Anti-Affinity (AZ 분산)

```yaml
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
    - weight: 100
      podAffinityTerm:
        topologyKey: topology.kubernetes.io/zone
        labelSelector:
          matchLabels:
            app: api-server
```

**이 설정의 동작**: 같은 `app: api-server` 레이블을 가진 Pod가 가능한 한 다른 AZ에 분산되도록 스케줄러에 선호(preferred)를 표현한다. `required` 대신 `preferred`를 사용하는 이유는, 특정 AZ의 노드가 모두 가용하지 않을 때도 배포가 실패하지 않도록 하기 위함이다.

---

## 4. 네트워킹 구성

| 구성 요소 | 선택 | 이유 |
|-----------|------|------|
| CNI | VPC CNI | EKS 네이티브, Pod에 VPC IP 할당. Security Group을 Pod 레벨에서 적용 가능 |
| Ingress | AWS LB Controller | ALB 자동 생성, TLS 종료를 ALB에서 처리하여 Pod 부하 감소 |
| DNS | CoreDNS | 클러스터 내부 서비스 디스커버리 |
| Service Mesh | Istio (선택) | mTLS, 트래픽 관리 필요 시 |

### NetworkPolicy 기본 설정

```
Default Deny All → 명시적 허용만

api-server → db-svc (5432) : 허용
api-server → cache-svc (6379) : 허용
api-server → 외부 API : 허용
기타 모든 통신 : 차단
```

이 설정으로 api-server Pod가 침해되어도, 허용된 db-svc와 cache-svc 외의 내부 서비스에는 접근할 수 없다.

---

## 5. 모니터링 스택

### 왜 메트릭/로깅/트레이싱 3가지 모두 필요한가

- **메트릭**: "현재 CPU 사용률이 80%이다" — 시스템 상태를 숫자로 파악
- **로깅**: "14:32:15에 NullPointerException이 발생했다" — 구체적인 이벤트 확인
- **트레이싱**: "이 요청이 API→인증→DB→캐시 순서로 흘렀고, DB에서 200ms가 소요되었다" — 요청 흐름과 병목 지점 파악

세 가지가 상호 보완적이며, 하나만으로는 장애 원인을 빠르게 파악하기 어렵다.

```
┌─ 메트릭 ───────────────────────────┐
│ Prometheus → Grafana (대시보드)     │
│ - Node Exporter (노드 메트릭)      │
│ - kube-state-metrics (K8s 메트릭)  │
│ - ServiceMonitor (앱 메트릭)       │
├─ 로깅 ────────────────────────────┤
│ Fluent Bit → Elasticsearch → Kibana│
│ 또는 Fluent Bit → CloudWatch Logs │
├─ 트레이싱 ────────────────────────┤
│ OpenTelemetry → Jaeger / Tempo    │
├─ 알림 ────────────────────────────┤
│ Alertmanager → Slack / PagerDuty  │
└────────────────────────────────────┘
```

### 핵심 알림 규칙

| 지표 | 조건 | 심각도 | 왜 이 임계값인가 |
|------|------|--------|-----------------|
| Pod CrashLoopBackOff | 5분 이상 | Critical | 5분은 backoff 재시도가 3~4회 실패한 시점. 자가 치유 실패로 수동 개입 필요 |
| Node NotReady | 3분 이상 | Critical | kubelet의 기본 노드 상태 보고 주기가 10초, nodeMonitorGracePeriod가 40초이므로 3분이면 확실한 장애 |
| CPU 사용률 | > 80% (5분) | Warning | 80%를 넘으면 버스트 트래픽 처리 여유가 부족. HPA가 동작하기 전 알림 |
| PVC 사용률 | > 85% | Warning | 100%에 도달하면 I/O 에러 발생. 볼륨 확장에 시간이 필요하므로 여유 있게 알림 |
| API 에러율 | 5xx > 1% | Critical | SLO 99.9% 기준, 에러율 1%는 SLO 위반 상태 |

---

## 6. 보안 구성 체크리스트

| 영역 | 설정 | 왜 필요한가 |
|------|------|------------|
| RBAC | 네임스페이스별 Role, 최소 권한 | 팀별 격리, 실수로 인한 다른 팀 리소스 영향 방지 |
| Pod Security | Restricted 프로필 적용 | root 실행 차단, 컨테이너 탈출 위험 최소화 |
| Secret | External Secrets + AWS SM | 시크릿을 Git에 저장하지 않고 외부에서 관리 |
| 이미지 | 프라이빗 ECR, Trivy 스캔 | 검증된 이미지만 배포, CVE 취약점 사전 차단 |
| NetworkPolicy | Default Deny + 화이트리스트 | 내부 횡이동 공격 차단 |
| 정책 | Kyverno (latest 태그 차단, root 차단) | 조직 전체 보안 정책 강제 |
| 감사 | API Server Audit Log 활성화 | 누가 언제 무엇을 했는지 추적. 보안 사고 시 포렌식 자료 |

---

## 7. 비용 최적화

| 전략 | 절감 효과 | 동작 방식 |
|------|-----------|-----------|
| Karpenter Consolidation | 20~30% | 활용률 낮은 노드의 Pod를 다른 노드로 이동 후 빈 노드 제거 |
| Spot 인스턴스 (비핵심) | 60~70% | AWS 잉여 용량을 할인된 가격으로 사용. 2분 전 중단 알림 제공. 비핵심 배치 작업에 적합 |
| HPA 적절한 설정 | 가변 | 비피크 시 Pod 축소하여 노드 consolidation 유도 |
| 리소스 Request 적정화 | 10~30% | VPA Off 모드의 추천값 기반으로 과도한 Request 감소 |
| Reserved Instances (시스템 노드) | 30~40% | 항상 실행되는 system 노드 그룹에 1년/3년 예약 인스턴스 적용. AWS 가격 정책 기준(2024) |

절감 효과 수치는 AWS Well-Architected Framework EKS Lens 및 실제 사례 보고서를 참고한 범위이다. 실제 절감 폭은 워크로드 패턴에 따라 크게 달라진다.

---

## 참고문헌 (References)

- [Amazon EKS Best Practices Guide](https://aws.github.io/aws-eks-best-practices/)
- [EKS Workshop](https://www.eksworkshop.com/)
- [Karpenter Documentation](https://karpenter.sh/docs/)
- [Prometheus Monitoring Mixins for Kubernetes](https://monitoring.mixins.dev/)
- [AWS Well-Architected Framework - EKS Lens](https://docs.aws.amazon.com/wellarchitected/latest/eks-lens/eks-lens.html)
- [Karpenter Best Practices - AWS](https://aws.github.io/aws-eks-best-practices/karpenter/)
