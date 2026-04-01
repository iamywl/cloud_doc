# 이벤트 소스와 트리거

## 등장 배경

Lambda는 스스로 실행되지 않는다. 반드시 "무언가가 발생했을 때" 실행된다. 이 "무언가"를 이벤트 소스(Event Source)라고 하며, Lambda가 어떤 이벤트 소스와 연결되느냐에 따라 호출 방식, 재시도 동작, 실패 처리 방법이 완전히 달라진다.

기존 서버 기반 아키텍처에서는 개발자가 직접 폴링 루프를 구현하거나(예: while True로 SQS를 주기적으로 조회), 웹훅 엔드포인트를 만들어 콜백을 받았다. Lambda의 이벤트 소스 모델은 이런 연결 코드를 AWS가 관리하도록 추상화한 것이다.

---

## 1. Lambda 이벤트 소스 유형 — 3가지 호출 방식과 선택 기준

Lambda의 호출 방식은 3가지이며, 각각 "누가 Lambda를 호출하는가"와 "실패 시 어떻게 동작하는가"가 근본적으로 다르다.

```
1. 동기 호출 (Synchronous)
   [호출자] → [Lambda] → [응답 반환]

   동작: 호출자가 Lambda 실행이 완료될 때까지 대기하고, 응답을 직접 받는다.
   재시도: 호출자가 직접 해야 한다 (Lambda는 재시도하지 않음).
   적합: 사용자에게 즉시 응답을 돌려줘야 하는 경우.
   예: API Gateway, ALB, CloudFront (Lambda@Edge)

2. 비동기 호출 (Asynchronous)
   [이벤트] → [Lambda 내부 큐] → [Lambda 실행]

   동작: 이벤트를 Lambda 내부 큐에 넣고, 호출자에게 즉시 202 Accepted를 반환.
         Lambda 서비스가 큐에서 이벤트를 꺼내 실행한다.
   재시도: Lambda 서비스가 자동으로 최대 2회 재시도 (총 3회 시도).
   실패 시: DLQ(Dead Letter Queue) 또는 Destination으로 전달.
   적합: 호출자가 결과를 기다릴 필요 없는 경우 (비동기 처리).
   예: S3 이벤트, SNS, CloudWatch Events, EventBridge

3. 이벤트 소스 매핑 (Event Source Mapping)
   [스트림/큐] ←── [Lambda 서비스가 폴링] ──→ [배치 처리]

   동작: Lambda 서비스가 소스(SQS, Kinesis 등)에서 레코드를 직접 폴링하여
         배치 단위로 함수에 전달한다.
   재시도: 소스 유형에 따라 다름 (아래 상세 설명).
   적합: 스트림이나 큐에서 대량의 레코드를 배치 처리하는 경우.
   예: SQS, Kinesis Data Streams, DynamoDB Streams, Amazon MSK(Kafka)
```

### 초보자를 위한 선택 기준

| 질문 | 답변 | 호출 유형 |
|------|------|----------|
| 사용자에게 즉시 응답해야 하는가? | 예 | 동기 (API GW, ALB) |
| 처리 결과를 기다릴 필요 없는가? | 예 | 비동기 (S3, SNS, EventBridge) |
| 큐나 스트림에서 레코드를 읽어 처리하는가? | 예 | 이벤트 소스 매핑 (SQS, Kinesis, DDB Streams) |

---

## 2. S3 이벤트 트리거

S3 버킷에 객체가 생성(PUT), 삭제(DELETE), 복사(COPY) 등의 작업이 발생하면 Lambda를 자동 호출한다.

```
S3 → Lambda 흐름:

[S3 버킷]
    │ 이벤트 (PUT, DELETE, COPY 등)
    ↓
[Lambda 함수]
    │
    ├── 이미지 업로드 → 썸네일 생성
    ├── CSV 업로드 → 데이터 파싱/적재
    └── 로그 파일 → 분석/알림

이벤트 구조 (핵심 필드):
{
  "Records": [{
    "s3": {
      "bucket": {"name": "my-bucket"},
      "object": {
        "key": "uploads/image.jpg",  ← 어떤 파일이 업로드되었는지
        "size": 1024                 ← 파일 크기 (바이트)
      }
    }
  }]
}

주의사항:
  → 같은 버킷에 쓰면 무한 루프 위험:
    Lambda가 처리 결과를 같은 버킷에 저장하면, 저장 이벤트가 다시 Lambda를 호출.
    해결: 입력 버킷(raw-images)과 출력 버킷(processed-images)을 분리.
    또는 접두사 필터(prefix: uploads/)로 트리거 범위를 한정.
  → 대용량 파일은 S3 Select로 필요한 부분만 읽기
    (예: 1GB CSV에서 특정 컬럼만 읽으면 데이터 전송량 90% 절감)
```

---

## 3. SQS 트리거

SQS(Simple Queue Service, 메시지 큐 서비스)는 이벤트 소스 매핑 방식으로 Lambda와 연결된다. Lambda 서비스가 SQS를 주기적으로 폴링하여 메시지를 배치 단위로 가져온다.

```
SQS → Lambda 폴링:

[Producer(메시지 생산자)] → [SQS Queue] ←── [Lambda 서비스가 폴링]
                                               │
                                          [배치 처리]
                                          (1~10,000 메시지를 한 번에)

설정:
  배치 크기     : 1~10,000 (Standard Queue), 1~10 (FIFO Queue)
  배치 윈도우   : 최대 300초 대기 후 배치 전달
                 (메시지가 적을 때 모아서 처리하여 Lambda 호출 횟수 절감)
  동시성        : 큐 메시지 수에 비례하여 Lambda가 자동 스케일
  실패 처리     : 재시도 → maxReceiveCount 초과 시 DLQ로 이동
```

### maxReceiveCount와 DLQ — 왜 이 설정이 필요한가

SQS에서 Lambda가 메시지를 가져가면 해당 메시지는 "비가시(invisible)" 상태가 된다. Lambda가 정상 처리하면 메시지를 삭제한다. 하지만 Lambda가 실패(에러, 타임아웃)하면 메시지는 삭제되지 않고, Visibility Timeout(비가시 시간) 후 다시 큐에 나타나 재처리된다.

문제는 **지속적으로 실패하는 메시지**(예: 잘못된 형식의 데이터)가 무한 재시도되는 것이다. 이런 "독 메시지(Poison Message)"가 큐를 점유하면 정상 메시지의 처리가 지연된다.

`maxReceiveCount`는 하나의 메시지가 최대 몇 번 수신될 수 있는지를 제한한다. 이 횟수를 초과하면 메시지는 DLQ(Dead Letter Queue, 처리 실패 메시지를 별도 저장하는 큐)로 자동 이동된다.

```
maxReceiveCount 동작 예시 (maxReceiveCount = 3):

[메시지 A] → Lambda 처리 → 실패 (1번째 수신)
                → Visibility Timeout 후 큐에 복귀
[메시지 A] → Lambda 처리 → 실패 (2번째 수신)
                → Visibility Timeout 후 큐에 복귀
[메시지 A] → Lambda 처리 → 실패 (3번째 수신, maxReceiveCount 도달)
                → DLQ로 자동 이동

권장값: 3~5
  → 너무 작으면 (1~2): 일시적 오류에도 DLQ로 빠져 재처리 기회가 적음
  → 너무 크면 (10+): 독 메시지가 오래 큐에 남아 처리 지연 발생
```

### FIFO 큐 + Lambda

```
FIFO(First In, First Out) 큐:
  → MessageGroupId별 순서 보장
    (같은 그룹의 메시지는 보낸 순서대로 처리됨)
  → 같은 그룹 내 직렬 처리
    (메시지 A 처리가 끝나야 메시지 B 처리 시작)
  → 처리량: 그룹 수에 비례
    (그룹이 100개면 Lambda 100개가 병렬 실행 가능)
```

---

## 4. Kinesis Data Streams 트리거

Kinesis Data Streams(실시간 데이터 스트림 서비스)는 대량의 실시간 데이터를 처리하기 위한 서비스이다. 샤드(Shard, 스트림을 분할한 단위)별로 Lambda 인스턴스가 할당되어 순서를 보장하며 배치 처리한다.

```
Kinesis → Lambda:

[Producer] → [Kinesis Stream (N 샤드)]
                    │
              ┌─────┼─────┐
              ↓     ↓     ↓
          [Lambda] [Lambda] [Lambda]
          (샤드1)  (샤드2)  (샤드3)
          순서 보장  순서 보장  순서 보장

특징:
  → 샤드당 1개 Lambda 인스턴스가 기본 (순서 보장을 위해)
  → 배치 크기: 1~10,000 레코드
  → Parallelization Factor: 샤드당 동시 처리 수를 최대 10까지 증가.
    순서 보장이 덜 중요한 경우 처리량을 10배로 높일 수 있다.
  → 체크포인트: Lambda가 어디까지 처리했는지를 자동 관리
  → Bisect on Error: 오류 발생 시 배치를 반으로 나눠 재시도.
    1,000건 배치에서 1건이 실패하면, 500건 + 500건으로 나누어 재시도하여
    실패 레코드를 격리한다.

Kinesis vs SQS — 선택 기준:
  | 기준 | Kinesis | SQS |
  |------|---------|-----|
  | 순서 보장 | 샤드 내 보장 | FIFO 큐만 지원 |
  | 다중 소비자 | 지원 (여러 Lambda가 같은 스트림 읽기) | 미지원 (읽으면 사라짐) |
  | 데이터 보존 | 24시간~365일 보존 | 처리 후 삭제 |
  | 처리 모델 | 실시간 스트림 | 메시지 큐잉 |
  | 비용 구조 | 샤드 시간당 과금 ($0.015/hr) | 요청당 과금 ($0.40/1M) |
```

---

## 5. DynamoDB Streams 트리거

DynamoDB Streams는 DynamoDB 테이블의 항목이 생성(INSERT), 수정(MODIFY), 삭제(REMOVE)될 때 변경 레코드를 스트림에 기록한다. 이를 Change Data Capture(CDC, 데이터 변경을 캡처하는 패턴)라고 한다.

```
DynamoDB Streams → Lambda:

[DynamoDB 테이블]
    │ INSERT / MODIFY / REMOVE
    ↓
[DynamoDB Stream]
    │
    ↓
[Lambda 함수]
    ├── 다른 테이블에 비정규화 데이터 동기화
    ├── Elasticsearch/OpenSearch에 인덱싱
    ├── 변경 이력 감사 로그 기록 (S3에 저장)
    └── 실시간 알림 발송 (주문 상태 변경 → 고객 알림)

이벤트 구조:
{
  "eventName": "MODIFY",
  "dynamodb": {
    "Keys": {"userId": {"S": "user-123"}},
    "NewImage": { ... },    ← 변경 후 데이터
    "OldImage": { ... }     ← 변경 전 데이터
  }
}

StreamViewType (어떤 데이터를 스트림에 기록할지 선택):
  KEYS_ONLY        : 키만 전달 (최소 데이터, 비용 절감)
  NEW_IMAGE         : 변경 후 데이터만
  OLD_IMAGE         : 변경 전 데이터만
  NEW_AND_OLD_IMAGES: 변경 전후 모두 (CDC에 최적 — 무엇이 어떻게 바뀌었는지 비교 가능)

주의: 스트림 레코드는 24시간만 보관된다.
  처리 Lambda가 장시간 중단되면 보관 기간이 지난 레코드는 유실된다.
```

---

## 6. Amazon EventBridge

EventBridge(이벤트 버스 서비스)는 이벤트 기반 아키텍처의 중앙 허브 역할을 한다. AWS 서비스, 커스텀 애플리케이션, SaaS 서비스에서 발생하는 이벤트를 규칙(Rule) 기반으로 필터링하여 타깃에 라우팅한다.

```
EventBridge 아키텍처:

[이벤트 소스]              [이벤트 버스]          [타깃]
  AWS 서비스 (90+ 연동) →                     → Lambda
  커스텀 앱             →   [규칙 매칭]         → SQS
  SaaS 파트너           →   (이벤트 패턴 기반    → Step Functions
  (Zendesk, Datadog 등)     필터링)            → SNS
                                              → HTTP (API destination)

이벤트 패턴 예시 (콘텐츠 기반 필터링):
{
  "source": ["aws.ec2"],
  "detail-type": ["EC2 Instance State-change"],
  "detail": {
    "state": ["stopped", "terminated"]
  }
}
→ "EC2 인스턴스가 중지 또는 종료되었을 때만" 규칙이 매칭됨

EventBridge vs SNS — 왜 EventBridge가 등장했는가:
  SNS는 토픽을 구독하면 모든 메시지를 받는다. 특정 조건의 메시지만 받으려면
  구독자 측에서 필터링해야 했다 (SNS 필터 정책은 제한적).
  EventBridge는 이벤트 패턴으로 세밀한 콘텐츠 기반 필터링이 가능하고,
  스키마 레지스트리(이벤트 구조를 자동 발견/문서화)와 SaaS 통합을 제공한다.

  | 기준 | EventBridge | SNS |
  |------|-------------|-----|
  | 필터링 | 이벤트 내용 기반 세밀한 매칭 | 속성 기반 필터 (제한적) |
  | SaaS 통합 | 지원 (Zendesk, Datadog 등) | 미지원 |
  | 스키마 | 스키마 레지스트리로 자동 문서화 | 없음 |
  | 팬아웃 | 규칙당 5개 타깃 | 구독자 무제한 (1,250만) |
  | 비용 | $1.00/1M 이벤트 | $0.50/1M 발행 |

EventBridge 스케줄러:
  → cron/rate 기반 Lambda 주기 호출 (CloudWatch Events의 후속 서비스)
  → rate(5 minutes): 5분마다 실행
  → cron(0 9 * * ? *): 매일 UTC 09시 실행
```

---

## 7. 이벤트 소스별 실패 처리 — 전체 비교

각 호출 유형의 실패 처리 방식이 다르므로, 이 차이를 정확히 이해하는 것이 데이터 유실을 방지하는 핵심이다.

| 소스 유형 | 재시도 | 실패 처리 | 순서 보장 |
|----------|--------|----------|----------|
| 동기 (API GW) | 호출자가 재시도 | 에러 응답 반환 | - |
| 비동기 (S3, SNS) | 자동 2회 (총 3회) | DLQ 또는 Destination | 없음 |
| SQS | Visibility Timeout 후 재시도 | maxReceiveCount 초과 시 DLQ | FIFO만 |
| Kinesis/DDB Stream | 기본 무한 재시도 (설정 변경 필수) | Bisect, Skip, Destination | 샤드 내 |

```
실패 처리 모범 사례:

1. 비동기: On-Failure Destination → SQS DLQ로 설정
   (Destination은 DLQ보다 더 많은 정보를 포함: 에러 메시지, 요청 페이로드)
2. SQS: maxReceiveCount(3~5) 후 DLQ로 이동
3. Kinesis/DDB Streams:
   기본값이 무한 재시도이므로, 실패 레코드가 스트림을 영구히 차단할 수 있다.
   반드시 MaximumRetryAttempts를 설정하고 On-Failure Destination을 지정해야 한다.
4. 모든 DLQ: CloudWatch Alarm으로 DLQ 메시지 수(ApproximateNumberOfMessages) 모니터링
   → DLQ에 메시지가 1건이라도 들어오면 알림 발송
5. DLQ 메시지 재처리 자동화 (Lambda로 DLQ 메시지를 읽어 원본 큐/스트림에 재전송)
```

---

> **핵심 정리**: Lambda의 이벤트 소스는 동기/비동기/이벤트 소스 매핑 3가지로 구분된다. "사용자에게 즉시 응답"은 동기, "결과를 기다릴 필요 없음"은 비동기, "큐/스트림에서 대량 처리"는 이벤트 소스 매핑이다. 각 유형별 재시도 동작과 실패 처리 방식이 다르므로, DLQ와 모니터링 설정이 필수이다.

## 주의사항

```
1. S3 이벤트 → Lambda: 같은 버킷 읽기/쓰기 시 무한 루프 위험 (접두사 분리 필수)
2. SQS DLQ의 maxReceiveCount는 3~5 권장
   → 너무 크면 독 메시지가 큐에 오래 남아 정상 메시지 처리를 지연시킴
3. Kinesis 처리 실패 시 기본값은 무한 재시도
   → MaximumRetryAttempts를 반드시 설정하지 않으면 스트림 전체가 멈출 수 있음
4. EventBridge 규칙은 계정당 300개 기본 한도
   → 대규모 시 한도 증가 요청 필요 (AWS Support)
5. DynamoDB Streams 레코드는 24시간만 보관
   → Lambda 처리 중단이 24시간을 초과하면 데이터 유실
```

## 참고문헌 (References)

- [AWS Lambda 이벤트 소스 매핑](https://docs.aws.amazon.com/lambda/latest/dg/invocation-eventsourcemapping.html)
- [Amazon EventBridge 사용 설명서](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-what-is.html)
- [Amazon SQS를 Lambda와 함께 사용](https://docs.aws.amazon.com/lambda/latest/dg/with-sqs.html)
- [DynamoDB Streams와 Lambda](https://docs.aws.amazon.com/lambda/latest/dg/with-ddb.html)
- [Amazon Kinesis와 Lambda](https://docs.aws.amazon.com/lambda/latest/dg/with-kinesis.html)
