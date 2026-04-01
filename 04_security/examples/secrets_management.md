# 시크릿 관리 체계 구축 예제

## 등장 배경

소프트웨어 개발 초기에는 데이터베이스 비밀번호, API 키 등의 비밀값(Secret)을 소스 코드나 설정 파일에 직접 포함하는 것이 일반적이었다. Git과 같은 분산 버전 관리 시스템이 보편화되고 GitHub와 같은 공개 리포지토리가 활성화되면서, 이 관행은 심각한 보안 위협이 되었다.

GitGuardian의 "State of Secrets Sprawl 2023" 보고서에 따르면, 2022년 한 해 동안 공개 GitHub 리포지토리에서 **1,000만 건 이상의 시크릿이 노출**되었으며, 이는 전년 대비 67% 증가한 수치다. 노출된 시크릿의 유형으로는 AWS Access Key, GCP Service Account Key, 데이터베이스 자격증명 등이 포함된다.

Git의 설계 특성상 한 번 커밋된 시크릿은 이력에 영구 보존되며, 단순히 파일을 삭제해도 Git 히스토리에서 복구가 가능하다. 이러한 위험을 근본적으로 해결하기 위해 **시크릿을 코드와 완전히 분리하고, 중앙 관리 시스템에서 런타임에 주입하는 방식**이 표준이 되었다.

## 1. 시크릿 관리가 필요한 이유

```
잘못된 사례:
  소스 코드에 DB 비밀번호 하드코딩
  → Git 커밋 이력에 영구 보존
  → GitHub Public 리포에 노출 → 수분 내 공격 시작
  → AWS 키 유출 시 공격자의 첫 API 호출까지 평균 수분~수십 분
     (GitGuardian, 2023 및 Mandiant 분석 보고서)
     (실제 사례: 2019년 Capital One 사건에서 유출된 자격증명이 수 시간 내 악용)

올바른 사례:
  비밀값을 중앙 시크릿 관리 시스템에 저장
  → 애플리케이션은 런타임에 시크릿을 주입받음
  → 자동 로테이션으로 유출 시 피해 최소화
  → 접근 로그로 누가 언제 접근했는지 감사
```

## 2. 전체 아키텍처

```
┌─── 시크릿 저장소 ──────────────────────────────────┐
│                                                    │
│  [AWS Secrets Manager]     [SSM Parameter Store]   │
│  (DB 자격증명, API 키)     (설정값, 환경변수)       │
│         │                        │                 │
│         └──── KMS CMK 암호화 ────┘                 │
│                                                    │
└────────────────────┬───────────────────────────────┘
                     │
        ┌────────────┼────────────┐
        ▼            ▼            ▼
   [EC2/ECS]    [Lambda]     [EKS]
   IAM Role     IAM Role     IRSA + ESO
   → SDK 호출   → SDK 호출   → K8s Secret 동기화
```

- **Secrets Manager**: DB 자격증명, API 키 등 민감한 시크릿을 저장하고, 자동 로테이션을 지원하는 관리형 서비스다.
- **SSM Parameter Store**: 설정값, 환경변수, 시크릿을 키-값 형태로 저장하는 서비스다. SecureString 타입은 KMS로 암호화된다.
- **IRSA(IAM Roles for Service Accounts)**: Kubernetes의 ServiceAccount에 IAM Role을 매핑하여 Pod별로 최소 권한을 부여하는 EKS 기능이다.
- **ESO(External Secrets Operator)**: Kubernetes 외부의 시크릿 저장소(Secrets Manager, SSM 등)를 K8s Secret으로 자동 동기화하는 오픈소스 오퍼레이터다.

## 3. 시크릿 관리 도구 비교

| 항목 | Secrets Manager | SSM Parameter Store | HashiCorp Vault |
|------|----------------|--------------------| ---------------|
| 자동 로테이션 | O (Lambda 기반) | X | O (동적 시크릿) |
| 교차 리전 복제 | O | X | O (Replication) |
| 비용 | $0.40/시크릿/월 | Standard: 무료 | 자체 운영 비용 |
| RDS 네이티브 연동 | O | X | 플러그인 |
| 동적 시크릿 | X | X | O (수명 제한 자격증명) |
| 멀티 클라우드 | X | X | O |
| 버전 관리 | O | O | O |

- **동적 시크릿(Dynamic Secrets)**: HashiCorp Vault의 고유 기능으로, 요청 시점에 DB 자격증명을 즉시 생성하고 일정 시간 후 자동 삭제한다. 정적 시크릿과 달리 유출되어도 TTL(수명) 후 자동 만료되므로 피해가 제한된다.

## 4. 자동 로테이션 구현

### Secrets Manager + RDS 자동 로테이션

자동 로테이션(Automatic Rotation)이 중요한 이유: 시크릿이 유출되었지만 아직 탐지하지 못한 상태에서도, 주기적 로테이션이 진행되면 유출된 시크릿이 자동으로 무효화되어 피해 기간을 제한한다.

```
[Secrets Manager]
      │
      ├── 1. 로테이션 Lambda 트리거 (30일 주기)
      │
      ▼
[Lambda: 로테이션 함수]
      │
      ├── 2. createSecret: 새 비밀번호 생성 (AWSPENDING 레이블 부여)
      ├── 3. setSecret: RDS에 새 비밀번호 적용 (ALTER USER 실행)
      ├── 4. testSecret: 새 비밀번호로 연결 테스트 (실패 시 롤백)
      └── 5. finishSecret: 새 버전을 AWSCURRENT로 승격
              │
              ▼
         [애플리케이션]
         다음 시크릿 조회 시 새 비밀번호 획득
         (SDK 캐시 TTL에 따라 자동 전환)
```

### 교대 사용자 로테이션 (Alternating Users)

단일 사용자 로테이션은 비밀번호를 변경하는 순간 기존 연결이 끊길 수 있다. 교대 사용자 방식은 이 문제를 해결한다.

```
사용자 A (AWSCURRENT)  ←── 현재 사용 중
사용자 B (AWSPREVIOUS)  ←── 이전 사용자

로테이션 시:
  1. 사용자 B의 비밀번호 변경
  2. 사용자 B를 AWSCURRENT로 승격
  3. 사용자 A를 AWSPREVIOUS로 전환

장점: 로테이션 중 다운타임 없음
     (항상 하나의 유효한 자격증명 존재)
```

## 5. Kubernetes 시크릿 연동

### External Secrets Operator (ESO)

```
┌─── AWS ──────────────┐     ┌─── Kubernetes ──────────┐
│                      │     │                         │
│  [Secrets Manager]   │     │  [External Secrets      │
│  "prod/db/password"  │←────│   Operator]             │
│                      │     │       │                 │
│  [SSM Parameter]     │     │       ▼                 │
│  "/app/config"       │←────│  [K8s Secret 자동 생성] │
│                      │     │  "db-secret"            │
└──────────────────────┘     │       │                 │
                             │       ▼                 │
                             │  [Pod에 마운트]          │
                             │  환경변수 또는 파일      │
                             └─────────────────────────┘
```

ESO는 주기적으로(기본 1시간) AWS Secrets Manager를 폴링하여 변경 사항을 K8s Secret에 반영한다. 이를 통해 시크릿 로테이션 시 Pod가 자동으로 새 시크릿을 받을 수 있다.

### IRSA (IAM Roles for Service Accounts)

```
[K8s ServiceAccount]
      │
      ├── annotation: eks.amazonaws.com/role-arn
      │   (이 ServiceAccount를 사용하는 Pod에 IAM Role 부여)
      │
      ▼
[IAM Role] ← Secrets Manager 접근 정책
      │
      ▼
[Pod] → IAM Role의 임시 자격증명으로 시크릿 조회
        (OIDC를 통해 K8s ServiceAccount 토큰을 IAM 토큰으로 교환)

장점: Pod별 최소 권한 부여, Access Key 불필요
```

## 6. CI/CD 파이프라인 시크릿

```
┌─── 빌드/배포 파이프라인 ──────────────────────┐
│                                              │
│  [CodeBuild]                                 │
│    │                                         │
│    ├── 빌드 시 시크릿 주입 (환경변수)          │
│    │   buildspec.yml:                        │
│    │     env:                                │
│    │       secrets-manager:                  │
│    │         DB_PASSWORD: prod/db:password    │
│    │                                         │
│    ├── 이미지에 시크릿 포함 금지              │
│    │   (.dockerignore에 .env 추가)           │
│    │                                         │
│    └── git-secrets로 커밋 전 시크릿 스캔      │
│                                              │
└──────────────────────────────────────────────┘
```

## 7. 시크릿 관리 모범 사례

| 원칙 | 구현 방법 |
|------|----------|
| 하드코딩 절대 금지 | 코드/설정에 비밀값 직접 포함 금지 |
| 자동 로테이션 | 30~90일 주기 자동 교체 |
| 최소 접근 | IAM Role로 필요한 시크릿만 접근 허용 |
| 감사 추적 | CloudTrail로 시크릿 접근 기록 |
| 유출 대응 | 유출 탐지 시 즉시 로테이션 + 영향 분석 |
| 환경 분리 | dev/staging/prod 시크릿 완전 분리 |
| 암호화 | KMS CMK로 시크릿 암호화 |
| 캐싱 | SDK 캐시 활용 (API 호출 최소화, 비용 절감) |

## 8. 유출 사고 대응 절차

```
1. 탐지: GitHub Secret Scanning, GuardDuty, CloudTrail
     │   (GitHub는 공개 리포에 노출된 AWS 키를 자동 탐지하여 AWS에 통보)
     │
2. 즉시 로테이션: 유출된 시크릿 즉시 교체
     │   (Secrets Manager API 또는 콘솔에서 즉시 로테이션 트리거)
     │
3. 영향 분석: CloudTrail에서 유출 키 사용 이력 확인
     │   (해당 Access Key로 수행된 모든 API 호출 조회)
     │
4. 격리: 침해 리소스 격리, 비인가 접근 차단
     │
5. 근본 원인: 유출 경로 파악 (코드? 로그? 스크린샷?)
     │
6. 재발 방지: git-secrets 훅, 시크릿 스캔 CI 통합
```

## 9. 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 시크릿 관리 | Secrets Manager | Secret Manager | Key Vault Secrets |
| 설정 파라미터 | SSM Parameter Store | Runtime Configurator | App Configuration |
| 자동 로테이션 | Lambda 기반 | Cloud Functions 기반 | Managed Rotation |
| K8s 연동 | IRSA + ESO | Workload Identity + ESO | Pod Identity + ESO |

## 주의사항

- **Secrets Manager 비용**: 시크릿당 $0.40/월 + API 호출 $0.05/10,000건. 소규모 환경에서는 SSM Parameter Store SecureString(무료)이 비용 효율적이다.
- **캐시 설정**: AWS SDK의 시크릿 캐시 TTL을 적절히 설정해야 한다 (기본 300초). 캐시 TTL이 로테이션 주기보다 길면 로테이션 후에도 이전 시크릿을 계속 사용하여 인증 실패가 발생할 수 있다.
- **git-secrets 사전 커밋 훅**: 모든 개발자 환경에 git-secrets 또는 pre-commit 훅을 설치하여 커밋 단계에서 시크릿 유출을 차단해야 한다. CI에서도 추가로 스캔하여 이중 방어를 구성한다.

---

## 참고문헌 (References)

- [AWS Secrets Manager 공식 문서](https://docs.aws.amazon.com/secretsmanager/latest/userguide/)
- [HashiCorp Vault 공식 문서](https://developer.hashicorp.com/vault/docs)
- [External Secrets Operator 문서](https://external-secrets.io/)
- [Google Cloud Secret Manager 문서](https://cloud.google.com/secret-manager/docs)
- [OWASP - Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [GitGuardian - State of Secrets Sprawl 2023](https://www.gitguardian.com/state-of-secrets-sprawl-report-2023) — 공개 리포 시크릿 노출 통계 출처
