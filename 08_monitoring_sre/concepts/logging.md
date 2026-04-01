# 로깅 (Logging)

## 등장 배경

전통적인 서버 환경에서 로그는 각 서버의 `/var/log/` 디렉토리에 파일로 저장되었다. 서버가 3대일 때는 SSH로 접속하여 `grep "ERROR" /var/log/app.log`로 문제를 찾을 수 있었다.

그러나 두 가지 변화가 이 방식을 불가능하게 만들었다:

1. **서버 수의 폭증**: 마이크로서비스와 클라우드 도입으로 수십~수백 대의 서버/컨테이너에 로그가 분산되었다. 100대의 서버에 SSH로 접속하여 `grep`하는 것은 현실적으로 불가능하다.
2. **컨테이너의 휘발성**: Kubernetes에서 Pod(컨테이너가 실행되는 단위)이 재시작되면 컨테이너 내부의 로그 파일이 삭제된다. CrashLoopBackOff(반복 충돌) 상태의 Pod는 로그를 확인하기도 전에 재시작된다.

이 문제를 해결하기 위해 **중앙집중 로깅(Centralized Logging)** 아키텍처가 등장했다. 모든 서버/컨테이너의 로그를 하나의 저장소로 수집하여, 한 곳에서 통합 검색/분석/시각화를 수행한다.

## 로그 수집 파이프라인: 데이터 흐름

중앙집중 로깅 시스템은 수집 → 버퍼링 → 처리 → 저장 → 시각화의 파이프라인으로 구성된다. 각 단계가 분리된 이유는 한 단계의 장애가 전체 파이프라인을 멈추지 않도록 하기 위함이다.

```
[Application/Infra]
      │
      ▼ (수집 에이전트: 각 노드에서 로그를 읽어 전달)
┌──────────┐    ┌──────────┐    ┌────────────┐    ┌───────────┐
│ Fluent   │───→│  Kafka   │───→│ 처리/변환   │───→│ 저장소     │
│ Bit/     │    │ (버퍼)   │    │ (Logstash/ │    │ ES/Loki/  │
│ Fluentd  │    │          │    │  Vector)   │    │ S3        │
└──────────┘    └──────────┘    └────────────┘    └─────┬─────┘
                                                        ▼
                                                  ┌──────────┐
                                                  │ Kibana/  │
                                                  │ Grafana  │
                                                  └──────────┘
```

**Kafka가 버퍼로 필요한 이유**: 트래픽이 급증하면 로그 양도 급증한다. Kafka(분산 메시지 큐)가 중간에서 버퍼 역할을 하여, 처리 계층이 과부하되어도 로그가 유실되지 않는다. Kafka 없이 직접 연결하면, 저장소가 느려질 때 수집 에이전트까지 막혀서 애플리케이션 성능에 영향을 줄 수 있다.

## 수집 에이전트 비교

수집 에이전트는 각 서버/노드에 설치되어 로그 파일을 읽고 중앙 저장소로 전송하는 프로그램이다.

| 에이전트 | 구현 언어 | 메모리 사용량 | 특징 |
|----------|----------|-------------|------|
| **Fluent Bit** | C | < 50MB | 경량. Kubernetes DaemonSet(모든 노드에 하나씩 배포하는 방식)에 최적. 수집에 특화 |
| **Fluentd** | Ruby | ~200MB | 풍부한 플러그인(500+). 복잡한 로그 변환/라우팅에 강점. CNCF 졸업 프로젝트 |
| **Vector** | Rust | ~50MB | 수집+변환을 하나의 프로그램에서 처리. 높은 처리 성능 (벤치마크 기준 Logstash 대비 ~10배 처리량, Vector 공식 문서) |
| **Filebeat** | Go | ~100MB | Elasticsearch 생태계와 네이티브 통합. Elastic Stack 사용 시 최적 |

## ELK vs EFK 스택: 차이점

```
ELK: Elasticsearch + Logstash + Kibana
EFK: Elasticsearch + Fluentd/Fluent Bit + Kibana

두 스택의 차이는 수집/변환 계층에 있다:
  - Logstash: JVM(자바 가상 머신) 기반으로 메모리를 500MB~1GB 사용. 복잡한 파싱/변환 기능이 강력
  - Fluentd/Fluent Bit: 경량으로 K8s 환경에 적합. Logstash보다 메모리 사용량 1/5~1/10

Kubernetes 환경에서는 EFK가 표준이며, 변환이 복잡한 경우 EFK + Logstash 조합도 사용한다.
```

## 구조화 로깅 (Structured Logging)

### 로그 레벨 체계

로그 레벨은 메시지의 심각도를 분류하는 표준 체계이다. 낮은 레벨일수록 상세하고, 높은 레벨일수록 심각하다.

```
TRACE → DEBUG → INFO → WARN → ERROR → FATAL
(가장 상세)                            (가장 심각)
```

| 레벨 | 용도 | 프로덕션 설정 |
|------|------|-------------|
| **TRACE** | 함수 호출 단위의 세밀한 추적 | 비활성화 (로그 양이 INFO의 10배 이상) |
| **DEBUG** | 개발 시 변수 값, 분기 확인 | 비활성화 (필요 시 특정 서비스만 일시 활성화) |
| **INFO** | 정상 동작 기록 (서버 시작, 요청 처리 등) | 활성화 |
| **WARN** | 잠재적 문제 (재시도 성공, 설정 미최적 등) | 활성화 |
| **ERROR** | 요청 실패, 예외 발생 | 활성화 + 알림 연동 |
| **FATAL** | 시스템 중단 수준의 치명적 오류 | 활성화 + 즉시 알림 |

### 구조화 로그 필드 표준

```
권장 필드:
  - timestamp: ISO 8601 형식 (예: 2024-03-15T14:30:22Z)
  - level: 로그 레벨 (ERROR, INFO 등)
  - service: 서비스명 (payment, user 등)
  - trace_id: 분산 추적 ID (Observability 3축 연결의 핵심)
  - message: 사람이 읽을 수 있는 메시지
  - context: 추가 정보 (user_id, request_id, duration_ms 등)
```

## Grafana Loki vs Elasticsearch: 왜 두 가지가 공존하는가

두 도구는 근본적으로 다른 설계 철학을 가지고 있다.

| 항목 | Elasticsearch | Grafana Loki |
|------|--------------|--------------|
| **인덱싱 방식** | 풀텍스트 인덱스: 로그 본문의 모든 단어를 역인덱스(단어→문서 매핑표)로 생성. 어떤 단어든 즉시 검색 가능 | 레이블만 인덱싱: `{service="payment", level="ERROR"}` 같은 레이블(태그)만 인덱스에 저장. 로그 본문은 인덱싱하지 않고 압축 저장 |
| **검색 방식** | 인덱스 조회 → 즉시 결과 | 레이블로 대상 범위를 좁힌 후, 해당 로그 청크를 순차 스캔(grep과 유사) |
| **검색 성능** | 매우 빠름 (수 ms) | 레이블 필터 후 grep이므로 상대적으로 느림 (수 초) |
| **저장 비용** | 높음 (인덱스가 원본의 1.5~2배 추가 공간 차지) | 낮음 (인덱스 최소, 로그 본문은 Object Storage에 압축 저장) |
| **운영 복잡도** | 높음 (JVM 힙 튜닝, 샤드 수 관리, 클러스터 상태 모니터링 필요) | 낮음 (Stateless 컴포넌트 + Object Storage) |
| **적합 상황** | 보안 분석(SIEM), 복잡한 전문 검색이 필요한 경우 | 비용 효율이 중요하고, Grafana 생태계를 사용하는 경우 |

## 핫/웜/콜드 티어링: 왜 로그를 계층화하는가

로그 데이터는 시간이 지남에 따라 검색 빈도가 급격히 감소한다. 최근 1일 로그가 전체 검색의 80% 이상을 차지한다. 모든 로그를 동일한 고성능 스토리지에 보관하면 비용이 불필요하게 높아진다. 따라서 검색 빈도에 따라 스토리지 계층을 분리한다.

```
Hot  (0~7일)  : SSD 노드에 저장. 원본 인덱스 그대로 유지. 가장 빠른 검색
Warm (7~30일) : HDD 노드로 이동. Force Merge 수행 → 읽기 전용
Cold (30~90일): S3 Searchable Snapshot으로 전환
Frozen (90일+): S3 only. 규정 준수(컴플라이언스)용 보관. 검색 시 수 분 소요
Delete: ILM 정책에 의해 자동 삭제
```

### Elasticsearch 내부 용어 설명

- **Force Merge**: Elasticsearch는 데이터를 여러 개의 세그먼트(segment, 디스크에 저장된 불변 데이터 블록)에 나누어 저장한다. Force Merge는 여러 세그먼트를 하나로 병합하는 작업이다. 병합 후에는 삭제된 문서가 실제로 디스크에서 제거되고, 검색 시 읽어야 할 파일 수가 줄어들어 성능이 향상된다. Warm 계층에서는 더 이상 새 데이터가 유입되지 않으므로 Force Merge가 안전하다.

- **ILM (Index Lifecycle Management)**: 인덱스의 생성부터 삭제까지의 수명을 자동으로 관리하는 Elasticsearch 기능이다. "7일 경과 시 Warm으로 이동, 30일 경과 시 Cold로 전환, 90일 경과 시 삭제" 같은 정책을 한 번 설정하면 자동으로 실행된다.

- **Searchable Snapshot**: 인덱스를 S3 같은 Object Storage에 스냅샷으로 저장하면서도 검색이 가능한 기능이다. 일반 인덱스와 달리 로컬 디스크를 사용하지 않으므로 비용이 크게 절감된다. 검색 시에는 필요한 데이터만 S3에서 캐시하여 읽는다. Elasticsearch 7.11 이상에서 지원.

## 로그 파이프라인 처리 단계

```
수집 → 파싱 → 필터링 → 보강 → 라우팅 → 저장

파싱: 비정형 텍스트 로그를 구조화 필드로 변환
  예: "192.168.1.1 GET /api/users 200 45ms"
      → {ip: "192.168.1.1", method: "GET", path: "/api/users", status: 200, duration_ms: 45}

필터링: 불필요한 로그 제거 및 민감 정보 보호
  - DEBUG 로그 제거 (프로덕션 비용 30~50% 절감 효과, Grafana Labs 사례 발표 기준)
  - PII(Personally Identifiable Information, 개인식별정보) 마스킹
    예: credit_card: "4111-xxxx-xxxx-1234"

보강: 수집 시점에 추가 정보를 덧붙임
  - IP → 지역 정보 매핑 (GeoIP DB 활용)
  - Kubernetes Pod Name → 서비스명/네임스페이스 매핑

라우팅: 서비스별/심각도별 다른 저장소로 분배
  - ERROR 이상 → Elasticsearch (빠른 검색)
  - INFO → Loki (비용 효율)
  - 감사(Audit) 로그 → S3 장기 보관
```

## 로그 기반 메트릭 생성

로그에서 메트릭을 추출하면, 별도의 계측 코드 없이도 알림을 설정할 수 있다.

```
방식: 로그 패턴을 기반으로 수치 메트릭을 자동 생성

예: ERROR 레벨 로그 발생 빈도 → Counter 메트릭 생성
    → Prometheus에서 rate() 계산 → 임계값 초과 시 알림

도구:
  - Loki의 LogQL metric queries: 로그 쿼리 결과를 메트릭으로 변환
  - Fluentd의 prometheus 플러그인: 로그 처리 중 메트릭 생성
  - Vector의 log_to_metric transform: 로그 → 메트릭 변환 파이프라인
```

## 실무 팁

```
1. 프로덕션 로그 비용 절감 전략
   - DEBUG 로그 비활성화만으로 30~50% 비용 절감 (일반적으로 DEBUG가 전체 로그 볼륨의 30~50% 차지)
   - 구조화 로그를 사용하면 Loki 환경에서 인덱싱 비용 절감 (레이블만 인덱스)
   - PII(개인정보) 마스킹은 GDPR, 개인정보보호법 등 법적 의무이기도 함

2. 로그 보존 기간 권장 (업계 일반적 기준)
   - 실시간 검색용: 7~14일 (Hot 계층, SSD)
   - 분석/감사용: 30~90일 (Warm/Cold, HDD/S3)
   - 컴플라이언스: 1~7년 (S3 Glacier 등, 금융업 3년, 의료 7년 등 규정에 따라 다름)

3. 클라우드별 관리형 로깅 서비스
   - AWS: CloudWatch Logs (기본), OpenSearch Service (고급 검색)
   - GCP: Cloud Logging (구 Stackdriver, 50GB/월 무료)
   - Azure: Azure Monitor Logs (Log Analytics Workspace)
```

---

> **관련 자료**: [Observability](observability.md) | [분산 추적](distributed_tracing.md)

---

## 참고문헌 (References)

- [Grafana Loki 공식 문서](https://grafana.com/docs/loki/latest/)
- [Fluent Bit 공식 문서](https://docs.fluentbit.io/)
- [Elasticsearch ILM (Index Lifecycle Management)](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-lifecycle-management.html)
- [Elasticsearch Searchable Snapshots](https://www.elastic.co/guide/en/elasticsearch/reference/current/searchable-snapshots.html)
- [AWS CloudWatch Logs 개발자 가이드](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/WhatIsCloudWatchLogs.html)
- [Vector - 고성능 로그 수집기](https://vector.dev/docs/)
