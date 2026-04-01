# DevOps/CI/CD - 고급 문제

---

## Q1. 대규모 조직에서 IaC를 도입할 때의 거버넌스 전략을 설계하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

소규모 팀에서는 Terraform을 자유롭게 사용해도 문제가 적다. 그러나 수십 개 팀, 수천 개 리소스를 관리하는 대규모 조직에서는 **누가 어떤 리소스를 어떤 기준으로 생성/수정할 수 있는가**를 통제하지 않으면 비용 폭증, 보안 사고, 환경 불일치가 발생한다.

### 1단계: 표준화

- 공통 Terraform 모듈을 사내 레지스트리로 관리 (VPC, EKS, RDS 등)
  - 사내 레지스트리: Terraform Registry의 프라이빗 버전으로, 조직 내에서만 접근 가능한 모듈 저장소이다
- 모듈 버전 관리 (Semantic Versioning — 호환성 깨는 변경은 메이저 버전 업)
- 태깅 정책 강제 (환경, 팀, 비용 센터 — 비용 추적과 리소스 소유자 식별에 필수)

### 2단계: 정책 자동 검증

| 도구 | 역할 |
|------|------|
| OPA/Conftest | 보안/네이밍 정책 검증 (Rego 언어로 규칙 작성) — 예: "퍼블릭 서브넷에 DB를 생성하면 거부" |
| Sentinel | Terraform Enterprise 전용 정책 — 예: "prod 리소스는 반드시 Multi-AZ" |
| Checkov/tfsec | 보안 모범 사례 검사 — 예: "S3 버킷 퍼블릭 접근 차단 여부" |
| Infracost | 비용 추정 및 예산 초과 차단 — PR에 "이 변경으로 월 $500 추가" 코멘트 |

### 3단계: 워크플로우 통합

```
PR 생성 → terraform plan → 정책 검증 → 비용 추정
  → PR 코멘트 (변경/비용 요약) → 팀 리드 승인
  → terraform apply → State 업데이트
```

이 워크플로우에서 개인이 로컬에서 직접 `terraform apply`를 실행하는 것은 금지된다. 모든 인프라 변경은 반드시 CI/CD 파이프라인을 통해야 한다.

### 4단계: 권한 분리

- State 접근: 팀별 IAM 정책으로 자기 환경만 수정 가능 — A팀이 B팀의 State를 수정할 수 없도록
- Apply 권한: CI/CD 파이프라인만 Apply 실행 (개인 직접 Apply 금지)
- 감사 로그: CloudTrail로 모든 인프라 변경 추적 — 사후 감사와 컴플라이언스에 필수

</details>

---

## Q2. 내부 개발자 플랫폼(IDP)을 설계하고, 도입 로드맵을 수립하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

DevOps가 보편화되면서 개발자에게 인프라 운영 책임이 이전되었지만, 대부분의 개발자는 Kubernetes, Terraform, Prometheus 등 수십 개의 인프라 도구에 전문성이 없다. **내부 개발자 플랫폼(IDP)**은 이 복잡성을 추상화하여 개발자가 비즈니스 로직에 집중할 수 있게 한다.

### IDP 아키텍처

```
[개발자 포털 (Backstage)]
  ├─ 서비스 카탈로그: 모든 서비스/API 등록, 소유자/의존성/SLO 확인
  ├─ 소프트웨어 템플릿: 프로젝트 스캐폴딩 (골든 패스)
  ├─ 셀프서비스: 환경 생성, DB 프로비저닝
  └─ 대시보드: 배포 상태, SLO, 비용

[자동화 레이어]
  ├─ CI/CD: GitHub Actions 표준 워크플로우 (Reusable Workflow로 조직 전체 공유)
  ├─ GitOps: ArgoCD 자동 배포
  ├─ IaC: Crossplane으로 K8s API 기반 인프라 프로비저닝
  └─ 정책: OPA Gatekeeper 보안 정책
```

**골든 패스(Golden Path)**란 플랫폼 팀이 제공하는 검증된 기술 스택과 워크플로우의 표준 조합이다. 기술적 구현은 다음과 같다:
- Backstage Software Template이 Cookiecutter/Yeoman 템플릿을 실행하여 소스 코드, CI/CD 워크플로우, K8s 매니페스트, 모니터링 설정을 한 번에 생성
- Crossplane Claim으로 DB, 캐시 등 인프라를 K8s API로 요청하면 자동 프로비저닝
- 골든 패스를 따르지 않는 것도 허용하지만, 그 경우 인프라 설정을 직접 관리해야 함

### 도입 로드맵

| 단계 | 기간 | 목표 |
|------|------|------|
| Phase 0 | 1개월 | 개발자 페인포인트 조사, 우선순위 결정 — 가장 많이 반복하는 요청 파악 |
| Phase 1 | 3개월 | 서비스 카탈로그, 기본 템플릿 구축 — "새 서비스 생성"을 셀프서비스화 |
| Phase 2 | 3개월 | 셀프서비스 인프라, CI/CD 표준화 — DB 생성, 환경 프로비저닝 자동화 |
| Phase 3 | 6개월 | 모니터링 통합, 비용 가시화, DX 측정 — DORA 메트릭 기반 효과 검증 |

### 성공 지표

- 온보딩 시간: 1주 → 1일
- 배포 빈도: 주 1회 → 일 수회
- 인프라 요청 대기 시간: 3일 → 10분

</details>

---

## Q3. 멀티 클러스터/멀티 리전 환경의 GitOps 배포 전략을 설계하시오. `고급`

<details>
<summary>답안 보기</summary>

### 아키텍처

```
[관리 클러스터]
  └─ ArgoCD (중앙)
       ├─ ap-northeast-2 클러스터 (서울)
       │   ├─ dev namespace
       │   ├─ staging namespace
       │   └─ prod namespace
       ├─ us-east-1 클러스터 (버지니아)
       │   └─ prod namespace
       └─ eu-west-1 클러스터 (아일랜드)
           └─ prod namespace
```

ArgoCD를 **관리 전용 클러스터**에 설치하고, 다른 클러스터에는 에이전트(ArgoCD Application)만 등록한다. 관리 클러스터의 ArgoCD가 Git을 감시하고 각 클러스터에 동기화를 수행한다.

### GitOps 저장소 구조

```
gitops/
├── apps/
│   └── api-server/
│       ├── base/              # 공통 매니페스트 (모든 환경에 동일한 부분)
│       └── overlays/
│           ├── dev/           # 개발 환경 오버레이 (replica: 1, resources: 소)
│           ├── prod-ap/       # 서울 프로덕션 (replica: 5, 서울 리전 설정)
│           ├── prod-us/       # 버지니아 프로덕션
│           └── prod-eu/       # 아일랜드 프로덕션
└── clusters/
    ├── ap-northeast-2/        # 클러스터별 앱 목록 (이 클러스터에 배포할 Application 정의)
    ├── us-east-1/
    └── eu-west-1/
```

### 배포 전략

- **순차 배포**: 서울 → 버지니아 → 아일랜드 (각 단계 검증 후 다음 리전 진행)
- **리전별 Canary**: 각 리전에서 독립적으로 Canary 수행
- **글로벌 롤백**: 모든 리전 동시 이전 버전으로 복원
- **ApplicationSet**: ArgoCD Generator로 멀티 클러스터 Application을 자동 생성 — 클러스터가 추가될 때 수동으로 Application을 만들 필요 없음

</details>

---

## Q4. 제로 다운타임 DB 마이그레이션과 배포를 동시에 수행하는 전략을 설명하시오. `고급`

<details>
<summary>답안 보기</summary>

### 왜 DB 마이그레이션이 어려운가

배포 과정에서 v1과 v2 앱이 동시에 같은 DB에 접근한다. DB 스키마를 v2에 맞게 변경하면 v1이 깨지고, v1에 맞추면 v2가 동작하지 않는다. **Expand-Contract 패턴**은 이 문제를 3단계로 해결한다.

### Expand-Contract 패턴

```
Phase 1 (Expand): 새 컬럼/테이블 추가 (기존 호환 유지)
  v1 앱: 기존 스키마 사용 — 새 컬럼은 nullable이므로 v1이 무시해도 됨
  DB: 새 컬럼 추가 (nullable 또는 default)

Phase 2 (Migrate): v2 앱 배포, 양쪽 스키마 모두 지원
  v2 앱: 새 컬럼에 쓰기, 기존 컬럼도 유지
  배경 작업: 기존 데이터를 새 컬럼으로 마이그레이션 (batch job)

Phase 3 (Contract): 이전 스키마 제거
  v2 앱: 새 컬럼만 사용 (v1이 완전히 제거된 후)
  DB: 기존 컬럼 삭제
```

### 핵심 원칙

| 원칙 | 설명 |
|------|------|
| 하위 호환 | v1과 v2가 동시에 동작 가능한 스키마 — 컬럼 삭제/이름변경은 v1 제거 후에만 |
| 순방향만 | 마이그레이션은 롤백이 아닌 새 마이그레이션으로 수정 — 롤백 마이그레이션은 데이터 손실 위험 |
| 소규모 변경 | 대규모 스키마 변경을 여러 작은 단계로 분할 |
| 온라인 DDL | 대용량 테이블 변경 시 pt-online-schema-change, gh-ost 활용 — 테이블 락 없이 스키마 변경 |

**pt-online-schema-change**와 **gh-ost**는 대용량 테이블의 스키마를 변경할 때 테이블 락(lock)을 최소화하는 도구이다. 원본 테이블의 복사본을 만들고, 새 스키마를 적용한 뒤, 변경분을 동기화하고, 원본과 교체하는 방식으로 동작한다.

</details>

---

## Q5. CI/CD 파이프라인의 보안을 강화하는 Supply Chain Security 전략을 설명하시오. `고급`

<details>
<summary>답안 보기</summary>

### 등장 배경

2020년 SolarWinds 사건(빌드 시스템 침해로 18,000+ 고객에 악성 코드 배포), 2021년 Log4j 사건(오픈소스 라이브러리 취약점으로 전 세계 시스템 영향)이 발생하면서 소프트웨어 공급망 보안이 업계 최우선 과제가 되었다.

### 소프트웨어 공급망 보안 위협

```
코드 → 빌드 → 아티팩트 → 배포 → 실행
 ↑        ↑        ↑         ↑       ↑
의존성   빌드환경  이미지    레지스트리  런타임
변조     탈취     변조       변조      취약점
```

각 단계에서 공격이 가능하다. 의존성에 악성 코드를 삽입하거나, 빌드 서버를 침해하여 이미지를 변조하거나, 레지스트리의 이미지를 교체할 수 있다.

### 방어 전략

| 계층 | 도구/방법 | 설명 |
|------|-----------|------|
| 코드 | Dependabot, Renovate | 의존성 자동 업데이트 — 알려진 취약점(CVE)이 있는 라이브러리를 자동으로 최신 버전으로 PR 생성 |
| 빌드 | SLSA Framework | 빌드 출처(Provenance) 증명 — "이 아티팩트가 이 소스 코드에서 이 빌드 시스템으로 생성되었다"는 것을 암호학적으로 증명 |
| 서명 | Cosign (Sigstore) | 컨테이너 이미지 서명/검증 — 이미지가 변조되지 않았음을 확인 |
| SBOM | Syft, Trivy | 소프트웨어 구성 요소 목록(Software Bill of Materials) 생성 — 이미지에 포함된 모든 라이브러리와 버전 목록 |
| 정책 | Kyverno, OPA | 서명되지 않은 이미지 배포 차단 — 클러스터 수준에서 검증되지 않은 이미지를 거부 |
| 레지스트리 | Notary v2 | 이미지 무결성 보장 |

### SLSA 레벨

**SLSA(Supply-chain Levels for Software Artifacts)**는 Google이 주도하는 소프트웨어 공급망 보안 프레임워크이다. 4단계로 보안 수준을 정의한다:

| 레벨 | 요구사항 |
|------|----------|
| SLSA 1 | 빌드 프로세스 문서화 — "어떻게 빌드하는지" 기록 |
| SLSA 2 | 호스팅된 빌드 서비스 사용, 버전 관리된 소스 — 로컬 빌드 금지 |
| SLSA 3 | 감사 가능한 빌드, 출처(Provenance) 자동 생성 및 검증 |
| SLSA 4 | 밀폐(Hermetic) 빌드(외부 네트워크 차단), 2인 이상 코드 리뷰 |

</details>

---

## 참고문헌 (References)

- [SLSA Framework 공식](https://slsa.dev/)
- [Sigstore / Cosign - 컨테이너 이미지 서명](https://docs.sigstore.dev/)
- [CNCF Platforms White Paper](https://tag-app-delivery.cncf.io/whitepapers/platforms/)
- [Backstage 공식 문서](https://backstage.io/docs/overview/what-is-backstage)
- [OPA / Gatekeeper - 정책 엔진](https://open-policy-agent.github.io/gatekeeper/)
