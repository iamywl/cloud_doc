# 로드밸런서 심화

## 1. 로드밸런서란?

### 등장 배경: 왜 로드밸런서가 필요한가?

웹 서비스 초기에는 서버 1대가 모든 요청을 처리했다. 트래픽이 늘어나면 서버를 더 큰 사양으로 교체(수직 확장, Scale-Up)했다. 그런데 이 방식에는 근본적인 한계가 있었다:

1. **단일 장애점(SPOF)**: 서버 1대가 죽으면 서비스 전체가 중단된다.
2. **수직 확장의 물리적 한계**: CPU나 메모리를 무한히 늘릴 수 없다. 일정 수준 이상에서는 비용 대비 성능 향상이 급격히 줄어든다.
3. **유지보수 불가**: 서버를 패치하거나 재시작하려면 서비스를 중단해야 한다.

해결책은 **서버 여러 대에 트래픽을 분산**하는 것(수평 확장, Scale-Out)이다. 그런데 클라이언트가 여러 서버의 IP를 각각 알아야 하고, 어느 서버에 요청을 보낼지 직접 결정해야 하는 문제가 생긴다.

로드밸런서는 클라이언트와 서버 사이에 위치하여, **클라이언트의 요청을 여러 서버에 자동으로 분배**하는 장치다. 클라이언트는 로드밸런서의 주소 하나만 알면 되고, 뒤에 서버가 몇 대인지, 어느 서버가 살아 있는지 알 필요가 없다.

---

## 2. L4 vs L7 로드밸런서

로드밸런서는 OSI 네트워크 모델의 어느 계층에서 동작하느냐에 따라 L4와 L7로 나뉜다.

- **OSI Layer 4 (Transport 계층)**: TCP/UDP 프로토콜이 동작하는 계층이다. IP 주소와 포트 번호까지만 확인할 수 있다.
- **OSI Layer 7 (Application 계층)**: HTTP/HTTPS 같은 애플리케이션 프로토콜이 동작하는 계층이다. URL 경로, HTTP 헤더, 쿠키 등 요청의 내용까지 확인할 수 있다.

| 구분 | L4 (NLB) | L7 (ALB) |
|------|----------|----------|
| **처리 단위** | TCP/UDP 패킷 (IP + Port만 확인) | HTTP 요청 (URL, Header, Cookie 확인) |
| **성능** | 수백만 RPS (패킷을 열어보지 않으므로 빠름) | 수만 RPS (요청 내용을 파싱해야 하므로 상대적으로 느림) |
| **동작 방식** | DSR 가능 | Reverse Proxy |
| **SSL** | TLS Passthrough 가능 (내용을 보지 않고 전달) | SSL Termination (LB에서 복호화) |
| **고정 IP** | Elastic IP 할당 가능 | DNS 이름만 제공 |
| **프로토콜** | TCP, UDP, TLS | HTTP, HTTPS, gRPC, WebSocket |
| **클라이언트 IP** | 보존 (원본 IP 그대로 전달) | X-Forwarded-For 헤더에 기록 |

**DSR(Direct Server Return)**이란? L4 로드밸런서의 동작 방식 중 하나로, 클라이언트의 요청은 로드밸런서를 경유하지만 서버의 응답은 로드밸런서를 거치지 않고 클라이언트에게 직접 전달되는 방식이다. 응답 트래픽이 로드밸런서를 우회하므로, 로드밸런서의 처리 부하가 크게 줄어든다. 특히 응답 크기가 요청보다 훨씬 큰 경우(동영상 스트리밍 등)에 유리하다. AWS NLB는 TCP 모드에서 이와 유사한 방식으로 동작한다.

**Reverse Proxy**란? 클라이언트의 요청을 받아서 백엔드 서버에 대신 전달하고, 서버의 응답을 다시 클라이언트에게 반환하는 방식이다. 요청과 응답 모두 로드밸런서를 경유한다. ALB는 이 방식으로 동작하기 때문에 HTTP 내용을 파싱하고, URL 경로 기반 라우팅 등이 가능하다.

---

## 3. AWS 로드밸런서 유형

### ALB (Application Load Balancer)

ALB는 HTTP/HTTPS 요청의 **내용을 분석하여** 적절한 서버 그룹(Target Group)으로 라우팅한다. 하나의 ALB로 여러 서비스를 호스팅할 수 있다.

```
ALB 라우팅 규칙 예시:

  Host: api.example.com
    Path: /users/*  → Target Group A (User Service)
    Path: /orders/* → Target Group B (Order Service)
    Path: /admin/*  → Target Group C (Admin Service)

  Host: www.example.com
    Path: /*        → Target Group D (Frontend)

  Header: X-Custom = "beta"
    → Target Group E (Beta Service)

  기본 규칙:
    → Target Group F (Default)

규칙 평가 순서:
  → 위에서 아래로 순서대로 평가, 첫 번째 매칭되는 규칙 적용
  → 모든 규칙에 해당하지 않으면 기본 규칙 적용
```

### NLB (Network Load Balancer)

NLB는 TCP/UDP 패킷을 IP와 포트 번호만으로 분배한다. 패킷 내용을 파싱하지 않으므로 처리 속도가 극히 빠르다.

```
NLB 핵심 성능 수치:
  - 지연시간: 수십 µs(마이크로초) 수준 — ALB의 1~5ms 대비 100배 이상 빠름
  - 동시 연결: 수백만 개의 TCP 연결을 동시에 유지
  - 고정 IP: AZ당 1개 Elastic IP 할당 가능
    → 방화벽 허용목록에 고정 IP 등록이 필요한 경우 필수
  - 소스 IP 보존: 클라이언트의 실제 IP가 서버에 그대로 전달됨

사용 사례:
  → 게임 서버 (UDP 프로토콜 지원이 필요)
  → gRPC / HTTP/2 (L4 레벨에서 처리)
  → IoT MQTT 브로커 (수백만 동시 연결)
  → 금융 거래 시스템 (µs 단위 지연이 중요)
```

### CLB (Classic Load Balancer) - 레거시

```
CLB 특징:
  - AWS 초기(2009년)에 출시된 첫 번째 로드밸런서
  - L4 + L7 혼합 지원 (제한적)
  - 단일 Target 유형만 지원
  - 새 프로젝트에서 사용 비권장
  → ALB 또는 NLB로 마이그레이션 권장
  → 2022년 이후 신규 AWS 계정에서는 CLB 생성이 불가
```

---

## 4. 로드밸런싱 알고리즘

로드밸런서가 "다음 요청을 어떤 서버에 보낼 것인가"를 결정하는 방식이다.

| 알고리즘 | 동작 메커니즘 | 적합한 상황 |
|---------|-------------|-----------|
| **라운드 로빈** | 서버 목록을 순서대로 돌아가며 분배. A→B→C→A→B→C | 서버 사양이 동일하고, 요청 처리 시간이 균일할 때 |
| **가중 라운드 로빈** | 서버에 가중치를 부여하여 비례 분배. A(가중치3):B(가중치1)이면 A에 75%, B에 25% | 서버 사양이 다를 때 (예: 신형 서버에 더 많이) |
| **최소 연결(Least Connection)** | 현재 활성 연결 수가 가장 적은 서버에 분배 | 요청마다 처리 시간이 크게 다를 때 (일부 요청은 1초, 일부는 30초) |
| **IP 해시** | 클라이언트 IP의 해시 값으로 서버를 결정. 같은 IP는 항상 같은 서버로 | 세션 유지가 필요하지만 쿠키를 쓸 수 없을 때 |
| **최소 응답시간** | 응답 시간이 가장 빠른 서버에 분배 | 서버 성능이 실시간으로 변동할 때 |
| **Random Two Choice** | 서버 2개를 랜덤으로 고른 뒤, 그 중 활성 연결이 적은 쪽을 선택 | Envoy Proxy의 기본 알고리즘. 라운드 로빈보다 부하 분산이 균등하면서도, 최소 연결 대비 동기화 오버헤드가 적음 |

---

## 5. SSL/TLS Termination

**SSL/TLS**는 네트워크 통신을 암호화하는 프로토콜이다. HTTPS는 HTTP + TLS를 결합한 것이다. 로드밸런서에서 TLS를 처리하는 방식은 3가지가 있다.

```
SSL Termination (ALB에서 처리):
  [클라이언트] ──HTTPS──→ [ALB] ──HTTP──→ [서버]
  동작: ALB가 TLS를 복호화하고, 서버에는 평문 HTTP로 전달
  장점: 서버에서 TLS 연산 부하 제거, 인증서를 ALB에서만 관리
  단점: ALB-서버 구간이 평문 (VPC 내부 통신이므로 일반적으로 수용)

SSL Passthrough (NLB):
  [클라이언트] ──TLS──→ [NLB] ──TLS──→ [서버]
  동작: NLB는 암호화된 패킷을 열어보지 않고 그대로 서버에 전달
  장점: End-to-End 암호화, LB가 데이터를 볼 수 없어 보안 강화
  단점: 서버에서 TLS 처리 부담, L7 라우팅 불가

SSL Re-encryption:
  [클라이언트] ──HTTPS──→ [ALB] ──HTTPS──→ [서버]
  동작: ALB에서 복호화(L7 라우팅 수행) 후, 서버에 다시 HTTPS로 암호화하여 전달
  장점: 전 구간 암호화 + ALB L7 기능 활용
  단점: TLS Handshake가 2번 발생하여 지연 증가
```

### ACM (AWS Certificate Manager) 연동

**ACM**은 AWS가 제공하는 무료 SSL/TLS 인증서 발급 및 관리 서비스다. 인증서 갱신을 자동으로 처리해준다.

```
ACM 인증서 흐름:
  1. ACM에서 SSL/TLS 인증서 발급 (무료)
  2. 도메인 소유권 검증: DNS 검증(Route 53에 CNAME 추가) 또는 이메일 검증
  3. ALB/NLB/CloudFront 리스너에 인증서 연결
  4. 자동 갱신 (만료 60일 전부터 갱신 시도, 관리자 개입 불필요)
```

---

## 6. 헬스체크 설계

로드밸런서가 주기적으로 각 서버에 요청을 보내 "정상 동작 중인지" 확인하는 메커니즘이다. 헬스체크에 실패한 서버에는 트래픽을 보내지 않는다.

```
헬스체크 설정 항목:
  프로토콜: HTTP
  경로:     /health          ← 서버가 이 경로에 대해 200 OK를 반환해야 함
  포트:     8080
  간격:     10초             ← 10초마다 한 번 확인
  타임아웃: 5초              ← 5초 안에 응답이 없으면 실패로 판정
  성공 임계: 2회 연속 성공 → Healthy 상태로 전환
  실패 임계: 3회 연속 실패 → Unhealthy 상태로 전환, 트래픽 수신 중단

심층 헬스체크 (/health 응답 예시):
  {
    "status": "healthy",
    "db": "connected",          ← DB 연결 상태 확인
    "cache": "connected",       ← Redis/Memcached 연결 확인
    "disk_usage": "45%",
    "uptime": "72h"
  }
  → DB나 캐시 연결 실패 시 503 반환
  → 단순 200 OK만 반환하면 서버 프로세스는 살아있지만 DB가 죽은 경우를 감지 못함
```

---

## 7. 고급 기능

### Connection Draining (Deregistration Delay)

서버를 로드밸런서에서 제거할 때(배포, 스케일인 등), 이미 처리 중인 요청을 안전하게 완료시키는 메커니즘이다.

```
서버 제거 시 동작 순서:
  1. Target Group에서 서버를 "Draining" 상태로 전환
  2. 새 요청의 수신을 즉시 중단 (새 요청은 다른 서버로)
  3. 기존 진행 중인 요청은 완료될 때까지 대기 (기본 대기시간: 300초)
  4. 대기시간 초과 시 남은 연결 강제 종료
  → 사용자가 "파일 업로드 중 서버 교체로 업로드 실패" 같은 상황을 방지
```

### Cross-Zone Load Balancing

로드밸런서가 여러 AZ에 걸쳐 있을 때, AZ 간 인스턴스 수가 불균형하면 문제가 생긴다.

```
비활성 시:                    활성 시:
  AZ-a (2대): 50% 트래픽       AZ-a (2대): 각 10% = 20% 트래픽
  AZ-b (8대): 50% 트래픽       AZ-b (8대): 각 10% = 80% 트래픽
  → AZ-a 서버당 25% 부하       → 모든 10대 서버에 10% 균등 분배
  → AZ-b 서버당 6.25% 부하
  → AZ-a에 4배 과부하!

  ALB: 기본 활성 (변경 불가, 추가 비용 없음)
  NLB: 기본 비활성 (활성 시 AZ 간 데이터 전송 비용 $0.01/GB 발생)
```

### Sticky Session (세션 고정)

동일한 사용자의 요청을 항상 같은 서버로 보내는 기능이다. 서버에 세션 데이터를 로컬 저장하는 경우에 필요하다.

```
방법 1: Application Cookie
  ALB가 AWSALBAPP-xxx 쿠키를 응답에 설정
  → 이후 같은 쿠키를 가진 요청은 같은 서버로

방법 2: Duration-based Cookie
  ALB가 AWSALB 쿠키를 설정 (유효기간 지정, 예: 1시간)
  → 유효기간 내 같은 서버로

주의: Sticky Session은 부하 불균형을 유발한다
  → 특정 사용자가 대량 요청을 보내면 해당 서버만 과부하
  → 서버가 죽으면 세션 데이터 손실
  → 권장: Redis, DynamoDB 등 외부 세션 스토어 사용
```

---

## 8. 클라우드별 로드밸런서 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| **L7 LB** | ALB | HTTP(S) Load Balancer | Application Gateway |
| **L4 LB** | NLB | Network Load Balancer (TCP/UDP) | Azure Load Balancer |
| **글로벌 LB** | Global Accelerator | Global External LB | Azure Front Door |
| **내부 LB** | Internal ALB/NLB | Internal LB | Internal LB |

---

## 실무 팁

- ALB 지연시간: 일반적으로 1~5ms 추가, NLB는 ~100µs 추가 ([AWS ELB 문서](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html))
- ALB 처리량: 초당 수만 RPS (트래픽 증가 시 자동 확장, 급증하면 Pre-warming 요청 필요), NLB: 초당 수백만 RPS
- ALB 비용: 시간당 $0.0225 + LCU(Load Balancer Capacity Unit) 과금, NLB: 시간당 $0.0225 + NLCU 과금 ([AWS ELB 요금](https://aws.amazon.com/elasticloadbalancing/pricing/))
- 헬스체크 간격은 10~30초 권장. 너무 짧으면(예: 1초) 헬스체크 트래픽 자체가 서버에 부하
- gRPC 서비스: ALB가 2020년부터 네이티브 gRPC를 지원한다 (이전에는 NLB를 써야 했음)

---

## 참고문헌 (References)

- [AWS Elastic Load Balancing 사용 설명서](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/what-is-load-balancing.html)
- [AWS ALB vs NLB 비교](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html)
- [AWS ELB 요금](https://aws.amazon.com/elasticloadbalancing/pricing/)
- [Google Cloud Load Balancing 문서](https://cloud.google.com/load-balancing/docs/load-balancing-overview)
- [Azure Load Balancer 개요](https://learn.microsoft.com/ko-kr/azure/load-balancer/load-balancer-overview)
- [NGINX 로드밸런싱 알고리즘 가이드](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-load-balancer/)
