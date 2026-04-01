# 클라우드 기초 - 고급 문제

---

## Q1. 대규모 엔터프라이즈의 온프레미스 → 클라우드 마이그레이션 전략을 단계별로 설계하시오. 서버 500대, 데이터 200TB 규모이다. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경: 왜 이 규모의 마이그레이션이 어려운가

서버 500대, 200TB는 네트워크 전송만으로 수 주가 걸리고, 앱 간 의존성이 복잡하며, 한 번의 실수가 핵심 비즈니스에 영향을 미칠 수 있는 규모다. 따라서 체계적인 단계별 접근이 필수다.

### Phase 1: Assessment (2개월)

**목적:** 500대 서버의 사용 현황, 앱 간 의존성, 라이선스 상태를 자동 수집하여 6R 전략을 결정한다.

- **Application Discovery Service** 에이전트를 전 서버에 설치하여 2~4주간 데이터 수집 (CPU/메모리 사용률, 네트워크 통신 패턴)
- 6R 분류: Rehost 40%, Replatform 30%, Refactor 10%, Repurchase 10%, Retire 10%
  - **Rehost 40%를 먼저 하는 이유:** 코드 변경 없이 빠르게 이전(앱당 2~4주)하여 IDC 해제 일정을 맞추고, 클라우드에서의 실 운영 데이터를 축적한다. 이 데이터 없이는 Right-Sizing이나 Replatform 판단이 불가능하다.
- **TCO 분석**: 온프레미스 3년 갱신 비용 vs 클라우드 3년 비용 비교
  - 하드웨어, 소프트웨어 라이선스, 인건비(DC 운영 인력), 전력/냉각/공간 비용을 모두 포함
  - **숨겨진 비용** 반드시 포함: 이중 운영 기간 비용, 교육비, 마이그레이션 중 기회비용(개발팀이 신규 기능 개발을 못하는 비용)

### Phase 2: Foundation (2개월)

**목적:** 워크로드가 안전하게 "착륙"할 수 있는 랜딩존을 구축한다.

- **랜딩존 구축**: 멀티 계정(Security OU, Infrastructure OU, Workloads OU), VPC/서브넷, IAM/SSO, 보안 기준선(CloudTrail, Config, GuardDuty)
- **Direct Connect 1~10 Gbps 구축**: 200TB 전송에 필수. 구축에 4~8주 소요이므로 Phase 1과 병행하여 미리 신청
- CI/CD 파이프라인 구축 (GitHub Actions 또는 CodePipeline)
- 모니터링 설정 (CloudWatch + Datadog)

### Phase 3: Migration (6~8개월, 웨이브 단위)

```
Wave 1: 개발/테스트 환경 → 경험 축적, 이전 프로세스 검증
Wave 2~3: 비핵심 프로덕션 → 실 환경에서 프로세스 고도화
Wave 4~5: 핵심 프로덕션 (DB 포함) → 블루/그린 전환, 롤백 계획 필수
```

### 데이터 이전

200TB는 네트워크 전송으로 수 주가 걸린다. **Snowball Edge 4대 (각 80TB)**를 사용하면 물리 배송으로 1~2주 내에 S3로 이전 가능하다.

> **Snowball Edge**: AWS가 제공하는 80TB SSD 디바이스. 택배로 수령 → 온프레미스에서 데이터 복사 → AWS로 반송 → S3에 자동 업로드. 대역폭 부족 환경에서 대용량 데이터 이전에 사용한다.

- DB 이전: **DMS(Database Migration Service) + CDC(Change Data Capture)**로 실시간 동기화
  - DMS가 초기 전체 데이터를 Target DB로 복사(Full Load)
  - 이후 Source DB의 트랜잭션 로그를 실시간 읽어서 변경분만 Target에 반영(CDC)
  - Source DB는 정상 운영 유지 → 컷오버 시 다운타임 최소화

### 리스크 관리
- 각 웨이브별 **롤백 계획** 수립: 이전 후 문제 발생 시 원래 환경으로 되돌리는 절차
- **병행 운영 기간** 2~4주 설정: 클라우드와 온프레미스를 동시 운영하며 안정성 검증
- **부하 테스트** 후 전환: JMeter/Gatling으로 실 트래픽 규모의 부하를 시뮬레이션

### Rehost 후 최적화 (Phase 4)
- 3~6개월의 실 운영 데이터 축적 후 최적화 수행
- **Right-Sizing**: AWS Compute Optimizer가 CPU/메모리 사용 데이터를 분석하여 적정 인스턴스 타입 추천
- **RI/Savings Plan 적용**: 안정적 워크로드에 약정 할인 (최대 72%) 적용
- **관리형 서비스 전환**: EC2 자체 운영 MySQL → RDS (패치/백업 자동화)

</details>

---

## Q2. 멀티클라우드 전략의 현실적인 장단점을 분석하고, Primary+Secondary 모델을 설계하시오. `고급`

<details>
<summary>답안 보기</summary>

### Why: 왜 멀티클라우드를 검토하는가

단일 CSP 장기 장애(2017년 AWS S3 4시간, 2019년 GCP 4.5시간 장애 사례), 특정 CSP의 강점 서비스 활용(GCP BigQuery), 규제 대응(중국 데이터 현지 보관) 등이 멀티클라우드를 검토하는 동기다.

### 현실적 분석

| 이론적 장점 | 현실 | 구체적 이유 |
|-----------|------|-----------|
| 벤더 종속 방지 | CSP 네이티브 서비스 사용 시 이식성 낮음 | Aurora → Cloud SQL 이전 시 Aurora 고유 기능(Global Database, Serverless v2) 재구현 필요 |
| Best-of-Breed | 관리 복잡도 2배 이상 증가 | 3개 CSP의 IAM, 네트워크, 모니터링을 각각 관리해야 함 → Platform Team 3~5명 추가 필요 |
| 가격 경쟁 활용 | Egress 비용, 인력 비용으로 상쇄 | AWS→GCP 데이터 전송 $0.09/GB(약 $90/TB), Platform Team 인건비 연 3~5억 원 |

### Primary+Secondary 모델 설계

```
AWS (Primary, 85%): 핵심 서비스, DB, 메시징
  → 가장 넓은 서비스 범위, 금융 규제 인증 경험 풍부
  → 팀의 기존 AWS 역량 활용

GCP (Secondary, 15%): BigQuery 분석, Vertex AI
  → 페타바이트급 데이터 분석에서 가격/성능 최적
  → 분석 데이터만 야간 배치(Parquet 압축)로 전송하여 Egress 비용 최소화
```

### 추상화 전략: 무엇을 추상화하고 무엇을 CSP 네이티브로 쓸 것인가

| 레이어 | 추상화 여부 | 도구 | 이유 |
|--------|-----------|------|------|
| 컴퓨팅 | **추상화** | K8s (EKS/GKE) 통일 | 동일한 Pod 스펙으로 양쪽 배포 가능 |
| IaC | **추상화** | Terraform | 하나의 언어로 양쪽 CSP 리소스 관리 |
| 모니터링 | **추상화** | Datadog 통합 | 단일 대시보드에서 양쪽 메트릭/로그/트레이스 |
| 시크릿 | **추상화** | HashiCorp Vault | 양쪽 CSP의 시크릿을 중앙 관리 |
| DB | **CSP 네이티브** | Aurora (AWS), BigQuery (GCP) | 추상화하면 성능/기능 손해가 큼 |
| 메시징 | **CSP 네이티브** | MSK/SQS (AWS) | 핵심 서비스는 Primary CSP에 집중 |

### 핵심 원칙
- CSP 강점 서비스만 선별 활용 (무분별한 분산 금지)
- 데이터 이동 최소화 (Egress 비용 $0.09/GB 관리)
- **Platform Team 전담 구성** (최소 3~5명) — 인력 부족 시 단일 CSP가 더 효율적

</details>

---

## Q3. AWS Well-Architected Framework를 기반으로, 스타트업이 프로덕션 서비스를 런칭할 때 최소한으로 갖추어야 할 아키텍처를 6대 원칙별로 설계하시오. `고급`

<details>
<summary>답안 보기</summary>

### Why: 왜 스타트업에서도 Well-Architected가 필요한가

스타트업은 빠른 출시가 최우선이지만, 보안 사고(데이터 유출)나 장애(프로덕션 다운)는 사업 존폐에 직결된다. **보안과 안정성은 런칭 전에 갖추고, 비용 최적화와 지속 가능성은 운영 안정화 후 점진적으로 개선**한다.

### 운영 우수성
- **IaC** (Terraform 또는 CDK)로 인프라를 코드로 관리 — 수동 설정은 재현 불가능하고 실수에 취약
- GitHub Actions CI/CD 파이프라인 — 코드 push → 자동 테스트 → 자동 배포
- CloudWatch 알림 + Slack 연동 — 에러율 증가, CPU 임계값 초과 시 즉시 알림

### 보안 (런칭 전 필수)
- IAM 최소 권한, **MFA(다중 인증) 필수**, 루트 계정 미사용 (루트 계정은 MFA 설정 후 잠금)
- Security Group: 필요한 포트만 허용 (0.0.0.0/0으로 SSH 22번 포트 열지 않기)
- RDS/EBS/S3 암호화 활성화 (KMS 관리형 키 사용)
- CloudTrail 활성화 — 모든 API 호출을 로깅하여 보안 감사 대비

### 안정성 (런칭 전 필수)
- **Multi-AZ 배포** (ALB + EC2/ECS) — 단일 AZ 배포는 HRI(High Risk Issue)
- RDS Multi-AZ (자동 페일오버 30~60초) — 체크박스 하나로 활성화
- 일일 자동 백업 (RDS 자동 백업 + S3 크로스 리전 복제)

### 성능 효율성
- CloudFront CDN (정적 리소스 캐싱으로 리전 서버 부하 감소)
- ElastiCache Redis (세션 관리, DB 쿼리 캐싱으로 DB 부하 60~80% 감소)
- 워크로드에 적절한 인스턴스 타입 선택 (범용 t3 → 안정화 후 워크로드에 맞는 타입으로 변경)

### 비용 최적화 (운영 안정화 후)
- Auto Scaling (비활성 시간 축소) — 새벽 시간 최소 인스턴스만 유지
- 개발 환경 야간/주말 자동 중지 (Lambda + EventBridge 스케줄)
- **Budgets 알림 설정** — 예산 80% 도달 시 알림으로 비용 폭증 조기 감지
- 3개월 후 사용 패턴 분석 → RI/Savings Plan 적용 (최대 72% 할인)

### 지속 가능성 (운영 안정화 후)
- **Graviton (ARM) 인스턴스** 사용: ARM RISC 아키텍처 기반으로 x86 대비 동일 성능에 **최대 60% 에너지 절감, 가격 40% 저렴** (AWS re:Invent 2022). ARM은 원래 모바일용으로 설계되어 전력 효율이 설계의 최우선 목표이며, 이 설계 철학이 서버용 Graviton에도 적용됨
- S3 Intelligent-Tiering — 접근 빈도에 따라 스토리지 계층을 자동 전환하여 비용과 에너지 절감

</details>

---

## Q4. 클라우드 랜딩존을 설계할 때, 멀티 계정 전략과 네트워크 설계를 구체적으로 서술하시오. `고급`

<details>
<summary>답안 보기</summary>

### Why: 왜 멀티 계정이 필요한가

AWS 계정은 가장 강력한 보안 격리 경계다. 하나의 계정에 모든 환경을 배치하면 IAM 정책만으로 격리해야 하는데, 정책 실수 하나로 개발자가 프로덕션 DB를 삭제할 수 있다. 계정을 분리하면 명시적으로 허용하지 않는 한 접근 자체가 불가능하다.

### 멀티 계정 전략 (OU 구조)

```
Root
├── Security OU
│   ├── Log Archive (모든 계정의 CloudTrail 로그 중앙 수집)
│   └── Security Tooling (GuardDuty 관리자, Security Hub 집약)
├── Infrastructure OU
│   ├── Network (Transit Gateway, Direct Connect, DNS — 네트워크 팀만 접근)
│   └── Shared Services (CI/CD 파이프라인, ECR 컨테이너 레지스트리, Active Directory)
├── Workloads OU
│   ├── Production OU
│   │   ├── Prod-ServiceA (서비스 A 프로덕션)
│   │   └── Prod-ServiceB (서비스 B 프로덕션)
│   └── Non-Production OU
│       ├── Staging (프로덕션 직전 테스트)
│       └── Development (개발 환경)
└── Sandbox OU (실험용 — 인터넷 접근 제한, 비용 상한 설정, 자동 리소스 정리)
```

### 네트워크 설계

**Why Transit Gateway:** VPC 10개를 VPC Peering으로 연결하면 45개 Peering이 필요하다. Transit Gateway(TGW)를 중앙 허브로 사용하면 각 VPC가 TGW 하나에만 연결하면 되므로 관리가 단순해진다.

- **Transit Gateway**를 허브로 모든 VPC 연결
- **CIDR**: 10.0.0.0/8 범위 내 VPC별 /16 할당 (65,536개 IP/VPC)
  - 10.0.0.0/16: Shared Services VPC
  - 10.1.0.0/16: Prod VPC A
  - 10.2.0.0/16: Staging VPC
  - 10.3.0.0/16: Dev VPC
  - **온프레미스 대역(예: 172.16.0.0/12)과 겹치지 않도록 사전 설계**
- **서브넷**: Public(ALB, NAT Gateway) / Private(App 서버, 컨테이너) / Isolated(DB, 인터넷 라우팅 없음) 3층 구조
- VPC 간 라우팅은 TGW Route Table로 제어
  - Security OU → 모든 VPC 접근 가능 (보안 감사 목적)
  - **Prod ↔ Dev 간 통신 차단** (네트워크 격리 — 개발 환경에서 프로덕션 DB에 접근 불가)

### 가드레일 (SCP)

> **SCP(Service Control Policy)**: AWS Organizations에서 OU/계정에 적용하는 최상위 권한 제한. IAM에서 허용해도 SCP에서 거부하면 실행 불가.

- SCP: 허가 리전(서울, 버지니아) 외 리소스 생성 차단
- SCP: 루트 사용, CloudTrail 비활성화 차단 (보안 로깅은 절대 끌 수 없게)
- **Config Rules**: 암호화 미적용 리소스 자동 탐지 → SNS 알림 + 자동 수정(Auto Remediation)

</details>

---

## Q5. 하이브리드 클라우드 환경에서 온프레미스 Oracle DB를 AWS Aurora PostgreSQL로 마이그레이션하는 전체 절차와 리스크를 서술하시오. `고급`

<details>
<summary>답안 보기</summary>

### Why: 왜 Oracle → Aurora PostgreSQL 전환을 하는가

1. **라이선스 비용**: Oracle은 클라우드에서 vCPU 기준으로 라이선스를 계산하여 비용이 2~3배 증가할 수 있다. Aurora PostgreSQL은 오픈소스 기반으로 라이선스 비용이 없다.
2. **관리형 서비스**: Aurora는 자동 패치, 자동 백업, Multi-AZ 자동 페일오버를 제공하여 DBA 운영 부담을 크게 줄인다.
3. **비용 효과**: Oracle 라이선스 해제로 연간 수억 원 절감 가능.

### 마이그레이션 절차

**Phase 1: 평가 (2주)**
- **SCT(Schema Conversion Tool)**로 호환성 분석: Oracle 스키마를 PostgreSQL로 변환할 때 자동 변환 가능한 비율을 산출
- 비호환 항목 분류: 자동 변환 가능(약 85%) / 수동 변환 필요(약 15%)
- PL/SQL → PL/pgSQL 변환 범위 파악: Oracle 고유 함수(DECODE, NVL, CONNECT BY 등)를 PostgreSQL 표준 함수로 대체해야 하는 항목 목록화
- ORM(Hibernate, JPA 등) 사용 부분은 DB 문법에 덜 의존하므로 대부분 호환

**Phase 2: 스키마 변환 (4주)**
- SCT로 자동 변환 → 수동 변환 → 단위 테스트
- 저장 프로시저(Stored Procedure), 트리거(Trigger), 시퀀스(Sequence) 개별 검증
- **주의**: Oracle의 CONNECT BY 계층형 쿼리 → PostgreSQL의 WITH RECURSIVE CTE로 변환 필요

**Phase 3: 데이터 이전 (2주)**
- **DMS Full Load**: Source Oracle의 전체 데이터를 Target Aurora로 일괄 복사
- **DMS CDC(Change Data Capture)**: Full Load 완료 후 Source에서 발생하는 모든 변경(INSERT/UPDATE/DELETE)을 Oracle Redo Log에서 읽어 Aurora에 실시간 반영. Source Oracle은 정상 운영 유지 (다운타임 없음)
- 데이터 검증: 행 수 비교, 체크섬(checksum) 비교, 샘플 데이터 수동 비교

**Phase 4: 앱 테스트 (3주)**
- PostgreSQL 대상 전체 기능 테스트 (쿼리 결과가 Oracle과 동일한지 비교)
- 성능 테스트: 쿼리 실행 계획(Explain Plan)이 Oracle과 다를 수 있으므로, 인덱스 재설계/쿼리 튜닝 필요
- 트랜잭션 정합성 검증: 동시성 제어(Locking) 동작이 Oracle과 PostgreSQL에서 다를 수 있음

**Phase 5: 컷오버 (1일)**
- 유지보수 시간 확보 (새벽 2~4시)
- CDC replication lag이 0에 수렴하는 것을 확인
- 앱 중지 → 최종 CDC 동기화 → DB 엔드포인트를 Aurora로 전환 → 앱 재시작
- **다운타임 목표: < 30분**
- 문제 발생 시 롤백: 엔드포인트를 Oracle로 다시 전환 (CDC 역방향 동기화 사전 구성 시 데이터 손실 없이 롤백 가능)

> **컷오버(Cutover)**: 기존 시스템에서 새 시스템으로 트래픽을 실제로 전환하는 시점
> **블루/그린 전환**: Oracle(블루)과 Aurora(그린)을 동시 운영하다가, 트래픽을 그린으로 전환하고, 문제 시 블루로 롤백하는 배포 전략

### 리스크

| 리스크 | 영향 | 완화 |
|--------|------|------|
| PL/SQL 비호환 | 높음 — 저장 프로시저 실행 실패 | 조기 POC (핵심 프로시저 10개 먼저 변환하여 검증), 전문 DBA 투입 |
| 성능 차이 | 중간 — 특정 쿼리 실행 시간 증가 | 쿼리 튜닝, 인덱스 재설계, EXPLAIN ANALYZE로 실행 계획 비교 |
| 데이터 정합성 | 높음 — 데이터 불일치 시 비즈니스 영향 | 자동 검증 스크립트(행 수+체크섬), DMS 검증 태스크 활용 |
| 라이선스 해제 | 낮음 — 비용 절감 | Oracle 라이선스 해제 시기를 마이그레이션 완료 후 충분한 안정화 기간(3개월) 이후로 설정 |

</details>

---

## 참고문헌

- [AWS Prescriptive Guidance - Migration Patterns](https://docs.aws.amazon.com/prescriptive-guidance/latest/patterns/migration-pattern-list.html)
- [AWS Well-Architected - Migration Lens](https://docs.aws.amazon.com/wellarchitected/latest/migration-lens/migration-lens.html)
- [AWS Control Tower Documentation](https://docs.aws.amazon.com/controltower/latest/userguide/what-is-control-tower.html)
- [AWS DMS - Oracle to Aurora PostgreSQL](https://docs.aws.amazon.com/dms/latest/userguide/CHAP_Source.Oracle.html)
- [Google Cloud Architecture Framework](https://cloud.google.com/architecture/framework)
- [AWS Graviton Processors](https://aws.amazon.com/ec2/graviton/)
