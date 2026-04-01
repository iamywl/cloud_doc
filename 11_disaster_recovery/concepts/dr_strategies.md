# DR 전략 상세 비교

## 등장 배경

초기 클라우드 사용자들은 "클라우드이니까 알아서 복구되겠지"라고 생각했다. 그러나 2011년 4월 AWS us-east-1 EBS 장애(약 48시간), 2017년 2월 S3 us-east-1 장애(약 4시간), 2019년 8월 AWS us-east-1 냉각 시스템 장애 등 대형 클라우드 장애가 반복되면서, **클라우드 공급자의 가용성 보장(SLA)만으로는 비즈니스 연속성을 확보할 수 없다**는 사실이 명확해졌다.

이에 따라 AWS는 2014년 백서 "Disaster Recovery of Workloads on AWS"에서 4단계 DR 전략(Backup & Restore, Pilot Light, Warm Standby, Multi-Site Active-Active)을 체계적으로 정의했다. 각 전략은 비용과 복구 속도의 트레이드오프를 명확히 하여, 기업이 비즈니스 요구에 맞는 DR 수준을 선택할 수 있도록 설계되었다.

---

## 1. 전략 개요

### 왜 4단계로 나뉘는가?

DR 비용의 핵심 변수는 **"평소에 DR 사이트에 얼마나 많은 리소스를 유지하느냐"**다. 평소에 아무것도 켜두지 않으면 비용은 최소이지만 복구에 오래 걸린다. 평소에 모든 것을 동일 규모로 운영하면 즉시 전환 가능하지만 비용이 2배다. 이 스펙트럼을 4단계로 구분한 것이 DR 전략이다.

```
비용/복잡도 ↑                          가용성 ↑
                                         ┌──────────────┐
                                         │ Multi-Site   │
                                         │ Active-Active│
                                    ┌────┴──────────────┘
                                    │ Warm Standby │
                               ┌────┴──────────────┘
                               │ Pilot Light  │
                          ┌────┴──────────────┘
                          │ Backup & Restore│
                          └────────────────┘
```

---

## 2. Backup & Restore

### 왜 이 전략이 존재하는가?

모든 시스템이 실시간 복구를 필요로 하지는 않는다. 개발 환경이나 내부 도구처럼 24시간 중단이 허용되는 시스템에 Active-Active를 적용하면 불필요한 비용이 발생한다. Backup & Restore는 **최소 비용으로 데이터 보존**만 보장하는 전략이다.

### 동작 방식

```
[정상 운영]
  Primary Site ──백업──→ S3/Glacier (다른 리전)

[장애 발생 시]
  1. 새 인프라를 IaC(Terraform/CloudFormation)로 프로비저닝
     → IaC(Infrastructure as Code): 인프라 구성을 코드로 정의하여 자동 배포하는 방식.
       수동으로 EC2를 하나씩 만드는 대신 코드 한 줄로 전체 환경을 재현한다.
  2. S3에서 백업 데이터 복원
  3. DNS를 새 인프라로 전환
```

### 복구에 시간이 오래 걸리는 엔지니어링적 이유

1. EC2 인스턴스 시작: API 호출 후 1~3분 (AMI 로딩, 네트워크 할당)
2. OS 부팅 + 애플리케이션 초기화: 1~5분
3. S3에서 데이터 복원: 데이터 크기에 비례 (100GB 기준 약 15~30분, S3 처리량 약 5~10Gbps)
4. S3 Glacier에서 복원 시: 표준 검색 3~5시간, 대량 검색 5~12시간
5. DNS 전환: TTL 만큼 전파 대기 (보통 60~300초)

| 항목 | 내용 |
|------|------|
| RPO | 마지막 백업 시점 (수 시간~24시간) |
| RTO | 수 시간~수 일 (인프라 구축 + 복원 시간) |
| 월 비용 | 스토리지 비용만 (매우 낮음) |
| 적합 대상 | 개발 환경, 내부 도구, 비핵심 서비스 |

### 구현 핵심

- S3 버저닝(Versioning: 같은 파일의 이전 버전을 보존하는 기능) + Cross-Region Replication 필수
- IaC로 인프라 코드화 (복원 시간 단축 핵심)
- AWS Backup으로 백업 정책 중앙 관리

---

## 3. Pilot Light

### 왜 DB만 먼저 복제하는가?

장애 복구에서 가장 시간이 오래 걸리는 부분은 **데이터 복원**이다. 100GB DB를 S3에서 복원하면 15~30분이 걸리지만, 미리 복제본을 유지하면 이 시간을 0으로 줄일 수 있다. 반면 웹/앱 서버는 상태가 없는(Stateless) 경우가 대부분이어서 AMI나 컨테이너 이미지에서 2~5분이면 기동할 수 있다. 따라서 **비용 대비 효과가 가장 큰 DB 복제만 상시 유지**하는 것이 Pilot Light의 핵심이다.

### 동작 방식

```
[정상 운영]
  Primary Site                 DR Site
  ┌─────────┐                ┌──────────┐
  │ Web/App  │                │ (중지됨)  │
  │ DB (RW)  │──비동기 복제──→│ DB (RO)   │
  └─────────┘                └──────────┘

[장애 발생 시]
  1. DR Site의 DB를 Primary로 승격
     → 비동기 복제: 원본 DB에 쓰기가 완료된 후 별도 프로세스로 복제본에 전달하는 방식.
       원본 쓰기 성능에 영향 없지만, 복제 지연(Replication Lag) 만큼 데이터 차이 발생
  2. Web/App 서버 기동 (AMI 또는 컨테이너)
  3. DNS Failover 실행
```

| 항목 | 내용 |
|------|------|
| RPO | 수 초~수 분 (복제 지연) |
| RTO | 수십 분 (서버 기동 시간) |
| 월 비용 | DB 복제본 비용 + 최소 컴퓨팅 |
| 적합 대상 | 일반 웹 서비스, B2B 포탈 |

### 구현 핵심

- 핵심 데이터(DB)만 실시간 복제하여 비용 절감
- Auto Scaling Group에 Launch Template 사전 구성
- 정기적으로 서버 기동 훈련 실시

---

## 4. Warm Standby

### Pilot Light와의 핵심 차이: "이미 트래픽을 처리하고 있다"

Pilot Light에서는 장애 시 서버를 기동해야 하므로 AMI 로딩 + OS 부팅 + 앱 초기화에 수십 분이 소요된다. Warm Standby는 **축소 규모(10~30%)로 이미 전체 스택을 운영**하고 있어, 장애 시 스케일 아웃(Pod/인스턴스 수를 늘리는 것)만 하면 된다. Auto Scaling이 새 인스턴스를 추가하는 데 2~5분이면 충분하므로 RTO가 크게 단축된다.

### 동작 방식

```
[정상 운영]
  Primary Site (100%)          DR Site (10~30%)
  ┌─────────────┐            ┌─────────────┐
  │ Web x10     │            │ Web x2      │
  │ App x10     │            │ App x2      │
  │ DB Primary  │──복제──→   │ DB Replica  │
  └─────────────┘            └─────────────┘

[장애 발생 시]
  1. DR Site를 100% 규모로 스케일 아웃
  2. DB를 Primary로 승격
  3. DNS Failover (이미 최소 트래픽 처리 가능)
```

| 항목 | 내용 |
|------|------|
| RPO | 수 초 (비동기 복제 지연) |
| RTO | 수 분 (스케일 아웃 시간) |
| 월 비용 | Primary의 10~30% 수준 |
| 적합 대상 | 이커머스, SaaS, 고객 대면 서비스 |

### 구현 핵심

- DR Site에서 최소 트래픽을 처리하여 상시 검증
- Auto Scaling 정책으로 자동 스케일 아웃
- 읽기 전용 트래픽을 DR Site로 분산 가능 (비용 효율화)

---

## 5. Multi-Site Active-Active

### 왜 가장 비싸면서도 필요한가?

결제, 금융 거래, 의료 시스템처럼 **1분의 중단도 허용할 수 없는 서비스**는 장애 감지 + DNS 전환 + 스케일 아웃을 기다릴 여유가 없다. Active-Active는 두 사이트가 동시에 100% 트래픽을 처리하므로, 한쪽이 장애가 나면 나머지가 즉시 전체 트래픽을 흡수한다. DNS 전파를 기다릴 필요 없이 수 초 내 전환이 완료된다.

### 동작 방식

```
[정상 운영]
  ┌─────────────┐    동기/비동기    ┌─────────────┐
  │ Site A (50%) │◄─── 복제 ──────►│ Site B (50%) │
  │ Web/App/DB   │                 │ Web/App/DB   │
  └──────┬──────┘                 └──────┬──────┘
         └──────── Global LB ───────────┘
              (Route 53 / Global Accelerator)

[한 쪽 장애 시]
  → 나머지 Site가 100% 트래픽 흡수 (자동)
  → DNS TTL 내 전환 완료
```

| 항목 | 내용 |
|------|------|
| RPO | 0 (동기 복제 시) ~ 수 초 (비동기) |
| RTO | 거의 0 (DNS TTL 만큼) |
| 월 비용 | Primary 비용의 2배 이상 |
| 적합 대상 | 금융, 결제, 의료, 글로벌 서비스 |

### 구현 핵심

- **데이터 충돌 해결 전략 필수**:
  - **Last-Writer-Wins (LWW)**: 두 사이트에서 동시에 같은 데이터를 수정했을 때, 타임스탬프가 더 늦은 쓰기가 최종 값이 되는 방식. DynamoDB Global Tables가 이 방식을 사용한다. 구현이 단순하지만 먼저 쓴 데이터가 유실될 수 있다.
  - **CRDT (Conflict-free Replicated Data Type)**: 수학적으로 충돌이 발생하지 않도록 설계된 자료구조. 예를 들어 카운터를 CRDT로 구현하면 양쪽에서 동시에 +1 해도 최종 값이 +2로 정확하게 합산된다.
- **Global Accelerator로 Anycast 기반 라우팅**: Anycast는 동일한 IP 주소를 여러 서버에 할당하여, 클라이언트의 요청이 네트워크적으로 가장 가까운 서버로 자동 전달되는 라우팅 기법이다. DNS TTL 전파를 기다리지 않고도 수 초 내 트래픽 전환이 가능하다.
- DynamoDB Global Tables, Aurora Global Database 활용

---

## 6. 전략 종합 비교

| 전략 | RPO | RTO | 상대 비용 | 자동화 수준 | 운영 난이도 |
|------|-----|-----|----------|-----------|-----------|
| Backup & Restore | 시간 | 시간~일 | $ | 낮음 | 낮음 |
| Pilot Light | 분 | 십 분 | $$ | 중간 | 중간 |
| Warm Standby | 초~분 | 분 | $$$ | 높음 | 중-고 |
| Active-Active | ~0 | ~0 | $$$$ | 매우 높음 | 높음 |

---

## 7. 전략 선택 가이드

```
비즈니스 영향 분석 결과가?
  │
  ├── 중단 24시간 허용 → Backup & Restore
  ├── 중단 1시간 허용  → Pilot Light
  ├── 중단 15분 허용   → Warm Standby
  └── 중단 불가       → Active-Active
```

> 하나의 조직에서도 시스템별로 다른 전략을 혼합 적용하는 것이 비용 효율적이다. 예를 들어 결제 시스템은 Active-Active, 상품 카탈로그는 Warm Standby, 알림 서비스는 Backup & Restore를 적용할 수 있다.

---

## 8. 클라우드별 DR 서비스 매핑

| DR 기능 | AWS | GCP | Azure |
|---------|-----|-----|-------|
| 서버 복제 | Elastic Disaster Recovery (DRS) | Compute Engine Snapshots | Azure Site Recovery |
| DB 교차리전 복제 | Aurora Global Database | Cloud Spanner (Multi-Region) | Azure SQL Geo-Replication |
| 오브젝트 스토리지 복제 | S3 Cross-Region Replication | Cloud Storage Dual/Multi-Region | Azure Blob Geo-Redundant Storage |
| DNS Failover | Route 53 Failover Routing | Cloud DNS Routing Policy | Azure Traffic Manager |
| 장애 주입 테스트 | Fault Injection Simulator (FIS) | - | Azure Chaos Studio |

### 주의사항

- 교차리전 복제는 네트워크 전송 비용이 발생한다. 특히 대용량 DB의 동기 복제는 리전 간 레이턴시(서울-도쿄 약 30~50ms, AWS 2023년 측정 기준)에 의해 쓰기 성능이 저하될 수 있다. 이는 동기 복제가 "원격 리전에 쓰기가 완료되었다는 확인(ACK)을 받아야 커밋하는" 방식이기 때문이다.
- Active-Active 구성에서 Global Accelerator의 Anycast IP를 사용하면 DNS TTL에 의존하지 않고 수 초 내 트래픽 전환이 가능하다.

---

## 참고문헌

- [AWS Disaster Recovery Options in the Cloud (공식 백서)](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html)
- [Google Cloud DR Scenarios - Building Blocks](https://cloud.google.com/docs/tutorials/dr-scenarios-building-blocks)
- [Azure Site Recovery - 아키텍처 검토](https://learn.microsoft.com/ko-kr/azure/site-recovery/azure-to-azure-architecture)
- [AWS Elastic Disaster Recovery 사용 가이드](https://docs.aws.amazon.com/drs/latest/userguide/what-is-drs.html)
- [Netflix Chaos Engineering 사례 - 멀티리전 장애 대응](https://netflixtechblog.com/tips-for-high-availability-be0472f2599c)
- [AWS us-east-1 EBS 장애 보고서 (2011)](https://aws.amazon.com/message/65648/)
