# 인스턴스 적정화 (Rightsizing)

## 등장 배경

클라우드 이전의 온프레미스 환경에서는 서버 교체가 어려웠기 때문에 "향후 3~5년간 최대 부하를 견딜 수 있는 스펙"으로 서버를 구매하는 것이 관행이었다. 클라우드로 전환한 뒤에도 이 습관이 그대로 이어져, 엔지니어들은 "혹시 모르니 큰 인스턴스"를 선택하는 경향이 강했다.

그 결과, Datadog(2024 Container Report)에 따르면 클라우드 인스턴스의 평균 CPU 사용률은 약 20~30% 수준이며, 메모리 사용률도 비슷한 수준에 머문다. 이는 **실제 필요량 대비 3~5배 과잉 프로비저닝(Over-provisioning, 실제 사용량보다 훨씬 많은 리소스를 할당하는 것)**된 상태를 의미한다. 클라우드에서는 사용 시간에 비례하여 과금되므로 이 과잉분이 곧 비용 낭비로 직결된다.

**적정화(Rightsizing)**는 이 문제를 해결하기 위해 등장한 개념으로, 워크로드의 실제 리소스 사용량을 분석하여 과도하게 크거나 작은 인스턴스를 최적 크기로 조정하는 과정이다. 클라우드 비용 절감의 가장 기본적이고 효과적인 방법이다.

## 1. WHY: 적정화 판단 기준의 엔지니어링 근거

### 1-1. 왜 CPU 20% 미만이 "과잉"인가

적정화 판단에서 "CPU 평균 사용률 20% 미만 = 과잉 프로비저닝"이라는 기준이 사용되는 이유는 **스파이크 헤드룸(Spike Headroom)**과 관련이 있다.

프로덕션 워크로드는 평상시 트래픽 외에 갑작스러운 트래픽 급증(스파이크)이 발생할 수 있다. 이때 Auto Scaling이 새 인스턴스를 시작하는 데 1~3분이 소요되므로, 기존 인스턴스가 스파이크를 흡수할 여유분(헤드룸)이 필요하다.

- **CPU 40~70%가 적정 범위**인 이유: 평상시 40~70%를 사용하면, 스파이크 시 100%까지 30~60%의 여유분이 있어 Auto Scaling이 반응할 시간을 확보
- **CPU 20% 미만이 과잉**인 이유: 80% 이상의 유휴 용량은 스파이크 대비로도 과도하며, 한 단계 작은 인스턴스(예: m5.xlarge → m5.large, 비용 50% 절감)로 다운사이징해도 여전히 충분한 헤드룸 확보 가능
- **CPU 80% 이상이 부족**인 이유: 20% 미만의 여유분은 스파이크 시 CPU 스로틀링(Throttling, CPU가 100%에 도달하여 처리 속도가 저하되는 현상)이 발생할 위험

| 지표 | 과잉 프로비저닝 | 적정 | 부족 |
|------|--------------|------|------|
| CPU 평균 사용률 | < 20% | 40~70% | > 80% |
| 메모리 사용률 | < 30% | 50~75% | > 85% |
| 네트워크 I/O | 대역폭 10% 미만 사용 | - | 병목 발생 |
| 디스크 I/O | IOPS 20% 미만 사용 | - | 지연 발생 |

```
적정화 의사결정 흐름:

[CloudWatch/Compute Optimizer 데이터 수집 (최소 14일, 권장 30일)]
         ↓
[CPU/메모리/네트워크/디스크 사용률 분석]
  → 평균값뿐 아니라 P95/P99 피크도 반드시 확인
         ↓
    ┌────┴────┐
    │ 과잉?   │
    ├── Yes ──→ 인스턴스 다운사이징 (예: m5.xlarge → m5.large)
    │           → 한 번에 한 단계만! (급격한 축소 시 피크 대응 실패 위험)
    └── No  ──→ 현행 유지 또는 업사이징 검토
```

## 2. HOW: 유휴 리소스 탐지 방법

유휴 리소스(Idle Resources)란 실행 중이지만 실질적인 작업을 수행하지 않는 리소스를 말한다. 이들은 요금이 계속 부과되지만 비즈니스 가치를 전혀 생산하지 않는다.

```
유휴 리소스 점검 체크리스트:

EC2:
  □ CPU 평균 < 5% (14일 기준) → 중지 또는 제거
  □ 네트워크 트래픽 없음 → 사용 여부 확인
  □ 개발/테스트 서버가 24시간 가동 중

EBS:
  □ EC2에 연결되지 않은 볼륨 (Available 상태)
    → EC2 종료 시 기본적으로 루트 볼륨만 삭제되고 추가 볼륨은 잔존
  □ 오래된 스냅샷 (90일 이상)
  □ gp2 → gp3 미전환 볼륨
    → gp3는 gp2와 동일 성능(3,000 IOPS 기본)이면서 20% 저렴
    (AWS EBS Pricing 기준)

Elastic IP:
  □ EC2에 연결되지 않은 EIP → 시간당 $0.005 과금
    (IPv4 주소 고갈로 인한 자원 낭비 방지 목적)

RDS:
  □ 연결 수 0인 인스턴스 (DatabaseConnections 메트릭 = 0)
  □ 개발 DB가 Multi-AZ로 운영 중
    → Multi-AZ는 스탠바이 인스턴스를 별도 AZ에 유지하여 비용 2배
    → 개발 환경에는 Single-AZ로 충분
  □ 프로비저닝 IOPS 대비 실사용 10% 미만

ELB:
  □ 타깃 인스턴스가 0인 로드밸런서 (등록된 백엔드 없이 고정비만 부과)
```

## 3. 스케줄 기반 스케일링

비업무 시간에 개발/테스트 리소스를 자동 중지하여 비용을 절감하는 전략이다. 이 방법이 효과적인 이유는 개발/테스트 환경의 실제 사용 시간이 전체 시간의 약 30~40%에 불과하기 때문이다.

```
AWS Instance Scheduler 아키텍처:

[CloudWatch Events (cron 스케줄)]
         ↓
[Lambda: Instance Scheduler]
  → EventBridge 규칙에 의해 5분마다 실행
         ↓
    ┌────┴────────┐
    │ DynamoDB    │ ← 스케줄 설정 테이블 (시작/종료 시간, 타임존, 적용 요일)
    │ (스케줄 조회) │
    └────┬────────┘
         ↓
[EC2/RDS 시작 또는 중지 API 호출]

스케줄 예시와 절감 효과 계산:
  개발 서버:  평일 09:00~19:00
    → 주당 가동: 50시간, 비가동: 118시간 → 비가동 시간 70% → 비용 약 65% 절감
  스테이징:   평일 08:00~22:00
    → 주당 가동: 70시간, 비가동: 98시간 → 비가동 시간 58% → 비용 약 42% 절감
  프로덕션:   24/7 (스케줄링 미적용)

태그 기반 적용:
  Schedule = office-hours  → 평일 09~19시
  Schedule = extended      → 평일 08~22시
  Schedule = always-on     → 스케줄링 제외
```

## 4. Graviton (ARM) 전환: WHY 더 저렴한가

### 4-1. RISC vs CISC 아키텍처의 비용 차이

AWS Graviton 프로세서가 x86 대비 저렴한 근본 원인은 **ISA(Instruction Set Architecture, 명령어 집합 아키텍처)**의 설계 철학 차이에 있다.

- **x86 (CISC — Complex Instruction Set Computing)**: Intel/AMD 프로세서. 수천 개의 복잡한 명령어를 지원하여 하나의 명령어로 복잡한 작업이 가능하지만, 명령어 디코더(Decoder)와 마이크로코드 변환 로직이 복잡하여 트랜지스터 수가 많고 전력 소비가 높다.
- **ARM (RISC — Reduced Instruction Set Computing)**: Graviton 프로세서. 단순하고 적은 수의 명령어만 지원하여, 명령어 디코딩이 단순하고 파이프라인 효율이 높다. 트랜지스터가 적어 칩 면적이 작고 전력 소비가 낮다.

이 전력 효율 차이가 비용 차이로 직결된다:
- **전력 소비 60% 감소** → 데이터센터 전기료와 냉각 비용 절감 → AWS가 Graviton 인스턴스의 가격을 낮출 수 있음
- **칩 면적 감소** → 동일 물리 서버에 더 많은 코어를 탑재 가능 → 서버당 처리량 증가
- **자체 설계** → AWS가 Annapurna Labs를 인수하여 자체 설계하므로 Intel/AMD 라이선스 비용 불필요

(출처: AWS re:Invent 2023, "Graviton: Delivering the best price performance", AnandTech Graviton3 Review)

| 항목 | x86 (m5.xlarge) | Graviton (m6g.xlarge) | 절감율 |
|------|-----------------|----------------------|--------|
| 시간당 비용 | $0.192 | $0.154 | 20% |
| 성능 | 기준 | 동등 이상 | - |
| 에너지 효율 | 기준 | 60% 향상 | - |

(출처: AWS EC2 Pricing 서울 리전 기준)

```
Graviton 전환 적합성 체크:

전환 쉬움 (코드 변경 없이 인스턴스 타입만 변경):
  ✅ Linux 기반 워크로드
  ✅ 컨테이너(ECS/EKS) 워크로드 — 멀티 아키텍처 이미지 빌드 시
  ✅ Java, Python, Node.js, Go 앱 — 인터프리터/런타임이 ARM 지원
  ✅ 오픈소스 DB (MySQL, PostgreSQL) — 바이너리가 ARM 빌드 제공
  ✅ Nginx, Apache 웹 서버 — ARM 패키지 제공

전환 주의:
  ⚠️ 네이티브 바이너리/C 확장 모듈 재컴파일 필요
    → x86에서 컴파일된 .so 파일은 ARM에서 실행 불가
  ⚠️ x86 전용 상용 소프트웨어 (ARM 빌드 미제공 시)
  ⚠️ Windows 워크로드 (Graviton은 Windows 미지원)

전환 절차:
  1. 테스트 환경에서 Graviton 인스턴스 검증
  2. 성능 벤치마크 (x86 대비 비교)
  3. 블루/그린 배포로 점진적 전환
  4. 모니터링 및 롤백 계획 수립
```

## 5. Burstable 인스턴스 (T 시리즈)와 CPU 크레딧

**Burstable 인스턴스**(T3, T4g 등 T 시리즈)는 평소에는 정해진 기준 CPU 사용률(Baseline)만 제공하고, 잠깐 필요할 때만 CPU 성능을 순간적으로 올릴 수 있는(Burst) 인스턴스 타입이다.

**CPU 크레딧(CPU Credit)** 시스템의 동작 원리:

1. T 시리즈 인스턴스는 시간당 고정 비율의 CPU 크레딧을 적립(Earn)한다
   - 예: t3.medium의 기준 사용률은 20%, 시간당 24크레딧 적립
2. CPU 사용률이 기준 이하일 때 남는 크레딧이 축적된다 (최대 576크레딧까지)
3. CPU 사용률이 기준을 초과하면 축적된 크레딧을 소비(Spend)하여 100%까지 Burst
4. 크레딧이 고갈되면:
   - **Standard 모드**: CPU가 기준 사용률(예: 20%)로 제한되어 성능이 급락
   - **Unlimited 모드**: 기준 초과 사용량에 대해 vCPU-시간당 $0.05 추가 과금

이 모델이 저렴한 이유: AWS 입장에서 T 인스턴스의 물리 CPU 자원은 여러 T 인스턴스가 시분할(Time-sharing)로 공유하므로, 모든 인스턴스가 동시에 Burst하지 않는다는 통계적 전제 하에 가격을 낮출 수 있다.

| 전략 | 설명 | 절감 효과 |
|------|------|----------|
| 이전 세대 → 최신 세대 | m4 → m6i, r4 → r6i (세대별 아키텍처 개선으로 성능/가격비 향상) | 10~20% |
| 범용 → 특화 인스턴스 | 컴퓨팅 집중: c계열(CPU 최적화), 메모리 집중: r계열(RAM 최적화) | 15~25% |
| Burstable 인스턴스 | 간헐적 부하: t3/t4g 활용 (CPU 크레딧 기반) | 30~40% |
| Spot + 온디맨드 혼합 | ASG에서 70% Spot + 30% 온디맨드 | 50~60% |

---

> **핵심 정리**: 적정화는 단발성이 아니라 **지속적인 프로세스**로 운영해야 한다. 월 1회 이상 Compute Optimizer 리포트를 확인하고, 스케줄링과 Graviton 전환을 병행하면 30~50%의 비용 절감이 가능하다.

## 주의사항

```
1. 적정화 전 반드시 P95/P99 피크 시간대 메트릭도 확인 (평균만 보면 피크 시 성능 저하 위험)
2. Graviton 전환 시 x86 전용 네이티브 바이너리 호환성 반드시 테스트
3. 스케줄링 적용 시 장애 시 수동 시작 절차를 문서화
4. 다운사이징은 한 번에 한 단계씩 (m5.2xlarge → m5.xlarge, 바로 m5.large로 가지 말 것)
5. Burstable(t계열) 인스턴스는 CPU 크레딧 고갈 시 성능 급락 →
   Unlimited 모드 활성화 시 추가 비용(vCPU-시간당 $0.05)이 온디맨드보다 비쌀 수 있으므로
   CloudWatch에서 CPUCreditBalance 메트릭을 모니터링
```

## 참고문헌 (References)

- [AWS Compute Optimizer 사용 설명서](https://docs.aws.amazon.com/compute-optimizer/latest/ug/what-is-compute-optimizer.html)
- [AWS Graviton 프로세서](https://aws.amazon.com/ec2/graviton/)
- [AWS Instance Scheduler](https://docs.aws.amazon.com/solutions/latest/instance-scheduler-on-aws/solution-overview.html)
- [AWS T 인스턴스 CPU 크레딧](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-credits-baseline-concepts.html)
- [Azure Advisor 비용 권장 사항](https://learn.microsoft.com/en-us/azure/advisor/advisor-cost-recommendations)
- [GCP VM Rightsizing Recommendations](https://cloud.google.com/compute/docs/instances/apply-sizing-recommendations-for-instances)
- [Datadog Container Report](https://www.datadoghq.com/container-report/)
