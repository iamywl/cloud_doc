# 서버리스 이미지 처리 파이프라인

## 난이도: `중급`

## 등장 배경

이커머스에서 판매자가 상품 이미지를 업로드하면, 다양한 크기의 썸네일 생성, WebP 포맷 변환, 워터마크 적용, 부적절 콘텐츠 탐지를 수행해야 한다. 전통적으로는 EC2 인스턴스에 ImageMagick을 설치하고, SQS를 폴링하는 Worker 프로세스를 직접 구현/운영해야 했다. 이 방식의 문제점은 다음과 같다.

1. **피크 시간 대응**: 피크 시 1,000장/시간이면 EC2를 미리 스케일해야 하고, 비피크 시에는 유휴 비용이 발생
2. **에러 처리의 복잡성**: Worker가 중간에 실패하면 어디서 실패했는지 추적하고, 부분적으로 완료된 작업을 정리해야 함
3. **병렬 처리 구현**: 썸네일/중간/대형/WebP 변환을 병렬로 하려면 멀티스레딩이나 별도 큐 구성이 필요

서버리스(Step Functions + Lambda)는 이 세 가지 문제를 모두 해결한다. Step Functions의 Parallel 상태로 병렬 처리를 선언적으로 구현하고, 각 단계의 에러를 Retry/Catch로 관리하며, Lambda가 이미지 수에 비례하여 자동 스케일된다.

---

## 1. 시나리오

이커머스 "ShopMall"에서 판매자가 상품 이미지를 업로드하면 자동으로 리사이즈, 포맷 변환, 워터마크 적용, 부적절 콘텐츠 탐지를 수행하는 파이프라인을 구축한다. 일 평균 이미지 10,000장, 피크 시 1,000장/시간이다.

---

## 2. 아키텍처

```
[판매자]
    │ Pre-signed URL로 S3에 직접 업로드 (Lambda 비용 절약)
    ↓
[S3: 원본 버킷 (raw-images)]
    │ S3 PUT 이벤트 발생
    ↓
[EventBridge] ← S3 이벤트를 EventBridge로 라우팅 (유연한 필터링)
    │
    ↓
[Step Functions: 이미지 처리 워크플로우]
    │
    ├── 1. [Lambda: 메타데이터 추출]
    │       → EXIF 정보(촬영 일시, 카메라 모델), 크기, 포맷 확인
    │       → DynamoDB에 상태 기록 (PROCESSING)
    │
    ├── 2. [Lambda: 콘텐츠 검수]
    │       → Rekognition(AWS 이미지 분석 서비스) DetectModerationLabels 호출
    │       → Choice 분기: 부적절 판정 → RejectImage 상태 → SNS로 판매자 알림
    │
    ├── 3. Parallel (Step Functions가 4개 Lambda를 동시에 실행)
    │       ├── [Lambda: 썸네일 생성 (150x150)]
    │       ├── [Lambda: 중간 크기 (600x600)]
    │       ├── [Lambda: 대형 (1200x1200)]
    │       └── [Lambda: WebP 변환]
    │       → 4개 모두 완료될 때까지 대기 (하나라도 실패하면 전체 실패)
    │
    ├── 4. [Lambda: 워터마크 적용]
    │       → 대형 이미지에 브랜드 워터마크 오버레이
    │
    └── 5. [Lambda: 완료 처리]
            → DynamoDB 상태 업데이트 (COMPLETED)
            → CloudFront 캐시 무효화 (이전 이미지 캐시 제거)
            → 판매자에게 완료 알림 (SNS)

    ↓ (처리된 이미지)
[S3: 처리 버킷 (processed-images)] ← 원본과 분리하여 무한 루프 방지
    │
    ↓
[CloudFront] → 사용자에게 디바이스/브라우저에 최적화된 이미지 제공
```

---

## 3. Step Functions 상태 머신

```json
{
  "StartAt": "ExtractMetadata",
  "States": {
    "ExtractMetadata": {
      "Type": "Task",
      "Next": "ContentModeration"
    },
    "ContentModeration": {
      "Type": "Task",
      "Next": "CheckModeration"
    },
    "CheckModeration": {
      "Type": "Choice",
      "Choices": [
        {
          "Variable": "$.isAppropriate",
          "BooleanEquals": false,
          "Next": "RejectImage"
        }
      ],
      "Default": "ParallelResize"
    },
    "ParallelResize": {
      "Type": "Parallel",
      "Branches": [
        {"StartAt": "Thumbnail", "...": "150x150 리사이즈"},
        {"StartAt": "Medium", "...": "600x600 리사이즈"},
        {"StartAt": "Large", "...": "1200x1200 리사이즈"},
        {"StartAt": "WebPConvert", "...": "WebP 포맷 변환"}
      ],
      "Next": "ApplyWatermark"
    },
    "ApplyWatermark": {
      "Type": "Task",
      "Next": "Complete"
    },
    "Complete": {
      "Type": "Task",
      "End": true
    },
    "RejectImage": {
      "Type": "Task",
      "End": true
    }
  }
}
```

Parallel 상태의 동작: 4개 브랜치가 **동시에** 실행된다. Lambda는 각 브랜치에 대해 별도 인스턴스를 할당하므로, 4개의 리사이즈 작업이 병렬로 처리된다. 순차 처리 시 4 × 2초 = 8초가 걸리는 작업이, 병렬 처리 시 2초(가장 느린 작업 기준)에 완료된다.

---

## 4. Lambda 함수 설계

| 함수 | 메모리 | 타임아웃 | 레이어 | 메모리 선택 이유 |
|------|--------|---------|--------|----------------|
| 메타데이터 추출 | 256MB | 30초 | Pillow | EXIF 읽기만으로 CPU 부담 적음 |
| 콘텐츠 검수 | 256MB | 60초 | boto3 | Rekognition API 호출만 (네트워크 대기) |
| 리사이즈 (각) | 1024MB | 120초 | Pillow, Sharp | 이미지 디코딩/리사이즈는 CPU 집약적. 1024MB = ~0.58 vCPU |
| WebP 변환 | 1024MB | 120초 | Sharp | Sharp의 libvips 엔진이 CPU를 많이 사용 |
| 워터마크 | 512MB | 60초 | Pillow | 오버레이 합성은 리사이즈보다 가벼움 |
| 완료 처리 | 256MB | 30초 | boto3 | DynamoDB 업데이트, SNS 알림만 |

```
성능 최적화:

1. /tmp 캐시 활용
   → 워터마크 이미지(PNG)를 최초 실행 시 S3에서 /tmp에 다운로드
   → 웜 스타트 시 /tmp에 남아있으므로 S3 호출 없이 재사용
   → 실행 환경 재사용 메커니즘 덕분에 가능

2. 적절한 메모리 할당
   → Lambda Power Tuning으로 최적 메모리 탐색 결과:
     리사이즈 Lambda: 512MB에서 3초 → 1024MB에서 1.5초
     비용: 512MB × 3초 = 1,536MB-초 vs 1024MB × 1.5초 = 1,536MB-초 (동일)
     → 메모리를 올려도 비용이 같거나 더 싸지는 구간이 존재

3. 레이어 분리
   → Pillow/Sharp를 레이어로 배포하여 함수 코드를 경량으로 유지
   → 배포 시간 단축 + 콜드 스타트 영향 최소화
```

---

## 5. 에러 처리와 재시도

```
Step Functions 에러 처리:

각 Task에 Retry/Catch 설정:
{
  "Retry": [
    {
      "ErrorEquals": ["Lambda.ServiceException"],
      "IntervalSeconds": 2,      ← 첫 재시도까지 2초 대기
      "MaxAttempts": 3,           ← 최대 3회 재시도
      "BackoffRate": 2.0          ← 2초 → 4초 → 8초 (지수 백오프)
    }
  ],
  "Catch": [
    {
      "ErrorEquals": ["States.ALL"],  ← 모든 에러 캐치
      "Next": "HandleError"           ← 에러 처리 상태로 이동
    }
  ]
}

HandleError 상태 동작:
  → DynamoDB에 FAILED 상태 + 에러 메시지 기록 (원인 추적용)
  → SNS로 운영팀 알림 (슬랙 연동)
  → 원본 이미지는 S3에 보존 (재처리 가능)
  → 판매자에게 "처리 실패" 알림 (재업로드 안내)
```

---

## 6. 비용 분석

```
일 10,000장 기준 월간 비용 (월 300,000장):

Step Functions (Standard):
  상태 전환 7개(메타데이터→검수→체크→병렬4개→워터마크→완료) × 300,000장 = 2,100,000 전환
  $0.025/1,000 × 2,100 = $52.50
  (AWS Step Functions 요금 페이지 기준)

Lambda (6개 함수, 평균 500ms, 512MB):
  300,000 × 6 = 1,800,000 호출
  1,800,000 × 0.5초 × 0.5GB = 450,000 GB-초
  요청 비용: $0.20/1M × 1.8 = $0.36
  실행 비용: $0.0000166667 × 450,000 = $7.50
  Lambda 합계: ~$7.86
  (무료 티어 400,000 GB-초 적용 시 ~$1.20)

Rekognition (DetectModerationLabels):
  300,000 × $0.001 = $300.00
  (AWS Rekognition 요금 페이지 기준, 첫 100만 이미지/월 기준)

S3 (저장 + 요청):
  원본 50GB + 처리 후 200GB = $5.75
  PUT 요청: 300,000 × 5 = 1,500,000 × $0.005/1,000 = $7.50

CloudFront:
  500GB 전송 = $42.50

합계: ~$416/월

비용 분석:
  Rekognition이 전체의 72%를 차지.
  → 월 300,000장 이상이면 자체 ML 모델(SageMaker) 검토 가치 있음.
  → SageMaker 추론 엔드포인트: ml.m5.large 기준 ~$70/월

EC2 기반 대비:
  EC2 (c5.2xlarge × 2) + SQS + 스크립트 관리 = ~$500/월 + 운영 인력 비용
  → 서버리스가 비용과 운영 부담 모두 유리
```

---

> **교훈**: 이미지 처리는 Step Functions의 Parallel 상태를 활용한 서버리스의 대표적 활용 사례이다. 각 단계를 독립 Lambda로 분리하면 개별 스케일링, 에러 처리, 모니터링이 용이하다. Rekognition 통합으로 콘텐츠 검수까지 자동화할 수 있지만, 비용의 70% 이상을 차지하므로 규모가 커지면 자체 ML 모델 검토가 필요하다.

## 주의사항

```
1. Rekognition 비용($0.001/이미지)이 전체 비용의 72% 차지
   → 월 100만 장 이상이면 자체 ML 모델(SageMaker 또는 Bedrock) 검토
2. Lambda /tmp 용량은 기본 512MB, 대용량 이미지 처리 시 최대 10GB로 확장 설정
   → 10GB는 추가 비용: $0.0000000309/GB-초 (AWS Lambda 요금 페이지)
3. Step Functions Standard의 상태 전환 비용이 누적되면 큼
   → 이 파이프라인이 5분 이내 완료된다면 Express Workflow로 전환하여 비용 절감 검토
4. Sharp(Node.js) 레이어는 Lambda ARM64(Graviton2)에서도 동작
   → ARM64 사용 시 x86 대비 20% 비용 절감 (AWS Lambda 요금 페이지 기준)
5. CloudFront 캐시 무효화는 1,000건/월 무료, 초과 시 건당 $0.005
   → 이미지 URL에 버전 쿼리스트링(예: ?v=2)을 추가하면 무효화 없이 새 이미지 제공 가능
```

## 참고문헌 (References)

- [AWS Step Functions 개발자 안내서](https://docs.aws.amazon.com/step-functions/latest/dg/welcome.html)
- [Amazon Rekognition Content Moderation](https://docs.aws.amazon.com/rekognition/latest/dg/moderation.html)
- [AWS Lambda 이미지 리사이징 예제](https://docs.aws.amazon.com/lambda/latest/dg/with-s3-tutorial.html)
- [AWS SAM(Serverless Application Model)](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/what-is-sam.html)
- [Sharp - High Performance Image Processing](https://sharp.pixelplumbing.com/)
