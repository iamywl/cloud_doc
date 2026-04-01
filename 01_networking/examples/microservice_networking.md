# MSA 환경 네트워크 설계 예제

## 시나리오

핀테크 스타트업이 결제 플랫폼을 마이크로서비스 아키텍처로 구축한다. 서비스 간 보안 통신, 트래픽 관리, 관측성이 핵심 요구사항이다.

### 등장 배경: 왜 MSA + Service Mesh가 필요한가?

결제 플랫폼은 다음 요구사항이 있다:
1. **PCI-DSS 컴플라이언스**: 카드 결제 데이터를 다루므로 PCI-DSS(Payment Card Industry Data Security Standard) 인증이 필수. 서비스 간 전송 중 암호화(요구사항 4.1)를 충족해야 한다
2. **Zero Downtime 배포**: 결제 서비스 업데이트 시 단 1건의 결제도 실패하면 안 된다
3. **장애 격리**: 사기 탐지(Fraud Detection) 서비스가 느려져도 결제 처리가 중단되어서는 안 된다
4. **감사 추적**: 모든 서비스 간 통신을 로깅하여, 문제 발생 시 요청 경로를 추적할 수 있어야 한다

이 요구사항들은 개별 서비스에서 각각 구현하기보다, **Service Mesh(Istio)**로 인프라 레벨에서 일괄 적용하는 것이 효율적이다.

---

## 1. 전체 아키텍처

```
                    [CloudFront + WAF]
                          │
                    [API Gateway]
                          │
┌─────────────── EKS Cluster (VPC: 10.0.0.0/16) ──────────────┐
│                                                               │
│  ┌──── Istio Ingress Gateway ────┐                           │
│  │    (NLB + Envoy)              │                           │
│  └──────────┬────────────────────┘                           │
│             │                                                │
│  ┌──────────▼───────── Service Mesh (Istio) ────────────┐   │
│  │                                                       │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐           │   │
│  │  │ Auth     │  │ Payment  │  │ User     │           │   │
│  │  │ Service  │←→│ Service  │←→│ Service  │           │   │
│  │  │ (mTLS)   │  │ (mTLS)   │  │ (mTLS)   │           │   │
│  │  └────┬─────┘  └────┬─────┘  └────┬─────┘           │   │
│  │       │              │              │                 │   │
│  │  ┌────▼─────┐  ┌────▼─────┐  ┌────▼─────┐           │   │
│  │  │ Noti     │  │ Ledger   │  │ Fraud    │           │   │
│  │  │ Service  │  │ Service  │  │ Detection│           │   │
│  │  └──────────┘  └──────────┘  └──────────┘           │   │
│  │                                                       │   │
│  └───────────────────────────────────────────────────────┘   │
│                          │                                    │
│  ┌───────────────────────▼────────────────────────────────┐  │
│  │  Data Layer                                             │  │
│  │  Aurora (10.0.21.0/24)  │  Redis (10.0.22.0/24)       │  │
│  │  DynamoDB (VPC Endpoint) │  SQS (VPC Endpoint)         │  │
│  └─────────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────┘
```

---

## 2. EKS 네트워크 설계

### 서브넷 배치

| 서브넷 | CIDR | 용도 | 설계 근거 |
|--------|------|------|----------|
| Public-a/b | 10.0.1.0/24, 10.0.2.0/24 | NLB, NAT GW | NLB는 Public 서브넷에서 외부 트래픽을 수신 |
| Private-a/b | 10.0.11.0/24, 10.0.12.0/24 | EKS Worker Node | Pod이 VPC IP를 사용하므로 IP 수에 주의 |
| DB-a/b | 10.0.21.0/24, 10.0.22.0/24 | Aurora, Redis | 인터넷 라우트 없는 Isolated 서브넷 |

### Pod 네트워크 (VPC CNI)

**VPC CNI(Container Network Interface)**는 AWS EKS에서 Pod에 네트워크를 할당하는 플러그인이다. 다른 CNI(Calico, Flannel 등)가 Overlay 네트워크를 사용하는 것과 달리, VPC CNI는 **Pod에 VPC의 실제 IP를 직접 할당**한다.

```
AWS VPC CNI 플러그인 동작:
  → Pod에 VPC 서브넷의 실제 IP 할당 (Overlay 네트워크가 아님)
  → Pod IP가 VPC 라우팅에 직접 참여 → 외부(RDS, S3 등)와 추가 NAT 없이 통신
  → Security Group을 Pod 레벨에 직접 적용 가능

IP 소진 문제와 Prefix Delegation:
  기본 모드에서는 ENI(Elastic Network Interface)마다 할당할 수 있는 Secondary IP 수에 한계가 있다.
  예: m5.large = ENI 3개 × Secondary IP 10개 = 최대 30개 Pod IP

  Prefix Delegation을 활성화하면:
    ENI에 개별 IP 대신 /28 프리픽스(16개 IP의 블록)를 할당한다.
    /28 프리픽스란 연속된 16개 IP 주소의 블록이다.
    예: 10.0.11.0/28 → 10.0.11.0 ~ 10.0.11.15 (16개 IP)

    → ENI에 /28 프리픽스 1개를 할당하면, 그 안에서 Pod에 개별 IP를 할당
    → 기존: ENI당 IP 10개 → Prefix Delegation: ENI당 IP 16개 × 프리픽스 수
    → 노드당 Pod 수가 대폭 증가 (m5.large 기준 최대 110개)

  주의: /24 서브넷(251 IP)은 Prefix Delegation 환경에서 빠르게 소진될 수 있다.
       EKS 워커 노드가 10대이고 각 노드가 /28 프리픽스를 10개 할당받으면
       10 × 10 × 16 = 1,600개 IP가 필요 → /24로는 부족
       → EKS용 서브넷은 /20(4,091 IP) 이상을 권장
```

---

## 3. Service Mesh (Istio) 설정

### 서비스 간 통신 규칙

```
mTLS 설정 (STRICT 모드):
  → 모든 서비스 간 통신이 Envoy 사이드카에 의해 자동 암호화 + 상호 인증
  → PCI-DSS 요구사항 4.1(전송 중 카드 데이터 암호화) 충족
  → 서비스 코드에 TLS 로직 불필요

서비스 간 접근 제어 (Authorization Policy):
  Auth → Payment: 허용 (인증 완료 후 결제 진행)
  Payment → Ledger: 허용 (결제 완료 → 원장에 기록)
  Payment → Fraud: 허용 (결제 전 사기 탐지 조회)
  User → Payment: 차단 (User 서비스가 직접 결제 불가, 반드시 Auth 경유)
  외부 → 내부: Istio Ingress Gateway만 허용 (직접 Pod 접근 불가)
```

### Authorization Policy 예시

```yaml
# Payment Service에 Auth Service만 접근 허용
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: payment-allow-auth
  namespace: fintech
spec:
  selector:
    matchLabels:
      app: payment-service           # 이 정책이 적용되는 대상
  rules:
  - from:
    - source:
        principals: ["cluster.local/ns/fintech/sa/auth-service"]
        # SPIFFE ID: 클러스터/네임스페이스/서비스어카운트로 서비스를 식별
        # Istio가 mTLS 인증서에 이 ID를 포함하므로, IP가 아닌 서비스 ID로 접근 제어
    to:
    - operation:
        methods: ["POST"]            # POST 메서드만 허용
        paths: ["/api/v1/payments/*"]  # 결제 API 경로만 허용
```

---

## 4. 트래픽 관리 전략

### 카나리 배포 (Payment Service)

결제 서비스는 장애 시 매출에 직결되므로, 전체 트래픽을 한 번에 전환하지 않고 **점진적으로** 새 버전을 배포한다.

```
배포 단계:
  1단계: v2에 5% 트래픽 → 에러율 모니터링 (30분)
    → 에러율 > 0.1% 시 즉시 0%로 롤백
  2단계: v2에 25% 트래픽 → 지연시간 비교 (1시간)
    → P99 지연시간이 v1 대비 20% 이상 증가하면 롤백
  3단계: v2에 50% 트래픽 → 비즈니스 메트릭 확인 (2시간)
    → 결제 성공률, 평균 결제 금액 등 비즈니스 지표 확인
  4단계: v2에 100% 트래픽 → 완전 전환
  롤백: 에러율 > 1% 시 즉시 v1으로 100% 복귀

  Istio VirtualService의 weight 필드 변경만으로 트래픽 비율 조절 가능
  → 코드 배포나 인프라 변경 불필요
```

### 서킷 브레이커 설정

**서킷 브레이커**는 장애가 발생한 서비스로의 요청을 일시적으로 차단하여, 연쇄 장애(Cascading Failure)를 방지하는 패턴이다.

```
Fraud Detection Service 서킷 브레이커:
  트리거: 연속 5xx 오류 3회 → Circuit Open (30초간 차단)

  결과: Payment Service가 Fraud Detection을 호출할 때:
    Circuit Closed (정상): Fraud Detection에 정상 요청
    Circuit Open (차단):   Fallback 로직 실행
                           → 기본 규칙 기반 사기 탐지로 대체
                           → 고위험 결제(100만원 이상)만 보류, 나머지 승인
    Circuit Half-Open:     30초 후 시험 요청 1건 전송
                           → 성공 시 Circuit Close (정상 복구)
                           → 실패 시 다시 Open (30초 더 대기)
```

---

## 5. 관측성 (Observability) 스택

Envoy 사이드카가 모든 트래픽을 경유하므로, 애플리케이션 코드 변경 없이 다음 관측 데이터가 자동으로 수집된다.

```
┌─ 메트릭 ──────────────────────────────────┐
│ Envoy → Prometheus → Grafana              │
│ 대시보드: RPS(초당 요청), P99 지연시간, 에러율│
│ 알림: "Payment P99 > 500ms → Slack 알림"   │
└───────────────────────────────────────────┘

┌─ 트레이싱 ─────────────────────────────────┐
│ Envoy → Jaeger                            │
│ 분산 트레이싱: 요청 → Auth → Payment → DB  │
│ → "이 결제 요청은 Auth에서 50ms, Payment에서 │
│    200ms, DB 쿼리에서 150ms 소요"          │
│ 병목 구간 식별: 어디서 지연이 발생하는가?    │
└───────────────────────────────────────────┘

┌─ 로그 ────────────────────────────────────┐
│ Fluentd → OpenSearch                      │
│ 액세스 로그, 에러 로그, 감사 로그           │
│ → PCI-DSS 감사를 위한 로그 보존 (최소 1년)  │
└───────────────────────────────────────────┘

┌─ 서비스 맵 ───────────────────────────────┐
│ Kiali                                     │
│ 서비스 간 의존관계, 트래픽 흐름 시각화      │
│ → 어떤 서비스가 어떤 서비스에 의존하는지     │
│   실시간 그래프로 확인                     │
└───────────────────────────────────────────┘
```

---

## 6. 보안 설계 (Zero Trust)

**Zero Trust**란 "네트워크 내부라고 해서 신뢰하지 않는다"는 원칙이다. 전통적인 경계 보안(방화벽 안쪽은 안전)과 달리, 모든 통신에서 인증/암호화/감사를 요구한다.

| 계층 | 구현 | 역할 |
|------|------|------|
| **네트워크** | Private Subnet, SG per 서비스, NACL | 네트워크 레벨에서 불필요한 접근 차단 |
| **서비스 간** | Istio mTLS (STRICT), Authorization Policy | 서비스 간 상호 인증 + 암호화 + 접근 제어 |
| **API** | API Gateway + JWT 검증 + Rate Limiting | 외부 요청 인증 및 과부하 방지 |
| **데이터** | Aurora 암호화 (KMS), Redis AUTH + TLS | 저장 데이터 + 전송 데이터 암호화 |
| **인증** | OIDC, 서비스 어카운트, IRSA | Pod가 AWS 서비스에 접근할 때 임시 자격증명 사용 |
| **감사** | CloudTrail, VPC Flow Logs, Istio 액세스 로그 | 모든 접근과 변경을 기록 |

**IRSA(IAM Roles for Service Accounts)**란? Kubernetes의 ServiceAccount에 IAM Role을 연결하여, Pod이 AWS 서비스(S3, DynamoDB 등)에 접근할 때 EC2 인스턴스 프로파일 대신 Pod 단위의 임시 자격증명을 사용하는 방식이다. 최소 권한 원칙을 Pod 레벨에서 적용할 수 있다.

---

## 7. 장애 대응 설계

| 장애 유형 | 대응 메커니즘 | 동작 설명 |
|---------|-------------|----------|
| 서비스 장애 | 서킷 브레이커 + Fallback 로직 | 장애 서비스 차단 + 대체 로직 실행 |
| AZ 장애 | Pod Anti-Affinity + 멀티 AZ 분산 | Pod이 여러 AZ에 분산 배치, 한 AZ 장애 시 나머지가 처리 |
| 트래픽 급증 | HPA + Karpenter | HPA가 Pod 수를 늘리고, 노드가 부족하면 Karpenter가 새 노드를 프로비저닝 |
| DB 장애 | Aurora 자동 Failover + Read Replica | Standby로 자동 전환 (60~120초), Read는 Replica에서 처리 |
| DDoS | CloudFront + WAF + Shield Advanced | Edge에서 악성 트래픽 차단 |
| 인증서 만료 | Istio 자동 갱신 (24시간 주기) | Citadel이 자동으로 인증서 갱신, 만료 위험 없음 |

**HPA(Horizontal Pod Autoscaler)**란? Kubernetes에서 CPU/메모리 사용량이나 커스텀 메트릭에 따라 자동으로 Pod 수를 늘리거나 줄이는 기능이다.

**Karpenter**란? Kubernetes 노드(EC2 인스턴스)를 자동으로 프로비저닝하는 오픈소스 오토스케일러이다. Cluster Autoscaler 대비 30초 이내에 노드를 생성할 수 있어 Spot Instance 회수 후 빠른 복구가 가능하다.

---

## 실무 팁

- EKS VPC CNI에서 Pod당 VPC IP를 할당하므로, /24 서브넷(251개 IP)으로는 대규모 클러스터에 부족할 수 있다. Prefix Delegation을 활성화하거나 /20 이상 서브넷을 사용한다
- PCI-DSS 환경에서 Istio mTLS STRICT 모드는 요구사항 4.1(전송 중 암호화)을 충족한다 ([PCI-DSS v4.0](https://www.pcisecuritystandards.org/document_library/))
- Karpenter는 Cluster Autoscaler 대비 30초 이내에 노드를 프로비저닝하여 Spot 회수 후 빠른 복구가 가능하다 ([Karpenter 문서](https://karpenter.sh/docs/))
- Envoy 사이드카 리소스 요청: 초기값으로 CPU 100m, Memory 128Mi를 권장. 트래픽이 많은 서비스(예: Payment)는 프로파일링 후 상향

---

## 참고문헌 (References)

- [AWS EKS 네트워킹 모범 사례](https://docs.aws.amazon.com/eks/latest/best-practices/networking.html)
- [AWS VPC CNI Prefix Delegation](https://docs.aws.amazon.com/eks/latest/userguide/cni-increase-ip-addresses.html)
- [Istio 보안 모범 사례](https://istio.io/latest/docs/ops/best-practices/security/)
- [CNCF Karpenter 프로젝트](https://karpenter.sh/docs/)
- [PCI-DSS v4.0 요구사항](https://www.pcisecuritystandards.org/document_library/)
