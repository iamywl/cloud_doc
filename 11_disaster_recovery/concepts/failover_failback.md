# 장애조치(Failover) 및 복귀(Failback)

## 등장 배경

단일 서버로 서비스를 운영하던 시대에는, 서버가 죽으면 관리자가 수동으로 복구할 때까지 서비스가 중단되었다. 2000년대 들어 인터넷 서비스가 24/7 가용성을 요구하면서, **장애를 감지하고 자동으로 대체 시스템으로 전환하는 메커니즘(Failover)**이 필수가 되었다.

그러나 Failover만큼 중요한 것이 **Failback(원래 시스템으로 복귀)**이다. 2016년 Delta Airlines 데이터 센터 전력 장애 사고에서는 Failover는 수행했지만, Failback 과정에서 데이터 동기화 문제로 약 2,000편의 항공편이 취소되고 약 1.5억 달러(Delta 2016 Q3 실적 보고 기준)의 손실이 발생했다. 이 사례는 **Failback이 Failover보다 더 복잡하고 위험하다**는 교훈을 남겼다.

---

## 1. Failover 개요

### 왜 Failover가 필요한가?

사람이 장애를 인지하고, 대응 방법을 판단하고, 전환 명령을 실행하는 데는 최소 10~30분이 소요된다 (PagerDuty 2020 State of Digital Operations Report 기준, 평균 MTTA(Mean Time To Acknowledge)는 약 5분, 이후 조치까지 추가 시간 필요). 자동 Failover는 이 인적 지연을 제거하여 RTO를 수 초~수 분으로 단축한다.

```
정상 상태:
  [사용자] ──→ [Primary Site] ──→ [DB Primary]

장애 발생 후 (Failover):
  [사용자] ──→ [DR Site] ──→ [DB (승격됨)]
                  ↑
            DNS/LB 자동 전환
```

### Failover 유형

| 유형 | 설명 | RTO | 위험도 |
|------|------|-----|--------|
| **자동 Failover** | 시스템이 장애 감지 후 자동 전환. 헬스체크 실패 횟수가 임계값을 초과하면 트리거된다. | 수 초~수 분 | 오탐(False Positive) 위험: 일시적 네트워크 지연을 장애로 오인하여 불필요한 전환이 발생할 수 있다 |
| **수동 Failover** | 운영자가 장애 상황을 판단한 후 수동으로 전환 명령을 실행 | 수 분~수 시간 | 느리지만 오탐 위험 없음 |
| **반자동 Failover** | 시스템이 자동으로 장애를 감지하고 운영자에게 알림을 보낸 뒤, 운영자가 승인 버튼을 누르면 전환 실행 | 수 분 | 자동 감지의 속도 + 인간 판단의 안전성을 결합한 접근 |

---

## 2. DNS 기반 Failover

### 왜 DNS를 사용하는가?

DNS(Domain Name System)는 도메인 이름(예: api.example.com)을 IP 주소로 변환하는 시스템이다. Failover에 DNS를 사용하는 이유는 **애플리케이션 코드 변경 없이 트래픽을 다른 서버로 전환**할 수 있기 때문이다. DNS 레코드의 IP 주소만 변경하면 이후 요청은 새로운 서버로 향한다.

### Route 53 Failover 라우팅

```
┌─────────────────────────────────┐
│         Route 53                │
│  ┌───────────┐ ┌───────────┐  │
│  │Health Check│ │Health Check│  │
│  │  Primary   │ │ Secondary  │  │
│  └─────┬─────┘ └─────┬─────┘  │
│        │              │        │
│  Failover Routing Policy       │
│  Primary: A레코드 → 서울 ALB   │
│  Secondary: A레코드 → 도쿄 ALB │
└─────────────────────────────────┘
         │              │
    ┌────┴───┐    ┌────┴───┐
    │서울 ALB │    │도쿄 ALB │
    │(Primary)│    │(DR)    │
    └────────┘    └────────┘
```

### Route 53 Health Check 설정

| 설정 항목 | 권장값 | 설명 |
|----------|--------|------|
| 프로토콜 | HTTPS | 실제 서비스 엔드포인트 확인 |
| 경로 | /health | 전용 헬스체크 엔드포인트 |
| 간격 | 10초 (Fast) | 빠른 장애 감지. 10초 간격은 Standard(30초) 대비 추가 비용이 있지만 감지 시간을 1/3로 단축 |
| 실패 임계값 | 3회 | 3회 연속 실패 시 비정상 판정. 10초 간격 x 3회 = 30초 후 Unhealthy 전환 |
| 체커 리전 | 3개 이상 | 전 세계 여러 리전의 Health Checker가 독립적으로 확인. 다수결로 판정하여 단일 네트워크 경로 장애로 인한 오탐 방지 |

### 헬스체크 엔드포인트 설계

단순히 HTTP 200을 반환하는 것이 아니라, **서비스의 핵심 의존성(DB, 캐시, 디스크)까지 확인**해야 한다. DB 연결이 끊어졌는데 헬스체크가 정상을 반환하면 Failover가 동작하지 않는다.

```python
# /health 엔드포인트 예시 - 의존성까지 확인
@app.get("/health")
def health_check():
    checks = {
        "database": check_db_connection(),
        "cache": check_redis_connection(),
        "disk": check_disk_space(),
    }
    all_healthy = all(checks.values())
    status_code = 200 if all_healthy else 503
    return JSONResponse(checks, status_code=status_code)
```

---

## 3. 데이터베이스 Failover

### 왜 DB Failover가 가장 까다로운가?

웹/앱 서버는 상태가 없으므로(Stateless) 새 인스턴스를 기동하면 된다. 하지만 DB는 **데이터의 일관성을 보장하면서 Writer 역할을 이전**해야 하므로, 미완료 트랜잭션 처리, WAL(Write-Ahead Log) 적용, 복제 지연분 데이터 손실 여부 확인 등의 작업이 필요하다.

### Aurora 자동 Failover

Aurora는 공유 스토리지 아키텍처를 사용한다. Writer와 Reader가 동일한 스토리지 볼륨(6개 복사본, 3개 AZ에 분산)을 공유하므로, Reader를 Writer로 승격할 때 데이터 복사가 필요 없다. 이 덕분에 Failover가 30초 이내에 완료된다(AWS 공식 문서 기준).

```
정상 상태:
  Writer ──→ [Primary 인스턴스]
  Reader ──→ [Read Replica 1] [Read Replica 2]

Primary 장애 시 (자동, 30초 이내):
  Writer ──→ [Read Replica 1 → 승격됨]
  Reader ──→ [Read Replica 2]
```

### 교차리전 DB Failover

| 서비스 | Failover 방식 | 소요 시간 | 데이터 손실 |
|--------|-------------|----------|-----------|
| Aurora Global DB | 관리형 Failover | < 1분 | 최소 (RPO < 1초, AWS 공식 문서 기준) |
| RDS Multi-AZ | 자동 Failover | 1~2분 | 없음 (동기 복제이므로 Standby가 항상 최신 상태) |
| DynamoDB Global | 자동 (다중 마스터) | 즉시 | 없음 (모든 리전이 독립적으로 읽기/쓰기 처리) |
| ElastiCache | 자동 Failover | < 1분 | 수 초 분 데이터 (비동기 복제 지연분) |

---

## 4. 애플리케이션 레벨 Failover

### Circuit Breaker 패턴

Circuit Breaker(회로 차단기)는 전기 회로의 차단기에서 이름을 따온 소프트웨어 설계 패턴이다. 외부 서비스 호출이 반복적으로 실패할 때, **해당 서비스 호출을 일시적으로 차단하여 불필요한 대기 시간과 리소스 낭비를 방지**한다. Michael Nygard의 저서 "Release It!"(2007)에서 처음 소개되었다.

```
         ┌─────────┐
    ────►│ CLOSED   │ 정상: 요청 전달
    │    │ (정상)   │
    │    └────┬────┘
    │         │ 실패 임계값 초과 (예: 5회 연속 실패)
    │    ┌────▼────┐
    │    │  OPEN   │ 차단: 즉시 에러 반환 (대기 없이 빠른 실패)
    │    │ (차단)   │   → 30초간 대기하던 타임아웃을 0초로 줄이는 효과
    │    └────┬────┘
    │         │ 타임아웃 경과 (예: 60초 후)
    │    ┌────▼────┐
    └────│HALF-OPEN│ 시험: 일부 요청(예: 1개)만 전달하여 복구 여부 확인
         │ (시험)   │──실패→ OPEN으로 복귀
         └─────────┘──성공→ CLOSED로 복귀
```

### 다중 PG(결제대행사) Failover 예시

```
[결제 요청]
    ↓
[Primary PG (A사)] ──실패──→ [Secondary PG (B사)]
    │                              │
    └──성공──→ [결제 완료]    ──성공──→ [결제 완료]
```

---

## 5. Failback (복귀) 절차

### 왜 Failback이 Failover보다 위험한가?

Failover는 "정상 → 비상" 전환이므로 데이터 흐름 방향이 명확하다. 반면 Failback은 **장애 기간 동안 DR Site에 새로 쌓인 데이터를 원본 사이트에 역동기화**해야 하므로, 양방향 데이터 이동이 발생하고 충돌 가능성이 존재한다.

### Failback 절차 (구체적 단계)

```
1. Primary Site 인프라 복구 확인
   → 하드웨어/네트워크 정상, OS 기동, 서비스 헬스체크 통과 확인
   → 최소 30분~1시간 안정성 관찰 (재발 방지)
   ↓
2. DR Site → Primary Site 데이터 역동기화
   → Aurora: Global Cluster에 Primary를 Secondary로 다시 추가
   → DynamoDB: Global Tables가 자동 양방향 복제 (별도 작업 불필요)
   → S3: CRR 역방향 설정 또는 S3 Sync 실행
   → 역동기화 소요 시간: 장애 기간 중 변경 데이터량에 비례
   ↓
3. 데이터 정합성 검증
   → 행 수 비교: SELECT COUNT(*) 결과 대조
   → 체크섬 비교: MD5(GROUP_CONCAT(id ORDER BY id)) 양쪽 비교
   → 도구: AWS DMS Validation, pt-table-checksum (Percona Toolkit)
   ↓
4. Primary Site에서 테스트 트래픽 처리
   → 내부 QA 트래픽 또는 합성 트래픽(Synthetic Traffic)으로 동작 검증
   → 주문 생성→결제→완료 E2E 흐름 확인
   ↓
5. 점진적 트래픽 전환 (Canary 방식)
   (10% → 30% → 50% → 100%)
   → Route 53 가중치 기반 라우팅(Weighted Routing) 활용
   → 각 단계에서 에러율, 응답시간, 비즈니스 지표 확인 후 다음 단계 진행
   → 이상 발견 시 즉시 DR Site로 재전환 (롤백)
   ↓
6. DR Site를 다시 Standby로 축소
   → Pod 수 축소, 인스턴스 타입 다운사이징
   → 복제 방향 원래대로 설정 (Primary → DR)
   ↓
7. 모니터링 강화 및 안정화 확인
   → 최소 24시간 에러율, 레이턴시, DB 복제 지연 집중 모니터링
```

### Failback 주의사항

| 주의사항 | 설명 |
|---------|------|
| 데이터 충돌 | 양쪽에서 동일 레코드 변경 시 충돌 해결 전략 필요. 예: 주문 #1234가 DR Site에서 "배송 완료"로 변경되었는데 Primary 복구 후 "처리 중" 상태가 남아 있는 경우 |
| 점진적 전환 | Big Bang 전환(한 번에 100% 전환)은 위험. Canary/Blue-Green 방식 권장 |
| 롤백 계획 | Failback 실패 시 DR Site로 재전환할 수 있어야 함. Failback 자체의 DR 계획이 필요 |
| 시간대 선택 | 트래픽이 낮은 시간대(새벽)에 실행. 한국 서비스 기준 새벽 2~5시 권장 |

---

## 6. Failover 테스트 자동화

### 왜 자동화된 테스트가 필요한가?

Failover 절차를 문서화해 놓아도 실제 장애 시 작동하지 않는 경우가 많다. AWS FIS(Fault Injection Simulator)는 **실제 AWS 리소스에 장애를 주입하여 Failover가 올바르게 동작하는지 검증**하는 관리형 서비스다.

```bash
# AWS FIS (Fault Injection Simulator) 예시
aws fis create-experiment-template \
  --description "AZ Failover Test" \
  --actions '{
    "stopInstances": {
      "actionId": "aws:ec2:stop-instances",
      "targets": {"Instances": "primaryInstances"},
      "parameters": {"startAfter": "PT5M"}
    }
  }' \
  --stop-conditions '[{"source":"none"}]'
```

> Failover는 자동화하되, Failback은 데이터 검증 후 수동/반자동으로 실행하는 것이 안전하다.

---

## 실무 팁

- Route 53 Health Check의 **Fast Interval(10초)**은 Standard(30초) 대비 추가 비용이 발생하지만, 장애 감지 시간을 30초에서 10초로 단축할 수 있어 미션 크리티컬 서비스에 권장된다.
- Aurora Failover 시 애플리케이션의 **DNS 캐싱**이 문제가 될 수 있다. JVM의 기본 DNS TTL이 영구 캐싱으로 설정된 경우 `networkaddress.cache.ttl=1`로 변경해야 한다. 그렇지 않으면 Failover 후에도 애플리케이션이 구 IP로 계속 요청을 보낸다.
- Global Accelerator를 사용하면 DNS TTL에 의존하지 않고 수 초 내 트래픽을 전환할 수 있다. Anycast IP 기반이므로 클라이언트의 DNS 캐시와 무관하게 네트워크 레벨에서 라우팅이 변경된다.
- Failback 시 "데이터 드리프트(Data Drift)" 검증 도구를 반드시 사용한다. 데이터 드리프트란 Primary와 DR Site 간 데이터 차이가 시간이 지남에 따라 누적되는 현상이다. AWS DMS Validation, pt-table-checksum(Percona Toolkit) 등으로 행 단위 비교가 가능하다.

---

## 참고문헌

- [Amazon Route 53 Health Check 구성](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/health-checks-creating.html)
- [Aurora Failover 동작 방식](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Concepts.AuroraHighAvailability.html)
- [AWS Global Accelerator를 활용한 장애조치](https://docs.aws.amazon.com/global-accelerator/latest/dg/introduction-how-it-works.html)
- [Azure Traffic Manager 장애조치 라우팅](https://learn.microsoft.com/ko-kr/azure/traffic-manager/traffic-manager-routing-methods#priority-traffic-routing-method)
- [Google Cloud Load Balancing Failover Policy](https://cloud.google.com/load-balancing/docs/l7-internal/setting-up-failover)
- [Delta Airlines 데이터 센터 장애 사례 (2016)](https://www.reuters.com/article/us-delta-air-operations-idUSKCN10J1FC)
