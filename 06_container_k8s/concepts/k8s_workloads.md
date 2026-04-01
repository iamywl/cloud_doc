# K8s 워크로드 관리

## 등장 배경

컨테이너를 직접 실행하면 죽었을 때 자동 복구가 안 되고, 수동으로 여러 서버에 배포해야 하며, 버전 업데이트 시 하나씩 교체해야 한다. Kubernetes는 이 문제를 해결하기 위해 **워크로드 리소스(Deployment, StatefulSet, DaemonSet, Job 등)** 를 제공한다. 이들은 "Pod가 어떤 상태여야 하는지" 를 선언하면 K8s가 자동으로 생성, 복구, 스케일링, 업데이트를 수행한다.

각 워크로드 리소스가 별도로 존재하는 이유는 **애플리케이션 유형마다 요구사항이 다르기 때문**이다. Stateless 웹 서버는 어떤 Pod든 교체 가능하지만, DB는 각 인스턴스의 ID와 데이터가 구분되어야 한다. 로그 에이전트는 모든 노드에 정확히 1개씩 있어야 하고, 배치 작업은 완료 후 종료되어야 한다.

---

## 1. Pod

**Pod**: K8s의 **최소 배포 단위**. 1개 이상의 컨테이너를 포함하며, 같은 Pod 내 컨테이너들은 네트워크(동일 IP, localhost 통신 가능), 스토리지(공유 Volume), IPC를 공유한다.

```
┌─── Pod ───────────────────────┐
│ ┌───────────┐ ┌─────────────┐ │
│ │ Main      │ │ Sidecar     │ │
│ │ Container │ │ Container   │ │
│ │ (App)     │ │ (Logging)   │ │
│ └───────────┘ └─────────────┘ │
│  공유: Network, Storage, IPC  │
└───────────────────────────────┘
```

### 왜 컨테이너가 아닌 Pod가 최소 단위인가

밀접하게 연관된 컨테이너(예: 앱 + 로그 수집기)는 같은 네트워크와 스토리지를 공유해야 효율적이다. 이들을 하나의 Pod로 묶으면 localhost로 통신하고 같은 Volume을 마운트할 수 있다. Pod 내부의 컨테이너는 항상 같은 노드에 배치되고 함께 생성/삭제된다.

### Pod 내 컨테이너 패턴

| 패턴 | 역할 | 예시 | 동작 방식 |
|------|------|------|-----------|
| **Sidecar** | 메인 컨테이너 보조 | 로그 수집, 프록시 (Envoy) | 메인 컨테이너와 함께 실행되며 공유 Volume이나 localhost를 통해 데이터를 주고받음 |
| **Init Container** | 초기화 작업 | DB 마이그레이션, 설정 다운로드 | 메인 컨테이너보다 **먼저** 실행되며 성공적으로 완료되어야 메인 컨테이너가 시작됨 |
| **Ambassador** | 외부 통신 대리 | DB 프록시, API 어댑터 | 메인 컨테이너가 localhost로 요청하면 Ambassador가 외부 서비스로 라우팅 |

---

## 2. Deployment

### 왜 Pod를 직접 생성하지 않고 Deployment를 사용하는가

Pod를 직접 생성하면 죽었을 때 자동 재생성이 안 된다. Deployment는 ReplicaSet을 통해 항상 원하는 수의 Pod를 유지하고, 이미지 변경 시 자동 롤링 업데이트와 롤백을 지원한다.

**Deployment**: Pod의 선언적 관리를 담당하는 워크로드 리소스이다.

```
Deployment → ReplicaSet → Pod × N

관계: Deployment가 ReplicaSet을 자동 생성
      ReplicaSet이 Pod 수를 원하는 상태로 유지
      이미지 업데이트 시 새 ReplicaSet 생성 → 롤링 업데이트
```

**ReplicaSet**: 지정된 수의 Pod 복제본이 항상 실행되도록 보장하는 리소스이다. Deployment가 자동으로 관리하므로 직접 생성하는 경우는 드물다.

### 롤링 업데이트

**롤링 업데이트(Rolling Update)**: 기존 버전의 Pod를 하나씩(또는 일부씩) 새 버전으로 교체하여 서비스 중단 없이 배포하는 전략이다.

```yaml
spec:
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 25%        # 추가 생성 허용 Pod 비율
      maxUnavailable: 25%  # 동시 중단 허용 Pod 비율
```

```
v1: [Pod] [Pod] [Pod]
          ↓ 롤링 업데이트
v2: [Pod] [Pod] [   ]  ← 하나씩 교체
v2: [Pod] [Pod] [Pod]  ← 완료
```

**maxSurge와 maxUnavailable의 의미**: replicas=4이고 maxSurge=25%, maxUnavailable=25%이면, 업데이트 중 최대 5개(4+1) Pod가 동시에 존재할 수 있고, 최소 3개(4-1) Pod가 항상 가용한 상태를 유지한다.

- `kubectl rollout undo` 로 이전 버전 즉시 롤백. 내부적으로 이전 ReplicaSet을 다시 활성화
- `kubectl rollout status` 로 진행 상태 확인

---

## 3. StatefulSet vs Deployment

### 왜 StatefulSet이 필요한가

Deployment의 Pod는 모두 동일하고 교체 가능하다. 그러나 데이터베이스, 메시지 큐 등 **상태가 있는 워크로드**는 각 인스턴스가 고유한 ID, 전용 저장소, 고정된 네트워크 주소를 가져야 한다.

**StatefulSet**: Pod마다 고유한 순서 번호, 고정된 네트워크 ID(Headless Service), 전용 PVC를 제공하는 워크로드 리소스이다.

| 구분 | Deployment | StatefulSet |
|------|------------|-------------|
| Pod 이름 | 랜덤 (web-abc123) | 순서 (web-0, web-1, web-2) |
| 네트워크 ID | 변경됨 | 고정 (Headless Service) |
| 스토리지 | 공유 PVC | Pod별 전용 PVC (volumeClaimTemplates) |
| 생성/삭제 순서 | 병렬 | 순차 (0→1→2 생성, 2→1→0 삭제) |
| 적합 워크로드 | Stateless (API 서버) | Stateful (DB, Kafka, ZK) |

### StatefulSet이 필요한 경우와 이유

| 워크로드 | 왜 StatefulSet이 필요한가 |
|----------|--------------------------|
| DB 클러스터 | Primary(web-0)와 Replica(web-1,2)를 구분해야 하고, 각 인스턴스가 전용 데이터 디렉토리를 가져야 함 |
| Kafka | 브로커 ID가 고정되어야 파티션 리더/팔로워 관계가 유지됨 |
| ZooKeeper | 쿼럼 형성 시 각 노드가 고유 ID(myid)로 서로를 식별해야 하며 순차 초기화 필요 |
| Elasticsearch | 노드별 데이터 디렉토리가 고정되어야 샤드 데이터가 유실되지 않음 |

---

## 4. DaemonSet

### 왜 DaemonSet이 필요한가

로그 수집, 모니터링 에이전트 등은 모든 노드에 정확히 1개씩 실행되어야 한다. Deployment로는 "모든 노드에 1개씩" 이라는 조건을 보장하기 어렵다. DaemonSet은 노드가 추가되면 자동으로 Pod를 배포하고, 노드가 제거되면 자동으로 정리한다.

**DaemonSet**: 모든 (또는 특정) 노드에 **정확히 1개의 Pod**를 실행하는 워크로드 리소스이다.

| 용도 | 예시 |
|------|------|
| 로그 수집 | Fluentd, Filebeat |
| 모니터링 | Node Exporter, Datadog Agent |
| 네트워크 | Calico, Cilium (CNI 플러그인) |
| 스토리지 | CSI Node Driver |

```
Node 1: [DaemonSet Pod]
Node 2: [DaemonSet Pod]
Node 3: [DaemonSet Pod]
새 Node 추가 → 자동으로 Pod 배포
```

---

## 5. Job / CronJob

### 왜 Job/CronJob이 필요한가

Deployment는 Pod가 죽으면 다시 시작하여 "항상 실행" 상태를 유지한다. 그러나 DB 백업, 데이터 처리 등 **완료되면 종료되어야 하는 작업**에는 적합하지 않다. Job은 작업이 성공적으로 완료될 때까지만 Pod를 실행하고, CronJob은 이를 주기적으로 반복한다.

**Job**: 지정된 횟수만큼 성공적으로 완료되면 종료되는 일회성 작업 리소스이다.

**CronJob**: 크론(cron) 스케줄에 따라 Job을 주기적으로 생성하는 리소스이다.

| 유형 | 설명 | 완료 조건 |
|------|------|-----------|
| **Job** | 일회성 작업 | 지정 횟수 성공 완료 |
| **CronJob** | 주기적 작업 | 스케줄에 따라 반복 |

```yaml
# CronJob 예시: 매일 자정 DB 백업
apiVersion: batch/v1
kind: CronJob
spec:
  schedule: "0 0 * * *"
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: backup
            image: postgres:16
            command: ["pg_dump", "-h", "db-svc"]
          restartPolicy: OnFailure
```

### Job 병렬 처리

```yaml
spec:
  completions: 10      # 총 10개 작업 완료 필요
  parallelism: 3       # 동시 3개 Pod 실행
  backoffLimit: 4      # 최대 4회 재시도
```

이 설정에서 K8s는 동시에 3개의 Pod를 실행하고, 하나가 완료되면 새로운 Pod를 시작하여 총 10개가 성공할 때까지 반복한다. Pod가 실패하면 최대 4회까지 재시도하며, 그래도 실패하면 Job 전체가 실패로 표시된다.

---

## 6. HPA / VPA

### 왜 오토스케일링이 필요한가

트래픽은 시간대, 이벤트, 계절에 따라 크게 변동한다. 항상 피크 트래픽에 맞춰 리소스를 배치하면 비용 낭비이고, 최소로 배치하면 피크 시 서비스 장애가 발생한다. 오토스케일링은 실시간 메트릭에 따라 Pod 수(HPA)나 리소스 크기(VPA)를 자동 조정한다.

### HPA (Horizontal Pod Autoscaler)

**HPA**: Pod의 CPU, 메모리 또는 커스텀 메트릭을 기반으로 Pod **수**를 자동으로 증감하는 리소스이다.

```
[Metrics Server] → CPU/Memory 수집
       ↓
[HPA Controller] → 현재 메트릭 vs 목표 비교
       ↓
[Deployment] → replicas 조정

목표: CPU 50% → 현재 80% → Pod 증가
목표: CPU 50% → 현재 30% → Pod 감소
```

**HPA 스케일링 계산 공식**:
```
desiredReplicas = ceil(currentReplicas × (currentMetricValue / desiredMetricValue))
```

예: 현재 3개 Pod, 평균 CPU 80%, 목표 50%이면:
`ceil(3 × (80/50)) = ceil(4.8) = 5개` → Pod 2개 추가

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
spec:
  scaleTargetRef:
    kind: Deployment
    name: web-app
  minReplicas: 3
  maxReplicas: 20
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 60
```

### VPA (Vertical Pod Autoscaler)

**VPA**: Pod의 **리소스 Request/Limit를 자동 조정**하는 리소스이다. 사용량 이력을 분석하여 적정 리소스 크기를 추천하거나 자동 적용한다.

| 모드 | 동작 |
|------|------|
| Off | 추천값만 제공 (적용 안 함) |
| Initial | 새 Pod 생성 시에만 적용 |
| Auto | 기존 Pod도 재시작하여 적용 |

### HPA와 VPA 동시 사용 시 충돌 문제와 해결

> **주의**: HPA와 VPA를 **같은 메트릭(CPU/메모리)으로 동시 사용하면 충돌**한다.

**충돌 원인**: HPA가 CPU 사용률에 따라 Pod 수를 늘리면 Pod당 CPU 사용률이 떨어지고, VPA는 "CPU를 적게 쓰니 Request를 줄이자"라고 판단한다. Request가 줄면 다시 사용률이 올라가 HPA가 반응하는 **피드백 루프**가 발생한다.

**권장 조합**:

| 조합 | HPA 메트릭 | VPA 역할 | 적합 상황 |
|------|-----------|----------|-----------|
| **조합 A** | CPU/메모리 (HPA만) | 사용 안 함 | 일반적인 Stateless 앱 |
| **조합 B** | 커스텀 메트릭 (RPS, 큐 길이 등) | CPU/메모리 자동 조정 | 트래픽 기반 스케일링이 필요한 앱 |
| **조합 C** | CPU/메모리 (HPA만) | Off 모드 (추천값만 참고) | 리소스 Request 적정화가 필요할 때 |

**조합 B**가 가장 이상적이다. HPA는 RPS(Requests Per Second)나 메시지 큐 깊이 같은 비즈니스 메트릭으로 Pod 수를 결정하고, VPA는 CPU/메모리 사용 이력으로 Pod 크기를 최적화한다. 이렇게 하면 메트릭이 겹치지 않아 충돌이 발생하지 않는다.

---

## 7. 실무 팁

| 항목 | 권장 사항 | 이유 |
|------|-----------|------|
| **리소스 설정** | Request는 평균 사용량, Limit은 피크 사용량 기준 (Request = 50~80% of Limit) | Request 이상은 보장, Limit 초과 시 CPU throttling 또는 OOM Kill |
| **Graceful Shutdown** | `terminationGracePeriodSeconds`를 앱 종료 시간에 맞춰 설정 (기본 30초) | 진행 중인 요청을 완료하고 연결을 정리할 시간 확보 |
| **PDB (PodDisruptionBudget)** | 프로덕션 Deployment는 반드시 설정 (minAvailable: 50% 또는 maxUnavailable: 1) | 노드 drain 등 자발적 중단 시에도 최소 가용 Pod 수 보장 |
| **HPA 쿨다운** | 스케일다운 안정화 시간 기본 300초, 빈번한 증감 방지 | 트래픽 급변 시 Pod가 반복적으로 생성/삭제되는 것(flapping) 방지 |
| **CronJob 동시성** | `concurrencyPolicy: Forbid`로 이전 작업 완료 전 새 작업 차단 | 이전 작업이 늦게 끝날 때 다음 주기가 겹쳐 리소스 경합 발생 방지 |

**PDB(PodDisruptionBudget)**: 자발적 중단(노드 업그레이드, 드레인 등) 시 동시에 중단될 수 있는 Pod의 최대 수를 제한하는 리소스이다.

---

## 참고문헌 (References)

- [Kubernetes Workloads - Official Documentation](https://kubernetes.io/docs/concepts/workloads/)
- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)
- [Horizontal Pod Autoscaler - Algorithm Details](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/#algorithm-details)
- [StatefulSet Basics](https://kubernetes.io/docs/tutorials/stateful-application/basic-stateful-set/)
- [Resource Management for Pods](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Pod Disruption Budgets](https://kubernetes.io/docs/tasks/run-application/configure-pdb/)
- [Vertical Pod Autoscaler - GitHub](https://github.com/kubernetes/autoscaler/tree/master/vertical-pod-autoscaler)
