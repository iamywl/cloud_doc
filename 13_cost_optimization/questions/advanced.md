# 클라우드 비용 최적화 - 고급 문제

## 난이도: `고급`

---

### 문제 1
> 월 클라우드 비용 $500K인 엔터프라이즈에서 FinOps 프레임워크를 도입하려 한다. 12개월 로드맵을 수립하고, 각 단계에서의 핵심 활동과 기대 효과를 서술하시오.

<details><summary>답안 보기</summary>

**등장 배경**: 엔터프라이즈 규모에서 클라우드 비용이 통제 불가능해지는 근본 원인은 **CapEx(자본 지출)에서 OpEx(운영 비용)로의 전환**에 있다. CapEx 모델에서는 서버 구매에 결재 프로세스가 자연스러운 비용 통제 역할을 했지만, OpEx 모델에서는 누구나 API로 즉시 리소스를 생성할 수 있어 거버넌스(Governance, 비용 승인/통제 체계)가 부재하면 비용이 기하급수적으로 증가한다. FinOps(Financial Operations)는 이 구조적 문제를 해결하기 위한 조직적 프레임워크이다.

**Phase 1: Crawl (1~3개월) - 가시성 확보**

핵심 활동:
- AWS Organizations OU(Organizational Unit, 계정을 그룹으로 묶는 단위) 구조 정리 및 통합 빌링 활성화
- 필수 태그 정책 수립 (Environment, Team, Project, Owner, CostCenter)
- SCP(Service Control Policy)로 미태깅 리소스 생성 차단, 태깅률 70% 목표
- CUR(Cost & Usage Report, 시간별 상세 과금 데이터) → S3 → Athena(서버리스 SQL 엔진) → QuickSight 대시보드 구축
- 팀별 Showback(비용을 보여주되 청구하지 않는 방식) 리포트 시작

WHY 이 단계가 먼저인가: 가시성 없이 최적화를 시도하면 효과 측정이 불가능하다. "EC2 비용 $200K" 정보만으로는 어떤 팀이 어떤 프로젝트에서 낭비하는지 알 수 없다. 태그 기반 비용 분해가 선행되어야 ROI가 높은 최적화 대상을 식별할 수 있다.

기대 효과: 비용 가시성 확보, 주요 비용 항목 및 낭비 구간 식별

**Phase 2: Walk (4~6개월) - 최적화 실행**

핵심 활동:
- Compute Optimizer(ML 기반 인스턴스 적정화 권고 도구) 기반 인스턴스 적정화 — 과잉 프로비저닝(실제 사용량보다 큰 리소스 할당) 정리
- Savings Plan/RI 구매 (커버리지 목표 60%) — 적정화 후 안정된 사용 패턴에 대해 약정
- 개발/테스트 환경 Instance Scheduler(Lambda 기반 자동 시작/중지 솔루션) 도입
- Graviton(AWS 자체 설계 ARM 프로세서, 동일 성능에서 20% 저렴) 전환 프로그램 시작
- S3 라이프사이클 정책(접근 빈도에 따라 자동으로 저렴한 스토리지 클래스로 이동) 전사 적용
- 유휴 리소스 정리 캠페인 (미사용 EBS, EIP, 스냅샷, 0-connection RDS)

기대 효과: 월 비용 20~30% 절감 ($100K~$150K/월)

**Phase 3: Run (7~12개월) - 자동화와 문화**

핵심 활동:
- Showback → Chargeback(팀 예산에서 실제 비용을 차감하는 정산 시스템) 전환
- Cost Anomaly Detection(ML 기반 비용 이상 자동 감지 서비스, 무료) 활성화
- IaC 파이프라인에 Infracost 연동 (Terraform PR 시 비용 영향 자동 코멘트)
- 팀별 비용 KPI(Key Performance Indicator) 도입 — Unit Economics(고객당/트랜잭션당 비용)
- 분기별 아키텍처 비용 리뷰 정례화

기대 효과: 총 30~40% 절감 ($150K~$200K/월), 비용 의식 문화 정착

**핵심 성공 요인:**
- 경영진 스폰서십 확보 (CTO/CFO 레벨) — 태깅 강제와 Chargeback은 팀 행동 변화를 요구하므로 경영진 지원 필수
- FinOps 전담 인력 배치 (최소 1~2명) — 기술+재무 이해가 모두 필요한 역할
- 엔지니어링/재무/비즈니스 간 정기적 협업 체계 구축

</details>

---

### 문제 2
> 마이크로서비스 아키텍처에서 서비스 간 통신 비용(크로스 AZ 트래픽)이 월 $30K에 달하는 상황이다. 비용을 줄이면서 가용성을 유지하는 아키텍처 설계 방안을 서술하시오.

<details><summary>답안 보기</summary>

**등장 배경**: 마이크로서비스 아키텍처(MSA, 하나의 애플리케이션을 독립적인 작은 서비스들로 분리하는 설계)에서는 서비스 간 네트워크 호출이 빈번하다. 고가용성(HA)을 위해 각 서비스를 여러 AZ(Availability Zone, 동일 리전 내 물리적으로 분리된 데이터센터)에 분산 배치하면, **서비스 A(AZ-a)가 서비스 B(AZ-b)를 호출할 때마다 크로스 AZ 트래픽 비용($0.01/GB 양방향)이 발생**한다. 서비스 수가 수십 개이고 호출 빈도가 높으면 이 비용이 급증한다.

**문제 분석:**
마이크로서비스가 여러 AZ에 분산 배치되면 서비스 간 호출 시 크로스 AZ 트래픽($0.01/GB 양방향)이 발생한다. $30K/월은 약 3,000TB/월(양방향 합산)의 서비스 간 트래픽을 의미한다.

**해결 방안:**

**1. AZ-Aware 라우팅 (예상 절감: $24K, 80%)**
- 서비스 메시(Service Mesh — Istio, App Mesh 등 서비스 간 통신을 관리하는 인프라 레이어)에서 같은 AZ의 인스턴스를 우선 호출하도록 설정
- Kubernetes의 `topologySpreadConstraints`와 topology-aware routing 활용
  - topology-aware routing: 동일 AZ 내 Pod를 우선 라우팅하는 Kubernetes 기능
- **같은 AZ 내 호출은 무료**이므로 크로스 AZ 호출을 80% 이상 감소 가능
- WHY 80%인가: 각 AZ에 최소 인스턴스가 배치되어 있으면, 대부분의 요청이 같은 AZ에서 처리되지만 특정 AZ의 인스턴스가 장애이거나 용량이 부족하면 다른 AZ로 라우팅됨

**2. 데이터 직렬화 최적화 (예상 절감: $1.5K, 추가 5%)**
- JSON → Protocol Buffers(바이너리 직렬화 포맷)/gRPC로 전환 — 페이로드(전송 데이터 크기) 50~70% 축소
- 응답 압축(gzip) 적용 — 추가 60~80% 축소
- 불필요한 필드 제거 (필요한 필드만 선택적 반환, GraphQL의 Field Selection과 유사)

**3. 캐싱 전략 (예상 절감: $1K, 추가 3%)**
- 서비스 간 자주 조회하는 데이터를 로컬 캐시(인메모리) 또는 같은 AZ의 Redis(인메모리 데이터 저장소)에 캐싱
- API 응답 캐싱으로 호출 횟수 자체를 감소 — 호출이 줄면 트래픽도 줄어듦

**4. 이벤트 기반 통신 전환 (예상 절감: $0.5K)**
- 동기 HTTP 호출을 비동기 이벤트(SQS/SNS/EventBridge)로 전환 — 실시간 응답이 불필요한 경우
- 이벤트 배치 처리(Batching)로 메시지 수 감소 — 개별 전송 대비 네트워크 오버헤드 감소

**5. 서비스 통합 검토**
- 과도하게 분리된 서비스를 적절히 병합 — 호출 빈도가 극히 높은 서비스 쌍은 같은 프로세스로 통합 고려
- 예: 주문 서비스와 재고 조회 서비스가 요청마다 1:1 호출하면 통합이 효율적

**가용성 유지 전략:**
- AZ-Aware 라우팅에 fallback 설정: 같은 AZ 인스턴스 실패 시 다른 AZ로 자동 전환
- 각 AZ에 최소 인스턴스 수 보장 (AZ당 최소 1대)
- 헬스 체크(Health Check) 기반 자동 트래픽 전환

예상 총 절감: AZ-Aware 라우팅만으로 $24K/월(80%), 추가 최적화로 총 $27K/월(90%) 절감 가능. 잔여 $3K는 불가피한 크로스 AZ 트래픽(AZ 장애 시 fallback, 불균형 배치)이다.

</details>

---

### 문제 3
> 서버리스(Lambda)와 컨테이너(Fargate) 기반 아키텍처의 비용 손익분기점을 분석하는 방법을 설명하고, 하이브리드 전략의 설계 방안을 서술하시오.

<details><summary>답안 보기</summary>

**등장 배경**: Lambda(서버리스, 함수 단위로 실행되며 사용한 시간/요청 수에만 과금)와 Fargate(컨테이너, Task가 상시 실행되며 vCPU/메모리 x 가동 시간에 과금)는 비용 구조가 근본적으로 다르다. Lambda는 요청 비례 선형 증가, Fargate는 기본 비용 + 소폭 스케일링이므로 트래픽 규모에 따라 유불리가 교차하는 **손익분기점(Break-even Point)**이 존재한다.

**비용 모델 차이:**
- **Lambda**: 요청 수 + GB-초(할당 메모리 x 실행 시간) 과금. 트래픽 0이면 비용 0이지만, 요청 수에 정비례하여 비용 증가. 추가로 API Gateway 비용($1.00/1M 요청, HTTP API 기준)이 전체 비용의 50~70%를 차지
- **Fargate**: Task 수 x (vCPU + 메모리) x 가동 시간. 최소 1 Task의 기본 비용이 항상 발생하지만, 요청이 늘어도 Task 용량 내에서는 추가 비용 없음

**손익분기점 산출 공식:**
```
Lambda 비용 = (요청수 x $0.20/1M) + (요청수 x 실행시간(초) x 메모리(GB) x $0.0000166667) + API Gateway 비용
Fargate 비용 = (Task수 x vCPU시간 x $0.04048) + (Task수 x 메모리GB시간 x $0.004445) + ALB 비용($24/월~)
```

일반적으로 **일 200~300만 요청**(128MB/200ms 기준)에서 손익분기점이 형성된다. 그 이하면 Lambda가, 그 이상이면 Fargate가 유리하다.

손익분기점이 이동하는 변수:
- Lambda 메모리 증가(128→256MB): 비용 2배 → 분기점이 왼쪽(더 적은 요청 수)으로 이동
- Lambda 실행 시간 증가(200ms→1s): 비용 5배 → 분기점 왼쪽 이동
- Fargate Task 스펙 증가(0.5→1vCPU): 기본 비용 2배 → 분기점 오른쪽(더 많은 요청 수)으로 이동

**하이브리드 전략:**

1. **트래픽 기반 분류**
   - 상시 높은 트래픽 API (CRUD, 검색) → Fargate + Savings Plan(시간당 지출 약정으로 최대 72% 할인)
   - 간헐적/이벤트 기반 (파일 처리, 알림) → Lambda

2. **실행 특성 기반 분류**
   - 15분 이내 단발성 작업 → Lambda (Lambda 최대 타임아웃 = 900초)
   - 장시간/상시 프로세스 → Fargate
   - 저지연 필수 (P99 < 100ms 요구) → Fargate (Lambda 콜드 스타트 회피)
     - 콜드 스타트(Cold Start): Lambda 함수가 일정 시간 미호출 후 재호출될 때 실행 환경 초기화에 100ms~수 초 소요

3. **Fargate 추가 최적화**
   - Fargate Spot (70%, AWS 잉여 용량 사용으로 최대 70% 할인, 중단 가능) + 온디맨드 (30%)
   - ARM(Graviton) 기반 Fargate로 20% 추가 절감

4. **Lambda 추가 최적화**
   - Provisioned Concurrency(미리 실행 환경을 예약하여 콜드 스타트 제거)는 비용이 높으므로 정말 필요한 경우만 적용
   - 메모리 최적화: AWS Lambda Power Tuning 도구로 최적 메모리 사이즈 탐색

**모니터링:** 월간 각 워크로드의 실제 비용을 비교하여 손익분기점 변화에 따라 배치를 재조정한다. 트래픽 패턴이 변하면(성장으로 요청 수 증가) Lambda에서 Fargate로 이전이 필요할 수 있다.

</details>

---

### 문제 4
> 멀티 계정 환경(AWS Organizations)에서 중앙 집중 비용 거버넌스를 구축하는 아키텍처를 설계하시오. 태깅, 예산, 이상 탐지, 리포팅을 포함해야 한다.

<details><summary>답안 보기</summary>

**등장 배경**: 엔터프라이즈는 보안, 환경 분리, 팀 자율성 등을 위해 수십~수백 개의 AWS 계정을 운영한다. AWS Organizations는 이 계정들을 트리 구조(OU, Organizational Unit)로 관리하고 통합 빌링(Consolidated Billing)을 제공한다. 그러나 비용 거버넌스는 자동으로 구축되지 않으며, 태깅·예산·이상탐지·리포팅 체계를 별도로 설계해야 한다.

**아키텍처 설계:**

```
[Management Account]
  ├── 통합 빌링 (모든 계정 비용이 하나의 청구서로 통합)
  ├── Cost & Usage Report → S3 (시간별 상세 비용 데이터)
  ├── Cost Anomaly Detection (ML 기반 이상 비용 감지)
  └── Organization-level Budgets (전사 예산 설정)
         │
    ┌────┴──────────────────────┐
    │  Shared Services Account  │ ← 비용 분석 인프라 집중 배치
    │  ├── Athena (CUR SQL 분석) │
    │  ├── QuickSight (대시보드) │
    │  ├── Lambda (자동화)       │
    │  └── SNS (알림 허브)       │
    └───────────────────────────┘
         │
    ┌────┴────┬────────┬────────┐
   [BU-A]  [BU-B]  [BU-C]  [Dev/Test]
   계정들   계정들   계정들    계정들
```

**1. 태깅 거버넌스:**
- SCP(Service Control Policy)로 필수 태그 없는 리소스 생성 차단 — 전 계정에 적용
  - SCP 조건 예: ec2:RunInstances 호출 시 Team, Environment 태그가 없으면 Deny
- AWS Config Organization Rule로 미태깅 리소스 자동 감지 — Config Rule이 전 계정의 리소스를 스캔
- Tag Policy(Organizations의 태그 정책)로 허용 태그 키/값 표준화 — "environment" vs "Environment" 혼용 방지
- 주간 태깅 준수율 리포트 자동 발행 (Lambda → 이메일/Slack)

**2. 예산 관리 계층:**
- Organization-level Budget: 전사 월간 총 예산 — 120% 초과 시 경영진 알림
- Account-level Budget: 계정별 월간 예산 — 각 계정 오너에게 80%/100%/120% 단계별 알림
- 태그 기반 Budget: 팀/프로젝트별 세부 예산 — 실무 팀에게 세분화된 비용 통제
- 알림 체계: 50%→인식, 80%→주의, 100%→경고, 120%→긴급+자동 조치(IAM Deny 정책 적용)

**3. 이상 탐지:**
- Cost Anomaly Detection을 서비스별, 계정별, 태그별로 모니터 설정
- 이상 감지 시 SNS → Lambda → Slack 자동 알림 — 탐지부터 알림까지 자동화
- 근본 원인 분석(Root Cause Analysis): 어떤 계정, 어떤 서비스, 어떤 리소스가 비용 급증의 원인인지 자동 분석 제공
- 임계값 설정: 최소 $100 이상 이상 비용에만 알림 (소액 노이즈 필터링)

**4. 리포팅:**
- CUR → S3 → Athena: SQL 기반 비용 분석 (Parquet 포맷으로 저장하면 쿼리 비용 60~90% 절감)
- QuickSight 대시보드: 사업부별/팀별/서비스별 비용 시각화 — SPICE(인메모리 엔진)로 빠른 조회
- 월간 자동 리포트: Lambda → PDF 생성 → 이메일 발송 — 경영진/팀 리더 대상
- 리포트 포함 항목: RI/SP 커버리지, 유휴 리소스 비율, 단위 비용(Unit Economics) 추이, 전월 대비 증감

**5. 자동 최적화:**
- Trusted Advisor 권고 자동 수집 및 JIRA 티켓 생성 — 권고 → 실행 추적까지 자동화
- 미사용 EBS/EIP 자동 알림 (30일 미사용 시) — Config Rule + Lambda
- 개발 계정 Instance Scheduler 자동 적용 — 비업무 시간 자동 중지

</details>

---

### 문제 5
> Kubernetes(EKS) 환경에서 비용을 최적화하는 전략을 다각도로 서술하시오. 노드, Pod, 스토리지, 네트워크 관점을 모두 포함해야 한다.

<details><summary>답안 보기</summary>

**등장 배경**: Kubernetes(K8s, 컨테이너 오케스트레이션 플랫폼)는 자체적으로 비용 최적화를 수행하지 않는다. K8s는 "요청한 리소스를 안정적으로 배치"하는 것이 목표이므로, 비용 효율은 운영자가 별도로 관리해야 한다. EKS(Elastic Kubernetes Service) 환경에서 비용 낭비가 발생하는 주요 원인은 노드 과잉 프로비저닝, Pod 리소스 요청/제한의 부정확한 설정, 스토리지/네트워크 비용 간과이다.

**1. 노드 레벨 최적화:**
- **Karpenter 도입**: Cluster Autoscaler(클러스터 크기를 자동 조절하는 기존 도구) 대비 효율적인 노드 프로비저닝. Pending Pod의 실제 리소스 요청을 분석하여 최적 인스턴스 타입을 자동 선택 (Bin-packing, 빈 공간을 최소화하여 노드에 Pod를 밀집 배치하는 알고리즘)
- **스팟 인스턴스 활용**: 비중요 워크로드 노드 그룹을 Spot으로 구성 (60~90% 절감). 중단 시 Karpenter가 자동으로 대체 노드 프로비저닝
- **Graviton 노드**: ARM(RISC 아키텍처, 전력 효율이 높아 동일 성능에서 20% 저렴) 기반 노드로 비용 절감. 멀티 아키텍처 컨테이너 이미지 빌드 필요
- **Savings Plan**: 기본 노드 용량(항상 필요한 최소 노드 수)에 Compute SP 적용
- **노드 적정화**: 노드 크기를 Pod 패킹 효율이 높도록 선택. 작은 노드 다수보다 큰 노드 소수가 패킹 효율이 높을 수 있음

**2. Pod 레벨 최적화:**
- **리소스 요청/제한 적정화**: 
  - `requests`(Pod가 보장받는 최소 리소스)와 `limits`(Pod가 사용할 수 있는 최대 리소스)를 실제 사용량 기반으로 설정
  - VPA(Vertical Pod Autoscaler, Pod의 리소스 요청을 자동으로 조정하는 도구)로 적정 리소스 자동 권고
  - Goldilocks 도구로 네임스페이스별 리소스 권고 시각화
- **HPA(Horizontal Pod Autoscaler) 설정**: CPU/메모리/커스텀 메트릭 기반 자동 스케일링으로 유휴 Pod 최소화. 목표 CPU 사용률을 70%로 설정하면 과잉 Pod를 줄일 수 있음
- **비업무 시간 스케일**: CronJob으로 개발 네임스페이스 replica를 0으로 축소 — 야간/주말 비용 제거

**3. 스토리지 최적화:**
- EBS CSI Driver: gp3(범용 SSD, gp2 대비 동일 성능에서 20% 저렴) 스토리지 클래스를 기본으로 사용
- PV(Persistent Volume, 영구 저장소) 회수 정책: Pod 삭제 시 미사용 PV 자동 정리 (`reclaimPolicy: Delete`)
- 동적 프로비저닝(Dynamic Provisioning): PVC(Persistent Volume Claim) 생성 시 PV 자동 생성, 삭제 시 자동 제거
- EFS(Elastic File System) 비용 주의: 노드 간 공유가 필요한 경우에만 사용. EFS는 EBS보다 3~5배 비싸므로(EFS Standard $0.30/GB vs EBS gp3 $0.08/GB)

**4. 네트워크 최적화:**
- Pod Topology Spread: `topologySpreadConstraints`로 같은 AZ 내 통신 우선 (크로스 AZ 비용 $0.01/GB 절감)
- Service Mesh topology-aware routing 활성화 (Istio의 locality-aware load balancing)
- ALB Ingress Controller: 여러 서비스가 하나의 ALB를 공유하여 ALB 고정 비용($16/월) 분산
- CoreDNS 캐싱: 외부 DNS 조회 횟수 감소, DNS 관련 네트워크 비용 절감

**5. 비용 모니터링:**
- **Kubecost**: 네임스페이스/서비스/Pod별 비용 할당 및 시각화 — K8s 환경에 특화된 비용 관리 도구
- 유휴 리소스(Idle Cost, 요청됐지만 사용되지 않는 리소스 비용) 비율 추적 (목표: 15% 이하)
- 팀별 네임스페이스 비용 Showback/Chargeback — 네임스페이스를 팀에 매핑하여 비용 배분

이러한 전략을 종합 적용하면 EKS 비용을 40~60% 절감할 수 있다. 우선순위는 Karpenter/Spot(노드 비용) → VPA/HPA(Pod 효율) → 네트워크(크로스 AZ) → 스토리지 순서로 ROI가 높다.

</details>

---

## 참고문헌 (References)

- [FinOps Foundation Framework](https://www.finops.org/framework/)
- [AWS Well-Architected - Cost Optimization Pillar](https://docs.aws.amazon.com/wellarchitected/latest/cost-optimization-pillar/welcome.html)
- [AWS EKS Best Practices - Cost Optimization](https://aws.github.io/aws-eks-best-practices/cost_optimization/cost_opt_compute/)
- [Kubecost Documentation](https://docs.kubecost.com/)
- [Karpenter - Just-in-time Nodes for Kubernetes](https://karpenter.sh/docs/)
