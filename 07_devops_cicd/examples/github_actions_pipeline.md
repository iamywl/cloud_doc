# GitHub Actions 기반 CI/CD 파이프라인 예제

## 등장 배경

CI/CD 파이프라인을 구축하려면 CI 서버 설치, 플러그인 관리, 빌드 에이전트 운영 등 상당한 인프라 작업이 필요했다(특히 Jenkins). GitHub Actions는 2019년에 출시되어, **코드 저장소와 CI/CD를 하나의 플랫폼에서 제공**함으로써 이 부담을 제거했다. 저장소에 YAML 파일 하나를 추가하면 바로 파이프라인이 동작한다.

## 시나리오

Python 백엔드 서비스를 GitHub Actions로 빌드/테스트하고, ECR(Elastic Container Registry, AWS의 Docker 이미지 저장소)에 이미지를 푸시한 뒤 ArgoCD로 배포하는 파이프라인을 구성한다.

## 전체 파이프라인 흐름 — Why 이 구조인가

```
PR 생성 → Lint/Test → 보안 스캔 → [머지]
  → 이미지 빌드 → ECR Push → GitOps Repo 업데이트 → ArgoCD 자동 동기화
```

이 파이프라인은 두 단계로 분리되어 있다:
1. **PR 단계 (CI)**: 빠른 피드백이 목적. Lint, 테스트, 보안 스캔만 수행하여 3~5분 이내에 결과를 반환한다.
2. **머지 후 단계 (CD)**: 실제 배포가 목적. 이미지 빌드와 배포를 수행한다.

분리하는 이유: PR마다 Docker 이미지를 빌드하면 불필요한 비용과 시간이 소모된다. 머지되지 않을 코드의 이미지를 빌드할 이유가 없다.

## CI 워크플로우 (.github/workflows/ci.yml)

```yaml
name: CI Pipeline
on:
  pull_request:
    branches: [main]

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install ruff
      - run: ruff check .

  test:
    runs-on: ubuntu-latest
    services:
      # GitHub Actions의 services 기능으로 테스트용 PostgreSQL 컨테이너를 자동 생성한다
      postgres:
        image: postgres:16
        env:
          POSTGRES_PASSWORD: test
        ports: ['5432:5432']
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
          cache: 'pip'       # pip 의존성 캐시 — 매번 다운로드하지 않아 1~2분 단축
      - run: pip install -r requirements.txt
      - run: pytest --cov=app --cov-report=xml
      - uses: codecov/codecov-action@v4

  security:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Trivy 취약점 스캔
        uses: aquasecurity/trivy-action@master
        with:
          scan-type: 'fs'           # 파일시스템 스캔 — 소스 코드의 의존성 취약점을 검사
          severity: 'CRITICAL,HIGH' # Critical과 High 등급만 검사
          exit-code: '1'            # 취약점 발견 시 파이프라인을 실패시킨다
```

위 3개 Job(lint, test, security)은 **의존 관계가 없으므로 병렬로 실행**된다. GitHub Actions는 `needs` 키워드가 없는 Job을 자동으로 병렬 실행한다.

## CD 워크플로우 (.github/workflows/cd.yml)

```yaml
name: CD Pipeline
on:
  push:
    branches: [main]    # main 브랜치에 머지되면 자동 실행

env:
  ECR_REGISTRY: 123456789.dkr.ecr.ap-northeast-2.amazonaws.com
  IMAGE_NAME: my-api

jobs:
  build-push:
    runs-on: ubuntu-latest
    outputs:
      image-tag: ${{ steps.meta.outputs.tags }}
    steps:
      - uses: actions/checkout@v4

      - name: AWS 인증 (OIDC)
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::role/github-actions
          aws-region: ap-northeast-2

      - name: ECR 로그인
        uses: aws-actions/amazon-ecr-login@v2

      - name: 이미지 메타데이터
        id: meta
        run: |
          TAG=${{ env.ECR_REGISTRY }}/${{ env.IMAGE_NAME }}:${{ github.sha }}
          echo "tags=$TAG" >> $GITHUB_OUTPUT

      - name: 빌드 및 푸시
        uses: docker/build-push-action@v5
        with:
          context: .
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          cache-from: type=gha        # GitHub Actions 캐시에서 Docker 레이어를 복원
          cache-to: type=gha,mode=max  # 빌드된 레이어를 GitHub Actions 캐시에 저장

  update-gitops:
    needs: build-push    # build-push가 성공한 후에만 실행
    runs-on: ubuntu-latest
    steps:
      - name: GitOps Repo 체크아웃
        uses: actions/checkout@v4
        with:
          repository: org/gitops-repo
          token: ${{ secrets.GITOPS_TOKEN }}

      - name: 이미지 태그 업데이트
        run: |
          cd apps/my-api/overlays/prod
          kustomize edit set image \
            my-api=${{ needs.build-push.outputs.image-tag }}

      - name: 커밋 및 푸시
        run: |
          git config user.name "github-actions"
          git config user.email "actions@github.com"
          git add .
          git commit -m "deploy: my-api ${{ github.sha }}"
          git push
```

## 핵심 포인트 — 기술적 상세 설명

### OIDC 인증이 장기 시크릿보다 안전한 기술적 이유

**OIDC(OpenID Connect)**는 단기 토큰 기반 인증 프로토콜이다. 장기 시크릿(Access Key/Secret Key)과의 차이:

| 항목 | 장기 시크릿 (Access Key) | OIDC 인증 |
|------|------------------------|-----------|
| **수명** | 무기한 (수동 로테이션 필요) | 수 분~수십 분 (자동 만료) |
| **저장 위치** | GitHub Secrets에 암호화 저장 | 저장하지 않음 — 실행 시점에 생성 |
| **유출 시 영향** | 유출된 키로 무기한 접근 가능 | 토큰이 만료되면 무효화 |
| **동작 원리** | 키를 직접 사용하여 AWS API 호출 | GitHub → AWS STS에 OIDC 토큰 제시 → AWS가 단기 자격증명 발급 |

OIDC의 동작 흐름:
1. GitHub Actions 워크플로우가 실행되면, GitHub가 OIDC 토큰(JWT)을 생성한다. 이 토큰에는 "이 워크플로우는 org/repo의 main 브랜치에서 실행 중이다"라는 정보가 포함된다.
2. 워크플로우가 이 토큰을 AWS STS(Security Token Service)에 제시한다.
3. AWS STS는 사전에 등록된 GitHub OIDC Provider 설정을 확인하고, 조건(특정 저장소, 특정 브랜치)이 맞으면 **15분~1시간 유효한 임시 자격증명**을 발급한다.
4. 워크플로우는 이 임시 자격증명으로 AWS API를 호출한다. 워크플로우가 끝나면 자격증명은 자동 만료된다.

핵심: 영구적인 비밀 키가 어디에도 저장되지 않으므로 유출 위험이 근본적으로 제거된다.

### Docker 레이어 캐시 — GHA(GitHub Actions) 캐시 방식

`cache-from: type=gha`는 GitHub Actions의 캐시 인프라에 Docker 빌드 레이어를 저장/복원한다. 이전 빌드에서 변경되지 않은 레이어를 재사용하여 빌드 시간을 단축한다.

| 항목 | 설명 |
|------|------|
| **GHA 캐시** | Docker 레이어 캐시로 빌드 시간 단축 |
| **Git SHA 태그** | 이미지 추적성 확보, latest 사용 지양 |
| **GitOps 분리** | 앱 코드와 배포 매니페스트를 별도 저장소로 관리 |
| **Kustomize** | 환경별 오버레이로 설정 차이 관리 |

## 환경별 파이프라인 분기

```
main 브랜치 머지
  ├─ dev 환경: 자동 배포 (승인 불필요)
  ├─ staging 환경: 자동 배포 + E2E 테스트
  └─ prod 환경: 수동 승인 후 Canary 배포

GitHub Environments 활용:
  - 환경별 시크릿 분리: dev/staging/prod 각각 다른 AWS 계정 자격증명
  - Required reviewers 설정: prod 배포 시 팀 리드 2인 승인 필요
  - Deployment protection rules: 특정 브랜치에서만 배포 허용
```

## Slack 알림 연동

```yaml
  notify:
    needs: [build-push, update-gitops]
    if: always()     # 성공/실패 관계없이 항상 실행
    runs-on: ubuntu-latest
    steps:
      - uses: slackapi/slack-github-action@v1
        with:
          payload: |
            {
              "text": "배포 ${{ needs.build-push.result }}",
              "blocks": [{
                "type": "section",
                "text": {
                  "type": "mrkdwn",
                  "text": "*${{ github.repository }}* 배포 결과: ${{ needs.build-push.result }}\n커밋: `${{ github.sha }}`"
                }
              }]
            }
        env:
          SLACK_WEBHOOK_URL: ${{ secrets.SLACK_WEBHOOK }}
```

## 실무 팁

```
1. OIDC 인증은 장기 시크릿보다 안전하다 (위 상세 설명 참고)
   - AWS: GitHub OIDC Provider 등록 후 role-to-assume 사용
   - GCP: Workload Identity Federation (동일 원리)
   - Azure: Federated Credentials (동일 원리)

2. Self-hosted Runner 사용 시 고려사항
   - 빌드 캐시 효율이 높아져 빌드 시간 50% 이상 단축 가능
     (GitHub-hosted Runner는 매 실행마다 새 VM이므로 캐시가 사라짐.
      Self-hosted Runner는 로컬 디스크에 Docker 레이어가 남아있어 재사용 가능)
   - 보안: Runner에 최소 권한 원칙 적용
   - 관리: Actions Runner Controller(ARC)로 K8s에서 자동 스케일링

3. 빌드 시간 벤치마크
   - GitHub-hosted Runner: Docker 빌드 약 3~5분 (캐시 없음)
   - GHA 캐시 적용 후: 약 1~2분 (60~70% 단축)
     (docker/build-push-action 공식 문서 벤치마크 기준)
   - Self-hosted + 로컬 캐시: 30초~1분
```

---

> **관련 자료**: [CI/CD 파이프라인 개념](../concepts/ci_cd_pipeline.md) | [GitOps](../concepts/gitops.md)

---

## 참고문헌 (References)

- [GitHub Actions 공식 문서](https://docs.github.com/en/actions)
- [AWS OIDC Provider for GitHub Actions](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_create_oidc.html)
- [ArgoCD 공식 문서 - 자동 Sync](https://argoproj.github.io/cd/)
- [Docker Build Push Action](https://github.com/docker/build-push-action)
- [GitHub Actions Runner Controller (ARC)](https://github.com/actions/actions-runner-controller)
