# 멀티리전 DR 아키텍처 설계 예제

## 등장 배경

단일 리전에 모든 인프라를 배치하면, 해당 리전의 물리적 장애(자연재해, 전력 장애, 네트워크 장비 고장)에 속수무책이 된다. 2017년 2월 AWS S3 us-east-1 장애 시 해당 리전에만 인프라를 둔 서비스들이 약 4시간 동안 완전히 중단되었고, 2021년 12월 AWS us-east-1 장애에서는 넷플릭스, 디즈니+ 등이 약 5시간 영향을 받았다.

멀티리전 DR은 **지리적으로 분리된 두 개 이상의 리전에 인프라를 배치하여, 한 리전이 완전히 장애가 나더라도 다른 리전에서 서비스를 계속 제공**하는 아키텍처다. 이 예제에서는 이커머스 플랫폼을 대상으로 Warm Standby 전략의 구체적인 설계와 비용을 다룬다.

---

## 시나리오

이커머스 플랫폼(일 주문량 50만 건)의 멀티리전 DR을 설계한다.
- 요구사항: RPO < 1분, RTO < 15분
- RPO(Recovery Point Objective): 허용 가능한 최대 데이터 손실 시간
- RTO(Recovery Time Objective): 장애 발생부터 서비스 복구까지의 목표 시간
- 전략: Warm Standby (DR 사이트를 축소 규모로 상시 운영)

---

## 1. 전체 아키텍처

### 왜 이 구성인가?

서울을 Primary로, 도쿄를 DR로 선택한 이유: 물리적 거리 약 1,150km(전자금융감독규정 100km 이격 요건 충족), 리전 간 네트워크 지연 약 30~50ms(AWS 2023년 측정 기준)로 비동기 복제에 적합, 양쪽 모두 한국어 서비스 운영에 필요한 AWS 서비스가 모두 지원된다.

```
                    ┌──────────────────────────────────┐
                    │         Route 53                  │
                    │   Failover Routing + Health Check │
                    └──────────┬───────────────────────┘
                               │
              ┌────────────────┴────────────────┐
              │                                 │
     ┌────────▼────────┐             ┌─────────▼────────┐
     │  서울 리전 (Primary) │          │ 도쿄 리전 (DR)      │
     │                    │          │  (축소 운영: 30%)   │
     ├────────────────────┤          ├────────────────────┤
     │ CloudFront (배포)   │          │ CloudFront (대기)   │
     │ ALB                │          │ ALB                │
     │ EKS (Pod x20)     │          │ EKS (Pod x6)      │
     │ Aurora Primary     │──복제──→ │ Aurora Replica     │
     │ ElastiCache Primary│──복제──→ │ ElastiCache Replica│
     │ S3 원본            │──CRR──→ │ S3 복제본           │
     └────────────────────┘          └────────────────────┘
```

---

## 2. 구성 요소별 DR 설정

### 컴퓨팅 (EKS)

DR 사이트의 Pod 수를 30%(6개)로 설정한 이유: 평소에 읽기 전용 트래픽(상품 조회 등)의 일부를 처리하여 DR 사이트가 정상 동작하는지 상시 검증하면서도, 비용을 최소화한다. HPA(Horizontal Pod Autoscaler, Pod 수를 트래픽에 따라 자동 조절하는 Kubernetes 기능)의 max를 50으로 설정하여, 장애 시 자동으로 필요한 수까지 확장한다.

```
서울 (Primary):
  ├── Node Group: m5.xlarge x 5 (On-Demand)
  ├── Pods: 20개 (HPA min=20, max=50)
  └── Cluster Autoscaler 활성화

도쿄 (DR - Warm Standby):
  ├── Node Group: m5.xlarge x 2 (On-Demand)
  ├── Pods: 6개 (HPA min=6, max=50)
  └── 장애 시 Auto Scaling으로 즉시 확장
```

### 데이터베이스 (Aurora Global Database)

Aurora Global Database는 **스토리지 레벨 복제**를 사용한다. 일반적인 DB 복제(논리 복제)는 SQL 문을 재생하지만, Aurora는 물리적 블록 단위로 복제하여 복제 지연을 1초 미만으로 유지한다(AWS 공식 문서 기준, 일반적으로 100ms 미만).

```
서울 (Primary Cluster):
  ├── Writer: db.r6g.2xlarge x 1
  ├── Reader: db.r6g.2xlarge x 2
  └── 자동 백업: 35일 보관

도쿄 (Secondary Cluster):
  ├── Reader: db.r6g.2xlarge x 1
  ├── 복제 지연: < 1초 (스토리지 레벨 복제)
  └── 장애 시 Writer로 승격 (< 1분)
```

### 캐시 (ElastiCache Global Datastore)

ElastiCache Global Datastore는 Redis 클러스터를 교차리전으로 복제한다. 캐시 데이터는 유실되어도 DB에서 재구축할 수 있지만, 장애 시 캐시가 비어있으면 DB에 갑작스러운 부하(Cache Stampede)가 발생한다. DR 사이트에 캐시 복제본을 유지하면 이 문제를 방지할 수 있다.

```
서울: Redis Cluster (Primary) - 3 Shards
    │
    └──비동기 복제──→ 도쿄: Redis Cluster (Replica) - 3 Shards
```

---

## 3. 자동 Failover 플로우

### 각 단계에서 소요되는 시간과 이유

```
[1] Route 53 Health Check 실패 감지 (30초)
     │  → 10초 간격 x 3회 연속 실패 = 30초 후 Unhealthy 판정
     ▼
[2] Route 53 DNS를 도쿄 ALB로 전환 (즉시)
     │  → DNS 레코드 변경은 즉시, 클라이언트 DNS 캐시 만료 대기 (TTL 60초)
     ▼
[3] 도쿄 EKS HPA가 트래픽 감지 → Pod 스케일 아웃 (2~3분)
     │  → HPA가 CPU/요청 수 증가 감지 → 새 Pod 스케줄링 → 컨테이너 시작
     ▼
[4] Aurora Secondary를 Primary로 승격 (< 1분)
     │  → Managed Failover: 복제 지연 0까지 대기 후 Writer 역할 전환
     ▼
[5] ElastiCache Replica를 Primary로 승격 (< 1분)
     │  → Global Datastore Failover API 실행
     ▼
[6] CloudWatch Alarm → SNS → Slack/PagerDuty 알림
     │  → 운영팀이 상황 인지 및 모니터링 시작
     ▼
[7] 서비스 정상화 확인 (자동 E2E 테스트 실행)
     → 주문 생성 → 결제 → 완료 흐름을 자동으로 검증
```

**총 예상 RTO: 5~10분** (목표 15분 이내 달성)

---

## 4. 비용 분석

| 구성 요소 | 서울 (월) | 도쿄 (월) | DR 추가 비용 비율 |
|----------|----------|----------|----------------|
| EKS 노드 | $2,000 | $600 | 30% |
| Aurora | $3,000 | $1,000 | 33% |
| ElastiCache | $1,500 | $500 | 33% |
| S3 (CRR) | $500 | $500 | 100% |
| 네트워크 전송 | - | $300 | - |
| **합계** | **$7,000** | **$2,900** | **~41%** |

> Warm Standby DR 비용은 Primary의 약 40% 수준으로, Active-Active(100%) 대비 비용 효율적이다. 이 비용 수치는 m5.xlarge 기준 서울/도쿄 리전 On-Demand 요금과 Aurora r6g.2xlarge 요금을 기반으로 한 추정치이며, 실제 비용은 Reserved Instance 할인, 데이터 전송량 등에 따라 달라진다.

---

## 5. 모니터링 및 알림

### 왜 복제 지연 모니터링이 핵심인가?

복제 지연이 증가하면 RPO가 늘어난다. 복제 지연이 30초를 넘으면 "RPO < 1분" 목표를 달성하지 못할 위험이 있으므로, 지연이 5초를 넘는 시점부터 경고를 발생시켜 사전에 대응한다.

```
[CloudWatch Dashboard]
  ├── 복제 지연 (Aurora Replication Lag) < 1초
  ├── Cross-Region 헬스체크 상태
  ├── DR Site Pod 상태 (Ready/NotReady)
  ├── S3 CRR 복제 지연 메트릭
  └── Failover 이벤트 이력

[알림 규칙]
  ├── 복제 지연 > 5초 → Warning
  ├── 복제 지연 > 30초 → Critical
  ├── DR Site Pod 비정상 → Critical
  └── Failover 발생 → SEV1 알림
```

---

## 6. Failback 계획

### Failback을 Failover보다 신중하게 수행해야 하는 이유

Failover는 "비상 상황이므로 빠르게 전환"이지만, Failback은 "이미 서비스가 정상 운영 중이므로 안전하게 복귀"가 목표다. 성급한 Failback은 서비스를 다시 중단시킬 수 있다.

```
1. 서울 리전 인프라 정상 복구 확인
   → 최소 30분 안정성 관찰, 재발 가능성 배제
2. 도쿄 Aurora → 서울 Aurora 역복제 설정
   → Global Cluster에 서울을 Secondary로 다시 추가
3. 데이터 정합성 검증 (행 수, 체크섬)
   → SELECT COUNT(*), MD5 체크섬 양쪽 비교
4. 서울 리전으로 트래픽 점진 전환 (10% → 50% → 100%)
   → Route 53 Weighted Routing으로 단계적 전환
   → 각 단계에서 에러율, 응답시간 확인 후 다음 단계
5. 도쿄 리전을 Warm Standby로 축소
   → Pod 수 복원 (6개), 복제 방향 원래대로
6. 포스트모템 수행 및 개선사항 반영
   → 장애 원인, 타임라인, 개선 Action Item 문서화
```

---

## 7. 주의사항

- Aurora Global Database의 **스토리지 레벨 복제**는 리전 간 물리적 복제이므로 Secondary에서는 DDL(Data Definition Language: CREATE TABLE, ALTER TABLE 등 스키마 변경 명령) 실행이 불가하다. 스키마 변경은 반드시 Primary에서 수행한다.
- ElastiCache Global Datastore의 Failover 후에는 애플리케이션의 **엔드포인트 변경**이 필요할 수 있다. Global Datastore의 리더 엔드포인트 자동 전환 여부를 사전에 확인한다.
- S3 CRR은 **삭제 마커(Delete Marker)** 복제가 기본 비활성화이다. 삭제 마커란 S3 버저닝 환경에서 객체를 삭제할 때 실제 데이터를 지우지 않고 "삭제됨" 표시를 추가하는 것이다. DR 목적이라면 삭제 마커 복제를 활성화해야 원본과 복제본의 데이터 일관성이 보장된다.
- DNS TTL은 60초 이하로 설정한다. TTL(Time To Live)은 클라이언트가 DNS 응답을 캐싱하는 시간이다. TTL이 300초(5분)이면 Failover 후에도 최대 5분간 클라이언트가 기존 IP로 요청을 보낸다.

---

## 참고문헌

- [AWS Multi-Region DR 아키텍처 백서](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html)
- [Aurora Global Database 사용 설명서](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-global-database.html)
- [ElastiCache Global Datastore 설정](https://docs.aws.amazon.com/AmazonElastiCache/latest/red-ug/Redis-Global-Datastore.html)
- [Google Cloud Multi-Region DR 시나리오](https://cloud.google.com/docs/tutorials/dr-scenarios-for-applications)
