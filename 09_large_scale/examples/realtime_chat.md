# 실시간 채팅 시스템 설계 예제

## 등장 배경

초기 웹 기반 메시징은 HTTP 폴링(Polling) 방식이었다. 클라이언트가 "새 메시지가 있나요?"라고 서버에 매 1~5초마다 요청하는 방식인데, 이는 두 가지 문제가 있었다. (1) 메시지가 없어도 계속 요청을 보내므로 서버 부하가 크고, (2) 폴링 간격만큼 메시지 수신이 지연된다. 동시 접속자가 100만 명이고 1초 간격 폴링이면, 초당 100만 건의 "빈" HTTP 요청이 발생한다.

이 문제를 해결하기 위해 **WebSocket** 프로토콜이 등장했다. WebSocket은 클라이언트와 서버 사이에 **양방향 영구 연결(persistent bidirectional connection)**을 유지하여, 서버가 새 메시지가 생기는 즉시 클라이언트에 전송(push)할 수 있다. 불필요한 폴링이 사라지고, 메시지 전송 지연이 밀리초 단위로 줄어든다.

---

## 요구사항

- 동시 접속자 100만 명
- 1:1 채팅 및 그룹 채팅 (최대 500명)
- 메시지 전송 지연 < 200ms
- 메시지 유실 없음, 순서 보장
- 읽음 확인, 타이핑 표시

---

## 전체 아키텍처

```
[모바일/웹 클라이언트]
       ↓ WebSocket (양방향 영구 연결)
[API Gateway / LB (L7)]
       ↓
[Chat Server Cluster] ←→ [Redis Pub/Sub (서버 간 메시지 라우팅)]
       ↓                        ↓
[Message Queue (Kafka)]   [Presence Service (온라인 상태 관리)]
       ↓
[Message Storage]         [Push Notification (FCM/APNs)]
 (Cassandra/DynamoDB)
```

---

## 핵심 설계 요소 (Why → How → What)

### 1. WebSocket 연결 관리

100만 동시 접속을 처리하려면, 각 사용자가 어느 Chat Server에 연결되어 있는지를 알아야 한다. Redis에 연결 레지스트리(Connection Registry)를 유지한다.

```
Connection Registry (Redis Hash):
  user_123 → chat-server-07:ws-conn-456
  user_789 → chat-server-03:ws-conn-012

서버당 WebSocket 연결 수:
  Linux 기본 설정: 파일 디스크립터(fd) 제한 = 1,024
  ulimit -n 65536 + 커널 튜닝 시: 약 5만~10만 연결/서버
  (WebSocket 연결 1개 = fd 1개 + 약 10~50KB 메모리)

100만 동시 접속 ÷ 서버당 5만 연결 = 최소 20대 Chat Server
```

### 2. 메시지 전송 흐름

User A가 User B에게 메시지를 보내는 전체 과정:

```
1. User A → [Chat Server 1]: 메시지 전송 (WebSocket 프레임)
2. Chat Server 1 → Kafka: 메시지 영속 저장 (디스크에 기록되어 유실 방지)
   - 파티션 키 = channel_id → 같은 채팅방 메시지 순서 보장
3. Chat Server 1 → Redis Pub/Sub: 실시간 라우팅
   - Redis에서 user_B의 연결 서버 조회 → Chat Server 3
4. Redis Pub/Sub → Chat Server 3: 해당 채널로 메시지 발행
5. Chat Server 3 → User B: WebSocket으로 메시지 push
6. User B가 오프라인이면 → Push Notification 서비스(FCM/APNs)로 알림 발송
```

### 3. 그룹 채팅 Fan-out

그룹 채팅에서 한 메시지를 모든 멤버에게 전달하는 방식은 그룹 크기에 따라 다르다.

```
소규모 그룹 (< 50명): Write-time Fan-out
  → 메시지 전송 시 각 멤버에게 즉시 전달
  → 50명이면 50건의 WebSocket push + 50건의 저장
  → 지연이 적고 구현이 단순

대규모 그룹 (50~500명): Read-time Fan-out
  → 메시지를 그룹 타임라인에 1건만 저장
  → 각 멤버가 접속/앱 열기 시 그룹 타임라인에서 읽기
  → 쓰기 부하를 대폭 줄임
```

### 4. 메시지 저장소

```
메시지 테이블 (Cassandra):
  Partition Key: channel_id (채팅방 ID)
  Clustering Key: message_id (시간순 정렬용 Snowflake ID)

  channel_id | message_id | sender_id | content | created_at
  -----------|------------|-----------|---------|------------
  ch_001     | msg_1001   | user_123  | "안녕"  | 2026-04-01T10:00:00
  ch_001     | msg_1002   | user_456  | "반가워" | 2026-04-01T10:00:01
```

| 저장소 | 용도 | 선택 이유 |
|--------|------|----------|
| Cassandra | 메시지 영속 저장 | 높은 쓰기 처리량(초당 수만 건). channel_id 파티션 내에서 시간순 정렬이 자동 유지됨 |
| Redis | 최근 메시지 캐시 | 채팅방 진입 시 최근 50건을 밀리초 내에 반환 |
| S3 | 파일/이미지 저장 | 대용량 미디어는 Object Storage에 저장하고, 메시지에는 S3 URL만 포함 |

---

## 수평 확장 전략

```
┌──────────────────────────────────┐
│ Stateless Chat Server Cluster    │
│  Chat Server는 상태(state)를     │
│  가지지 않는다. 모든 연결 정보는  │
│  Redis에 저장되므로, 서버 추가/    │
│  제거 시 Redis의 연결 레지스트리  │
│  만 업데이트하면 된다.            │
└──────────────────────────────────┘

Kafka 파티션 = channel_id 기반
  → 같은 채팅방 메시지는 같은 파티션 → 순서 보장
  → 파티션 수 증가로 처리량 수평 확장
```

---

## 장애 대응

| 장애 시나리오 | 대응 방안 |
|-------------|----------|
| Chat Server 장애 | LB의 Health Check가 감지 → 클라이언트가 자동 재연결(WebSocket reconnect) → 다른 서버에 배정 → Redis 레지스트리 갱신 |
| Redis 장애 | Redis Cluster 자동 페일오버(failover). 메시지 자체는 Kafka에 영속 저장되어 있으므로 유실 없음 |
| 네트워크 끊김 | 클라이언트 로컬 큐에 메시지를 임시 저장 → 재연결 시 서버와 동기화 (last_received_message_id 기준) |
| 메시지 중복 | message_id 기반 멱등성(Idempotency, 같은 연산을 여러 번 수행해도 결과가 동일한 성질) 처리. 이미 처리된 message_id는 스킵 |

---

## 트래픽 산정 예시

```
동시 접속: 100만 명
평균 메시지: 사용자당 분당 2건
초당 메시지: 100만 × 2 / 60 ≈ 33,000 msg/sec (평균)
피크 시: × 3 = 약 100,000 msg/sec

일일 메시지: 33,000 × 86,400 ≈ 약 30억 건
저장 용량: 메시지당 평균 500바이트 → 일 1.5TB
월간 저장: 약 45TB → 3개월 보존 시 135TB
```

---

## 실무 팁

- WebSocket 연결 수는 OS의 파일 디스크립터 제한에 의해 결정된다. `ulimit -n`을 최소 65536 이상으로 설정하고, `net.core.somaxconn`(TCP 연결 백로그 큐 크기) 등 커널 파라미터도 튜닝하라.
- Redis Pub/Sub는 메시지 영속성이 없다. 구독자가 없으면 메시지가 사라진다. 따라서 중요한 메시지는 반드시 Kafka를 통해 영속 저장하고, Redis Pub/Sub는 **실시간 라우팅 용도로만** 사용하라.
- 그룹 채팅에서 읽음 확인(Read Receipt) 구현 시 Fan-out 비용이 매우 크다. 500명 그룹에서 1명이 읽을 때마다 499명에게 읽음 상태를 전파해야 한다. 소규모 그룹(< 20명)에서만 개별 읽음 확인을 제공하고, 대규모 그룹에서는 "N명이 읽음" 형태의 카운터(Redis INCR)로 대체하라.

### 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| WebSocket 관리 | API Gateway WebSocket API | - | Azure Web PubSub |
| 메시지 저장 | DynamoDB / Cassandra on EC2 | Cloud Bigtable | Cosmos DB |
| Push 알림 | SNS + FCM/APNs | Firebase Cloud Messaging | Azure Notification Hubs |

---

## 참고문헌

- [AWS API Gateway WebSocket APIs](https://docs.aws.amazon.com/apigateway/latest/developerguide/apigateway-websocket-api.html)
- [Apache Kafka - Use Cases](https://kafka.apache.org/uses)
- [Redis Pub/Sub Documentation](https://redis.io/docs/latest/develop/interact/pubsub/)
- [AWS Well-Architected - Performance Efficiency](https://aws.amazon.com/architecture/well-architected/)
- [RFC 6455 - The WebSocket Protocol](https://tools.ietf.org/html/rfc6455)
