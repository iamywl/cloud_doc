# 알림 설계 & 인시던트 관리

## 등장 배경

초기 모니터링 시스템은 단순한 임계값 기반 알림을 사용했다. "CPU > 80%이면 이메일 전송", "디스크 > 90%이면 SMS 전송" 같은 규칙이었다. 이 방식에는 두 가지 심각한 문제가 있었다:

1. **과도한 알림(Alert Fatigue)**: CPU가 80%를 넘는 것은 트래픽 피크 시간에 자연스러운 현상일 수 있다. 이런 무의미한 알림이 하루 50건씩 발생하면, 정작 서비스 다운 같은 **진짜 중요한 알림까지 무시**하게 된다. PagerDuty의 2023 State of Digital Operations 보고서에 따르면, 알림의 33%가 대응이 필요 없는 노이즈였다.

2. **체계 없는 대응**: 장애가 발생했을 때 "누가 대응하는가", "어떤 순서로 조치하는가", "이해관계자에게 언제 알리는가"가 정해져 있지 않으면, 복구 시간이 배로 늘어난다.

이러한 문제를 해결하기 위해 **Symptom 기반 알림 설계**와 **구조화된 인시던트 관리 프로세스**가 정립되었다.

## 알림 설계 원칙: 왜 Symptom 기반인가

| 원칙 | 설명 | 구체적 예시 |
|------|------|-----------|
| **Symptom 기반** | 원인(Cause)이 아닌 사용자가 체감하는 증상(Symptom) 기준 | CPU 90% → 알림 X, HTTP 5xx 비율 1% → 알림 O |
| **Actionable** | 알림 수신 시 반드시 취할 조치가 있어야 함 | "디스크 90%" → 무엇을 해야 하는지 불명확. "24시간 내 디스크 고갈 예상" → 확장 또는 정리 |
| **런북 연결** | 모든 알림에 대응 절차 문서(런북) 링크 포함 | 야간 On-Call 엔지니어가 처음 보는 알림이어도 런북을 따라 대응 가능 |
| **적절한 임계값** | 너무 민감하면 노이즈, 너무 둔감하면 장애 놓침 | `for: 5m` 설정으로 5분 연속 조건 충족 시에만 알림 발생 |

```
나쁜 알림: "CPU 사용률 > 90%"
  → CPU가 높아도 서비스는 정상일 수 있음 (JIT 컴파일, GC 등)
  → 결과: 무의미한 알림이 반복되어 진짜 알림도 무시

좋은 알림: "HTTP 5xx 비율 > 1% (5분 지속)"
  → 사용자에게 실제 영향이 있는 증상
  → 결과: 알림이 오면 반드시 대응이 필요함을 신뢰
```

## 심각도별 알림 분류

알림을 심각도별로 분류하여 **적절한 채널과 대응 시간**을 지정한다. 모든 알림을 동일하게 처리하면 정작 P1 장애 시 다른 알림에 묻힐 수 있다.

| 심각도 | 채널 | 대응 시간 | 예시 |
|--------|------|-----------|------|
| **P1 Critical** | PagerDuty 전화 호출 (수면 중에도 깨움) | 즉시 (5분 이내) | 서비스 완전 다운, 데이터 손실 |
| **P2 High** | Slack #alerts 채널 (즉시 확인 필요) | 30분 내 | 에러율 급증, 성능 심각 저하 |
| **P3 Medium** | Slack #monitor 채널 (업무 시간 확인) | 업무 시간 내 | 디스크 80%, 인증서 7일 내 만료 |
| **P4 Low** | 대시보드에 표시 (주간 리뷰 시 확인) | 다음 스프린트 | 비정상 트래픽 패턴, 경미한 성능 이슈 |

## Alert Fatigue 방지: 구체적 메커니즘

**Alert Fatigue(알림 피로)**란 과도한 알림으로 인해 엔지니어가 알림에 둔감해져 중요한 알림까지 무시하게 되는 현상이다. SNR(Signal-to-Noise Ratio, 유의미한 알림 / 전체 알림)이 80% 미만이면 Alert Fatigue 위험이 있다.

### 1. 그룹핑 (Grouping): 동일 원인의 알림을 하나로 묶기

```
문제: Kubernetes 노드 1대에 Pod 10개가 동시에 OOM(Out of Memory)으로 죽으면
      10개의 개별 알림이 발생 → 알림 폭풍

해결: AlertManager의 group_by 설정으로 동일 원인 알림을 묶음
      group_by: ['alertname', 'cluster', 'namespace']
      → "namespace=production에서 OOMKilled 알림 10건" 이라는 1개 알림으로 통합

작동 원리:
  1. AlertManager가 수신한 알림의 group_by 레이블 값이 동일한 것을 모음
  2. group_wait (기본 30초) 동안 추가 알림을 기다림
  3. 대기 시간이 끝나면 모아진 알림을 하나의 그룹 알림으로 전송
  4. 이후 group_interval (기본 5분) 간격으로 변경사항만 전송
```

### 2. 억제 (Inhibition): 상위 알림이 하위 알림을 자동 차단

```
문제: 노드가 다운되면 → 노드 다운 알림 + 해당 노드의 모든 Pod 알림이 동시 발생
      실제 원인은 하나(노드 다운)인데 수십 개 알림이 쏟아짐

해결: AlertManager의 inhibit_rules로 인과관계 정의
      "NodeDown 알림이 활성화되면, 해당 node 레이블이 동일한 Pod 관련 알림을 억제"

작동 원리:
  1. source_match: 억제를 트리거하는 상위 알림 조건 (예: alertname=NodeDown)
  2. target_match_re: 억제될 하위 알림 조건 (예: alertname=Pod.*)
  3. equal: ['node'] → source와 target의 node 레이블이 같을 때만 억제
  4. NodeDown이 해제되면 억제도 자동 해제
```

### 3. 무음 (Silence): 계획된 작업 시 임시 비활성화

```
사용 시점: 계획된 배포, 인프라 점검, 노드 교체 작업 시
설정 방법: AlertManager UI 또는 API로 시간/조건 기반 Silence 생성
주의: Silence는 반드시 만료 시간을 설정하여 영구 무음을 방지
```

### 4. 정기 리뷰

```
월 1회: 다음 항목을 분석하여 알림 품질 개선
  - 미대응 알림 (아무도 반응하지 않은 알림 → 불필요한 알림일 가능성)
  - 반복 알림 (동일 알림이 매주 발생 → 근본 원인 해결 필요)
  - 대응 시간 분석 (P1 알림의 평균 대응 시간이 5분 초과 시 프로세스 개선)
목표: SNR(Signal-to-Noise Ratio) > 80%
```

## AlertManager 설정 예시

```yaml
route:
  receiver: 'slack-default'
  group_by: ['alertname', 'cluster', 'namespace']
  group_wait: 30s       # 첫 알림 수신 후 30초 동안 추가 알림 대기
  group_interval: 5m    # 그룹 내 변경사항이 있으면 5분 간격으로 재전송
  repeat_interval: 4h   # 동일 알림이 해결되지 않으면 4시간 간격으로 반복
  routes:
    - match:
        severity: critical
      receiver: 'pagerduty-oncall'
      repeat_interval: 15m    # Critical은 15분 간격으로 반복 (빠른 확인 유도)
    - match:
        severity: warning
      receiver: 'slack-warning'

inhibit_rules:
  - source_match:
      alertname: NodeDown      # 이 알림이 활성화되면
    target_match_re:
      alertname: Pod.*         # Pod 관련 알림을 억제
    equal: ['node']            # 동일 노드에 해당하는 경우에만
```

## 인시던트 관리 프로세스

**인시던트(Incident)**란 서비스의 정상 운영을 방해하는 예상치 못한 사건을 의미한다.

```
감지 → 분류 → 대응 → 복구 → 사후 분석

1. 감지 (Detection)
   - 모니터링 알림 또는 고객 신고로 인시던트 인지
   - MTTD (Mean Time to Detect, 평균 감지 시간) 최소화가 핵심
   - 목표: 알림 기반 감지가 고객 신고보다 먼저 되어야 함

2. 분류 (Triage)
   - 심각도 판단 (SEV-1 ~ SEV-4)
   - 인시던트 커맨더(IC) 지정: 전체 대응을 조율할 책임자

3. 대응 (Response)
   - 커뮤니케이션 채널 개설 (Slack #incident-YYYYMMDD)
   - 상태 페이지(Status Page) 업데이트: 고객에게 현황 공유

4. 복구 (Recovery)
   - 긴급 조치 실행 (롤백, 스케일업, 트래픽 전환 등)
   - MTTR (Mean Time to Recovery, 평균 복구 시간) 최소화가 핵심

5. 사후 분석 (Post-Mortem)
   - 48시간 이내 포스트모템 작성
   - 근본 원인 분석 및 재발 방지 액션 도출
```

## 인시던트 역할

대규모 인시던트에서는 역할을 명확히 분리해야 혼란을 방지할 수 있다.

| 역할 | 책임 |
|------|------|
| **인시던트 커맨더 (IC)** | 전체 조율, 의사결정, 에스컬레이션 판단. 직접 디버깅하지 않고 조율에 집중 |
| **기술 리드** | 원인 분석, 수정 작업 수행. IC에게 기술적 상황을 보고 |
| **커뮤니케이션 리드** | 이해관계자/고객에게 상태 업데이트. 경영진, CS팀, 상태 페이지 관리 |
| **서기** | 타임라인 기록, 채팅 로그 정리. 포스트모템 작성의 기초 자료 생성 |

## 포스트모템 (Blameless Post-Mortem): 문화 구축 방법

### Blameless(비난 없는) 문화가 필요한 이유

인시던트의 근본 원인을 찾으려면 당사자가 **자신이 한 행동과 판단 과정을 솔직하게 공유**해야 한다. 그러나 비난받을 것이 두려우면 사실을 축소하거나 숨기게 되고, 진짜 원인을 찾지 못한다. 결국 동일한 장애가 반복된다.

### 조직 문화를 구축하는 구체적 방법

```
1. 경영진의 선언과 실천
   - "장애는 시스템/프로세스의 문제이지, 개인의 잘못이 아니다"를 공식화
   - 경영진이 직접 포스트모템 리뷰에 참여하여 비난 없는 분위기를 시범 보임

2. 질문 프레임워크 전환
   - 금지: "왜 이걸 확인하지 않았나?", "누가 이 코드를 작성했나?"
   - 권장: "시스템이 왜 이 상황을 감지하지 못했는가?",
          "어떤 안전장치가 있었다면 이 장애를 방지할 수 있었는가?"

3. 포스트모템 전사 공유
   - 포스트모템을 전사가 읽을 수 있는 내부 위키에 공개
   - 분기별 "Top Incidents" 리뷰를 전사 미팅에서 공유
   - 다른 팀이 유사 장애를 사전에 예방할 수 있게 함

4. 액션 아이템 추적 의무화
   - 모든 액션 아이템은 추적 시스템(Jira, Linear 등)에 등록
   - 다음 포스트모템 리뷰에서 이전 액션 아이템의 완료 여부 확인
   - 미완료 항목은 원인을 분석하여 재조정
```

### 포스트모템 템플릿

```markdown
## 포스트모템: [장애 제목]

### 요약
- 일시: YYYY-MM-DD HH:MM ~ HH:MM
- 심각도: SEV-1
- 영향: 사용자 N명, 에러율 X%

### 타임라인
| 시각 | 이벤트 |
|------|--------|
| 14:00 | 배포 시작 |
| 14:05 | 에러율 증가 알림 |
| 14:15 | 롤백 완료, 서비스 복구 |

### 근본 원인 (5 Whys)
1. 서비스 장애 → 2. DB 커넥션 고갈 → 3. 슬로우 쿼리
→ 4. 인덱스 누락 → 5. 스키마 리뷰 프로세스 부재

### 액션 아이템
| 우선순위 | 항목 | 담당자 | 기한 |
|----------|------|--------|------|
| P0 | DB 커넥션 풀 알림 추가 | @sre | 1주 내 |
| P1 | 스키마 리뷰 프로세스 도입 | @lead | 1개월 |
```

## 런북 (Runbook)

런북은 특정 알림에 대한 **단계별 대응 절차 문서**이다. On-Call 엔지니어가 야간에 처음 보는 알림을 받아도 런북을 따라 대응할 수 있어야 한다.

```markdown
## 알림: HighErrorRate

### 증상
HTTP 5xx 에러율이 1%를 초과하여 5분 이상 지속

### 확인 단계
1. Grafana 대시보드 확인: [링크]
2. 에러 로그 확인: `kubectl logs -l app=api --tail=100`
3. 최근 배포 확인: `kubectl rollout history deploy/api`

### 조치
- 최근 배포가 원인인 경우: 롤백 실행
  `kubectl rollout undo deploy/api`
- DB 관련 에러인 경우: DB 커넥션/슬로우 쿼리 확인
- 외부 의존성인 경우: Circuit Breaker 상태 확인

### 에스컬레이션
30분 내 해결 불가 시 → 팀 리드 호출
```

## 상태 페이지 (Status Page)

상태 페이지는 고객에게 서비스 상태를 투명하게 공유하는 외부 채널이다.

```
운영 원칙:
  - 인시던트 발생 즉시 상태 업데이트 (5분 이내)
  - 5~10분 간격으로 진행 상황 공유 ("원인 조사 중", "수정 배포 중" 등)
  - 복구 후 RCA(Root Cause Analysis, 근본 원인 분석) 요약 게시

도구: Statuspage.io (Atlassian), Cachet (오픈소스), Instatus
```

## 실무 팁

```
1. On-Call 알림 품질 벤치마크 (PagerDuty 2023 보고서, Google SRE Workbook 기준)
   - SNR(Signal-to-Noise Ratio): 80% 이상 목표
   - 주당 On-Call 호출: 교대당 2건 이하
   - 알림 → 대응 시간: P1은 5분 이내

2. 포스트모템 문화 정착의 핵심
   - 비난 없는(Blameless) 분위기가 전제
   - "누가 잘못했나"가 아닌 "시스템이 왜 허용했나"에 집중
   - 액션 아이템은 반드시 추적 시스템(Jira 등)에 등록하고 완료까지 추적

3. 클라우드별 인시던트 관리 서비스
   - AWS: AWS Systems Manager Incident Manager
   - GCP: Google Cloud Incident Management
   - Azure: Azure Monitor Alerts + Azure DevOps
   - SaaS: PagerDuty, OpsGenie, Incident.io
```

---

> **관련 자료**: [SRE 프랙티스](sre_practices.md) | [Prometheus/Grafana](prometheus_grafana.md)

---

## 참고문헌 (References)

- [Google SRE Book - Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)
- [Prometheus AlertManager 공식 문서](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [PagerDuty Incident Response Guide](https://response.pagerduty.com/)
- [PagerDuty 2023 State of Digital Operations](https://www.pagerduty.com/resources/reports/digital-operations/)
- [Atlassian Incident Management Handbook](https://www.atlassian.com/incident-management/handbook)
- [Google SRE Book - Postmortem Culture](https://sre.google/sre-book/postmortem-culture/)
