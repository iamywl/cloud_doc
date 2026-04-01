# 제로 트러스트 아키텍처 구현 예제

## 등장 배경

전통적인 네트워크 보안은 **경계 보안(Perimeter Security)** 모델을 사용했다. 기업 방화벽 안쪽은 "신뢰할 수 있는 영역"이고, 바깥은 "위험한 영역"이라는 전제였다. VPN으로 접속하면 내부 네트워크 전체에 접근할 수 있었다.

이 모델의 한계는 2010년대에 명확해졌다. 2013년 미국 소매 기업 Target은 공조 업체의 VPN 자격증명이 탈취되어 4,000만 건의 카드 정보가 유출되었다. 공격자는 VPN으로 내부 네트워크에 진입한 후 "신뢰 영역" 내에서 자유롭게 횡적 이동(Lateral Movement)하여 POS 시스템까지 도달했다. 이 사건은 "네트워크 위치 = 신뢰"라는 가정이 근본적으로 잘못되었음을 보여주었다.

2014년 Google은 "BeyondCorp" 논문을 발표하여 **네트워크 위치와 관계없이 모든 요청을 검증**하는 아키텍처를 공개했다. 이후 2020년 NIST는 SP 800-207 문서를 통해 **제로 트러스트 아키텍처(Zero Trust Architecture)**를 공식 정의했다. 핵심 원칙은 "절대 신뢰하지 말고, 항상 검증하라(Never Trust, Always Verify)"이다.

## 1. 제로 트러스트 핵심 원칙

| 원칙 | 기존 경계 보안 | 제로 트러스트 |
|------|-------------|-------------|
| 신뢰 모델 | 내부=신뢰, 외부=불신 | 모든 요청 불신 |
| 인증 | 네트워크 위치 기반 | 매 요청마다 인증 |
| 접근 범위 | 네트워크 접근 = 리소스 접근 | 리소스별 최소 권한 |
| 검증 | 최초 1회 | 지속적 검증 |

## 2. 전체 아키텍처: NIST SP 800-207 기반

NIST SP 800-207에서 정의한 제로 트러스트 아키텍처의 핵심 구성요소는 **PDP(Policy Decision Point, 정책 결정 지점)**와 **PEP(Policy Enforcement Point, 정책 시행 지점)**이다.

- **PDP(Policy Decision Point)**: 접근 요청을 평가하여 허용/거부를 결정하는 논리적 구성요소다. 사용자의 신원, 디바이스 상태, 요청 컨텍스트(위치, 시간, 위험 점수)를 종합적으로 분석하여 결정을 내린다. NIST에서는 PDP를 PE(Policy Engine)와 PA(Policy Administrator)로 세분화한다.
- **PEP(Policy Enforcement Point)**: PDP의 결정을 실제로 시행하는 구성요소다. 허용된 요청만 백엔드 리소스로 전달하고, 거부된 요청은 차단한다. API Gateway, 서비스 메시 프록시, 네트워크 게이트웨이 등이 PEP 역할을 수행한다.

```
┌─── 사용자/디바이스 ───────────────────────────────────┐
│  [직원 노트북] [모바일] [파트너] [서비스 계정]         │
│       │            │        │         │              │
│       └────────────┴────────┴─────────┘              │
│                        │                              │
└────────────────────────┼──────────────────────────────┘
                         ▼
┌─── PDP (정책 결정 지점) ─────────────────────────────┐
│  접근 요청을 평가하고 허용/거부를 결정한다             │
│                                                      │
│  [Identity Provider]   [Device Trust]  [Context]     │
│  (Okta/Azure AD)       (MDM/EDR)      (위치/시간)    │
│  → 사용자 인증 수행     → 디바이스의    → 접근 시간,  │
│  → MFA 검증             OS 패치 상태,   IP 위치,     │
│  → 그룹/역할 확인       백신 상태 확인   위험 점수    │
│         │                   │              │         │
│         └───────────────────┴──────────────┘         │
│                        │                              │
│               [정책 엔진 (Policy Engine)]              │
│               신원 + 디바이스 + 컨텍스트 종합 평가      │
│                        │                              │
│              Allow / Deny / Step-up MFA               │
└────────────────────────┼──────────────────────────────┘
                         ▼
┌─── PEP (정책 시행 지점) ─────────────────────────────┐
│  PDP의 결정을 실제로 시행하여 트래픽을 허용/차단한다    │
│                                                      │
│  [API Gateway]  [Service Mesh]  [VPN-less Access]    │
│  (인가 확인)    (mTLS 강제)     (Verified Access)     │
│                                                      │
└────────────────────────┼──────────────────────────────┘
                         ▼
┌─── 워크로드 ─────────────────────────────────────────┐
│  [서비스 A] ←mTLS→ [서비스 B] ←mTLS→ [서비스 C]      │
│  (각 서비스 간에도 인증/인가 필수)                      │
└──────────────────────────────────────────────────────┘
```

## 3. AWS 구현 매핑

| 제로 트러스트 구성요소 | AWS 서비스 | 역할 |
|---------------------|-----------|------|
| Identity Provider (PDP) | IAM Identity Center + 외부 IdP | 중앙 인증 |
| Device Trust (PDP) | AWS Verified Access + MDM 연동 | 디바이스 상태 확인 |
| Policy Engine (PDP) | IAM Policy + SCP + Resource Policy | 접근 정책 결정 |
| Network PEP | VPC, PrivateLink, Security Group | 네트워크 격리/시행 |
| Application PEP | API Gateway, ALB + Cognito | 앱 레벨 인가 시행 |
| Service Mesh (PEP) | App Mesh / Istio (EKS) | 서비스 간 mTLS 시행 |
| 로깅/모니터링 | CloudTrail, VPC Flow Logs, GuardDuty | 지속적 검증 |

## 4. 마이크로세그멘테이션

마이크로세그멘테이션(Microsegmentation)은 네트워크를 아주 작은 단위로 분할하여, 각 서비스가 꼭 필요한 통신만 허용하도록 제한하는 기술이다. 경계 보안에서는 같은 서브넷 내의 모든 통신이 허용되었지만, 제로 트러스트에서는 같은 서브넷 내에서도 명시적으로 허용된 통신만 가능하다.

```
기존: 넓은 네트워크 접근
  [Web Tier] ←──→ [App Tier] ←──→ [DB Tier]
  (같은 서브넷 내 모든 통신 허용)

제로 트러스트: 최소 접근
  [Web SG]           [App SG]           [DB SG]
  인바운드:          인바운드:           인바운드:
    ALB SG만           Web SG만            App SG만
    Port 443만         Port 8080만         Port 5432만
  아웃바운드:        아웃바운드:         아웃바운드:
    App SG만           DB SG만             없음
    Port 8080만        Port 5432만
```

### Kubernetes NetworkPolicy

Kubernetes에서는 NetworkPolicy 리소스로 Pod 간 통신을 제어하여 마이크로세그멘테이션을 구현한다. NetworkPolicy가 적용된 Pod는 **명시적으로 허용된 트래픽 외에는 모두 차단**된다.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
spec:
  podSelector:
    matchLabels:
      app: backend      # 이 정책은 app=backend 레이블을 가진 Pod에 적용
  policyTypes: ["Ingress"]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend   # app=frontend Pod에서 오는 트래픽만 허용
      ports:
        - port: 8080          # 8080 포트만 허용
# 기본 정책: 명시적 허용 외 모든 트래픽 차단
```

## 5. 서비스 간 인증 (mTLS)

mTLS(mutual TLS)는 일반 TLS와 달리 **양방향**으로 인증서를 검증한다. 일반 TLS에서는 클라이언트가 서버의 인증서만 검증하지만, mTLS에서는 서버도 클라이언트의 인증서를 검증한다. 이를 통해 인가된 서비스만 통신할 수 있도록 보장한다.

```
[서비스 A]                         [서비스 B]
    │                                  │
    ├── 1. TCP 연결 수립               │
    ├── 2. 클라이언트 인증서 제시 ──→   │
    │                        ←── 3. 서버 인증서 제시
    ├── 4. 서버 인증서 검증            │
    │                        ←── 5. 클라이언트 인증서 검증
    └── 6. 양방향 검증 완료 ──→ 암호화 통신 시작

구현 옵션:
  ├── AWS App Mesh (Envoy Sidecar 프록시가 mTLS를 투명하게 처리)
  ├── Istio (EKS에서 서비스 메시 구현, 자동 인증서 발급/갱신)
  └── ACM Private CA + 자체 구현
```

## 6. VPN-less 접근 (AWS Verified Access)

VPN의 근본적 문제는 **인증 후 내부 네트워크 전체에 접근 가능**하다는 점이다. AWS Verified Access는 이를 해결하여 앱별로 독립적인 접근 제어를 수행한다.

```
기존: VPN으로 내부 네트워크 전체 접근
  [직원] → [VPN] → [사내 네트워크] → (모든 리소스 접근 가능)

제로 트러스트: 앱별 접근 제어
  [직원] → [Verified Access]
              │
              ├── 신원 확인 (IdP 인증 — Okta, Azure AD 등)
              ├── 디바이스 확인 (MDM 상태 — OS 패치, 백신 상태)
              ├── 정책 평가 (역할 + 조건 — 근무 시간, 위치 등)
              │
              ├── 허용 → [앱 A]만 접근
              └── 거부 → 나머지 리소스 접근 불가
```

## 7. 구현 로드맵

| 단계 | 활동 | 기간 |
|------|------|------|
| 1단계 | 중앙 IdP 통합, MFA 필수화 | 1~2개월 |
| 2단계 | 마이크로세그멘테이션 (SG 세분화) | 2~3개월 |
| 3단계 | 서비스 간 mTLS 적용 | 3~4개월 |
| 4단계 | VPN-less 접근 전환 (Verified Access) | 2~3개월 |
| 5단계 | 지속적 모니터링 + 자동 대응 | 지속 |

## 8. 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| VPN-less 접근 | Verified Access | BeyondCorp Enterprise | Entra Private Access |
| IdP 통합 | IAM Identity Center | Cloud Identity | Entra ID |
| 서비스 메시 | App Mesh | Traffic Director | - |
| 디바이스 신뢰 | Verified Access + MDM | BeyondCorp (Endpoint Verification) | Conditional Access + Intune |
| 네트워크 세분화 | Security Groups | VPC Firewall Rules | NSG |

## 주의사항

- **점진적 도입**: 제로 트러스트를 한 번에 전면 적용하면 서비스 장애 위험이 크다. 비핵심 서비스부터 단계적으로 적용하고, 각 단계에서 충분히 모니터링한 후 다음 단계로 진행해야 한다.
- **레거시 호환성**: mTLS를 지원하지 않는 레거시 서비스는 Sidecar Proxy(Envoy)로 감싸서 투명하게 mTLS를 적용할 수 있다. Envoy가 레거시 서비스 옆에서 프록시 역할을 하며, 외부 통신은 mTLS로 처리하고 레거시 서비스에는 평문 HTTP로 전달한다.
- **사용자 경험**: 인증 단계가 너무 많으면 사용자 불편이 증가한다. SSO + 조건부 Step-up MFA(위험이 높을 때만 추가 인증 요구)로 보안과 편의성 균형을 유지해야 한다.

---

## 참고문헌 (References)

- [NIST SP 800-207 - Zero Trust Architecture](https://csrc.nist.gov/publications/detail/sp/800-207/final) — PDP, PEP, PE, PA 등 제로 트러스트 구성요소의 공식 정의 출처
- [Google BeyondCorp 논문](https://cloud.google.com/beyondcorp) — 2014년 발표, 제로 트러스트의 실무 구현 사례
- [AWS Verified Access 문서](https://docs.aws.amazon.com/verified-access/latest/ug/)
- [CNCF - Service Mesh Interface Spec](https://smi-spec.io/)
- [Azure Zero Trust 가이드](https://learn.microsoft.com/en-us/security/zero-trust/)
- Target 데이터 유출 사고 (2013): VPN 자격증명 탈취로 4,000만 건의 카드 정보 유출
