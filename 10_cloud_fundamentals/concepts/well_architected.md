# AWS Well-Architected Framework

## 등장 배경

클라우드 초기(2010년대 초), 많은 기업이 온프레미스의 설계 방식을 그대로 클라우드에 적용했다. 단일 AZ에 모든 서비스를 배치하거나, 오토스케일링 없이 고정 서버를 운영하거나, IAM 루트 계정을 일상적으로 사용하는 등의 문제가 만연했다. 그 결과 클라우드의 이점(탄력성, 고가용성, 비용 효율)을 전혀 활용하지 못한 채 비용만 높아지는 사례가 빈번했다.

AWS는 수천 건의 고객 아키텍처 리뷰 경험을 축적하면서, **반복적으로 나타나는 실수 패턴과 모범 사례**를 체계화했다. 2015년에 처음 발표된 Well-Architected Framework는 "클라우드에서 잘 설계된 아키텍처란 무엇인가?"에 대한 **평가 기준과 개선 가이드**를 6대 원칙(Pillar)으로 정리한 것이다. 이후 Azure, GCP도 유사한 프레임워크(Azure Well-Architected Framework, Google Cloud Architecture Framework)를 발표하여 업계 표준이 되었다.

---

## 1. 개요

AWS Well-Architected Framework는 클라우드 아키텍처를 **진단하고 개선하기 위한 질문 기반 프레임워크**이다. 각 원칙(Pillar)마다 "이 아키텍처는 XX를 어떻게 처리하고 있는가?"라는 질문에 답하면서, 위험 요소를 식별하고 개선 방향을 도출한다.

---

## 2. 6대 원칙 — Why → How → What

### 1) 운영 우수성 (Operational Excellence)

**Why — 왜 중요한가:** 시스템이 안정적으로 운영되지 않으면, 아무리 좋은 아키텍처도 의미가 없다. 장애 발생 시 수동으로 대응하면 복구 시간이 길어지고 인적 실수가 반복된다.

**How — 어떻게 달성하는가:**

| 설계 원칙 | 설명 | 구체적 실천 |
|----------|------|-----------|
| 코드로 운영 | 인프라와 운영 절차를 코드로 관리 | IaC(Terraform, CloudFormation)로 인프라 정의, 자동화된 배포/롤백 |
| 작은 변경 | 빈번한 소규모 배포로 리스크 분산 | CI/CD(Continuous Integration/Continuous Delivery) 파이프라인 구축 |
| 운영 절차 개선 | 반복적 작업을 자동화 | **런북(Runbook)**: 장애 대응 절차를 문서화하고 자동화한 것. SSM Automation으로 실행 |
| 장애 예측 | 의도적으로 장애를 주입하여 대응 능력 검증 | **Chaos Engineering**: 프로덕션 환경에서 의도적으로 장애(서버 종료, 네트워크 차단 등)를 일으켜 시스템의 복원력을 사전에 검증하는 엔지니어링 실천법. Netflix의 Chaos Monkey가 대표적이며, AWS FIS(Fault Injection Simulator)로 수행한다 |

> **Chaos Engineering의 동작 방식:** Chaos Engineering은 단순히 "서버를 죽여보는 것"이 아니다. (1) 시스템의 정상 상태를 정의하고 → (2) 가설을 세우고("AZ-a가 다운되어도 서비스는 유지될 것이다") → (3) 실제로 장애를 주입하고 → (4) 가설과 결과를 비교하여 약점을 발견하는 과학적 실험 프로세스다. Netflix, Amazon, Google 등이 정기적으로 수행하고 있으며, **Game Day**라고 불리는 팀 단위 장애 대응 훈련으로 확장하기도 한다.

### 2) 보안 (Security)

**Why:** 클라우드에서는 네트워크 경계가 확장되고, API로 모든 리소스에 접근 가능하므로, 잘못된 IAM 설정 하나로 전체 인프라가 노출될 수 있다. 2019년 Capital One 해킹 사건은 WAF(Web Application Firewall) 설정 오류로 1억 명의 개인정보가 유출된 사례다.

| 설계 원칙 | 설명 | 구체적 실천 |
|----------|------|-----------|
| 강력한 신원 관리 | 모든 접근에 인증/인가 필요 | IAM 최소 권한 원칙, MFA(다중 인증) 필수, 루트 계정 미사용 |
| 추적 가능성 | 누가, 언제, 무엇을 했는지 기록 | CloudTrail(모든 API 호출 로깅), VPC Flow Logs |
| 모든 계층에 보안 | 네트워크, OS, 앱 레벨 각각 보안 적용 | Security Group(인스턴스 방화벽), NACL(서브넷 방화벽), WAF(웹 방화벽) |
| 데이터 보호 | 전송 중/저장 시 암호화 | KMS(Key Management Service)로 암호화 키 관리, TLS 전송 암호화 |
| 보안 자동화 | 수동 감사가 아닌 자동 탐지/대응 | GuardDuty(위협 탐지), Config Rules(설정 준수 자동 검사) |

### 3) 안정성 (Reliability)

**Why:** 클라우드에서도 장애는 발생한다. AZ 단위 장애, 서비스 장애, 네트워크 파티션 등. 안정성의 핵심은 "장애를 예방하는 것"이 아니라 **"장애 발생 시 빠르게 복구하는 것"**이다.

| 설계 원칙 | 설명 | 구체적 실천 |
|----------|------|-----------|
| 자동 복구 | 장애 감지 → 자동 페일오버 | 헬스체크 + ALB 자동 페일오버, RDS Multi-AZ 자동 페일오버 (30~60초) |
| 수평 확장 | 단일 장애점 제거 | 오토스케일링으로 인스턴스를 분산, 하나가 죽어도 나머지가 처리 |
| 용량 추정 중단 | 사전 용량 계획 대신 자동 조절 | 클라우드 탄력성 활용 — 피크를 예측하지 않고 실시간 대응 |
| 변경 관리 자동화 | 수동 배포의 인적 실수 방지 | IaC, 자동 테스트, 카나리 배포(소수 사용자에게 먼저 배포하여 문제 확인) |
| 장애 테스트 | 복구 절차가 실제로 작동하는지 검증 | Chaos Engineering 정기 수행 (분기 1회 이상) |

### 4) 성능 효율성 (Performance Efficiency)

**Why:** 클라우드는 수백 가지 인스턴스 타입과 서비스를 제공한다. 잘못된 선택은 성능 저하와 비용 낭비로 이어진다. 예를 들어 CPU 집약 워크로드에 범용 인스턴스(m5)를 쓰면, 컴퓨팅 최적화 인스턴스(c5)보다 비용 대비 성능이 30% 낮을 수 있다.

| 설계 원칙 | 설명 | 구체적 실천 |
|----------|------|-----------|
| 최신 기술 민주화 | 복잡한 기술을 관리형 서비스로 쉽게 사용 | ML을 직접 구축하지 않고 SageMaker로, 검색 엔진을 OpenSearch Service로 |
| 글로벌 배포 | 사용자와 가까운 곳에서 서비스 제공 | CDN(CloudFront), 멀티 리전 배포로 지연시간 최소화 |
| 서버리스 활용 | 인프라 관리 없이 코드 실행 | Lambda, Fargate로 인프라 운영 부담 제거 |
| 실험 용이성 | 다양한 옵션을 빠르게 테스트 | 인스턴스 타입 변경, 서비스 교체를 수 분 내에 실험 가능 |

### 5) 비용 최적화 (Cost Optimization)

**Why:** 클라우드는 "사용한 만큼 지불"이지만, 관리하지 않으면 온프레미스보다 비용이 더 높아질 수 있다. Gartner(2020)에 따르면 클라우드 비용의 약 30%가 낭비(유휴 리소스, 과다 프로비저닝)라고 추정된다.

| 설계 원칙 | 설명 | 구체적 실천 |
|----------|------|-----------|
| 클라우드 재무 관리 | 비용을 엔지니어링 문화로 관리 | **FinOps**: 엔지니어링, 재무, 비즈니스 팀이 협업하여 클라우드 비용을 최적화하는 운영 프레임워크. "비용도 아키텍처의 일부"라는 원칙으로, 개발팀이 자신이 사용하는 리소스 비용을 인지하고 책임지게 만드는 문화 |
| 소비 모델 채택 | 사용한 만큼만 지불 | On-Demand, Reserved, Spot을 워크로드 특성에 맞게 조합 |
| 전체 효율 측정 | 비즈니스 성과 대비 비용 추적 | "주문 1건당 인프라 비용"처럼 비즈니스 메트릭과 연결 |
| 비용 분석 | 어디서 비용이 발생하는지 가시화 | 태깅(팀/서비스별 태그), Cost Explorer, Budgets(예산 초과 알림) |
| 관리형 서비스 활용 | 운영 인력 비용 절감 | EC2 자체 운영 DB → RDS로 전환하면 DBA 인건비 절감 |

> **FinOps Foundation**에서 정의하는 FinOps의 3단계: Inform(비용 가시화) → Optimize(비용 최적화) → Operate(비용 문화 정착)

### 6) 지속 가능성 (Sustainability) — 2021 추가

**Why:** 전 세계 데이터센터가 소비하는 전력은 전체 전력의 약 1~2%를 차지한다 (IEA, 2022). 클라우드 아키텍처의 효율성이 직접적으로 에너지 소비와 탄소 배출에 영향을 미친다.

| 설계 원칙 | 설명 | 구체적 실천 |
|----------|------|-----------|
| 영향 이해 | 탄소 발자국 측정 | AWS Customer Carbon Footprint Tool로 CO2 배출량 확인 |
| 목표 수립 | 지속 가능성 KPI 설정 | "트랜잭션당 에너지 소비" 같은 효율 메트릭 추적 |
| 최대 활용 | 유휴 리소스 최소화 | Right-Sizing, 서버리스(사용 시에만 리소스 소비), 야간/주말 개발 환경 중지 |
| 관리형 서비스 | CSP의 효율적 인프라 활용 | CSP 데이터센터는 자체 운영 DC 대비 에너지 효율이 3~5배 높음 (Uptime Institute, 2022) |

#### Graviton (ARM) — 왜 에너지 효율적인가

AWS Graviton은 ARM 아키텍처 기반의 AWS 자체 설계 프로세서다.

**에너지 효율이 높은 기술적 이유:**
1. **RISC 아키텍처**: ARM은 RISC(Reduced Instruction Set Computing) 설계로, 명령어 세트가 단순하여 같은 작업에 더 적은 트랜지스터를 사용한다. x86(Intel/AMD)의 CISC(Complex Instruction Set Computing) 대비 트랜지스터당 전력 소비가 낮다.
2. **전력 관리**: ARM 프로세서는 원래 모바일 기기(스마트폰, 태블릿)용으로 설계되어 전력 효율이 설계의 최우선 목표다. 이 설계 철학이 서버용 Graviton에도 적용된다.
3. **수치**: Graviton3는 동일 성능의 x86 인스턴스 대비 **최대 60% 적은 에너지**를 사용한다 (AWS re:Invent 2022 발표). 가격도 **최대 40% 저렴**하다.

이 때문에 지속 가능성 원칙에서 Graviton(ARM) 인스턴스 사용을 권장한다.

---

## 3. Well-Architected Review 프로세스

```
1. 워크로드 정의 → 검토 대상 시스템 선정
2. 설문 응답    → 6대 원칙별 질문에 답변 (약 50개 질문)
3. 개선점 식별  → High/Medium Risk 항목 도출
4. 개선 계획    → 우선순위 기반 개선 로드맵 수립
5. 반복         → 분기/반기별 재검토
```

### 위험도 분류

| 위험도 | 의미 | 조치 | 예시 |
|--------|------|------|------|
| **HRI (High Risk Issue)** | 즉시 개선 필요 | 단기 계획 수립 (1~2주 내) | 단일 AZ 배포, IAM 루트 계정 일상 사용 |
| **MRI (Medium Risk Issue)** | 개선 권장 | 중기 계획 수립 (1~3개월) | 암호화 미적용, 백업 미설정 |
| **No Risk** | 모범 사례 준수 | 유지 | Multi-AZ, 자동 백업, 태깅 정책 적용 |

---

## 4. 원칙별 핵심 서비스 매핑

| 원칙 | AWS 핵심 서비스 |
|------|----------------|
| 운영 우수성 | CloudFormation, Systems Manager, X-Ray(분산 트레이싱), CloudWatch |
| 보안 | IAM, KMS, GuardDuty, Security Hub, WAF |
| 안정성 | Auto Scaling, Route 53(DNS 기반 페일오버), S3, RDS Multi-AZ |
| 성능 효율성 | CloudFront, ElastiCache, Lambda, Auto Scaling |
| 비용 최적화 | Cost Explorer, Budgets, Trusted Advisor, Compute Optimizer |
| 지속 가능성 | Graviton (ARM), Lambda, S3 Intelligent-Tiering(접근 빈도에 따라 스토리지 계층 자동 전환) |

---

## 5. 실무 적용 체크리스트

```
□ Multi-AZ 배포로 고가용성 확보
□ 오토스케일링 설정 (CPU 60~70% 임계값)
□ IAM 최소 권한 원칙 적용
□ 저장/전송 데이터 암호화
□ CloudTrail 활성화, 중앙 로깅
□ 태깅 정책 수립, 비용 추적
□ 백업/복구 테스트 분기 1회
□ 보안 패치 자동화
□ 비용 알림 설정 (예산 80% 도달 시)
□ Well-Architected Review 반기 1회
```

---

## 실무 팁

- Well-Architected Review는 AWS 콘솔의 Well-Architected Tool을 통해 **무료로** 수행할 수 있다. 파트너사를 통한 유료 리뷰도 있지만, 첫 리뷰는 자체적으로 수행하여 현재 수준을 파악하는 것이 좋다.
- 6대 원칙 중 **보안**과 **안정성**은 서비스 런칭 전에 반드시 갖춰야 하고, **비용 최적화**와 **지속 가능성**은 운영 안정화 후 점진적으로 개선하라. 이 순서가 중요한 이유는, 비용 최적화를 위해 인스턴스 수를 줄였다가 안정성이 무너지는 일을 방지하기 위함이다.
- AWS Trusted Advisor는 Well-Architected 원칙에 기반한 자동 검사를 제공한다. Business/Enterprise Support 플랜(월 $100~)에서 모든 검사 항목을 사용할 수 있다.

---

## 참고문헌

- [AWS Well-Architected Framework](https://aws.amazon.com/architecture/well-architected/)
- [AWS Well-Architected Tool](https://docs.aws.amazon.com/wellarchitected/latest/userguide/intro.html)
- [Google Cloud Architecture Framework](https://cloud.google.com/architecture/framework)
- [Azure Well-Architected Framework](https://learn.microsoft.com/en-us/azure/well-architected/)
- [FinOps Foundation](https://www.finops.org/)
- [Principles of Chaos Engineering](https://principlesofchaos.org/)
- [IEA - Data Centres and Data Transmission Networks](https://www.iea.org/energy-system/buildings/data-centres-and-data-transmission-networks)
