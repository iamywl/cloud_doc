# DevOps/CI/CD - 초급 문제

---

## Q1. CI(Continuous Integration)와 CD(Continuous Delivery/Deployment)의 차이를 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### 등장 배경

CI/CD 이전에는 개발자들이 수주~수개월간 독립적으로 코드를 작성한 뒤 한꺼번에 병합했다. 이때 대량의 충돌이 발생하고(통합 지옥), 수동 테스트에 수일이 소요되어 릴리즈 주기가 수개월에 달했다. CI/CD는 이 문제를 해결하기 위해 등장했다.

### 핵심 개념 정의

- **CI(Continuous Integration)**: 코드를 공유 브랜치에 자주(하루 수 회) 병합하고, 병합 시마다 빌드와 테스트를 자동 실행하는 실천법이다.
- **CD(Continuous Delivery)**: CI를 통과한 코드가 항상 프로덕션에 배포 가능한 상태를 유지하되, 최종 배포는 수동 승인을 거치는 방식이다.
- **CD(Continuous Deployment)**: 테스트를 통과한 코드가 수동 개입 없이 자동으로 프로덕션에 배포되는 방식이다.

| 구분 | CI | CD (Delivery) | CD (Deployment) |
|------|-----|---------------|-----------------|
| **정의** | 코드를 자주 병합, 자동 빌드/테스트 | CI + 항상 배포 가능 상태 유지 | 테스트 통과 시 자동 프로덕션 배포 |
| **자동화 범위** | 빌드, 테스트 | + 스테이징 배포 | + 프로덕션 배포 |
| **수동 개입** | 코드 리뷰 | 프로덕션 배포 승인 | 없음 (완전 자동) |
| **목표** | 통합 문제 조기 발견 | 릴리즈 준비 상태 유지 | 빠른 가치 전달 |

</details>

---

## Q2. Jenkins, GitHub Actions, GitLab CI의 주요 차이점을 비교하시오. `초급`

<details>
<summary>답안 보기</summary>

### 도구별 핵심 차이

| 항목 | Jenkins | GitHub Actions | GitLab CI |
|------|---------|---------------|-----------|
| **호스팅** | 자체 호스팅 (서버 직접 운영) | GitHub SaaS (GitHub이 인프라 관리) | SaaS/자체 호스팅 선택 가능 |
| **설정 파일** | Jenkinsfile (Groovy 언어) | YAML 워크플로우 | .gitlab-ci.yml (YAML) |
| **강점** | 플러그인 생태계 (1,800+), 유연한 커스터마이징 | GitHub 네이티브 통합, 마켓플레이스 Action 재사용 | 올인원 DevOps (코드, CI/CD, 레지스트리, 모니터링 통합) |
| **러너** | Agent/Node | GitHub-hosted/Self-hosted | Shared/Specific Runner |
| **적합 환경** | 복잡한 엔터프라이즈 | GitHub 사용 팀 | GitLab 사용 팀 |

**러너(Runner)**란 파이프라인의 Job을 실제로 실행하는 컴퓨팅 환경이다. GitHub-hosted Runner는 GitHub이 제공하는 가상 머신이고, Self-hosted Runner는 사용자가 직접 운영하는 서버이다.

</details>

---

## Q3. Docker 이미지 빌드 시 레이어 캐싱의 원리와 최적화 방법을 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### 레이어 캐싱의 동작 원리

Docker는 Dockerfile의 각 명령어(RUN, COPY 등)를 실행할 때마다 **레이어(layer)**라는 파일 시스템 스냅샷을 생성하고 캐시한다. 다음 빌드 시 변경되지 않은 레이어는 캐시에서 재사용하여 빌드 시간을 단축한다.

### 왜 "변경 빈도 높은 명령어를 아래에" 배치하는가

Docker는 Dockerfile을 **위에서 아래로 순서대로** 빌드한다. 각 레이어는 이전 레이어 위에 쌓이는 구조이다. **특정 레이어가 변경되면 그 레이어와 그 아래(이후)의 모든 레이어가 캐시 무효화**된다.

```
LAYER 1: FROM python:3.12       ← 거의 변경 안 됨 (캐시 재사용)
LAYER 2: RUN apt-get install... ← 거의 변경 안 됨 (캐시 재사용)
LAYER 3: COPY requirements.txt  ← 의존성 변경 시에만 무효화
LAYER 4: RUN pip install -r ... ← Layer 3이 변경되면 같이 무효화
LAYER 5: COPY . .               ← 소스 코드 변경 시 무효화 (매번)
```

만약 COPY . . (소스 코드)를 Layer 2에 배치하면, 소스 코드를 한 줄만 변경해도 Layer 2~5가 모두 재빌드된다 (pip install 포함). 반면 소스 코드를 맨 아래에 배치하면 Layer 1~4는 캐시를 재사용하고 Layer 5만 재빌드한다.

**최적화 원칙**:
- 변경 빈도가 낮은 명령어를 위에 배치 (OS 패키지 설치)
- 변경 빈도가 높은 명령어를 아래에 배치 (소스 코드 복사)
- 의존성 파일(package.json, requirements.txt)을 먼저 복사 후 설치
- 멀티스테이지 빌드로 최종 이미지 크기 축소

```dockerfile
# 좋은 예시
COPY requirements.txt .      # 의존성 파일 먼저 (변경 빈도 낮음)
RUN pip install -r requirements.txt  # 캐시 활용
COPY . .                      # 소스 코드 나중에 (변경 빈도 높음)
```

</details>

---

## Q4. Infrastructure as Code(IaC)의 장점 5가지를 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### 등장 배경

IaC 이전에는 서버, 네트워크, DB 등 인프라를 클라우드 콘솔에서 수동으로 클릭하여 설정했다. 이 방식은 문서와 실제 상태의 불일치(Configuration Drift), 환경마다 미세한 차이 축적(Snowflake Server), 변경 이력 추적 불가 등의 문제를 유발했다.

### IaC의 장점

| 장점 | 설명 |
|------|------|
| **재현 가능성** | 동일 코드로 동일 환경을 반복 생성 가능 — dev에서 검증한 코드로 prod를 동일하게 구성 |
| **버전 관리** | Git으로 인프라 변경 이력 추적, 문제 시 이전 커밋으로 롤백 가능 |
| **코드 리뷰** | PR을 통해 인프라 변경 사전 검토 — "보안 그룹 0.0.0.0/0 오픈" 같은 위험 변경을 사전 차단 |
| **일관성** | 환경 간 Configuration Drift(구성 드리프트) 제거 — 모든 환경이 코드와 일치 |
| **자동화** | CI/CD와 통합하여 인프라 변경 자동 적용 |
| **문서화** | 코드 자체가 현재 인프라 상태의 문서 역할 — 별도 문서 관리 불필요 |

</details>

---

## Q5. Terraform의 Init, Plan, Apply 단계를 각각 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### 각 단계의 동작

| 단계 | 명령어 | 동작 |
|------|--------|------|
| **Init** | `terraform init` | Provider 플러그인(AWS, GCP 등 클라우드 API를 호출하는 라이브러리) 다운로드, Backend(State 저장소) 초기화, 모듈 다운로드 |
| **Plan** | `terraform plan` | 현재 State(Terraform이 알고 있는 인프라 상태)와 코드(.tf 파일)를 비교하여 변경 사항 미리보기. **실제 인프라에는 아무 변경도 하지 않는다** |
| **Apply** | `terraform apply` | Plan 결과를 실제 클라우드 API를 호출하여 인프라에 적용하고 State 파일 업데이트 |

**State**란 Terraform이 관리하는 인프라 리소스의 현재 상태를 기록한 파일(terraform.tfstate)이다. 코드의 리소스 ID와 실제 클라우드 리소스 ID의 매핑을 저장한다.

추가 명령어:
- `terraform destroy`: 관리 중인 모든 리소스 삭제
- `terraform import`: 수동으로 만든 기존 리소스를 State로 가져오기
- `terraform state`: State 파일 직접 조작 (주의 필요)

</details>

---

## Q6. Git 브랜칭 전략 중 GitHub Flow의 워크플로우를 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### GitHub Flow 워크플로우

**브랜칭 전략**이란 Git에서 브랜치를 어떤 규칙으로 생성/병합/삭제할 것인지를 정의한 규약이다.

```
1. main 브랜치에서 feature 브랜치 생성
2. 기능 개발 후 커밋
3. Pull Request 생성
4. 코드 리뷰 + CI 자동 테스트
5. 승인 후 main에 머지
6. main 머지 시 자동 배포
```

**특징**: 단순하고 이해하기 쉬움. main 브랜치가 항상 배포 가능한 상태를 유지한다. 중소규모 SaaS/웹 서비스에 적합하다.

**vs Git Flow**: Git Flow는 develop, release, hotfix 등 다수 브랜치를 사용하여 복잡하지만, 릴리즈 주기가 긴 프로젝트(모바일 앱, 패키지 소프트웨어)에 적합하다.

</details>

---

## Q7. 롤링 배포(Rolling Deployment)의 동작 방식과 장단점을 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### 동작 방식

**롤링 배포**란 기존 인스턴스를 하나씩(또는 일정 수씩) 새 버전으로 교체하는 배포 전략이다. Kubernetes의 기본 배포 전략이다.

```
[v1][v1][v1][v1] → [v2][v1][v1][v1] → ... → [v2][v2][v2][v2]
```

| 항목 | 내용 |
|------|------|
| **장점** | 추가 리소스 불필요, 무중단, Kubernetes 기본 전략 |
| **단점** | 배포 중 v1/v2 공존 (하위 호환성 필수), 롤백 시 재배포 필요 |
| **설정** | maxSurge (교체 중 원래 수 이상으로 추가 생성할 Pod 수), maxUnavailable (동시에 중단 허용할 Pod 수) |

**하위 호환성(Backward Compatibility)**이란 새 버전(v2)이 배포되는 동안 구 버전(v1)과 새 버전이 동시에 요청을 처리해도 문제가 없는 것을 의미한다. 예: API 응답 필드를 삭제하면 v1 클라이언트가 오류를 일으킬 수 있다.

</details>

---

## Q8. CI/CD 파이프라인에서 보안 스캔(Security Scanning)의 종류를 설명하시오. `초급`

<details>
<summary>답안 보기</summary>

### 왜 CI/CD에 보안 스캔이 필요한가

프로덕션 배포 후에 취약점을 발견하면 긴급 패치와 롤백이 필요하여 비용이 크게 증가한다. CI/CD 파이프라인에 보안 스캔을 통합하면 코드가 프로덕션에 도달하기 전에 취약점을 차단할 수 있다 (Shift Left Security).

| 유형 | 설명 | 도구 예시 |
|------|------|-----------|
| **SAST** (Static Application Security Testing) | 소스 코드를 실행하지 않고 정적 분석으로 취약점 탐지 (SQL Injection, XSS 패턴 등) | SonarQube, Semgrep |
| **DAST** (Dynamic Application Security Testing) | 실행 중인 앱에 실제 공격 패턴을 보내어 취약점 탐지 | OWASP ZAP |
| **SCA** (Software Composition Analysis) | 오픈소스 의존성(라이브러리)의 알려진 취약점(CVE) 검사 | Snyk, Dependabot |
| **컨테이너 스캔** | Docker 이미지의 OS 패키지 및 라이브러리 취약점 검사 | Trivy, Grype |
| **시크릿 스캔** | 코드 내 API 키, 비밀번호 등 민감 정보 탐지 | gitleaks, truffleHog |
| **IaC 스캔** | Terraform/CloudFormation 코드의 보안 설정 오류 검사 | Checkov, tfsec |

</details>

---

## 참고문헌 (References)

- [Continuous Integration - Martin Fowler](https://martinfowler.com/articles/continuousIntegration.html)
- [Terraform Init/Plan/Apply - HashiCorp](https://developer.hashicorp.com/terraform/cli/commands)
- [Docker Best Practices - 공식 문서](https://docs.docker.com/build/building/best-practices/)
- [Kubernetes Deployment Strategies](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [OWASP DevSecOps Guideline](https://owasp.org/www-project-devsecops-guideline/)
