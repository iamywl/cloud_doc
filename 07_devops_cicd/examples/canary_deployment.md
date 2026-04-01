# Canary 배포 전략 실전 예제

## 등장 배경

전체 사용자에게 한 번에 새 버전을 배포하는 것은 위험하다. 테스트 환경에서는 발견되지 않았던 버그가 프로덕션의 실제 트래픽 패턴, 데이터 분포, 동시성 조건에서 나타날 수 있기 때문이다. Canary 배포는 **소수의 사용자에게 먼저 새 버전을 노출하고, 메트릭을 자동으로 분석하여 문제가 없을 때만 점진적으로 확대**하는 전략이다.

이 예제는 Kubernetes 환경에서 **Argo Rollouts**와 **Prometheus** 메트릭을 사용한 자동화된 Canary 배포를 구현한다.

## 시나리오

Kubernetes 환경에서 Argo Rollouts을 사용하여 API 서버의 Canary 배포를 구현한다. Prometheus 메트릭 기반으로 자동 프로모션/롤백을 수행한다.

## 전체 흐름

```
새 이미지 배포 → 5% Canary → 메트릭 분석 (5분)
  → 정상: 25% → 분석 (10분) → 50% → 분석 (15분) → 100%
  → 이상: 즉시 0%로 롤백
```

## Argo Rollouts 설정

**Argo Rollouts**는 Kubernetes의 기본 Deployment를 확장하여 Canary, Blue/Green 등 고급 배포 전략을 지원하는 CRD(Custom Resource Definition) 기반 컨트롤러이다.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: api-server
spec:
  replicas: 10    # 전체 Pod 수 — 5%는 이 중 1개 Pod에 해당
  strategy:
    canary:
      # 트래픽 비율 단계
      steps:
        - setWeight: 5           # 전체 트래픽의 5%를 Canary Pod로 라우팅
        - pause: { duration: 5m } # 5분간 대기하며 메트릭 수집
        - analysis:               # 자동 분석 실행 — 아래 AnalysisTemplate 참고
            templates:
              - templateName: success-rate
            args:
              - name: service-name
                value: api-server
        - setWeight: 25
        - pause: { duration: 10m }
        - setWeight: 50
        - pause: { duration: 15m }
        - setWeight: 100          # 100% 전환 — 배포 완료

      # 트래픽 관리 (Istio 연동)
      trafficRouting:
        istio:
          virtualService:
            name: api-server-vsvc
            routes:
              - primary

      # 롤백 조건
      abortScaleDownDelaySeconds: 30    # 롤백 시 Canary Pod를 30초 후 제거
  selector:
    matchLabels:
      app: api-server
  template:
    metadata:
      labels:
        app: api-server
    spec:
      containers:
        - name: api-server
          image: myregistry/api-server:v2.0.0
          ports:
            - containerPort: 8080
```

## 분석 템플릿 (AnalysisTemplate)

**AnalysisTemplate**은 Canary 배포 중 "이 배포가 정상인가?"를 자동으로 판단하는 규칙을 정의한다.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: success-rate
spec:
  args:
    - name: service-name
  metrics:
    # 성공률 검사
    - name: success-rate
      interval: 60s        # 60초마다 쿼리 실행
      count: 5             # 총 5회 실행
      successCondition: result[0] >= 0.99    # 성공률 99% 이상이면 통과
      failureLimit: 2      # 5회 중 2회 실패하면 전체 분석 실패 → 롤백
      provider:
        prometheus:
          address: http://prometheus:9090
          query: |
            sum(rate(http_requests_total{
              app="{{args.service-name}}",
              status=~"2.."
            }[2m])) /
            sum(rate(http_requests_total{
              app="{{args.service-name}}"
            }[2m]))

    # P99 응답시간 검사
    - name: latency-p99
      interval: 60s
      count: 5
      successCondition: result[0] < 0.5     # 0.5초(500ms) 미만이면 통과
      failureLimit: 2
      provider:
        prometheus:
          address: http://prometheus:9090
          query: |
            histogram_quantile(0.99,
              sum(rate(http_request_duration_seconds_bucket{
                app="{{args.service-name}}"
              }[2m])) by (le))
```

### histogram_quantile(0.99, ...) 쿼리 상세 설명

이 PromQL 쿼리는 **"최근 2분간의 HTTP 요청 중, 응답시간 기준 상위 1%를 제외한 나머지 99%의 요청이 몇 초 이내에 응답했는가"**를 계산한다.

동작 원리를 분해하면:

1. `http_request_duration_seconds_bucket`: Prometheus의 히스토그램(histogram) 메트릭이다. 히스토그램은 응답시간을 구간(bucket)별로 집계한다. 예: 0.1초 이하 1,000건, 0.25초 이하 1,800건, 0.5초 이하 1,950건, 1초 이하 2,000건.
2. `rate(...[2m])`: 최근 2분간의 초당 증가율을 계산한다. 이를 통해 "최근 2분간 초당 몇 건의 요청이 각 구간에 속했는가"를 구한다.
3. `sum(...) by (le)`: 모든 Pod의 데이터를 합산하되 `le`(less than or equal, 구간 상한값) 레이블은 유지한다.
4. `histogram_quantile(0.99, ...)`: 합산된 구간 데이터에서 99번째 백분위수를 보간(interpolation)으로 계산한다. 결과는 초 단위 숫자이다.

예시: 결과가 `0.35`이면 "99%의 요청이 350ms 이내에 응답했다"는 의미이다. `successCondition: result[0] < 0.5`이므로 P99가 500ms 미만이면 통과한다.

## Istio VirtualService

**Istio**는 서비스 메시(Service Mesh) 도구로, Pod 간 트래픽을 제어할 수 있다. **VirtualService**는 트래픽 라우팅 규칙을 정의하는 Istio 리소스이다.

```yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: api-server-vsvc
spec:
  hosts:
    - api-server
  http:
    - name: primary
      route:
        - destination:
            host: api-server-stable    # 기존 버전(v1) Pod들의 Service
          weight: 95
        - destination:
            host: api-server-canary    # 새 버전(v2) Pod의 Service
          weight: 5
          # Argo Rollouts이 배포 단계에 따라 이 weight 값을 자동으로 조정한다
          # 5 → 25 → 50 → 100
```

## Canary 배포 상태 확인

```bash
# Rollout 상태 확인
kubectl argo rollouts get rollout api-server --watch

# 출력 예시:
# Name:     api-server
# Status:   ◌ Progressing
# Strategy: Canary
#   Step:   2/8
#   SetWeight: 5
#   ActualWeight: 5
# Images:
#   myregistry/api-server:v1.9.0 (stable)
#   myregistry/api-server:v2.0.0 (canary)

# 수동 프로모션 (pause 상태에서 다음 단계로 진행)
kubectl argo rollouts promote api-server

# 수동 롤백 (Canary 중단, stable로 복원)
kubectl argo rollouts abort api-server
```

## 주요 메트릭 대시보드 (Grafana)

| 패널 | 쿼리 | 알림 기준 |
|------|------|-----------|
| 에러율 비교 | stable vs canary 5xx 비율 | canary 에러율 > stable 2배 |
| 응답시간 비교 | stable vs canary P99 | canary P99 > 500ms |
| 트래픽 비율 | canary 트래픽 비중 | 현재 단계 확인 |
| 비즈니스 메트릭 | 주문 성공률, 결제 완료율 | 비정상 하락 |

## Canary 배포 체크리스트

```
배포 전:
  [ ] 새 버전 스테이징 테스트 완료
  [ ] DB 마이그레이션 하위 호환 확인
  [ ] 분석 템플릿 메트릭 정상 수집 확인 (Prometheus에서 해당 메트릭이 존재하는지)
  [ ] 롤백 절차 확인

배포 중:
  [ ] 각 단계별 메트릭 정상 확인
  [ ] 에러 로그 모니터링
  [ ] 비즈니스 메트릭 이상 없음

배포 후:
  [ ] 100% 전환 후 10분 관찰
  [ ] 이전 버전 ReplicaSet 정리 (Argo Rollouts이 자동 처리)
  [ ] 배포 결과 팀 공유
```

## 롤백 시나리오

```
자동 롤백 조건 (AnalysisTemplate 실패):
  1. 성공률 99% 미만 2회 연속
  2. P99 응답시간 500ms 초과 2회 연속

롤백 시 동작:
  → Canary Pod 즉시 제거
  → Istio VirtualService weight를 100% Stable로 복원
  → Slack 알림 발송
  → 포스트모템(사후 분석 보고서) 작성
```

## 실무 팁

```
1. 카나리 분석 시간은 충분히 확보한다
   - 5분 관찰로는 저빈도 에러(예: 특정 사용자 조건에서만 발생하는 버그)를 발견할 수 없음
   - 최소 10분 이상, 트래픽이 적은 서비스는 30분 이상 관찰
   - 야간/주말처럼 트래픽이 적은 시간대에는 통계적 유의성 확보가 어려우므로 더 긴 관찰 필요

2. 비즈니스 메트릭을 반드시 포함한다
   - 에러율이 0%여도 비즈니스 로직 오류는 있을 수 있음
     예: HTTP 200을 반환하지만 결제 금액이 잘못 계산되는 경우
   - 주문 완료율, 결제 성공률 등을 분석 템플릿에 추가

3. 첫 카나리 배포는 수동 프로모션으로 시작
   - 자동 프로모션은 분석 템플릿이 검증된 후 적용
   - kubectl argo rollouts promote <name> 으로 수동 진행
   - 수동으로 몇 회 성공한 후 자동화로 전환

4. 롤백 후에는 반드시 원인 분석 수행
   - 자동 롤백 시 Slack 알림 + 포스트모템 이슈 자동 생성 권장
   - "왜 스테이징에서는 발견되지 않았는가?"를 분석하여 테스트 개선에 반영
```

---

> **관련 자료**: [배포 전략 개념](../concepts/deployment_strategies.md) | [GitOps](../concepts/gitops.md)

---

## 참고문헌 (References)

- [Argo Rollouts 공식 문서](https://argoproj.github.io/rollouts/)
- [Argo Rollouts - Analysis & Progressive Delivery](https://argoproj.github.io/rollouts/features/analysis/)
- [Istio - Traffic Management](https://istio.io/latest/docs/concepts/traffic-management/)
- [Prometheus 공식 문서 - Querying](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus 공식 문서 - Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [Flagger - Canary Deployments](https://flagger.app/)
