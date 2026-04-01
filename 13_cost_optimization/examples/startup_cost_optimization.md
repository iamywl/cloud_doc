# 스타트업 클라우드 비용 최적화 사례

## 난이도: `중급`

## 등장 배경

스타트업은 빠른 성장에 집중하므로 인프라 효율성보다 개발 속도를 우선시한다. 이는 합리적인 선택이지만, **비용 모니터링 없이 성장하면 매출 성장률보다 클라우드 비용 증가율이 훨씬 높아지는 구조적 문제**가 발생한다.

이 문제가 발생하는 엔지니어링적 원인:
1. **피크 대비 과잉 프로비저닝**: 장애를 두려워하여 "큰 인스턴스 + 많은 대수"를 선택
2. **온디맨드 의존**: RI/SP에 대한 이해 부족 또는 약정에 대한 부담감
3. **좀비 리소스 누적**: 테스트 후 삭제하지 않은 인스턴스, EBS 볼륨, 스냅샷
4. **아키텍처 비용 미고려**: NAT Gateway, 크로스 AZ 트래픽 등 숨겨진 비용을 설계 시 간과

이 사례는 시리즈 A 스타트업이 6개월간 비용이 3배 증가한 상황에서, 체계적 분석과 최적화로 52%를 절감한 과정을 다룬다.

## 1. 시나리오

시리즈 A 스타트업 "FoodDelivery"는 월 AWS 비용이 $15,000에서 6개월간 $45,000으로 급증했다. 매출 성장률(30%)보다 클라우드 비용 증가율(200%)이 훨씬 높아 비용 최적화가 시급하다.

**왜 비용이 매출보다 빠르게 증가했는가**: 매출 30% 성장에 대비하여 EC2를 3대에서 8대로 증가(167% 증가)시키고, 인스턴스 사이즈도 m5.xlarge에서 m5.2xlarge로 업그레이드했다. 또한 NAT Gateway 트래픽, EBS 스냅샷 등 부수적 비용이 리소스 증가에 비례하여 함께 늘었다.

## 2. 현재 아키텍처와 비용 구조

```
현재 아키텍처:

[사용자] → [ALB] → [EC2 x 8대 (m5.2xlarge)]
                         │
              ┌──────────┼──────────┐
              ↓          ↓          ↓
         [RDS Multi-AZ] [ElastiCache] [S3]
         r5.2xlarge     r5.xlarge    이미지 저장
         
         [NAT Gateway x 2] ← 프라이빗 서브넷에서 인터넷/AWS 서비스 접근용
```

| 서비스 | 월 비용 | 비율 | 비용 발생 원인 |
|--------|--------|------|-------------|
| EC2 (8x m5.2xlarge, 온디맨드) | $18,400 | 41% | 과잉 스펙 + 약정 미적용 |
| RDS (r5.2xlarge Multi-AZ) | $8,600 | 19% | 과잉 스펙 + 불필요한 Multi-AZ |
| NAT Gateway | $4,200 | 9% | AWS 서비스 호출이 NAT 경유 |
| ElastiCache | $3,800 | 8% | 과잉 스펙 |
| S3 + 데이터 전송 | $3,500 | 8% | 라이프사이클 미설정 |
| EBS/스냅샷 | $2,800 | 6% | 미사용 볼륨 + 오래된 스냅샷 누적 |
| 기타 (CloudWatch, Route53 등) | $3,700 | 9% | CloudWatch 로그 무기한 보관 |
| **합계** | **$45,000** | **100%** | |

## 3. 분석 결과

```
문제점 발견 (Compute Optimizer + CloudWatch 14일 분석 결과):

1. EC2 과잉 프로비저닝
   → 8대 중 평균 CPU 사용률 25%, 피크 시 55%
     분석: CPU 25%는 적정 범위(40~70%) 이하이므로 다운사이징 대상
     피크 55%라면 한 단계 축소(m5.xlarge, vCPU/메모리 절반)해도 충분한 헤드룸 확보
   → 야간(22~08시) 트래픽이 주간의 10% 수준
     분석: 배달 서비스 특성상 심야 트래픽이 극소 → ASG(Auto Scaling Group) 적용 시
     야간에 2대로 축소 가능

2. RDS 과잉 스펙
   → 평균 CPU 15%, 메모리 사용 40%
   → 개발 DB도 Multi-AZ로 운영 중 (개발 환경에 고가용성은 불필요)

3. NAT Gateway 과다 비용 ($4,200/월의 구성)
   → 시간당 비용: 2개 x $0.045 x 730시간 = $66/월
   → 데이터 처리: 월 90TB x $0.045 = $4,050/월 (비용의 대부분)
   → 원인: S3 접근, CloudWatch Logs 전송 등 AWS 서비스 호출이 NAT를 경유
     이 트래픽은 VPC Endpoint로 전환하면 NAT 경유가 불필요

4. EBS 낭비
   → 미사용 볼륨 12개 (EC2 종료 후 잔존), 90일 이상 스냅샷 200개
   → 전체 gp2, gp3 미전환 (동일 성능에서 20% 절감 가능)

5. S3 비최적화
   → 라이프사이클 정책 없음, 1년 전 이미지도 Standard
     1년 이상 미접근 이미지를 Glacier로 이동 시 96% 절감
```

## 4. 최적화 방안 및 적용

```
최적화 후 아키텍처:

[사용자] → [CloudFront] → [ALB] → [ASG: 2~8대 m6g.xlarge]
                                        │
                             ┌──────────┼──────────┐
                             ↓          ↓          ↓
                        [RDS Multi-AZ] [ElastiCache][S3]
                        r6g.xlarge     r6g.large   + Lifecycle
                        
           [VPC Endpoint: S3, CloudWatch] ← NAT 경유 불필요
```

| 최적화 항목 | 변경 내용 | 월 절감액 | 절감 근거 |
|------------|----------|----------|---------|
| EC2 적정화 + Graviton | m5.2xlarge x8 → m6g.xlarge ASG(2~8) | $12,000 | 사이즈 50% 축소 + ARM 20% 절감 + ASG로 야간 축소 |
| EC2 Savings Plan | 기본 2대에 1년 Compute SP 적용 | $1,800 | 상시 가동 최소 대수에 대해 약정 |
| RDS 적정화 + Graviton | r5.2xlarge → r6g.xlarge | $4,300 | 사이즈 50% 축소 + ARM 20% 절감 |
| NAT → VPC Endpoint | S3/CloudWatch용 Gateway/Interface Endpoint 추가 | $2,800 | NAT 경유 트래픽 70% 감소 |
| EBS 정리 + gp3 전환 | 미사용 볼륨 12개 삭제, gp2→gp3 | $1,200 | 미사용 100% + gp3 전환 20% |
| S3 라이프사이클 | 90일→IA, 365일→Glacier | $800 | IA 46% 절감, Glacier 96% 절감 |
| 스냅샷 정리 | DLM으로 자동 관리, 200개 중 150개 삭제 | $600 | 불필요 스냅샷 비용 제거 |
| **합계** | | **$23,500** | |

## 5. 결과

```
비용 변화:

최적화 전:  $45,000/월
최적화 후:  $21,500/월
절감액:     $23,500/월 (52% 절감)
연간 절감:  $282,000

적용 일정 (리스크가 낮은 항목부터 시작):
  1주차: EBS/스냅샷 정리, VPC Endpoint (즉시 효과, 서비스 영향 없음)
  2주차: gp3 전환, S3 라이프사이클 설정 (온라인 변경 가능)
  3주차: EC2 Graviton 전환, ASG 설정 (스테이징 검증 후 블루/그린 배포)
  4주차: RDS Graviton 전환 (블루/그린 배포, 다운타임 최소화)
  5주차: Savings Plan 구매 (최적화 후 안정된 사용 패턴 확인 후)

WHY Savings Plan을 마지막에 구매하는가:
  → 적정화 전에 SP를 구매하면 과잉 프로비저닝된 인스턴스에 약정하게 됨
  → 적정화 후 2~4주 동안 안정화를 확인한 뒤 최소 사용량을 기준으로 약정해야 함
```

---

> **교훈**: 스타트업은 성장에 집중하느라 비용 관리를 놓치기 쉽다. 월 1회 비용 리뷰를 습관화하고, 가장 큰 비용 항목부터 순서대로 최적화하는 것이 효과적이다. 최적화 순서는 "리스크 낮은 항목(미사용 리소스 삭제) → 아키텍처 변경(VPC Endpoint) → 인스턴스 변경(Graviton) → 약정(SP/RI)" 순서가 안전하다.

## 실무 팁

```
1. 즉시 효과를 내는 항목(미사용 리소스 삭제, VPC Endpoint)부터 착수
2. Savings Plan 구매는 안정화 확인 후 최소 2주 후에 진행
   → 적정화 전에 약정하면 비용 고정화라는 역효과 발생
3. Graviton 전환은 스테이징에서 최소 72시간 부하 테스트 후 블루/그린 배포
4. NAT Gateway 비용은 VPC Flow Logs로 트래픽 소스를 먼저 정확히 파악
   → Flow Logs에서 destination이 S3/CloudWatch 등 AWS 서비스인 트래픽이 대부분이면
     해당 서비스용 VPC Endpoint 추가
5. 비용 최적화 결과를 경영진에게 월간 리포트로 공유 → 지속적 투자 확보
```

## 참고문헌 (References)

- [AWS Startup 비용 최적화 가이드](https://docs.aws.amazon.com/whitepapers/latest/cost-optimization-laying-the-foundation/welcome.html)
- [AWS Well-Architected - Cost Optimization Pillar](https://docs.aws.amazon.com/wellarchitected/latest/cost-optimization-pillar/welcome.html)
- [AWS VPC Endpoints](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints.html)
- [AWS Graviton Getting Started](https://aws.amazon.com/ec2/graviton/)
- [AWS Pricing Calculator](https://calculator.aws/)
