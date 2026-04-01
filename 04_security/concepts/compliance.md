# 컴플라이언스와 감사

## 등장 배경

### 왜 규정 준수 프레임워크가 생겨났는가

IT 시스템이 개인정보, 금융 데이터, 의료 기록과 같은 민감한 정보를 다루게 되면서, 데이터 유출과 오남용 사고가 빈번해졌다. 각 사고에는 역사적 맥락이 있고, 이에 대응하여 규정이 만들어졌다.

- **GDPR(2018 시행)**: EU에서는 2010년대 초 Facebook-Cambridge Analytica 스캔들(8,700만 명의 개인정보가 정치적 목적으로 무단 사용)을 비롯한 대규모 개인정보 오남용 사건이 연이어 발생했다. EU는 이전의 Data Protection Directive(1995)가 인터넷 시대에 부적합하다고 판단하고, 개인정보에 대한 **데이터 주체의 권리**(접근, 삭제, 이동 등)를 법적으로 강제하는 GDPR(General Data Protection Regulation, 일반 데이터 보호 규정)을 제정했다.

- **HIPAA(1996 시행)**: 미국에서 의료 보험 기록이 전산화되면서, 환자의 의료 정보(PHI, Protected Health Information)가 보험회사, 병원, 제3자 사이에서 충분한 보호 없이 공유되는 문제가 발생했다. HIPAA(Health Insurance Portability and Accountability Act, 건강보험 이동성 및 책임법)는 PHI의 전자적 보호, 접근 통제, 감사 추적을 법적으로 의무화했다.

- **SOC 2(2010 도입)**: SaaS와 클라우드 서비스의 확산으로 기업들이 데이터 처리를 외부 업체에 위탁하는 사례가 급증했다. "이 서비스 업체가 우리 데이터를 안전하게 다루고 있는가?"를 검증할 표준이 필요해졌고, AICPA(미국공인회계사협회)가 SOC 2(System and Organization Controls 2) 프레임워크를 만들었다. SOC 2는 보안, 가용성, 처리무결성, 기밀성, 프라이버시의 5가지 TSC(Trust Services Criteria, 신뢰 서비스 기준)를 평가한다.

- **PCI DSS(2004 도입)**: 2000년대 초 대형 소매업체에서 수백만 건의 신용카드 정보가 유출되는 사고가 반복되었다. Visa, Mastercard 등 주요 카드사가 PCI SSC(Payment Card Industry Security Standards Council)를 설립하고, 카드 데이터 처리에 대한 12가지 보안 요구사항을 정의한 PCI DSS(Payment Card Industry Data Security Standard)를 발표했다.

## 1. 주요 규정/프레임워크 비교

| 프레임워크 | 관할 | 대상 | 핵심 요구사항 | 벌칙 |
|-----------|------|------|-------------|------|
| GDPR | EU | 개인정보 처리 기업 | 데이터 주체 권리, DPO(Data Protection Officer, 데이터 보호 책임자) 지정 | 매출 4% 또는 2천만 유로 |
| HIPAA | 미국 | 의료 데이터 처리 | PHI 보호, BAA(Business Associate Agreement, 업무 위탁 계약) 계약 | 최대 $1.5M/연 |
| SOC 2 | 국제 | SaaS/클라우드 기업 | TSC 5원칙 (보안/가용성/처리무결성/기밀성/프라이버시) | 감사 보고서 |
| ISO 27001 | 국제 | 전 산업 | ISMS(Information Security Management System, 정보보안 관리체계) 수립/운영/개선 | 인증 취소 |
| PCI DSS | 국제 | 카드 데이터 처리 | 12가지 요구사항 | 벌금 + 카드 처리 자격 박탈 |
| ISMS-P | 한국 | 정보통신서비스 제공자 | 관리체계 + 보호대책 + 개인정보 | 과태료 3천만원 |

## 2. GDPR 핵심 요구사항

| 요구사항 | AWS 구현 방법 |
|---------|-------------|
| 데이터 처리 동의 | Cognito + 앱 레벨 동의 관리 |
| 데이터 접근/삭제 권리 | DynamoDB TTL, S3 Lifecycle, 앱 API |
| 데이터 이동성 | API로 데이터 내보내기 기능 |
| 72시간 내 위반 통보 | GuardDuty + EventBridge + SNS 알림 |
| 데이터 거주지(Data Residency) | 특정 리전에 데이터 제한 (SCP로 리전 외 리소스 생성 차단) |
| DPO 지정 | 조직 내 DPO 선임 (기술 외) |
| 개인정보 영향 평가 (DPIA) | Macie(S3 내 개인정보를 ML로 자동 탐지하는 서비스)로 개인정보 자동 탐지 |

## 3. 감사 로그 체계

왜 감사 로그가 필요한가: 보안 사고 발생 시 "누가, 언제, 무엇을 했는가"를 재구성할 수 없으면 원인 파악과 법적 대응이 불가능하다. 또한 대부분의 규정(GDPR, HIPAA, PCI DSS)이 감사 로그의 수집, 보호, 보관을 의무화하고 있다.

```
[CloudTrail]          [VPC Flow Logs]       [Config]
  API 호출 기록         네트워크 트래픽        리소스 변경 이력
  누가/언제/무엇을       소스/목적지 IP         무엇이/어떻게 변경
      │                    │                    │
      └────────┬───────────┴────────────────────┘
               ▼
         [S3 버킷 (중앙 로그)]
         (별도 계정, 변경 불가 설정)
               │
          ┌────┼────┐
          ▼    ▼    ▼
       [Athena] [CloudWatch] [SIEM]
       (쿼리)   (알림)        (분석)
```

- **CloudTrail**: AWS 계정의 모든 API 호출을 기록한다. "누가(사용자/역할), 언제(타임스탬프), 무엇을(API 액션), 어디서(소스 IP)" 정보를 포함한다.
- **VPC Flow Logs**: VPC 내 네트워크 인터페이스를 통과하는 트래픽의 메타데이터(소스/목적지 IP, 포트, 프로토콜, 바이트 수, 허용/거부)를 기록한다.
- **Config**: AWS 리소스의 설정 변경 이력을 추적한다. "이 Security Group의 인바운드 규칙이 언제, 누구에 의해, 어떻게 변경되었는가"를 확인할 수 있다.

### CloudTrail 설정 모범 사례

| 설정 | 권장값 | 이유 |
|------|--------|------|
| 전 리전 활성화 | 필수 | 사용하지 않는 리전에서의 비인가 활동 탐지 |
| S3 로그 무결성 | 로그 파일 검증 활성화 | 로그 변조 탐지 (SHA-256 해시로 검증) |
| 로그 암호화 | KMS (CMK) | 규제 요건, 접근 감사 |
| 보관 기간 | 최소 1년 (규제에 따라 7년) | 컴플라이언스 요건 |
| 별도 계정 저장 | Log Archive 계정 | 로그 격리, 삭제 방지 |

## 4. Config Rules 기반 자동 감사

Config Rules는 AWS 리소스의 설정이 사전 정의된 규칙을 준수하는지 자동으로 평가한다. 이는 수동 감사의 한계(시간 소요, 누락 위험)를 해결하기 위해 등장했다.

```
[리소스 변경] → [AWS Config] → [Config Rules 평가]
                                     │
                    ┌───────────┬─────┘
                    ▼           ▼
              Compliant    Non-Compliant
                              │
                    ┌─────────┼─────────┐
                    ▼         ▼         ▼
               알림 전송   자동 교정   대시보드
              (SNS/Slack) (SSM/Lambda) (Security Hub)
```

### 자주 사용하는 Config Rules

| 규칙 | 검사 항목 |
|------|----------|
| s3-bucket-public-read-prohibited | S3 퍼블릭 읽기 차단 |
| encrypted-volumes | EBS 볼륨 암호화 확인 |
| iam-root-access-key-check | Root Access Key 미존재 확인 |
| rds-multi-az-support | RDS Multi-AZ 활성화 확인 |
| cloudtrail-enabled | CloudTrail 활성화 확인 |
| vpc-flow-logs-enabled | VPC Flow Logs 활성화 확인 |
| iam-password-policy | IAM 비밀번호 정책 준수 확인 |

## 5. Security Hub 통합 관리

Security Hub는 여러 보안 서비스의 발견 사항(findings)을 중앙에서 집계하고, 보안 표준 대비 준수 점수를 제공하는 대시보드 서비스다.

```
┌── Security Hub (중앙 보안 대시보드) ──────────┐
│                                              │
│  데이터 소스:                                 │
│  ├── GuardDuty (위협 탐지)                   │
│  ├── Inspector (취약점 스캐닝)                │
│  ├── Macie (개인정보 탐지)                   │
│  ├── Config Rules (설정 감사)                │
│  ├── Firewall Manager (방화벽 관리)          │
│  └── 서드파티 (Prowler, Qualys 등)           │
│                                              │
│  보안 표준:                                   │
│  ├── AWS Foundational Security Best Practices│
│  ├── CIS AWS Foundations Benchmark           │
│  └── PCI DSS                                │
│                                              │
│  출력: 보안 점수, 발견 사항, 자동 대응         │
└──────────────────────────────────────────────┘
```

- **CIS Benchmark**: CIS(Center for Internet Security)가 발표하는 AWS 환경의 보안 설정 표준이다. 약 50개 이상의 검사 항목을 포함한다.

## 6. 컴플라이언스 자동화 파이프라인

```
[코드 커밋] → [SAST/SCA 스캐닝] → [컨테이너 스캐닝]
                                        │
                                        ▼
[배포] → [Config Rules 평가] → [Security Hub 집계]
                                        │
                                        ▼
                              [Audit Manager 증거 수집]
                                        │
                                        ▼
                              [컴플라이언스 보고서 생성]
```

- **SAST(Static Application Security Testing)**: 소스 코드를 분석하여 보안 취약점을 탐지한다.
- **SCA(Software Composition Analysis)**: 오픈소스 라이브러리의 알려진 취약점(CVE)을 탐지한다.
- **Audit Manager**: AWS 리소스의 사용 증거를 자동 수집하여 감사 보고서를 생성하는 서비스다.

## 7. 규정별 AWS 서비스 매핑

| 요구사항 | GDPR | HIPAA | PCI DSS | AWS 서비스 |
|---------|------|-------|---------|-----------|
| 접근 통제 | O | O | O | IAM, MFA, SCP |
| 데이터 암호화 | O | O | O | KMS, ACM |
| 로깅/감사 | O | O | O | CloudTrail, Config |
| 위협 탐지 | O | O | O | GuardDuty, Inspector |
| 개인정보 탐지 | O | O | X | Macie |
| 네트워크 보안 | O | O | O | VPC, WAF, Shield |
| 증거 수집 | O | O | O | Audit Manager |
| 규정 준수 보고서 | O | O | O | Artifact |

## 8. 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 감사 로그 | CloudTrail | Cloud Audit Logs | Activity Log |
| 설정 감사 | Config | Security Command Center | Azure Policy |
| 보안 대시보드 | Security Hub | Security Command Center | Microsoft Defender for Cloud |
| 개인정보 탐지 | Macie | DLP API | Purview Information Protection |
| 증거 수집 | Audit Manager | Assured Workloads | Compliance Manager |
| 규정 보고서 | Artifact | Compliance Reports Manager | Trust Center |

## 주의사항

- **CloudTrail 비용**: 관리 이벤트는 첫 번째 Trail 무료, 데이터 이벤트(S3 객체 접근 등)는 100,000건당 $0.10. 대규모 환경에서는 데이터 이벤트 로깅 범위를 선별적으로 설정해야 한다.
- **Config Rules 비용**: 규칙 평가 1건당 $0.001. 변경이 잦은 리소스가 많으면 비용 누적 주의. 주기적 평가(Periodic)보다 변경 트리거(Change-triggered)가 비용 효율적이다.
- **ISMS-P 인증**: 한국 정보통신서비스 제공자 의무 인증. AWS Korea 리전에 대한 ISMS 인증서는 AWS Artifact에서 확인 가능하다.

---

## 참고문헌 (References)

- [AWS Compliance 프로그램](https://aws.amazon.com/compliance/programs/)
- [GDPR 공식 사이트](https://gdpr.eu/)
- [GDPR 제정 배경 - European Commission](https://commission.europa.eu/law/law-topic/data-protection_en)
- [HIPAA 공식 사이트 - HHS.gov](https://www.hhs.gov/hipaa/index.html)
- [SOC 2 - AICPA](https://www.aicpa.org/resources/landing/system-and-organization-controls-soc-suite-of-services)
- [PCI DSS - PCI Security Standards Council](https://www.pcisecuritystandards.org/)
- [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework)
- [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks)
- [한국인터넷진흥원 ISMS-P](https://isms.kisa.or.kr/)
