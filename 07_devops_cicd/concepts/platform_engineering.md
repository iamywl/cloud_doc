# 플랫폼 엔지니어링 (Platform Engineering)

## 등장 배경

DevOps 운동은 "개발(Dev)과 운영(Ops)의 벽을 허물자"는 목표로 시작되었다. 그러나 현실에서는 새로운 문제가 발생했다:

1. **인지 과부하(Cognitive Overload)**: DevOps의 "You Build It, You Run It" 원칙에 따라 개발자가 코드 작성뿐 아니라 Kubernetes, Terraform, Prometheus, ArgoCD, Vault 등 수십 개의 인프라 도구까지 직접 관리해야 했다. 2022 CNCF Survey에 따르면 CNCF 프로젝트만 150개 이상이며, 개발자가 이 모든 도구를 이해하고 운영하는 것은 비현실적이다.
2. **팀마다 다른 방식**: 표준 없이 각 팀이 자체적으로 CI/CD, 모니터링, 인프라를 구축하면서 조직 전체의 일관성이 무너졌다. A팀은 Jenkins, B팀은 GitHub Actions, C팀은 GitLab CI를 쓰면서 운영 지식의 공유가 불가능해졌다.
3. **티켓 병목**: 중앙 운영팀이 모든 인프라 요청을 처리하는 방식도 한계가 있었다. 개발자가 DB 한 대를 요청하면 운영팀의 티켓 큐에서 수일간 대기해야 했다.

**플랫폼 엔지니어링**은 이 문제를 해결하기 위해 등장했다. 핵심 아이디어: **인프라의 복잡성을 추상화한 내부 개발자 플랫폼(IDP, Internal Developer Platform)을 구축하여, 개발자가 인프라 전문 지식 없이도 셀프서비스로 인프라를 프로비저닝하고 앱을 배포할 수 있게 한다.**

Gartner는 2023년 보고서에서 "2026년까지 대기업의 80%가 플랫폼 엔지니어링 팀을 갖출 것"이라 예측했다 (Gartner, "What Is Platform Engineering?", 2023).

```
전통적 방식:
  개발자 → 운영팀에 요청 → 티켓 대기 → 수동 프로비저닝 (수일 소요)

플랫폼 엔지니어링:
  개발자 → IDP 셀프서비스 → 자동 프로비저닝 (수분 소요)
```

## IDP (Internal Developer Platform) 구성 (How)

**IDP(Internal Developer Platform)**란 개발자가 인프라와 배포를 셀프서비스로 수행할 수 있도록 조직 내부에 구축하는 도구와 워크플로우의 집합이다.

```
┌────────────────────────────────────────────┐
│           개발자 포털 (Backstage 등)         │
│  [서비스 카탈로그] [문서] [템플릿] [API 목록]  │
└──────────────────┬─────────────────────────┘
                   │
┌──────────────────▼─────────────────────────┐
│           셀프서비스 레이어                   │
│  [프로젝트 생성] [인프라 요청] [환경 생성]     │
└──────────────────┬─────────────────────────┘
                   │
┌──────────────────▼─────────────────────────┐
│           자동화 레이어                       │
│  [CI/CD] [IaC] [GitOps] [보안 정책]          │
└──────────────────┬─────────────────────────┘
                   │
┌──────────────────▼─────────────────────────┐
│           인프라 레이어                       │
│  [Kubernetes] [클라우드] [DB] [모니터링]      │
└────────────────────────────────────────────┘
```

개발자는 최상위 레이어(개발자 포털)만 접하고, 아래 레이어의 복잡성은 플랫폼 팀이 관리한다.

## Backstage (CNCF 프로젝트) (What)

**Backstage**는 Spotify가 개발한 오픈소스 개발자 포털 프레임워크이다. 2020년에 CNCF에 기증되었으며, 현재 incubating 단계이다.

| 핵심 기능 | 설명 |
|-----------|------|
| **소프트웨어 카탈로그** | 모든 서비스/라이브러리/인프라를 등록하고 검색 — 소유자, 의존성, SLO를 한눈에 파악 |
| **소프트웨어 템플릿** | 표준화된 프로젝트 스캐폴딩 (Cookiecutter) — 버튼 클릭으로 새 서비스 프로젝트 생성 |
| **TechDocs** | 코드 저장소 내 문서를 자동 수집/렌더링 — docs-as-code 방식 |
| **플러그인 시스템** | Kubernetes, CI/CD, 모니터링 등 통합 — 150+ 커뮤니티 플러그인 |
| **API 문서** | OpenAPI/gRPC 스펙 자동 수집 및 표시 |

```yaml
# Backstage catalog-info.yaml — 서비스를 카탈로그에 등록하는 메타데이터 파일
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  annotations:
    github.com/project-slug: org/payment-service
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: team-payments
  dependsOn:
    - component:user-service
    - resource:payments-db
```

## 골든 패스 (Golden Path)

**골든 패스**란 플랫폼 팀이 제공하는 "검증된 기술 스택과 워크플로우의 표준 조합"이다. 개발자가 골든 패스를 따르면 인프라 설정, CI/CD 구성, 모니터링 연동 등이 자동으로 완료된다.

### 기술적 구현 상세

골든 패스는 다음 구성요소를 하나의 패키지로 묶어 제공한다:

```
1. 프로젝트 템플릿 (Backstage Software Template)
   - Backstage UI에서 "새 서비스 생성" 클릭
   - 서비스 이름, 언어(Go/Python/Java), DB 필요 여부 등을 입력
   - 템플릿 엔진(Cookiecutter/Yeoman)이 다음을 자동 생성:
     ├─ 소스 코드 스캐폴딩 (Dockerfile, Makefile, 디렉토리 구조)
     ├─ CI/CD 워크플로우 (.github/workflows/ci.yml, cd.yml)
     ├─ Kubernetes 매니페스트 (Helm chart 또는 Kustomize)
     ├─ 모니터링 설정 (Prometheus ServiceMonitor, Grafana 대시보드 JSON)
     ├─ ArgoCD Application 매니페스트
     └─ Backstage catalog-info.yaml (카탈로그 자동 등록)

2. 인프라 모듈 (Crossplane/Terraform)
   - 템플릿에서 "PostgreSQL 필요"를 선택하면:
     └─ Crossplane Claim YAML이 자동 생성 → K8s API로 RDS 인스턴스 프로비저닝
     └─ 연결 정보(host, port, password)가 Kubernetes Secret으로 자동 주입

3. 표준 CI/CD 파이프라인
   - 조직 전체에서 공유하는 GitHub Actions Reusable Workflow
   - lint → test → build → scan → deploy 단계가 이미 정의되어 있음
   - 개발 팀은 이 워크플로우를 호출만 하면 됨

4. 관측성(Observability) 자동 연동
   - Prometheus: ServiceMonitor CRD 자동 생성 → 메트릭 수집 시작
   - Grafana: 표준 대시보드 자동 프로비저닝
   - 로깅: FluentBit/Fluentd가 stdout 로그를 자동 수집
```

핵심 원칙: **골든 패스는 강제하지 않는다.** 개발자가 골든 패스를 벗어나는 것(예: 표준이 아닌 언어 사용)도 허용하지만, 그 경우 인프라 설정을 직접 관리해야 한다. 이 "당근" 방식이 강제보다 효과적이다 — 대부분의 팀은 자발적으로 골든 패스를 선택한다.

## 개발자 경험 (DX, Developer Experience)

**DX(Developer Experience)**란 개발자가 개발 도구와 프로세스를 사용할 때 느끼는 효율성과 만족도를 의미한다. UX가 사용자 경험이라면, DX는 개발자 경험이다.

| DX 지표 | 측정 방법 | 목표 |
|---------|-----------|------|
| **온보딩 시간** | 새 개발자가 첫 PR까지 걸리는 시간 | < 1일 |
| **배포 빈도** | 하루 평균 배포 횟수 | > 1회/팀 |
| **리드 타임** | 커밋~프로덕션 배포까지 시간 | < 1시간 |
| **인지 부하** | 개발자가 알아야 할 도구/프로세스 수 | 최소화 |
| **대기 시간** | 인프라 요청~프로비저닝까지 시간 | < 10분 |

## DORA 메트릭

**DORA(DevOps Research and Assessment)**는 Google Cloud 산하 연구 팀으로, 매년 전 세계 수천 개 조직의 DevOps 성숙도를 조사하여 Accelerate State of DevOps Report를 발행한다. 아래 수치는 **2023 Accelerate State of DevOps Report** 기준이다 (DORA 메트릭의 구체적 수치는 매년 업데이트되므로 반드시 연도를 확인해야 한다).

| 메트릭 | Elite | High | Medium | Low |
|--------|-------|------|--------|-----|
| **배포 빈도** | 하루 여러 번 | 주 1회~월 1회 | 월 1회~6개월 1회 | 6개월+ |
| **리드 타임** | < 1시간 | 1일~1주 | 1주~1개월 | 1개월+ |
| **변경 실패율** | 0~15% | 16~30% | 16~30% | 46~60% |
| **복구 시간** | < 1시간 | < 1일 | < 1일 | 1주+ |

**변경 실패율(Change Failure Rate)**이란 프로덕션 배포 중 장애, 롤백, 핫픽스가 필요했던 비율이다. **복구 시간(MTTR, Mean Time to Recovery)**은 장애 발생부터 서비스가 정상으로 돌아오기까지의 평균 시간이다.

## 플랫폼 팀 운영 모델

```
플랫폼 팀의 역할:
  - 제품 마인드셋: 개발자가 고객
    → 플랫폼 기능을 "제품"처럼 기획/개발/운영한다
  - 공통 인프라/도구 제공 및 유지보수
  - 표준화와 자율성의 균형

팀 구성:
  - 플랫폼 PM: 개발자 요구 수집, 로드맵 관리
  - 플랫폼 엔지니어: IDP 구축 및 운영
  - SRE: 안정성, 모니터링, 인시던트 관리
```

## 주요 IDP 도구

| 도구 | 영역 | 설명 |
|------|------|------|
| **Backstage** | 개발자 포털 | 카탈로그, 템플릿, 플러그인 (CNCF incubating) |
| **Port** | 셀프서비스 | 노코드 IDP 구축 |
| **Humanitec** | 오케스트레이션 | Platform Orchestrator |
| **Kratix** | 플랫폼 API | Kubernetes CRD 기반 Promise — 개발자가 CRD로 인프라를 요청 |
| **Crossplane** | 인프라 | K8s API로 클라우드 리소스 관리 (CNCF graduated) |

## 실무 팁

```
1. IDP는 한 번에 완성하지 말고 MVP부터 점진적으로 구축
   - "가장 많이 반복하는 요청"부터 셀프서비스화
   - 예: DB 생성, 환경 프로비저닝, 프로젝트 스캐폴딩

2. 플랫폼 팀은 "제품 팀"처럼 운영해야 성공
   - 개발자를 "고객"으로 간주
   - NPS/설문으로 개발자 만족도 측정
   - 사용되지 않는 기능은 과감히 폐기

3. DORA 메트릭 벤치마크 (2023 Accelerate State of DevOps Report)
   - Elite 팀: 배포 빈도 일 수회, 리드 타임 < 1시간
   - Low 팀: 배포 빈도 6개월 이상, 리드 타임 > 1개월
   - Elite 팀은 Low 팀 대비 복구 시간이 6,570배 빠름
   (주의: 이 수치는 2023년 보고서 기준이며 매년 변동한다)
```

---

> **관련 자료**: [CI/CD 파이프라인](ci_cd_pipeline.md) | [GitOps](gitops.md)

---

## 참고문헌 (References)

- [CNCF Platforms White Paper](https://tag-app-delivery.cncf.io/whitepapers/platforms/)
- [Backstage 공식 문서 - CNCF 프로젝트](https://backstage.io/docs/overview/what-is-backstage)
- [DORA - Accelerate State of DevOps Report 2023](https://dora.dev/research/)
- [Team Topologies - Platform Teams](https://teamtopologies.com/)
- [Martin Fowler - Platform Engineering](https://martinfowler.com/articles/talk-about-platforms.html)
- [Gartner - What Is Platform Engineering? (2023)](https://www.gartner.com/en/articles/what-is-platform-engineering)
