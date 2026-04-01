# 멀티클라우드 전략 수립 예제

## 등장 배경

이 예제는 멀티클라우드의 이론(Best-of-Breed, 추상화 계층, Egress 비용)을 **실제 기업 시나리오에 적용하면 어떤 의사결정이 필요한지** 보여주기 위한 것이다. 멀티클라우드 전략은 "모든 것을 2개 CSP에서 이중으로 운영하는 것"이 아니라, **각 CSP의 강점 서비스를 목적에 맞게 선별 활용하는 것**이다.

---

## 시나리오

글로벌 핀테크 기업이 현재 AWS 단일 클라우드를 사용 중이며, 다음 요구사항으로 멀티클라우드 전략을 수립한다.

| 요구사항 | 세부 내용 | 왜 단일 CSP로 해결이 어려운가 |
|----------|----------|---------------------------|
| 벤더 종속 완화 | 특정 CSP 장기 장애 대비 | 2017년 AWS S3 장애(4시간), 2019년 GCP 장애(4.5시간) 등 리전급 장애 사례 존재 |
| 데이터 분석 강화 | GCP BigQuery 활용 | BigQuery는 페타바이트급 분석에서 가격/성능 우위. AWS Athena 대비 복잡 쿼리에서 3~5배 빠른 벤치마크 결과 (Fivetran Benchmark, 2023) |
| 규제 대응 | EU 데이터는 Azure EU 리전 | GDPR 대응 + Microsoft 365 통합이 필요한 EU 지사 |
| 비용 최적화 | CSP 간 가격 경쟁 활용 | 특정 서비스(GPU, 스토리지 등)에서 CSP별 가격 차이 존재 |

---

## 전략: Primary + Secondary 모델

### Why: 왜 50:50이 아닌 70:20:10인가

모든 CSP에 워크로드를 균등 분배하면 운영 복잡도가 3배가 되지만, 각 CSP의 장점은 충분히 활용하지 못한다. **Primary CSP에 핵심 워크로드를 집중하고, Secondary CSP에는 해당 CSP가 확실히 강점인 서비스만 배치**하는 것이 현실적이다.

### 워크로드 분배

```
┌──────────────────────────────────────────┐
│              멀티클라우드 전략              │
│                                          │
│  AWS (Primary, 70%)                      │
│  ├── 핵심 서비스 (결제, 주문, 인증)         │
│  ├── 데이터베이스 (Aurora, DynamoDB)       │
│  ├── 메시징 (MSK/Kafka)                  │
│  └── 컨테이너 (EKS)                      │
│  왜 AWS가 Primary: 가장 넓은 서비스 범위,  │
│  금융 규제 인증(PCI DSS) 경험 풍부         │
│                                          │
│  GCP (Secondary, 20%)                    │
│  ├── 데이터 분석 (BigQuery, Dataflow)     │
│  ├── ML/AI (Vertex AI)                   │
│  └── 로그 분석 (BigQuery + Looker)        │
│  왜 GCP: BigQuery의 서버리스 분석이        │
│  페타바이트급 데이터에서 비용/성능 최적      │
│                                          │
│  Azure (Compliance, 10%)                 │
│  ├── EU 고객 데이터 (Azure EU West)       │
│  └── Microsoft 365 통합                  │
│  왜 Azure: EU 리전 다양성 + M365 네이티브  │
│  통합, GDPR 대응 도구 풍부                 │
└──────────────────────────────────────────┘
```

---

## 추상화 계층 설계 — How: CSP 차이를 어떻게 관리하는가

### 컴퓨팅 추상화: Kubernetes

**Why Kubernetes**: 3개 CSP 모두 관리형 Kubernetes(EKS, GKE, AKS)를 제공하므로, 동일한 Pod 스펙, Helm Chart, 배포 파이프라인으로 어떤 CSP에서든 앱을 실행할 수 있다.

```
┌─────────────────────────────────┐
│         Platform Team           │
│    (통합 K8s 관리/정책)          │
├──────┬──────────┬───────────────┤
│ EKS  │   GKE   │     AKS      │
│(AWS) │  (GCP)  │   (Azure)    │
└──────┴──────────┴───────────────┘

공통 요소:
  - Helm Chart으로 동일한 앱 배포 (앱 패키징 표준화)
  - ArgoCD로 GitOps 기반 배포 관리 (Git이 배포의 Single Source of Truth)
  - Istio Service Mesh로 트래픽 관리 (서비스 간 mTLS 암호화, 트래픽 라우팅)
```

> **Helm Chart**: Kubernetes 리소스(Deployment, Service, ConfigMap 등)를 하나의 패키지로 묶어 배포하는 도구. 앱 버전 관리, 설정값 주입이 가능하다.
> **ArgoCD**: Git 리포지토리에 정의된 상태를 Kubernetes 클러스터에 자동 동기화하는 GitOps 도구
> **Istio Service Mesh**: 서비스 간 통신에 사이드카 프록시를 삽입하여, 트래픽 라우팅, 인증, 관측성을 애플리케이션 코드 변경 없이 제공하는 인프라 레이어

### IaC 추상화: Terraform

**Why Terraform**: AWS, GCP, Azure 모두 Terraform Provider가 있으므로, 하나의 언어(HCL)로 3개 CSP의 리소스를 정의/프로비저닝할 수 있다. CSP별 전용 도구(CloudFormation, Deployment Manager)를 각각 배우는 것보다 인력 효율이 높다.

```hcl
# 멀티클라우드 Terraform 구조
terraform/
├── modules/
│   ├── kubernetes/    # CSP 무관 K8s 리소스 (Deployment, Service 등)
│   ├── monitoring/    # 공통 모니터링 설정 (Datadog 에이전트 등)
│   └── networking/    # 각 CSP 네트워크 (VPC/VNet/VPC Network)
├── aws/              # AWS 전용 리소스 (Aurora, MSK 등)
├── gcp/              # GCP 전용 리소스 (BigQuery, Vertex AI 등)
└── azure/            # Azure 전용 리소스 (Azure SQL, M365 통합 등)
```

### 운영 추상화

| 영역 | 도구 | 역할 | 왜 CSP 네이티브 대신 이 도구를 사용하는가 |
|------|------|------|---------------------------------------|
| 모니터링 | Datadog | 멀티 CSP 통합 메트릭/로그/트레이스 | CloudWatch + Cloud Monitoring + Azure Monitor를 각각 보는 것보다 단일 대시보드에서 통합 |
| 시크릿 관리 | HashiCorp Vault | CSP 무관 시크릿 중앙 관리 | Secrets Manager(AWS) + Secret Manager(GCP) + Key Vault(Azure)를 각각 관리하면 비효율 |
| 정책 관리 | OPA (Open Policy Agent) | 통합 보안/컴플라이언스 정책 | "모든 Pod에는 리소스 리밋이 있어야 한다" 같은 정책을 3개 CSP에 일관 적용 |
| CI/CD | GitHub Actions | CSP 무관 배포 파이프라인 | 하나의 워크플로에서 EKS, GKE, AKS에 동시 배포 |

---

## 데이터 흐름 설계

### Why: 데이터 이동을 최소화하는 설계가 중요한 이유

CSP 간 데이터 전송(Egress)은 **$0.09/GB (약 $90/TB)**가 과금된다 (AWS 인터넷 아웃바운드 기준). 실시간으로 대량 데이터를 CSP 간 전송하면 비용이 급증한다. 따라서 **분석이 필요한 데이터만, 가능하면 야간 배치로, 압축하여** 전송한다.

```
[AWS 프로덕션]
    ↓ 이벤트 (Kafka/MSK)
[데이터 파이프라인 — AWS 내]
    ↓ 야간 배치: AWS S3 → GCS (Cross-Cloud Transfer)
[GCP BigQuery]
    ↓ 분석/ML 결과 생성
[결과 (수 MB) → AWS (API 연동)]

데이터 전송 비용 최적화:
  - 야간 배치 전송 (실시간 불필요한 분석 데이터는 1일 1회 전송)
  - 압축 전송 (Parquet 포맷 → CSV 대비 60~80% 용량 감소)
  - GCP Storage Transfer Service 활용 (스케줄링, 자동 재시도)
  - 전송량: 원본 10TB/일 → 압축 후 ~3TB/일 → 월 Egress 비용 ~$8,100
```

> **Parquet**: 열 기반(columnar) 데이터 저장 형식. CSV(행 기반) 대비 분석 쿼리 성능이 높고, 압축률도 높다. BigQuery, Spark 등 분석 도구에서 네이티브 지원.

---

## 네트워크 연결

```
AWS VPC ←── Megaport (3rd Party Interconnect) ──→ GCP VPC
   ↑                                                ↑
   └──── VPN Gateway ──────────────────── Azure VNet
```

| 연결 | 방식 | 대역폭 | 월 비용 (예상) |
|------|------|--------|--------------|
| AWS ↔ GCP | Megaport (3rd Party Interconnect) | 10 Gbps | $2,000~5,000 |
| AWS ↔ Azure | VPN Gateway | 1.25 Gbps | $500~1,000 |
| 데이터 분석 | Storage Transfer (배치) | 제한 없음 | Egress 비용만 |

> **Megaport**: AWS, GCP, Azure 등 여러 CSP의 네트워크를 물리적으로 상호 연결(Interconnect)하는 3rd Party 서비스. CSP 간 전용선 연결을 제공하여 인터넷 경유보다 안정적인 대역폭과 낮은 지연을 제공한다.

---

## 비용 관리

### 통합 비용 가시화

**Why 통합 도구가 필요한가:** AWS Cost Explorer, GCP Billing Export, Azure Cost Management를 각각 보면, 전체 지출을 팀별/서비스별로 통합 분석할 수 없다.

```
┌────────────────────────────────────┐
│        Apptio / CloudHealth        │
│  ┌──────┐  ┌──────┐  ┌──────┐     │
│  │ AWS  │  │ GCP  │  │Azure │     │
│  │ CUR  │  │Billing│ │ Cost │     │
│  │      │  │Export │  │Mgmt │     │
│  └──────┘  └──────┘  └──────┘     │
│       통합 대시보드 + 팀별 비용 분배  │
│       + 예산 초과 알림 + 이상 탐지    │
└────────────────────────────────────┘
```

> **CUR(Cost and Usage Report)**: AWS의 상세 비용/사용량 보고서. 시간별, 리소스별, 태그별 비용을 CSV/Parquet로 S3에 저장하여 분석에 활용한다.

### 월간 비용 예상

| CSP | 워크로드 | 월 비용 | 비율 |
|-----|---------|--------|------|
| AWS | 핵심 서비스 + DB | $50,000 | 67% |
| GCP | 데이터 분석 + ML | $15,000 | 20% |
| Azure | EU 컴플라이언스 | $5,000 | 7% |
| 데이터 전송 | Cross-Cloud Egress (AWS→GCP 약 3TB/일 기준) | $3,000 | 4% |
| 관리 도구 | Datadog($1,500), Vault($500) 등 | $2,000 | 3% |
| **합계** | | **$75,000** | 100% |

---

## 리스크 및 과제

| 과제 | 영향 | 대응 |
|------|------|------|
| 운영 복잡도 증가 | 장애 대응 시 어떤 CSP 문제인지 파악 어려움 | Platform Team 3~5명 전담, 통합 모니터링(Datadog) 필수 |
| 인력 역량 | AWS/GCP/Azure 모두 다룰 수 있는 인력 부족 | CSP별 1~2명 전문가 + 전원 크로스 트레이닝 |
| 데이터 일관성 | AWS(Primary)와 GCP(분석) 간 데이터 동기화 지연 | 이벤트 기반 동기화, 분석 데이터는 최종 일관성(Eventual Consistency) 허용 |
| 보안 통합 | 3개 CSP의 IAM/보안 정책을 일관되게 유지 | Vault(시크릿) + OPA(정책) 중앙 관리, 분기별 보안 감사 |

---

## 실무 팁

- 멀티클라우드 전략 수립 시 가장 흔한 실수는 **모든 서비스를 이식 가능하게 만들려는 것**이다. 이식성이 필요한 서비스(K8s 기반 앱)와 CSP 네이티브를 써야 하는 서비스(BigQuery, DynamoDB)를 명확히 구분하라. "이식성을 위해 BigQuery 대신 PostgreSQL을 쓰겠다"는 빅데이터 분석에서 성능과 비용 모두 손해다.
- Cross-Cloud Egress 비용은 월 $3,000~$10,000 수준으로 무시할 수 없다. 데이터 파이프라인은 **야간 배치 + 압축(Parquet/ORC) 전송**으로 비용을 최소화하라. 실시간 전송이 꼭 필요한 데이터만 스트리밍하고, 나머지는 1일 1회 배치로 충분한지 검토하라.
- **Platform Team은 최소 3~5명의 전담 인력이 필요하다.** K8s 관리, Terraform 유지보수, 모니터링 운영, 보안 감사를 담당한다. 인력이 부족하면 단일 CSP에 집중하는 것이 운영 효율 면에서 훨씬 유리하다. 멀티클라우드는 인력 여유가 있을 때 도입하라.

---

## 참고문헌

- [Google Cloud BigQuery Overview](https://cloud.google.com/bigquery/docs/introduction)
- [HashiCorp Vault Documentation](https://developer.hashicorp.com/vault/docs)
- [Terraform Multi-Cloud Guide](https://developer.hashicorp.com/terraform/tutorials)
- [AWS Well-Architected - Multi-Account Strategy](https://docs.aws.amazon.com/whitepapers/latest/organizing-your-aws-environment/organizing-your-aws-environment.html)
- [Megaport Documentation](https://docs.megaport.com/)
