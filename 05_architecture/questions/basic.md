# 아키텍처 설계 - 초급 문제

> 아키텍처 패턴, MSA 기초, API 설계 기본 개념

---

### Q1. 모놀리식, SOA, MSA 아키텍처의 차이점을 설명하시오. `초급`

**키워드**: 배포 단위, 통신 방식, 데이터 관리, ESB

<details><summary>답안 보기</summary>

**등장 순서와 배경**:
- **모놀리식**: 가장 오래된 방식. 모든 기능을 하나의 배포 단위(예: 단일 JAR/WAR 파일)에 포함. 초기 개발이 빠르지만 규모가 커지면 배포·확장이 어려워짐
- **SOA (Service-Oriented Architecture)**: 2000년대 등장. ESB(Enterprise Service Bus, 서비스 간 메시지를 중계하는 미들웨어)를 통해 기존 레거시 시스템들을 통합하기 위해 사용
- **MSA (Microservices Architecture)**: 2010년대 등장. SOA의 ESB 병목 문제를 해결하고, 서비스별 독립 배포와 빠른 릴리스에 초점

| 구분 | 모놀리식 | SOA | MSA |
|------|----------|-----|-----|
| 배포 단위 | 전체 1개 | 서비스 단위 | 서비스 단위 (더 세분화) |
| 통신 | 함수 호출 (같은 프로세스) | ESB 중앙 버스 (SOAP/XML) | API Gateway / 직접 통신 (REST/gRPC) |
| DB | 단일 공유 DB | 공유 허용 | 서비스별 독립 DB (Database per Service) |
| 서비스 크기 | 전체가 하나 | 비교적 큼 (여러 비즈니스 기능 포함) | 작고 집중적 (하나의 비즈니스 기능) |
| 거버넌스 | 중앙 집중 | 중앙 집중 (ESB 팀이 관리) | 분산 자율 (각 팀이 자체 결정) |

SOA는 ESB를 통한 서비스 재사용에 초점을 맞추고, MSA는 서비스 독립성과 빠른 배포에 초점을 맞춘다. MSA는 SOA에서 진화한 형태로, 무거운 ESB 대신 경량 통신(REST/gRPC)을 사용하고, 서비스별 독립 DB를 강제하여 결합도를 최소화한다.

</details>

---

### Q2. API Gateway의 역할과 주요 기능을 설명하시오. `초급`

**키워드**: 단일 진입점, 인증, Rate Limiting, 라우팅, 프로토콜 변환

<details><summary>답안 보기</summary>

**왜 필요한가**: MSA에서 서비스가 수십 개로 나뉘면, 클라이언트(모바일, 웹)가 각 서비스의 주소를 직접 알아야 하고, 인증/로깅 같은 공통 기능을 각 서비스마다 중복 구현해야 하는 문제가 생긴다.

**API Gateway**는 클라이언트와 백엔드 서비스 사이의 **단일 진입점(Single Entry Point)**이다. 클라이언트는 Gateway의 주소 하나만 알면 되고, Gateway가 적절한 서비스로 라우팅한다.

**주요 기능**:
- **요청 라우팅**: URL 패턴 기반으로 적절한 서비스로 전달 (예: `/orders/*` → 주문 서비스)
- **인증/인가**: JWT(JSON Web Token) / OAuth2 토큰 검증을 일괄 처리. 각 서비스가 개별적으로 인증할 필요 없음
- **Rate Limiting**: 클라이언트별/API별 호출량 제한으로 시스템 과부하 방지 (예: IP당 분당 1,000건)
- **프로토콜 변환**: 외부 REST(JSON) 요청을 내부 gRPC(바이너리) 프로토콜로 변환
- **응답 집계**: 여러 서비스 응답을 하나로 병합하여 클라이언트의 네트워크 왕복 횟수 절감
- **로깅/모니터링**: 모든 요청/응답 로깅, 메트릭 수집 (P50/P99 응답 시간 등)

**주의사항**: 비즈니스 로직을 넣지 말 것 (Gateway는 공통 관심사만 처리), SPOF(Single Point of Failure, 단일 장애 지점) 방지를 위해 다중 AZ(가용 영역) 배포 필수

</details>

---

### Q3. REST API의 주요 설계 원칙을 설명하시오. `초급`

**키워드**: 리소스, HTTP 메서드, 상태 코드, 무상태

<details><summary>답안 보기</summary>

**REST(Representational State Transfer)**는 2000년 Roy Fielding이 박사 논문에서 제안한 웹 아키텍처 스타일이다. 웹 표준(HTTP, URI, JSON)을 그대로 활용하여 서비스 간 통신을 설계한다.

**핵심 원칙**:
1. **리소스 중심**: URI는 명사(복수형)로 표현. 행위가 아닌 대상을 나타낸다 (`/users`, `/orders`)
2. **HTTP 메서드**: 행위는 HTTP 메서드로 표현 (GET=조회, POST=생성, PUT=전체 수정, DELETE=삭제)
3. **무상태(Stateless)**: 각 요청은 독립적이며, 서버에 세션을 저장하지 않음. 모든 정보를 요청에 포함 (예: JWT 토큰)
4. **표준 상태 코드**: 200(성공), 201(생성 완료), 400(클라이언트 오류), 404(리소스 없음), 500(서버 오류)

```
GET    /users          # 사용자 목록 조회
POST   /users          # 사용자 생성
GET    /users/{id}     # 특정 사용자 조회
PUT    /users/{id}     # 사용자 전체 수정 (모든 필드를 보내야 함)
DELETE /users/{id}     # 사용자 삭제
GET    /users/{id}/orders  # 관계 표현: 해당 사용자의 주문 목록
```

</details>

---

### Q4. 동기 통신과 비동기 통신의 차이를 설명하시오. `초급`

**키워드**: 블로킹, 논블로킹, 메시지 큐, 결합도

<details><summary>답안 보기</summary>

**왜 이 구분이 중요한가**: MSA에서 서비스 간 통신 방식에 따라 결합도, 장애 전파, 확장성이 크게 달라진다.

| 구분 | 동기 통신 | 비동기 통신 |
|------|-----------|-------------|
| 방식 | 요청 후 응답이 올 때까지 대기 (블로킹) | 요청 후 즉시 반환, 결과는 나중에 처리 (논블로킹) |
| 결합도 | 높음 (호출 대상 서비스가 살아있어야 함) | 낮음 (메시지 브로커가 중간에서 매개) |
| 지연 | 낮음 (직접 호출, 중간 경유 없음) | 보통 (큐를 경유하므로 약간의 지연 추가) |
| 장애 전파 | 있음 (대상 서비스 장애 시 호출 측도 영향) | 없음 (큐가 버퍼 역할, 대상 장애 시 큐에 메시지 보관) |
| 데이터 흐름 | Client → Server → Response (1:1) | Producer → Queue → Consumer (1:1 또는 1:N) |
| 프로토콜 예시 | REST, gRPC | Kafka, RabbitMQ, SQS |
| 적합 상황 | 즉시 응답 필요 (상품 상세 조회) | 처리 지연 허용 (주문 처리, 알림 발송) |

MSA에서는 서비스 간 결합도를 낮추기 위해 비동기 통신을 권장하며, 즉시 응답이 필요한 경우(예: 상품 조회, 인증)에만 동기 통신을 사용한다.

</details>

---

### Q5. CAP 정리를 설명하고, CP와 AP 시스템의 예시를 들어 설명하시오. `초급`

**키워드**: Consistency, Availability, Partition Tolerance

<details><summary>답안 보기</summary>

**CAP 정리**는 2000년 Eric Brewer가 제안한 이론으로, 분산 시스템에서 다음 세 가지를 동시에 만족할 수 없다는 정리이다.

- **Consistency (일관성)**: 모든 노드가 동일한 최신 데이터를 반환
- **Availability (가용성)**: 장애가 없는 모든 노드는 반드시 응답
- **Partition Tolerance (분할 허용)**: 노드 간 네트워크가 단절되어도 시스템이 동작

**네트워크 파티션의 실제 사례**: 2012년 AWS US-East-1 장애 시, 데이터센터 내부 네트워크 스위치 장애로 정상 동작하는 서버들이 두 그룹으로 분리되어 서로 통신할 수 없게 되었다. 이때 시스템은 "응답하되 오래된 데이터를 보여줄 것인가(AP)", "정확한 데이터를 보장할 수 없으면 에러를 반환할 것인가(CP)"를 선택해야 했다.

네트워크 파티션(P)은 분산 시스템에서 불가피하므로, 실질적으로 **CP vs AP** 선택이 핵심이다.

| 유형 | 동작 방식 | 예시 | 적합한 상황 |
|------|-----------|------|-------------|
| **CP** | 파티션 시 일관성을 위해 일부 요청 거부 | etcd, ZooKeeper, HBase | 금융 거래(잔액 조회) — 잘못된 값보다 에러가 나음 |
| **AP** | 파티션 시에도 모든 노드가 응답, 오래된 데이터 허용 | Cassandra, DynamoDB | 소셜 미디어(좋아요 수) — 잠시 다른 값이 보여도 서비스 중단보다 나음 |

</details>

---

### Q6. 멱등성(Idempotency)의 개념과 중요성을 설명하시오. `초급`

**키워드**: 동일 결과, 재시도, HTTP 메서드, Idempotency Key

<details><summary>답안 보기</summary>

**멱등성(Idempotency)**이란 동일한 요청을 여러 번 수행해도 **결과가 동일**한 성질이다. 수학에서 `abs(abs(-5)) = abs(-5) = 5`인 것처럼, 같은 연산을 반복해도 결과가 변하지 않는다.

| HTTP 메서드 | 멱등성 | 이유 |
|-------------|--------|------|
| GET | O | 조회는 서버 상태를 변경하지 않음 |
| PUT | O | 전체 교체이므로 반복해도 동일한 상태 |
| DELETE | O | 이미 삭제된 것을 재삭제해도 "삭제된 상태"로 동일 |
| POST | X | 반복 시 중복 생성 가능 (주문이 2건 생김) |

**왜 중요한가**: 분산 시스템에서 네트워크 타임아웃이 발생하면, 클라이언트는 서버가 요청을 처리했는지 알 수 없어 재시도한다. 멱등성이 없으면 이중 결제, 중복 주문 등 심각한 문제가 발생한다.

**구현 방법**: 클라이언트가 요청마다 고유한 `Idempotency-Key` 헤더를 포함하고, 서버는 Redis의 SETNX(키가 없을 때만 설정) 명령으로 중복 여부를 체크한다. 이미 처리된 키면 이전 결과를 그대로 반환한다.

</details>

---

### Q7. 서비스 디스커버리의 개념과 K8s에서의 구현을 설명하시오. `초급`

**키워드**: 서비스 등록, DNS, CoreDNS, ClusterIP

<details><summary>답안 보기</summary>

**왜 필요한가**: MSA에서 서비스 인스턴스는 오토스케일링, 재배포, 장애 복구 등으로 IP가 수시로 변한다. 하드코딩된 IP 주소로는 서비스 간 통신이 불가능하다.

**서비스 디스커버리(Service Discovery)**는 분산 환경에서 **서비스의 네트워크 위치(IP, 포트)를 자동으로 등록하고 조회하는 메커니즘**이다.

두 가지 방식:
- **클라이언트 사이드**: 클라이언트가 Registry(예: Netflix Eureka)에서 서비스 목록을 조회한 후, 직접 로드 밸런싱하여 호출. LB를 거치지 않아 지연이 낮지만 클라이언트가 복잡해짐
- **서버 사이드**: LB/라우터가 Registry를 조회한 후 적절한 인스턴스로 라우팅. 클라이언트가 단순하지만 LB 경유로 지연 약간 추가

**K8s(Kubernetes) 환경에서의 구현**:
- K8s Service를 생성하면, CoreDNS(K8s 내장 DNS 서버)에 서비스 이름이 자동 등록된다
- DNS 형식: `<서비스명>.<네임스페이스>.svc.cluster.local`
- Pod는 서비스 이름만으로 통신 가능

```
Pod A → "order-svc" → CoreDNS가 이름을 ClusterIP(가상 IP)로 변환 → kube-proxy가 실제 Pod B로 전달
```

별도의 서비스 레지스트리(Eureka, Consul) 없이 K8s Service + CoreDNS로 자동 제공된다.

</details>

---

### Q8. 3티어 아키텍처의 각 계층과 클라우드 환경에서의 구성을 설명하시오. `초급`

**키워드**: Presentation, Application, Data, Public/Private Subnet

<details><summary>답안 보기</summary>

**왜 필요한가**: 모든 구성 요소를 하나의 서버에 두면, 웹 서버 취약점을 통해 DB까지 직접 접근되는 보안 문제가 생기고, 각 계층을 독립적으로 확장할 수 없다.

**3티어 아키텍처**는 시스템을 세 개의 논리적 계층으로 분리하여, 보안/확장/유지보수를 독립적으로 관리하는 구조다.

| 계층 | 역할 | AWS 구성 | 서브넷 | 보안 |
|------|------|----------|--------|------|
| **Presentation** | UI, 웹 서버, SSL 종료 | CloudFront + ALB | Public (인터넷 접근 가능) | 0.0.0.0/0:443만 허용 |
| **Application** | 비즈니스 로직, API 처리 | EC2/ECS/Lambda | Private (인터넷 직접 접근 불가) | Presentation 계층에서만 접근 가능 |
| **Data** | 데이터 저장/관리 | RDS/DynamoDB + ElastiCache | Private (Isolated, 가장 제한적) | Application 계층에서만 접근 가능 |

**보안 구성 (Security Group 체이닝)**:
```
SG-Web (0.0.0.0/0:443) → SG-App (SG-Web:8080) → SG-DB (SG-App:3306)
```
각 Security Group이 이전 계층의 Security Group만 소스로 허용하여, 인터넷 → DB 직접 접근을 원천 차단한다.

각 계층을 분리함으로써:
- **보안**: 외부에서 DB에 직접 접근 불가
- **확장**: 웹 서버만 스케일아웃하거나 DB만 Read Replica를 추가하는 등 독립 확장 가능
- **장애 격리**: 한 계층의 장애가 다른 계층에 직접 전파되지 않음

</details>

---

## 참고문헌 (References)

- [Microservices - Martin Fowler](https://martinfowler.com/articles/microservices.html)
- [RESTful API Design - Microsoft Azure Architecture](https://learn.microsoft.com/en-us/azure/architecture/best-practices/api-design)
- [CAP Theorem Revisited - Robert Greiner](https://robertgreiner.com/cap-theorem-revisited/)
- [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html)
- [Kubernetes Service Discovery](https://kubernetes.io/docs/concepts/services-networking/service/)
