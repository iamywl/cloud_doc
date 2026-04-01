# 테스트 전략 (Testing Strategies)

## 등장 배경

소프트웨어 초기에는 테스트가 "개발 완료 후 QA 팀이 수동으로 수행하는 작업"이었다. 개발자가 수 주간 코드를 작성하고, QA 팀이 수 일~수 주간 수동으로 테스트한 후 릴리즈했다. 이 방식의 문제:

1. **피드백 지연**: 개발자가 코드를 작성한 시점과 버그가 발견되는 시점 사이에 수 주의 간격이 있어, 버그를 수정하려면 이미 잊은 코드를 다시 이해해야 했다.
2. **회귀 테스트 비용 폭증**: 기능이 추가될수록 수동 테스트 범위가 기하급수적으로 늘어났다. 100개 기능을 가진 서비스에서 1개를 변경해도 나머지 99개가 깨지지 않았는지 확인해야 한다.
3. **CI/CD 불가**: 자동화된 테스트 없이는 CI/CD 파이프라인을 구축할 수 없다. 배포할 때마다 수동 테스트를 기다려야 하므로 배포 빈도가 제한된다.

이러한 문제를 해결하기 위해 자동화된 테스트를 체계적으로 구성하는 방법론이 발전했고, 그 대표적인 프레임워크가 테스트 피라미드이다.

## 테스트 피라미드 — 왜 이 비율인가 (Why)

```
         /  E2E 테스트  \        ← 적게, 느림, 비용 높음
        / 통합 테스트     \
       / 단위 테스트       \     ← 많이, 빠름, 비용 낮음
      ─────────────────────
```

| 계층 | 범위 | 속도 | 비용 | 비율 |
|------|------|------|------|------|
| **단위 테스트** | 함수/클래스 단위 | ms | 낮음 | 70% |
| **통합 테스트** | 모듈/서비스 간 | 초 | 중간 | 20% |
| **E2E 테스트** | 사용자 시나리오 전체 | 분 | 높음 | 10% |

### 70/20/10 비율의 출처와 성격

이 비율은 **Google Testing Blog(2015, "Just Say No to More End-to-End Tests")**에서 제안한 실무 가이드라인이며, 학술 논문에서 도출된 수치가 아니다. Mike Cohn이 2009년 저서 *Succeeding with Agile*에서 테스트 피라미드를 처음 제안할 때는 구체적 비율을 명시하지 않았고, Google이 대규모 서비스 운영 경험을 바탕으로 70/20/10을 제안했다.

이 비율이 실무에서 통용되는 이유는 경제성 때문이다:
- **단위 테스트**(Unit Test): 1건 실행에 수 ms, 실패 시 원인을 즉시 특정할 수 있다. 비용 대비 효과가 가장 높으므로 가장 많아야 한다.
- **통합 테스트**: 1건 실행에 수 초(DB 연결, HTTP 호출 포함). 단위 테스트보다 느리지만 모듈 간 인터페이스 오류를 잡는다.
- **E2E 테스트**: 1건 실행에 수 분(브라우저 자동화, 전체 시스템 기동). 실패 시 원인 특정이 어렵고, 외부 요인(네트워크, 타이밍)에 의한 불안정(Flaky) 테스트가 되기 쉽다.

비율은 팀과 서비스 특성에 따라 조정한다. 정확히 70/20/10일 필요는 없지만, **"아래가 넓고 위가 좁은 피라미드 형태"**를 유지하는 것이 핵심이다. 반대(E2E가 많고 단위가 적음)가 되면 "아이스크림 콘 안티패턴"이라 부르며, 테스트 스위트가 느리고 불안정해진다.

## 각 테스트 계층의 동작 방식 (How)

### 단위 테스트 (Unit Test)

**단위 테스트**란 외부 의존성(DB, 네트워크, 파일 시스템)을 제거한 격리된 환경에서 개별 함수/메서드의 정확성을 검증하는 테스트이다.

```
핵심 원칙:
  - FIRST: Fast(빠르게), Isolated(격리), Repeatable(반복 가능),
           Self-validating(자동 판정), Timely(적시에 작성)
  - 외부 의존성은 Mock/Stub으로 대체
    - Mock: 호출 여부와 인자를 검증하는 가짜 객체
    - Stub: 미리 정해진 값을 반환하는 가짜 객체
  - 커버리지 목표: 80% 이상 (100% 맹신 금지 — 아래 실무 팁 참고)

도구: JUnit (Java), pytest (Python), Jest (JavaScript), Go testing
```

### 통합 테스트 (Integration Test)

**통합 테스트**란 여러 모듈이 결합된 상태에서, 모듈 간 또는 외부 시스템과의 상호작용이 올바른지 검증하는 테스트이다.

```
테스트 대상:
  - API 엔드포인트 (HTTP 요청/응답)
  - 데이터베이스 쿼리 (실제 DB 또는 컨테이너)
  - 메시지 큐 (Kafka, RabbitMQ)
  - 외부 API 연동

도구: Testcontainers, WireMock, REST Assured
```

#### Testcontainers 활용

**Testcontainers**란 테스트 실행 시 Docker 컨테이너를 자동으로 생성하여 실제 DB, Redis, Kafka 등을 사용하는 통합 테스트를 가능하게 하는 라이브러리이다.

```python
# 실제 DB 컨테이너로 통합 테스트
@pytest.fixture
def postgres():
    with PostgresContainer("postgres:15") as pg:
        engine = create_engine(pg.get_connection_url())
        yield engine
        # 컨테이너 자동 정리 — 테스트 종료 시 Docker 컨테이너가 삭제된다

def test_create_user(postgres):
    # 실제 PostgreSQL에서 테스트 — Mock이 아닌 진짜 DB를 사용한다
    result = create_user(postgres, "test@example.com")
    assert result.email == "test@example.com"
```

### E2E 테스트 (End-to-End)

**E2E 테스트**란 실제 사용자의 행동을 시뮬레이션하여 전체 시스템이 올바르게 동작하는지 검증하는 테스트이다. 브라우저 자동화 도구가 실제 사용자처럼 클릭, 입력, 네비게이션을 수행한다.

```
시나리오 예시:
  1. 로그인 → 상품 검색 → 장바구니 추가 → 결제 → 주문 확인

도구:
  - Cypress: JavaScript, 빠른 실행, 디버깅 우수
  - Playwright: 멀티 브라우저 지원 (Chromium, Firefox, WebKit), MS 개발
  - Selenium: 레거시, 다양한 언어 지원
```

## 계약 테스트 (Contract Testing) (What)

### "계약"이란 무엇인가 — Pact를 통한 구체적 이해

마이크로서비스 환경에서 서비스 A(Consumer, API 호출자)가 서비스 B(Provider, API 제공자)를 호출할 때, 둘 사이에는 "이 엔드포인트에 이 형태의 요청을 보내면 이 형태의 응답이 온다"는 암묵적 합의가 있다. **계약 테스트**는 이 합의를 코드로 명시하고 자동으로 검증한다.

```
Consumer ←────── Contract ──────→ Provider
(API 호출자)    (합의된 스펙)    (API 제공자)
```

**Pact**는 가장 널리 사용되는 계약 테스트 도구이다. 동작 원리:

1. **Consumer 측**: "나는 GET /users/123을 호출하면 `{id: 123, name: string}` 형태의 응답을 기대한다"는 계약(Pact 파일)을 코드로 작성하고 테스트를 실행한다. Pact가 Mock Provider를 띄워 Consumer 코드가 정상 동작하는지 확인한다.
2. **Pact 파일 공유**: Consumer 테스트가 생성한 Pact 파일(JSON)을 Pact Broker(계약 저장소)에 업로드한다.
3. **Provider 측**: Provider의 CI에서 Pact Broker에서 Pact 파일을 가져와, 실제 Provider API에 대해 검증한다. "GET /users/123에 대해 정말 `{id: 123, name: string}` 형태를 반환하는가?"

이 방식의 장점: Consumer와 Provider를 **동시에 기동하지 않고도** 인터페이스 호환성을 검증할 수 있다. 통합 테스트보다 빠르고 안정적이다.

도구: Pact, Spring Cloud Contract

## 성능/부하 테스트

**부하 테스트**란 시스템에 의도적으로 높은 트래픽을 발생시켜 성능 한계와 안정성을 검증하는 테스트이다.

| 유형 | 목적 | 패턴 |
|------|------|------|
| **부하 테스트 (Load)** | 예상 트래픽 처리 가능 여부 | 점진적 증가 |
| **스트레스 테스트 (Stress)** | 한계점 파악 | 한계 초과 부하 |
| **스파이크 테스트 (Spike)** | 급격한 트래픽 대응 | 순간 급증 |
| **소크 테스트 (Soak)** | 장시간 안정성 (메모리 누수) | 장시간 일정 부하 |

```
도구:
  - k6: JavaScript 기반, Grafana 연동, CI/CD 통합 용이
  - JMeter: GUI 기반, 다양한 프로토콜 지원
  - Locust: Python 기반, 분산 부하 테스트
  - Gatling: Scala, 높은 성능
```

## 카오스 엔지니어링 (Chaos Engineering)

**카오스 엔지니어링**이란 프로덕션 또는 프로덕션과 유사한 환경에서 의도적으로 장애를 주입하여 시스템의 복원력(Resilience)을 검증하는 실험적 방법론이다. Netflix가 2011년 Chaos Monkey를 공개하면서 보편화되었다.

```
실천 단계:
  1. 정상 상태 정의 (SLI 기반 — 에러율, 응답시간, 처리량 등의 정량적 지표)
  2. 가설 수립: "AZ 하나가 죽어도 서비스 정상"
  3. 실험 설계: Blast Radius(영향 범위) 제한 — 프로덕션 전체가 아닌 특정 Pod/서비스만 대상
  4. 실험 실행: 제어된 환경에서 장애 주입
  5. 결과 분석: 가설 검증, 약점 발견

도구:
  - AWS FIS (Fault Injection Service): AWS 네이티브 장애 주입
  - Litmus Chaos: Kubernetes CRD 기반 (CNCF incubating 프로젝트)
  - Gremlin: SaaS, 다양한 장애 유형
```

### 장애 주입 유형

| 유형 | 예시 |
|------|------|
| 인프라 | 인스턴스 종료, AZ 장애, 디스크 가득참 |
| 네트워크 | 지연 추가, 패킷 손실, DNS 장애 |
| 애플리케이션 | 의존 서비스 타임아웃, OOM (메모리 부족) |

## CI/CD와 테스트 통합

```
PR 생성 → Lint + 단위 테스트 (2분)
       → 통합 테스트 (5분, 병렬)
       → 보안 스캔 (3분, 병렬)
       → [머지]
       → 스테이징 배포 → E2E 테스트 (10분)
       → 성능 테스트 (야간 스케줄 — CI 파이프라인에 포함하면 너무 느리므로 별도 실행)
       → [프로덕션 배포]
       → 스모크 테스트
```

## 테스트 데이터 관리

| 전략 | 설명 | 적합 상황 |
|------|------|-----------|
| **Fixture** | 정적 테스트 데이터 사전 준비 (JSON/SQL 파일) | 단위/통합 테스트 |
| **Factory** | 테스트 시 동적 데이터 생성 (Factory Boy 등) | 복잡한 객체 관계 |
| **Snapshot** | 프로덕션 DB 복제 (익명화 — PII 제거) | E2E, 성능 테스트 |
| **Synthetic** | 가상 데이터 자동 생성 (Faker 등) | 대량 데이터 필요 시 |

## 실무 팁

```
1. 테스트 커버리지 80%는 목표이지 의무가 아니다
   - 비즈니스 로직 커버리지에 집중하고, getter/setter는 무시
   - 커버리지 100% 맹신은 오히려 유지보수 부담 증가 — 사소한 코드 변경마다
     테스트를 수정해야 하여 개발 속도가 저하된다

2. Flaky Test(불안정한 테스트)는 CI 신뢰를 파괴한다
   - Flaky Test: 코드 변경 없이도 실행마다 성공/실패가 달라지는 테스트
   - 원인: 타이밍 의존, 외부 서비스 의존, 테스트 간 상태 공유
   - 발견 즉시 격리(quarantine) 후 수정
   - 재시도(retry) 로직은 임시 방편일 뿐 — 근본 원인을 해결해야 한다

3. 성능 테스트 벤치마크 기준 (일반적 웹 서비스)
   - P99 응답시간: < 500ms (전체 요청 중 99%가 500ms 이내에 응답)
   - 에러율: < 0.1%
   - 처리량: 예상 피크의 2~3배 여유

4. 카오스 엔지니어링은 반드시 프로덕션 이전 환경에서 먼저 시작
   - 스테이징에서 충분히 검증한 후 프로덕션 적용
   - 프로덕션 실험 시 반드시 Kill Switch(긴급 중단 버튼)를 준비한다
```

---

> **관련 자료**: [CI/CD 파이프라인](ci_cd_pipeline.md) | [배포 전략](deployment_strategies.md)

---

## 참고문헌 (References)

- [Martin Fowler - TestPyramid](https://martinfowler.com/bliki/TestPyramid.html)
- [Google Testing Blog - Just Say No to More End-to-End Tests (2015)](https://testing.googleblog.com/2015/04/just-say-no-to-more-end-to-end-tests.html)
- [Mike Cohn - Succeeding with Agile (2009)](https://www.mountaingoatsoftware.com/books/succeeding-with-agile)
- [Principles of Chaos Engineering](https://principlesofchaos.org/)
- [k6 공식 문서 - 부하 테스트](https://grafana.com/docs/k6/latest/)
- [Testcontainers 공식 문서](https://testcontainers.com/)
- [Pact 공식 문서](https://docs.pact.io/)
