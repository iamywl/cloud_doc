# 클라우드 시스템 설계 시험 & 면접 대비 자료

클라우드 및 시스템 설계 관련 **시험 대비**와 **면접 준비**를 위한 종합 학습 자료입니다.

---

## 자료 구성

```
cloud_edu/
├── system_design/    ← 개념서 (14개 주제, 핵심 개념 + 서술형 예제 + 모범 답안)
├── questions/        ← 문제집 (110문제, 토글로 답안 숨김/표시)
├── solutions/        ← 풀이집 (개념 설명 + 나무위키 스타일 링크)
└── interview/        ← 면접 문제집 HTML 버전
```

| 자료 | 용도 | 형식 |
|------|------|------|
| [개념서](system_design/) | 주제별 핵심 개념 정리 + 서술형 시험 대비 | Markdown |
| [문제집](questions/) | 면접/시험 문제 110개, 답안 토글 | Markdown (`<details>` 태그) |
| [풀이집](solutions/) | 개념부터 차근차근 설명, 위키 스타일 링크 | Markdown (상호 링크) |
| [면접 문제집 (HTML)](interview/questions.html) | 브라우저에서 보는 면접 문제집 | HTML + CSS |

---

## 개념서 (system_design/)

### 시스템 설계 핵심 주제

| # | 주제 | 파일 | 핵심 키워드 |
|---|------|------|------------|
| 01 | [모니터링 시스템 구축](system_design/01_monitoring.md) | `01_monitoring.md` | Observability 3 Pillars, 4 Golden Signals, ELK, Prometheus, Grafana |
| 02 | [로드밸런서](system_design/02_load_balancer.md) | `02_load_balancer.md` | L4/L7, 라운드로빈, 최소연결, 헬스체크, SSL Termination |
| 03 | [고가용성 구축](system_design/03_high_availability.md) | `03_high_availability.md` | SPOF 제거, Active-Active/Standby, Failover, MTBF/MTTR |
| 04 | [3티어 아키텍처](system_design/04_three_tier_architecture.md) | `04_three_tier_architecture.md` | Presentation/Application/Data, 계층 분리, 보안 구간 |
| 05 | [하이브리드 클라우드 전략](system_design/05_hybrid_cloud.md) | `05_hybrid_cloud.md` | 온프레미스 vs 클라우드, 6R 마이그레이션, Direct Connect |
| 06 | [대용량 트래픽 처리](system_design/06_large_scale_traffic.md) | `06_large_scale_traffic.md` | 캐싱, 비동기처리, 샤딩, 서킷브레이커, 대기열 |

### 클라우드 전반 지식

| # | 주제 | 파일 | 핵심 키워드 |
|---|------|------|------------|
| 07 | [클라우드 컴퓨팅 기초](system_design/07_cloud_fundamentals.md) | `07_cloud_fundamentals.md` | IaaS/PaaS/SaaS, NIST 5대 특성, CAPEX/OPEX |
| 08 | [클라우드 네트워킹](system_design/08_networking.md) | `08_networking.md` | VPC, 서브넷, Security Group, NACL, CDN, DNS |
| 09 | [오토스케일링과 서버리스](system_design/09_autoscaling_serverless.md) | `09_autoscaling_serverless.md` | Scale-Up/Out, ASG, Lambda, Cold Start |
| 10 | [클라우드 보안](system_design/10_security.md) | `10_security.md` | 공유책임모델, IAM, 암호화, Defense in Depth |
| 11 | [컨테이너와 오케스트레이션](system_design/11_container_orchestration.md) | `11_container_orchestration.md` | Docker, Kubernetes, Pod/Deployment/Service, 배포전략 |
| 12 | [데이터베이스 설계와 확장](system_design/12_database.md) | `12_database.md` | RDBMS/NoSQL, CAP, 샤딩, 캐싱, CQRS |
| 13 | [CI/CD와 DevOps](system_design/13_cicd_devops.md) | `13_cicd_devops.md` | 파이프라인, IaC, GitOps, Blue/Green, Canary |
| 14 | [재해 복구](system_design/14_disaster_recovery.md) | `14_disaster_recovery.md` | RPO/RTO, Pilot Light, Warm Standby, Multi-Site |

---

## 문제집 (questions/)

> 총 **110문제** | 초급 30 · 중급 42 · 고급 38
>
> 답안은 **토글 버튼**으로 숨겨져 있습니다. 클릭하면 펼쳐집니다.

| # | 카테고리 | 문제 범위 | 문제 수 |
|---|---------|----------|---------|
| 01 | [네트워킹](questions/01_networking.md) | Q1~Q13 | 13 |
| 02 | [컴퓨팅](questions/02_computing.md) | Q14~Q24 | 11 |
| 03 | [스토리지·DB](questions/03_storage_db.md) | Q25~Q38 | 14 |
| 04 | [보안](questions/04_security.md) | Q39~Q49 | 11 |
| 05 | [아키텍처 설계](questions/05_architecture.md) | Q50~Q64 | 15 |
| 06 | [컨테이너·K8s](questions/06_container_k8s.md) | Q65~Q75 | 11 |
| 07 | [DevOps·CI/CD](questions/07_devops_cicd.md) | Q76~Q85 | 10 |
| 08 | [모니터링·SRE](questions/08_monitoring_sre.md) | Q86~Q93 | 8 |
| 09 | [대규모 시스템](questions/09_large_scale.md) | Q94~Q102 | 9 |
| 10 | [시나리오·실무](questions/10_scenario.md) | Q103~Q110 | 8 |

---

## 풀이집 (solutions/)

> 개념 설명부터 차근차근 정리한 풀이집입니다.
>
> **나무위키 스타일 링크**로 관련 개념 간 자유롭게 탐색할 수 있습니다.

| # | 카테고리 | 핵심 개념 |
|---|---------|----------|
| 01 | [네트워킹](solutions/01_networking.md) | VPC, 서브넷, DNS/CDN, VPN/DC, 로드밸런서, 서비스메시, Zero Trust |
| 02 | [컴퓨팅](solutions/02_computing.md) | EC2, 비용최적화, 오토스케일링, EBS, 서버리스, 컨테이너, 가상화 |
| 03 | [스토리지·DB](solutions/03_storage_db.md) | S3, RDBMS/NoSQL, CAP, 샤딩, 복제지연, CQRS, 분산트랜잭션 |
| 04 | [보안](solutions/04_security.md) | 공유책임모델, IAM, 암호화, WAF/DDoS, Secrets, 침해대응 |
| 05 | [아키텍처 설계](solutions/05_architecture.md) | 아키텍처패턴, MSA, 이벤트드리븐, 분산시스템패턴, 시스템설계실전 |
| 06 | [컨테이너·K8s](solutions/06_container_k8s.md) | Docker, K8s아키텍처, 워크로드, 네트워킹, 스케일링, 보안 |
| 07 | [DevOps·CI/CD](solutions/07_devops_cicd.md) | CI/CD, 브랜칭, IaC/Terraform, GitOps, 배포전략, SRE |
| 08 | [모니터링·SRE](solutions/08_monitoring_sre.md) | Observability, Prometheus, Golden Signals, 트레이싱, SLO |
| 09 | [대규모 시스템](solutions/09_large_scale.md) | 캐싱, 메시지큐, 검색, 데이터처리, 글로벌아키텍처, CDN |
| 10 | [시나리오·실무](solutions/10_scenario.md) | 트러블슈팅, 비용최적화, MSA전환, 멀티클라우드, On-Call |

---

## 학습 가이드

### 1단계: 개념 이해
[개념서](system_design/)의 핵심 개념 섹션을 읽고, 용어와 원리를 이해합니다.

### 2단계: 문제 풀기
[문제집](questions/)에서 답안을 보지 않고 직접 답을 작성해봅니다.

### 3단계: 답안 비교
토글을 열어 모범 답안과 비교하여 부족한 부분을 파악합니다.

### 4단계: 개념 보강
[풀이집](solutions/)에서 부족한 개념을 찾아 링크를 따라가며 깊이 학습합니다.

### 5단계: 주제 간 연결
실제 시스템 설계에서는 여러 주제가 복합적으로 적용됩니다.
- 예: 대용량 트래픽 처리 = 로드밸런서 + 오토스케일링 + 캐싱 + 모니터링
- 예: 고가용성 구축 = 3티어 아키텍처 + 로드밸런서 + 재해 복구 + 모니터링

---

## 서술형 답안 작성 팁

1. **구조화**: 번호를 매겨 체계적으로 서술 (1. 현황분석 → 2. 설계방안 → 3. 기대효과)
2. **구체성**: 추상적 표현보다 구체적 기술명, 수치를 포함 (예: "캐시 사용" → "Redis TTL 30초 캐싱")
3. **근거 제시**: 왜 이 방안을 선택했는지 이유를 설명
4. **다이어그램 활용**: 아키텍처를 텍스트 또는 그림으로 함께 표현
5. **트레이드오프**: 장단점을 균형있게 언급하여 깊이 있는 답변 작성
