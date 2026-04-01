# DevOps/CI/CD - 중급 문제

---

## Q1. GitOps의 4대 원칙을 설명하고, Push 기반 CD 대비 장점을 서술하시오. `중급`

<details>
<summary>답안 보기</summary>

### 등장 배경

전통적 Push 기반 CI/CD에서는 Jenkins 같은 CI 서버가 `kubectl apply`를 실행하여 클러스터에 배포했다. 이를 위해 CI 서버에 클러스터의 admin 자격증명을 저장해야 했고, CI 서버 침해 시 클러스터 전체가 위험에 노출되었다. GitOps는 이 보안 문제와 상태 관리 문제를 해결하기 위해 2017년 Weaveworks가 제안한 운영 모델이다.

### GitOps 4대 원칙

| 원칙 | 설명 | 해결하는 문제 |
|------|------|---------------|
| 선언적 | 시스템의 원하는 상태를 YAML/JSON 코드로 기술 | "어떤 명령을 실행했는지"가 아닌 "어떤 상태여야 하는지"를 기록하여 재현 가능 |
| Git = SSOT | Git 저장소가 유일한 진실의 원천(Single Source of Truth) | 배포 이력이 CI 로그에 흩어지는 문제 해결 |
| PR로 변경 | 모든 변경은 PR 승인 후 반영 | 무단 변경 방지, 코드 리뷰 강제 |
| 자동 동기화 | Git 상태와 클러스터 상태를 자동으로 일치 | 수동 kubectl 변경에 의한 드리프트 방지 |

### Push vs Pull 비교 — Trust Domain(신뢰 도메인) 관점

**Trust Domain**이란 동일한 보안 경계 내에서 서로 신뢰할 수 있는 시스템들의 집합이다.

| 항목 | Push (전통 CI/CD) | Pull (GitOps) |
|------|-------------------|---------------|
| 배포 주체 | CI 서버가 kubectl apply | ArgoCD가 Git 감시 후 동기화 |
| 자격증명 위치 | CI 서버에 클러스터 admin 자격증명 저장 (Trust Domain 외부) | 클러스터 내부 ArgoCD만 접근 (Trust Domain 내부) |
| CI 침해 시 | 공격자가 클러스터에 임의 워크로드 배포 가능 | 공격자는 Git에만 접근 가능 (PR 보호로 차단) |
| 네트워크 방향 | 외부(CI) → 내부(클러스터) 인바운드 | 내부(ArgoCD) → 외부(Git) 아웃바운드만 |
| 감사 추적 | CI 로그 | Git 커밋 히스토리 (변경 요청자, 승인자, 시점 모두 기록) |
| Self-Healing | 없음 | 수동 변경 자동 복원 |

Pull 모델의 핵심 보안 이점: **클러스터 자격증명이 클러스터 밖으로 나가지 않으므로 공격 표면(attack surface)이 크게 줄어든다.**

</details>

---

## Q2. Terraform State 관리의 중요성과 팀 협업 시 모범 사례를 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### State가 왜 필수인가

**State**란 Terraform이 관리하는 인프라 리소스의 현재 상태를 기록한 JSON 파일(`terraform.tfstate`)이다.

클라우드 API는 "Terraform이 관리하는 리소스 목록"을 알려주지 않는다. AWS 계정에 VPC가 10개 있을 때, 그중 어떤 것이 Terraform이 만든 것인지 API만으로는 구분할 수 없다. State 파일이 이 매핑을 저장한다:

```
코드의 aws_vpc.main  ↔  실제 vpc-0abc123def456
```

`terraform plan`은 3자를 비교한다:
1. 코드(.tf): 원하는 상태
2. State: Terraform이 마지막으로 알고 있는 상태
3. 클라우드 API: 실제 현재 상태

State가 없으면 Terraform은 "이 VPC가 내가 관리하는 것인지" 알 수 없어 매번 모든 리소스를 새로 생성하려 시도한다.

### 모범 사례

| 사례 | 설명 |
|------|------|
| 원격 Backend | S3 + DynamoDB Lock으로 팀 공유 및 동시 수정 방지 — 두 명이 동시에 apply하면 DynamoDB Lock이 한 명을 차단 |
| 암호화 | State에 민감 정보(DB 비밀번호 등) 포함 가능, 반드시 암호화 |
| 환경 분리 | dev/staging/prod별 별도 State 파일 — dev apply가 prod에 영향 주지 않도록 |
| 서비스 분리 | network/database/app별 State 분리 (Blast Radius 축소) — 네트워크 실수가 DB를 삭제하지 않도록 |
| Drift Detection | 정기 `terraform plan`으로 수동 변경 감지 — 누군가 콘솔에서 직접 변경한 것을 발견 |
| State 간 참조 | `terraform_remote_state` 또는 SSM Parameter Store로 다른 State의 output 값 참조 |

</details>

---

## Q3. Blue/Green 배포와 Canary 배포를 비교하고, 각각 적합한 상황을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### 두 전략의 핵심 차이

| 항목 | Blue/Green | Canary |
|------|------------|--------|
| 방식 | 동일 인프라 2세트 준비, 로드 밸런서로 트래픽 100% 전환 | 새 버전에 소량(5%) 트래픽 전송, 메트릭 확인 후 점진적 증가 |
| 롤백 | 즉시 (로드 밸런서 설정 변경만으로 완료) | 빠름 (트래픽 비율을 0%로 변경) |
| 리소스 | 2배 필요 (Blue + Green 동시 운영) | 소폭 추가 (Canary Pod 1~2개) |
| 검증 수준 | 전환 전 수동 검증 (스테이징과 동일) | **실 트래픽**으로 점진적 검증 |
| 복잡도 | 중간 | 높음 (메트릭 수집, 자동 분석, 자동 롤백 구성 필요) |

### Canary 5% 시작의 근거

5%는 다음 기준의 균형점이다:
- **통계적 유의성**: 초당 1,000 RPS 서비스에서 5%는 50 RPS. 10분간 30,000 요청으로 0.1% 에러율 변화 감지 가능
- **피해 범위 제한**: 치명적 버그가 있어도 전체 사용자의 5%만 영향
- **인프라 비용**: 10개 Pod 중 1개만 Canary로 추가

### 적합 상황

**Blue/Green 적합**: 즉시 롤백 필수(금융/결제), DB 스키마 변경 없는 경우, 리소스 비용 감당 가능
**Canary 적합**: 대규모 사용자, 메트릭 기반 자동 검증이 가능한 환경, 점진적 위험 관리가 필요한 경우

</details>

---

## Q4. Chaos Engineering의 실천 단계와 Blast Radius 관리 방법을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### 등장 배경

분산 시스템은 부분적 장애가 불가피하다. 네트워크 지연, Pod 크래시, AZ 장애는 "발생할 수 있는 것"이 아니라 "언젠가 반드시 발생하는 것"이다. Netflix가 2011년 Chaos Monkey를 공개하면서 "의도적으로 장애를 주입하여 시스템의 약점을 사전에 발견하자"는 카오스 엔지니어링이 보편화되었다.

### 실천 단계

1. **정상 상태 정의**: SLI(Service Level Indicator) 기반 정상 지표 설정 (에러율 < 0.1%, P99 < 200ms)
2. **가설 수립**: "Pod 1개가 죽어도 서비스는 SLO를 유지할 것이다"
3. **실험 설계**: 장애 유형, 범위, 중단 조건 결정
4. **실험 실행**: 제어된 환경에서 장애 주입
5. **결과 분석**: 가설 검증, 약점 발견, 개선 조치

### Blast Radius 관리

**Blast Radius**란 장애 실험이 영향을 미치는 범위이다. 단계적으로 확대해야 한다:

| 단계 | 범위 | 예시 |
|------|------|------|
| 1단계 | 개발 환경 | 단일 Pod 종료 |
| 2단계 | 스테이징 | AZ 장애 시뮬레이션 |
| 3단계 | 프로덕션 (제한) | 특정 서비스 Pod 1개 |
| 4단계 | 프로덕션 (확대) | 전체 AZ 단절 |

긴급 중단 조건(Kill Switch)을 반드시 설정하고, SLO 위반 시 즉시 실험 중단한다.

</details>

---

## Q5. Feature Flag의 유형과 기술 부채 관리 방법을 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### Feature Flag가 기술적으로 가능한 이유 — 배포와 릴리즈의 분리

전통적으로 "배포"와 "릴리즈"는 동일했다 — 코드를 서버에 올리면 모든 사용자가 새 기능을 사용한다. Feature Flag는 이 둘을 분리한다.

원리: 새 기능의 코드를 조건문으로 감싸고, 외부 설정(Flag 서버)에 따라 실행 여부를 결정한다. 새 기능과 기존 기능이 모두 바이너리에 포함되어 있으므로, **재배포 없이** Flag를 켜고 끄는 것만으로 기능을 활성화/비활성화할 수 있다.

```python
if feature_flag.enabled("new_checkout", user_id):
    return new_checkout_flow()   # Flag ON
else:
    return legacy_checkout_flow()  # Flag OFF
```

### Flag 유형

| 유형 | 수명 | 용도 | 정리 주기 |
|------|------|------|-----------|
| 릴리즈 플래그 | 단기 (수일~수주) | 점진적 롤아웃 | 100% 전환 후 즉시 |
| 실험 플래그 | 중기 (수주~수개월) | A/B 테스트 | 실험 종료 후 |
| 운영 플래그 | 장기 | 킬 스위치, 유지보수 모드 | 연 1회 검토 |
| 권한 플래그 | 영구 | 프리미엄 기능 접근 제어 | 삭제 불가 |

### 기술 부채 관리

Feature Flag는 정리하지 않으면 코드 복잡도를 증가시키는 기술 부채가 된다:

- 플래그 만료일 설정 (생성 시 TTL 지정)
- 정기 정리 스프린트 (분기 1회)
- 코드 내 `@deprecated_flag` 주석으로 추적
- 사용하지 않는 플래그 자동 감지 도구 활용 (예: Unleash의 stale flag 감지)

</details>

---

## Q6. 모노레포(Monorepo)와 멀티레포(Polyrepo)의 CI/CD 전략 차이를 설명하시오. `중급`

<details>
<summary>답안 보기</summary>

### 핵심 개념

**모노레포(Monorepo)**란 여러 서비스/프로젝트를 하나의 Git 저장소에서 관리하는 방식이다 (예: Google, Meta). **멀티레포(Polyrepo)**는 서비스마다 별도의 Git 저장소를 사용하는 방식이다.

| 항목 | 모노레포 | 멀티레포 |
|------|----------|----------|
| 코드 관리 | 모든 서비스가 하나의 저장소 | 서비스별 별도 저장소 |
| CI 트리거 | 변경 영향 범위 분석 필요 | 저장소별 독립 트리거 |
| 의존성 관리 | 통합 관리, 원자적 변경 (여러 서비스를 한 커밋으로 수정) | 버전 호환성 관리 필요 |
| 빌드 최적화 | nx, turborepo로 변경 서비스만 빌드 | 자연스럽게 분리 |
| 코드 공유 | 쉬움 (같은 저장소) | 패키지 레지스트리 필요 |
| 팀 자율성 | 낮음 (공통 규칙) | 높음 (독립 운영) |

**모노레포 CI 핵심**: `affected` 명령으로 변경된 서비스와 의존 서비스만 빌드/테스트하여 효율성 확보. 예: `nx affected:build`는 git diff를 분석하여 변경된 패키지와 그에 의존하는 패키지만 빌드한다.

</details>

---

## Q7. DORA 메트릭 4가지를 설명하고, 개선 전략을 서술하시오. `중급`

<details>
<summary>답안 보기</summary>

### DORA란

**DORA(DevOps Research and Assessment)**는 Google Cloud 산하 연구 팀으로, 매년 전 세계 수천 개 조직의 DevOps 성숙도를 조사하여 Accelerate State of DevOps Report를 발행한다.

### DORA 4대 메트릭 (2023 Accelerate State of DevOps Report 기준)

아래 수치는 **2023년 보고서** 기준이다. DORA 메트릭의 구체적 수치와 등급 기준은 매년 업데이트되므로, 벤치마크 시 반드시 해당 연도의 보고서를 확인해야 한다.

| 메트릭 | 정의 | Elite 수준 (2023) |
|--------|------|-----------|
| **배포 빈도** (Deployment Frequency) | 프로덕션 배포 횟수 | 하루 여러 번 |
| **리드 타임** (Lead Time for Changes) | 커밋~프로덕션까지 소요 시간 | 1시간 미만 |
| **변경 실패율** (Change Failure Rate) | 배포 후 장애/롤백/핫픽스가 필요했던 비율 | 0~15% |
| **복구 시간** (MTTR, Mean Time to Recovery) | 장애 발생~복구까지 시간 | 1시간 미만 |

### 개선 전략

- **배포 빈도 향상**: 파이프라인 자동화, Trunk-Based Development(장기 브랜치 대신 짧은 수명의 브랜치 사용)
- **리드 타임 단축**: 테스트 병렬화, 빌드 캐싱, 승인 프로세스 간소화
- **변경 실패율 감소**: 테스트 커버리지 강화, Canary 배포로 점진적 검증, Feature Flag로 리스크 제어
- **MTTR 단축**: 모니터링/알림 고도화, 런북(Runbook, 장애 대응 절차 문서) 정비, 자동 롤백 구성

</details>

---

## 참고문헌 (References)

- [DORA - Accelerate State of DevOps Report 2023](https://dora.dev/research/)
- [ArgoCD 공식 문서 - GitOps](https://argoproj.github.io/cd/)
- [Terraform State Management - HashiCorp](https://developer.hashicorp.com/terraform/language/state)
- [Martin Fowler - Feature Toggles](https://martinfowler.com/articles/feature-toggles.html)
- [Martin Fowler - CanaryRelease](https://martinfowler.com/bliki/CanaryRelease.html)
