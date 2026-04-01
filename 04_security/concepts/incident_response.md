# 침해사고 대응 (Incident Response)

## 등장 배경

초기 IT 보안은 "방어"에 집중했다. 방화벽을 세우고, 안티바이러스를 설치하면 공격을 막을 수 있다고 생각했다. 그러나 2010년대 들어 APT(Advanced Persistent Threat, 지능형 지속 위협) 공격, 제로데이 취약점, 내부자 위협 등으로 **"침해를 100% 막는 것은 불가능하다"**는 인식이 확산되었다.

IBM의 "Cost of a Data Breach Report 2023"에 따르면, 침해 사고의 평균 탐지 시간(MTTD)은 약 204일, 평균 억제 시간은 73일이다. 즉, 공격자가 평균 약 9개월 동안 시스템 내부에 머무른다. 이 시간이 길어질수록 피해는 기하급수적으로 증가한다 — 200일 이내에 탐지한 사고의 평균 비용은 374만 달러인 반면, 200일 이후 탐지한 사고는 469만 달러였다 (IBM, 2023).

이러한 현실에서 NIST(National Institute of Standards and Technology, 미국 국립표준기술연구소)는 SP 800-61 문서를 통해 **침해는 발생할 수 있다는 전제 하에, 신속히 탐지하고 피해를 최소화하는 체계적 대응 프레임워크**를 정의했다.

## 1. NIST 인시던트 대응 프레임워크: 왜 이 단계 순서인가

각 단계는 이전 단계의 출력을 입력으로 사용하므로 순서가 중요하다. 격리 없이 제거를 시도하면 공격자가 다른 시스템으로 이동하고, 증거 확보 없이 복구하면 근본 원인을 파악할 수 없다.

```
┌──────┐  ┌──────┐  ┌──────┐  ┌──────┐  ┌──────┐  ┌──────┐  ┌──────────┐
│ 준비 │→→│ 탐지 │→→│ 분석 │→→│ 격리 │→→│ 제거 │→→│ 복구 │→→│ 사후분석 │
└──────┘  └──────┘  └──────┘  └──────┘  └──────┘  └──────┘  └──────────┘
                                                                   │
                         ← ← ← 피드백 루프 ← ← ← ← ← ← ← ← ← ←┘
```

피드백 루프가 존재하는 이유: 사후 분석에서 도출된 교훈(Lessons Learned)을 준비 단계에 반영하여 탐지 규칙을 강화하고, Runbook(사고 대응 절차서)을 업데이트하여 다음 사고에 더 빠르게 대응하기 위해서다.

## 2. 단계별 활동과 AWS 서비스

| 단계 | 핵심 활동 | AWS 서비스 |
|------|----------|-----------|
| **준비** | 로깅 활성화, Runbook 작성, 훈련 | CloudTrail, Config, GuardDuty |
| **탐지** | 비정상 행위 자동 탐지 | GuardDuty, Security Hub, CloudWatch |
| **분석** | 공격 경로, 영향 범위 파악 | Detective, Athena, CloudTrail Insights |
| **격리** | 침해 리소스 네트워크/권한 격리 | SG 교체, IAM Deny, SCP |
| **제거** | 백도어 제거, 키 재발급 | SSM, IAM, Lambda |
| **복구** | 검증된 백업에서 복원 | Backup, 스냅샷, ASG |
| **사후분석** | RCA(Root Cause Analysis, 근본 원인 분석), Runbook 갱신, 재발 방지 | 문서화, 프로세스 개선 |

## 3. GuardDuty 위협 탐지

GuardDuty는 AWS 계정의 여러 데이터 소스를 머신러닝과 위협 인텔리전스로 분석하여 비정상 행위를 자동 탐지하는 관리형 서비스다.

```
데이터 소스:
  [CloudTrail 로그] + [VPC Flow Logs] + [DNS 로그]
  + [S3 Data Events] + [EKS Audit Logs]
        │
        ▼
  [GuardDuty ML 엔진]
  (정상 행위 패턴을 학습하고, 이탈하는 행위를 탐지)
        │
        ▼
  Finding (위협 발견)
  ├── Severity: Low (1~3.9) / Medium (4~6.9) / High (7~8.9)
  ├── Type: Recon, UnauthorizedAccess, CryptoCurrency 등
  └── Detail: 소스 IP, 대상 리소스, 행위 설명
        │
        ▼
  [EventBridge] → [Lambda 자동 대응] / [SNS 알림]
```

### 주요 탐지 유형

| 카테고리 | 예시 | 심각도 |
|---------|------|--------|
| 정찰 | 비정상적 API 호출 패턴 | Low~Medium |
| 비인가 접근 | 알 수 없는 IP에서 콘솔 로그인 | Medium~High |
| 암호화폐 채굴 | EC2에서 비트코인 채굴 행위 | High |
| 데이터 유출 | S3 버킷 대량 다운로드 | High |
| IAM 침해 | 유출된 자격증명 사용 | High |

## 4. 격리 (Containment) 상세

격리의 목적은 **침해가 확산되는 것을 차단하면서, 동시에 포렌식 증거를 보존**하는 것이다. 따라서 "삭제"가 아닌 "격리"가 핵심이다.

### EC2 인스턴스 격리

```
1. 포렌식용 증거 확보 (격리 전 반드시 먼저 수행)
   └── EBS 스냅샷 생성 (볼륨 상태 보존)
   └── 메모리 덤프 (SSM Run Command로 수행, 가능 시)

2. 네트워크 격리
   └── Security Group을 "격리용 SG"로 교체
       인바운드: 포렌식 전용 IP만 허용 (SSH 22번 포트)
       아웃바운드: 전체 차단 (C2 서버 통신 차단)
       ※ C2(Command & Control): 공격자가 침해된 시스템을 원격 제어하는 서버

3. Auto Scaling에서 분리
   └── ASG에서 인스턴스 분리 (Detach)
   └── 자동 종료 방지 설정 (인스턴스가 삭제되면 증거가 사라지므로)

4. 태그 부여
   └── "Incident: INC-2024-001" 태그로 추적
```

### IAM 자격증명 격리

```
1. Access Key 비활성화 (삭제가 아닌 비활성화 → 포렌식 조사 시 키 식별 필요)
2. 인라인 Deny-All 정책 부착 (모든 작업을 명시적으로 거부)
3. 활성 세션 무효화
   → IAM Role: aws:TokenIssueTime 조건으로 특정 시간 이전 발급된 세션 토큰 거부
   → IAM User: 비밀번호 변경 + MFA 리셋
4. 새 자격증명 발급 (기존 것은 비활성화 상태로 유지하여 포렌식에 활용)
```

## 5. 포렌식 (Digital Forensics)

디지털 포렌식(Digital Forensics)은 침해 사고의 증거를 수집, 보존, 분석하여 공격 경로와 영향 범위를 파악하는 과정이다. 클라우드 환경에서는 **별도의 포렌식 전용 계정**에서 분석을 수행하여, 침해 계정의 추가 오염을 방지한다.

```
포렌식 전용 계정에서 분석 수행

[침해 계정]                    [포렌식 계정]
  │                               │
  EBS 스냅샷 ──공유──→ 스냅샷에서 볼륨 생성
                                  │
                           격리된 EC2에 연결
                                  │
                           분석 도구로 조사
                           (Volatility, Autopsy)
```

EBS 스냅샷 교차 계정 공유 메커니즘: 침해 계정에서 EBS 스냅샷을 생성한 후, 스냅샷의 권한 설정에서 포렌식 계정의 AWS 계정 ID를 추가한다. 포렌식 계정에서는 공유받은 스냅샷 ID를 지정하여 새 EBS 볼륨을 생성하고, 이를 격리된 EC2 인스턴스에 연결하여 분석한다. 이 과정에서 원본 볼륨은 전혀 수정되지 않는다.

### 수집해야 할 증거

| 증거 유형 | 소스 | 보존 방법 |
|----------|------|----------|
| API 호출 기록 | CloudTrail | S3 (무결성 검증 활성화) |
| 네트워크 로그 | VPC Flow Logs | S3/CloudWatch |
| 디스크 이미지 | EBS 스냅샷 | 포렌식 계정에 복사 |
| 메모리 덤프 | EC2 (SSM Run Command) | S3에 업로드 |
| 애플리케이션 로그 | CloudWatch Logs | S3 Export |
| DNS 쿼리 | Route 53 Query Logs | CloudWatch |

## 6. SecurityHub 자동 대응

```
[GuardDuty Finding]
      │
      ▼
[EventBridge Rule] (Finding Type + Severity 매칭)
      │
      ▼
[Step Functions Workflow]
  ├── 1. SNS로 보안팀 알림
  ├── 2. 침해 EC2 SG 교체 (Lambda)
  ├── 3. IAM Key 비활성화 (Lambda)
  ├── 4. EBS 스냅샷 생성 (Lambda)
  └── 5. Slack/PagerDuty 노티
```

### 자동 대응 시 주의사항

| 주의 | 설명 |
|------|------|
| 오탐 대응 | 자동 격리 전 Low/Medium은 수동 검증 필수. 오탐으로 정상 서비스를 격리하면 장애 발생 |
| 증거 보존 | 격리 전 반드시 스냅샷/로그 확보. 격리 후에는 네트워크가 차단되어 원격 증거 수집이 어려움 |
| 비즈니스 영향 | 프로덕션 리소스 자동 격리 시 서비스 영향 평가 필수 |
| 에스컬레이션 | High severity는 즉시 보안팀 호출 (PagerDuty, Slack 연동) |

## 7. 사후 분석 (Post-Incident Review)

| 항목 | 내용 |
|------|------|
| 타임라인 | 최초 침해 ~ 탐지 ~ 격리 ~ 복구 시간 정리 |
| 근본 원인 | 5-Why 분석으로 근본 원인 도출 (예: 왜 키가 유출되었나 → 왜 하드코딩했나 → 왜 시크릿 관리 도구를 안 썼나) |
| 영향 범위 | 침해된 리소스, 데이터, 사용자 범위 |
| 개선 조치 | 탐지 규칙 강화, 접근 통제 개선, Runbook 업데이트 |
| 지표 | MTTD (평균 탐지 시간), MTTR (평균 복구 시간) |

## 8. 업계 벤치마크 지표

| 지표 | 업계 평균 (2023) | 우수 기업 목표 |
|------|----------------|--------------|
| MTTD (평균 탐지 시간) | 약 204일 | < 24시간 |
| MTTR (평균 복구 시간) | 약 73일 | < 4시간 |
| 침해 비용 | 약 $4.45M/건 | - |

출처: IBM "Cost of a Data Breach Report 2023". 이 보고서는 16개국 553개 조직의 실제 침해 사고를 분석한 연간 보고서로, 보안 업계에서 가장 널리 인용되는 벤치마크 중 하나다.

- **MTTD(Mean Time To Detect)**: 침해가 발생한 시점부터 탐지한 시점까지의 평균 시간이다.
- **MTTR(Mean Time To Recover)**: 침해를 탐지한 시점부터 완전히 복구한 시점까지의 평균 시간이다.

## 주의사항

- **증거 보존 우선**: 격리 전에 반드시 EBS 스냅샷과 메모리 덤프를 확보해야 한다. 인스턴스를 종료하면 메모리 내 포렌식 증거(실행 중인 프로세스, 네트워크 연결, 복호화된 데이터)가 영구 소멸된다.
- **자동 대응 범위**: Low/Medium severity는 알림만, High severity만 자동 격리하는 것이 오탐으로 인한 서비스 장애를 방지하는 안전한 접근이다.
- **Runbook 사전 작성**: 주요 시나리오(IAM 키 유출, EC2 침해, S3 버킷 노출)별 Runbook을 사전 작성하고 분기별 모의 훈련을 실시해야 한다. 사고 발생 후에 절차를 만들면 대응이 지연된다.

---

## 참고문헌 (References)

- [AWS 침해사고 대응 가이드](https://docs.aws.amazon.com/whitepapers/latest/aws-security-incident-response-guide/welcome.html)
- [NIST SP 800-61 Rev.2 - Computer Security Incident Handling Guide](https://csrc.nist.gov/publications/detail/sp/800-61/rev-2/final)
- [Google SRE Book - Incident Management](https://sre.google/sre-book/managing-incidents/)
- [AWS GuardDuty 공식 문서](https://docs.aws.amazon.com/guardduty/latest/ug/)
- [IBM Cost of a Data Breach Report 2023](https://www.ibm.com/reports/data-breach) — MTTD 204일, MTTR 73일, 평균 비용 $4.45M 등의 수치 출처
