# 10. 시나리오 & 실무 (Scenario & Practice) - 문제

> 실무 시나리오 기반의 종합 문제 Q103~Q110입니다.
> 각 문제의 답안을 토글로 확인할 수 있습니다.

---

## Q103. "서비스가 느려요"라는 보고를 받았을 때의 트러블슈팅 절차를 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 체계적 트러블슈팅 절차

```
1. 영향 범위 확인
   → 전체 서비스? 특정 API? 특정 리전/사용자?
   ↓
2. 모니터링 대시보드 확인 (4 Golden Signals)
   → Latency, Traffic, Errors, Saturation
   ↓
3. 인프라 레벨 점검
   → CPU, Memory, Disk I/O, Network 사용률
   ↓
4. 애플리케이션 레벨 (APM)
   → 분산 트레이싱으로 병목 구간 식별
   ↓
5. 데이터베이스 점검
   → 슬로우 쿼리, 커넥션 풀, 락 대기
   ↓
6. 외부 의존성 점검
   → 외부 API, 서드파티 서비스 응답 시간
   ↓
7. 최근 변경 사항 확인
   → 배포 이력, 설정 변경, 인프라 변경
   ↓
8. 긴급 조치
   → 롤백, 스케일 아웃, 캐시 플러시 등
   ↓
9. 포스트모템 작성
   → 타임라인, 근본 원인, 재발 방지 대책
```

### 4 Golden Signals

| Signal | 확인 내용 | 도구 |
|--------|----------|------|
| **Latency** | P50/P95/P99 응답 시간 변화 | APM, CloudWatch |
| **Traffic** | 요청량 급증 여부 | ALB 메트릭, Prometheus |
| **Errors** | 5xx 에러율 증가 여부 | 로그 분석, 에러 트래커 |
| **Saturation** | CPU/메모리/디스크 포화도 | CloudWatch, Grafana |

### 핵심 원칙
- **가설 → 검증 → 반복** 사이클로 접근
- 변경한 것이 없다면 **외부 요인**(트래픽 급증, 의존 서비스 장애)부터 의심
- 최근 배포가 있었다면 **롤백 우선**, 원인 분석은 이후에

**관련 풀이:** [10_scenario 솔루션 - 트러블슈팅 방법론](../solutions/10_scenario.md#1-트러블슈팅-방법론)

</details>

---

## Q104. 월 1억 원의 AWS 비용을 30% 절감하라는 요구를 받았을 때의 접근 방법을 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 비용 최적화 로드맵

```
1. 현황 분석 (1~2주)
   → Cost Explorer, CUR(Cost & Usage Report) 분석
   ↓
2. Right-Sizing (2~4주)
   → 과다 프로비저닝된 인스턴스 식별 및 축소
   ↓
3. 구매 옵션 최적화 (1~2주)
   → Reserved Instance, Savings Plans, Spot Instance 도입
   ↓
4. 스토리지 최적화 (2~3주)
   → S3 Lifecycle, EBS 볼륨 타입 변경, 스냅샷 정리
   ↓
5. 네트워크 비용 절감 (2~4주)
   → VPC Endpoint, NAT Gateway 최적화, 리전 간 전송 최소화
   ↓
6. 서버리스/관리형 전환 (4~8주)
   → Lambda, Fargate, Aurora Serverless 등 도입
   ↓
7. 거버넌스 체계 구축 (지속)
   → 태깅 정책, 비용 알림, 팀별 예산 할당
   ↓
8. 아키텍처 최적화 (지속)
   → 캐싱 강화, 비동기 처리, 멀티 티어 스토리지
```

### 단계별 절감 효과 예시 (월 1억 원 기준)

| 단계 | 절감률 | 절감액 |
|------|--------|--------|
| Right-Sizing | 10~15% | 1,000~1,500만 원 |
| RI/Savings Plans | 10~15% | 1,000~1,500만 원 |
| 스토리지 최적화 | 3~5% | 300~500만 원 |
| 미사용 리소스 정리 | 5~10% | 500~1,000만 원 |
| **합계** | **~30%** | **~3,000만 원** |

### 핵심 도구
- **AWS Cost Explorer**: 비용 추이 및 예측
- **AWS Trusted Advisor**: 유휴 리소스, Right-Sizing 추천
- **AWS Compute Optimizer**: EC2/Lambda 최적 사양 추천

**관련 풀이:** [10_scenario 솔루션 - 비용 최적화 전략](../solutions/10_scenario.md#2-비용-최적화-전략)

</details>

---

## Q105. 초당 10만 요청을 처리하는 API 서버를 설계하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 아키텍처 개요

```
[Client]
   ↓
[CloudFront] ← 정적 콘텐츠 + API 캐싱
   ↓
[ALB] ← L7 로드밸런싱, 경로 기반 라우팅
   ↓
[EKS Cluster] ← HPA로 Pod 자동 확장
   │
   ├─ [Redis Cluster] ← 캐시 히트율 80% 이상 목표
   │
   ├─ [Aurora Read Replica] ← 읽기 분산
   │
   └─ [DynamoDB] ← 고속 Key-Value 조회
```

### 핵심 설계 원칙

| 원칙 | 구현 방법 | 기대 효과 |
|------|----------|----------|
| **캐싱 80%** | CloudFront + Redis로 DB 부하 80% 감소 | 10만 RPS 중 8만은 캐시에서 처리 |
| **비동기 I/O** | Node.js / Go / WebFlux 등 논블로킹 프레임워크 | 스레드당 처리량 극대화 |
| **수평 확장** | EKS HPA + Cluster Autoscaler | 트래픽에 비례한 자동 스케일링 |
| **읽기/쓰기 분리** | CQRS 패턴 + Aurora Read Replica | 쓰기 부하와 읽기 부하 독립 |

### 부하 테스트 전략

```
1단계: 단일 Pod 성능 측정 (k6, Locust)
2단계: 점진적 부하 증가 (Ramp-up)
3단계: 100K RPS 목표 테스트
4단계: 한계 테스트 (Breaking Point)
5단계: 장시간 안정성 테스트 (Soak Test)
```

### 용량 산정 예시
- Pod당 처리량: 2,000 RPS (Go 기반)
- 캐시 히트 후 DB 도달: 20,000 RPS
- 필요 Pod 수: 20,000 / 2,000 = **10개** (여유분 포함 15개)
- Aurora Reader: 3개 (읽기 분산)

**관련 풀이:** [10_scenario 솔루션 - 대용량 트래픽 설계](../solutions/10_scenario.md#3-대용량-트래픽-api-설계)

</details>

---

## Q106. 레거시 모놀리스를 MSA로 전환하는 프로젝트의 로드맵을 작성하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### MSA 전환 로드맵

```
Phase 0: 준비 (1~2개월)
  → 현행 분석, 도메인 바운디드 컨텍스트 식별
  ↓
Phase 1: 기반 구축 (2~3개월)
  → CI/CD, 컨테이너 플랫폼, 서비스 메시 구축
  ↓
Phase 2: 첫 번째 분리 (2~3개월)
  → 영향도 낮은 서비스부터 분리 (Strangler Fig 패턴)
  ↓
Phase 3: 핵심 서비스 분리 (3~6개월)
  → 주문, 결제 등 핵심 도메인 단계적 분리
  ↓
Phase 4: 안정화 및 최적화 (지속)
  → 모놀리스 완전 제거, 운영 성숙도 향상
```

### 각 Phase 상세

| Phase | 핵심 활동 | 산출물 |
|-------|----------|--------|
| **0: 준비** | DDD 이벤트 스토밍, 의존성 맵 작성 | 바운디드 컨텍스트 맵, 전환 우선순위 |
| **1: 기반** | K8s 클러스터, CI/CD, 모니터링 구축 | 플랫폼 레디 상태 |
| **2: 첫 분리** | 알림, 파일 업로드 등 비핵심 서비스 분리 | Anti-Corruption Layer 검증 |
| **3: 핵심 분리** | 결제, 주문 등 핵심 도메인 분리 | 데이터 분리 완료 |
| **4: 안정화** | 모놀리스 트래픽 0%, 레거시 제거 | MSA 전환 완료 |

### Strangler Fig 패턴

```
[Client] → [API Gateway / Reverse Proxy]
               ├── /api/notifications → New Service (MSA)
               ├── /api/payments     → New Service (MSA)
               └── /api/*            → Legacy Monolith
```

### 핵심 원칙
- **Big Bang 전환 금지**: 점진적 이관만 허용
- **데이터 먼저 분리하지 않기**: API 분리 → 데이터 분리 순서
- **모놀리스와 MSA 공존 기간** 반드시 확보

**관련 풀이:** [10_scenario 솔루션 - MSA 전환 전략](../solutions/10_scenario.md#4-msa-전환-전략)

</details>

---

## Q107. 멀티 클라우드 전략의 장단점과 실현 가능한 구현 방안을 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 장단점 비교

| 구분 | 내용 |
|------|------|
| **장점** | 벤더 종속(Lock-in) 방지, 각 CSP 강점 활용, 가용성 극대화, 협상력 확보 |
| **단점** | 운영 복잡도 2배 이상, 네이티브 서비스 활용 어려움, 인력/비용 증가, 데이터 동기화 난이도 |

### 현실적 구현 방안

```
[추상화 레이어]
  ├── Kubernetes (EKS / GKE / AKS) ← 컴퓨팅 추상화
  ├── Terraform ← IaC 추상화
  ├── Vault ← 시크릿 관리 통합
  └── Prometheus + Grafana ← 모니터링 통합

[운영 모델]
  ├── 주 클라우드 (AWS): 90% 워크로드
  └── 보조 클라우드 (GCP): 10% 특수 워크로드 (ML, BigQuery 등)
```

### 멀티 클라우드 유형

| 유형 | 설명 | 적합 상황 |
|------|------|----------|
| **Active-Active** | 양쪽 모두 프로덕션 트래픽 처리 | 극한의 가용성 요구 |
| **Active-Passive** | 한쪽은 DR 용도 | 규제 요건, DR 필수 |
| **Best-of-Breed** | 워크로드별 최적 CSP 선택 | ML은 GCP, 나머지 AWS |
| **주+보조** | 주 90% + 보조 10% | 가장 현실적 접근 |

### 핵심 고려사항
- 추상화 계층이 많아질수록 **네이티브 서비스의 장점이 희석**됨
- **데이터 거버넌스**가 가장 어려운 문제 (지역별 규제, 전송 비용)
- 진정한 멀티 클라우드보다 **하이브리드 클라우드가 더 현실적**인 경우가 많음

**관련 풀이:** [10_scenario 솔루션 - 멀티 클라우드 전략](../solutions/10_scenario.md#5-멀티-클라우드-전략)

</details>

---

## Q108. 쿠버네티스 클러스터에서 Pod가 CrashLoopBackOff 상태일 때의 디버깅 절차를 설명하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 체계적 디버깅 절차

```
1. kubectl describe pod <pod-name>
   → Events 섹션에서 에러 메시지 확인
   ↓
2. kubectl logs <pod-name> --previous
   → 이전 크래시의 로그 확인
   ↓
3. 리소스 확인 (OOMKilled 여부)
   → describe에서 Last State: OOMKilled 확인
   ↓
4. 설정 확인
   → ConfigMap, Secret 마운트, 환경 변수 누락
   ↓
5. 의존성 확인
   → DB, Redis, 외부 API 등 연결 가능 여부
   ↓
6. 이미지 확인
   → 이미지 태그, Pull 실패 여부 (ImagePullBackOff와 구분)
   ↓
7. Probe 설정 확인
   → Liveness/Readiness Probe 과도하게 민감한 설정
   ↓
8. 권한 확인
   → ServiceAccount, RBAC, SecurityContext
```

### 원인별 대응

| 원인 | 증상 | 해결 방법 |
|------|------|----------|
| **OOMKilled** | Exit Code 137, 메모리 초과 | `resources.limits.memory` 증가 또는 메모리 누수 수정 |
| **설정 오류** | Exit Code 1, 앱 에러 로그 | ConfigMap/Secret 확인, 환경 변수 검증 |
| **의존성 실패** | Connection refused 로그 | Init Container로 의존성 대기, 네트워크 정책 확인 |
| **Probe 실패** | Liveness probe failed 이벤트 | `initialDelaySeconds` 증가, Probe 엔드포인트 점검 |
| **권한 부족** | Permission denied 로그 | SecurityContext, RBAC 설정 확인 |

### 유용한 디버깅 명령어
```bash
# Pod 상태 상세 확인
kubectl describe pod <pod-name> -n <namespace>

# 이전 컨테이너 로그
kubectl logs <pod-name> --previous -n <namespace>

# 실행 중인 컨테이너에 접속
kubectl exec -it <pod-name> -- /bin/sh

# 이벤트 확인
kubectl get events --sort-by='.lastTimestamp' -n <namespace>

# 임시 디버그 컨테이너 (K8s 1.23+)
kubectl debug -it <pod-name> --image=busybox
```

**관련 풀이:** [10_scenario 솔루션 - K8s 디버깅](../solutions/10_scenario.md#6-kubernetes-디버깅)

</details>

---

## Q109. 대규모 서비스의 데이터베이스 스키마 변경(Migration)을 무중단으로 수행하는 방법을 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 무중단 스키마 변경 방법

#### 1. Online DDL 도구 활용

| 도구 | 원리 | 특징 |
|------|------|------|
| **pt-online-schema-change** | 임시 테이블 생성 → 트리거로 동기화 → 스왑 | Percona Toolkit, MySQL 전용 |
| **gh-ost** | 임시 테이블 + binlog 스트림 동기화 → 스왑 | GitHub 개발, 트리거 미사용 |
| **DMS (Database Migration Service)** | CDC 기반 마이그레이션 | AWS 관리형, 이기종 DB 지원 |

#### 2. Expand-Contract 패턴

```
Phase 1: Expand (확장)
  → 새 컬럼 추가 (nullable 또는 default 값)
  → 애플리케이션: 새 컬럼과 기존 컬럼 모두에 쓰기
  ↓
Phase 2: Migrate (데이터 이관)
  → 기존 데이터를 배치로 새 컬럼에 복사
  → 애플리케이션: 새 컬럼에서 읽기 전환
  ↓
Phase 3: Contract (축소)
  → 기존 컬럼 삭제
  → 애플리케이션: 새 컬럼만 사용
```

#### 3. Blue/Green DB 전환

```
[Blue DB] ← 현재 프로덕션
     ↓ 복제
[Green DB] ← 스키마 변경 적용
     ↓ 검증 완료
[Green DB] ← 프로덕션 전환 (DNS/엔드포인트 스위칭)
```

### 핵심 원칙
- **하위 호환성 유지**: 새 스키마가 기존 애플리케이션과 호환되어야 함
- **소규모 단계적 변경**: 하나의 큰 변경 대신 여러 작은 변경으로 분할
- **롤백 계획 필수**: 각 단계에서 이전 상태로 복원 가능해야 함

**관련 풀이:** [10_scenario 솔루션 - 무중단 스키마 변경](../solutions/10_scenario.md#7-무중단-스키마-변경)

</details>

---

## Q110. 클라우드 엔지니어로서 On-Call 대응 시나리오: 새벽 3시에 "결제 실패율 급증" 알림을 받았을 때의 대응을 서술하시오. `고급`

<details>
<summary><b>답안 보기</b></summary>

### 시간대별 대응 절차

```
[00:00] 알림 수신
   ↓
[+1분] 즉시 확인
   → 대시보드 접속, 실패율 수치 확인, 영향 범위 파악
   ↓
[+2분] 긴급도 판단 (Severity 결정)
   → SEV1(전면 장애) / SEV2(부분 장애) / SEV3(경미)
   ↓
[+5분] 원인 분류
   → 내부(배포, 인프라) vs 외부(PG사, 카드사)
   ↓
[+10분] 긴급 조치
   → 롤백, 대체 PG 전환, 서킷 브레이커 활성화
   ↓
[+15분] 커뮤니케이션
   → Slack 전파, 필요시 에스컬레이션, 고객 공지
   ↓
[+30분~] 모니터링
   → 조치 후 정상화 확인, 에러율 추이 관찰
   ↓
[다음 영업일] 포스트모템
   → 타임라인 정리, 근본 원인 분석, 재발 방지 Action Item
```

### Severity별 대응 체계

| Severity | 기준 | 대응 인원 | 목표 복구 시간 |
|----------|------|----------|--------------|
| **SEV1** | 전체 결제 불가 | 전체 On-Call 팀 + 리더 | 30분 이내 |
| **SEV2** | 특정 결제 수단 실패 | 담당 On-Call + 백업 | 1시간 이내 |
| **SEV3** | 간헐적 실패 (< 1%) | 담당 On-Call | 다음 영업일 |

### 원인별 긴급 조치

| 원인 | 판별 방법 | 긴급 조치 |
|------|----------|----------|
| **최근 배포** | 배포 시점과 장애 시점 일치 | 즉시 롤백 |
| **PG사 장애** | PG API 타임아웃/5xx | 대체 PG로 페일오버 |
| **DB 부하** | 커넥션 풀 고갈, 슬로우 쿼리 | 읽기 분리, 쿼리 킬 |
| **인프라 장애** | EC2/Pod 비정상 | 스케일 아웃, 재시작 |

### 커뮤니케이션 템플릿
```
[장애 알림] 결제 실패율 급증
- 시각: 03:00 KST
- 영향: 결제 성공률 95% → 60% 하락
- 원인: 조사 중 (PG사 연동 타임아웃 의심)
- 조치: 대체 PG 전환 진행 중
- 다음 업데이트: 03:30 예정
```

**관련 풀이:** [10_scenario 솔루션 - On-Call 대응](../solutions/10_scenario.md#8-on-call-대응)

</details>
