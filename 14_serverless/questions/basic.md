# 서버리스 - 초급 문제

## 난이도: `초급`

---

### 문제 1
> 서버리스(Serverless)의 개념을 설명하고, FaaS와 BaaS의 차이를 서술하시오. FaaS와 BaaS를 구분하는 것이 왜 중요한지도 함께 설명하시오.

<details><summary>답안 보기</summary>

**등장 배경:**
서버리스 이전에는 EC2 같은 가상 머신을 직접 프로비저닝(서버를 할당하고 OS, 런타임, 의존성을 설치하는 작업)하고, OS 패치, 오토스케일링, 로드 밸런서를 직접 관리해야 했다. 트래픽이 없어도 서버 비용이 발생했고, 개발팀의 업무 시간 중 상당 부분이 인프라 관리에 소모되었다.

서버리스는 서버 인프라의 프로비저닝, 관리, 스케일링을 클라우드 제공자가 담당하고 개발자는 비즈니스 로직에만 집중하는 컴퓨팅 모델이다. 서버가 없는 것이 아니라 서버를 관리하지 않는 것이다.

**FaaS (Function as a Service):**
- 이벤트가 발생하면 개발자가 작성한 함수 코드를 실행하는 서비스
- 클라우드가 컨테이너를 할당 → 함수 실행 → 유휴 시 자원 회수
- 실행 시간(ms 단위) + 요청 수만큼 과금
- 예: AWS Lambda, Azure Functions, GCP Cloud Functions

**BaaS (Backend as a Service):**
- 인증, 데이터베이스, 스토리지 등 백엔드 기능을 완전 관리형 API로 제공
- 직접 코드를 작성하지 않고 설정/규칙으로 사용
- 예: Firebase, AWS Cognito, DynamoDB

**왜 이 구분이 중요한가:**
아키텍처 설계 시 "내가 코드를 작성하는 부분(FaaS)"과 "설정만 하면 되는 부분(BaaS)"을 명확히 나눌 수 있다. 인증이 필요하면 직접 Lambda로 구현하는 대신 Cognito(BaaS)를 사용하고, 커스텀 비즈니스 로직만 Lambda(FaaS)로 작성하는 것이 비용과 운영 효율 측면에서 유리하다.

서버리스 애플리케이션은 FaaS(Lambda)와 BaaS(DynamoDB, Cognito, S3)를 조합하여 구축한다.

</details>

---

### 문제 2
> Lambda 함수의 콜드 스타트(Cold Start)가 무엇인지 설명하고, 왜 발생하는지 내부 메커니즘을 포함하여 이를 줄이는 방법을 제시하시오.

<details><summary>답안 보기</summary>

**콜드 스타트란:**
Lambda 함수가 일정 시간(보통 5~15분) 호출되지 않아 실행 환경이 제거된 후, 다시 호출 시 환경을 새로 생성하면서 발생하는 초기 지연이다.

**왜 발생하는가 — 내부 메커니즘:**
Lambda는 요청이 없을 때 서버 자원을 할당하지 않는다(= 유휴 비용 0). 이것이 서버리스의 비용 구조적 장점이지만, 요청이 오면 실행 환경을 새로 만들어야 한다.

콜드 스타트 시 내부 단계:
1. **실행 환경 생성**: Firecracker microVM 할당 + 네트워크 설정 (100~500ms)
2. **런타임 초기화**: Python 인터프리터, JVM 등 시작 (50ms~수 초, 런타임에 따라 다름)
3. **핸들러 초기화**: import 문 실행, DB 연결 등 핸들러 외부 코드 실행 (가변)

**Java가 특히 느린 이유**: JVM 시작(Heap/Metaspace 메모리 할당) + 클래스 로딩(수백~수천 개 .class 파일을 디스크에서 메모리로 로드) + Spring 등 프레임워크 초기화(의존성 주입, 빈 스캔)로 2~5초가 소요될 수 있다.

**콜드 스타트를 줄이는 방법:**
1. **경량 런타임 사용**: Python, Node.js는 인터프리터 시작이 빠름(150~400ms). Go, Rust는 네이티브 바이너리로 50~100ms
2. **배포 패키지 최소화**: 필요한 라이브러리만 포함. 50MB 패키지는 5MB 대비 200~400ms 추가 소요
3. **메모리 증가**: Lambda는 메모리에 비례하여 CPU를 할당(1,769MB = 1 vCPU). 메모리를 올리면 초기화 속도 향상
4. **Provisioned Concurrency**: 미리 초기화된 인스턴스를 대기시켜 콜드 스타트를 완전 제거 (비용 발생)
5. **핸들러 외부 초기화**: DB 연결 등을 핸들러 밖에서 1회 수행. 실행 환경이 재사용될 때(웜 스타트) 이 코드는 다시 실행되지 않음
6. **VPC 최소화**: VPC 연결이 불필요하면 사용하지 않음 (ENI 생성 지연 방지)
7. **Lambda SnapStart(Java)**: JVM 상태 스냅샷으로 복원하여 200ms 이하로 단축

</details>

---

### 문제 3
> AWS API Gateway의 REST API와 HTTP API의 차이를 비교하고, 가격이 다른 근본적인 이유를 설명하시오.

<details><summary>답안 보기</summary>

**REST API:**
- 비용: $3.50/1M 요청 (HTTP API 대비 3.5배)
- 기능: 캐싱, WAF 연동, 사용량 계획(API Key+Quota), VTL 기반 요청/응답 변환 지원
- 인증: IAM, Cognito, Lambda Authorizer
- 적합: 캐싱이 필요한 공개 API, 제3자 API 관리

**HTTP API:**
- 비용: $1.00/1M 요청 (70% 저렴)
- 기능: Lambda 프록시 통합에 최적화, 더 낮은 지연 (~5ms vs ~10ms)
- 인증: IAM, Cognito, JWT
- 적합: Lambda 백엔드 API, 비용 최적화가 중요한 경우

**가격이 3.5배 다른 근본적인 이유:**
REST API의 내부 요청 처리 파이프라인이 7단계(매핑 템플릿 실행, 모델 검증, 캐시 조회, WAF 규칙 평가 등)인 반면, HTTP API는 3단계(라우팅, 인증, 통합)이다. REST API는 캐시 클러스터, WAF 평가 엔진, VTL 변환 엔진, 사용량 추적 인프라를 내부적으로 운영해야 하므로, 이 인프라 운영 비용이 가격에 반영된다.

대부분의 새 프로젝트에서는 HTTP API가 권장된다. 캐싱, WAF, 사용량 계획이 필요한 경우에만 REST API를 선택한다.

</details>

---

### 문제 4
> Lambda에서 이벤트를 트리거하는 3가지 호출 유형을 설명하고, 초보자가 어떤 기준으로 선택해야 하는지 서술하시오.

<details><summary>답안 보기</summary>

**1. 동기 호출 (Synchronous):**
- 호출자가 Lambda 실행 완료까지 대기하고 응답을 받는다
- 에러 시 호출자가 직접 재시도해야 한다
- 예: API Gateway, ALB, CloudFront (Lambda@Edge)

**2. 비동기 호출 (Asynchronous):**
- Lambda가 이벤트를 내부 큐에 넣고 즉시 202 Accepted 응답을 반환한다
- Lambda 서비스가 큐에서 이벤트를 꺼내 실행한다
- 실패 시 자동으로 최대 2회 재시도하며, 최종 실패 시 DLQ(Dead Letter Queue, 처리 실패 메시지를 별도 저장하는 큐)나 Destination으로 전달한다
- 예: S3 이벤트, SNS, EventBridge, CloudWatch Events

**3. 이벤트 소스 매핑 (Event Source Mapping):**
- Lambda 서비스가 소스(SQS, Kinesis 등)에서 레코드를 직접 폴링하여 배치 처리한다
- 스트림(Kinesis, DynamoDB Streams)과 큐(SQS)를 지원한다
- 배치 크기, 윈도우, 동시성 등을 설정할 수 있다

**초보자를 위한 선택 기준:**
| 질문 | 답변이 "예"이면 | 호출 유형 |
|------|---------------|----------|
| 사용자에게 즉시 응답해야 하는가? | 동기 | API Gateway, ALB |
| 처리 결과를 기다릴 필요 없는가? | 비동기 | S3, SNS, EventBridge |
| 큐나 스트림에서 레코드를 읽어 처리하는가? | 이벤트 소스 매핑 | SQS, Kinesis, DDB Streams |

각 호출 유형마다 재시도 동작과 실패 처리가 다르므로 정확히 이해하고 DLQ를 설정하는 것이 중요하다. 특히 Kinesis/DynamoDB Streams의 이벤트 소스 매핑은 기본값이 무한 재시도이므로, MaximumRetryAttempts를 반드시 설정해야 스트림이 멈추는 것을 방지할 수 있다.

</details>

---

### 문제 5
> Lambda 함수의 환경변수와 레이어(Layer)의 용도를 각각 설명하시오.

<details><summary>답안 보기</summary>

**환경변수:**
- Lambda 함수에 키-값 쌍의 설정을 주입하는 기능
- 데이터베이스 호스트, 테이블 이름, 로그 레벨, 스테이지 등을 코드 변경 없이 설정
- 왜 필요한가: 동일 코드를 dev/staging/prod 환경에서 다른 설정으로 실행하기 위함
- KMS로 암호화 가능하며, 민감 정보(비밀번호, API 키)는 Secrets Manager 연동을 권장
- 환경(dev/staging/prod)별로 다른 설정을 동일 코드로 운영 가능

**레이어(Layer):**
- 라이브러리, 런타임, 공통 모듈을 별도 ZIP으로 분리하여 공유하는 기능
- 왜 필요한가: 배포 패키지에 라이브러리를 매번 포함하면 패키지가 커져 콜드 스타트가 느려지고, 여러 함수에 중복됨
- 최대 5개 레이어를 하나의 함수에 연결 가능 (전체 250MB 제한)
- 여러 함수가 동일 레이어를 공유하여 배포 패키지 크기를 줄임
- 라이브러리 업데이트 시 레이어만 갱신하면 모든 함수에 적용
- 레이어의 내용은 /opt/ 디렉토리에 마운트됨 (예: /opt/python/에 Python 패키지)
- 예: Pandas/NumPy 레이어, ffmpeg 바이너리 레이어, 공통 유틸리티 모듈

</details>

---

### 문제 6
> 서버리스 아키텍처의 장단점을 각 3가지씩 설명하시오.

<details><summary>답안 보기</summary>

**장점:**
1. **운영 부담 제거**: 서버 프로비저닝, OS 패치, 스케일링을 클라우드가 관리하므로 개발에 집중할 수 있다. Netflix의 2014년 조사에서 개발팀이 전체 업무의 약 40%를 인프라 관리에 사용했던 것과 대조적이다.
2. **자동 스케일링**: 요청 수에 따라 즉시 확장되고, 트래픽이 없으면 0으로 축소된다. EC2 오토스케일링은 새 인스턴스 부팅에 2~5분이 걸리지만, Lambda는 요청 즉시 새 인스턴스를 할당한다.
3. **비용 효율**: 실행된 시간과 요청 수만큼만 과금되며, 유휴 상태에서는 비용이 0이다. 소규모 SaaS 기준 EC2 대비 약 79% 비용 절감 사례가 있다.

**단점:**
1. **콜드 스타트**: 일정 시간 미호출 후 실행 환경을 새로 생성하면서 초기 응답이 지연된다. Java 런타임의 경우 P99 지연이 2~5초에 달해, 지연에 민감한 API에서는 Provisioned Concurrency가 필요하다(추가 비용 발생).
2. **벤더 종속**: Lambda + DynamoDB + API Gateway의 조합은 AWS 고유 서비스와 깊이 결합되어, 다른 클라우드로 이전 시 대부분의 코드와 설정을 재작성해야 한다.
3. **디버깅 복잡**: 분산된 여러 함수의 로그가 각각 CloudWatch Log Group에 분리되어 있고, 로컬 테스트 환경(SAM CLI, serverless-offline)을 구축해야 하며, 에러 재현이 기존 서버 기반보다 어렵다. X-Ray 분산 추적이 필수이다.

</details>

---

### 문제 7
> Amazon EventBridge의 역할과 주요 기능을 설명하고, SNS 대비 장점을 서술하시오.

<details><summary>답안 보기</summary>

**등장 배경:**
SNS(Simple Notification Service)는 토픽(Topic)을 구독하면 모든 메시지를 받는다. "EC2 인스턴스 상태 변경 중에서 stopped 이벤트만 받고 싶다"와 같은 세밀한 필터링이 어려웠다. SNS 필터 정책은 메시지 속성(attribute) 기반으로만 제한적인 필터링을 지원했다.

EventBridge는 이벤트 기반 아키텍처를 위한 **서버리스 이벤트 버스** 서비스이다. 이벤트의 내용(body)까지 패턴 매칭하여 세밀한 라우팅이 가능하다.

**주요 기능:**
- **콘텐츠 기반 이벤트 라우팅**: 이벤트 패턴(소스, 타입, 본문 내 필드 값)을 기반으로 타깃(Lambda, SQS, Step Functions 등)에 라우팅
- **AWS 서비스 통합**: 90개 이상 AWS 서비스의 이벤트를 자동 수신 (EC2 상태 변경, S3 업로드, RDS 스냅샷 완료 등)
- **SaaS 통합**: Zendesk, Datadog 등 서드파티 서비스 이벤트 수신
- **스케줄러**: cron/rate 기반으로 Lambda를 주기적 호출 (CloudWatch Events의 후속 서비스)
- **스키마 레지스트리**: 이벤트 구조를 자동 발견하고 코드 바인딩 생성

**SNS 대비 장점:**
| 기준 | EventBridge | SNS |
|------|-------------|-----|
| 필터링 | 이벤트 본문(body) 내용까지 세밀한 패턴 매칭 | 메시지 속성(attribute) 기반 제한적 필터 |
| SaaS 통합 | 지원 (Zendesk, Datadog 등) | 미지원 |
| 스키마 관리 | 스키마 레지스트리로 자동 문서화 | 없음 |

EventBridge는 마이크로서비스 간 느슨한 결합을 구현하는 핵심 서비스이며, 단순 팬아웃(하나의 메시지를 다수에게 전달)이 목적이면 SNS, 콘텐츠 기반 라우팅이 필요하면 EventBridge를 선택한다.

</details>

---

## 참고문헌 (References)

- [AWS Lambda 개발자 안내서](https://docs.aws.amazon.com/lambda/latest/dg/welcome.html)
- [AWS API Gateway 개발자 안내서](https://docs.aws.amazon.com/apigateway/latest/developerguide/welcome.html)
- [Amazon EventBridge 사용 설명서](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-what-is.html)
- [AWS Serverless Overview](https://aws.amazon.com/serverless/)
- [Serverless Framework 공식 문서](https://www.serverless.com/framework/docs)
