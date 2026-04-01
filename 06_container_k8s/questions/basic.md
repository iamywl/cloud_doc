# 컨테이너/K8s - 초급 문제

> Docker 기초, K8s 아키텍처, 핵심 오브젝트

---

### Q1. 컨테이너와 VM의 차이점을 설명하시오. `초급`

**키워드**: 커널 공유, namespace, cgroup, 격리 수준, 부팅 시간

<details><summary>답안 보기</summary>

#### 등장 배경

VM은 서버 통합(하나의 물리 서버에 여러 OS 실행)을 위해 등장했고, 컨테이너는 "한 번 빌드하면 어디서든 동일하게 실행"되는 이식성과 경량화를 위해 등장했다.

#### 핵심 차이

| 구분 | VM | 컨테이너 |
|------|-----|---------|
| 격리 | OS 수준 (Guest OS 포함) | 프로세스 수준 (커널 공유) |
| 부팅 | 수 분 | 수 초 |
| 크기 | 수 GB | 수십~수백 MB |
| 리소스 효율 | 낮음 (OS 중복) | 높음 (커널 공유) |
| 보안 격리 | 강함 | 보통 (커널 공유 위험) |

#### 왜 컨테이너가 빠르고 가벼운가

VM은 **하이퍼바이저(Hypervisor)** 가 하드웨어를 에뮬레이션하고, 그 위에 Guest OS 전체(커널 + 시스템 데몬)를 부팅해야 한다. 컨테이너는 이미 실행 중인 호스트 커널 위에 프로세스만 격리하여 실행하므로 Guest OS가 불필요하다.

#### namespace와 cgroup의 격리 메커니즘

컨테이너는 Linux 커널의 **namespace**(격리)와 **cgroup**(제한)을 조합한 격리된 프로세스이다.

**namespace의 동작 방식**: `clone()` 시스템 콜에 격리 플래그를 전달하여, 프로세스가 볼 수 있는 리소스 범위를 제한한다.
- **PID namespace**: 컨테이너 내부에서 PID 1번부터 시작하는 독립된 프로세스 트리를 생성. 호스트의 다른 프로세스가 보이지 않음
- **NET namespace**: 컨테이너마다 독립된 네트워크 스택(IP 주소, 라우팅 테이블, 포트)을 할당. 컨테이너 A와 B가 모두 80번 포트를 사용해도 충돌 없음
- **MNT namespace**: 컨테이너마다 독립된 파일시스템 마운트 포인트 제공
- **UTS/IPC/USER namespace**: 호스트네임, 프로세스 간 통신, 사용자 ID를 각각 격리

**cgroup(Control Group)의 동작 방식**: 프로세스 그룹의 리소스 사용량에 상한선을 설정한다.
- `cpu.cfs_quota_us=50000` (100000 주기 중 50000 = 0.5 CPU 할당)
- `memory.limit_in_bytes=536870912` (512Mi, 초과 시 OOM Killer가 프로세스 종료)
- Docker의 `--cpus=0.5 --memory=512m` 옵션이 내부적으로 이 cgroup 파일에 값을 기록함

VM처럼 별도 OS를 포함하지 않아 가볍고 빠르지만, 커널을 공유하므로 VM보다 격리 수준이 낮다.

</details>

---

### Q2. Docker의 이미지 레이어 구조와 빌드 최적화 기법을 설명하시오. `초급`

**키워드**: 레이어 캐싱, 멀티스테이지 빌드, 베이스 이미지, .dockerignore

<details><summary>답안 보기</summary>

#### 등장 배경

Docker 이미지를 단일 파일로 관리하면 매번 전체를 다시 빌드/전송해야 한다. 레이어 구조는 **변경된 부분만 빌드/전송**하여 빌드 속도와 저장 공간을 최적화하기 위해 도입되었다.

#### 레이어 구조의 동작 원리

Docker 이미지는 **읽기 전용 레이어의 스택**으로 구성된다. Dockerfile의 각 명령(FROM, RUN, COPY)이 하나의 레이어를 생성한다.

- 레이어는 이미지 간 공유 가능 — 10개 앱이 같은 `python:3.11-slim` 베이스를 사용하면 해당 레이어(~80MB)는 디스크에 1번만 저장됨
- **Copy-on-Write**: 컨테이너가 읽기 전용 레이어의 파일을 수정할 때, 해당 파일을 R/W 레이어로 복사한 후 수정. 원본 레이어는 불변

#### 빌드 최적화 기법

| 기법 | 효과 | 동작 원리 |
|------|------|-----------|
| **레이어 캐싱** | 빌드 시간 절약 | 변경되지 않은 레이어는 캐시에서 재사용. 자주 변경되는 COPY는 가장 마지막에 배치 |
| **멀티스테이지 빌드** | 이미지 크기 축소 (수백MB → 수MB) | 빌드 스테이지에서 컴파일, 실행 스테이지에는 바이너리만 복사 |
| **.dockerignore** | 빌드 컨텍스트 축소 | .git, node_modules 등 불필요 파일을 Docker 데몬에 전송하지 않음 |
| **최소 베이스 이미지** | 보안/크기 개선 | alpine(5MB), distroless(2MB, 셸 없음), scratch(0MB) |

**캐시 무효화 규칙**: 한 레이어가 변경되면 그 레이어와 **그 위의 모든 레이어** 캐시가 무효화된다. 따라서:
```dockerfile
# 좋은 예: 의존성 설치를 소스코드 복사보다 먼저 배치
COPY go.mod go.sum ./     # 의존성 정의 (변경 드묾) → 캐시 유지
RUN go mod download        # 의존성 설치 → 캐시 유지
COPY . .                   # 소스코드 (자주 변경) → 여기만 재빌드
```

</details>

---

### Q3. K8s Control Plane의 각 구성 요소를 설명하시오. `초급`

**키워드**: API Server, etcd, Scheduler, Controller Manager

<details><summary>답안 보기</summary>

#### 등장 배경

Docker가 단일 서버에서 컨테이너를 실행하는 문제를 해결했지만, 수십~수천 대의 서버에서 컨테이너를 운영하려면 스케줄링, 자가 치유, 오케스트레이션이 필요했다. K8s는 Google의 내부 시스템 Borg의 경험을 바탕으로 이를 해결했다.

#### Control Plane 구성 요소

| 구성 요소 | 역할 | 동작 방식 |
|-----------|------|-----------|
| **API Server** | 모든 통신의 중심점 | 인증→인가→Admission Control 파이프라인으로 요청 처리. etcd에 대한 유일한 접근점 |
| **etcd** | 클러스터 상태 저장소 | Raft 합의 알고리즘으로 3~5개 노드 간 데이터 일관성 보장. 쿼럼(과반수)이 동의해야 쓰기 성공 |
| **Scheduler** | Pod를 최적 노드에 배치 | 필터링(불가 노드 제외) → 스코어링(후보 순위) 2단계 |
| **Controller Manager** | Desired State vs Current State 차이를 조정 (Reconcile) | ReplicaSet, Node, Job 등 여러 컨트롤러를 하나의 프로세스로 실행 |

#### Worker Node 구성

| 구성 요소 | 역할 | 동작 방식 |
|-----------|------|-----------|
| **kubelet** | Pod 라이프사이클 관리 | API Server에서 PodSpec 수신, Probe(Liveness/Readiness/Startup) 실행 |
| **kube-proxy** | Service 네트워크 규칙 | iptables(순차 매칭, O(n)) 또는 IPVS(해시 매칭, O(1)) 모드로 트래픽 라우팅 |
| **Container Runtime** | 컨테이너 실행 | containerd(K8s 기본), CRI-O(Red Hat). CRI 표준 인터페이스 준수 |

#### 핵심 철학

**선언적 모델**: "무엇이 되어야 하는지" 정의하면 K8s가 자동으로 조정. 같은 YAML을 여러 번 적용해도 동일 결과(멱등성).

</details>

---

### Q4. Pod, Deployment, Service의 관계를 설명하시오. `초급`

**키워드**: 최소 배포 단위, ReplicaSet, Label Selector, 롤링 업데이트

<details><summary>답안 보기</summary>

#### 왜 이 3가지가 필요한가

- **Pod**: 컨테이너를 실행하는 최소 단위이지만, 죽으면 자동 복구가 안 됨
- **Deployment**: Pod의 자동 복구, 스케일링, 롤링 업데이트를 담당
- **Service**: Pod IP는 재생성 시 변경되므로, 고정된 접근점(안정적 IP/DNS)이 필요

```
Deployment → ReplicaSet → Pod × N ← Service (Label Selector)
```

| 오브젝트 | 역할 | 동작 방식 |
|----------|------|-----------|
| **Pod** | 최소 배포 단위. 1개 이상의 컨테이너 포함 | 같은 Pod 내 컨테이너는 네트워크(localhost), 스토리지(Volume) 공유 |
| **Deployment** | Pod의 선언적 관리 | ReplicaSet 자동 생성. 이미지 업데이트 시 새 ReplicaSet 생성하여 롤링 업데이트 |
| **Service** | Pod에 대한 안정적 네트워크 접근점 | Label Selector로 대상 Pod 동적 발견. Pod 재생성 시에도 Service IP/DNS는 고정 |

**롤링 업데이트 동작**: Deployment가 이미지 변경을 감지 → 새 ReplicaSet 생성 → 새 Pod를 하나씩 생성하면서 기존 Pod를 하나씩 종료 → 모든 Pod가 새 버전으로 교체. `kubectl rollout undo`로 이전 ReplicaSet을 재활성화하여 즉시 롤백 가능.

</details>

---

### Q5. K8s Service의 유형(ClusterIP, NodePort, LoadBalancer)을 비교하시오. `초급`

**키워드**: 내부 통신, 외부 노출, 클라우드 LB

<details><summary>답안 보기</summary>

#### 왜 여러 Service 유형이 필요한가

모든 서비스가 외부에 노출되어야 하는 것은 아니다. DB는 내부에서만 접근해야 하고, 웹 서버는 외부에 노출해야 한다. Service 유형은 접근 범위를 제어한다.

| 유형 | 접근 범위 | 포트 | 사용 사례 |
|------|-----------|------|-----------|
| **ClusterIP** | 클러스터 내부만 | 가상 IP (10.96.x.x) | 서비스 간 내부 통신 (가장 많이 사용) |
| **NodePort** | 외부 (노드IP:포트) | 30000~32767 | 개발/테스트 (프로덕션 비권장) |
| **LoadBalancer** | 외부 (클라우드 LB) | 80/443 등 | 프로덕션 외부 노출 |
| **ExternalName** | 외부 DNS | 없음 | 외부 서비스 참조 (CNAME) |

**ClusterIP 동작 방식**: kube-proxy가 iptables/IPVS 규칙을 생성하여, 가상 IP(ClusterIP)로 들어오는 트래픽을 Label Selector와 매칭되는 Pod들에게 라운드 로빈으로 분배한다.

**LoadBalancer 동작 방식**: 클라우드 프로바이더(AWS, GCP)가 외부 로드밸런서를 자동 생성하고, 해당 LB의 IP를 Service에 할당한다. 프로덕션에서는 Ingress(L7 라우팅)로 여러 서비스를 하나의 LB로 통합하는 것이 비용 효율적이다.

**CoreDNS를 통한 접근**: `<svc>.<ns>.svc.cluster.local` 형식으로 DNS 이름으로 접근. 같은 네임스페이스에서는 `<svc>`만으로 접근 가능.

</details>

---

### Q6. ConfigMap과 Secret의 차이와 사용 방법을 설명하시오. `초급`

**키워드**: 설정 데이터, 민감 정보, 환경변수, 볼륨 마운트

<details><summary>답안 보기</summary>

#### 왜 ConfigMap/Secret이 필요한가

설정값을 컨테이너 이미지에 하드코딩하면, 환경(dev/staging/prod)마다 이미지를 따로 빌드해야 한다. ConfigMap/Secret으로 설정을 분리하면 동일한 이미지를 환경별 다른 설정으로 실행할 수 있다.

| 구분 | ConfigMap | Secret |
|------|-----------|--------|
| 용도 | 비민감 설정 (DB 호스트, 로그 레벨) | 민감 정보 (비밀번호, API 키) |
| 인코딩 | 평문 | Base64 인코딩 (암호화가 아님!) |
| 크기 제한 | 1MB | 1MB |
| 암호화 | 없음 | etcd 암호화 설정 가능 (EncryptionConfiguration) |

**사용 방법**:
- **환경변수**: `envFrom: configMapRef/secretRef`. Pod 생성 시 주입, 변경 시 Pod 재시작 필요
- **볼륨 마운트**: 파일로 마운트 (설정 파일, 인증서). ConfigMap 업데이트 시 자동 갱신 (수 분 지연)
- **Command Args**: 컨테이너 실행 인자로 전달

**Secret 보안 강화**: Base64는 `echo 'YWRtaW4=' | base64 -d`로 즉시 복호화되므로 암호화가 아니다. 실제 보안을 위해서는:
1. etcd 암호화 활성화 (저장 시 AES 암호화)
2. RBAC으로 Secret 접근 권한 최소화
3. External Secrets Operator로 Vault/AWS Secrets Manager에서 시크릿 관리
4. SealedSecrets/SOPS로 Git 저장 시 암호화

</details>

---

### Q7. Liveness Probe와 Readiness Probe의 차이를 설명하시오. `초급`

**키워드**: 자가 치유, 트래픽 제어, 재시작, Service 제외

<details><summary>답안 보기</summary>

#### 왜 Probe가 필요한가

컨테이너가 실행 중(프로세스가 살아있음)이더라도 애플리케이션이 정상 동작하지 않을 수 있다. 데드락에 걸리거나, DB 연결이 끊어지거나, 초기화가 아직 완료되지 않았을 수 있다. Probe는 이런 상황을 자동으로 감지하고 대응한다.

| Probe | 실패 시 동작 | 목적 | 체크 대상 |
|-------|-------------|------|-----------|
| **Liveness** | 컨테이너 **재시작** | 데드락/무한루프 감지, 자가 치유 | "앱이 살아있는가?" |
| **Readiness** | Service에서 **제외** (트래픽 차단) | 초기화/의존성 준비 완료 확인 | "트래픽을 받을 준비가 되었는가?" |
| **Startup** | Liveness 체크 지연 | 시작 시간 긴 앱 보호 | "초기화가 완료되었는가?" |

```yaml
livenessProbe:
  httpGet:
    path: /health
    port: 8080
  initialDelaySeconds: 15    # 첫 체크까지 대기 시간
  periodSeconds: 10          # 체크 간격

readinessProbe:
  httpGet:
    path: /ready
    port: 8080
  initialDelaySeconds: 5
  periodSeconds: 5
```

**Probe 유형**: HTTP GET (응답 코드 200~399), TCP Socket (포트 연결), exec (명령어 실행, 종료 코드 0)

**무중단 배포의 핵심**: 롤링 업데이트 시 새 Pod가 Readiness Probe를 통과해야 Service에 등록되어 트래픽을 받기 시작한다. Probe 없이 배포하면 초기화 중인 Pod에 트래픽이 전달되어 에러가 발생할 수 있다.

**Startup Probe의 역할**: Java 앱처럼 시작에 60초 이상 걸리는 앱에서, Startup Probe가 성공할 때까지 Liveness Probe 체크를 지연한다. Startup Probe가 없으면 Liveness Probe가 초기화 중에 실패하여 무한 재시작 루프에 빠질 수 있다.

</details>

---

### Q8. K8s의 배포 전략(Rolling Update, Blue/Green, Canary)을 비교하시오. `초급`

**키워드**: 무중단, 리소스, 롤백, 트래픽 분할

<details><summary>답안 보기</summary>

#### 왜 여러 배포 전략이 필요한가

모든 애플리케이션의 배포 위험도가 같지 않다. 내부 도구는 빠른 롤링 업데이트로 충분하지만, 수백만 사용자의 결제 서비스는 소수 사용자로 먼저 검증해야 한다. 각 전략은 **속도, 안전성, 비용**의 트레이드오프가 다르다.

| 전략 | 방식 | 장점 | 단점 | 적합 상황 |
|------|------|------|------|-----------|
| **Rolling Update** | 기존 Pod를 하나씩 새 버전으로 교체 | 무중단, 리소스 효율 | 신/구 버전 공존 기간 발생 | 대부분의 일반 배포 |
| **Blue/Green** | 새 환경 준비 후 한번에 전환 | 빠른 롤백, 버전 혼재 없음 | 리소스 2배 필요 | DB 스키마 변경 등 호환성 주의 시 |
| **Canary** | 새 버전에 5~10% 트래픽만 전달 | 위험 최소화, 실사용자 검증 | 구현 복잡 | 사용자 영향이 큰 핵심 서비스 |

#### 각 전략의 구현 방법

- **Rolling Update**: K8s Deployment **기본 전략**. `maxSurge`(추가 생성 허용 비율), `maxUnavailable`(동시 중단 허용 비율)로 속도 조절
- **Blue/Green**: 두 Deployment(blue/green) 생성 후, Service의 Label Selector를 `version: blue` → `version: green`으로 전환. 롤백은 다시 `blue`로 전환
- **Canary**: Argo Rollouts 또는 Istio 트래픽 분할로 구현. Prometheus 메트릭(성공률, 지연시간) 기반으로 자동 승격/롤백 가능

</details>

---

## 참고문헌 (References)

- [Docker Documentation - Get Started](https://docs.docker.com/get-started/)
- [Kubernetes Concepts - Official Documentation](https://kubernetes.io/docs/concepts/)
- [Kubernetes Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/)
- [Configure Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Deployments - Kubernetes Documentation](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Linux namespaces - man7.org](https://man7.org/linux/man-pages/man7/namespaces.7.html)
