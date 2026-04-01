# CI/CD 파이프라인

## 등장 배경

2000년대 초반까지 소프트웨어 개발팀은 "통합 지옥(Integration Hell)"이라 불리는 문제를 겪었다. 각 개발자가 수주~수개월간 독립적으로 코드를 작성한 뒤, 릴리즈 직전에 모든 코드를 한꺼번에 병합했다. 이때 수백 개의 충돌(conflict)이 발생하고, 병합 자체에 수일이 소요되었다. 빌드는 수동으로 수행했고, 테스트도 QA 팀이 수동으로 진행했기 때문에 코드 작성부터 프로덕션 배포까지 수개월이 걸리는 경우가 일반적이었다.

Martin Fowler가 2006년 "Continuous Integration" 글에서 체계화한 CI 개념은 이 문제를 해결하기 위해 등장했다. 핵심 아이디어는 단순하다: **코드를 자주 병합하고, 병합할 때마다 자동으로 빌드와 테스트를 실행하면 문제를 즉시 발견할 수 있다.** 이후 CD(Continuous Delivery/Deployment)가 추가되어 빌드된 코드를 프로덕션까지 자동으로 전달하는 파이프라인 개념이 완성되었다.

## CI/CD 개념

**CI(Continuous Integration)**란 개발자가 코드를 공유 브랜치에 자주(하루 수 회 이상) 병합(merge)하고, 병합될 때마다 빌드(소스 코드를 실행 가능한 아티팩트로 변환하는 과정)와 테스트를 자동으로 실행하는 실천법이다.

**CD(Continuous Delivery)**란 CI를 통과한 코드가 항상 프로덕션에 배포 가능한 상태를 유지하도록 하는 실천법이다. 최종 프로덕션 배포는 사람이 승인 버튼을 누른다.

**CD(Continuous Deployment)**는 Delivery에서 한 단계 더 나아가, 테스트를 통과한 코드가 사람의 개입 없이 자동으로 프로덕션에 배포되는 방식이다.

| 구분 | 정의 | 핵심 목표 |
|------|------|-----------|
| **CI** (Continuous Integration) | 코드를 자주 병합하고 자동 빌드/테스트 수행 | 통합 문제 조기 발견 |
| **CD** (Continuous Delivery) | CI 통과 후 항상 배포 가능 상태 유지 | 수동 승인 후 프로덕션 배포 |
| **CD** (Continuous Deployment) | 테스트 통과 시 자동 프로덕션 배포 | 완전 자동화된 릴리즈 |

## 왜 CI/CD가 필요한가 (Why)

수동 프로세스에서 발생하는 구체적 문제들:

1. **통합 충돌 비용 증가**: 병합 주기가 길수록 충돌 해결 비용이 기하급수적으로 증가한다. 2주 분량의 코드를 병합하면 평균 4~8시간의 충돌 해결이 필요하지만, 하루 단위로 병합하면 수 분 이내에 해결된다.
2. **버그 발견 지연**: 수동 테스트에 의존하면 버그가 코드 작성 후 수일~수주 뒤에 발견된다. 개발자가 해당 코드의 맥락을 잊은 후 발견되므로 수정 비용이 높다.
3. **배포 공포(Deployment Fear)**: 배포가 드물고 수동이면 한 번에 많은 변경이 포함되어 실패 위험이 높다. 이로 인해 배포를 더 미루게 되는 악순환이 발생한다.

## CI/CD 파이프라인의 동작 방식 (How)

파이프라인(pipeline)이란 코드 변경이 프로덕션에 도달하기까지 거치는 자동화된 단계들의 연쇄를 말한다. 각 단계는 이전 단계가 성공해야만 실행된다(게이트 방식).

```
[코드 Push] → [Lint/정적분석] → [빌드] → [단위 테스트]
    → [통합 테스트] → [보안 스캔] → [아티팩트 저장]
    → [스테이징 배포] → [E2E 테스트] → [승인]
    → [프로덕션 배포] → [스모크 테스트] → [모니터링]
```

각 단계의 기술적 역할:
- **Lint/정적분석**: 코드를 실행하지 않고 문법 오류, 스타일 위반, 잠재적 버그를 탐지한다 (예: ruff, ESLint)
- **빌드**: 소스 코드를 컴파일하고 Docker 이미지 등 배포 가능한 아티팩트(artifact, 빌드 산출물)를 생성한다
- **아티팩트 저장**: 빌드된 결과물을 ECR, Artifactory 등 레지스트리에 저장하여 배포 단계에서 사용한다
- **스모크 테스트(Smoke Test)**: 배포 직후 핵심 기능(로그인, 메인 페이지 로딩 등)만 빠르게 확인하는 최소한의 테스트이다

## 주요 CI/CD 도구 비교 (What)

| 도구 | 유형 | 설정 방식 | 강점 |
|------|------|-----------|------|
| **Jenkins** | 자체 호스팅 | Jenkinsfile (Groovy) | 플러그인 생태계, 높은 커스터마이징 |
| **GitHub Actions** | SaaS | YAML 워크플로우 | GitHub 네이티브, 마켓플레이스 |
| **GitLab CI** | SaaS/자체 | `.gitlab-ci.yml` | 올인원 DevOps 플랫폼 |
| **CircleCI** | SaaS | YAML | 빠른 빌드, Docker 레이어 캐싱 |
| **AWS CodePipeline** | SaaS | Console/CDK | AWS 서비스 네이티브 통합 |

## 빌드 자동화 핵심 원칙

### 1. 재현 가능한 빌드 (Reproducible Build)

재현 가능한 빌드란 동일한 소스 코드 커밋으로 빌드하면 언제 어디서든 동일한 아티팩트가 생성되는 것을 의미한다. 이를 위해 의존성 버전을 lock 파일(package-lock.json, poetry.lock 등)로 고정한다. lock 파일이 없으면 `pip install requests`가 오늘은 2.31.0을, 내일은 2.32.0을 설치하여 빌드 결과가 달라질 수 있다.

### 2. 이미지 태깅 전략

```
- Git SHA 기반: myapp:a1b2c3d (추적성 확보 — 어떤 커밋으로 빌드했는지 즉시 확인 가능)
- Semantic Versioning: myapp:1.2.3 (릴리즈 관리 — 메이저/마이너/패치 변경 의미 전달)
- latest 태그 사용 지양 (프로덕션) — latest는 어떤 버전인지 알 수 없어 롤백이 불가능하다
```

### 3. 캐싱 전략

```
- Docker 레이어 캐싱: 변경되지 않은 레이어를 재사용하여 빌드 시간을 단축한다
- 의존성 캐시 (npm cache, pip cache): 패키지 다운로드를 반복하지 않는다
- 효과: GitHub Actions 기준, 캐시 미적용 Docker 빌드 3~5분 → 캐시 적용 후 1~2분으로
  약 60~70% 단축 (GitHub 공식 문서, docker/build-push-action 벤치마크 기준)
```

## 테스트 게이트 설정

테스트 게이트(Test Gate)란 파이프라인의 각 단계에서 코드 품질 기준을 충족하지 못하면 다음 단계로 진행을 차단하는 자동화된 검문소이다.

| 게이트 | 통과 조건 | 실패 시 |
|--------|-----------|---------|
| 코드 품질 | 커버리지 80% 이상, 중복 코드 5% 이하 | PR 머지 차단 |
| 보안 스캔 | Critical/High 취약점 0건 | 파이프라인 중단 |
| 성능 테스트 | 응답시간 회귀 없음 | 알림 + 리뷰 필요 |
| 컴플라이언스 | 라이선스 검사 통과 | PR 머지 차단 |

## 시크릿 관리

시크릿(Secret)이란 API 키, 데이터베이스 비밀번호, 인증 토큰 등 노출되면 보안 사고로 이어지는 민감한 문자열이다.

```
파이프라인에서 민감 정보를 안전하게 사용하는 방법:

1. 환경변수 주입 (CI 시스템 시크릿 스토어)
   - CI 도구가 빌드 실행 시점에 암호화된 저장소에서 값을 꺼내 환경변수로 주입한다
2. 외부 시크릿 관리자 연동
   - AWS Secrets Manager: AWS API로 시크릿을 암호화 저장/조회
   - HashiCorp Vault: 범용 시크릿 관리 도구, 자동 만료/갱신 지원
   - GitHub Encrypted Secrets: GitHub 리포지토리 설정에 암호화하여 저장
3. 시크릿 스캐닝 (gitleaks, truffleHog)
   - pre-commit hook으로 커밋 전 차단: 코드에 실수로 포함된 시크릿을 Git에 기록하기 전에 탐지
   - CI에서 이중 검사: hook을 우회한 경우를 대비한 2차 방어선
```

## 파이프라인 최적화 기법

| 기법 | 설명 | 효과 |
|------|------|------|
| **병렬 실행** | 독립 Job을 동시 실행 (예: lint, test, security scan을 동시에) | 전체 시간 단축 |
| **매트릭스 빌드** | 여러 OS/언어 버전 동시 테스트 (예: Python 3.10/3.11/3.12) | 호환성 보장 |
| **조건부 실행** | 변경 파일 기반 Job 스킵 (예: docs/ 변경 시 빌드 생략) | 불필요한 빌드 제거 |
| **셀프호스팅 러너** | 전용 빌드 머신 사용 (SaaS 러너 대신 자체 서버) | 빌드 속도, 보안 향상 |

## 모노레포 vs 멀티레포 CI/CD

**모노레포(Monorepo)**란 여러 서비스/프로젝트를 하나의 Git 저장소에서 관리하는 방식이다. **멀티레포(Polyrepo)**는 서비스마다 별도의 Git 저장소를 사용하는 방식이다.

```
모노레포 (Monorepo):
  장점: 의존성 통합 관리, 원자적 변경 (여러 서비스를 한 커밋으로 동시 수정 가능)
  CI 과제: 변경 영향 범위 분석 필요 — 전체를 매번 빌드하면 낭비이므로
           nx, turborepo 같은 도구로 변경된 서비스와 그에 의존하는 서비스만 빌드한다

멀티레포 (Polyrepo):
  장점: 독립 배포, 팀 자율성
  CI 과제: 서비스 간 버전 호환성 관리 — 서비스 A가 v2로 올라갈 때 서비스 B가 v2를 지원하는지 확인 필요
```

## 실무 팁

### 1. 파이프라인 실행 시간은 10분 이내를 목표로 한다

10분이라는 기준은 DORA(DevOps Research and Assessment) 연구에서 Elite 팀의 리드 타임이 1시간 미만이라는 데이터에 기반한다 (2023 Accelerate State of DevOps Report). 파이프라인이 전체 리드 타임의 일부이므로 10분 이내가 되어야 1시간 목표를 달성할 수 있다.

더 중요한 이유는 **개발자 행동 변화**이다. 파이프라인이 20분 이상 걸리면 개발자들은 다음과 같은 우회 행동을 보인다:
- CI 결과를 기다리지 않고 머지한다 (CI 무시)
- 여러 변경을 모아서 한 번에 푸시한다 (변경 크기 증가 → 실패 시 원인 파악 어려움)
- 로컬에서만 테스트하고 CI를 생략하는 방법을 찾는다

반면 파이프라인이 5~10분이면 커피를 가지러 갔다 오는 사이에 결과를 확인할 수 있어 CI 루프를 깨지 않는다.

### 2. PR 파이프라인과 머지 후 파이프라인을 분리한다

```
PR: lint + 단위 테스트 + 보안 스캔 (빠르게, 3~5분 목표)
머지 후: 이미지 빌드 + 통합 테스트 + 배포 (전체 검증, 10~15분 허용)
```

PR 단계에서는 빠른 피드백이 우선이므로 경량 검증만 수행하고, 머지 후에 무거운 작업을 실행한다.

### 3. 클라우드별 관리형 CI/CD 서비스 매핑

```
- AWS: CodePipeline + CodeBuild + CodeDeploy
- GCP: Cloud Build + Cloud Deploy
- Azure: Azure Pipelines + Azure DevOps
```

---

> **관련 자료**: [GitHub Actions 파이프라인 예제](../examples/github_actions_pipeline.md) | [테스트 전략](testing_strategies.md)

---

## 참고문헌 (References)

- [Continuous Integration - Martin Fowler (2006)](https://martinfowler.com/articles/continuousIntegration.html)
- [DORA Accelerate State of DevOps Report 2023](https://dora.dev/research/)
- [GitHub Actions 공식 문서](https://docs.github.com/en/actions)
- [AWS CodePipeline 개발자 가이드](https://docs.aws.amazon.com/codepipeline/latest/userguide/welcome.html)
- [CNCF CI/CD 관련 프로젝트](https://landscape.cncf.io/guide#app-definition-and-development--continuous-integration-delivery)
