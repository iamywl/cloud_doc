# 배포 전략 (Deployment Strategies)

## 등장 배경

초기 소프트웨어 배포는 단순했다. 서비스를 중지하고, 새 버전을 설치하고, 서비스를 다시 시작했다. 이 방식(Recreate)은 다운타임이 발생하지만 단순하고 확실했다.

그러나 서비스가 24시간 운영되고 사용자 규모가 수만~수백만 명이 되면서 다음 문제가 생겼다:
1. **다운타임 불가**: 전자상거래 사이트가 배포 때마다 5분씩 중단되면, 그 사이 발생하는 매출 손실은 무시할 수 없다.
2. **실패 비용 증가**: 전체 사용자에게 한 번에 새 버전을 배포했다가 버그가 있으면 모든 사용자가 영향을 받는다. Netflix 수준의 서비스에서 전체 배포 실패는 수백만 사용자에게 장애를 유발한다.
3. **롤백 지연**: 문제 발생 시 이전 버전으로 되돌리는 데 시간이 오래 걸리면 장애가 장기화된다.

이 문제들을 해결하기 위해 롤링, Blue/Green, Canary 등 다양한 배포 전략이 개발되었다. 각 전략은 **다운타임, 위험도, 리소스 비용, 복잡도** 사이의 트레이드오프를 서로 다르게 택한다.

## 왜 하나의 배포 전략이 아닌 여러 전략이 필요한가 (Why)

서비스의 특성에 따라 최적의 전략이 다르기 때문이다:
- 내부 관리 도구: 다운타임이 허용되므로 Recreate로 충분하다
- 일반 웹 서비스: 무중단이 필요하지만 복잡한 설정 없이 Rolling이면 충분하다
- 금융/결제 서비스: 즉시 롤백이 필수이므로 Blue/Green이 적합하다
- 대규모 사용자 서비스: 점진적 위험 관리가 필요하므로 Canary가 적합하다

## 배포 전략 비교 요약

| 전략 | 다운타임 | 롤백 속도 | 리소스 비용 | 복잡도 | 위험도 |
|------|----------|-----------|-------------|--------|--------|
| **재생성 (Recreate)** | O | 느림 | 낮음 | 낮음 | 높음 |
| **롤링 (Rolling)** | X | 보통 | 낮음 | 낮음 | 중간 |
| **Blue/Green** | X | 즉시 | 2배 | 중간 | 낮음 |
| **Canary** | X | 빠름 | 소폭 추가 | 높음 | 낮음 |
| **A/B 테스트** | X | 빠름 | 소폭 추가 | 높음 | 낮음 |

## 각 전략의 동작 방식 (How)

### 롤링 배포 (Rolling Deployment)

**롤링 배포**란 기존 인스턴스를 하나씩(또는 일정 수씩) 새 버전으로 교체하는 방식이다. Kubernetes의 기본 배포 전략이다.

```
시간 →
[v1][v1][v1][v1]  인스턴스를 하나씩 교체
[v2][v1][v1][v1]  maxSurge: 교체 과정에서 원래 replica 수 이상으로 추가 생성할 수 있는 Pod 수
[v2][v2][v1][v1]  maxUnavailable: 교체 과정에서 동시에 중단될 수 있는 Pod 수
[v2][v2][v2][v1]
[v2][v2][v2][v2]  완료
```

- 배포 중 v1/v2가 공존한다. API 응답 형식이 v1과 v2에서 다르면 클라이언트가 혼란을 겪으므로 **하위 호환성(backward compatibility)**이 필수이다.

### Blue/Green 배포

**Blue/Green 배포**란 동일한 인프라를 2세트(Blue, Green) 준비하고, 로드 밸런서의 트래픽 라우팅을 전환하여 배포하는 방식이다.

```
Phase 1: Blue(v1) 서비스 중
  [Load Balancer] ──→ [Blue: v1] ← 100% 트래픽
                      [Green: v2] ← 0% (준비 중)

Phase 2: 트래픽 전환
  [Load Balancer] ──→ [Blue: v1] ← 0% (대기)
                      [Green: v2] ← 100% 트래픽

롤백: 트래픽을 Blue로 다시 전환 (즉시 — 로드 밸런서 설정 변경만으로 완료)
```

**구현 방법**:
- Kubernetes: Service 셀렉터 변경 또는 Ingress 가중치
- AWS: ALB 타겟 그룹 스왑, Route 53 가중치 라우팅
- 주의: DB 스키마 변경 시 양쪽 버전 호환 필요 — Blue와 Green이 같은 DB를 공유하므로 v1과 v2 모두 동작하는 스키마여야 한다

### Canary 배포

**Canary 배포**란 새 버전을 전체 사용자 중 일부에게만 먼저 노출하고, 메트릭을 관찰하여 문제가 없으면 점진적으로 비율을 늘리는 방식이다. 이름은 광산에서 유독 가스를 감지하기 위해 카나리아 새를 먼저 보낸 것에서 유래했다.

```
단계별 트래픽 증가:
  5% (10분 관찰) → 25% (30분) → 50% (1시간) → 100%
       ↘ 이상 감지 시 즉시 0%로 롤백
```

#### 왜 첫 단계가 5%인가?

5%라는 수치는 다음 엔지니어링 기준의 균형점이다:

1. **통계적 유의성**: 에러율 측정에는 최소한의 요청 수가 필요하다. 서비스가 초당 1,000 요청(RPS)을 처리한다면 5%는 초당 50 요청이다. 10분간 관찰하면 30,000 요청을 수집하게 되어, 0.1% 수준의 에러율 변화도 감지할 수 있다. 반면 1%라면 초당 10 요청으로 통계적 노이즈가 커서 에러 탐지가 어렵다.
2. **피해 범위 제한**: 5%는 새 버전에 치명적 버그가 있어도 전체 사용자의 5%만 영향을 받으므로 피해를 제한할 수 있다.
3. **인프라 비용**: 10개 Pod 기준 5%는 1개의 Canary Pod만 추가하면 되므로 비용 부담이 적다.

이 수치는 업계 관행이며, 서비스 특성에 따라 조정한다. 트래픽이 적은 서비스는 10~20%로 시작하고, 결제 같은 크리티컬 서비스는 1~2%로 시작할 수 있다.

```
자동 프로모션 조건:
  - 에러율 < 1%
  - P99 응답시간 < 500ms
  - 비즈니스 메트릭 정상
```

#### Canary 구현 도구

| 도구 | 특징 |
|------|------|
| **Argo Rollouts** | Kubernetes CRD, 분석 기반 자동 프로모션 |
| **Flagger** | Istio/Linkerd/Nginx 연동, 자동 카나리 |
| **Istio** | VirtualService로 트래픽 비율 직접 제어 |
| **AWS App Mesh** | AWS 환경 서비스 메시 기반 카나리 |

### A/B 테스트 배포

**A/B 테스트 배포**란 사용자를 특정 기준(사용자 ID, 지역, 플랜 등)에 따라 그룹으로 나누고, 각 그룹에 다른 버전을 제공하여 비즈니스 지표(전환율, 클릭률 등)를 비교하는 방식이다.

```
사용자 세그먼트 기반 라우팅:
  [사용자 그룹 A: 60%] ──→ [버전 A] (기존 UI)
  [사용자 그룹 B: 40%] ──→ [버전 B] (새 UI)

라우팅 기준:
  - HTTP 헤더 (사용자 ID 해시)
  - 쿠키 값
  - 지역 (Geo-based)
  - 사용자 속성 (플랜, 가입일)
```

Canary는 **기술적 안정성 검증**(에러율, 응답시간)이 목적이고, A/B 테스트는 **비즈니스 가설 검증**(새 UI가 전환율을 높이는가?)이 목적이다. 통계적 유의성(p-value < 0.05 등)이 확보된 후 결과를 반영한다.

## Feature Flag (What)

### 왜 Feature Flag가 기술적으로 가능한가 — 배포와 릴리즈의 분리

전통적으로 "배포(deploy)"와 "릴리즈(release)"는 같은 의미였다. 코드를 서버에 올리면 곧바로 모든 사용자가 새 기능을 사용하게 되었다.

**Feature Flag(기능 플래그)**는 이 둘을 분리한다. 원리는 간단하다: 새 기능의 코드를 조건문(if/else)으로 감싸고, 외부 설정(Flag 서버, 환경변수, DB)에 따라 실행 여부를 결정한다.

```python
# 코드는 모든 서버에 배포되지만, Flag가 꺼져 있으면 기존 로직을 실행한다
if feature_flag.enabled("new_checkout", user_id):
    return new_checkout_flow()   # Flag ON인 사용자만 새 기능 실행
else:
    return legacy_checkout_flow()  # 나머지는 기존 기능 유지
```

이것이 가능한 기술적 이유:
1. **코드 경로 분기**: 새 기능과 기존 기능이 모두 바이너리에 포함되어 있으므로, 런타임에 어떤 경로를 실행할지 선택할 수 있다.
2. **외부 설정 주입**: Flag 상태를 코드가 아닌 외부(LaunchDarkly, Unleash 등의 Flag 서버, 또는 DB)에서 관리하므로 재배포 없이 기능을 켜고 끌 수 있다.
3. **사용자 단위 제어**: Flag 판정 시 user_id를 기준으로 할 수 있어, 특정 사용자 그룹에게만 새 기능을 노출할 수 있다.

| 유형 | 수명 | 용도 |
|------|------|------|
| 릴리즈 플래그 | 단기 | 점진적 롤아웃 후 제거 |
| 실험 플래그 | 중기 | A/B 테스트 후 제거 |
| 운영 플래그 | 장기 | 킬 스위치, 유지보수 모드 |
| 권한 플래그 | 영구 | 프리미엄 기능 접근 제어 |

## 배포 전략 선택 가이드

```
즉시 롤백이 필수인가?
  ├─ Yes → Blue/Green
  └─ No
       점진적 검증이 필요한가?
         ├─ Yes → Canary
         └─ No
              리소스 제약이 있는가?
                ├─ Yes → Rolling
                └─ No → Blue/Green
```

## DB 마이그레이션과 배포

DB 스키마 변경이 포함된 배포는 특별히 주의해야 한다. 배포 과정에서 v1과 v2가 동시에 동일 DB에 접근하기 때문이다.

**Expand-Contract 패턴**은 이 문제를 3단계로 해결한다:

```
1. Expand: 새 스키마 추가 (기존 호환 유지)
   - 새 컬럼을 nullable 또는 default 값으로 추가
   - v1 앱은 새 컬럼을 무시하므로 영향 없음

2. Migrate: v2에서 새 스키마 사용
   - v2 앱이 새 컬럼에 데이터를 쓰기 시작
   - 기존 데이터를 배경 작업(batch job)으로 마이그레이션

3. Contract: 이전 스키마 제거
   - v1이 완전히 제거된 후 기존 컬럼 삭제

v1 호환 → [v1 + v2 공존 가능] → v2 전용
```

## 클라우드별 배포 서비스 매핑

| 전략 | AWS | GCP | Azure |
|------|-----|-----|-------|
| Rolling | ECS Rolling Update, EKS | GKE Rolling | AKS Rolling |
| Blue/Green | CodeDeploy, ALB Target Swap | Cloud Run Revisions | App Service Slots |
| Canary | App Mesh + CloudWatch | GKE + Traffic Splitting | Traffic Manager |
| Feature Flag | AppConfig Feature Flags | Firebase Remote Config | App Configuration |

---

> **관련 자료**: [Canary 배포 예제](../examples/canary_deployment.md) | [GitOps](gitops.md)

---

## 참고문헌 (References)

- [Kubernetes Deployment Strategies](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#strategy)
- [Argo Rollouts - Progressive Delivery](https://argoproj.github.io/rollouts/)
- [Flagger - Progressive Delivery for Kubernetes](https://flagger.app/)
- [AWS CodeDeploy Deployment Types](https://docs.aws.amazon.com/codedeploy/latest/userguide/welcome.html)
- [Martin Fowler - CanaryRelease](https://martinfowler.com/bliki/CanaryRelease.html)
- [Martin Fowler - Feature Toggles](https://martinfowler.com/articles/feature-toggles.html)
