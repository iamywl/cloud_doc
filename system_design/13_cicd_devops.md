# CI/CD와 DevOps

## 1. 핵심 개념

### DevOps란?
개발(Development)과 운영(Operations)을 통합하여 소프트웨어 개발과 배포의 속도와 안정성을 동시에 향상시키는 문화/실천 방식이다.

### CI/CD 파이프라인

```
CI (Continuous Integration - 지속적 통합)
  코드 커밋 → 자동 빌드 → 자동 테스트 → 병합

CD (Continuous Delivery - 지속적 전달)
  CI + 스테이징 배포 → 수동 승인 → 프로덕션 배포

CD (Continuous Deployment - 지속적 배포)
  CI + 자동 프로덕션 배포 (수동 승인 없음)

전체 파이프라인:
[코드 Push] → [빌드] → [단위테스트] → [통합테스트]
     → [보안 스캔] → [스테이징 배포] → [E2E 테스트]
     → [승인] → [프로덕션 배포] → [모니터링]
```

### CI/CD 도구

| 도구 | 유형 | 특징 |
|------|------|------|
| Jenkins | 자체 호스팅 | 플러그인 풍부, 높은 자유도 |
| GitHub Actions | SaaS (GitHub) | GitHub 통합, YAML 기반 |
| GitLab CI | SaaS/자체 호스팅 | GitLab 통합, 올인원 |
| AWS CodePipeline | SaaS (AWS) | AWS 서비스 연동 최적화 |
| ArgoCD | 자체 호스팅 | K8s GitOps 배포 |

### Infrastructure as Code (IaC)

```
인프라를 코드로 정의하고 버전 관리하는 방식

도구:
  - Terraform: 멀티 클라우드 지원, 선언적 인프라 정의
  - AWS CloudFormation: AWS 전용, JSON/YAML 템플릿
  - Ansible: 설정 관리, 에이전트리스(SSH)
  - Pulumi: 일반 프로그래밍 언어로 인프라 정의

장점:
  - 인프라 변경 이력 추적 (Git)
  - 환경 일관성 보장 (개발=스테이징=프로덕션)
  - 재현 가능한 인프라 (재해 복구 시 빠른 재구축)
  - 코드 리뷰를 통한 인프라 변경 검증
```

### GitOps

```
Git을 Single Source of Truth로 사용하는 운영 모델

[Git 저장소 (선언적 상태)]
         ↓
[ArgoCD / Flux (동기화)]
         ↓
[Kubernetes 클러스터 (실제 상태)]

원칙:
  1. 모든 시스템 상태는 Git에 선언적으로 정의
  2. 변경은 Git PR/MR을 통해서만 수행
  3. 에이전트가 Git 상태와 실제 상태를 자동 동기화
  4. 차이 발생 시 자동 감지 및 알림
```

### 배포 전략 상세

```
1. 롤링 배포 (Rolling Deployment)
   [v1][v1][v1] → [v2][v1][v1] → [v2][v2][v1] → [v2][v2][v2]
   장점: 리소스 효율적, 무중단
   단점: 배포 중 버전 혼재

2. Blue/Green 배포
   [Blue: v1 (현재)] ← 트래픽
   [Green: v2 (준비)]
         ↓ 전환
   [Blue: v1 (대기)]
   [Green: v2 (현재)] ← 트래픽
   장점: 즉시 롤백 가능
   단점: 2배 리소스 필요

3. Canary 배포
   [v1: 95%] [v2: 5%]
   → [v1: 80%] [v2: 20%]
   → [v1: 50%] [v2: 50%]
   → [v2: 100%]
   장점: 위험 최소화, 점진적 검증
   단점: 구현 복잡, 라우팅 제어 필요

4. Feature Flag
   코드 내에서 기능을 플래그로 제어
   배포와 릴리즈를 분리
   A/B 테스트에도 활용
```

---

## 2. 서술형 예제 문제

### 문제 1
> CI/CD 파이프라인의 각 단계를 설명하고, 안정적인 프로덕션 배포를 위한 파이프라인을 설계하시오.

### 모범 답안

**1. CI/CD 파이프라인의 각 단계**

**(1) 소스 단계 (Source)**
- 개발자가 Git 저장소에 코드를 Push하면 파이프라인이 자동 트리거된다
- Feature 브랜치 → PR → 코드 리뷰 → Main 브랜치 병합의 워크플로우를 따른다

**(2) 빌드 단계 (Build)**
- 소스 코드를 컴파일하고 의존성을 설치한다
- Docker 이미지를 빌드하고 ECR(이미지 레지스트리)에 푸시한다
- 빌드 번호/Git 커밋 해시를 이미지 태그로 사용하여 추적성을 확보한다

**(3) 테스트 단계 (Test)**
- 단위 테스트(Unit Test): 개별 함수/메서드의 정확성 검증
- 통합 테스트(Integration Test): 모듈 간, DB 연동 등 통합 동작 검증
- 코드 품질 분석: SonarQube로 코드 복잡도, 중복 코드 검사
- 보안 스캐닝: SAST(정적 분석), 의존성 취약점 스캐닝

**(4) 스테이징 배포 (Staging)**
- 프로덕션과 동일한 환경에 배포하여 실제 환경에서의 동작을 검증한다
- E2E(End-to-End) 테스트를 실행한다
- 성능 테스트를 수행하여 회귀를 방지한다

**(5) 승인 (Approval)**
- 스테이징 테스트 결과를 검토한다
- 자동/수동 승인 게이트를 설정한다 (Continuous Delivery)
- 또는 자동으로 프로덕션 배포를 진행한다 (Continuous Deployment)

**(6) 프로덕션 배포 (Production)**
- Canary 또는 Blue/Green 전략으로 안전하게 배포한다
- 배포 후 핵심 메트릭(에러율, 응답시간)을 자동 모니터링한다
- 이상 감지 시 자동 롤백한다

**2. 파이프라인 설계 예시 (GitHub Actions + ArgoCD)**

```
[GitHub PR 생성]
    ↓
[CI Pipeline (GitHub Actions)]
  ├─ 린팅 (ESLint, Pylint)
  ├─ 단위 테스트 (Jest, Pytest)
  ├─ 빌드 (Docker Build)
  ├─ 보안 스캔 (Trivy, Snyk)
  └─ 이미지 Push (ECR)
    ↓
[PR 병합 → Main]
    ↓
[CD Pipeline]
  ├─ Staging 매니페스트 업데이트 (Git)
  ├─ ArgoCD → Staging 클러스터 자동 배포
  ├─ E2E 테스트 (Cypress, Selenium)
  ├─ 성능 테스트 (k6)
  └─ 승인 (Slack 알림 + 수동 승인)
    ↓
[Production 매니페스트 업데이트 (Git)]
    ↓
[ArgoCD → Production Canary 배포]
  ├─ 5% 트래픽 → 메트릭 확인 (5분)
  ├─ 50% 트래픽 → 메트릭 확인 (10분)
  └─ 100% 트래픽
    ↓
[배포 완료 알림]
```

**3. 안정성 확보 장치**

- **자동 롤백**: 배포 후 에러율 1% 초과 또는 P99 응답시간 2배 초과 시 자동 롤백
- **배포 동결**: 금요일 오후, 휴일 전날은 자동 배포 차단
- **감사 추적**: 모든 배포 이력을 Git에 기록, 누가 언제 무엇을 배포했는지 추적 가능

---

### 문제 2
> Infrastructure as Code(IaC)의 개념과 장점을 설명하고, 조직에 IaC를 도입할 때의 전략을 서술하시오.

### 모범 답안

**1. IaC의 개념**

Infrastructure as Code는 서버, 네트워크, 데이터베이스 등 인프라 구성을 코드로 정의하고 관리하는 방식이다. 수동 콘솔 작업 대신 코드를 작성하고 실행하여 인프라를 프로비저닝하고 변경한다.

**2. IaC의 장점**

- **재현 가능성**: 동일한 코드로 동일한 환경을 반복 생성 가능
- **버전 관리**: Git으로 인프라 변경 이력을 추적, 변경 원인 파악 용이
- **코드 리뷰**: 인프라 변경도 PR/MR을 통해 검토 후 적용
- **일관성**: 개발/스테이징/프로덕션 환경의 차이(Configuration Drift) 제거
- **속도**: 수작업 대비 인프라 구축 시간 대폭 단축
- **문서화**: 코드 자체가 인프라 문서 역할

**3. 도입 전략**

**(1단계) 파일럿 프로젝트**
- 신규 프로젝트나 비핵심 환경(개발/테스트)부터 IaC를 적용한다
- Terraform 등 도구를 선택하고 팀 교육을 진행한다
- 소규모로 시작하여 성공 사례를 축적한다

**(2단계) 기존 인프라 코드화**
- Terraform Import 등으로 기존 수동 생성 인프라를 코드로 가져온다
- 모듈화하여 재사용 가능한 인프라 패턴을 정의한다

**(3단계) CI/CD 통합**
- Terraform Plan 결과를 PR에 자동으로 코멘트하여 변경 사항을 시각화한다
- 병합 시 Terraform Apply를 자동 실행한다
- 상태 파일(State)을 원격 저장소(S3 + DynamoDB Lock)에서 관리한다

**(4단계) 거버넌스 수립**
- 모듈 표준화: VPC, EKS 등 공통 인프라 모듈을 사내 레지스트리로 관리
- 정책 자동 검증: OPA(Open Policy Agent), Sentinel로 보안/비용 정책 자동 검사
- 환경 분리: Workspace 또는 디렉토리 구조로 환경별 관리
