# SLO 기반 대시보드 및 알림 설계 예제

## 등장 배경

전통적인 알림은 단순 임계값 기반이었다. "에러율 > 1%이면 알림"이라는 규칙은 두 가지 문제가 있었다:

1. **오탐(False Positive)**: 트래픽이 매우 적은 새벽에 에러 1건만 발생해도 에러율이 100%로 치솟아 알림이 발생한다. 실제 영향은 사용자 1명뿐인데도 P1 알림이 울린다.
2. **미탐(False Negative)**: 에러율이 0.5%로 임계값 이하라도, 이 상태가 30일간 지속되면 SLO를 위반할 수 있다. 느린 소진(Slow Burn)을 감지하지 못한다.

이를 해결하기 위해 Google SRE Workbook에서 **Burn Rate(소진 속도) 기반 Multi-Window 알림**을 제안했다. 이 방식은 "Error Budget이 얼마나 빨리 소진되고 있는가"를 기준으로 알림을 발생시켜, 오탐을 90% 이상 줄이면서도 느린 소진까지 감지할 수 있다 (Google SRE Workbook, Chapter 5 기준).

## 시나리오

API 서비스의 가용성 SLO 99.95%와 지연시간 SLO P99 < 300ms를 정의하고, Error Budget Burn Rate 기반 알림과 대시보드를 구축한다.

## SLO 정의

| SLI (측정 지표) | SLO (목표값) | 윈도우 | Error Budget (허용 오차) |
|----------------|-------------|--------|------------------------|
| 가용성: (2xx+3xx 응답 수) / 전체 요청 수 | 99.95% | 30일 롤링 | 0.05% = 월 21.6분 다운타임 허용 |
| 지연시간: P99 응답시간 < 300ms인 요청의 비율 | 99.9% | 30일 롤링 | 0.1% = 월 43.2분 SLO 미달 허용 |

## Sloth로 SLO 정의 (SLO as Code)

**Sloth**는 SLO 정의를 YAML로 작성하면 Prometheus 알림 규칙을 자동 생성해주는 오픈소스 도구이다.

```yaml
# slo.yaml — SLO 정의 파일
version: "prometheus/v1"
service: "api-server"
labels:
  team: platform
slos:
  - name: "api-availability"
    objective: 99.95        # SLO 목표: 99.95%
    description: "API 가용성 SLO"
    sli:
      events:
        error_query: |      # 에러로 간주할 요청 (분자)
          sum(rate(http_requests_total{
            job="api-server", status=~"5.."
          }[{{.window}}]))
        total_query: |      # 전체 요청 (분모)
          sum(rate(http_requests_total{
            job="api-server"
          }[{{.window}}]))
    alerting:
      name: ApiAvailability
      labels:
        team: platform
      page_alert:           # P1: PagerDuty 호출
        labels:
          severity: critical
      ticket_alert:         # P3: Jira 티켓 생성
        labels:
          severity: warning
```

```bash
# Sloth가 위 YAML을 읽어 Prometheus Recording Rules + Alerting Rules 자동 생성
sloth generate -i slo.yaml -o /etc/prometheus/rules/
```

## Burn Rate 알림 규칙: 작동 원리

### Burn Rate란 무엇인가

```
Burn Rate = 실제 에러 소비 속도 / 정상 소비 속도

- Burn Rate 1 = 30일에 걸쳐 Error Budget을 정확히 소진하는 속도
- Burn Rate 10 = 정상의 10배 빠른 속도 → 3일에 Budget 소진
- Burn Rate 14.4 = 정상의 14.4배 → 약 2일에 Budget 소진

왜 14.4인가?
  SLO 99.95%의 Error Budget = 0.05%
  1시간 윈도우에서 14.4x로 소진하면:
  30일 / 14.4 = 약 2.08일 (50시간)에 전체 Budget 소진
  → 즉각 대응이 필요한 속도
```

### Multi-Window 알림: 왜 두 개의 윈도우를 사용하는가

단일 윈도우(예: 1시간)만 사용하면, 1시간 전의 짧은 스파이크가 윈도우 내에 포함되어 오탐이 발생한다. **Long Window(추세 확인)와 Short Window(현재 상태 확인)를 AND 조건으로 결합**하면 오탐을 크게 줄일 수 있다.

```yaml
# Sloth가 자동 생성한 알림 규칙 (Multi-Window)
groups:
  - name: api-availability-alerts
    rules:
      # Fast Burn (1h/5m) - 수 시간 내 버짓 소진 예상
      - alert: ApiAvailabilityFastBurn
        expr: |
          (
            # Long Window: 1시간 평균 에러율이 14.4배 초과 (추세 확인)
            slo:sli_error:ratio_rate1h{sloth_id="api-availability"} > (14.4 * 0.0005)
            and
            # Short Window: 최근 5분도 여전히 14.4배 초과 (현재도 진행 중 확인)
            slo:sli_error:ratio_rate5m{sloth_id="api-availability"} > (14.4 * 0.0005)
          )
        labels:
          severity: critical
        annotations:
          summary: "API 가용성 Error Budget 빠르게 소진 중"
          runbook_url: "https://wiki/runbook/api-availability"

      # Slow Burn (3d/6h) - 주 단위 초과 소진
      - alert: ApiAvailabilitySlowBurn
        expr: |
          (
            # Long Window: 3일 평균 에러율이 1배 초과 (느리지만 꾸준한 소진)
            slo:sli_error:ratio_rate3d{sloth_id="api-availability"} > (1 * 0.0005)
            and
            # Short Window: 최근 6시간도 여전히 초과
            slo:sli_error:ratio_rate6h{sloth_id="api-availability"} > (1 * 0.0005)
          )
        labels:
          severity: warning
```

### Burn Rate 해석 가이드

| 윈도우 조합 | Burn Rate | 의미 | 대응 |
|------------|-----------|------|------|
| 1h + 5m | > 14.4x | 이 속도면 약 2일에 Budget 전부 소진 | P1: 즉시 대응 (PagerDuty 호출) |
| 6h + 30m | > 6x | 이 속도면 약 5일에 Budget 전부 소진 | P2: 빠른 대응 (업무 시간 내) |
| 3d + 6h | > 1x | 이 속도면 30일 만에 Budget 초과 소진 | P3: 티켓 생성 (다음 스프린트) |

## Grafana 대시보드 구성

```
SLO Overview Dashboard:
┌────────────────────────────────────────────────┐
│  API 가용성 SLO: 99.95%                        │
│  ┌──────────────┐  ┌──────────────────────────┐│
│  │ 현재: 99.97% │  │ Error Budget 잔량: 72%   ││
│  │ [게이지 차트] │  │ [████████░░] 15.6분 남음 ││
│  └──────────────┘  └──────────────────────────┘│
│                                                │
│  30일 추이 (시계열 차트)                         │
│  [───────────────────────── 99.95% 기준선 ──]  │
│  [실제 SLI 값 그래프: 기준선 위면 달성, 아래면 미달]│
│                                                │
│  Error Budget 소비 추이                         │
│  [일별 Error Budget 소비량 막대 차트]            │
│  → 특정 일자에 Budget 소비가 급증했다면          │
│     해당 일자의 인시던트/배포와 상관관계 분석      │
└────────────────────────────────────────────────┘
```

### 핵심 패널 PromQL

```promql
# 현재 가용성 (30일 롤링)
# increase(): 30일간 누적 증가량 계산
1 - (
  sum(increase(http_requests_total{status=~"5.."}[30d]))
  / sum(increase(http_requests_total[30d]))
)

# Error Budget 잔량 (%)
# sloth가 자동 생성한 recording rule 활용
1 - (
  slo:error_budget:ratio{sloth_id="api-availability"}
)

# Burn Rate (현재 1시간 기준)
# 0.0005 = Error Budget 비율 (1 - 0.9995)
# 결과가 1이면 정상 속도, 10이면 10배 빠른 소진
slo:sli_error:ratio_rate1h{sloth_id="api-availability"} / 0.0005
```

## Error Budget 정책 자동화

Error Budget 잔량에 따라 배포 파이프라인을 자동으로 제어할 수 있다. 이 정책은 개발팀과 SRE팀이 사전에 합의하여 수립해야 한다.

```
> 50%: 정상 운영, 배포 허용
  → CI/CD 파이프라인 정상 통과
  → 실험적 기능 배포 가능

25~50%: 주의, 배포 빈도 축소
  → Canary 배포의 관찰 시간을 기본의 2배로 연장
  → 예: 일반적으로 30분 관찰 → 1시간 관찰

< 25%: 위험, 안정성 작업 우선
  → 주간 안정성 리뷰 미팅 추가
  → 새 기능보다 버그 수정 및 성능 최적화 우선

0%: 배포 동결 (Feature Freeze)
  → CI/CD에서 프로덕션 배포 자동 차단
  → 버그 수정/롤백만 허용
  → Budget이 일정 수준 회복될 때까지 유지
```

## 월간 SLO 리뷰 템플릿

```
## 월간 SLO 리뷰 - [YYYY년 MM월]

### SLO 달성 현황
| SLI | SLO | 실제 | 달성 | Error Budget 잔량 |
|-----|-----|------|------|------------------|
| 가용성 | 99.95% | 99.97% | O | 60% 남음 |
| P99 지연 | 99.9% | 99.85% | X | 소진 |

### 주요 인시던트
- [날짜] 결제 서비스 장애 (12분 다운, Budget 55% 소비)
  → 근본 원인: DB 커넥션 풀 고갈
  → 포스트모템 링크: [URL]

### 액션 아이템
- 결제 서비스 Circuit Breaker 임계값 조정
- P99 지연시간 SLO 미달 원인 분석 및 최적화

### SLO 조정 논의
- P99 지연시간 SLO를 99.9% → 99.8%로 완화할 것인지
- 또는 성능 개선에 투자하여 현행 SLO를 유지할 것인지
```

## 실무 팁

```
1. SLO는 처음부터 완벽하게 설정할 필요 없다
   - 과거 3개월 데이터 기반으로 현실적 목표 설정
   - 분기마다 리뷰하여 조정
   - 처음에는 느슨하게, 점진적으로 엄격하게

2. Burn Rate Multi-Window 알림이 단일 임계값보다 우수한 이유
   - 단일 임계값: 짧은 스파이크에도 오탐 발생
   - Multi-Window: Long(추세) + Short(현재)를 AND 조건으로 결합
   - Google SRE Workbook에 따르면 오탐 90% 이상 감소

3. Error Budget 정책은 팀 전체 합의가 필수
   - 개발팀과 SRE팀이 함께 정책 수립 (일방적 강제는 역효과)
   - Budget 소진 시 배포 동결은 CI/CD 파이프라인에서 자동화 권장
   - Budget 상태를 주간 스탠드업에서 공유하여 팀 전체 인식 유지

4. SLO 도구 비교
   - Sloth: YAML 기반, Prometheus Rules 자동 생성, 가장 가벼움
   - Pyrra: Kubernetes CRD 기반, 웹 UI 제공, SLO 상태 시각화
   - Google Cloud SLO Monitoring: GCP 네이티브, 설정 간편
```

---

> **관련 자료**: [SRE 프랙티스](../concepts/sre_practices.md) | [알림/인시던트](../concepts/alerting_incident.md)

---

## 참고문헌 (References)

- [Google SRE Workbook - Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)
- [Sloth - SLO as Code](https://sloth.dev/)
- [Pyrra - SLO for Kubernetes](https://github.com/pyrra-dev/pyrra)
- [Prometheus Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Google Cloud SLO Monitoring](https://cloud.google.com/stackdriver/docs/solutions/slo-monitoring)
