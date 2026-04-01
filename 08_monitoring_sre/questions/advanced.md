# 모니터링/SRE - 고급 문제

---

## Q1. 조직 내 SLO 문화를 도입하고 Error Budget 기반 운영 체계를 수립하는 전략을 설계하시오. `고급`

<details>
<summary>답안 보기</summary>

### 왜 SLO 문화 도입이 어려운가

SLO는 단순히 도구를 설치하는 것이 아니라, 개발팀과 운영팀이 **데이터 기반으로 의사결정하는 문화**를 만드는 것이다. 기술적 구현보다 조직적 합의가 더 어렵기 때문에 단계적 접근이 필요하다.

### 도입 로드맵

**Phase 1: SLI 선정 (2주)**

사용자 여정(User Journey, 사용자가 서비스를 이용하는 전체 과정) 분석으로 핵심 SLI를 도출한다.

- 가용성 SLI: 성공 응답(2xx+3xx) / 전체 요청
- 지연시간 SLI: P99 응답시간이 목표값 미만인 요청의 비율
- 정확성 SLI: 정상 처리된 트랜잭션(주문, 결제 등) 비율

핵심: CPU 사용률 같은 인프라 지표가 아닌, **사용자가 직접 체감하는 품질**을 수치화해야 한다.

**Phase 2: SLO 설정 (2주)**

- 과거 3개월 데이터를 분석하여 현실적 목표 설정 (처음부터 99.99%를 목표로 하지 않음)
- SLO는 SLA(고객 계약)보다 엄격하게 설정하여 Safety Margin 확보
- 30일 롤링 윈도우 기준 (항상 최근 30일 데이터로 계산)

**Phase 3: 계측 및 대시보드 (4주)**

- Prometheus + Sloth/Pyrra로 SLO Recording Rules + Burn Rate 알림 규칙 자동 생성
- Grafana SLO 대시보드 구축: 현재 SLI 값, Error Budget 잔량, Burn Rate 추이 시각화
- Error Budget 잔량을 실시간으로 표시하여 팀 전체가 현황을 인지

**Phase 4: 정책 수립 (2주)**

개발팀과 SRE팀이 **함께** 아래 정책에 합의한다. 일방적 강제는 역효과.

| Budget 상태 | 잔량 | 정책 |
|-------------|------|------|
| 충분 | > 50% | 공격적 기능 개발, 실험적 배포 허용 |
| 주의 | 25~50% | 배포 빈도 축소, Canary 관찰 시간 2배 |
| 위험 | < 25% | 안정성 작업 우선, 새 기능 배포 최소화 |
| 소진 | 0% | Feature Freeze (버그 수정/롤백만 허용) |

Error Budget이 효과적인 이유: 개발 속도와 안정성의 균형을 **감정이 아닌 객관적 숫자**로 결정한다. Budget이 충분하면 개발팀이 자유롭게 배포하고, 부족하면 안정화에 집중하는 것에 양 팀이 사전 합의한다.

**Phase 5: 문화 정착 (지속)**

- 월간 SLO 리뷰 미팅: SLO 달성률, Error Budget 소비 이유, 인시던트 분석
- SLO 달성률을 팀 성과 지표에 포함 (단, 100%를 목표로 하지 않음)
- Error Budget 소비가 크었던 사건은 포스트모템으로 기록하여 학습
- Budget 상태를 주간 스탠드업에서 공유하여 팀 전체 인식 유지

</details>

---

## Q2. 마이크로서비스 환경에서 풀스택 Observability 시스템을 설계하시오. `고급`

<details>
<summary>답안 보기</summary>

### 왜 풀스택 Observability가 필요한가

마이크로서비스에서는 하나의 요청이 5~20개의 서비스를 거친다. 메트릭만으로는 "어디가 느린가"만 알 수 있고, 로그만으로는 "왜 느린가"만 알 수 있으며, 트레이스만으로는 "전체적으로 어떤 상태인가"를 알 수 없다. 3축을 통합하고 상호 연결해야 문제의 감지→진단→해결이 가능해진다.

### 아키텍처

```
[Application Layer]
  OTel SDK (Auto-instrumentation): 코드 변경 없이 Metrics/Logs/Traces 수집
       │ OTLP (OpenTelemetry Protocol)
[Collection Layer]
  OTel Collector: Agent(DaemonSet, 각 노드) → Gateway(Deployment, 중앙)
       │
[Backend Layer]
  ├─ Metrics: Mimir (장기 저장, 멀티테넌시 지원, Prometheus 호환)
  ├─ Traces: Tempo (Object Storage 기반, 인덱스 최소화로 비용 효율)
  ├─ Logs: Loki (레이블만 인덱싱, Object Storage에 로그 본문 저장)
  └─ Profiles: Pyroscope (Continuous Profiling — 코드 함수별 CPU/메모리 사용 분석)
       │
[Presentation Layer]
  Grafana (통합 대시보드)
  ├─ Metrics → Traces (Exemplar 연결)
  ├─ Traces → Logs (Trace ID 상관관계)
  └─ Traces → Profiles (코드 레벨 병목)
```

### 3축 상관관계 구현: 구체적 메커니즘

| 연결 방향 | 구현 메커니즘 | 실제 동작 |
|----------|-------------|----------|
| Metrics → Traces | **Exemplar**: 메트릭 데이터 포인트에 해당 시점의 Trace ID를 첨부 | Grafana에서 에러율 그래프의 특정 포인트 클릭 → 해당 Trace로 이동 |
| Traces → Logs | **Trace ID 주입**: OTel이 로그에 trace_id 필드를 자동 삽입 (Java MDC, Python logging context 등) | Tempo에서 Trace 열람 → "View Logs" 클릭 → Loki에서 해당 trace_id 로그 자동 필터 |
| Logs → Traces | **LogQL 검색**: Loki에서 trace_id 값으로 검색 후 Tempo 링크 생성 | Loki에서 에러 로그 발견 → trace_id 클릭 → Tempo의 Waterfall View로 이동 |
| Traces → Profiles | **Span 프로파일 연결**: Span에 프로파일 데이터를 첨부 | Tempo에서 느린 Span 클릭 → Pyroscope에서 해당 시점의 함수별 CPU 사용량 확인 |

### 비용 최적화 전략

- **Metrics**: 카디널리티(레이블 고유값 종류) 제한. 레이블당 1,000개 미만 유지. user_id 같은 고유 식별자는 메트릭이 아닌 로그/트레이스에만 사용
- **Traces**: Tail-based Sampling으로 에러/고지연 100% 수집, 정상 요청 5% 수집. 비용 ~90% 절감
- **Logs**: DEBUG 레벨 제거(볼륨 30~50% 절감), PII 마스킹(규정 준수), Hot/Warm/Cold 티어링

</details>

---

## Q3. 포스트모템 문화를 조직에 정착시키고, 인시던트로부터 학습하는 체계를 설계하시오. `고급`

<details>
<summary>답안 보기</summary>

### 왜 Blameless 문화가 필수인가

인시던트의 진짜 근본 원인을 찾으려면, 관련자가 **자신이 한 행동과 판단 과정을 솔직하게 공유**해야 한다. 그러나 비난받을 것이 두려우면 사실을 축소하거나 숨기게 되고, 표면적인 원인만 기록된다. 결과적으로 동일한 장애가 반복된다.

### Blameless 문화 구축: 구체적 방법

**1. 경영진의 선언과 실천**
- "장애는 시스템/프로세스의 문제이지, 개인의 잘못이 아니다"를 공식 정책으로 선언
- 경영진이 포스트모템 리뷰에 직접 참여하여 비난 없는 분위기를 시범 보임
- 인시던트를 보고한 사람에게 오히려 감사를 표현 (발견이 늦었으면 피해가 더 컸을 것)

**2. 질문 프레임워크 전환**
- 금지: "왜 이걸 확인하지 않았나?", "누가 이 코드를 작성했나?"
- 권장: "시스템이 왜 이 상황을 감지하지 못했는가?", "어떤 안전장치가 있었다면 이 장애를 방지할 수 있었는가?", "이 판단을 내릴 때 어떤 정보가 부족했는가?"
- 핵심: 개인의 실수가 아니라, 실수를 허용한 시스템/프로세스의 부재에 집중

**3. 전사 공유와 학습**
- 포스트모템을 전사가 읽을 수 있는 내부 위키에 공개 (비밀이 아닌 학습 자료)
- 분기별 "Top Incidents" 리뷰를 전사 미팅에서 공유
- 다른 팀이 유사 장애를 사전에 예방할 수 있게 함 (Google, Etsy, Netflix의 실제 관행)

### 포스트모템 프로세스

```
인시던트 종료 → 48시간 내 초안 작성 → 팀 리뷰 (관련자 전원 참석)
  → 액션 아이템 도출 → 전사 공유 → 추적 시스템(Jira 등)에 등록 → 완료까지 추적
```

### 포스트모템 품질 체크리스트

| 항목 | 확인 사항 | 왜 중요한가 |
|------|----------|------------|
| 타임라인 | 분 단위로 감지~복구 전 과정 기록 | 대응 프로세스의 병목을 파악하기 위해 |
| 5 Whys | 근본 원인까지 도달했는가 | 표면적 원인만 해결하면 같은 장애가 재발 |
| 액션 아이템 | 구체적이고, 담당자/기한이 지정되어 있는가 | "개선하겠다"는 추상적 결론은 실행되지 않음 |
| 교훈 | 잘한 점, 부족한 점, 행운이었던 점 | 성공 사례도 기록해야 대응 역량이 축적됨 |

### 학습 체계 구축

- **인시던트 DB**: 과거 인시던트를 키워드/서비스/원인 유형별로 검색 가능하게 저장
- **월간 인시던트 리뷰**: 전사 공유, 패턴 분석 (동일 원인 반복 여부, 대응 시간 추세 등)
- **Game Day**: 분기 1회 이상 장애 시뮬레이션 실시 (Netflix Chaos Engineering 참고)
  - 의도적으로 서비스를 중단시키고, 실제 On-Call 프로세스로 대응
  - MTTD(감지 시간), MTTR(복구 시간) 측정 → 개선 목표 수립
- **플레이북 갱신**: 포스트모템 액션 → 런북/플레이북 업데이트를 의무화

</details>

---

## Q4. Kubernetes 환경의 멀티 클러스터 모니터링 아키텍처를 설계하시오. `고급`

<details>
<summary>답안 보기</summary>

### 왜 멀티 클러스터 모니터링이 필요한가

실서비스에서는 고가용성(HA)과 지역 지연시간 감소를 위해 여러 리전/클러스터에 서비스를 분산 배포한다. 각 클러스터에 독립된 Prometheus가 있으면 "전체 서비스의 글로벌 에러율"을 한 번에 조회할 수 없고, 장기 데이터 보존도 각 클러스터의 로컬 디스크에 의존하게 된다.

### 아키텍처

```
[클러스터 A (서울)]            [클러스터 B (버지니아)]
  Prometheus                  Prometheus
  + Thanos Sidecar            + Thanos Sidecar
       │                           │
       └──→ Object Storage (S3) ←──┘
            (장기 저장, 무한 확장)
                │
         ┌──────▼──────┐
         │ Thanos Query │ ← 글로벌 뷰: 모든 클러스터의 현재+과거 데이터 통합 쿼리
         └──────┬──────┘
                │
         ┌──────▼──────┐
         │   Grafana   │ ← 통합 대시보드
         └─────────────┘
```

### 핵심 설계 포인트

| 과제 | 해결 방법 | 상세 |
|------|-----------|------|
| 글로벌 쿼리 | Thanos Query | 여러 클러스터의 Prometheus + Object Storage 데이터를 통합하여 PromQL 쿼리 실행 |
| 장기 저장 | Object Storage (S3/GCS) | Sidecar가 2시간 단위로 TSDB 블록을 업로드. 로컬 디스크 제약 해소 |
| 중복 제거 | Thanos Compactor | 여러 Prometheus에서 동일 메트릭을 수집한 경우 중복 데이터를 병합하여 저장 비용 절감 |
| 알림 중앙화 | 중앙 AlertManager | 모든 클러스터의 알림을 하나의 AlertManager로 집중. 클러스터 레이블로 출처 식별 |
| 네트워크 | Object Storage 경유 | 클러스터 간 직접 네트워크 통신 불필요. 각 클러스터는 S3에만 업로드하면 됨 |

### 레이블 전략

멀티 클러스터 환경에서는 메트릭의 출처를 식별하기 위해 **external_labels**를 반드시 설정해야 한다. 이 레이블이 없으면 서울 클러스터와 버지니아 클러스터의 동일 메트릭이 구분되지 않는다.

```yaml
# 각 클러스터의 Prometheus 설정
global:
  external_labels:
    cluster: "prod-ap-northeast-2"    # 클러스터 식별
    region: "ap-northeast-2"          # 리전 식별
    environment: "production"         # 환경 구분
```

### Thanos Store Gateway

Object Storage에 저장된 과거 데이터를 쿼리하는 컴포넌트이다. Thanos Query가 실시간 데이터(Sidecar 경유)와 과거 데이터(Store Gateway 경유)를 투명하게 합쳐서 반환한다. 사용자는 데이터가 로컬인지 S3인지 구분할 필요가 없다.

</details>

---

## Q5. AI 기반 이상 감지(Anomaly Detection)를 모니터링 시스템에 통합하는 전략을 설명하시오. `고급`

<details>
<summary>답안 보기</summary>

### 왜 기존 임계값 알림에 한계가 있는가

정적 임계값 알림은 시간대별 패턴을 반영하지 못한다.

```
예: "CPU > 80%" 알림
  - 월요일 오전 업무 시작 시 CPU 85%는 정상적인 트래픽 증가
  - 일요일 새벽 CPU 60%는 비정상 (평소 새벽 CPU는 20% 이하)

정적 임계값은 이 두 상황을 구분하지 못한다.
```

AI 기반 이상 감지는 **과거 패턴을 학습하여 "현재 시점에서 정상 범위"를 동적으로 계산**한다.

### AI 이상 감지 접근법

| 방법 | 원리 | 적합 상황 | 복잡도 |
|------|------|-----------|--------|
| **통계 기반** | 이동 평균 ± N × 표준편차. 범위를 벗어나면 이상 | 패턴이 단순한 시계열 | 낮음 |
| **계절성 분해** | STL/Prophet으로 시계열을 추세 + 계절성 + 잔차로 분해. 잔차가 크면 이상 | 주간/일간 트래픽 패턴이 뚜렷한 서비스 | 중간 |
| **ML 모델** | Isolation Forest(정상 데이터에서 벗어난 포인트 탐지), LSTM(시계열 예측 후 실제값과 비교) | 복잡한 패턴, 여러 메트릭 간 상관관계 분석 | 높음 |
| **클러스터링** | 정상 패턴을 군집화(grouping)하고, 군집에서 벗어난 패턴을 이상으로 탐지 | 다수 서비스를 일괄 모니터링할 때 | 중간 |

### 통합 아키텍처

```
[Prometheus] → [ML Pipeline]
                   │
              학습 단계:
                과거 데이터로 정상 패턴 학습
                (최소 2~4주 데이터 필요)
                   │
              추론 단계:
                현재 데이터와 학습된 패턴 비교
                → 이상 점수(Anomaly Score) 계산
                   │
              [이상 점수를 Prometheus 메트릭으로 재저장]
                   │
              [AlertManager]
              (이상 점수 > 임계값이면 알림)
```

### 도입 시 주의사항

- **냉가동 기간 (Cold Start)**: 최소 2~4주의 정상 데이터가 있어야 학습 가능. 이 기간에는 오탐이 빈번
- **False Positive 관리**: 초기 오탐이 많으므로 즉시 PagerDuty가 아닌 Slack 알림으로 시작. 피드백 루프로 점진적 정제
- **해석 가능성**: "이상 감지"만으로는 Actionable하지 않음. "CPU가 이상하다"보다 "CPU 패턴이 평소 같은 시간대 대비 2.5 표준편차 높음"처럼 맥락을 제공해야 함
- **기존 알림과의 관계**: AI 알림은 기존 임계값 알림을 **대체가 아닌 보완**. 기존 알림이 놓치는 느린 이상(Slow Drift)을 AI가 감지

### 도구

| 도구 | 접근 | 특징 |
|------|------|------|
| **Datadog** | SaaS, 내장 ML | 메트릭에 자동 이상 감지 적용, 설정 최소 |
| **Amazon Lookout for Metrics** | AWS, 비지도 학습 | CloudWatch 연동, 별도 ML 지식 불필요 |
| **Prophet** | 오픈소스 (Meta), 시계열 예측 | 계절성 패턴 분해에 강점, Python 라이브러리 |
| **Grafana ML** | Grafana Cloud 내장 | PromQL 기반으로 예측/이상 감지, 기존 Grafana 워크플로우에 통합 |

</details>

---

## 참고문헌 (References)

- [Google SRE Book - 전체 목차](https://sre.google/sre-book/table-of-contents/)
- [Google SRE Workbook](https://sre.google/workbook/table-of-contents/)
- [Google SRE Book - Postmortem Culture](https://sre.google/sre-book/postmortem-culture/)
- [CNCF Observability TAG](https://github.com/cncf/tag-observability)
- [Grafana Mimir - 대규모 메트릭 저장](https://grafana.com/docs/mimir/latest/)
- [AWS Well-Architected - Reliability Pillar](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/welcome.html)
- [Netflix Chaos Engineering](https://netflix.github.io/chaosmonkey/)
