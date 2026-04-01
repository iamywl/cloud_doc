# Service Mesh

## 1. 등장 배경: 왜 Service Mesh가 필요한가?

### 모놀리식에서 마이크로서비스로의 전환과 새로운 문제

모놀리식(Monolithic) 아키텍처에서는 모든 기능이 하나의 프로세스 안에서 함수 호출로 통신했다. 함수 호출은 같은 메모리 공간 내에서 일어나므로 실패할 확률이 거의 없고, 지연시간도 무시할 수 있는 수준(나노초)이다.

그런데 마이크로서비스 아키텍처(MSA)로 전환하면, 기존의 함수 호출이 **네트워크 호출(HTTP/gRPC)**로 바뀐다. 네트워크 호출은 본질적으로 불안정하다:

```
모놀리식에서 MSA로 전환 시 발생하는 문제:

  함수 호출 (모놀리식):
    orderService.createOrder()  → 항상 성공 (같은 프로세스)
    실패 확률: ~0%, 지연: ~1µs

  네트워크 호출 (MSA):
    HTTP POST http://order-service:8080/orders  → 실패할 수 있음
    실패 원인: 네트워크 장애, 서버 과부하, 타임아웃, DNS 해석 실패...
    지연: ~1ms~100ms (1000배 이상)

  따라서 모든 서비스에 다음 로직이 필요해진다:
    - 재시도(Retry): 일시적 장애 시 자동 재시도
    - 서킷 브레이커(Circuit Breaker): 장애 서비스 호출을 일시 차단하여 연쇄 장애 방지
    - 타임아웃: 응답이 없으면 일정 시간 후 포기
    - TLS 암호화: 서비스 간 통신 암호화
    - 로깅/트레이싱: 어느 서비스에서 오류가 발생했는지 추적

  문제:
    → 10개 서비스에 같은 로직을 10번 구현해야 한다
    → 서비스가 Java, Go, Python 등 다양한 언어로 작성되면 각 언어별로 라이브러리가 필요
    → "재시도 3회, 타임아웃 5초" 같은 정책을 일관되게 적용하기 어렵다
```

**Service Mesh**는 이 문제를 해결하기 위해 등장했다. 각 서비스 옆에 **프록시(Proxy)**를 배치하여, 네트워크 통신과 관련된 모든 기능(재시도, 서킷 브레이커, TLS, 로깅 등)을 프록시가 대신 처리한다. 애플리케이션 코드를 수정할 필요가 없다.

**Service Mesh**란? 마이크로서비스 간 통신(East-West Traffic)을 인프라 레벨에서 관리하는 전용 네트워크 계층이다. **East-West Traffic**이란 데이터센터/클러스터 내부에서 서비스 간에 오가는 트래픽을 말한다 (외부↔내부 트래픽인 North-South Traffic과 구분).

---

## 2. Istio 아키텍처

Istio는 가장 널리 사용되는 Service Mesh 구현체로, Google, IBM, Lyft가 공동 개발했다. **Control Plane**(설정 관리)과 **Data Plane**(실제 트래픽 처리)으로 나뉜다.

- **Control Plane**: 트래픽 규칙, 인증서, 서비스 디스커버리 정보를 관리하고, Data Plane의 프록시들에 설정을 배포한다
- **Data Plane**: 각 서비스 옆에 배치된 프록시(Envoy)가 실제 트래픽을 가로채서 처리한다

```
┌──────────────── Control Plane ──────────────────┐
│                                                  │
│  ┌───────────────── Istiod ──────────────────┐  │
│  │  Pilot    : 서비스 디스커버리, 트래픽 규칙   │  │
│  │  Citadel  : X.509 인증서 발급/갱신, mTLS   │  │
│  │  Galley   : 설정 검증 및 배포               │  │
│  └───────────────────────────────────────────┘  │
│  (Istiod는 Pilot, Citadel, Galley를 하나로 통합한 단일 바이너리)│
└──────────────────────┬───────────────────────────┘
                  xDS API (설정 동적 배포)
                  ↓ xDS는 Envoy의 설정 동적 배포 프로토콜이다.
                  ↓ 프록시를 재시작하지 않고도 라우팅 규칙, 인증서 등을
                  ↓ 실시간으로 업데이트할 수 있다.
┌──────────────────────▼───────────────────────────┐
│                 Data Plane                        │
│                                                  │
│  ┌──────────┐          ┌──────────┐              │
│  │Service A │          │Service B │              │
│  │ ┌──────┐ │  mTLS    │ ┌──────┐ │              │
│  │ │Envoy │ │←────────→│ │Envoy │ │              │
│  │ │Proxy │ │          │ │Proxy │ │              │
│  │ └──────┘ │          │ └──────┘ │              │
│  └──────────┘          └──────────┘              │
└──────────────────────────────────────────────────┘
```

---

## 3. 사이드카 패턴 (Sidecar Pattern)

**사이드카 패턴**이란 메인 애플리케이션 컨테이너 옆에 보조 컨테이너를 추가로 배치하는 Kubernetes 디자인 패턴이다. Istio에서는 Envoy Proxy를 사이드카로 배치한다.

```
Pod 내부 구조:

  ┌─────────────── Pod ───────────────┐
  │                                    │
  │  ┌──────────┐   ┌──────────────┐  │
  │  │ App      │   │ Envoy Proxy  │  │
  │  │ Container│──→│ (Sidecar)    │  │
  │  │ :8080    │   │ :15001       │  │
  │  └──────────┘   └──────┬───────┘  │
  │                        │          │
  └────────────────────────┼──────────┘
                           │
                    모든 트래픽 가로채기
                    (iptables REDIRECT)

  동작 방식:
  1. Pod 생성 시, Istio가 자동으로 Envoy 컨테이너를 주입 (sidecar injection)
  2. iptables 규칙으로 Pod의 모든 인바운드/아웃바운드 트래픽을 Envoy 포트로 리다이렉트
  3. App은 localhost:8080만 리슨 — 네트워크 로직을 전혀 모른다
  4. Envoy가 트래픽을 가로채서 재시도, TLS, 메트릭 수집 등을 수행한 뒤 전달
  → App 코드 수정 불필요
```

### Envoy Proxy 핵심 기능

**Envoy**는 Lyft에서 개발한 고성능 L7 프록시로, C++로 작성되었다. CNCF graduated 프로젝트이다.

| 기능 | 동작 메커니즘 |
|------|-------------|
| **L7 라우팅** | HTTP 요청의 Path, Host, Header를 분석하여 적절한 서비스로 전달 |
| **로드밸런싱** | Round Robin, Least Request, Ring Hash 등 다양한 알고리즘 지원 |
| **서킷 브레이커** | 연속 오류 횟수를 추적하여 임계치 초과 시 해당 서비스 호출을 일시 차단 |
| **재시도** | 5xx 에러, 연결 실패 시 설정된 횟수만큼 자동 재시도 (조건과 횟수 설정 가능) |
| **타임아웃** | 요청별 타임아웃 설정. 응답이 없으면 지정 시간 후 연결 종료 |
| **Rate Limiting** | 서비스별 초당 요청 수 제한. 과부하 방지 |
| **메트릭 수집** | 모든 요청에 대해 RPS, 지연시간, 에러율 등을 Prometheus 형식으로 자동 노출 |

---

## 4. mTLS (Mutual TLS)

### 일반 TLS vs mTLS

**TLS(Transport Layer Security)**는 네트워크 통신을 암호화하는 프로토콜이다. 일반적인 HTTPS에서는 **서버만** 인증서로 자신을 증명한다 (클라이언트는 서버가 진짜인지 확인하지만, 서버는 클라이언트가 누구인지 모른다).

**mTLS(Mutual TLS)**는 **클라이언트와 서버 양쪽 모두** 인증서를 교환하여 상호 인증하는 방식이다. 두 서비스가 서로 "상대방이 진짜 해당 서비스가 맞는지"를 검증한 후에만 통신한다.

```
일반 TLS (단방향):
  클라이언트 → 서버 인증서 검증 → 암호화 통신
  (서버만 자신을 증명)

mTLS (상호 인증):
  클라이언트 ←→ 서버 양쪽 인증서 교환 및 검증
  (양쪽 모두 자신을 증명)

Istio mTLS 자동화 과정:
  1. Citadel(CA)이 각 서비스의 Envoy에 X.509 인증서를 자동 발급
     (X.509는 인증서의 표준 형식으로, 서비스의 ID 정보를 포함)
  2. 인증서 자동 갱신 (기본 24시간 — 인증서 유출 시 피해를 최소화하기 위해 짧은 수명)
  3. Envoy가 다른 서비스의 Envoy와 TLS Handshake를 자동 수행
  4. 서비스 코드 변경 없이 Zero Trust 통신 구현

mTLS 모드:
  STRICT:     mTLS만 허용 — 인증서 없는 평문 요청은 거부
  PERMISSIVE: mTLS + 평문 모두 허용 — 기존 서비스를 점진적으로 메시에 편입할 때 사용
  DISABLE:    mTLS 비활성화
```

**Zero Trust**란? "네트워크 내부라고 해서 신뢰하지 않는다"는 보안 원칙이다. 전통적인 경계 보안(방화벽 안쪽은 안전하다는 가정)과 달리, 모든 통신에서 인증과 암호화를 요구한다.

---

## 5. 트래픽 관리

### 카나리 배포

새 버전을 전체 트래픽의 일부에만 먼저 배포하여, 문제가 없는지 확인한 후 점진적으로 확대하는 방식이다. Istio의 VirtualService 리소스로 트래픽 비율을 제어한다.

```yaml
# VirtualService: v1에 90%, v2에 10% 트래픽 분배
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
spec:
  hosts:
  - my-service
  http:
  - route:
    - destination:
        host: my-service
        subset: v1      # 기존 안정 버전
      weight: 90         # 90%의 트래픽
    - destination:
        host: my-service
        subset: v2      # 새 버전
      weight: 10         # 10%의 트래픽만 새 버전으로
```

### 서킷 브레이커

**서킷 브레이커(Circuit Breaker)**는 전기 회로의 차단기에서 영감을 받은 패턴이다. 호출 대상 서비스에서 연속적으로 오류가 발생하면, 일정 시간 동안 해당 서비스로의 요청을 차단하여 **연쇄 장애(Cascading Failure)**를 방지한다.

```
상태 전이:
  CLOSED (정상) → 오류 임계치 초과 → OPEN (차단)
  OPEN → 설정된 시간 경과 → HALF-OPEN (시험 요청 1건 허용)
  HALF-OPEN → 성공 → CLOSED (정상 복구)
  HALF-OPEN → 실패 → OPEN (다시 차단)
```

```yaml
# DestinationRule: 연속 5회 5xx 에러 시 30초간 차단
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
spec:
  host: my-service
  trafficPolicy:
    outlierDetection:
      consecutive5xxErrors: 5       # 연속 5xx 에러 5회 발생 시
      interval: 10s                 # 10초 간격으로 검사
      baseEjectionTime: 30s         # 30초간 해당 인스턴스를 풀에서 제거
      maxEjectionPercent: 50        # 최대 50%의 인스턴스만 제거 (전체 차단 방지)
```

### 장애 주입 (Fault Injection)

운영 환경의 장애 상황을 의도적으로 시뮬레이션하여, 재시도/서킷 브레이커/타임아웃 설정이 올바르게 동작하는지 검증하는 기법이다. **Chaos Engineering**의 일환이다.

```
의도적 장애 주입:

  지연 주입: 10%의 요청에 5초 지연 추가
  → "타임아웃이 3초로 설정되어 있다면, 이 요청은 타임아웃될 것이다" 검증

  오류 주입: 5%의 요청에 503 반환
  → "서킷 브레이커가 연속 5회 503 후 회로를 열 것인가" 검증
```

---

## 6. Observability (관측성)

**관측성(Observability)**이란 시스템의 외부 출력(로그, 메트릭, 트레이스)만으로 시스템 내부 상태를 이해할 수 있는 능력이다. 마이크로서비스 환경에서는 요청이 여러 서비스를 거치므로, "어디에서 문제가 발생했는가"를 파악하기 어렵다. Envoy가 모든 트래픽을 경유하므로, 코드 수정 없이 자동으로 관측 데이터를 수집할 수 있다.

| 영역 | 도구 | 제공 정보 |
|------|------|----------|
| **메트릭** | Prometheus + Grafana | RPS(초당 요청 수), 지연시간(P50/P99), 에러율 — 서비스의 전반적 상태를 수치로 파악 |
| **트레이싱** | Jaeger, Zipkin | 분산 트레이싱 — 하나의 요청이 서비스 A → B → C를 거칠 때 각 구간의 소요 시간을 시각화 |
| **로그** | Fluentd → ELK/OpenSearch | 개별 요청의 상세 정보 — 에러 메시지, 스택 트레이스 등 |
| **서비스 맵** | Kiali | 서비스 간 의존관계와 트래픽 흐름을 그래프로 시각화 |

---

## 7. 도입 판단 기준

### 도입 권장

- 마이크로서비스 10개 이상
- 서비스 간 mTLS 인증 필수 (금융, 의료 — PCI-DSS, HIPAA 등 컴플라이언스)
- 카나리 배포, A/B 테스트가 빈번
- 서비스가 다양한 언어/프레임워크로 작성되어 공통 라이브러리 적용이 어려움

### 도입 비권장

- 모놀리식 또는 서비스 5개 미만 — 메시 관리 오버헤드가 이점을 초과
- 팀의 Kubernetes 운영 역량 부족 — Istio 자체가 복잡한 시스템이므로 학습 비용이 높음
- 레이턴시 오버헤드 민감 (+2~3ms) — Envoy 경유로 요청당 2~3ms 추가 (P99 기준 5~10ms)
- 리소스 오버헤드 부담 (+15~20% CPU/메모리) — Pod마다 Envoy 사이드카가 추가되므로

### 대안 기술

| 대안 | 특징 |
|------|------|
| **Linkerd** | Istio보다 가볍고 단순. Rust 기반 경량 프록시(linkerd2-proxy) 사용. 학습 곡선이 낮음 |
| **Consul Connect** | HashiCorp 제품. VM + Kubernetes 혼합 환경 지원 |
| **AWS App Mesh** | AWS 관리형 Service Mesh. Envoy 기반이지만 AWS가 Control Plane을 관리 |
| **Cilium** | eBPF 기반으로 커널 레벨에서 네트워킹을 처리. 사이드카 없이(sidecar-less) 메시 구현 가능 |

---

## 8. Istio Ambient Mode

**Ambient Mode**란 Istio의 새로운 아키텍처(2023년 알파, 2024년 안정화)로, 사이드카 없이 Service Mesh를 구현하는 방식이다.

기존 사이드카 방식의 문제:
- Pod마다 Envoy가 추가되어 메모리(약 50MB/Pod)와 CPU(0.5~1%)가 낭비됨
- 사이드카 주입/업그레이드 시 Pod 재시작 필요

Ambient Mode는 이를 두 계층으로 분리한다:
- **ztunnel (Zero Trust Tunnel)**: 노드당 1개의 경량 프록시가 L4(TCP) 수준의 mTLS와 트래픽 제어를 처리
- **waypoint proxy**: L7(HTTP) 기능이 필요한 서비스에만 선택적으로 배치

이를 통해 사이드카 없이도 mTLS를 적용할 수 있으며, L7 기능이 필요한 서비스에만 추가 프록시를 배치하여 리소스 오버헤드를 줄인다.

---

## 실무 팁

- Istio 사이드카(Envoy)는 Pod당 약 50MB 메모리 + 0.5~1% CPU 오버헤드가 추가된다 ([Istio 성능 벤치마크](https://istio.io/latest/docs/ops/deployment/performance-and-scalability/))
- 레이턴시 오버헤드: 일반적으로 요청당 2~3ms 추가 (P99 기준 5~10ms). 이 수치는 Istio 공식 벤치마크에서 확인할 수 있다
- 서비스 수 10개 미만이면 Service Mesh 대신 Application-level 라이브러리(Resilience4j, go-kit 등)로 충분할 수 있다
- Envoy 사이드카 리소스 요청: 일반적으로 CPU 100m(0.1 vCPU), Memory 128Mi를 초기 설정으로 권장

### 클라우드별 Service Mesh 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| **관리형 메시** | App Mesh (Envoy 기반) | Traffic Director / Anthos Service Mesh | Open Service Mesh |
| **Sidecar-less** | - | Traffic Director (proxyless gRPC) | - |

---

## 참고문헌 (References)

- [Istio 공식 문서](https://istio.io/latest/docs/)
- [Istio 성능 및 확장성](https://istio.io/latest/docs/ops/deployment/performance-and-scalability/)
- [Istio Ambient Mode 문서](https://istio.io/latest/docs/ambient/)
- [Envoy Proxy 공식 문서](https://www.envoyproxy.io/docs/envoy/latest/)
- [CNCF Service Mesh 개요](https://www.cncf.io/projects/linkerd/)
- [Cilium 공식 문서 - Service Mesh](https://docs.cilium.io/en/stable/network/servicemesh/)
- [Google SRE Book - Load Balancing in the Datacenter](https://sre.google/sre-book/load-balancing-datacenter/)
