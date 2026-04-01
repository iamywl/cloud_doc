# 웹 서버 오토스케일링 설계 예제

## 등장 배경

웹 서비스의 트래픽은 시간대별, 요일별, 이벤트별로 크게 변동한다. 전통적인 온프레미스 환경에서는 피크 트래픽에 맞춰 서버를 구매해야 했으므로, 평시에는 대부분의 서버가 유휴 상태로 비용을 낭비했다. 또한 예상치 못한 트래픽 급증(속보, 바이럴 콘텐츠)에는 물리 서버 조달이 불가능하여 서비스 장애가 발생했다. 클라우드 오토스케일링은 **실시간 트래픽에 비례하여 서버 수를 자동 조절**함으로써, 비용과 가용성 사이의 균형을 달성한다. 이 예제에서는 뉴스 포털 서비스를 대상으로 오토스케일링 설계를 구체적으로 다룬다.

---

## 시나리오

일일 방문자 200만 명의 뉴스 포털 서비스를 운영한다. 출퇴근 시간(08~09시, 17~18시)에 트래픽이 평소 5배 급증하며, 속보 발생 시 10배까지 증가한다.

---

## 1. 전체 아키텍처

```
                    [CloudFront (정적 콘텐츠 CDN)]
                          │
                    [Application Load Balancer]
                          │
              ┌───────────┼───────────┐
              │           │           │
         [AZ-a]      [AZ-b]      [AZ-c]
              │           │           │
         ┌────┴────┐ ┌────┴────┐ ┌────┴────┐
         │ ASG     │ │ ASG     │ │ ASG     │
         │ Web x3  │ │ Web x3  │ │ Web x3  │
         └────┬────┘ └────┬────┘ └────┬────┘
              │           │           │
              └───────────┼───────────┘
                          │
              ┌───────────┼───────────┐
              │           │           │
        [ElastiCache] [Aurora]  [S3 (이미지)]
        (Redis 세션)  (Multi-AZ) (정적 파일)
```

CloudFront: AWS의 CDN(Content Delivery Network) 서비스. 전 세계 엣지 로케이션에 정적 콘텐츠를 캐싱하여 사용자에게 가까운 위치에서 응답한다.
ALB(Application Load Balancer): HTTP/HTTPS 트래픽을 여러 대의 EC2 인스턴스에 분산하는 L7 로드밸런서.
AZ(Availability Zone): 동일 리전 내의 물리적으로 분리된 데이터센터 그룹. 3개 AZ에 분산하면 1개 AZ 장애 시에도 나머지 2개가 트래픽을 처리한다.

---

## 2. ASG 구성

### Launch Template

```
AMI: Golden AMI (Nginx + Node.js + 모니터링 에이전트가 사전 설치)
인스턴스 타입:
  Primary: m7g.xlarge (Graviton3, ARM 기반 — x86 대비 약 20% 저렴)
  Fallback: m6i.xlarge (Intel — Graviton 미지원 소프트웨어 대비)
Security Group: Web-SG (ALB-SG에서 포트 8080만 인바운드 허용)
User Data:
  #!/bin/bash
  # 인스턴스 시작 시 최신 애플리케이션 배포
  aws s3 cp s3://deploy-bucket/latest.tar.gz /app/
  cd /app && tar xzf latest.tar.gz
  systemctl start node-app
```

### 용량 설정

```
최소: 6대 (AZ당 2대 — 하나의 AZ 장애 시에도 4대로 서비스 연속성 보장)
최대: 60대 (비용 상한 — 이 이상은 Scale-Out하지 않음)
희망: 9대 (평시 기본 부하)

AZ 분배: AZ-a(3), AZ-b(3), AZ-c(3)
→ 1개 AZ 장애 시에도 2/3 용량(6대) 유지
→ ASG의 AZRebalancing 기능이 AZ 간 인스턴스 수를 자동 균등 분배
```

---

## 3. 스케일링 정책 설계

### 왜 여러 정책을 조합하는가?

뉴스 포털의 트래픽 패턴은 세 가지가 혼합되어 있다:
1. **예측 가능한 패턴**: 출퇴근 시간 급증 → Scheduled/Predictive로 사전 대응
2. **점진적 변동**: 일반적인 트래픽 증감 → Target Tracking으로 자동 조절
3. **예측 불가능한 급증**: 속보 발생 → Step Scaling으로 긴급 확장

### 정책 조합

```
┌─ 기본 ─────────────────────────────────────┐
│ Target Tracking:                            │
│   지표: ALBRequestCountPerTarget            │
│   (타겟당 요청 수 — CPU보다 사용자 경험과    │
│    직접적 상관관계가 높아 웹 서비스에 권장)    │
│   목표: 타겟당 1,000 요청/분                 │
│   → 부하에 따라 자동 조절                     │
└─────────────────────────────────────────────┘

┌─ 예약 ─────────────────────────────────────┐
│ Scheduled Scaling:                          │
│   평일 07:30 → Desired: 18대 (출근 대비)     │
│   평일 10:00 → Desired: 12대 (평시)          │
│   평일 16:30 → Desired: 18대 (퇴근 대비)     │
│   평일 19:00 → Desired: 9대 (야간)           │
│   주말       → Desired: 9대                  │
│   → 출퇴근 30분 전에 사전 확장하여 웜업 시간  │
│     확보                                     │
└─────────────────────────────────────────────┘

┌─ 긴급 ─────────────────────────────────────┐
│ Step Scaling:                               │
│   CPU > 80% → +6대 (속보 대응)              │
│   CPU > 90% → +12대 (긴급 확장)             │
│   → Cooldown: 60초 (빠른 재스케일링 — 속보   │
│     시 지속 급증에 대응하기 위해 짧게 설정)   │
└─────────────────────────────────────────────┘

┌─ 예측 ─────────────────────────────────────┐
│ Predictive Scaling:                         │
│   과거 2주 패턴 학습                         │
│   → 출퇴근 패턴을 ML이 자동 인식             │
│   → Scheduled 대비 요일별 변동까지 반영       │
└─────────────────────────────────────────────┘
```

---

## 4. 헬스체크 설계

헬스체크(health check)는 인스턴스가 정상적으로 서비스를 제공하고 있는지 주기적으로 확인하는 메커니즘이다. 비정상 인스턴스를 빠르게 감지하여 트래픽에서 제거하고, ASG가 새 인스턴스로 교체한다.

```
ALB 헬스체크:
  경로:     /health (전용 헬스체크 엔드포인트)
  간격:     10초 (매 10초마다 GET /health 요청)
  타임아웃:  5초 (5초 내 응답 없으면 실패)
  성공:     2회 연속 200 OK → Healthy 상태로 전환
  실패:     3회 연속 비정상 → Unhealthy → ASG가 해당 인스턴스를 종료하고 새 인스턴스 시작

심층 헬스체크 응답 예시:
  {
    "status": "ok",
    "db": "connected",      // Aurora 연결 상태
    "cache": "connected",   // Redis 연결 상태
    "response_time_ms": 45  // 내부 처리 시간
  }

  → DB/캐시 연결 실패 시 503 반환
  → ALB가 해당 인스턴스를 Target Group에서 제거
  → 단순 ping이 아닌 의존 서비스 상태까지 확인하는 것이 핵심
```

---

## 5. 무상태 설계

오토스케일링 환경에서 인스턴스는 언제든 추가/제거될 수 있으므로, 인스턴스 내부에 상태를 저장하면 데이터 손실이 발생한다. 모든 상태를 외부 저장소에 분리한다.

| 항목 | 저장소 | 이유 |
|------|--------|------|
| 세션 | ElastiCache (Redis) | 인스턴스가 교체되거나, 사용자가 다른 인스턴스로 라우팅되어도 세션 유지 |
| 이미지 | S3 + CloudFront | 인스턴스 로컬 저장 시 종료 시 손실. S3에 저장하고 CloudFront로 캐싱 |
| 로그 | CloudWatch Logs | 인스턴스 종료 후에도 로그 보존. 중앙 수집으로 검색/분석 용이 |
| 설정 | SSM Parameter Store | 환경별 설정을 중앙에서 관리. 인스턴스 부팅 시 최신 설정을 자동 로드 |
| 캐시 | ElastiCache (Redis) | 뉴스 목록/인기 기사를 공유 캐시에 저장. 인스턴스 간 캐시 일관성 유지 |

---

## 6. 비용 최적화

```
비용 구성:

  기본 부하 6대: Reserved Instance (1년, 전체 선납)
    → m7g.xlarge × 6, 37% 할인 적용
    → 항상 6대는 필요하므로 RI로 비용 고정

  피크 대응 최대 54대: On-Demand
    → 실사용 시간만 과금
    → 출퇴근 시간에만 추가되므로 일일 수 시간만 과금

  배치 처리 (인기 기사 분석, 추천 생성):
    → Spot Instance (m7g.xlarge)
    → 최대 90% 할인, 중단 시 재처리

월간 예상 비용 (us-east-1 기준):
  RI 6대:      6 × $0.090/hr × 730hr = $394
  OD 평균 6대: 6 × $0.142/hr × 730hr = $622
  Spot 2대:    2 × $0.014/hr × 200hr = $6
  총:          약 $1,022/월

  (On-Demand 평균 6대는 피크 시간대에 추가되는 인스턴스의 월 평균 환산 값)
```

---

## 7. 속보 대응 시뮬레이션

```
Timeline (속보 발생):

  T+0분:  속보 발생, 트래픽 급증 시작
  T+1분:  CloudWatch 알람 발생: CPU > 80% (1분 평가 주기)
  T+2분:  Step Scaling 트리거: +6대 즉시 요청
  T+3분:  새 인스턴스 Launch (EC2 API 호출 → 인스턴스 시작)
  T+4분:  앱 구동 완료 (User Data 실행 — 최신 코드 배포 + 프로세스 시작)
  T+5분:  ALB 헬스체크 통과 (2회 연속 200 OK) → 트래픽 수신 시작
  T+6분:  CPU 여전히 > 80%이면 Cooldown(60초) 경과 후 추가 +6대

  → 속보 후 ~5분 내에 첫 번째 Scale-Out 완료
  → CloudFront 캐싱이 기사 본문/이미지의 정적 콘텐츠 부하를 흡수
  → 트래픽 감소 후 15분 뒤 Scale-In 시작 (급격한 축소 방지를 위해 지연)
```

---

## 실무 팁

- ALBRequestCountPerTarget 기반 Target Tracking이 CPU 기반보다 웹 서비스에 적합하다. CPU 사용률은 요청 처리 패턴에 따라 실제 사용자 경험과 괴리될 수 있지만, 타겟당 요청 수는 사용자 부하를 직접 반영한다
- Graviton(m7g) 인스턴스는 x86(m6i) 대비 동일 성능에서 약 20% 저렴하므로 Node.js/Python 서비스는 즉시 전환을 권장한다 (출처: AWS Graviton 프로세서 페이지)
- Predictive Scaling은 최소 24시간 메트릭이 필요하며, 주기적 패턴(출퇴근)에 효과적이다. 비주기적 이벤트(속보)에는 Step Scaling이 보완해야 한다
- Scale-In 시 Termination Policy를 OldestInstance로 설정하면 가장 오래된 인스턴스부터 제거되어, 항상 최신 AMI 기반 인스턴스가 유지된다

---

## 참고문헌 (References)

- [AWS Auto Scaling 모범 사례](https://docs.aws.amazon.com/autoscaling/ec2/userguide/auto-scaling-best-practices.html)
- [AWS Predictive Scaling 사용 설명서](https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-predictive-scaling.html)
- [AWS Well-Architected Framework - 성능 효율성 기둥](https://docs.aws.amazon.com/wellarchitected/latest/performance-efficiency-pillar/welcome.html)
- [Google SRE Book - Practical Alerting](https://sre.google/sre-book/practical-alerting/)
