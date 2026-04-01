# 카오스 엔지니어링

## 등장 배경

2010년 Netflix가 자체 데이터 센터에서 AWS 클라우드로 전면 이전하면서, 분산 시스템의 복잡성이 급격히 증가했다. 수백 개의 마이크로서비스가 네트워크로 연결된 환경에서는 **단일 컴포넌트의 장애가 전체 시스템에 어떤 영향을 미치는지 사전에 예측하기가 사실상 불가능**했다.

이 문제를 해결하기 위해 Netflix는 2011년 "Chaos Monkey"를 개발했다. 프로덕션 환경에서 무작위로 EC2 인스턴스를 종료하여 **시스템이 단일 인스턴스 장애를 자동으로 견디는지 검증**하는 도구였다. 이후 이 접근법은 "Simian Army"(AZ 장애, 리전 장애 등 더 큰 규모의 장애 주입)로 확장되었고, 2014년 Netflix 엔지니어들은 이를 체계화하여 "카오스 엔지니어링의 원칙(Principles of Chaos Engineering)"을 발표했다.

2015년 Netflix는 카오스 엔지니어링을 통해 us-east-1 리전 전체 장애 시에도 자동 복구가 가능한 수준의 복원력을 달성했다고 발표했다(Netflix Tech Blog, "Active-Active for Multi-Regional Resiliency"). 이후 Amazon, Google, Microsoft, LinkedIn 등 대형 기술 기업들이 카오스 엔지니어링을 도입했고, 현재는 금융(Capital One), 항공(United Airlines) 등 다양한 산업으로 확산되었다.

---

## 1. 카오스 엔지니어링이란?

### 왜 기존의 테스트만으로는 부족한가?

단위 테스트, 통합 테스트, 부하 테스트는 **예상 가능한 시나리오**를 검증한다. 그러나 실제 프로덕션 장애는 예상치 못한 조합으로 발생한다: "AZ 장애 + Redis 캐시 만료 + 트래픽 급증"이 동시에 일어나는 시나리오는 전통적 테스트로 커버하기 어렵다.

카오스 엔지니어링은 프로덕션 환경에서 **의도적으로 장애를 주입**하여 시스템의 약점을 사전에 발견하고 복원력을 검증하는 **실험 기법**이다. 핵심은 "장애를 일으키는 것"이 아니라 **"시스템이 장애를 어떻게 처리하는지 과학적으로 관찰하는 것"**이다.

---

## 2. 핵심 원칙 (Principles of Chaos Engineering)

### 왜 5가지 원칙이 필요한가?

무작정 장애를 주입하면 프로덕션이 실제로 중단되는 사고가 된다. 5가지 원칙은 **카오스 실험이 과학적 실험의 구조를 따르도록** 보장하여, 통제 가능하고 반복 가능한 실험이 되게 한다.

```
1. 정상 상태 가설 수립 (Steady State Hypothesis)
   → "시스템의 정상 상태를 측정 가능한 지표로 정의한다"
   ↓
2. 실험 변수 도입 (Introduce Variables)
   → "현실적인 장애를 주입한다"
   ↓
3. 프로덕션에서 실행 (Run in Production)
   → "실제 환경에서만 진정한 약점이 드러난다"
   ↓
4. 자동화 및 지속 실행 (Automate & Continuous)
   → "일회성이 아닌 지속적 실험으로 운영한다"
   ↓
5. 폭발 반경 최소화 (Minimize Blast Radius)
   → "작게 시작하고 점진적으로 확대한다"
```

### 각 원칙의 엔지니어링적 이유

**원칙 1: 정상 상태 가설 수립** - 가설 없이 장애를 주입하면 실험 결과를 판단할 기준이 없다. "시스템이 괜찮다"는 주관적 판단 대신, "에러율 < 0.1%, P99 응답시간 < 500ms"처럼 측정 가능한 지표로 정상 여부를 정의해야 성공/실패를 객관적으로 판단할 수 있다.

**원칙 2: 현실적 변수 도입** - 실제로 발생하지 않는 장애를 테스트하는 것은 의미가 없다. AWS에서 가장 빈번한 장애 유형은 단일 인스턴스/컨테이너 장애, 네트워크 지연, AZ 부분 장애 순이다. 이러한 현실적인 장애를 주입해야 실질적인 약점을 발견할 수 있다.

**원칙 3: 프로덕션에서 실행** - 스테이징 환경은 프로덕션과 트래픽 패턴, 데이터 규모, 외부 의존성이 다르다. 스테이징에서 통과한 실험이 프로덕션에서 실패하는 경우가 흔하다. 예: 스테이징에서는 DB 부하가 낮아 캐시 장애를 견디지만, 프로덕션에서는 DB가 캐시 없이 트래픽을 감당 못하는 경우.

**원칙 4: 자동화 및 지속 실행** - 시스템은 지속적으로 변경된다(배포, 설정 변경, 의존성 업데이트). 한 번 통과한 카오스 실험도 다음 배포 후에는 실패할 수 있다. CI/CD에 카오스 실험을 통합하면 매 배포마다 복원력을 자동 검증할 수 있다.

**원칙 5: 폭발 반경 최소화** - 실험이 통제를 벗어나면 실제 프로덕션 장애가 된다. 단일 Pod 종료 → 단일 AZ 장애 → 리전 장애 순으로 점진적으로 범위를 확대하고, 실험마다 자동 중단 조건(에러율 > 5% 시 즉시 중단)을 설정하여 피해를 제한한다.

---

## 3. 정상 상태 가설 (Steady State Hypothesis)

실험 전에 "이 장애가 발생해도 사용자에게 영향이 없어야 한다"는 가설을 세운다.

| 가설 예시 | 측정 지표 | 허용 범위 |
|----------|----------|----------|
| AZ 1개 장애 시 서비스 정상 | 에러율 | < 0.1% |
| DB Primary 장애 시 자동 복구 | 응답 시간 P99 | < 500ms |
| 외부 API 타임아웃 시 Graceful Degradation | 주문 성공률 | > 95% |
| 캐시 전체 삭제 시 DB가 부하 감당 | DB CPU | < 80% |

> Graceful Degradation(우아한 성능 저하)이란 핵심 기능은 유지하면서 부가 기능만 일시적으로 비활성화하는 방식이다. 예: 추천 서비스가 장애 나면 추천 영역을 빈 상태로 표시하되, 주문/결제는 정상 처리.

---

## 4. 장애 주입 유형

### 인프라 레벨

| 장애 유형 | 설명 | 도구 |
|----------|------|------|
| 인스턴스 종료 | 무작위 EC2/Pod 종료 | Chaos Monkey, Litmus |
| AZ 장애 | 특정 가용영역(AZ: Availability Zone, 같은 리전 내 물리적으로 분리된 데이터 센터) 전체 격리 | AWS FIS |
| 네트워크 지연 | tc(Traffic Control, Linux 커널의 네트워크 제어 도구)로 패킷 지연/손실 주입 | tc, Toxiproxy |
| 디스크 I/O 장애 | 디스크 쓰기 실패/지연 | Litmus, Gremlin |
| DNS 장애 | DNS 응답 실패/지연 | Gremlin |

### 애플리케이션 레벨

| 장애 유형 | 설명 | 도구 |
|----------|------|------|
| 서비스 장애 | 특정 마이크로서비스 중단 | Istio Fault Injection |
| 응답 지연 | API 응답에 인위적 지연 추가 | Envoy, Toxiproxy |
| 에러 주입 | HTTP 500 응답 반환 | Istio, Chaos Mesh |
| 리소스 고갈 | CPU/메모리 과부하 유발 | stress-ng, Litmus |

---

## 5. 주요 카오스 엔지니어링 도구

### 도구 비교

| 도구 | 개발사 | 환경 | 특징 |
|------|--------|------|------|
| **Chaos Monkey** | Netflix | 클라우드 | EC2 인스턴스 무작위 종료의 원조. 2011년 오픈소스 공개 |
| **Litmus** | CNCF | Kubernetes | 클라우드 네이티브, ChaosHub 카탈로그에서 100개 이상의 사전 정의된 실험 제공 |
| **Chaos Mesh** | PingCAP | Kubernetes | CRD(Custom Resource Definition) 기반으로 Kubernetes YAML 형식으로 실험 정의 |
| **AWS FIS** | AWS | AWS 전체 | 관리형 서비스, EC2/ECS/EKS/RDS 등 AWS 리소스에 직접 장애 주입 |
| **Gremlin** | Gremlin Inc. | 멀티 플랫폼 | 상용 SaaS. 가장 풍부한 장애 유형과 웹 UI 제공 |

### Litmus 실험 예시 (YAML)

```yaml
apiVersion: litmuschaos.io/v1alpha1
kind: ChaosEngine
metadata:
  name: pod-kill-experiment
spec:
  appinfo:
    appns: 'production'
    applabel: 'app=payment-service'
  chaosServiceAccount: litmus-admin
  experiments:
    - name: pod-delete
      spec:
        components:
          env:
            - name: TOTAL_CHAOS_DURATION
              value: '60'        # 60초간 장애 주입
            - name: CHAOS_INTERVAL
              value: '10'        # 10초 간격으로 Pod 삭제
            - name: FORCE
              value: 'false'     # Graceful 종료 (SIGTERM 신호 전송 후 30초 대기)
```

---

## 6. GameDay 운영

GameDay는 팀이 모여 시나리오 기반으로 장애 대응을 훈련하는 세션이다. Amazon에서 시작된 관행으로, **기술적 복원력뿐 아니라 팀의 의사소통, 의사결정 능력까지 검증**하는 것이 목표다.

### GameDay 진행 절차

```
준비 (1주 전):
  ├── 시나리오 설계 (장애 유형, 범위)
  ├── 참가자 확정 (개발, 운영, 비즈니스)
  ├── 관찰 지표 정의
  └── 롤백 계획 수립

실행 (당일):
  ├── 09:00 브리핑 (시나리오 공개 또는 비공개)
  ├── 09:30 장애 주입 시작
  ├── 09:30~ 대응 관찰 및 기록
  ├── 11:00 장애 종료 / 복구
  └── 14:00 회고 (Retrospective)

후속 (1주 내):
  ├── 발견된 약점 정리
  ├── 개선 Action Item 도출
  └── 다음 GameDay 계획
```

### GameDay 시나리오 예시

| 레벨 | 시나리오 | 예상 결과 |
|------|---------|----------|
| 초급 | 단일 Pod/인스턴스 종료 | Auto Healing으로 자동 복구 |
| 중급 | AZ 1개 전체 장애 | Multi-AZ 구성으로 서비스 유지 |
| 고급 | Primary DB 장애 + 캐시 전체 삭제 | DB Failover + Cache Warming |
| 최고급 | 리전 전체 장애 (비공개 시나리오) | DR Site로 전환, 팀 대응 능력 검증 |

---

## 7. 카오스 엔지니어링 도입 로드맵

```
Phase 1 - 관찰 (1~2개월)
  → 모니터링/알림 체계 점검, 정상 상태 정의
  → 관측성(Observability) 체계 구축: 메트릭(숫자 지표), 로그(이벤트 기록),
    트레이싱(요청의 서비스 간 경로 추적) 3요소가 갖추어져야 실험 결과 판단 가능

Phase 2 - 스테이징 실험 (1~2개월)
  → 비프로덕션 환경에서 기본 실험 수행
  → 단일 Pod 종료, 네트워크 지연 주입 등 소규모 실험

Phase 3 - 프로덕션 실험 (지속)
  → 소규모(단일 인스턴스)부터 시작, 점진 확대
  → 자동 중단 조건 반드시 설정 (에러율 > 임계값 시 실험 자동 종료)

Phase 4 - 자동화 (지속)
  → CI/CD에 카오스 실험 통합, 정기 GameDay
  → 매 배포 시 스테이징에서 카오스 실험 자동 실행
```

> 카오스 엔지니어링은 "장애를 일으키는 것"이 목적이 아니라 **"시스템의 신뢰성을 과학적으로 검증하는 것"**이 목적이다.

---

## 8. 클라우드별 카오스 엔지니어링 서비스

| 클라우드 | 서비스 | 특징 |
|---------|--------|------|
| AWS | Fault Injection Simulator (FIS) | EC2, ECS, EKS, RDS 등 AWS 서비스 네이티브 장애 주입 |
| Azure | Chaos Studio | ARM 기반 리소스 장애 주입, Chaos Mesh 통합 |
| GCP | 별도 관리형 서비스 없음 | Litmus, Chaos Mesh 등 오픈소스 도구 활용 |

### 실무 팁

- 카오스 엔지니어링을 도입하기 전 **관측성(Observability)** 체계가 먼저 갖추어져야 한다. 메트릭, 로그, 트레이싱이 없으면 실험 결과를 판단할 수 없다.
- 처음 도입 시에는 **비프로덕션 환경에서 단일 인스턴스 종료**부터 시작하고, 성숙도가 높아지면 프로덕션 AZ 장애 시나리오로 확대한다.
- Netflix는 카오스 엔지니어링을 통해 2015년 이후 리전 전체 장애 시에도 자동 복구가 가능한 수준의 복원력을 달성했다 (Netflix Tech Blog, "Active-Active for Multi-Regional Resiliency" 참조).

---

## 참고문헌

- [Principles of Chaos Engineering (공식 원칙)](https://principlesofchaos.org/)
- [Netflix - Chaos Engineering Upgraded (Netflix Tech Blog)](https://netflixtechblog.com/chaos-engineering-upgraded-878d341f15fa)
- [Netflix - Active-Active for Multi-Regional Resiliency](https://netflixtechblog.com/active-active-for-multi-regional-resiliency-c47719f6685b)
- [AWS Fault Injection Simulator 사용 가이드](https://docs.aws.amazon.com/fis/latest/userguide/what-is.html)
- [Litmus Chaos - CNCF 프로젝트 문서](https://litmuschaos.io/docs/getting-started/introduction)
- [Azure Chaos Studio 문서](https://learn.microsoft.com/ko-kr/azure/chaos-studio/chaos-studio-overview)
