# 컨테이너/K8s - 고급 문제

> Operator, 보안 심층 방어, 클러스터 운영, Service Mesh, 멀티클러스터

---

### Q1. Operator 패턴의 개념과 Reconcile Loop 동작 원리를 설명하시오. `고급`

**키워드**: CRD, Custom Controller, Desired/Current State, kubebuilder

<details><summary>답안 보기</summary>

#### 등장 배경

Helm으로 DB를 설치할 수는 있지만, 페일오버, 백업, 버전 업그레이드 같은 **Day-2 운영**은 자동화할 수 없다. Operator는 운영 전문가의 지식("Primary가 죽으면 가장 최신 WAL을 가진 Replica를 승격한다")을 코드로 구현하여 K8s 네이티브 방식으로 자동화한다.

#### 핵심 구조

**CRD(Custom Resource Definition)**: K8s API를 확장하여 `kind: PostgresCluster` 같은 사용자 정의 리소스를 생성하는 메커니즘.

**Operator = CRD + Custom Controller**

```
Watch Event (CRD 변경 감지)
  → Desired State (CRD spec) vs Current State (실제 리소스)
    → 차이 있음 → 조정 작업 수행 → 재큐잉 (일정 시간 후 재확인)
    → 차이 없음 → 완료 (다음 이벤트 대기)
```

이는 K8s 내장 컨트롤러(ReplicaSet Controller)와 **동일한 패턴의 확장**이다. 차이점은 도메인 특화 로직(DB 페일오버, 인증서 갱신 등)이 포함된다는 것이다.

#### 대표 사례

| Operator | 자동화하는 운영 작업 |
|----------|---------------------|
| **CloudNativePG** | PostgreSQL HA, 자동 페일오버, WAL 기반 PITR 백업, 롤링 업데이트 |
| **cert-manager** | Let's Encrypt TLS 인증서 자동 발급, 만료 전 자동 갱신 |
| **Strimzi** | Kafka 클러스터 관리, 토픽/사용자 CRD, 롤링 업데이트 |

#### Operator 성숙도 모델 — 구체적 구현 기준

| 레벨 | 이름 | 구체적 구현 기준 | 예시 |
|------|------|-----------------|------|
| **Level 1** | 기본 설치 | CRD spec으로 설치 파라미터 정의. Controller가 Deployment, Service, ConfigMap 등 기본 리소스 생성 | `kubectl apply -f postgres.yaml`로 3노드 클러스터 생성 |
| **Level 2** | 업그레이드 | CRD spec 변경 시 롤링 업데이트 자동 수행. 설정 변경(max_connections 등)을 무중단으로 적용 | PostgreSQL 16.1→16.2 업그레이드를 Replica→Primary 순서로 자동 수행 |
| **Level 3** | 전체 라이프사이클 | **자동 백업/복구**: CronJob 기반 백업, PITR 지원. **자동 페일오버**: 헬스체크 기반 장애 감지(~10초), Replica 승격 자동 처리 | Primary 장애 → 10초 내 자동 페일오버. 일일 S3 백업 + WAL 아카이브 |
| **Level 4** | 메트릭 기반 | Prometheus 메트릭 수집/노출 내장. 성능 지표(쿼리 지연, 연결 수)에 따른 **자동 튜닝** | 연결 수 증가 감지 → max_connections 자동 조정. 커스텀 Grafana 대시보드 자동 생성 |
| **Level 5** | 자동 파일럿 | 워크로드 패턴 학습. 예측 기반 리소스 조정. 이상 탐지 및 자동 대응 | 트래픽 패턴 학습으로 피크 전 스케일아웃. 아직 이론적 수준에 가까움 |

현재 CloudNativePG, Strimzi 등 주요 Operator는 Level 3~4 수준이다.

**개발 프레임워크**: kubebuilder(K8s SIG 공식), Operator SDK(Red Hat, Helm/Ansible 래핑 지원)

</details>

---

### Q2. K8s 보안 심층 방어(Defense in Depth) 전략을 계층별로 설명하시오. `고급`

**키워드**: RBAC, PSS, NetworkPolicy, Secret 암호화, Falco, OPA

<details><summary>답안 보기</summary>

#### 왜 심층 방어가 필요한가

컨테이너 환경은 커널 공유, 기본 허용 네트워크, 이미지 레지스트리 등 공격 표면이 넓다. 단일 보안 계층은 우회 가능하므로, 여러 계층에 보안을 배치하여 한 계층이 뚫려도 다음 계층이 방어한다.

#### 5개 보안 계층

| 계층 | 도구/설정 | 핵심 | 방어 대상 공격 |
|------|-----------|------|---------------|
| **인증·인가** | RBAC, ServiceAccount | 최소 권한, ClusterRole 지양 | 미인증 API 접근, 권한 남용 |
| **워크로드** | PSS Restricted, SecurityContext | root 차단, 읽기 전용 rootFS | 컨테이너 탈출, 권한 상승 |
| **네트워크** | NetworkPolicy, mTLS | Default Deny + 화이트리스트 | 내부 횡이동(lateral movement) |
| **데이터** | etcd 암호화, External Secrets | Base64 ≠ 암호화, Vault 연동 | 시크릿 유출, etcd 백업 노출 |
| **런타임** | Trivy, OPA/Kyverno, Falco | 이미지 스캔, 정책 강제, 이상 탐지 | 알려진/알려지지 않은 공격 |

#### 구현 우선순위와 이유

| 순서 | 조치 | 이유 |
|------|------|------|
| 1 (즉시) | RBAC 최소 권한 | 모든 보안의 기초. 구현 비용 낮고 효과 큼 |
| 2 (즉시) | SecurityContext 설정 (`runAsNonRoot: true`, `readOnlyRootFilesystem: true`) | 컨테이너 탈출 시 피해 범위 최소화 |
| 3 (단계적) | NetworkPolicy Default Deny | 잘못된 정책은 서비스 장애 유발. Audit 모드로 먼저 검증 |
| 4 (CI 통합) | 이미지 스캔 (Trivy) | CI 파이프라인에 통합하여 취약한 이미지 배포 차단 |
| 5 (안정 후) | 정책 엔진 (Kyverno: latest 태그 차단, root 차단, Request 필수) | 조직 전체 정책 강제. 운영 안정화 후 도입 |
| 6 (성숙기) | 런타임 모니터링 (Falco) | 셸 실행, 비정상 아웃바운드 연결 등 실시간 탐지 |

#### Kyverno vs OPA Gatekeeper

| 항목 | Kyverno | OPA Gatekeeper |
|------|---------|---------------|
| 정책 언어 | **YAML** (K8s 네이티브) | **Rego** (범용 정책 언어) |
| 학습 곡선 | 낮음 (K8s YAML 아는 사람이면 바로 작성) | 높음 (Rego 언어 학습 필요) |
| 변경(Mutating) | 네이티브 지원 | 제한적 |
| K8s 외 사용 | X | O (API, Terraform 등) |

소규모~중규모 팀에는 Kyverno가 적합하고, 조직 전체의 통합 정책 엔진이 필요하면 OPA Gatekeeper를 고려한다.

</details>

---

### Q3. K8s 클러스터 업그레이드 전략과 고려사항을 설명하시오. `고급`

**키워드**: In-Place Rolling, Blue/Green, API Deprecation, PDB, 버전 건너뛰기 금지

<details><summary>답안 보기</summary>

#### 왜 클러스터 업그레이드가 복잡한가

K8s는 3~4개월마다 마이너 버전이 릴리즈되고, 각 버전에서 API가 deprecated/removed될 수 있다. 업그레이드 중에는 Control Plane과 Worker Node의 버전이 일시적으로 다르며, 이 과정에서 워크로드가 중단될 수 있다.

#### 업그레이드 전략

| 전략 | 방식 | 장점 | 단점 | 적합 상황 |
|------|------|------|------|-----------|
| **In-Place Rolling** | Control Plane → Worker 순차 업그레이드 | 비용 효율 | 롤백 복잡 | 관리형 서비스(EKS/GKE) |
| **Blue/Green** | 새 클러스터 구축 후 트래픽 전환 | 즉시 롤백 (이전 클러스터 유지) | 2배 비용, Stateful 데이터 이전 필요 | 자체 관리 클러스터, 대규모 변경 |

#### 핵심 고려사항

| 항목 | 상세 | 확인 방법 |
|------|------|-----------|
| **버전 건너뛰기 금지** | 1.28→1.29만 가능, 1.28→1.30 불가 | K8s 공식 버전 정책: 인접 마이너 버전만 지원 |
| **API Deprecation** | 이전 버전에서 사용하던 API가 제거될 수 있음 | `pluto` 또는 `kubent` 도구로 deprecated API 사전 확인 |
| **Addon 호환성** | CNI, CSI, Ingress Controller 버전 호환 | 각 Addon의 K8s 호환 매트릭스 확인 |
| **PDB 설정** | 업그레이드 중 최소 Pod 유지 | `minAvailable` 또는 `maxUnavailable`로 가용성 보장 |
| **Drain 순서** | Cordon(새 Pod 스케줄링 차단) → Drain(기존 Pod 축출) → 업그레이드 → Uncordon | `kubectl drain --ignore-daemonsets --delete-emptydir-data` |

#### 관리형 서비스(EKS/GKE) 업그레이드 방식

Control Plane은 클라우드가 자동 업그레이드한다. Worker Node는 **새 Node Group 생성 → 트래픽 이전 → 기존 Node Group 삭제** 방식(Blue/Green Node Group)이 권장된다. In-Place 업그레이드보다 롤백이 쉽다.

</details>

---

### Q4. Service Mesh(Istio/Cilium)의 필요성과 구현 방식을 비교하시오. `고급`

**키워드**: Sidecar, eBPF, mTLS, 트래픽 관리, 관측성

<details><summary>답안 보기</summary>

#### 왜 Service Mesh가 필요한가

MSA에서 서비스 수가 증가하면, **서비스 간 통신 관리**(보안, 관측성, 트래픽 제어)를 각 서비스에 구현하는 것이 비현실적이다. 재시도 로직, 서킷 브레이커, TLS 인증서 관리를 모든 서비스에 언어/프레임워크별로 중복 구현해야 하기 때문이다.

Service Mesh는 이러한 통신 관련 기능을 애플리케이션 코드에서 분리하여 **인프라 레이어에서 처리**한다.

#### Service Mesh가 필요한 시점

- 서비스 수 10개 이상으로 서비스 간 통신 복잡도 증가
- 서비스 간 **mTLS**(양방향 TLS 인증 + 암호화)가 보안 요구사항
- 카나리 배포, 서킷 브레이커 등 고급 트래픽 관리 필요
- 분산 트레이싱으로 요청 흐름 추적 필요

#### 3대 기능

| 기능 | 설명 | 왜 애플리케이션에 넣지 않는가 |
|------|------|-------------------------------|
| **트래픽 관리** | 카나리, 서킷 브레이커, 재시도 | 모든 서비스에 동일 로직 중복 구현 불가 |
| **보안** | mTLS (서비스 간 양방향 인증 + 암호화) | 수백 개 서비스의 인증서 관리/갱신을 수동으로 할 수 없음 |
| **관측성** | 분산 트레이싱, 메트릭, 액세스 로그 | 코드 변경 없이 모든 서비스 간 통신을 자동으로 관측 |

#### Istio vs Cilium Service Mesh

| 항목 | Istio | Cilium Service Mesh |
|------|-------|---------------------|
| 방식 | **Envoy Sidecar** 주입 (Pod마다 프록시 추가) | **eBPF** (커널 레벨 처리, Sidecar 없음) |
| 리소스 오버헤드 | 높음 (Pod당 약 50~100MB 메모리, 0.1 CPU) | 낮음 (노드 레벨 처리) |
| mTLS | Envoy 간 TLS (Pod 레벨) | Node 레벨 TLS |
| L7 가시성 | Envoy 기반 (매우 상세) | eBPF 기반 (HTTP, gRPC, Kafka) |
| 기능 풍부도 | 가장 풍부 (장애 주입, 트래픽 미러링, 인증 정책 등) | 성장 중 (핵심 기능 지원, 고급 기능은 점진적 추가) |
| 적합 상황 | 기능 풍부함이 필요한 대규모 MSA | 경량화와 성능이 중요한 환경 |

**Istio Sidecar 동작**: 모든 Pod에 Envoy 프록시가 자동 주입된다. Pod 간 모든 트래픽이 Envoy를 경유하여, 트래픽 제어/인증/관측이 투명하게 적용된다. 단, Pod 수 × Sidecar 리소스의 오버헤드가 발생한다.

**Cilium eBPF 동작**: 커널의 eBPF 프로그램이 네트워크 패킷을 직접 처리한다. Sidecar 없이 kube-proxy를 완전 대체하고, L7 프로토콜 가시성까지 제공한다.

</details>

---

### Q5. 프로덕션 K8s 클러스터의 모니터링/관측성 전략을 설계하시오. `고급`

**키워드**: 메트릭, 로깅, 트레이싱, Prometheus, OpenTelemetry, SLO

<details><summary>답안 보기</summary>

#### 왜 메트릭/로깅/트레이싱 3가지 모두 필요한가

- **메트릭**: "현재 CPU 80%, 에러율 2%" — 시스템 상태를 숫자로 파악. 알림 트리거
- **로깅**: "14:32:15에 NullPointerException 발생" — 구체적 이벤트 확인. 디버깅
- **트레이싱**: "요청이 API→인증→DB→캐시 순서로 흘렀고, DB에서 200ms 소요" — 요청 흐름과 병목 파악

세 가지는 상호 보완적이며, 하나만으로는 장애 원인을 빠르게 파악하기 어렵다.

#### 관측성 3대 축

| 축 | 도구 | 수집 대상 |
|----|------|-----------|
| **메트릭** | Prometheus + Grafana | CPU, 메모리, RPS, 에러율, P99 지연 |
| **로깅** | Fluent Bit + Loki/ELK | 애플리케이션 로그, 감사 로그 |
| **트레이싱** | OpenTelemetry + Jaeger/Tempo | 서비스 간 요청 흐름, 지연 분석 |

**OpenTelemetry(OTel)**: CNCF의 벤더 중립 관측성 표준. 메트릭/로그/트레이스를 단일 SDK로 수집하여 다양한 백엔드(Prometheus, Jaeger, Datadog 등)로 전송. 특정 벤더에 종속되지 않음.

#### SLO 기반 알림

**SLI(Service Level Indicator)**: 서비스 품질을 측정하는 지표. 예: 요청 성공률, P99 지연.
**SLO(Service Level Objective)**: SLI에 대한 목표값. 예: 99.9% 가용성, P99 < 200ms.
**Error Budget**: SLO에서 허용하는 실패 예산. 99.9% SLO = 월 43분의 다운타임 허용.

전통적 알림("CPU > 80% → 알림")은 잡음이 많다. **SLO 기반 알림**은 "Error Budget 소진 속도가 기준을 초과할 때만 알림"하여 진짜 사용자에게 영향이 있는 상황에만 대응한다.

**Burn Rate Alert**: Error Budget이 소진되는 속도를 감시. 예: 1시간 내 Error Budget의 2%가 소진되면 Critical 알림.

#### 핵심 알림 규칙

| 지표 | 조건 | 심각도 | 이유 |
|------|------|--------|------|
| Pod CrashLoopBackOff | 5분 이상 | Critical | backoff 재시도 3~4회 실패. 자가 치유 실패 |
| 5xx 에러율 | > 1% | Critical | SLO 99.9% 기준으로 위반 상태 |
| P99 지연 | > 500ms | Warning | 사용자 경험 저하. 원인 파악 필요 |
| PVC 사용률 | > 85% | Warning | 100%에서 I/O 에러. 볼륨 확장에 시간 필요 |
| Node NotReady | 3분 이상 | Critical | kubelet 기본 보고 주기 감안 시 확실한 장애 |

</details>

---

### Q6. 멀티클러스터 K8s 관리 전략과 도구를 설명하시오. `고급`

**키워드**: 페더레이션, 서비스 디스커버리, GitOps, Crossplane

<details><summary>답안 보기</summary>

#### 왜 멀티클러스터가 필요한가

단일 클러스터에 모든 워크로드를 운영하면 **단일 장애점**이 된다. 또한 다음과 같은 요구사항은 단일 클러스터로 충족하기 어렵다:

| 요구사항 | 설명 |
|----------|------|
| **멀티리전** 배포 | 사용자와 가까운 리전에서 서비스하여 지연 감소 |
| **환경 격리** | dev/staging/prod를 완전히 분리하여 서로 영향 차단 |
| **팀별 격리** | 팀별 클러스터로 리소스 경합과 보안 경계 분리 |
| **장애 격리** | 한 클러스터 장애가 전체 서비스에 영향 주지 않도록 |
| **규제 준수** | 특정 데이터가 특정 리전에만 저장되어야 하는 경우 (GDPR 등) |

#### 관리 전략

| 전략 | 설명 | 도구 |
|------|------|------|
| **Fleet Management** | 중앙에서 여러 클러스터에 동일 앱/정책 배포 | ArgoCD ApplicationSet, Fleet, Rancher |
| **서비스 메시** | 클러스터 간 서비스 통신 | Istio Multi-cluster, Submariner |
| **인프라 관리** | 클러스터 자체를 CRD로 선언적 관리 | Crossplane, Cluster API |

#### ArgoCD ApplicationSet

```yaml
# 여러 클러스터에 동일 앱 배포
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
spec:
  generators:
  - clusters:
      selector:
        matchLabels:
          env: production
  template:
    spec:
      source:
        repoURL: https://github.com/org/manifests.git
        path: overlays/prod
      destination:
        server: '{{server}}'
```

`env: production` 레이블이 있는 **모든 클러스터**에 동일한 매니페스트를 자동 배포한다. 새 클러스터가 추가되면 자동으로 포함된다.

#### 클러스터 간 서비스 디스커버리

**Istio Multi-cluster** 또는 **Submariner**로 클러스터 간 Service DNS를 해석한다. 클러스터 A의 Pod가 클러스터 B의 Service를 동일한 DNS(`svc.ns.svc.cluster.local`)로 호출할 수 있다.

#### Crossplane

**Crossplane**: AWS RDS, S3, GCP Cloud SQL 등 **클라우드 리소스를 K8s CRD로 선언적 관리**하는 도구이다. CNCF 졸업 프로젝트.

```yaml
# kubectl로 AWS RDS 생성
apiVersion: rds.aws.crossplane.io/v1alpha1
kind: RDSInstance
spec:
  forProvider:
    engine: postgres
    instanceClass: db.r6g.large
```

이렇게 하면 인프라(RDS, S3)와 앱(Deployment, Service)을 **동일한 GitOps 워크플로우**(Git → ArgoCD → 클러스터)로 관리할 수 있다. Terraform 대비 K8s 네이티브 통합이 장점이며, Reconcile Loop로 인프라 상태를 지속적으로 동기화한다.

</details>

---

## 참고문헌 (References)

- [Operator Pattern - Kubernetes](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/)
- [Operator Capability Levels - OperatorFramework](https://sdk.operatorframework.io/docs/overview/operator-capabilities/)
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Istio Documentation](https://istio.io/latest/docs/)
- [Cilium Service Mesh](https://docs.cilium.io/en/stable/network/servicemesh/)
- [Crossplane Documentation](https://docs.crossplane.io/latest/)
- [OpenTelemetry - CNCF](https://opentelemetry.io/docs/)
- [SLO-based Alerting - Google SRE Book](https://sre.google/workbook/alerting-on-slos/)
