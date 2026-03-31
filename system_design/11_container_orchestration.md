# 컨테이너와 오케스트레이션

## 1. 핵심 개념

### 컨테이너란?
애플리케이션과 실행에 필요한 모든 종속성(라이브러리, 설정 파일 등)을 하나의 패키지로 묶어 어떤 환경에서든 동일하게 실행할 수 있도록 하는 기술이다.

### VM vs 컨테이너

```
┌──── VM ─────────────┐    ┌──── Container ───────┐
│  [App A] [App B]    │    │  [App A] [App B]     │
│  [Bins]  [Bins]     │    │  [Bins]  [Bins]      │
│  [Guest OS][Guest OS]│    │                      │
│  [Hypervisor]       │    │  [Container Runtime]  │
│  [Host OS]          │    │  [Host OS]           │
│  [Hardware]         │    │  [Hardware]          │
└─────────────────────┘    └──────────────────────┘

VM: OS 단위 격리, 무겁지만 강한 격리
컨테이너: 프로세스 단위 격리, 가볍고 빠름
```

| 구분 | VM | 컨테이너 |
|------|-----|---------|
| 부팅 시간 | 수 분 | 수 초 |
| 크기 | 수 GB | 수십~수백 MB |
| 격리 수준 | 강함 (OS 수준) | 보통 (프로세스 수준) |
| 리소스 효율 | 낮음 (OS 중복) | 높음 (OS 공유) |
| 이식성 | 하이퍼바이저 의존 | 어디서든 동일 실행 |

### Docker 핵심 개념

```
Dockerfile → (빌드) → Image → (실행) → Container

Dockerfile: 이미지 빌드 명세서
Image: 실행 가능한 불변의 패키지
Container: 이미지의 실행 인스턴스
Registry: 이미지 저장소 (Docker Hub, ECR, GCR)
```

### Kubernetes (K8s)

컨테이너 오케스트레이션 플랫폼으로, 컨테이너의 배포, 확장, 관리를 자동화한다.

```
K8s 아키텍처:

[Control Plane (Master)]
  ├─ API Server: 모든 요청의 진입점
  ├─ etcd: 클러스터 상태 저장소
  ├─ Scheduler: Pod를 어느 노드에 배치할지 결정
  └─ Controller Manager: 원하는 상태 유지 관리

[Worker Nodes]
  ├─ kubelet: 노드에서 Pod 관리
  ├─ kube-proxy: 네트워크 규칙, 서비스 라우팅
  └─ Container Runtime: 컨테이너 실행 (containerd)
```

### K8s 핵심 오브젝트

```
Pod: 최소 배포 단위 (1개 이상의 컨테이너)
Deployment: Pod의 선언적 관리 (롤링 업데이트, 롤백)
Service: Pod에 대한 안정적인 네트워크 접근점
  - ClusterIP: 클러스터 내부 통신
  - NodePort: 노드의 포트로 외부 노출
  - LoadBalancer: 클라우드 LB와 연동
Ingress: HTTP/HTTPS 라우팅 (URL 기반)
ConfigMap/Secret: 설정 값/민감 정보 관리
HPA: Pod 수 자동 조정 (CPU/메모리 기반)
PVC: 영속적 스토리지 요청
Namespace: 리소스 논리적 분리
```

### 배포 전략

```
1. Rolling Update (기본)
   → 기존 Pod를 하나씩 새 버전으로 교체
   → 무중단 배포, 단 구/신 버전 공존 기간 존재

2. Blue/Green Deployment
   → 새 환경(Green)을 완전히 준비 후 한번에 전환
   → 빠른 롤백 가능, 리소스 2배 필요

3. Canary Deployment
   → 새 버전에 트래픽 일부(5~10%)만 전달
   → 문제 없으면 점진적으로 확대
   → 위험 최소화, 실제 사용자 피드백 확인
```

---

## 2. 서술형 예제 문제

### 문제 1
> 모놀리식 애플리케이션을 컨테이너 기반 아키텍처로 전환하는 과정과 고려사항을 서술하시오.

### 모범 답안

**1. 전환 필요성**

모놀리식 아키텍처는 전체 시스템이 하나의 배포 단위로 묶여 있어 부분적 확장이 어렵고, 하나의 모듈 변경이 전체 시스템에 영향을 준다. 컨테이너 기반으로 전환하면 독립적 배포, 확장, 기술 다양성을 확보할 수 있다.

**2. 단계별 전환 과정**

**(1단계) 컨테이너화 (Containerize)**
- 기존 모놀리식 애플리케이션을 그대로 Docker 이미지로 패키징한다
- Dockerfile을 작성하고, 환경별 설정을 환경변수로 외부화한다
- 로컬에서 컨테이너로 동작 확인 후 CI/CD 파이프라인에 통합한다

**(2단계) 오케스트레이션 도입**
- Kubernetes(EKS/GKE/AKS) 또는 ECS로 컨테이너를 운영한다
- Deployment, Service, Ingress를 설정하여 배포 자동화한다
- 헬스 체크(Liveness/Readiness Probe)를 설정한다
- HPA로 오토스케일링을 구성한다

**(3단계) 서비스 분리 (점진적)**
- 모놀리스에서 독립성이 높은 모듈부터 별도 컨테이너로 분리한다
- 분리 우선순위: 독립적 배포 필요성, 확장성 요구, 기술 스택 차이
- Strangler Fig 패턴: 기존 모놀리스 앞에 라우터를 두고, 분리된 서비스로 점진적 라우팅

**(4단계) 데이터 분리**
- 서비스별 독립 DB로 분리 (가장 어려운 단계)
- 공유 DB → 서비스별 스키마 분리 → 물리적 DB 분리
- 서비스 간 데이터는 API 또는 이벤트(Kafka)로 동기화

**3. 핵심 고려사항**

- **로깅/모니터링 중앙화**: 분산된 컨테이너의 로그를 ELK/Fluentd로 수집
- **서비스 디스커버리**: K8s Service, CoreDNS로 서비스 간 통신
- **시크릿 관리**: Kubernetes Secret, AWS Secrets Manager 활용
- **이미지 보안**: 베이스 이미지 최소화, 취약점 스캐닝 자동화
- **상태 관리**: 컨테이너는 무상태(Stateless)로 설계, 상태는 외부 저장소에

**4. 기대 효과**

- 배포 주기: 월 1회 → 일 수회 (CI/CD + 컨테이너)
- 장애 격리: 하나의 서비스 장애가 전체에 전파되지 않음
- 리소스 효율: VM 대비 3~5배 더 많은 워크로드 실행 가능
- 개발 환경 일관성: "내 로컬에선 되는데" 문제 해결

---

### 문제 2
> Kubernetes의 주요 오브젝트를 설명하고, 웹 서비스를 Kubernetes에 배포하는 구성을 서술하시오.

### 모범 답안

**1. 주요 오브젝트 설명**

- **Pod**: K8s의 최소 배포 단위. 하나 이상의 컨테이너를 포함하며, 같은 네트워크 네임스페이스를 공유한다.
- **Deployment**: Pod의 선언적 관리. 원하는 Pod 수를 유지하고, 롤링 업데이트와 롤백을 지원한다.
- **Service**: Pod 집합에 대한 안정적인 접근점. Pod가 생성/삭제되어도 고정된 IP/DNS를 제공한다.
- **Ingress**: HTTP/HTTPS 라우팅 규칙. URL 경로나 호스트명 기반으로 트래픽을 Service로 전달한다.
- **HPA (Horizontal Pod Autoscaler)**: CPU/메모리 등 메트릭 기반으로 Pod 수를 자동 조정한다.

**2. 웹 서비스 배포 구성**

```
[인터넷]
    ↓
[Ingress Controller (Nginx/ALB)]
    ↓ (호스트/경로 기반 라우팅)
[Service (ClusterIP)]
    ↓ (로드밸런싱)
[Deployment → Pod × 3]
    ↓
[ConfigMap] [Secret] [PVC]
```

**(1) Deployment 구성**
- 웹 서버 Pod를 3개 복제(replicas: 3)로 배포
- 리소스 제한(requests/limits) 설정: CPU 500m, Memory 512Mi
- Liveness Probe: `/health` 엔드포인트로 10초 간격 체크
- Readiness Probe: `/ready` 엔드포인트로 준비 상태 확인
- 롤링 업데이트: maxSurge 25%, maxUnavailable 25%

**(2) Service 구성**
- ClusterIP 타입으로 내부 로드밸런싱
- 포트 매핑: 80 → 8080 (컨테이너 포트)

**(3) Ingress 구성**
- 도메인 기반 라우팅: `www.example.com` → 웹 Service
- SSL/TLS 종료: cert-manager로 인증서 자동 발급
- `/api/*` → API Service, `/` → 웹 Service

**(4) HPA 구성**
- CPU 평균 사용률 60% 기준
- 최소 3개, 최대 20개 Pod

**(5) 설정 및 시크릿**
- ConfigMap: 환경변수, 설정 파일
- Secret: DB 비밀번호, API 키

**3. 무중단 배포**

새 버전 배포 시 Deployment의 이미지 태그를 변경하면 롤링 업데이트가 자동 수행된다. 새 Pod가 Readiness Probe를 통과해야 트래픽을 받기 시작하며, 문제 발생 시 `kubectl rollout undo`로 이전 버전으로 즉시 롤백한다.
