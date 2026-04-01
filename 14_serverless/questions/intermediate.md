# 서버리스 - 중급 문제

## 난이도: `중급`

---

### 문제 1
> Step Functions를 사용하여 주문 처리 워크플로우를 설계하시오. 재고 확인, 결제, 배송 단계를 포함하고 Saga 패턴으로 실패 보상을 처리하는 방안을 서술하시오. Saga 패턴이 필요한 근본적인 이유도 함께 설명하시오.

<details><summary>답안 보기</summary>

**Saga 패턴이 필요한 근본적인 이유:**
모놀리식 시스템에서는 하나의 데이터베이스에 BEGIN TRANSACTION / COMMIT / ROLLBACK으로 원자적 트랜잭션을 구현할 수 있었다. 하지만 서버리스 마이크로서비스에서는 재고(DynamoDB), 결제(외부 PG사 API), 배송(배송 서비스 DB)이 각각 다른 데이터 저장소를 사용한다.

이들 사이에 분산 트랜잭션을 거는 2PC(Two-Phase Commit, 모든 참여자가 준비 완료를 확인한 후 커밋하는 프로토콜)는 서버리스 환경에서 사용할 수 없다. Lambda는 상태를 유지하지 않고, 장시간 락을 잡을 수 없기 때문이다. Saga 패턴은 "각 단계를 순차 실행하되, 실패 시 이전 단계를 되돌리는 보상 트랜잭션을 실행"하는 방식으로 이 문제를 해결한다.

**주문 처리 워크플로우 설계:**

1. **재고 확인** (Task): DynamoDB에서 상품 재고 조회
2. **조건 분기** (Choice): 재고 있음 → 결제, 재고 없음 → 품절 알림
3. **결제 처리** (Task): PG사 API 호출 → 결제 승인
4. **배송 생성** (Task): 배송 서비스에 배송 요청
5. **완료 알림** (Parallel): 이메일 + 푸시 알림 동시 발송

**Saga 패턴 (보상 트랜잭션):**

각 단계 실패 시 이전 단계를 되돌리는 보상 로직을 역순으로 실행한다.

- 결제 실패 → 재고 복원 Lambda 호출
- 배송 실패 → 결제 환불 Lambda → 재고 복원 Lambda
- 알림 실패 → 재시도만 (보상 불필요, 비핵심 기능)

**Step Functions 구현:**
- 각 Task에 Catch 블록으로 에러 시 보상 상태로 분기
- Retry로 일시적 오류(네트워크 타임아웃 등) 자동 재시도 (MaxAttempts: 3, BackoffRate: 2.0 → 1초→2초→4초)
- 보상 트랜잭션도 실패할 수 있음 → DLQ에 기록하고 수동 처리 큐로 전달. 운영 대시보드에서 수동 보상 실행 가능

**Standard vs Express 선택:**
주문 처리는 외부 PG사 API 호출로 수 초~수 분 소요될 수 있고, Exactly-once(정확히 1회) 실행 보장이 필요하므로 Standard Workflow를 사용한다. Express는 5분 제한 + At-least-once(중복 가능) 실행이므로 결제 처리에 부적합하다.

</details>

---

### 문제 2
> Lambda 함수를 VPC에 연결해야 하는 경우와 연결 시 고려해야 할 사항을 설명하시오.

<details><summary>답안 보기</summary>

**VPC란:** Virtual Private Cloud, AWS 내에서 논리적으로 격리된 네트워크 영역. 프라이빗 서브넷은 인터넷에서 직접 접근할 수 없는 네트워크 영역이다.

**VPC 연결이 필요한 경우:**
- RDS, ElastiCache 등 프라이빗 서브넷의 리소스에 접근해야 할 때
- 온프레미스 시스템과 VPN/Direct Connect를 통해 통신해야 할 때
- 보안 정책상 프라이빗 네트워크 내에서만 통신해야 할 때

**VPC 연결이 불필요한 경우:**
- DynamoDB, S3, SQS 등 퍼블릭 엔드포인트를 가진 서비스만 사용할 때
- 외부 API만 호출할 때

**고려사항:**

1. **인터넷 접근 차단**: VPC 연결 시 Lambda의 기본 인터넷 접근이 차단됨. 외부 API 호출이 필요하면 NAT Gateway(Network Address Translation, 프라이빗 서브넷에서 인터넷으로 나가는 트래픽을 중계하는 서비스)가 필요하며 추가 비용 $32+/월 발생

2. **AWS 서비스 접근**: S3, DynamoDB는 VPC Endpoint(Gateway 타입, 무료)를 사용하면 NAT 없이 접근 가능. SQS, Secrets Manager 등은 Interface 타입 VPC Endpoint 필요($7.2/월/AZ)

3. **서브넷/AZ**: 최소 2개 이상의 AZ에 서브넷을 지정하여 가용성 확보. 각 서브넷에 충분한 IP가 있어야 함

4. **보안 그룹**: Lambda에 보안 그룹을 지정하여 아웃바운드 트래픽 제어. RDS 보안 그룹에서 Lambda 보안 그룹의 인바운드를 허용해야 함

5. **Hyperplane ENI**: Lambda는 2019년부터 Hyperplane 기반 ENI(Elastic Network Interface, 가상 네트워크 인터페이스)를 사용. 여러 실행 환경이 ENI를 공유하여 과거(실행 환경마다 ENI 개별 생성, 10~30초 지연) 대비 크게 개선. 현재 추가 지연은 수십 ms 수준

6. **비용 트레이드오프**: VPC 연결 자체는 무료이지만, NAT Gateway($32+/월) 및 VPC Endpoint 비용이 추가됨. VPC 연결이 불필요한 함수는 연결하지 않는 것이 비용 효율적

</details>

---

### 문제 3
> S3 이벤트를 트리거로 Lambda를 호출할 때 발생할 수 있는 문제점과 해결 방안을 설명하시오.

<details><summary>답안 보기</summary>

**1. 무한 루프 문제:**
- Lambda가 같은 S3 버킷에 결과를 쓰면 새 PUT 이벤트가 발생하여 Lambda가 다시 호출된다. 이것이 무한 반복되면 수천~수만 건의 Lambda 호출이 발생하여 비용이 폭증한다.
- 해결: 입력 버킷(raw/)과 출력 버킷(processed/)을 분리하거나, 접두사/접미사 필터를 사용하여 트리거 범위를 한정 (예: prefix=uploads/ 에서만 트리거)

**2. 동시성 폭증:**
- 대량 파일이 동시에 업로드되면 Lambda 동시 실행이 급증하여 리전 동시성 한도(기본 1,000)에 도달, 스로틀링 발생
- 해결: S3 → SQS → Lambda 구조로 변경하여 SQS가 버퍼 역할. Lambda가 큐 깊이에 비례하여 점진적으로 스케일. Lambda 예약 동시성 설정으로 한도 제어

**3. 이벤트 순서 미보장:**
- S3 이벤트는 비동기 호출이므로 파일 A를 먼저 업로드해도 파일 B의 Lambda가 먼저 실행될 수 있다
- 해결: 순서가 중요한 경우 DynamoDB에 상태를 기록하고 멱등성(idempotency, 같은 요청을 여러 번 처리해도 결과가 동일한 성질)을 보장하는 로직 구현

**4. 이벤트 누락:**
- S3 이벤트는 "최소 1회 전달(at-least-once)"이 보장되지만, 드물게 지연될 수 있다
- 해결: S3 Inventory(버킷의 모든 객체 목록을 주기적으로 생성하는 기능)로 처리 누락 파일을 확인하는 보완 배치 실행

**5. 대용량 파일 처리:**
- Lambda 메모리(최대 10GB)/시간(최대 15분) 제한으로 대용량 파일을 한 번에 처리하기 어렵다
- 해결: S3 Select로 필요한 부분만 읽거나, 스트리밍 방식으로 처리. 매우 큰 파일은 Step Functions + Map 상태로 분할 병렬 처리

</details>

---

### 문제 4
> 오케스트레이션(Orchestration)과 코레오그래피(Choreography) 패턴의 차이를 엔지니어링 관점에서 설명하고, 각각이 적합한 상황을 제시하시오.

<details><summary>답안 보기</summary>

**오케스트레이션과 코레오그래피의 근본적 차이는 "제어의 위치"이다:**

**오케스트레이션 (Step Functions):**
- 중앙 조율자(Step Functions)가 전체 워크플로우의 순서와 흐름을 제어
- 데이터 흐름: 각 단계의 출력이 다음 단계의 입력이 된다 (재고확인 → {available: true} → 결제처리)
- 상태 추적: Step Functions이 각 단계의 성공/실패/재시도를 중앙에서 관리. 실행 이력 90일 보관
- 에러 처리: Catch/Retry 블록으로 명확한 보상 트랜잭션 구현
- 단점: 새 단계 추가 시 상태 머신 정의를 수정/재배포해야 함. Step Functions 비용($0.025/1K 상태 전환)이 누적

**코레오그래피 (EventBridge):**
- 중앙 조율자 없이 서비스들이 이벤트를 발행/구독하며 자율적으로 반응
- 데이터 흐름: 각 서비스가 이벤트를 발행하고, 관심 있는 서비스가 구독하여 반응. 서비스 간 직접 호출 없음
- 확장성: 새 서비스(예: 포인트 적립)를 추가할 때 기존 서비스 코드 변경 없이 EventBridge 규칙만 추가
- 단점: 전체 흐름이 코드/규칙에 분산되어 한눈에 파악 어려움. 이벤트 순서 보장 없음. X-Ray 기반 분산 추적 필요

**오케스트레이션이 적합한 경우:**
- 순서가 중요한 비즈니스 프로세스 (주문 → 결제 → 배송)
- 복잡한 조건 분기와 에러 보상(Saga 패턴)이 필요한 경우
- 워크플로우 상태를 실시간으로 추적하고 디버깅해야 하는 경우

**코레오그래피가 적합한 경우:**
- 독립적인 서비스들의 느슨한 연동 (주문 완료 → 포인트 적립, 이메일 발송, 분석 기록)
- 새 소비자를 기존 흐름 변경 없이 추가해야 하는 경우
- 각 서비스가 독립적으로 배포/스케일링되어야 하는 경우

**실무 조합:**
핵심 비즈니스 플로우(재고→결제→배송)는 Step Functions으로 오케스트레이션하고, 주문 완료 후 부가 기능(알림, 포인트, 분석)은 EventBridge로 코레오그래피하는 혼합 패턴이 일반적이다.

</details>

---

### 문제 5
> Lambda@Edge와 CloudFront Functions의 차이를 비교하고, 각각의 적합한 활용 사례를 제시하시오.

<details><summary>답안 보기</summary>

**두 서비스가 별도로 존재하는 이유:**
Lambda@Edge가 먼저 출시되었지만(2017년), URL 재작성이나 헤더 추가 같은 단순 작업에는 Lambda@Edge의 비용($0.60/1M)과 오버헤드가 과도했다. CloudFront Functions는 이런 경량 작업을 위해 2021년에 출시되었다.

**CloudFront Functions:**
- 실행 위치: CloudFront PoP (450+개 엣지 로케이션, 사용자에게 가장 가까운 곳)
- 런타임: JavaScript만 지원
- 제한: 최대 1ms 실행 (매우 엄격), 2MB 메모리, 네트워크 접근 불가
- 비용: $0.10/1M 요청 (매우 저렴)
- 트리거: Viewer Request/Response만 (오리진 접근 전/후)

**Lambda@Edge:**
- 실행 위치: 리전 엣지 캐시 (13개 리전, PoP보다는 적지만 리전보다는 가까움)
- 런타임: Node.js, Python 지원
- 제한: 최대 30초 실행 (Origin 트리거), 10GB 메모리, 네트워크 접근 가능
- 비용: $0.60/1M 요청 (CloudFront Functions의 6배)
- 트리거: Viewer/Origin Request/Response 모두 가능

**CloudFront Functions 활용:**
- URL 재작성/정규화 (예: /about → /about/index.html)
- HTTP → HTTPS 리다이렉션
- 캐시 키 조작 (헤더/쿠키 기반으로 캐시 분리)
- 간단한 인증 (API Key 문자열 비교)
- 보안 헤더 추가 (CSP, HSTS)

**Lambda@Edge 활용:**
- 이미지 리사이징/포맷 변환 (Origin Response에서 실행, 결과를 캐시)
- JWT 토큰 검증 (외부 키 서비스 조회 필요 → 네트워크 접근)
- A/B 테스트 (사용자 세그먼트 기반으로 다른 오리진으로 라우팅)
- Bot 탐지 (복잡한 로직 + 외부 IP 데이터베이스 조회)
- 동적 Origin 선택 (사용자 위치/디바이스 기반)

**선택 원칙:** 가능하면 CloudFront Functions를 먼저 고려하고, 네트워크 접근이나 복잡한 연산이 필요할 때만 Lambda@Edge를 사용한다.

</details>

---

### 문제 6
> DynamoDB Streams를 Lambda 트리거로 사용할 때의 아키텍처와 활용 사례를 설명하시오.

<details><summary>답안 보기</summary>

**DynamoDB Streams란:**
DynamoDB 테이블의 항목이 생성(INSERT)/수정(MODIFY)/삭제(REMOVE)되면 변경 레코드를 스트림에 기록하는 기능이다. 이를 Change Data Capture(CDC, 데이터 변경을 캡처하여 다른 시스템에 전파하는 패턴)라고 한다.

**아키텍처:**
Lambda는 이벤트 소스 매핑으로 스트림을 폴링하여 변경 사항을 배치 처리한다. 샤드(스트림을 분할한 단위)당 1개의 Lambda 인스턴스가 순서를 보장하며 처리한다.

**StreamViewType 선택 (어떤 데이터를 스트림에 기록할지):**
- KEYS_ONLY: 키만 전달 (다른 테이블 조회 시, 데이터 전송량 최소)
- NEW_IMAGE: 변경 후 데이터만
- OLD_IMAGE: 변경 전 데이터만
- NEW_AND_OLD_IMAGES: 변경 전후 모두 (CDC에 최적 — 무엇이 어떻게 바뀌었는지 비교 가능)

**활용 사례:**
1. **데이터 동기화**: 메인 테이블 변경 → OpenSearch에 실시간 인덱싱 (검색 기능)
2. **비정규화 데이터 유지**: 주문 테이블 변경 → 사용자 테이블의 주문 수 필드 업데이트
3. **감사 로그**: 모든 데이터 변경을 S3에 변경 이력으로 저장 (규제 준수)
4. **실시간 알림**: 주문 상태 변경(PROCESSING → SHIPPED) → 고객에게 푸시 알림/이메일
5. **크로스 리전 복제**: 다른 리전의 DynamoDB 테이블에 데이터 복제 (재해 복구)

**주의사항:**
- 스트림 레코드는 **24시간 보관** 후 삭제된다. Lambda 처리가 24시간 이상 중단되면 데이터 유실
- 샤드당 1개 Lambda가 순서대로 처리하므로, 처리 지연 시 IteratorAge 메트릭이 증가한다
- 처리 실패 시 기본적으로 **무한 재시도**하므로 MaximumRetryAttempts와 On-Failure Destination 설정이 **필수**이다. 설정하지 않으면 하나의 실패 레코드가 전체 스트림을 영구히 차단할 수 있다

</details>

---

## 참고문헌 (References)

- [AWS Step Functions 개발자 안내서](https://docs.aws.amazon.com/step-functions/latest/dg/welcome.html)
- [AWS Lambda VPC 연결](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc.html)
- [AWS Lambda@Edge 개발자 안내서](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/lambda-at-the-edge.html)
- [DynamoDB Streams와 Lambda](https://docs.aws.amazon.com/lambda/latest/dg/with-ddb.html)
- [AWS Well-Architected - Serverless Application Lens](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/welcome.html)
