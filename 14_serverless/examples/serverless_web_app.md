# 서버리스 웹 애플리케이션 아키텍처

## 난이도: `중급`

## 등장 배경

전통적인 웹 애플리케이션은 EC2 인스턴스에 웹 서버(Nginx), 애플리케이션 서버(Express/Django), 데이터베이스(RDS)를 설치하고 운영해야 했다. 초기 스타트업이 MVP(Minimum Viable Product, 최소 기능 제품)를 만들 때에도 최소 EC2 2대(고가용성) + RDS Multi-AZ + ALB를 구성하면 월 $126 이상의 고정 비용이 발생했다. 사용자가 0명이어도 이 비용은 동일하다.

서버리스 웹 애플리케이션은 이 문제를 해결한다. 사용자가 없으면 비용이 0에 가깝고, 사용자가 증가하면 자동으로 스케일된다. 또한 OS 패치, 오토스케일링 설정, 로드 밸런서 관리 등의 운영 부담이 사라진다.

---

## 1. 시나리오

"TaskBoard"라는 프로젝트 관리 SaaS를 서버리스로 구축한다. 사용자 인증, CRUD API, 실시간 알림, 파일 첨부 기능이 필요하다. 초기 사용자 1,000명, 일 요청 50만 건 규모이다.

---

## 2. 아키텍처 — 왜 이렇게 구성하는가

```
┌──────────────────────────────────────────────────────┐
│                   클라이언트 (React SPA)                │
└──────────────┬──────────────────┬─────────────────────┘
               │                  │
               ↓                  ↓
┌──────────────────┐  ┌─────────────────────────┐
│  CloudFront      │  │  API Gateway (HTTP API)  │ ← REST API가 아닌 HTTP API 선택
│  + S3 (정적 호스팅)│  │  + Cognito JWT 인증      │   이유: 70% 저렴, 이 규모에서
└──────────────────┘  └──────────┬──────────────┘   캐싱/WAF 불필요
                                 │
                    ┌────────────┼────────────┐
                    ↓            ↓            ↓
              [Lambda:       [Lambda:     [Lambda:
               Task CRUD]    User API]    File API]
                    │            │            │
                    ↓            ↓            ↓
              [DynamoDB]   [DynamoDB]    [S3 Bucket]
                    │                     (파일 저장)
                    ↓
              [DynamoDB Stream] ← 테이블 변경을 감지하여 실시간 처리
                    │
                    ↓
              [Lambda: 알림 처리]
                    │
               ┌────┴────┐
               ↓         ↓
            [SES]    [WebSocket API]
          (이메일)   (실시간 알림)
```

### 각 구성 요소의 선택 이유

| 구성 요소 | 서비스 | 왜 이 서비스를 선택했는가 |
|----------|--------|----------------------|
| 프론트엔드 | S3 + CloudFront | 정적 파일 호스팅에 EC2가 불필요. S3 + CloudFront는 월 $1~10으로 전세계 배포 가능 |
| 인증 | Cognito User Pool | 회원가입/로그인/JWT 발급을 직접 구현하지 않아도 됨. 50,000 MAU까지 무료 |
| API | HTTP API + Lambda | REST API 대비 70% 저렴. 이 규모에서 캐싱/WAF 불필요 |
| 데이터 | DynamoDB | 서버리스 DB. 프로비저닝 불필요, 자동 스케일링, 단일 자릿수 ms 지연 |
| 파일 | S3 + Pre-signed URL | Lambda를 경유하지 않고 클라이언트가 S3에 직접 업로드 (Lambda 비용/시간 절약) |
| 실시간 | WebSocket API + Lambda | 서버 없이 실시간 푸시. DynamoDB에 연결 정보 관리 |
| 이메일 | SES | $0.10/1K 이메일. 서버리스이며 별도 SMTP 서버 불필요 |

---

## 3. DynamoDB 테이블 설계

DynamoDB의 Single Table Design(단일 테이블 설계)은 여러 엔티티(User, Task, Project)를 하나의 테이블에 저장하는 패턴이다. RDS처럼 테이블을 나누지 않는 이유는, DynamoDB에서 JOIN이 불가능하므로 관련 데이터를 같은 파티션에 두어 하나의 쿼리로 조회하기 위함이다.

```
단일 테이블 설계:

PK                  │ SK                    │ 속성
────────────────────┼───────────────────────┼──────────
USER#user-123       │ PROFILE               │ name, email
USER#user-123       │ TASK#task-456         │ title, status
PROJECT#proj-789    │ META                  │ name, owner
PROJECT#proj-789    │ TASK#task-456         │ title, assignee
PROJECT#proj-789    │ MEMBER#user-123       │ role

쿼리 예시:
  "user-123의 모든 Task 조회":
    PK = USER#user-123, SK begins_with TASK# → 1회 쿼리로 완료

  "proj-789의 모든 멤버와 Task 조회":
    PK = PROJECT#proj-789 → 1회 쿼리로 META + TASK + MEMBER 전부 조회

GSI1 (Global Secondary Index):
  GSI1PK = TASK#task-456, GSI1SK = PROJECT#proj-789
  → 특정 Task가 어느 프로젝트에 속하는지 역방향 조회

GSI2:
  GSI2PK = STATUS#todo, GSI2SK = 2026-04-01
  → 상태별 + 날짜순 Task 조회 (대시보드용)
```

---

## 4. 파일 업로드 흐름 — 왜 Pre-signed URL을 사용하는가

파일을 Lambda를 통해 업로드하면 두 가지 문제가 있다.
1. Lambda 메모리로 파일을 로딩해야 하므로 대용량 파일(100MB+)은 메모리 한도에 걸림
2. 파일 전송 시간만큼 Lambda 실행 시간 과금 (100MB 파일 × 10초 = 불필요한 비용)

Pre-signed URL(사전 서명된 URL)은 Lambda가 S3에 대한 임시 업로드 권한이 포함된 URL을 생성하고, 클라이언트가 이 URL을 사용하여 S3에 직접 업로드하는 방식이다.

```
Pre-signed URL 기반 파일 업로드:

[클라이언트]                    [Lambda]              [S3]
    │                             │                    │
    │ 1. POST /upload-url         │                    │
    │ ──────────────────────────→ │                    │
    │                             │ 2. Pre-signed URL  │
    │                             │    생성 (만료: 15분) │
    │ 3. Pre-signed URL 반환      │                    │
    │ ←────────────────────────── │                    │
    │                             │                    │
    │ 4. PUT (파일 직접 업로드)     │                    │
    │ ─────────────────────────────────────────────→   │
    │     Lambda를 거치지 않음!    │                    │
    │                             │ 5. S3 이벤트 트리거 │
    │                             │ ←──────────────── │
    │                             │ 6. 메타데이터를     │
    │                             │    DynamoDB에 저장  │

장점:
  → Lambda 실행 시간 최소화 (URL 생성만 수 ms)
  → 대용량 파일도 S3 직접 업로드로 처리 가능 (5TB까지)
  → Lambda 메모리 제한과 무관
  → S3 멀티파트 업로드 지원으로 대용량 파일 안정적 전송
```

---

## 5. 비용 분석 (월간)

| 서비스 | 산출 근거 | 월 비용 |
|--------|----------|--------|
| CloudFront | 100GB 전송 (AWS CloudFront 요금 기준) | $8.50 |
| API Gateway | 500K 요청 × $1.00/1M (HTTP API) | $0.50 |
| Lambda | 500K 요청 × 200ms × 256MB | ~$1.50 |
| DynamoDB | 25 WCU/RCU (온디맨드 모드) | ~$15 |
| Cognito | 1,000 MAU (50K까지 무료) | 무료 |
| S3 | 10GB 저장 | $0.23 |
| SES | 10K 이메일 | $1.00 |
| **합계** | | **~$27/월** |

```
EC2 기반 동일 서비스 비용 비교:
  EC2 (t3.medium) × 2대 (고가용성) = $60/월
  RDS (t3.small) Multi-AZ           = $50/월
  ALB                               = $16/월
  합계: ~$126/월

서버리스 절감율: 약 79% ($126 → $27)

추가 절감: 서버리스는 운영 인력 비용이 거의 없음.
  EC2 기반은 OS 패치, 보안 업데이트, 장애 대응에 최소 주 2~4시간 소요.
  (소규모 트래픽에서 서버리스의 비용 우위가 뚜렷)
```

---

> **교훈**: 소규모 SaaS의 초기 단계에서 서버리스는 비용과 운영 부담 모두에서 압도적 장점이 있다. Pre-signed URL로 파일 업로드를 최적화하고, DynamoDB Single Table Design으로 쿼리 효율을 높이며, Cognito로 인증을 위임하는 것이 핵심이다. 단, 사용자가 10,000명 이상으로 성장하여 상시 고트래픽이 되면 EC2/Fargate 기반이 더 비용 효율적일 수 있으므로, 성장 단계별 아키텍처 재검토가 필요하다.

## 실무 팁

```
1. Cognito 무료 티어: 50,000 MAU까지 무료 (AWS Cognito 요금 페이지 기준)
   → 스타트업 초기 인증 비용 0. 50K 초과 시 $0.0055/MAU
2. Pre-signed URL 만료 시간 설정:
   → 업로드: 15분 (파일 크기에 따라 조정)
   → 다운로드: 1시간 (공유 링크 용도)
   → 보안상 최소한의 시간으로 설정
3. DynamoDB 온디맨드 모드는 트래픽 예측 불가 시 적합.
   안정화 후 프로비저닝 모드로 전환하면 최대 70% 비용 절감 가능 (AWS 사례)
4. S3 + CloudFront 정적 호스팅: SPA 배포의 가장 저렴한 방법 (월 $1~10)
   → Route 53 → CloudFront → S3 구성으로 커스텀 도메인 + HTTPS 적용
5. WebSocket API + DynamoDB 조합으로 서버 없이 실시간 알림 구현 가능
   → connectionId를 DynamoDB에 저장, 알림 Lambda가 Management API로 메시지 푸시
```

## 참고문헌 (References)

- [AWS Serverless Web Application Workshop](https://webapp.serverlessworkshops.io/)
- [AWS DynamoDB Single Table Design](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-modeling-nosql-B.html)
- [AWS Cognito 개발자 안내서](https://docs.aws.amazon.com/cognito/latest/developerguide/what-is-amazon-cognito.html)
- [AWS S3 Pre-signed URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)
- [Serverless Framework - AWS Guide](https://www.serverless.com/framework/docs/providers/aws/guide/intro)
