# 하이브리드 & 멀티클라우드 전략

## 등장 배경

2010년대 중반, 퍼블릭 클라우드가 대중화되면서 많은 기업이 클라우드 전환을 시작했다. 하지만 두 가지 현실적 장벽에 부딪혔다:

1. **규제와 데이터 주권**: 금융감독원 규정에 따라 고객 금융 데이터를 외부 클라우드에 저장할 수 없거나, GDPR(EU 일반 데이터 보호 규정)에 따라 EU 시민의 데이터를 EU 외부로 전송할 수 없는 경우가 존재했다. 이런 데이터는 온프레미스에 남겨야 했다.
2. **기존 투자**: 수십억 원을 투자하여 최근 구축한 데이터센터를 감가상각 기간(보통 3~5년)이 끝나기 전에 폐기하는 것은 경제적으로 비합리적이었다.

이 상황에서 "클라우드를 전혀 안 쓰자"와 "전부 클라우드로 옮기자" 사이의 현실적 해법으로 **하이브리드 클라우드**(온프레미스 + 퍼블릭 클라우드 결합)가 등장했다. 이후 단일 CSP(Cloud Service Provider)에 의존하는 리스크를 분산하고, 각 CSP의 강점 서비스를 선별 활용하기 위해 **멀티클라우드** 전략이 부상했다.

---

## 1. 하이브리드 클라우드 — Why → How → What

### Why: 왜 하이브리드를 선택하는가

| 이유 | 구체적 상황 | 기술적 배경 |
|------|-----------|-----------|
| **규제 준수** | 금융/의료 데이터는 온프레미스 유지 의무 | 전자금융감독규정, HIPAA, GDPR 등이 데이터 보관 위치를 제한 |
| **기존 투자 보호** | 최근 구매한 장비의 감가상각 기간 동안 활용 | 서버 감가상각 3~5년, DC 임대 계약 3~10년 |
| **지연시간** | 특정 워크로드는 온프레미스가 더 낮은 지연 | 제조 현장의 MES(제조실행시스템)처럼 ms 단위 응답이 필요한 시스템 |
| **점진적 전환** | Big Bang 전환 리스크를 줄이며 단계적 이전 | 웨이브 단위로 이전하면서 클라우드 운영 역량을 점진적으로 확보 |

### How: 아키텍처 구성

```
┌──────────────────┐         ┌──────────────────┐
│    온프레미스      │  VPN /  │    퍼블릭 클라우드  │
│                  │ Direct  │                  │
│  [민감 데이터 DB] │ Connect │  [웹 서비스]       │
│  [레거시 시스템]  │ ←────→  │  [API 서버]       │
│  [규제 대상 앱]   │         │  [배치 처리]       │
│                  │         │  [AI/ML 워크로드]  │
└──────────────────┘         └──────────────────┘
```

> **Direct Connect(AWS) / ExpressRoute(Azure) / Cloud Interconnect(GCP)**: 온프레미스 데이터센터와 CSP 리전을 물리적 전용 광섬유 회선으로 직접 연결하는 서비스. 인터넷을 거치지 않으므로 대역폭이 안정적이고 지연이 일정하다.

---

## 2. 멀티클라우드 — Why → How → What

### Why: 왜 2개 이상의 CSP를 사용하는가

멀티클라우드는 2개 이상의 퍼블릭 클라우드를 동시에 사용하는 전략이다. 단, "벤더 종속 방지"만이 이유는 아니다 — 실무에서는 다음과 같은 구체적 목적을 가진다:

### What: 멀티클라우드 유형

```
유형 1: Best-of-Breed (각 CSP의 강점 서비스 선별 활용)
  AWS: 핵심 인프라 (EC2, RDS) — 가장 넓은 서비스 범위
  GCP: 데이터 분석 (BigQuery) — 페타바이트급 SQL 분석에서 가격/성능 우위
       AI (Vertex AI) — TPU 기반 ML 학습에서 성능 우위

유형 2: DR/백업 (재해 복구)
  Primary: AWS (일상 운영)
  DR: Azure (AWS 리전 전체 장애 시 전환)

유형 3: 규제/지역
  미국: AWS (주력 서비스)
  중국: Alibaba Cloud (중국 내 데이터 보관 법적 요구 충족)
  EU: Azure (GDPR 대응, Microsoft 365 통합)
```

### 현실적 고려사항 — 이론 vs 현실

| 이론 | 현실 | 상세 |
|------|------|------|
| 벤더 종속 방지 | CSP 전용 서비스 사용 시 이식성 낮음 | Aurora, BigQuery, Cosmos DB 등 CSP 네이티브 서비스를 쓸수록 다른 CSP로 이전하기 어려워짐 |
| 비용 최적화 | 관리 복잡도로 오히려 비용 증가 가능 | Platform Team 인건비, 멀티 CSP 교육비, 통합 도구 라이선스 비용 추가 |
| 장애 대비 | 멀티클라우드 DR은 구현/테스트 매우 어려움 | CSP 간 데이터 동기화, 장애 감지/전환 자동화, 정기 DR 테스트 비용 |

---

## 3. 주요 플랫폼 — What: Anthos, Azure Arc, AWS Outposts가 실제로 하는 일

### Google Anthos — 멀티클라우드 Kubernetes 관리 플랫폼

**해결하는 문제:** AWS의 EKS, GCP의 GKE, 온프레미스의 VMware 위에 각각 Kubernetes 클러스터가 있을 때, 배포 정책, 보안 정책, 모니터링을 개별로 관리하면 운영 부담이 3배가 된다.

**Anthos가 하는 일:** 모든 환경의 Kubernetes 클러스터를 **GCP 콘솔에서 단일 제어면(Control Plane)으로 통합 관리**한다.

```
┌──────────────────────────────────────┐
│              Anthos                  │
│  ┌──────┐  ┌──────┐  ┌──────────┐   │
│  │ GKE  │  │ EKS  │  │온프레미스 │   │
│  │(GCP) │  │(AWS) │  │ (VMware) │   │
│  └──────┘  └──────┘  └──────────┘   │
│       통합 관리, 정책, 보안            │
└──────────────────────────────────────┘
```

**구체적 기능:**
- **Anthos Config Management**: Git 리포지토리에 정의한 보안 정책(예: "모든 Pod에는 리소스 리밋이 있어야 한다")을 모든 클러스터에 자동 적용. 하나의 Git commit으로 EKS, GKE, 온프레미스 클러스터에 동시 반영
- **Anthos Service Mesh**: 클러스터 간 서비스 통신의 트래픽 라우팅, mTLS 암호화, 요청 트레이싱을 통합 관리
- **Multi-Cluster Ingress**: 여러 CSP/리전의 클러스터에 걸쳐 글로벌 로드 밸런싱 제공

### Azure Arc — Azure 관리면을 모든 인프라에 확장

**해결하는 문제:** Azure뿐 아니라 AWS의 EC2, 온프레미스 서버, 다른 CSP의 Kubernetes 클러스터까지 Azure Portal에서 통합 관리하고 싶을 때.

**Azure Arc가 하는 일:** 비 Azure 환경의 서버/클러스터에 Arc 에이전트를 설치하면, 해당 리소스가 **Azure Resource Manager에 등록**되어 Azure의 관리 도구(Azure Policy, Azure Monitor, Azure Defender)로 관리할 수 있다.

| 기능 | 설명 | 동작 방식 |
|------|------|----------|
| Arc-enabled Servers | 어디서든 Azure 관리 | AWS EC2, 온프레미스 서버에 에이전트 설치 → Azure Portal에서 패치 관리, 보안 감사 |
| Arc-enabled K8s | 모든 K8s 클러스터를 Azure에서 통합 관리 | EKS, GKE, 온프레미스 K8s에 Arc 에이전트 설치 → Azure Policy/GitOps 적용 |
| Arc-enabled Data | SQL/PostgreSQL을 어디서든 Azure 관리형처럼 운영 | 온프레미스 DB에 Azure의 자동 패치, 백업, 모니터링 기능을 확장 |

### AWS Outposts — AWS API를 온프레미스에서 실행

**해결하는 문제:** 데이터 주권이나 초저지연 요구로 데이터를 AWS 리전으로 보낼 수 없지만, AWS의 API와 서비스(EC2, EKS, S3 등)를 사용하고 싶을 때.

**Outposts가 하는 일:** AWS가 제조한 **42U 풀사이즈 서버 랙을 고객의 데이터센터에 물리적으로 설치**한다. 이 랙에서 EC2, EBS, S3, EKS 등을 실행할 수 있으며, AWS 콘솔/API로 관리한다. 하드웨어 유지보수는 AWS가 수행한다.

```
온프레미스에 AWS 랙을 설치
  → EC2, EBS, S3, EKS 등 AWS API 그대로 사용
  → 데이터는 온프레미스에 남음 (데이터 주권 충족)
  → AWS 리전과 전용 네트워크로 연결 (관리/모니터링은 AWS 리전에서 수행)
  → AWS가 하드웨어 장애 시 부품 교체 방문
```

---

## 4. 네트워크 연결

| 방식 | 대역폭 | 지연 | 비용 | 적합 상황 |
|------|--------|------|------|----------|
| **VPN (IPsec)** | ~1.25 Gbps | 변동 (인터넷 경유) | 낮음 | 초기 구축, 소규모 데이터 전송 |
| **Direct Connect** (AWS) | 1~100 Gbps | 안정 (전용선) | 높음 (월 수백만 원~) | 대용량, 안정적 대역폭 필요 |
| **ExpressRoute** (Azure) | 50Mbps~10Gbps | 안정 (전용선) | 높음 | Azure 전용 연결 |
| **Cloud Interconnect** (GCP) | 10~200 Gbps | 안정 (전용선) | 높음 | GCP 전용 연결 |

> **IPsec VPN**: 인터넷 위에 암호화된 터널을 만들어 두 네트워크를 연결하는 프로토콜. 설치가 간단하고 비용이 낮지만, 인터넷 경유이므로 대역폭과 지연이 불안정하다.

---

## 5. 추상화 계층 전략

**추상화(Abstraction)**: 하위 시스템의 복잡한 세부 사항을 감추고, 상위에서 일관된 인터페이스로 사용할 수 있게 하는 설계 원칙. 멀티클라우드에서는 CSP별 차이를 감추는 공통 레이어를 구성하여 이식성을 높인다.

멀티클라우드 이식성을 높이기 위한 추상화 레이어 구성:

```
┌──────────────────────────────┐
│     Application Code         │ ← CSP 무관한 비즈니스 로직
├──────────────────────────────┤
│     Kubernetes (K8s)         │ ← 컴퓨팅 추상화: EKS/GKE/AKS 어디서든 동일한 Pod 스펙으로 배포
├──────────────────────────────┤
│     Terraform / Pulumi       │ ← IaC 추상화: 하나의 코드로 여러 CSP 리소스 프로비저닝
├──────────────────────────────┤
│  Vault │ Prometheus │ Fluentd│ ← 운영 도구 추상화: 시크릿/모니터링/로깅을 CSP 무관하게 운영
├──────────────────────────────┤
│    AWS    │   Azure   │ GCP  │ ← CSP
└──────────────────────────────┘
```

### 이식성 vs 최적화 트레이드오프

```
이식성 높음 ←──────────────────→ CSP 최적화
  K8s + OSS         하이브리드        CSP 네이티브
  Terraform                         CloudFormation
  PostgreSQL                        Aurora/DynamoDB
  Kafka                             MSK/SQS

실무 권장: 핵심 서비스는 CSP 네이티브 (비용/성능 최적화), 이식성이 필요한 부분만 추상화
```

> **OSS(Open Source Software)**: 소스 코드가 공개되어 있어 특정 벤더에 종속되지 않는 소프트웨어. PostgreSQL, Kafka, Prometheus 등이 대표적이다.

---

## 6. 거버넌스

| 영역 | 과제 | 도구/방법 |
|------|------|----------|
| **비용** | 멀티 CSP 비용 통합 관리 | Apptio(IT 재무 관리 플랫폼), CloudHealth(멀티클라우드 비용 분석 도구) |
| **보안** | 통합 IAM, 정책 일관성 | HashiCorp Vault(시크릿 중앙 관리), OPA(Open Policy Agent, 정책을 코드로 정의/적용) |
| **컴플라이언스** | 데이터 주권, 규제 준수 | 리전 제한, 암호화 정책, 감사 로그 중앙 수집 |
| **운영** | 통합 모니터링/로깅 | Datadog(멀티클라우드 통합 모니터링 SaaS), Grafana Cloud |

---

## 주의사항

### Egress 비용 — $90/TB는 어디서 적용되는가

- CSP 간 데이터 전송(Egress) 비용은 매우 높다. **AWS에서 인터넷으로 데이터를 전송**할 때 처음 10TB에 대해 **$0.09/GB (약 $90/TB)**가 과금된다 (AWS 서울 리전 기준, 2024년). 이는 AWS → 인터넷 구간의 아웃바운드 비용이며, 인바운드(인터넷 → AWS)는 무료다.
  - 10TB 초과분: $0.085/GB, 150TB 초과분: $0.07/GB로 구간별 체감
  - **CSP 간 전송**(AWS → GCP)은 인터넷 아웃바운드로 계산되므로 동일한 $0.09/GB가 적용됨
  - 같은 리전 내 AZ 간 전송: $0.01/GB
  - 같은 AZ 내: 무료

  따라서 AWS에서 GCP로 1TB를 전송하면 약 $90, 월 10TB 전송하면 약 $900의 Egress 비용이 발생한다. 데이터 이동을 최소화하는 아키텍처를 설계하라.

### 기타 주의사항

- "멀티클라우드를 하면 벤더 종속을 피할 수 있다"는 흔한 오해다. 실제로는 각 CSP의 관리형 서비스(Aurora, BigQuery, Cosmos DB)를 사용할수록 이식성은 낮아진다. 멀티클라우드의 목적을 "벤더 종속 방지"가 아니라 "각 CSP 강점 활용" 또는 "규제 대응"으로 명확히 정의하라.
- 하이브리드 클라우드에서 Direct Connect/ExpressRoute 장애는 온프레미스와 클라우드 간 통신 단절을 의미한다. 반드시 **VPN 백업 경로**를 구성하라. Direct Connect는 단일 장애점이 될 수 있으므로, 이중화(2개 회선) 또는 VPN 폴백을 설계해야 한다.

---

## 참고문헌

- [Google Anthos Documentation](https://cloud.google.com/anthos/docs/concepts/overview)
- [Azure Arc Overview](https://learn.microsoft.com/en-us/azure/azure-arc/overview)
- [AWS Outposts Documentation](https://docs.aws.amazon.com/outposts/latest/userguide/what-is-outposts.html)
- [AWS Direct Connect Documentation](https://docs.aws.amazon.com/directconnect/latest/UserGuide/Welcome.html)
- [AWS Data Transfer Pricing](https://aws.amazon.com/ec2/pricing/on-demand/#Data_Transfer)
