# DR 훈련(Drill) 계획 및 실행 예제

## 등장 배경

DR 계획을 수립하고 인프라를 구축해도, **실제로 작동하는지는 테스트하기 전까지 알 수 없다**. 이것은 이론이 아닌 반복된 현실이다:

- **2017년 GitLab**: 5가지 백업 방법 중 1가지만 부분적으로 작동. 약 6시간의 데이터 손실.
- **2017년 British Airways**: IT 시스템 장애 시 DR 절차가 실패하여 약 75,000명의 승객이 영향, 약 1.5억 파운드 비용 발생.
- **2019년 TSB Bank(영국)**: 시스템 마이그레이션 중 DR 테스트 부족으로 약 2주간 온라인 뱅킹 중단, 약 3.3억 파운드 손실(영국 FCA 보고서).

이러한 사례들은 **"테스트하지 않은 DR 계획은 계획이 아니라 희망사항"**이라는 업계의 격언을 뒷받침한다. DR 훈련(Drill)은 실제 장애 상황을 모의 실행하여 절차의 유효성을 검증하고, 발견된 약점을 사전에 보완하는 과정이다.

---

## 시나리오

SaaS 서비스 운영팀이 분기별 DR 훈련을 계획하고 실행한다.

---

## 1. DR 훈련 유형

### 왜 여러 유형이 필요한가?

처음부터 프로덕션에서 Full-Scale 훈련을 실행하면 **훈련 자체가 실제 장애가 될 수 있다**. 런북(Runbook: 장애 대응 절차를 단계별로 기술한 문서)에 오류가 있거나, 권한 설정이 누락되어 있거나, 자동화 스크립트가 예상대로 동작하지 않을 수 있다. 단계별로 성숙도를 높여야 안전하다.

| 유형 | 설명 | 소요시간 | 위험도 |
|------|------|---------|--------|
| **Tabletop** | 회의실에서 시나리오 토론만 수행. "만약 서울 리전이 장애나면?" → "Route 53이 전환되고..." 식으로 절차를 구두로 검토 | 2~4시간 | 없음 |
| **Walkthrough** | 실제 AWS 콘솔/CLI에서 각 단계를 확인하되 실행은 안 함. "이 명령어의 권한이 있는가?", "이 엔드포인트가 유효한가?" 확인 | 4~8시간 | 낮음 |
| **Simulation** | 스테이징 환경에서 실제 Failover 실행. 프로덕션 영향 없이 절차의 기술적 유효성 검증 | 1~2일 | 중간 |
| **Full-Scale** | 프로덕션에서 실제 Failover 실행. 가장 현실적인 검증이지만 서비스 영향 가능성 있음 | 1일 | 높음 |

---

## 2. 훈련 계획서 (Full-Scale)

### 왜 새벽 시간대에 실행하는가?

Full-Scale 훈련은 실제 서비스에 영향을 줄 수 있으므로, 트래픽이 가장 낮은 시간대를 선택한다. 한국 서비스 기준 새벽 2~5시가 일반적으로 트래픽이 최저인 시간대다.

```
┌─────────────────────────────────────────────────┐
│              DR 훈련 계획서 v2.1                  │
├─────────────────────────────────────────────────┤
│ 훈련명: 2026년 Q2 멀티리전 DR 훈련               │
│ 일시: 2026-04-15 (수) 02:00~06:00 KST          │
│ 유형: Full-Scale (프로덕션)                      │
│ 시나리오: 서울 리전 전체 장애                      │
│ 목표 RTO: 15분 / 목표 RPO: 1분                   │
├─────────────────────────────────────────────────┤
│ 참가자:                                         │
│  - 훈련 총괄: SRE 팀 리드                        │
│  - 인프라: 클라우드 엔지니어 2명                   │
│  - 개발: 백엔드 리드 1명                          │
│  - 관찰자: CTO, 보안팀                           │
├─────────────────────────────────────────────────┤
│ 사전 준비:                                       │
│  - [ ] DR 런북(Runbook) 최신화                   │
│  - [ ] 롤백 절차 확인                             │
│  - [ ] 고객 사전 공지 (점검 안내)                  │
│  - [ ] 모니터링 대시보드 준비                      │
│  - [ ] 커뮤니케이션 채널 확보 (Slack #dr-drill)   │
└─────────────────────────────────────────────────┘
```

---

## 3. 훈련 실행 타임라인

### 각 단계의 시간 근거

```
02:00  [T+0분]  훈련 개시 선언
       │        → Slack #dr-drill "DR 훈련 시작"
       │
02:05  [T+5분]  장애 주입
       │        → Route 53 헬스체크 강제 실패 설정
       │        → 서울 리전 ALB 대상 비정상 처리
       │
02:06  [T+6분]  장애 감지 확인 (헬스체크 10초 x 3회 = 30초)
       │        → Route 53 자동 Failover 동작 확인
       │        → PagerDuty/Slack 알림 수신 확인
       │
02:10  [T+10분] DR Site 활성화 확인
       │        → 도쿄 ALB로 트래픽 유입 확인
       │        → Pod 스케일 아웃 진행 확인 (HPA 동작)
       │
02:15  [T+15분] DB Failover 확인
       │        → Aurora Secondary → Primary 승격
       │        → 쓰기 작업 정상 동작 확인
       │
02:20  [T+20분] 서비스 정상화 확인
       │        → E2E 테스트 자동 실행
       │        → 주문 생성/결제 흐름 검증
       │        → 에러율/응답시간 메트릭 확인
       │
02:30  [T+30분] 측정 결과 기록
       │        → 실측 RTO: ?분, RPO: ?초
       │        → 발견된 이슈 기록
       │
03:00  [T+60분] Failback 실행
       │        → 서울 리전 복구 (헬스체크 정상화)
       │        → 데이터 역동기화 확인
       │        → 트래픽 점진 복귀 (10% → 50% → 100%)
       │
04:00  [T+120분] Failback 완료 확인
       │         → 서울 리전 100% 트래픽 처리
       │         → 도쿄 리전 Warm Standby로 축소
       │
04:30  [T+150분] 훈련 종료 선언
```

---

## 4. DR 런북 (Runbook) 핵심 절차

### 왜 런북이 "실행 가능한 수준의 구체성"을 가져야 하는가?

실제 장애 상황에서는 스트레스와 시간 압박 속에서 절차를 수행해야 한다. "DB를 Failover한다"는 지시만으로는 정확한 명령어, 파라미터, 대상 리소스를 기억하기 어렵다. 복사-붙여넣기가 가능한 수준의 명령어가 포함되어야 한다.

```
=== 비상 연락망 ===
SRE 팀 리드:    010-xxxx-xxxx
인프라 담당:    010-xxxx-xxxx
DBA:           010-xxxx-xxxx
경영진 보고:    CTO (Slack DM)

=== Failover 절차 ===

Step 1: 장애 확인
  $ aws route53 get-health-check-status --health-check-id {ID}
  # 예상 출력: "StatusReport.Status": "Unhealthy"

Step 2: DNS Failover 강제 실행 (자동 미동작 시)
  $ aws route53 update-health-check \
      --health-check-id {ID} --inverted
  # --inverted: 헬스체크 결과를 반전시켜 강제로 Unhealthy로 만듦

Step 3: Aurora Failover
  $ aws rds failover-global-cluster \
      --global-cluster-identifier {ID} \
      --target-db-cluster-identifier {DR-CLUSTER}
  # 소요 시간: 약 1~2분. 완료 시까지 쓰기 불가

Step 4: 서비스 확인
  $ curl -s https://api.example.com/health | jq .
  # 예상 출력: {"database": true, "cache": true, "disk": true}
  $ kubectl --context=tokyo get pods -n production
  # 모든 Pod이 Running 상태인지 확인

Step 5: 고객 공지
  → Statuspage 업데이트 (템플릿 사용)
  → "일부 서비스 지연이 발생하고 있으며, 현재 복구 중입니다."
```

---

## 5. 훈련 결과 보고서 템플릿

### 왜 결과 보고서가 중요한가?

훈련에서 발견된 문제를 문서화하지 않으면, 같은 문제가 실제 장애 시 반복된다. 보고서의 핵심은 **발견된 이슈(Finding)를 구체적인 개선 Action Item으로 전환하고, 담당자와 기한을 지정**하는 것이다.

```
┌──────────────────────────────────────────┐
│         DR 훈련 결과 보고서               │
├──────────────────────────────────────────┤
│ 1. 요약                                 │
│    실시일: 2026-04-15                    │
│    목표 RTO: 15분  →  실측 RTO: 12분     │
│    목표 RPO: 1분   →  실측 RPO: 3초      │
│    결과: 목표 달성                        │
│                                         │
│ 2. 발견된 이슈                           │
│    [P1] Pod 스케일 아웃 3분 소요          │
│         → 원인: 노드 프로비저닝 대기      │
│         → 영향: RTO에 3분 추가           │
│         → 대책: Karpenter 도입으로       │
│           노드 프로비저닝 30초 이내 목표  │
│    [P2] Redis 연결 문자열 수동 변경 필요   │
│         → 원인: Global Datastore 엔드포인트│
│           자동 전환 미설정                │
│         → 영향: 수동 변경에 5분 소요      │
│         → 대책: 자동 엔드포인트 전환 구현 │
│    [P3] 런북 Step 3 명령어 오타           │
│         → 수정 완료                      │
│                                         │
│ 3. 개선 Action Items                    │
│    #1 Karpenter 도입으로 노드 프로비저닝  │
│       속도 개선 (담당: 인프라팀, 5월)     │
│    #2 Redis 엔드포인트 자동전환 구현       │
│       (담당: 백엔드팀, 5월)              │
│    #3 런북 전체 검수 (담당: SRE, 4월)    │
│                                         │
│ 4. 다음 훈련 계획                        │
│    일시: 2026-07 (Q3)                   │
│    시나리오: DB 장애 + 캐시 삭제 복합     │
└──────────────────────────────────────────┘
```

---

## 6. DR 훈련 성숙도 모델

### 왜 단계적으로 성숙도를 높여야 하는가?

L1에서 바로 L4로 점프하면 런북 오류, 권한 미설정, 자동화 미비 등의 문제가 동시에 터져 훈련이 실제 장애가 된다. 각 단계에서 이전 단계의 문제를 해결한 후 다음 단계로 진행해야 안전하다.

| 레벨 | 상태 | 특징 | 다음 레벨로의 전환 조건 |
|------|------|------|---------------------|
| **L1** 초기 | 훈련 없음 | DR 계획만 문서로 존재 | DR 계획서/런북 완성 |
| **L2** 기본 | 연 1회 Tabletop | 절차 검토만 수행 | 런북 명령어 수준 구체화 |
| **L3** 관리 | 분기 1회 Simulation | 스테이징에서 실행 | 스테이징에서 RTO 목표 달성 |
| **L4** 최적화 | 분기 1회 Full-Scale | 프로덕션에서 실행, 자동화 | 프로덕션에서 RTO 목표 달성 |
| **L5** 지속적 | 상시 카오스 엔지니어링 | CI/CD에 통합, GameDay 정례화 | - |

---

## 7. 실무 팁

- DR 훈련을 처음 도입하는 조직은 **Tabletop → Walkthrough → Simulation → Full-Scale** 순서로 성숙도를 높여야 한다. 처음부터 Full-Scale을 시도하면 훈련 자체가 장애가 된다.
- **고객 사전 공지**는 Full-Scale 훈련의 필수 요소다. 예고 없이 서비스가 중단되면 신뢰도에 타격을 준다. 점검 시간과 예상 영향을 사전에 안내한다.
- DR 런북은 **실행 가능한 수준의 구체성**이 필요하다. "DB를 Failover한다"가 아닌 "aws rds failover-global-cluster --global-cluster-identifier {ID}"처럼 명령어까지 포함한다.
- 훈련 결과 보고서의 **발견된 이슈(Finding)**는 반드시 개선 Action Item으로 전환하고 다음 훈련 전까지 해결한다. 해결하지 않으면 같은 문제가 실제 장애 시 반복된다.
- AWS Well-Architected Tool의 Reliability Pillar 리뷰를 DR 훈련과 연계하면 체계적인 개선이 가능하다.

---

## 참고문헌

- [AWS Well-Architected Framework - Reliability Pillar (테스트 복구 절차)](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/test-disaster-recovery.html)
- [AWS Elastic Disaster Recovery - DR Drill 가이드](https://docs.aws.amazon.com/drs/latest/userguide/failback-overview.html)
- [Google Cloud DR Testing Guide](https://cloud.google.com/docs/tutorials/dr-scenarios-planning-guide#testing_your_disaster_recovery_plan)
- [Azure Site Recovery - DR Drill 실행](https://learn.microsoft.com/ko-kr/azure/site-recovery/site-recovery-test-failover-to-azure)
- [GitLab 데이터베이스 삭제 사고 포스트모템 (2017)](https://about.gitlab.com/blog/2017/02/10/postmortem-of-database-outage-of-january-31/)
