# 인시던트 대응 플레이북 작성 예제

## 등장 배경

장애 대응이 체계화되지 않은 조직에서는, 야간에 알림이 울렸을 때 On-Call 엔지니어가 "무엇부터 확인해야 하는가?"부터 고민해야 했다. 경험이 부족한 엔지니어일수록 당황하여 복구 시간이 길어졌고, 동일한 유형의 장애가 반복되어도 매번 시행착오를 거쳤다.

**플레이북(Playbook)**은 장애 유형별로 **확인 단계 → 긴급 조치 → 에스컬레이션** 절차를 사전에 문서화한 것이다. 야간 On-Call 엔지니어가 처음 보는 장애여도 플레이북을 따라 체계적으로 대응할 수 있다. PagerDuty의 연구에 따르면, 플레이북이 있는 조직의 MTTR(Mean Time to Recovery, 평균 복구 시간)이 없는 조직 대비 40~60% 짧다.

## 시나리오

이커머스 서비스의 주요 장애 유형별 인시던트 대응 플레이북을 작성한다.

## 인시던트 분류 체계

장애를 심각도별로 분류하는 이유는 대응 자원(사람, 시간)을 효율적으로 배분하기 위함이다. 모든 장애를 동일하게 대응하면, 경미한 이슈에 과도한 인력이 투입되거나, 심각한 장애에 인력이 부족해질 수 있다.

| 등급 | 정의 | 예시 | 대응 시간 |
|------|------|------|-----------|
| **SEV-1** | 서비스 완전 다운 또는 데이터 손실 위험 | 전체 API 응답 불가, DB 장애 | 5분 내 대응 시작 |
| **SEV-2** | 핵심 기능 장애 (일부 사용자 영향) | 결제 실패, 로그인 불가 | 15분 내 대응 시작 |
| **SEV-3** | 부분 기능 저하 (대부분 사용자 정상) | 검색 지연, 일부 페이지 에러 | 업무 시간 내 |
| **SEV-4** | 미미한 영향 (서비스 기능은 정상) | UI 깨짐, 비핵심 기능 오류 | 다음 스프린트 |

## 플레이북 1: API 에러율 급증

```markdown
## 알림: HighApiErrorRate (SEV-2)
트리거: HTTP 5xx 비율 > 1% (5분 지속)

### 1단계: 상황 파악 (2분)
- [ ] Grafana 대시보드 확인
      URL: https://grafana.internal/d/api-overview
- [ ] 영향 범위 확인
      - 특정 엔드포인트만인가? 전체인가? (에러율을 endpoint 레이블로 분리)
      - 특정 리전만인가? 글로벌인가? (region 레이블 확인)
- [ ] 최근 배포 확인 (배포 직후 에러 급증이면 배포가 원인일 가능성 높음)
      kubectl rollout history deploy/api -n production

### 2단계: 긴급 조치 (5분)
배포가 원인인 경우:
  kubectl rollout undo deploy/api -n production
  (이전 버전으로 즉시 롤백)

DB 관련 에러인 경우:
  - 슬로우 쿼리 확인: Grafana MySQL 대시보드
  - 커넥션 풀 확인: SHOW PROCESSLIST

외부 의존성(PG사, 외부 API 등)인 경우:
  - Circuit Breaker 상태 확인 (열림 상태면 외부 서비스 장애)
  - Fallback 활성화 검토 (캐시된 데이터로 대체 응답)

### 3단계: 커뮤니케이션 (병행)
- [ ] #incident-YYYYMMDD Slack 채널 생성
- [ ] 상태 페이지 업데이트 ("현재 일부 API 오류 발생, 원인 조사 중")
- [ ] 15분 간격 진행 상황 공유

### 4단계: 에스컬레이션
10분 내 해결 불가 시:
  → 팀 리드 호출: @team-lead (전화)
  → 인시던트 커맨더 지정
```

## 플레이북 2: DB 커넥션 풀 고갈

```markdown
## 알림: DBConnectionPoolExhausted (SEV-1)
트리거: 가용 커넥션 < 5% (3분 지속)

### 왜 SEV-1인가
DB 커넥션 풀이 고갈되면 새로운 쿼리를 실행할 수 없어 전체 서비스가 마비된다.
일반적으로 커넥션 풀 크기는 50~200이며, 모두 사용 중이면 새 요청은 대기 → 타임아웃 → 에러.

### 즉시 확인
- [ ] 활성 커넥션 수: SHOW STATUS LIKE 'Threads_connected'
- [ ] 슬로우 쿼리 (장시간 커넥션을 점유하는 쿼리): SHOW FULL PROCESSLIST
- [ ] 잠금 대기 (다른 트랜잭션을 기다리며 커넥션 점유): 
      SELECT * FROM information_schema.INNODB_LOCK_WAITS

### 긴급 조치
1. 장시간 실행 쿼리 강제 종료
   SELECT id FROM information_schema.PROCESSLIST WHERE time > 60
   KILL <id>
   (60초 이상 실행 중인 쿼리를 종료하여 커넥션 반환)

2. 앱 커넥션 풀 크기 확인
   - 환경변수 DB_POOL_SIZE 확인
   - 필요 시 Pod 재시작 (커넥션 리셋: 기존 커넥션을 모두 끊고 새로 생성)

3. Read Replica 트래픽 분산 확인
   - 읽기 쿼리가 Primary(쓰기 전용)로 가고 있지 않은지 확인
   - 읽기 트래픽이 Primary에 몰리면 커넥션 풀이 빠르게 고갈됨

### 근본 원인 분석 (긴급 조치 후)
- 새 배포로 인한 N+1 쿼리? (루프 내에서 매번 DB 쿼리를 실행하는 패턴)
- 누락된 인덱스? (풀 테이블 스캔으로 쿼리가 수 초 이상 걸림)
- 트래픽 급증? (이벤트/프로모션으로 평소 대비 3배 이상 요청)
```

## 플레이북 3: Pod CrashLoopBackOff

```markdown
## 알림: PodCrashLooping (SEV-2/3)
트리거: Pod 재시작 > 5회/10분

### CrashLoopBackOff란
Pod가 시작 → 충돌 → 재시작을 반복하는 상태. Kubernetes가 재시작 간격을
지수적으로 늘리며(10초, 20초, 40초... 최대 5분) 재시도한다.

### 확인
kubectl describe pod <pod-name> -n <namespace>  (종료 이유, 이벤트 확인)
kubectl logs <pod-name> --previous -n <namespace>  (이전 실행의 로그 확인)

### 일반적 원인과 조치

| 원인 | 확인 방법 | 조치 |
|------|-----------|------|
| OOM Kill (메모리 부족으로 커널이 프로세스 강제 종료) | `Last State: OOMKilled` | 메모리 limit 증가 또는 메모리 누수 수정 |
| 설정 오류 | 로그에서 config/환경변수 에러 | ConfigMap/Secret 값 확인 |
| 헬스체크 실패 (Liveness Probe 타임아웃) | Liveness probe 실패 이벤트 | probe 타임아웃/경로 설정 검토 |
| 의존성 장애 (DB, 외부 서비스 연결 불가) | 연결 실패 로그 | 의존 서비스 상태 확인, 연결 설정 점검 |
| 이미지 문제 | ImagePullBackOff 이벤트 | 이미지 태그, 레지스트리 인증 확인 |
```

## 플레이북 4: 트래픽 급증 대응

```markdown
## 알림: TrafficSpike (SEV-2)
트리거: RPS(초당 요청 수)가 평소 대비 300% 초과

### 1. 정상 트래픽 vs DDoS 판별
- [ ] 트래픽 소스 확인 (IP 분포가 다양하면 정상, 소수 IP에 집중되면 공격)
- [ ] WAF(Web Application Firewall) 로그 확인 (차단된 요청 패턴)
- [ ] 요청 패턴 분석 (동일 경로에 동일 파라미터 반복 = 봇/공격 가능성)

### 2a. 정상 트래픽 (이벤트/프로모션 등)
- [ ] HPA(Horizontal Pod Autoscaler) 스케일아웃 동작 확인
- [ ] 수동 스케일업 (HPA 한계 초과 시)
  kubectl scale deploy/api --replicas=20 -n production
- [ ] CDN 캐시 히트율 확인 (정적 자산이 CDN에서 서빙되고 있는지)
- [ ] DB Read Replica 추가 검토 (읽기 부하 분산)

### 2b. DDoS 공격
- [ ] WAF 규칙 활성화 (Rate Limiting: IP당 초당 요청 수 제한)
- [ ] CloudFront/Shield 방어 활성화 (AWS) 또는 Cloud Armor (GCP)
- [ ] 공격 IP 대역 차단
- [ ] 보안팀 에스컬레이션
```

## On-Call 핸드오프 체크리스트

On-Call 교대 시 인수인계가 누락되면, 진행 중인 인시던트에 대한 맥락이 사라져 대응이 지연된다.

```
교대 시 인수인계 필수 항목:
  [ ] 활성 인시던트 현황 공유 (현재 진행 중인 장애가 있는지)
  [ ] 진행 중인 액션 아이템 전달 (모니터링이 필요한 사항)
  [ ] 알려진 위험 요소 (예: 대규모 배포 예정, 마케팅 이벤트, 인프라 작업)
  [ ] 에스컬레이션 연락처 확인 (팀 리드, DB DBA, 보안팀 등)
  [ ] PagerDuty 일정 전환 확인 (On-Call 당번이 정확히 교체되었는지)
```

## 플레이북 관리 원칙

| 원칙 | 설명 | 왜 중요한가 |
|------|------|------------|
| **최신 유지** | 인시던트 후 플레이북 업데이트 (포스트모템 액션으로 포함) | 오래된 플레이북은 잘못된 명령어/URL을 포함할 수 있음 |
| **정기 훈련** | 분기 1회 Game Day(장애 시뮬레이션)로 플레이북 실행 연습 | 실전에서 처음 읽는 플레이북은 따라하기 어려움 |
| **접근성** | On-Call 엔지니어가 즉시 접근 가능한 위치에 보관 | VPN 필요, 로그인 필요 등 접근 장벽이 있으면 긴급 시 사용 불가 |
| **간결성** | 위기 상황에서 읽을 수 있도록 핵심만 기술. 체크리스트 형식 | 10줄 이상의 긴 문단은 긴급 상황에서 읽히지 않음 |
| **자동화** | 반복되는 조치는 스크립트/도구로 자동화 | 수동 명령어 입력 시 오타 위험, 자동화로 실수 방지 |

## 실무 팁

```
1. 플레이북 작성 원칙
   - 위기 상황에서 읽는 문서임을 기억: 체크리스트 형식 유지
   - 모든 명령어는 복사-붙여넣기 가능하게 작성 (경로, 네임스페이스 포함)
   - 대시보드/런북 링크는 클릭 가능한 URL로 (단축 URL 사용 시 장기 유지 확인)

2. Game Day(장애 훈련) 벤치마크 (Google SRE, Netflix Chaos Engineering 참고)
   - 분기 1회 이상 실시 권장
   - MTTD(감지 시간): 5분 이내 목표
   - MTTR(복구 시간): SEV-1 기준 30분 이내 목표
   - 훈련 후 반드시 플레이북 업데이트 (발견된 개선점 반영)

3. 인시던트 관리 도구 선택 가이드
   - 소규모 팀 (~20명): Slack + Google Docs (무료, 간단)
   - 중규모 팀 (20~100명): PagerDuty + Jira (에스컬레이션 자동화)
   - 대규모 팀 (100명+): Incident.io + Blameless + PagerDuty (포스트모템 자동화, 역할 자동 배정)
```

---

> **관련 자료**: [알림/인시던트 개념](../concepts/alerting_incident.md) | [SRE 프랙티스](../concepts/sre_practices.md)

---

## 참고문헌 (References)

- [PagerDuty Incident Response Guide](https://response.pagerduty.com/)
- [Google SRE Book - Managing Incidents](https://sre.google/sre-book/managing-incidents/)
- [Google SRE Book - Postmortem Culture](https://sre.google/sre-book/postmortem-culture/)
- [Atlassian Incident Management Handbook](https://www.atlassian.com/incident-management/handbook)
- [AWS Well-Architected - Incident Management](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/plan-for-dr.html)
