# 클라우드 비용 최적화 - 중급 문제

## 난이도: `중급`

---

### 문제 1
> 인스턴스 적정화(Rightsizing)를 수행하는 절차와 판단 기준을 설명하고, AWS Compute Optimizer의 역할을 서술하시오.

<details><summary>답안 보기</summary>

**등장 배경**: 온프레미스 시절의 "피크 대비 과잉 프로비저닝(Over-provisioning, 실제 필요보다 훨씬 큰 리소스를 할당하는 것)" 습관이 클라우드에 그대로 이어지면서, EC2 인스턴스의 약 35~45%가 실제 필요량 대비 과잉 상태이다(AWS Compute Optimizer 데이터 기준). 적정화는 이 낭비를 실제 사용량 데이터 기반으로 제거하는 프로세스이다.

**적정화 절차:**
1. CloudWatch 또는 Compute Optimizer로 최소 14일간(권장 30일) 메트릭을 수집한다
2. CPU/메모리/네트워크/디스크 사용률을 분석한다 — 평균뿐 아니라 P95/P99 피크도 확인
3. 과잉 프로비저닝(CPU < 20%, 메모리 < 30%)된 인스턴스를 식별한다
4. 한 단계 작은 인스턴스 타입으로 변경을 테스트한다 (예: m5.xlarge → m5.large)
5. 성능 영향 확인 후 프로덕션에 적용한다

**판단 기준과 근거:**
- CPU 평균 사용률 40~70%가 적정 범위
- **20% 미만이 "과잉"인 이유**: Auto Scaling이 새 인스턴스를 시작하는 데 1~3분이 필요한데, 80%의 유휴 용량은 이 대기 시간 동안의 스파이크 대비로도 과도하다. 한 단계 축소해도 여전히 충분한 헤드룸(Headroom, 급격한 부하 증가에 대비한 여유 용량)이 확보된다
- **80% 이상이 "부족"인 이유**: 20% 미만의 여유분은 스파이크 시 CPU 스로틀링(Throttling, CPU가 100%에 도달하여 처리 속도가 저하되는 현상) 위험
- 피크 사용률(P95/P99)도 함께 고려하여 성능 저하를 방지

**Compute Optimizer:**
- CloudWatch 메트릭(CPU, 메모리, 네트워크, 디스크 I/O)을 ML(Machine Learning) 모델로 분석하여 최적 인스턴스 타입을 권고한다
- 단순 평균이 아닌 사용량의 분포(Distribution)와 시간대별 패턴을 학습
- EC2, EBS, Lambda, ECS Fargate를 지원한다
- Over-provisioned/Under-provisioned/Optimized로 등급을 분류한다
- 권고 적용 시 예상 비용 절감액과 성능 영향을 시뮬레이션한다

적정화는 일회성이 아니라 월 1회 이상 정기적으로 수행하는 지속적 프로세스로 운영해야 한다. 또한 **RI/SP 구매 전에 반드시 적정화를 선행**해야 한다 — 과잉 인스턴스에 약정하면 비용을 고정화하는 역효과가 발생한다.

</details>

---

### 문제 2
> Savings Plan과 Reserved Instance의 차이점을 비교하고, 어떤 상황에서 각각을 선택해야 하는지 설명하시오.

<details><summary>답안 보기</summary>

**등장 배경**: AWS는 2015년부터 Reserved Instance(RI)로 약정 할인을 제공했지만, RI는 특정 인스턴스 구성에 고정되어 유연성이 부족했다. 인스턴스 타입을 변경하면 RI 할인이 적용되지 않는 문제가 있었다. 이를 해결하기 위해 2019년에 Savings Plan(SP)이 도입되었다.

**Reserved Instance (RI) — 용량 예약 기반:**
- 특정 인스턴스 속성(패밀리, 리전, OS, 테넌시)에 대한 **용량 예약(Capacity Reservation)**을 연결하는 방식
- AWS 내부적으로 해당 속성의 물리 서버 슬롯을 미리 확보하므로, 정확히 일치하는 인스턴스에만 할인 적용
- Standard RI는 구성 변경 불가, Convertible RI는 동등 이상 가치의 다른 구성으로 교환 가능
- 최대 72% 할인(3년 전액 선결제 기준, AWS EC2 Pricing), 1년 또는 3년 약정
- AWS Marketplace에서 잔여 기간 재판매 가능

**Savings Plan (SP) — 금액 약정 기반:**
- 시간당 사용량($/hr)을 약정하는 방식. 인스턴스 구성이 아닌 **지출 금액**을 약정
- 약정 금액 이하의 사용에 대해 SP 할인 요금 적용, 초과분은 온디맨드 요금
- **Compute SP**: 패밀리/리전/OS/테넌시 자유롭게 변경 가능. EC2, Fargate, Lambda에도 적용
- **EC2 SP**: 특정 리전+패밀리 내에서 사이즈/OS 변경 가능. Compute SP보다 약간 높은 할인율
- 최대 72% 할인, Marketplace 재판매 불가

**선택 기준:**
- 워크로드가 안정적이고 인스턴스 타입 변경이 없으면: **Standard RI** (최대 할인 + 용량 보장 + 재판매 가능)
- Graviton(ARM) 전환, 인스턴스 변경 가능성이 있으면: **Compute SP** (유연성 최대)
- Lambda/Fargate도 약정하고 싶으면: **Compute SP** (EC2 외 서비스도 적용)
- EC2만 사용하고 패밀리는 고정이면: **EC2 SP** (유연성과 할인율의 균형)

실무에서는 Compute Savings Plan을 우선 적용하여 유연성을 확보한 뒤, 확실히 변경 없는 워크로드에 한해 Standard RI를 추가하는 전략이 일반적이다.

</details>

---

### 문제 3
> 개발/테스트 환경의 비용을 절감하기 위한 전략을 5가지 이상 제시하고 각각의 절감 효과를 설명하시오.

<details><summary>답안 보기</summary>

**등장 배경**: 개발/테스트 환경은 실제 사용 시간이 전체 시간의 약 30~40%에 불과하지만, 프로덕션과 동일한 설정으로 24/7 운영되는 경우가 많다. 이는 온프레미스 시절 "서버를 끄면 다시 켜기 어렵다"는 관행이 클라우드에서도 지속되기 때문이다.

**1. 스케줄 기반 자동 중지 (절감 65~70%)**
- Instance Scheduler(Lambda + DynamoDB + CloudWatch Events 기반 솔루션)로 평일 09~19시만 가동
- 야간/주말 자동 중지로 비가동 시간 비용 제거
- 태그(Schedule = office-hours)로 대상 인스턴스를 지정

**2. 스팟 인스턴스 활용 (절감 60~90%)**
- 개발 서버에 스팟 인스턴스(AWS 잉여 용량, 최대 90% 할인, 2분 전 중단 통보) 적용
- 중단 시 자동 재시작 설정 (ASG의 스팟 중단 핸들링)
- 개발 환경은 중단되어도 업무 영향이 적으므로 적합

**3. RDS Multi-AZ 해제 (절감 50%)**
- Multi-AZ(다중 가용 영역 배치)는 스탠바이 인스턴스를 별도 AZ에 유지하여 비용 2배
- 개발/테스트 DB는 Single-AZ로 충분 (고가용성 불필요)
- 프로비저닝 IOPS(사전 할당 I/O 성능) 대신 gp3(범용 SSD, 기본 3,000 IOPS) 사용으로 추가 절감

**4. 소규모 인스턴스 사용 (절감 30~50%)**
- 프로덕션 대비 작은 인스턴스 타입 선택 (m5.xlarge → m5.large)
- Burstable 인스턴스(t3/t4g, 평시 저CPU + 필요 시 burst하는 타입) 활용
  - t3.medium의 기준 CPU 사용률은 20%, 초과 시 CPU 크레딧 소비
  - 개발 서버는 대부분 유휴 상태이므로 Burstable이 적합

**5. 공유 환경 구축 (절감 40~60%)**
- 개발자별 전용 환경 대신 공유 개발 서버 운영
- Kubernetes 네임스페이스 기반 환경 공유 (팀별 네임스페이스 할당)

**6. 임시 리소스 자동 삭제 (절감 가변)**
- ExpirationDate 태그 기반 자동 삭제 Lambda 구현 (EventBridge + Lambda)
- TTL(Time-To-Live) 정책으로 테스트 리소스 자동 정리
- 리소스 생성 시 만료일 태그를 필수로 부여하여 "좀비 리소스"(사용하지 않지만 삭제되지 않은 리소스) 방지

이러한 전략을 조합하면 개발/테스트 환경 비용을 프로덕션 대비 80~90% 절감할 수 있다.

</details>

---

### 문제 4
> S3 라이프사이클 정책을 설계할 때 고려해야 할 사항과 비용 함정(cost trap)을 설명하시오.

<details><summary>답안 보기</summary>

**등장 배경**: S3 라이프사이클 정책(Lifecycle Policy)은 객체의 생성 시점부터 경과일 수에 따라 자동으로 스토리지 클래스를 전환하거나 삭제하는 규칙이다. **접근 빈도가 낮아진 데이터를 저렴한 클래스로 이동하면 저장 비용을 크게 절감**할 수 있다. 그러나 각 클래스에는 최소 보관 기간, 검색 비용, 전환 요청 비용 등이 존재하여 잘못 설계하면 오히려 비용이 증가하는 함정이 있다.

**설계 고려사항:**
1. 데이터 접근 패턴을 최소 3개월 이상 분석한다 (S3 Storage Lens 활용)
2. 각 스토리지 클래스의 최소 보관 기간을 확인한다 (IA: 30일, Glacier: 90일, Deep Archive: 180일)
3. 검색 비용(Retrieval Cost)과 저장 비용(Storage Cost)의 트레이드오프를 계산한다
   - IA에서 자주 검색하면 저장 비용 절감분보다 검색 비용이 더 클 수 있음
4. 규정 준수 요건(데이터 보관 기간)을 반영한다

**비용 함정:**
- **최소 보관 기간 과금**: Standard-IA로 이동 후 30일 이내 삭제해도 30일분 과금. 이유: IA 클래스는 장기 저장을 전제로 저렴한 가격을 제공하므로, 최소 보관 기간에 대한 약정이 포함됨
- **소용량 객체 오버헤드**: IA 클래스는 128KB 미만 객체도 128KB로 과금. 이유: 각 객체에 메타데이터/인덱스 오버헤드가 존재하여 최소 과금 단위가 설정됨
- **검색 비용 간과**: IA/Glacier에서 자주 검색하면 Standard보다 총 비용이 비쌀 수 있음. 예: 월 10회 검색하는 1TB 데이터의 경우, IA 저장비 $12.50 + 검색비 $100 = $112.50 > Standard $23
- **전환 요청 비용**: 대량 객체 전환 시 요청 비용($0.01/1000건)이 무시 못 할 수준. 1억 개 객체 전환 시 $1,000
- **Glacier 복원 비용**: Expedited(긴급 복원)은 건당 $0.03 + $10/GB, 대량 복원 시 큰 비용. Bulk 복원($0.0025/GB, 5~12시간)을 기본으로 사용 권장

**권장 사항:**
- 소용량 파일(< 128KB)이 많으면 IA 대신 Intelligent-Tiering(자동 계층 이동 서비스) 사용
- Glacier 전환 전 실제 검색 빈도를 반드시 확인 (S3 Storage Lens의 접근 패턴 분석)
- 불완전 멀티파트 업로드 자동 삭제 규칙 추가 (AbortIncompleteMultipartUpload — 업로드 실패 시 부분 파트가 S3에 잔존하여 과금됨)

</details>

---

### 문제 5
> NAT Gateway 비용이 예상보다 높을 때 원인을 분석하고 절감하는 방법을 설명하시오.

<details><summary>답안 보기</summary>

**등장 배경**: NAT Gateway(Network Address Translation Gateway)는 프라이빗 서브넷(Private Subnet, 인터넷에 직접 노출되지 않는 네트워크 영역)의 인스턴스가 외부 인터넷과 통신할 때 사용하는 AWS 관리형 네트워크 장비이다.

**WHY 비용이 존재하는가**: NAT Gateway는 AWS가 고가용성(Multi-AZ)으로 운영하는 물리 네트워크 장비이다. 대역폭과 처리 용량을 예약하여 99.9% 가용성을 보장하므로, 트래픽이 없어도 장비 유지비($0.045/hr)가 부과되고, 처리한 트래픽량에 비례하여 데이터 처리 비용($0.045/GB)도 부과된다.

**NAT Gateway 비용 구조:**
- 시간당 요금: $0.045/hr (월 ~$32 고정, AZ당 1개 기준)
- 데이터 처리 요금: $0.045/GB (트래픽 비례 — 대부분의 비용이 여기서 발생)

**비용이 높은 주요 원인:**
1. S3/DynamoDB 등 AWS 서비스 접근이 NAT를 경유 — VPC Endpoint 없이 AWS 서비스에 접근하면 인터넷 경유 경로(프라이빗 서브넷 → NAT → IGW → AWS 서비스)를 타게 됨
2. CloudWatch Logs 전송, ECR 이미지 풀(컨테이너 이미지 다운로드) 등 대량 트래픽
3. 외부 API 호출이 많은 서비스
4. AZ당 NAT Gateway 중복 배치 시 고정 비용 증가 (2개 AZ = $64/월 고정)

**절감 방법:**
1. **VPC Endpoint 도입**: 
   - S3, DynamoDB용 Gateway Endpoint — **무료**, NAT 경유 제거
   - CloudWatch, ECR, STS 등용 Interface Endpoint — $7.2/월(ENI 비용) + $0.01/GB 트래픽 비용, NAT보다 저렴
2. **VPC Flow Logs 분석**: 어떤 트래픽이 NAT를 경유하는지 목적지(Destination) IP 분석
3. **아키텍처 변경**: 퍼블릭 서브넷에 배치 가능한 서비스(ALB 등)는 이동
4. **데이터 압축**: 외부 전송 데이터 gzip 압축 (트래픽량 60~80% 감소)
5. **캐싱**: 외부 API 응답 캐싱으로 호출 횟수 자체 감소

Interface Endpoint의 월 비용($7.2)이 NAT Gateway 데이터 처리 비용($0.045/GB x 트래픽)보다 저렴한 경우가 대부분이므로, 트래픽이 큰 AWS 서비스부터 Endpoint를 도입한다. 160GB/월 이상 특정 서비스 트래픽이 NAT를 경유하면 Interface Endpoint가 유리하다($7.2 vs $7.2).

</details>

---

### 문제 6
> FinOps에서 Showback과 Chargeback의 차이를 설명하고, 조직에 도입할 때의 단계적 접근 방법을 서술하시오.

<details><summary>답안 보기</summary>

**등장 배경**: 클라우드가 CapEx(자본 지출)에서 OpEx(운영 비용)로 비용 모델을 전환하면서, 비용 책임 소재가 불명확해졌다. 온프레미스에서는 인프라팀이 서버를 구매하여 비용을 관리했지만, 클라우드에서는 모든 팀이 리소스를 생성하므로 "누가 얼마를 사용했는지"를 가시화하고 책임을 부여하는 체계가 필요해졌다.

**Showback(쇼백)**은 각 팀의 클라우드 비용을 보여주되 실제로 청구하지 않는 방식이다. "당신 팀이 이번 달 $5,000 사용했습니다"라고 리포팅하여 비용 인식을 높인다. 비용을 이해하는 기간이 필요하므로 FinOps(Financial Operations, 클라우드 비용 관리 프레임워크) 초기 단계에 적합하다.

**Chargeback(차지백)**은 각 팀/사업부 예산에서 실제 클라우드 비용을 차감하는 방식이다. 팀이 직접 비용 책임을 지므로 절감 인센티브가 강력하다. 태깅률(리소스에 비용 추적 태그가 부여된 비율)이 90% 이상일 때 공정한 배분이 가능하므로 FinOps 성숙 단계에 적합하다.

**단계적 도입 방법:**

**1단계 (1~3개월): 태깅 기반 마련**
- 필수 태그 정책 수립 및 적용 (Environment, Team, Project, Owner, CostCenter)
- SCP(Service Control Policy)로 미태깅 리소스 생성 차단
- 태깅률 70% 이상 달성 목표
- 기존 리소스는 Tag Editor로 일괄 태깅

**2단계 (4~6개월): Showback 시작**
- 월간 팀별 비용 리포트 발행 (Cost Explorer + QuickSight 대시보드)
- 비용 대시보드를 각 팀에 제공
- 팀 리더 대상 비용 교육 — "이 리소스는 시간당 얼마" 인식 형성
- 태깅률 90% 이상 달성 목표

**3단계 (7~12개월): Chargeback 전환**
- 직접 비용은 태그 기반 팀별 할당
- 공유 비용(NAT Gateway, ALB, WAF, 모니터링 등)은 사용 비율 또는 균등 배분 — 방식을 사전에 합의
- RI/SP 절감 혜택도 팀별 배분 (약정 대상 리소스의 소유 팀 기준)
- 분기별 비용 리뷰 미팅 정례화 (엔지니어링 + 재무 참석)

**Showback 없이 바로 Chargeback을 도입하면 팀 반발이 큰 이유**: 비용 인식이 없는 상태에서 갑자기 비용을 청구하면 팀은 "왜 이렇게 많이 나왔는지" 이해하지 못하고, FinOps 자체에 대한 거부감이 형성된다. Showback 기간에 비용 인식을 충분히 형성한 뒤 Chargeback으로 전환해야 자발적 최적화가 이루어진다.

</details>

---

## 참고문헌 (References)

- [AWS Compute Optimizer 사용 설명서](https://docs.aws.amazon.com/compute-optimizer/latest/ug/what-is-compute-optimizer.html)
- [AWS Savings Plans 사용 설명서](https://docs.aws.amazon.com/savingsplans/latest/userguide/what-is-savings-plans.html)
- [AWS VPC Endpoints](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints.html)
- [FinOps Foundation - What is FinOps](https://www.finops.org/introduction/what-is-finops/)
- [AWS Well-Architected - Cost Optimization Pillar](https://docs.aws.amazon.com/wellarchitected/latest/cost-optimization-pillar/welcome.html)
