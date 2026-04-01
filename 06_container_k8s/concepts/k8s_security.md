# K8s 보안

## 등장 배경

컨테이너 환경은 전통적인 서버 환경보다 공격 표면이 넓다. 컨테이너는 호스트 커널을 공유하고, 네트워크가 기본적으로 모든 Pod 간 통신을 허용하며, 이미지 레지스트리에서 검증 없이 이미지를 가져올 수 있다. 2018~2019년에 발생한 Tesla 클라우드 해킹 사건(K8s 대시보드 미인증 노출)과 다수의 컨테이너 탈출 취약점(CVE-2019-5736, runc 취약점)은 컨테이너 보안의 중요성을 일깨웠다.

K8s는 이 문제를 **심층 방어(Defense in Depth)** 전략으로 해결한다. 하나의 보안 계층이 뚫려도 다음 계층이 방어하도록, API 접근 제어부터 런타임 이상 감지까지 여러 계층에 보안을 적용한다.

---

## 1. 보안 심층 방어 (Defense in Depth)

**심층 방어(Defense in Depth)**: 단일 보안 메커니즘에 의존하지 않고, 여러 계층에 보안 제어를 배치하여 한 계층이 우회되어도 다른 계층이 방어하는 전략이다.

```
┌─ 클러스터 외부 ─────────────────────────┐
│  WAF, DDoS 방어, 네트워크 방화벽        │
├─ API Server 접근 ────────────────────────┤
│  인증(AuthN) → 인가(AuthZ) → Admission  │
├─ 워크로드 보안 ──────────────────────────┤
│  Pod Security, SecurityContext          │
├─ 네트워크 보안 ──────────────────────────┤
│  NetworkPolicy, mTLS (Service Mesh)     │
├─ 데이터 보안 ────────────────────────────┤
│  Secret 암호화, etcd 암호화             │
├─ 런타임 보안 ────────────────────────────┤
│  이미지 스캐닝, 정책 엔진, 런타임 탐지  │
└──────────────────────────────────────────┘
```

### 각 계층이 방어하는 공격 시나리오

| 계층 | 방어 대상 | 없을 때의 위험 |
|------|-----------|---------------|
| API Server 접근 | 미인증 API 접근 | 누구든 kubectl로 클러스터 제어 가능 |
| 워크로드 보안 | 컨테이너 탈출, 권한 상승 | root로 실행된 컨테이너가 호스트 파일시스템에 접근 |
| 네트워크 보안 | 내부 횡이동(lateral movement) | 한 Pod 침해 시 DB, 내부 서비스까지 접근 |
| 데이터 보안 | 시크릿 유출 | etcd 백업 파일에서 평문 비밀번호 추출 |
| 런타임 보안 | 알려지지 않은 공격 | 암호화폐 채굴, 데이터 탈취가 탐지 없이 진행 |

---

## 2. RBAC (Role-Based Access Control)

### 왜 RBAC이 필요한가

K8s API는 클러스터의 모든 리소스를 생성/삭제/수정할 수 있는 강력한 인터페이스이다. 모든 사용자와 서비스에 동일한 권한을 부여하면, 개발자가 실수로 프로덕션 네임스페이스의 리소스를 삭제하거나, 침해된 Pod가 전체 클러스터를 제어할 수 있다. **RBAC**은 "누가(Subject) 무엇을(Resource) 어떻게(Verb) 할 수 있는가"를 세밀하게 제어한다.

### RBAC 구성 요소

```
Subject (누가)     → RoleBinding → Role (무엇을 할 수 있는가)
- User                            - Resources: pods, services
- Group                           - Verbs: get, list, create, delete
- ServiceAccount

Namespace 범위: Role + RoleBinding
Cluster 범위:   ClusterRole + ClusterRoleBinding
```

**Role**: 특정 네임스페이스 내에서 허용되는 작업을 정의하는 규칙 집합이다.

**ClusterRole**: 클러스터 전체에 적용되는 권한 규칙이다. 네임스페이스에 속하지 않는 리소스(Node, PV 등)에 대한 접근을 정의할 때 사용한다.

**RoleBinding/ClusterRoleBinding**: Subject와 Role을 연결하는 오브젝트이다.

```yaml
# Role: default 네임스페이스의 Pod 읽기 권한
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  namespace: default
  name: pod-reader
rules:
- apiGroups: [""]
  resources: ["pods"]
  verbs: ["get", "watch", "list"]
---
# RoleBinding: developer 사용자에게 pod-reader 역할 부여
kind: RoleBinding
metadata:
  namespace: default
  name: read-pods
subjects:
- kind: User
  name: developer
roleRef:
  kind: Role
  name: pod-reader
```

### 최소 권한 원칙 (Principle of Least Privilege)

**최소 권한 원칙**: 각 사용자/서비스에 업무 수행에 필요한 **최소한의 권한만** 부여하는 보안 원칙이다.

| 실천 사항 | 이유 |
|-----------|------|
| ClusterRole 대신 네임스페이스 단위 Role 사용 | ClusterRole은 모든 네임스페이스에 영향. 침해 시 피해 범위 확대 |
| 와일드카드(`*`) 권한 부여 금지 | `resources: ["*"]`는 Secret 포함 모든 리소스에 접근 가능 |
| ServiceAccount별 최소 권한 부여 | 기본 SA는 불필요한 권한을 가질 수 있음 |
| 정기적 권한 감사 | `kubectl auth can-i --list --as=system:serviceaccount:default:my-sa`로 확인 |

---

## 3. ServiceAccount

### 왜 ServiceAccount가 필요한가

Pod 내 애플리케이션이 K8s API를 호출해야 하는 경우가 있다(예: Operator가 다른 리소스를 관리). 이때 사람이 아닌 **Pod의 ID**가 필요하다. **ServiceAccount**는 Pod가 API Server와 통신할 때 사용하는 ID이다.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-sa
automountServiceAccountToken: false  # 불필요 시 토큰 마운트 차단
```

| 보안 설정 | 이유 |
|-----------|------|
| 네임스페이스별 `default` ServiceAccount 자동 생성 | 기본 SA를 사용하면 의도치 않은 권한이 부여될 수 있음 |
| **기본 SA 사용 금지**: 전용 SA 생성 후 최소 권한 부여 | 기본 SA에 바인딩된 권한이 모든 Pod에 적용됨 |
| `automountServiceAccountToken: false`로 불필요한 토큰 마운트 차단 | API 접근이 불필요한 Pod에 토큰이 마운트되면 침해 시 API 호출 수단이 됨 |
| IRSA(EKS) / Workload Identity(GKE)로 클라우드 리소스 접근 | K8s SA를 클라우드 IAM 역할에 매핑하여 Pod별로 필요한 클라우드 권한만 부여 |

---

## 4. Pod Security Standards (PSS)

### 왜 Pod 수준 보안이 필요한가

RBAC은 "누가 Pod를 생성할 수 있는가"를 제어하지만, "어떤 Pod가 생성될 수 있는가"는 제어하지 않는다. 권한이 있는 사용자가 root 권한, 호스트 네트워크 접근, 커널 모듈 로드 등 위험한 설정으로 Pod를 만들 수 있다. **PSS(Pod Security Standards)** 는 Pod의 보안 수준을 정의하는 3가지 프로필이다.

| 프로필 | 제한 수준 | 적합 대상 |
|--------|-----------|-----------|
| **Privileged** | 제한 없음 | 시스템 데몬 (CNI, CSI) — 호스트 리소스 접근이 필수인 워크로드 |
| **Baseline** | 기본 보안 | 일반 워크로드 — 알려진 위험한 설정만 차단 |
| **Restricted** | 최대 보안 | 프로덕션 권장 — 최소 권한 원칙 적용 |

### Restricted 프로필 주요 제한

```yaml
securityContext:
  runAsNonRoot: true           # root 실행 차단
  readOnlyRootFilesystem: true # 읽기 전용 rootFS
  allowPrivilegeEscalation: false  # 권한 상승 차단
  capabilities:
    drop: ["ALL"]              # 모든 Linux 권한 제거
  seccompProfile:
    type: RuntimeDefault       # seccomp 프로필 적용
```

| 설정 | 왜 필요한가 |
|------|------------|
| `runAsNonRoot: true` | root(UID 0)로 실행 시 컨테이너 탈출 취약점의 영향 범위가 호스트까지 확장 |
| `readOnlyRootFilesystem: true` | 공격자가 악성 바이너리를 쓰거나 설정 파일을 변조하는 것을 차단 |
| `allowPrivilegeEscalation: false` | setuid 비트 등을 통한 권한 상승 공격 차단 |
| `drop: ["ALL"]` | Linux capabilities(네트워크 설정, 시스템 시간 변경 등)를 모두 제거하여 공격 표면 최소화 |
| `seccompProfile: RuntimeDefault` | seccomp(secure computing mode)으로 불필요한 시스템 콜(mount, reboot 등) 차단 |

---

## 5. OPA / Gatekeeper / Kyverno

### 왜 정책 엔진이 필요한가

PSS는 Pod 보안에 한정되지만, 실제 운영에서는 "latest 태그 금지", "특정 레지스트리만 허용", "리소스 Request 필수" 등 다양한 정책이 필요하다. **정책 엔진**은 K8s API Server의 **Admission Webhook**으로 동작하여, 리소스 생성 시 규칙 위반을 차단한다.

**Admission Webhook**: API Server가 리소스를 etcd에 저장하기 전에 외부 웹훅을 호출하여 유효성 검증(Validating) 또는 변경(Mutating)을 수행하는 메커니즘이다.

| 도구 | 정책 언어 | 특징 |
|------|-----------|------|
| **OPA Gatekeeper** | Rego (범용 정책 언어) | 범용 정책 엔진, 학습 곡선 높음. K8s 외 환경에서도 사용 가능 |
| **Kyverno** | YAML (K8s 네이티브) | K8s 리소스와 동일한 형식으로 정책 작성. 학습 용이 |

### 정책 예시

```yaml
# Kyverno: latest 태그 사용 금지
apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: disallow-latest-tag
spec:
  validationFailureAction: Enforce
  rules:
  - name: require-image-tag
    match:
      resources:
        kinds: ["Pod"]
    validate:
      message: "latest 태그는 사용할 수 없습니다."
      pattern:
        spec:
          containers:
          - image: "!*:latest"
```

### 주요 정책 항목

| 정책 | 목적 | 왜 필요한가 |
|------|------|------------|
| latest 태그 차단 | 이미지 버전 고정 | latest는 어떤 버전인지 불명확하고, 같은 태그로 다른 이미지가 배포될 수 있음 |
| root 실행 차단 | 권한 상승 방지 | 컨테이너 탈출 시 호스트에 미치는 영향 최소화 |
| 리소스 Request/Limit 필수 | 리소스 관리 | 미설정 시 한 Pod가 노드 전체 리소스를 소진하여 다른 Pod에 영향 |
| 신뢰할 수 있는 Registry만 허용 | 악성 이미지 방지 | 외부 공개 레지스트리의 이미지에 악성 코드가 포함될 수 있음 |
| NetworkPolicy 필수 | 네트워크 격리 보장 | NetworkPolicy 없이 배포된 Pod는 모든 다른 Pod에 접근 가능 |

---

## 6. 이미지 보안

### 왜 이미지 보안 파이프라인이 필요한가

컨테이너 이미지는 OS 패키지, 라이브러리를 포함하며, 이 중 알려진 취약점(CVE)이 포함될 수 있다. Sysdig 2024 보고서에 따르면 프로덕션 이미지의 87%에 High 또는 Critical 취약점이 1개 이상 존재한다. 이미지 빌드-배포-실행 전 과정에 보안 검사를 통합해야 한다.

```
개발 → Dockerfile Lint (hadolint)
  → Build → 이미지 스캔 (Trivy/Grype)
    → 서명 (cosign)
      → Registry Push
        → Admission Control (서명 검증)
          → 런타임 모니터링 (Falco)
```

| 단계 | 도구 | 역할 |
|------|------|------|
| 빌드 시 | Trivy, Grype | **CVE(Common Vulnerabilities and Exposures)**: 공개적으로 알려진 보안 취약점 데이터베이스. 스캐너가 이미지의 패키지를 CVE 데이터베이스와 대조하여 취약점을 발견 |
| 빌드 시 | hadolint | Dockerfile 모범 사례 검증 (예: latest 태그 사용, root 실행 경고) |
| 배포 시 | cosign + Sigstore | 이미지 서명 및 검증. 이미지가 빌드 파이프라인을 거쳤음을 암호학적으로 보장 |
| 런타임 | Falco | 커널 시스템 콜을 모니터링하여 비정상 활동을 실시간 탐지 |

### Falco 탐지 예시

**Falco**: CNCF 졸업 프로젝트로, Linux 커널의 시스템 콜을 모니터링하여 비정상 행위를 실시간으로 탐지하는 런타임 보안 도구이다.

| 이벤트 | 심각도 | 의미 |
|--------|--------|------|
| 컨테이너 내 셸 실행 | Warning | 디버깅 또는 공격자가 셸을 획득한 상황 |
| /etc/shadow 읽기 | Critical | 사용자 비밀번호 해시 탈취 시도 |
| 예상외 아웃바운드 연결 | Warning | 데이터 유출 또는 C2 서버 통신 가능성 |

---

## 7. 네트워크 보안

### 왜 Zero Trust가 필요한가

전통적인 네트워크 보안은 "내부 네트워크는 신뢰"하는 경계 기반 보안이었다. 컨테이너 환경에서는 Pod가 동적으로 생성/삭제되고, 같은 클러스터에 여러 팀의 워크로드가 공존하므로, **내부 네트워크도 신뢰하지 않는 Zero Trust** 모델이 필요하다.

**Zero Trust**: "어떤 네트워크 위치도, 어떤 ID도 기본적으로 신뢰하지 않는다"는 보안 모델이다.

```
1. Default Deny: 모든 통신 차단 (NetworkPolicy)
2. 명시적 허용: 필요한 통신만 NetworkPolicy로 개방
3. mTLS: Service Mesh(Istio/Cilium)로 서비스 간 양방향 인증 + 암호화
4. 인증서 자동 갱신: cert-manager + Let's Encrypt
```

| 레이어 | 도구 | 제어 수준 | 동작 방식 |
|--------|------|-----------|-----------|
| L3/L4 | NetworkPolicy (Calico) | IP/포트 기반 | Source/Destination IP와 포트 번호로 허용/차단 |
| L7 | Cilium NetworkPolicy | HTTP 경로/메서드 기반 | `GET /api/users`는 허용하지만 `DELETE /api/users`는 차단 가능 |
| 암호화 | Istio mTLS | 서비스 간 TLS | 모든 서비스 간 통신을 자동으로 TLS 암호화 |

---

## 8. 클라우드별 K8s 보안 서비스

| 기능 | AWS (EKS) | GCP (GKE) | Azure (AKS) |
|------|-----------|-----------|-------------|
| IAM 연동 | IRSA (IAM Roles for SA) | Workload Identity | Azure AD Workload Identity |
| 이미지 스캔 | ECR Image Scanning | Artifact Analysis | Microsoft Defender |
| 정책 엔진 | 직접 설치 (Kyverno/OPA) | Policy Controller (내장) | Azure Policy for AKS |
| 감사 로그 | CloudTrail + API Server Audit | Cloud Audit Logs | Azure Monitor |

**IRSA(IAM Roles for Service Accounts)**: EKS에서 K8s ServiceAccount에 AWS IAM 역할을 매핑하는 기능이다. Pod가 AWS 리소스(S3, DynamoDB 등)에 접근할 때 노드의 IAM 역할이 아닌 Pod별 최소 권한을 부여할 수 있다.

### 실무 팁

| 우선순위 | 보안 조치 | 이유 |
|----------|-----------|------|
| 1 (즉시) | RBAC 최소 권한 | 모든 보안의 기초. 구현 비용 낮음 |
| 2 (즉시) | SecurityContext (root 차단) | 컨테이너 탈출 시 피해 범위 최소화 |
| 3 (단계적) | NetworkPolicy | 내부 횡이동 차단. 잘못된 정책은 서비스 장애를 유발하므로 단계적 도입 |
| 4 (CI 통합) | 이미지 스캔 | 알려진 취약점 차단. CI 파이프라인에 통합 |
| 5 (안정 후) | 정책 엔진 | 조직 전체 정책 강제. 운영 안정화 후 도입 |
| 6 (성숙기) | 런타임 모니터링 (Falco) | 알려지지 않은 공격 탐지 |

- `automountServiceAccountToken: false`는 API Server 접근이 불필요한 모든 Pod에 설정
- 이미지 태그 대신 digest 사용 시 변조 방지 가능 (`image: nginx@sha256:abc123...`). 태그는 동일한 이름으로 다른 이미지를 push할 수 있지만, digest는 이미지 내용의 해시이므로 변경 불가.

---

## 참고문헌 (References)

- [Kubernetes Security Best Practices - CNCF](https://www.cncf.io/blog/2022/06/07/top-7-kubernetes-security-best-practices/)
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [RBAC - Kubernetes Documentation](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kyverno Documentation](https://kyverno.io/docs/)
- [Falco - Cloud Native Runtime Security](https://falco.org/docs/)
- [Sysdig 2024 Cloud-Native Security and Usage Report](https://sysdig.com/2024-cloud-native-security-and-usage-report/)
- [CVE-2019-5736 - runc container breakout](https://nvd.nist.gov/vuln/detail/CVE-2019-5736)
