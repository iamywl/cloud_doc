# AWS Lambda 아키텍처

## 등장 배경

Lambda가 등장하기 전(2014년 이전), 서버에서 코드를 실행하려면 반드시 EC2 인스턴스나 컨테이너를 프로비저닝(서버를 할당하고 OS, 런타임, 의존성을 설치하는 작업)해야 했다. 간단한 "S3에 파일이 올라오면 썸네일을 생성"하는 작업에도 EC2 인스턴스를 24시간 실행하고, 큐를 설정하고, 오토스케일링을 구성해야 했다.

이 문제의 본질은 **코드 실행 단위와 인프라 관리 단위의 불일치**였다. 개발자는 함수 하나를 실행하고 싶은데, 관리해야 하는 것은 OS 전체였다. AWS는 이 불일치를 해결하기 위해 "함수 코드만 업로드하면 나머지는 전부 관리해주는" 서비스를 만들었고, 그것이 2014년 re:Invent에서 발표된 Lambda이다.

Lambda의 핵심 아이디어: **이벤트가 발생할 때만 컨테이너를 할당하고, 함수를 실행하고, 끝나면 자원을 회수한다.**

---

## 1. Lambda 실행 모델 — 내부에서 무슨 일이 일어나는가

Lambda는 Firecracker라는 경량 microVM(마이크로 가상 머신) 위에서 실행된다. Firecracker는 AWS가 오픈소스로 개발한 VMM(Virtual Machine Monitor)으로, 기존 VM 대비 부팅 시간이 125ms 이하이고 메모리 오버헤드가 5MB 미만이다(Firecracker 공식 문서 기준).

```
Lambda 실행 환경의 구조:

[이벤트 소스 (API GW, S3, SQS 등)]
        │
        ↓
[Lambda Service] ← 요청을 수신하고 실행 환경을 관리하는 제어 플레인
        │
        ↓
┌──────────────────────────┐
│   실행 환경 (Firecracker  │
│   microVM 기반 샌드박스)    │
│  ┌─────────────────────┐ │
│  │   런타임 (Python 등)  │ │
│  │  ┌────────────────┐ │ │
│  │  │  핸들러 함수     │ │ │
│  │  │  (개발자 코드)   │ │ │
│  │  └────────────────┘ │ │
│  │  레이어 1 (라이브러리) │ │
│  │  레이어 2 (공통 모듈)  │ │
│  └─────────────────────┘ │
│  /tmp (최대 10GB)         │ ← 함수 실행 중 임시 파일 저장 공간
└──────────────────────────┘
```

실행 환경은 하나의 요청만 처리하며, 다른 실행 환경과 완전히 격리된다. 이 격리가 보안과 안정성을 보장하지만, 동시에 요청 수만큼 실행 환경이 필요하므로 동시성 관리가 중요해진다.

---

## 2. 핸들러 함수 구조 — 왜 핸들러 외부에서 초기화하는가

```python
# Python Lambda 핸들러 예시

import json
import boto3

# ==========================================
# 핸들러 외부 영역 (INIT 코드)
# - 콜드 스타트 시 1회만 실행된다
# - 웜 스타트 시에는 이전 실행의 값이 그대로 남아있다
# ==========================================
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('Users')

def lambda_handler(event, context):
    """
    event   : 이벤트 데이터 (JSON). 트리거 소스에 따라 구조가 다름
    context : 런타임 정보 객체. 함수명, 메모리 한도, 남은 실행 시간 등을 포함
    """
    user_id = event['pathParameters']['id']

    response = table.get_item(Key={'userId': user_id})

    return {
        'statusCode': 200,
        'headers': {'Content-Type': 'application/json'},
        'body': json.dumps(response.get('Item', {}))
    }
```

### 왜 핸들러 외부 초기화가 작동하는가 — 실행 환경 재사용 메커니즘

Lambda는 함수 실행이 끝난 뒤에도 실행 환경을 즉시 제거하지 않고 일정 시간(보통 5~15분, AWS가 동적으로 관리) 유지한다. 같은 함수에 새 요청이 오면 이 환경을 **재사용**한다. 이것이 "웜 스타트"이다.

재사용될 때, 핸들러 외부 영역(INIT 코드)은 다시 실행되지 않는다. 따라서 DB 연결, SDK 클라이언트 생성 같은 비용이 큰 초기화 작업을 핸들러 외부에 두면:

- **콜드 스타트 시**: INIT 코드 1회 실행 → 핸들러 실행
- **웜 스타트 시**: 핸들러만 실행 (INIT 코드의 결과가 메모리에 남아있음)

이 패턴으로 DynamoDB 연결을 핸들러 외부에 두면, 웜 스타트 시 연결 생성 비용(약 50~100ms)을 절약할 수 있다.

```
핸들러 설계 모범 사례:

1. DB 연결, SDK 클라이언트는 핸들러 외부에서 초기화 (재사용)
2. 핸들러 내부는 순수 비즈니스 로직만 작성
3. 환경변수로 설정값 주입 (하드코딩 금지)
4. 에러 핸들링과 재시도 로직 구현
5. 실행 시간 최소화 (비용 = 실행 시간 × 메모리)
```

---

## 3. Lambda 레이어 (Layers) — 왜 필요한가

Lambda 배포 패키지에 라이브러리를 매번 포함하면 두 가지 문제가 생긴다.
1. **패키지 크기 증가 → 콜드 스타트 지연**: 50MB 패키지는 5MB 대비 200~400ms 추가 소요
2. **중복**: 10개 함수가 같은 Pandas 라이브러리를 사용하면, 10개 패키지에 각각 포함됨

레이어는 이 문제를 해결한다. 공통 라이브러리를 별도 ZIP으로 분리하여 여러 함수가 공유한다.

```
레이어 구조:

[Lambda 함수 코드] ← 비즈니스 로직만 포함 (경량)
  │
  ├── /opt/python/         ← Python 레이어 (라이브러리가 이 경로에 마운트됨)
  ├── /opt/nodejs/         ← Node.js 레이어
  └── /opt/bin/            ← 바이너리 레이어 (ffmpeg 등)

제한사항:
  → 최대 5개 레이어 연결 가능
  → 전체 크기 250MB 제한 (레이어 + 함수 코드 합산)

활용 예시:
  레이어 1: boto3 최신 버전 + requests     (10개 함수가 공유)
  레이어 2: Pandas + NumPy               (데이터 처리 함수 3개가 공유)
  레이어 3: 공통 유틸리티 모듈 (로깅, 에러 처리)  (모든 함수가 공유)
```

레이어를 사용하면 함수 코드 배포 시 비즈니스 로직만 업로드하면 되므로 배포 속도가 빨라지고, 라이브러리 업데이트 시 레이어만 갱신하면 모든 함수에 적용된다.

---

## 4. 환경변수와 구성

| 설정 | 설명 | 기본값/범위 |
|------|------|-----------|
| 메모리 | CPU 비례 할당 (1,769MB = 1 vCPU) | 128MB ~ 10,240MB |
| 타임아웃 | 최대 실행 시간 | 3초 (최대 900초 = 15분) |
| 환경변수 | 키-값 설정 | KMS 암호화 지원 |
| 임시 스토리지 | /tmp 크기 | 512MB (최대 10GB) |
| 예약 동시성 | 함수별 동시성 보장 | 0 ~ 리전 한도 |

```
환경변수 활용 — 왜 필요한가:
  동일 코드를 dev/staging/prod 환경에서 다른 설정으로 실행하기 위함.
  코드를 변경하지 않고 환경변수만 바꾸면 된다.

  DB_HOST     = prod-db.cluster-xxx.rds.amazonaws.com
  DB_NAME     = production
  TABLE_NAME  = Users
  LOG_LEVEL   = INFO
  STAGE       = prod

민감 정보 관리 (보안 등급 순):
  1. AWS Secrets Manager (권장) → 자동 로테이션 지원, $0.40/시크릿/월
  2. SSM Parameter Store SecureString → 무료, 수동 로테이션
  3. 환경변수 + KMS 암호화 → 설정이 간단하지만 로테이션 불가
  주의: 환경변수에 평문 비밀번호 저장은 CloudTrail 로그에 노출 위험
```

---

## 5. VPC 연결 — 왜 필요하고, 어떤 비용이 따르는가

Lambda는 기본적으로 AWS의 관리형 네트워크에서 실행되며 퍼블릭 인터넷에 접근할 수 있다. 하지만 RDS, ElastiCache 같은 리소스가 프라이빗 서브넷(인터넷에서 직접 접근할 수 없는 네트워크 영역)에 있을 때는 Lambda를 해당 VPC에 연결해야 한다.

```
Lambda + VPC 아키텍처:

[인터넷]
    │
[API Gateway]
    │
[Lambda] ──── (VPC 연결) ──── [Private Subnet]
    │                              │
    │                         ┌────┴────┐
    │                         │ RDS     │
    │                         │ElastiCache│
    │                         └─────────┘
    │
    └── 인터넷 접근 필요 시 → NAT Gateway 필요 ($32+/월)

VPC 연결의 내부 동작:
  Lambda는 Hyperplane ENI(Elastic Network Interface)를 사용한다.
  Hyperplane은 AWS가 개발한 네트워크 가상화 시스템으로,
  여러 Lambda 실행 환경이 ENI를 공유하여 자원 효율성을 높인다.
  2019년 이전에는 실행 환경마다 ENI를 개별 생성하여 10~30초의 지연이 있었지만,
  Hyperplane 도입 후 추가 지연이 수십 ms 수준으로 감소했다.

VPC 연결 시 고려사항:
  → 최소 2개 서브넷(AZ) 지정 권장 (한 AZ 장애 시 다른 AZ에서 실행)
  → 프라이빗 서브넷 + NAT Gateway로 인터넷 접근
  → VPC Endpoint로 S3/DynamoDB 접근 (NAT 비용 절감)
  → 보안 그룹으로 아웃바운드 트래픽 제어
  → VPC 연결이 불필요한 함수는 연결하지 않는 것이 비용/성능상 유리
```

---

## 6. Provisioned Concurrency — 왜 이 기능이 만들어졌는가

### 문제: 지연 시간에 민감한 워크로드에서 콜드 스타트는 허용 불가

API Gateway 뒤의 Lambda가 결제 처리 API를 담당한다고 하자. P99 지연 SLA(99번째 백분위수, 즉 100건 중 가장 느린 1건의 응답 시간 기준)가 500ms라면, Java 런타임의 콜드 스타트(2~5초)는 SLA를 크게 초과한다.

Provisioned Concurrency(PC)는 이 문제를 해결하기 위해 2019년 re:Invent에서 발표되었다. 지정된 수의 실행 환경을 **미리 초기화**해두어 콜드 스타트를 완전히 제거한다.

```
일반 Lambda:
  [요청] → [콜드 스타트: 200ms~수초] → [실행]

Provisioned Concurrency (PC):
  [사전 초기화된 인스턴스 N개가 항상 대기]
  [요청] → [즉시 실행: <10ms 지연]

PC의 내부 동작:
  1. PC를 N개로 설정하면 Lambda 서비스가 N개의 실행 환경을 생성
  2. INIT 코드(핸들러 외부)까지 모두 실행 완료한 상태로 대기
  3. 요청이 오면 INIT 단계를 건너뛰고 즉시 핸들러 실행
  4. N개를 초과하는 요청은 일반 동시성으로 처리됨 (콜드 스타트 가능)

PC 설정:
  → 특정 함수 버전/별칭에만 설정 가능 ($LATEST에는 불가)
  → Application Auto Scaling과 연동하여 시간대별 동시성 조정 가능

PC 비용 구조 (왜 신중하게 사용해야 하는가):
  PC는 요청이 없어도 프로비저닝된 시간만큼 과금된다.
  예: PC 10개 × 256MB × 24시간 × 30일 ≈ $30/월
  이는 Lambda의 핵심 장점인 "유휴 비용 0"을 포기하는 것이므로,
  정말 지연 SLA가 엄격한 경우에만 적용해야 한다.

PC 적합 시나리오:
  ✅ API 응답 지연 SLA가 엄격한 경우 (결제, 실시간 검색)
  ✅ Java/.NET 등 콜드 스타트가 긴 런타임을 사용해야 하는 경우
  ✅ 예측 가능한 트래픽 패턴 (출퇴근 시간 피크 등)

Auto Scaling 연동 권장:
  → 오전 9시~오후 6시: PC 50개 (업무 시간 피크)
  → 야간/주말: PC 5개 (최소 대기)
  → 이렇게 하면 24시간 고정 대비 비용을 60~70% 절감 가능
```

---

## 7. Lambda 모니터링

Lambda는 서버가 없으므로 기존의 서버 모니터링(CPU 사용률, 디스크 I/O)이 아닌, 함수 실행 관점의 메트릭을 추적해야 한다.

```
CloudWatch 핵심 메트릭:

Invocations      : 호출 횟수. 급감은 트리거 장애, 급증은 무한 루프 의심
Duration         : 실행 시간. P50(중간값)과 P99(최악 1%)를 비교하여
                   콜드 스타트 영향을 파악
Errors           : 함수 코드 에러 횟수. 에러율(Errors/Invocations)로 추적
Throttles        : 동시성 한도 초과로 거부된 요청 수. 0이 아니면 즉시 조치
ConcurrentExecutions : 현재 동시 실행 수. 한도 대비 비율로 스케일링 여유 판단
IteratorAge      : 스트림(Kinesis/DDB Streams) 처리 지연 시간.
                   이 값이 증가하면 처리 속도가 유입 속도를 따라가지 못하는 것

모니터링 구성:
  → CloudWatch Alarms: 에러율 5% 초과, Throttles > 0, Duration P99 임계값
  → X-Ray: 분산 추적. API GW → Lambda → DynamoDB 전체 경로에서 병목 구간 식별.
          콜드 스타트 vs 웜 스타트를 서브세그먼트로 구분 가능
  → CloudWatch Logs Insights: 구조화된 로그(JSON) 기반 쿼리 분석
  → Lambda Insights: CPU, 메모리 실사용량 등 상세 성능 메트릭 (추가 비용 발생)
```

---

> **핵심 정리**: Lambda는 단순한 함수 실행 서비스가 아니라, Firecracker microVM 기반의 격리된 실행 환경, 실행 환경 재사용 메커니즘, 레이어를 통한 의존성 공유, VPC 연결, Provisioned Concurrency를 통한 콜드 스타트 제어 등을 이해해야 효과적으로 활용할 수 있다.

## 실무 팁

```
1. Lambda Power Tuning으로 최적 메모리를 찾으면 비용 30~50% 절감 가능.
   원리: 메모리를 올리면 CPU도 올라가서 실행 시간이 줄어듦.
   128MB에서 2초 걸리던 함수가 512MB에서 0.5초로 줄면 비용이 같거나 더 싸짐.
2. Provisioned Concurrency 비용: 10개 × 256MB × 24시간 × 30일 ≈ $30/월
   (AWS Lambda 요금 페이지 기준 계산)
3. Lambda 요금: $0.20/1M 요청 + $0.0000166667/GB-초
   (AWS Lambda 요금 페이지 2024 기준)
4. Secrets Manager 호출은 Lambda 실행마다 하지 말고 핸들러 외부에서 캐싱.
   이유: 실행 환경이 재사용되므로 INIT 코드에서 한 번만 조회하면 됨.
   Secrets Manager API 호출 비용($0.05/10K 호출)도 절감.
5. Lambda SnapStart(Java) 사용 시 콜드 스타트를 200ms 이하로 단축 가능.
   원리: 초기화 완료된 JVM 상태의 스냅샷을 저장하고,
   콜드 스타트 시 스냅샷에서 복원하여 JVM 시작 + 클래스 로딩 단계를 건너뜀.
   (AWS Lambda SnapStart 공식 문서 기준)
```

## 참고문헌 (References)

- [AWS Lambda 개발자 안내서](https://docs.aws.amazon.com/lambda/latest/dg/welcome.html)
- [AWS Lambda 요금](https://aws.amazon.com/lambda/pricing/)
- [AWS Lambda Power Tuning](https://docs.aws.amazon.com/lambda/latest/operatorguide/profile-functions.html)
- [AWS Lambda Powertools](https://docs.powertools.aws.dev/lambda/python/latest/)
- [AWS Lambda SnapStart](https://docs.aws.amazon.com/lambda/latest/dg/snapstart.html)
- [Firecracker 공식 문서](https://firecracker-microvm.github.io/)
- [AWS re:Invent 2019 - Provisioned Concurrency 발표](https://aws.amazon.com/blogs/aws/new-provisioned-concurrency-for-lambda-functions/)
