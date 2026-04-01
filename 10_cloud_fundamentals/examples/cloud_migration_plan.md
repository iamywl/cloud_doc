# 온프레미스 → 클라우드 마이그레이션 계획 예제

## 등장 배경

이 예제는 클라우드 마이그레이션의 이론(6R 전략, 웨이브 계획, TCO 분석)을 **실제 시나리오에 적용하면 어떤 모습인지** 보여주기 위한 것이다. 실무에서는 시스템 규모, 기업 상황, 규제 요건에 따라 계획이 크게 달라지므로, 이 예제를 참조 프레임으로 활용하되 그대로 복사하지 않아야 한다.

---

## 시나리오

중견 이커머스 기업이 온프레미스 데이터센터의 IDC 계약 만료(12개월 후)를 앞두고 AWS로 전면 마이그레이션을 계획하고 있다.

> **IDC(Internet Data Center)**: 서버를 물리적으로 호스팅하는 시설. 기업이 자체 서버를 IDC에 입주시키고, IDC가 전원, 냉각, 네트워크, 물리 보안을 제공한다. 임대 계약은 보통 1~5년 단위다.

### 현재 환경

| 항목 | 규모 |
|------|------|
| 서버 | 120대 (물리 30, VM 90) |
| 애플리케이션 | 45개 |
| 데이터베이스 | Oracle 3, MySQL 8, PostgreSQL 2 |
| 총 데이터 | 50TB |
| 일 트래픽 | 피크 5,000 RPS (Requests Per Second, 초당 요청 수) |

---

## Phase 1: Assessment (1~2개월) — 무엇을 옮길 것인가

### Why: 왜 Assessment가 필수인가

45개 앱을 한꺼번에 같은 방식으로 이전하면 실패한다. 앱마다 기술 스택, 의존성, 비즈니스 중요도가 다르기 때문이다. Assessment 단계에서 각 앱의 특성을 파악하고, 적합한 이전 전략(6R)을 결정해야 한다.

### 인벤토리 및 의존성 분석

```
[Application Discovery Service 에이전트 설치]
    ↓ (2~4주간 데이터 수집)
┌─────────────────────────────────────┐
│ 서버별 수집 정보:                     │
│  - CPU/메모리/디스크 사용률 (평균/피크)│
│  - 네트워크 통신 패턴 (어떤 서버와     │
│    통신하는지 → 의존성 자동 매핑)      │
│  - 설치된 소프트웨어/라이선스          │
│  - OS 버전, 패치 수준                │
└─────────────────────────────────────┘
    ↓
[Migration Hub: 의존성 맵 생성]
  → 앱 A가 DB B에 연결, DB B가 앱 C에서도 사용
  → A, B, C는 같은 웨이브에서 이전해야 함
```

### 6R 분류 결과

| 전략 | 대상 | 수량 | 사유 |
|------|------|------|------|
| **Rehost** | 레거시 앱, 파일 서버 | 25개 | 코드 수정 불가(유지보수 인력 부재), IDC 만료까지 빠르게 이전 필요 |
| **Replatform** | MySQL/PostgreSQL DB, 모노리스 앱 | 12개 | MySQL → RDS로 전환하여 패치/백업 자동화, 앱은 ECS 컨테이너화 |
| **Refactor** | 핵심 주문/결제 시스템 | 3개 | 트래픽 변동이 크고 확장성이 중요하여 MSA + 서버리스로 재설계 |
| **Repurchase** | 사내 메일, 그룹웨어 | 3개 | Google Workspace 전환으로 자체 운영 부담 제거 |
| **Retire** | 미사용 시스템 | 2개 | 6개월 이상 접근 기록 없음, 관련 팀 확인 후 폐기 |

---

## Phase 2: Planning (2~3개월) — 언제, 어떤 순서로 옮길 것인가

### Why: 왜 웨이브 단위로 이전하는가

45개 앱을 한 번에 이전하면 문제 발생 시 원인 파악이 불가능하다. 웨이브(Wave, 이전 묶음 단위)별로 10~20개씩 나누어 이전하면, 각 웨이브에서 경험과 프로세스를 축적하여 다음 웨이브의 리스크를 줄일 수 있다.

### 웨이브 계획

```
Wave 0 (M1~M2): 기반 구축 — 실제 앱 이전 전에 인프라 준비
  - VPC/서브넷 설계, Direct Connect 구축 (4~8주 소요)
  - IAM/보안 설정, 랜딩존 구성
  - 이 단계를 급하게 넘기면 이후 웨이브에서 보안/네트워크 문제가 반복 발생

Wave 1 (M3~M4): 비핵심 시스템 — 경험 축적이 목적
  - 개발/스테이징 환경 이전
  - 사내 도구 (Wiki, CI/CD 서버)
  - 장애가 나도 비즈니스 영향 없음 → 안전하게 학습

Wave 2 (M5~M7): 프로덕션 (비핵심) — 실제 환경 검증
  - 파일 서버, 배치 시스템
  - 고객 대면 아닌 백오피스
  - 프로덕션 수준의 보안/모니터링 검증

Wave 3 (M8~M10): 핵심 프로덕션 — 최대 리스크 구간
  - 웹 서비스, API 서버
  - 주문/결제 시스템
  - 블루/그린 전환으로 무중단 이전, 롤백 계획 필수

Wave 4 (M11~M12): 최종 전환 — IDC 해제
  - Oracle DB → Aurora 전환
  - 최종 검증, 온프레미스 해제
```

### 네트워크 설계

```
[온프레미스 DC] ←── Direct Connect (1Gbps) ──→ [AWS VPC]
                ←── VPN (백업) ──────────────→

전환 기간 중 하이브리드 운영:
  온프레미스 DB ← API → AWS 앱 서버
  (앱은 AWS로 이전했지만, DB는 아직 온프레미스 → 하이브리드 통신)
```

> **Direct Connect**: AWS와 온프레미스를 물리적 전용선으로 연결하는 서비스. 인터넷을 거치지 않아 대역폭이 안정적이다. 구축에 4~8주 소요되므로 Wave 0에서 미리 신청해야 한다. 구축 완료 전까지는 VPN으로 임시 연결한다.

---

## Phase 3: Migration (6~8개월) — 실제 이전

### DB 마이그레이션 (Oracle → Aurora PostgreSQL)

**Why Oracle → Aurora 전환:** Oracle 라이선스 비용은 클라우드에서 vCPU 기준으로 계산되어 비용이 크게 증가한다. Aurora PostgreSQL은 라이선스 비용이 없고(오픈소스 기반), AWS 관리형 서비스이므로 패치/백업/페일오버가 자동화된다.

```
1. SCT: Oracle 스키마 → PostgreSQL 변환 (자동 변환율 약 90%)
   - 테이블, 인덱스, 뷰는 대부분 자동 변환
   - PL/SQL 저장 프로시저는 PL/pgSQL로 변환 필요 (비호환 약 10%)

2. 수동 변환: 비호환 PL/SQL 프로시저 재작성 (10%)
   - Oracle 고유 함수(DECODE, NVL 등)를 PostgreSQL 표준 함수로 변경
   - 전문 DBA 또는 컨설팅 투입 필요

3. DMS 풀 로드: 50TB 초기 데이터 이전 (약 3일)
   - DMS(Database Migration Service)가 Source DB의 전체 데이터를 Target으로 일괄 복사
   - Direct Connect 1Gbps 기준: 50TB ÷ (1Gbps × 86,400초/일) ≈ 4.6일 (오버헤드 포함 약 3~5일)

4. DMS CDC: 변경 데이터 실시간 동기화
   - 풀 로드 이후 Source Oracle에서 발생하는 모든 변경(INSERT/UPDATE/DELETE)을
     트랜잭션 로그(Redo Log)에서 읽어 Target Aurora에 실시간 반영
   - Source DB는 계속 정상 운영 (다운타임 없음)

5. 앱 테스트: PostgreSQL 대상 기능/성능 테스트
   - 쿼리 결과 비교, 트랜잭션 정합성 검증
   - 성능 테스트 (쿼리 플랜이 Oracle과 다를 수 있음 → 인덱스 재설계 필요할 수 있음)

6. 컷오버: DNS 전환 (다운타임 < 30분)
   - CDC의 replication lag이 0에 수렴하는 것을 확인
   - 유지보수 윈도우(새벽 2~4시)에 앱 중지
   - 최종 CDC 동기화 → 앱의 DB 엔드포인트를 Aurora로 변경 → 앱 재시작
   - 문제 발생 시 엔드포인트를 Oracle로 롤백 (CDC 역방향 동기화 구성 시)
```

> **SCT(Schema Conversion Tool)**: Oracle, SQL Server 등의 스키마를 PostgreSQL, MySQL 등으로 자동 변환하는 AWS 도구
> **CDC(Change Data Capture)**: 원본 DB의 변경 사항을 실시간으로 캡처하여 대상 DB에 반영하는 기술
> **컷오버(Cutover)**: 기존 시스템에서 새 시스템으로 트래픽을 실제로 전환하는 시점

### 서버 마이그레이션 (Rehost)

```
CloudEndure Migration (현재 AWS MGN으로 전환):
  1. Agent 설치 → 실시간 블록 레벨 복제 (디스크의 모든 데이터를 바이트 단위로 복사)
  2. 테스트 전환 → 원본에 영향 없이 클라우드에서 부팅 테스트
  3. 실제 전환 (컷오버) → 수 분 내 완료, DNS 전환으로 트래픽 이동
```

---

## Phase 4: Optimization (2~3개월) — Rehost 후 반드시 수행

### Why: 왜 최적화가 필수인가

Rehost 직후에는 온프레미스와 동일한 사양(예: 8 CPU, 32GB)을 클라우드에서 사용하므로, 실제 사용률(예: CPU 15%)에 비해 과다 프로비저닝된 상태다. 클라우드는 사용량에 따라 과금되므로, Right-Sizing 없이 방치하면 불필요한 비용이 지속 발생한다.

| 항목 | 이전 | 최적화 후 | 절감 |
|------|------|----------|------|
| 인스턴스 타입 | m5.2xlarge 일괄 | Right-Sizing 적용 (Compute Optimizer 추천) | -30% |
| 구매 옵션 | On-Demand | RI 1년 + Spot 혼합 | -40% |
| DB | EC2 자체 관리 | RDS Multi-AZ (패치/백업 자동화) | 운영 비용 절감 (DBA 인건비) |
| 스토리지 | 전체 EBS gp2 | gp3(성능 동일, 20% 저렴) + S3 계층화 | -25% |

---

## 리스크 관리

| 리스크 | 확률 | 영향 | 완화 방안 |
|--------|------|------|----------|
| Oracle 호환성 문제 | 높음 | 높음 | Wave 1 전에 POC(Proof of Concept) 수행: 핵심 프로시저 10개를 먼저 변환하여 호환성 검증 |
| 전환 시 다운타임 | 중간 | 높음 | CDC 동기화로 다운타임 최소화, 롤백 절차를 사전 테스트 |
| 성능 저하 | 중간 | 중간 | 실 트래픽 규모의 부하 테스트 (JMeter/Gatling), 전환 후 2주 관찰 기간 |
| 일정 지연 | 높음 | 중간 | 전체 일정에 20% 버퍼 확보, 웨이브 우선순위 조정으로 핵심 시스템은 일정 사수 |

---

## 실무 팁

- Wave 0(기반 구축) 단계에서 랜딩존과 네트워크를 완벽히 설계해야 한다. 이 단계를 급하게 넘기면 이후 웨이브에서 보안/네트워크 문제가 반복적으로 발생한다. VPC CIDR, 서브넷 구조, IAM 정책은 나중에 변경하기 매우 어렵다.
- Oracle → Aurora PostgreSQL 전환 시 SCT의 자동 변환율은 약 80~90%이며, 나머지는 수동 변환이 필요하다. PL/SQL 프로시저가 많은 시스템일수록 전환 기간이 길어지므로 **조기에 POC를 수행**하라. POC 결과에 따라 전체 일정을 재조정해야 할 수 있다.
- Direct Connect 구축에는 4~8주가 소요될 수 있다(물리 회선 설치, 크로스 커넥트 작업 필요). 마이그레이션 초기(Wave 0 시작 시점)부터 신청하고, 구축 완료 전까지는 VPN으로 임시 연결하라.

---

## 참고문헌

- [AWS Prescriptive Guidance - Migration](https://docs.aws.amazon.com/prescriptive-guidance/latest/patterns/migration-pattern-list.html)
- [AWS Database Migration Service](https://docs.aws.amazon.com/dms/latest/userguide/Welcome.html)
- [AWS Schema Conversion Tool](https://docs.aws.amazon.com/SchemaConversionTool/latest/userguide/CHAP_Welcome.html)
- [AWS Direct Connect Getting Started](https://docs.aws.amazon.com/directconnect/latest/UserGuide/getting_started.html)
- [AWS Application Migration Service (MGN)](https://docs.aws.amazon.com/mgn/latest/ug/what-is-application-migration-service.html)
