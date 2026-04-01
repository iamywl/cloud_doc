# 서버리스 - 고급 문제

## 난이도: `고급`

---

### 문제 1
> 대규모 이커머스 플랫폼의 주문 처리 시스템을 서버리스로 설계하시오. 일 100만 건 주문, 피크 시 초당 500건을 처리해야 하며, 결제/재고/배송/알림 서비스가 포함된다. 아키텍처, 동시성 관리, Saga 패턴 장애 처리 전략을 포함하여 서술하시오.

<details><summary>답안 보기</summary>

**아키텍처 설계 — 왜 이렇게 구성하는가:**

```
[클라이언트] → [API GW] → [Lambda: 주문 수신]
                              │
                              ↓
                          [SQS: 주문 큐] ← 버퍼 역할 (동시성 폭증 방지)
                              │
                              ↓
                    [Step Functions: 주문 워크플로우]
                         │
                    ┌────┼────────┬──────────┐
                    ↓    ↓        ↓          ↓
                [재고]  [결제]  [배송]     [알림]
```

SQS를 중간 버퍼로 두는 이유: 피크 시 초당 500건이 직접 Step Functions를 호출하면 Lambda 동시성이 순간적으로 폭증한다. SQS가 메시지를 큐에 쌓아두고 Lambda가 점진적으로 처리하면, 동시성이 완만하게 증가하여 스로틀링을 방지한다.

**동시성 관리:**
- API Gateway: 계정 레벨 스로틀링 10,000 RPS(AWS 기본값)로 계정 전체 보호
- SQS를 버퍼로 사용: Lambda 동시성이 큐 깊이에 비례하여 점진적으로 증가
- 주문 수신 Lambda: 예약 동시성 200으로 설정하여 다른 함수의 폭증으로 이 함수가 스로틀링되는 것을 방지
- Step Functions: Standard Workflow, 초당 2,000 상태 전환 가능 (AWS 기본 한도)
- DynamoDB: 온디맨드 모드로 쓰기 용량 자동 스케일링

**동시성 계산:**
```
피크: 500 RPS × 평균 실행 시간 0.2초 = 100 동시 실행 (주문 수신 Lambda)
Step Functions: 500건/초 × 10단계 = 5,000 상태 전환/초 → 한도 증가 필요
```

**Saga 패턴 워크플로우 설계:**

Saga 패턴이 필요한 이유: 재고(DynamoDB), 결제(외부 PG사 API), 배송(배송 서비스 DB)이 각각 다른 데이터 저장소를 사용하여, 단일 트랜잭션으로 원자적 처리가 불가능하다. 2PC(Two-Phase Commit)는 Lambda의 무상태 특성상 사용할 수 없다.

1. 재고 확인 → 재고 차감 (DynamoDB 조건부 쓰기로 동시성 제어: ConditionExpression으로 재고 > 0일 때만 차감)
2. 결제 처리 → 외부 PG사 API 호출 (Retry: 3회, BackoffRate: 2.0)
3. 배송 생성 → 배송 서비스 API 호출
4. 알림 발송 → SNS Fan-out (이메일 + 푸시 + SMS 동시 발송)

**보상 트랜잭션:**
- 결제 실패 → 재고 복원 Lambda (DynamoDB에 재고 다시 증가)
- 배송 실패 → 결제 환불 Lambda (PG사 환불 API 호출) → 재고 복원 Lambda
- 보상도 실패할 경우 → DLQ에 기록, 수동 처리 대시보드에서 운영팀이 확인

**장애 처리:**
- SQS DLQ: maxReceiveCount 3 설정. 3회 처리 실패한 주문은 DLQ로 이동. maxReceiveCount를 3으로 설정하는 이유: 일시적 오류(네트워크 타임아웃)는 3회 재시도로 충분히 회복되고, 영구적 오류(잘못된 데이터)는 빨리 DLQ로 이동시켜 정상 메시지 처리를 방해하지 않기 위함
- Step Functions 실행 이력: 90일 보관, 실패 원인 추적 가능 (어떤 단계에서 어떤 에러가 발생했는지)
- CloudWatch Alarm: SQS DLQ 메시지 수 > 0, Lambda 에러율 > 5%, Step Functions 실패율 > 1%
- 멱등성: 주문 ID 기반 DynamoDB 조건부 쓰기로 중복 처리 방지 (같은 주문이 2번 처리되어도 재고가 2번 차감되지 않음)

**비용 최적화:**
- SQS 버퍼로 Lambda 동시성을 제어하여 불필요한 Provisioned Concurrency 비용 절감
- Step Functions Express Workflow 검토 (5분 이내 처리 가능하고, At-least-once가 허용되면 비용 90% 절감)
- DynamoDB 온디맨드 → 트래픽 안정화 후 프로비저닝 모드 전환 (최대 70% 절감)

</details>

---

### 문제 2
> 서버리스 아키텍처에서 관찰 가능성(Observability)을 구현하는 전략을 설계하시오. 분산 추적, 로깅, 메트릭, 알림을 포함하여 서술하시오.

<details><summary>답안 보기</summary>

**왜 서버리스에서 관찰 가능성이 특히 중요한가:**
서버리스는 서버에 SSH로 접속하여 로그를 확인할 수 없고, 수십~수백 개의 Lambda 함수가 분산 실행되므로 "어디서 에러가 발생했는지, 어떤 경로로 요청이 처리되었는지" 추적이 어렵다. 관찰 가능성(Observability)은 시스템 외부에서 시스템 내부 상태를 파악할 수 있는 능력이다.

**관찰 가능성의 3요소:**

**1. 분산 추적 (Tracing) — X-Ray:**
- AWS X-Ray를 전체 서비스(API Gateway, Lambda, DynamoDB, SQS)에 활성화
- 요청 흐름을 시각화: API Gateway → Lambda A → DynamoDB → SQS → Lambda B
- 콜드 스타트 vs 웜 스타트를 서브세그먼트로 구분하여 콜드 스타트 빈도/영향 파악
- X-Ray 서비스 맵으로 서비스 간 의존성, 에러율, 평균 지연 시각화
- Lambda에서 X-Ray SDK로 외부 API 호출에 커스텀 서브세그먼트 추가 (병목 식별)

**2. 구조화된 로깅 (Structured Logging):**
- JSON 형식으로 로그 출력하여 CloudWatch Logs Insights로 SQL 유사 쿼리 가능
- 모든 로그에 correlationId(요청 추적 ID, 하나의 요청이 여러 Lambda를 거칠 때 동일 ID 부여)를 포함
- Lambda Powertools 라이브러리 활용 (Python/TypeScript/Java에서 구조화 로깅, 추적, 메트릭을 자동화)

```json
{
  "level": "INFO",
  "correlationId": "req-abc-123",
  "function": "processOrder",
  "orderId": "order-456",
  "duration": 245,
  "coldStart": false,
  "message": "Order processed successfully"
}
```

- 로그 레벨 전략: ERROR → 즉시 알림, WARN → 집계 후 리뷰, INFO → 분석/디버깅용

**3. 커스텀 메트릭:**
- CloudWatch Embedded Metric Format(EMF): 로그와 메트릭을 하나의 JSON으로 동시 수집. 별도 CloudWatch PutMetricData API 호출 불필요 → 비용 절감
- 비즈니스 메트릭: 주문 처리 시간, 결제 성공률, 에러 유형별 카운트
- 시스템 메트릭: Lambda 동시성 사용률, DynamoDB 스로틀링 횟수, SQS 큐 깊이(ApproximateNumberOfMessages)

**알림 체계 (심각도별 분류):**
- P1 (즉시 대응): Lambda 에러율 5% 초과, DLQ 메시지 1건 이상 발생 → PagerDuty/Slack
- P2 (1시간 내): 처리 지연(Duration P99) 증가, 동시성 80% 도달 → Slack
- P3 (다음 업무일): 비용 이상 증가, 성능 추이 변화 → 이메일

**대시보드 구성 (CloudWatch Dashboards):**
- 운영 대시보드: Lambda 호출수/에러수/실행시간, DynamoDB 읽기/쓰기 처리량, SQS 큐 깊이
- 비즈니스 대시보드: 주문 수, 성공/실패율, 평균 처리 시간
- 비용 대시보드: 서비스별 일일 비용 추이 (Cost Explorer API 연동)

</details>

---

### 문제 3
> 일 5,000만 건의 IoT 센서 데이터를 서버리스로 수집/처리/분석하는 데이터 파이프라인을 설계하시오. 실시간 이상 탐지와 배치 분석을 모두 포함해야 한다.

<details><summary>답안 보기</summary>

**아키텍처 설계 — Lambda Architecture를 서버리스로 구현:**

Lambda Architecture(빅데이터 아키텍처 패턴)는 실시간 경로(Hot Path)와 배치 경로(Cold Path)를 분리하여 각각 최적화하는 패턴이다.

**실시간 경로 (Hot Path):**
- IoT 디바이스 → IoT Core (MQTT 프로토콜, 경량 IoT 메시징 프로토콜) → IoT Rule → Kinesis Data Streams
- Kinesis → Lambda (텀블링 윈도우 1분): 센서별 평균/최대/최소 집계
  텀블링 윈도우: 고정 시간 간격(1분)으로 레코드를 모아서 Lambda에 전달
- Lambda → DynamoDB (실시간 대시보드 데이터 저장)
- Lambda에서 이상 탐지: DynamoDB에 저장된 직전 24시간 이동 평균과 비교.
  현재 값이 이동 평균 + 3 표준편차(σ)를 초과하면 이상 판정 → SNS로 운영팀 알림

**배치 경로 (Cold Path):**
- Kinesis → Firehose → 변환 Lambda (JSON→Parquet 포맷 변환) → S3 Data Lake
- S3 파티셔닝: device_type/year/month/day/hour (쿼리 패턴에 맞춤)
- Glue Crawler → Glue Data Catalog (테이블 스키마 자동 등록)
- Athena 쿼리: SQL로 S3 데이터를 직접 분석 ($5/TB 스캔)
- QuickSight 대시보드: 일별/주별 트렌드, 디바이스별 상태 시각화

**이상 탐지 상세 메커니즘:**
1. 1분 텀블링 윈도우로 센서별 통계(평균, 최대, 최소, 표준편차) 계산
2. DynamoDB에 직전 24시간 이동 평균(Moving Average)을 저장/갱신
3. 현재 윈도우의 평균값이 이동 평균 + 3σ(표준편차의 3배, 정상 범위의 99.7% 밖)를 초과하면 이상 판정
4. 이상 이벤트 발생 시 Step Functions 워크플로우 실행:
   알림(SNS) → 자동 조치(IoT Core를 통해 디바이스 재시작 명령) → 에스컬레이션(지속 시 운영팀 호출)

**스케일링 고려사항:**
- Kinesis: 샤드 수 = max(피크 초당 레코드/1,000, 피크 초당 데이터/1MB). 피크 2,000건/초 → 최소 2샤드, 여유 포함 8샤드
- Lambda 동시성 = 샤드 수 × ParallelizationFactor (예: 8 × 5 = 40 동시 실행)
- DynamoDB: 온디맨드 모드 (초당 쓰기 변동에 자동 대응)
- IoT Core: 자동 스케일링 (제한 없음)

**장애 처리:**
- Kinesis 처리 실패: BisectBatchOnFunctionError(실패 시 배치를 반으로 나눠 문제 레코드 격리) + MaximumRetryAttempts: 3 + OnFailure → SQS DLQ
- Firehose 변환 실패: 에러 버킷에 원본 데이터 자동 저장 (후속 재처리 가능)
- IoT 디바이스 오프라인: Last Will and Testament(LWT, MQTT에서 클라이언트가 비정상 연결 해제 시 자동 발행되는 메시지)로 상태 감지

**비용 (월간 추정):**
| 서비스 | 산출 근거 | 월 비용 |
|--------|----------|--------|
| IoT Core | 50M 메시지 × $1.00/1M | $50 |
| Kinesis | 8 샤드 × $0.015/hr × 730hr | $87.60 |
| Lambda (실시간) | 8 × 5 × 12회/hr × 730hr | ~$30 |
| Firehose | 1.5TB × $0.029/GB | $43.50 |
| S3 (Parquet) | ~500GB | $11.50 |
| DynamoDB | 온디맨드 | ~$25 |
| **합계** | | **~$250/월** |

(각 항목의 금액은 AWS 해당 서비스 요금 페이지 기준 추정)

</details>

---

### 문제 4
> 기존 모놀리식 REST API를 서버리스 마이크로서비스로 점진적으로 마이그레이션하는 전략을 설계하시오. Strangler Fig 패턴을 적용하고, 마이그레이션 단계별 리스크와 완화 방안을 포함하시오.

<details><summary>답안 보기</summary>

**Strangler Fig 패턴이란:**
기존 시스템을 감싸는 새 시스템을 점진적으로 구축하여, 트래픽을 조금씩 새 시스템으로 전환하다가 최종적으로 기존 시스템을 제거하는 마이그레이션 패턴이다. 무화과나무(Fig)가 숙주 나무를 감싸며 성장하다가 결국 대체하는 것에 비유한 이름이다.

API Gateway를 앞에 배치하여 요청을 점진적으로 새 서비스로 라우팅한다. API Gateway의 라우팅 규칙만 변경하면 즉시 원복(롤백)이 가능하므로 리스크가 낮다.

**1단계: Facade 구축 (1개월)**
- API Gateway(HTTP API)를 프록시로 배치하여 모든 요청을 기존 모놀리스로 전달 (100%)
- 이 단계에서 트래픽 패턴, API 호출 빈도, 응답 시간 기준선(baseline)을 수집
- 리스크: API Gateway 지연 추가 (~5ms) → 완화: HTTP API 사용으로 지연 최소화

**2단계: 신규 기능 서버리스 구현 (2~3개월)**
- 새로 개발하는 기능은 Lambda로 구현하여 API Gateway에서 해당 경로만 Lambda로 라우팅
- 기존 경로는 모놀리스 유지
- 리스크: 두 시스템 간 데이터 정합성 → 완화: DynamoDB Streams 또는 EventBridge로 이벤트 기반 동기화

**3단계: 독립 모듈 분리 (4~8개월)**
- 결합도가 낮은 모듈부터 Lambda로 이전 (알림, 이미지 처리, 검색)
- API Gateway 라우팅을 Canary 배포(1%→10%→50%→100%)로 점진 전환
- 기존 DB 공유: 초기에는 RDS Proxy(RDS 연결 풀링 서비스)를 통해 기존 DB에 접근
- 리스크: DB 스키마 공유로 인한 결합 → 완화: 읽기는 DynamoDB 복제본 사용, 쓰기는 이벤트로 원본 DB에 전파

**4단계: 핵심 모듈 분리 (9~14개월)**
- 주문, 결제 등 핵심 로직을 Lambda + Step Functions으로 전환
- 데이터 저장소 분리: RDS → DynamoDB (또는 Aurora Serverless v2)
- 리스크: 데이터 마이그레이션 중 정합성 → 완화: 이중 쓰기(dual-write, 양쪽 DB에 동시에 쓰기) + 검증 Lambda(양쪽 데이터를 비교하여 불일치 탐지)

**5단계: 모놀리스 제거 (15~18개월)**
- 잔여 기능 전환 완료
- 기존 EC2/RDS 인프라 제거
- 리스크: 숨겨진 의존성 → 완화: 모놀리스를 즉시 제거하지 않고 1개월 대기, API Gateway 로그에서 모놀리스 라우팅 트래픽이 0임을 확인 후 제거

**공통 완화 전략:**
- 기능 플래그(feature flag): 코드 변경 없이 신규/기존 시스템 전환 가능
- Canary 배포: API Gateway 가중치 라우팅으로 트래픽을 점진적으로 전환
- 롤백 계획: API Gateway 라우팅만 변경하면 즉시 원복 가능 (수 초 이내)
- 병렬 실행(Shadow Traffic): 양쪽에서 동시에 처리하고 결과를 비교하여 동작 일치 확인

</details>

---

### 문제 5
> 서버리스 아키텍처의 보안 위협과 대응 전략을 종합적으로 서술하시오. OWASP Serverless Top 10을 참고하여 Lambda, API Gateway, DynamoDB 관점의 보안 설계를 포함하시오.

<details><summary>답안 보기</summary>

**서버리스 보안의 특수성:**
서버리스에서는 OS 보안 패치를 클라우드가 관리하므로 인프라 수준의 보안 부담은 줄어들지만, 애플리케이션 수준의 보안 위협은 여전히 존재하며 공격 표면(attack surface)이 다양해진다. 각 Lambda 함수가 개별 이벤트 소스(API GW, S3, SQS 등)로부터 데이터를 받으므로, 입력 검증 지점이 분산된다.

**1. 함수 이벤트 데이터 주입 (Injection):**
- 위협: 이벤트 데이터(API GW body, S3 키 이름, SQS 메시지 본문)에 SQL Injection, Command Injection 등 악성 코드 주입
- 대응: 모든 입력 데이터를 검증/정제(sanitize). 파라미터화된 쿼리 사용. 이벤트 스키마 검증 (JSON Schema로 필수 필드, 타입, 범위 검증)

**2. 과도한 권한 (Broken Authentication/Authorization):**
- 위협: Lambda IAM Role에 `"Action": "*", "Resource": "*"` 같은 과도한 권한 부여. 하나의 Lambda가 침해되면 전체 AWS 리소스에 접근 가능
- 대응: 최소 권한 원칙(Least Privilege) — 각 함수별 전용 IAM Role 생성. 특정 DynamoDB 테이블, 특정 S3 버킷의 특정 접두사만 허용. SAM Policy Templates 활용

**3. 민감 데이터 노출:**
- 위협: 환경변수에 평문 비밀번호 저장 (CloudTrail에 노출 가능), 로그에 개인정보(PII) 출력
- 대응: Secrets Manager 또는 SSM Parameter Store SecureString으로 민감 정보 관리. 로그에 PII 마스킹(이메일: `u***@example.com`). 전송 시 TLS 강제

**4. API Gateway 보안:**
- WAF(Web Application Firewall) 연동: SQL Injection, XSS, Rate Limiting 규칙 적용 (REST API만 지원)
- 인증: Cognito JWT 검증 또는 Lambda Authorizer. 인증되지 않은 요청이 Lambda에 도달하지 못하게 차단
- 스로틀링: 계정/스테이지/메서드 레벨 Rate Limit 설정으로 DDoS 완화
- mTLS(Mutual TLS): 클라이언트 인증서 기반 상호 인증 (B2B API에 적합)

**5. DynamoDB 보안:**
- 전송 암호화: TLS (기본 적용, 설정 불필요)
- 저장 암호화: AWS 관리 키 또는 Customer Managed Key (기본 활성)
- 세밀한 접근 제어: IAM Condition Key로 특정 파티션 키의 항목만 접근 허용 (예: 사용자 A는 userId=A인 항목만 접근 가능)
- VPC Endpoint: Gateway 타입 VPC Endpoint로 DynamoDB 트래픽이 퍼블릭 인터넷을 경유하지 않도록 구성

**6. 종속성 취약점 (Supply Chain Attack):**
- 위협: Lambda 레이어나 패키지에 포함된 서드파티 라이브러리의 알려진 취약점(CVE)
- 대응: Snyk, Dependabot, AWS Inspector로 종속성을 정기적으로 스캔. CI/CD 파이프라인에 보안 검사를 통합하여 취약한 버전이 배포되지 않도록 차단. Lambda 레이어를 정기적으로 업데이트

**7. 서비스 거부 (DoS/DDoS):**
- 위협: Lambda 동시성 한도(기본 1,000)를 소진시켜 정상 요청이 스로틀링됨. DynamoDB 쓰기 용량을 초과시켜 서비스 거부
- 대응: 핵심 함수에 예약 동시성(Reserved Concurrency) 설정으로 보장. API Gateway 스로틀링으로 계정 전체 보호. SQS 버퍼로 트래픽 평탄화

**8. 모니터링과 감사:**
- CloudTrail: 모든 AWS API 호출 기록 (누가 언제 무엇을 했는지)
- GuardDuty: Lambda의 비정상 네트워크 활동 탐지 (암호화폐 채굴, 데이터 유출 등)
- AWS Config: 리소스 설정 변경 추적 (Lambda IAM Role이 언제 변경되었는지)
- X-Ray: 비정상 호출 패턴 탐지 (특정 Lambda의 호출 빈도 급증 등)

</details>

---

## 참고문헌 (References)

- [AWS Well-Architected - Serverless Application Lens](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/welcome.html)
- [AWS Lambda Powertools](https://docs.powertools.aws.dev/lambda/python/latest/)
- [AWS X-Ray 개발자 안내서](https://docs.aws.amazon.com/xray/latest/devguide/aws-xray.html)
- [OWASP Serverless Top 10](https://owasp.org/www-project-serverless-top-10/)
- [AWS Serverless Security Best Practices](https://docs.aws.amazon.com/whitepapers/latest/security-overview-aws-lambda/welcome.html)
