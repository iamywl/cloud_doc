# 멀티 AZ VPC 설계 예제

## 시나리오

일일 활성 사용자(DAU) 50만 명의 이커머스 플랫폼을 AWS에 배포한다. 고가용성, 보안, 비용 효율성을 고려한 VPC를 설계한다.

### 등장 배경: 왜 이 설계가 필요한가?

DAU 50만 명의 이커머스는 다음 요구사항이 있다:
1. **고가용성**: 하나의 데이터센터(AZ) 장애 시에도 서비스 중단 없이 운영해야 한다. 결제 실패는 곧 매출 손실이다
2. **보안 계층화**: 웹 서버, 애플리케이션, 데이터베이스를 네트워크 레벨에서 분리하여, 외부 공격이 DB까지 도달하지 못하게 해야 한다
3. **비용 효율성**: NAT Gateway, VPC Endpoint 등의 비용을 최적화해야 한다

이 예제는 이 요구사항을 충족하는 VPC 설계를 단계별로 구성한다.

---

## 1. 전체 아키텍처

```
┌────────────────────── VPC: 10.0.0.0/16 ──────────────────────┐
│                                                               │
│  [Internet Gateway]                                          │
│       │                                                      │
│  ┌────▼───── AZ-a ──────────┐  ┌──── AZ-b ──────────────┐  │
│  │                           │  │                         │  │
│  │  ┌─ Public 10.0.1.0/24 ─┐│  │┌─ Public 10.0.2.0/24 ─┐│  │
│  │  │ ALB                   ││  ││ ALB                   ││  │
│  │  │ NAT Gateway           ││  ││ NAT Gateway           ││  │
│  │  │ Bastion Host          ││  ││                       ││  │
│  │  └───────────────────────┘│  │└───────────────────────┘│  │
│  │                           │  │                         │  │
│  │  ┌─ Private 10.0.11.0/24┐│  │┌─ Private 10.0.12.0/24┐│  │
│  │  │ App Server (ASG)      ││  ││ App Server (ASG)      ││  │
│  │  │ ECS Fargate Tasks     ││  ││ ECS Fargate Tasks     ││  │
│  │  └───────────────────────┘│  │└───────────────────────┘│  │
│  │                           │  │                         │  │
│  │  ┌─ DB 10.0.21.0/24 ────┐│  │┌─ DB 10.0.22.0/24 ────┐│  │
│  │  │ RDS Primary (MySQL)   ││  ││ RDS Standby (Replica) ││  │
│  │  │ ElastiCache Primary   ││  ││ ElastiCache Replica   ││  │
│  │  └───────────────────────┘│  │└───────────────────────┘│  │
│  │                           │  │                         │  │
│  └───────────────────────────┘  └─────────────────────────┘  │
│                                                               │
│  [VPC Endpoints: S3, DynamoDB, ECR, CloudWatch Logs]         │
└───────────────────────────────────────────────────────────────┘
```

**아키텍처 설계 근거:**
- **3계층 서브넷 분리**: Public(외부 노출) → Private(애플리케이션) → DB(완전 격리)로 분리하여, 외부에서 DB에 직접 접근하는 것을 네트워크 수준에서 원천 차단
- **2개 AZ 배치**: AWS SLA 99.99% 가용성을 위해 최소 2개 AZ에 분산. 1개 AZ 전체 장애 시에도 서비스 지속
- **VPC Endpoints**: S3, DynamoDB, ECR, CloudWatch Logs를 Gateway/Interface Endpoint로 연결하여 NAT GW 비용 절감

---

## 2. CIDR 설계

| 서브넷 | CIDR | AZ | 용도 | 사용 가능 IP | 설계 근거 |
|--------|------|----|------|------------|----------|
| Public-a | 10.0.1.0/24 | AZ-a | ALB, NAT GW, Bastion | 251 | ALB, NAT GW는 IP를 적게 사용하므로 /24로 충분 |
| Public-b | 10.0.2.0/24 | AZ-b | ALB, NAT GW | 251 | 동일 |
| Private-a | 10.0.11.0/24 | AZ-a | App 서버, ECS | 251 | ASG 최대 100대 기준 충분. ECS Fargate는 ENI당 IP 1개 |
| Private-b | 10.0.12.0/24 | AZ-b | App 서버, ECS | 251 | 동일 |
| DB-a | 10.0.21.0/24 | AZ-a | RDS, ElastiCache | 251 | RDS/ElastiCache는 IP를 적게 사용 |
| DB-b | 10.0.22.0/24 | AZ-b | RDS, ElastiCache | 251 | 동일 |
| Reserved | 10.0.31.0/24~ | - | 향후 확장용 | - | 새 서비스(ElasticSearch, Kafka 등) 추가를 대비 |

**넘버링 규칙**: 3번째 옥텟으로 용도(1x=Public, 1x=Private, 2x=DB)와 AZ(끝자리 1=AZ-a, 2=AZ-b)를 식별. IP 주소만으로 "이것은 AZ-b의 Private 서브넷"이라고 파악 가능.

---

## 3. Route Table 설계

### Public Subnet Route Table

```
Destination       Target          설명
10.0.0.0/16       local           VPC 내부 통신 (자동 생성)
0.0.0.0/0         igw-xxxxx       인터넷과 양방향 통신 가능

→ 이 Route Table이 연결된 서브넷이 "Public"이 되는 이유:
  0.0.0.0/0 → IGW 라우트로 인터넷에서 직접 접근 가능
```

### Private Subnet Route Table (AZ-a)

```
Destination       Target          설명
10.0.0.0/16       local           VPC 내부 통신
0.0.0.0/0         nat-gw-a        NAT Gateway (AZ-a)를 통해 아웃바운드만 가능
pl-xxxxx          vpce-s3         S3 Gateway Endpoint (NAT GW 우회)

→ Private 서브넷은 인터넷에서 직접 접근 불가
→ 아웃바운드(패치 다운로드 등)만 NAT GW를 통해 가능
→ S3 트래픽은 VPC Endpoint로 직접 전달되어 NAT GW 비용 절감
```

### DB Subnet Route Table

```
Destination       Target          설명
10.0.0.0/16       local           VPC 내부 통신만 가능
(인터넷 라우트 없음 → 완전 격리)

→ DB 서브넷은 인터넷 접근이 아예 불가능
→ VPC 내부(App 서버)에서만 접근 가능
→ RDS 패치는 AWS가 내부적으로 관리하므로 인터넷 접근 불필요
```

---

## 4. Security Group 설계

```
ALB-SG:
  인바운드: 0.0.0.0/0 → TCP 443   (HTTPS — 전 세계에서 접근)
  인바운드: 0.0.0.0/0 → TCP 80    (HTTP — 443으로 리다이렉트용)

App-SG:
  인바운드: ALB-SG → TCP 8080     (ALB에서만 트래픽 수신 — SG 체이닝)
  인바운드: Bastion-SG → TCP 22   (관리자 SSH 접속)

DB-SG:
  인바운드: App-SG → TCP 3306     (MySQL — App 서버에서만 접근)
  인바운드: App-SG → TCP 6379     (Redis — App 서버에서만 접근)

Bastion-SG:
  인바운드: 관리자 IP/32 → TCP 22 (/32: 특정 IP 1개만 허용)

VPC-Endpoint-SG:
  인바운드: 10.0.0.0/16 → TCP 443 (VPC 내부에서만 접근)

SG 체이닝의 효과:
  → 외부 → ALB(443) → App(8080) → DB(3306) 순서로만 접근 가능
  → 외부에서 App이나 DB에 직접 접근하는 것은 네트워크 레벨에서 불가능
```

---

## 5. 비용 최적화 포인트

| 항목 | 최적화 방법 | 절감 효과 | 근거 |
|------|-----------|----------|------|
| NAT GW | VPC Endpoint로 S3/DynamoDB 트래픽 우회 | S3 Endpoint는 무료, NAT GW 데이터 처리비 $0.045/GB 절감 | [AWS VPC 요금](https://aws.amazon.com/vpc/pricing/) |
| NAT GW | AZ별 1개만 배치 (비용 vs 가용성 트레이드오프) | NAT GW 시간당 비용 50% 절감 ($0.045/hr × 2 → 1) | 단, AZ-a NAT GW 장애 시 Private-a 서브넷의 아웃바운드 중단 |
| Bastion | SSM Session Manager로 대체 → Bastion 인스턴스 제거 | EC2 인스턴스 비용 제거 + SSH 포트(22) 노출 제거 | SSM은 IAM 기반 인증 사용 |
| ALB | 트래픽 적으면 단일 ALB + 경로 기반 라우팅 | ALB 시간당 비용 $0.0225 절감 | 서비스별 ALB 대신 Path 기반으로 분기 |

---

## 6. 고가용성 검증

각 장애 시나리오에서 서비스가 계속되는지 검증하는 것이 중요하다.

```
장애 시나리오별 영향 분석:

  AZ-a 전체 장애:
    ALB → AZ-b 인스턴스로 자동 전환 ✅
      (ALB는 Cross-Zone Load Balancing이 기본 활성)
    RDS → Standby(AZ-b)로 자동 Failover ✅
      (Multi-AZ RDS는 자동 DNS 전환, 60~120초 소요)
    ElastiCache → Replica(AZ-b) 승격 ✅
    NAT GW → AZ-b의 NAT GW로 라우팅 전환 필요 ⚠️
      (Route Table 업데이트 필요)

  NAT GW 장애 전환 자동화 (Lambda):
    1. CloudWatch Alarm이 NAT GW 상태 변화를 감지
    2. Lambda 함수 트리거
    3. Lambda가 AWS SDK로 Private-a Route Table의
       0.0.0.0/0 Target을 nat-gw-a에서 nat-gw-b로 변경
       (ec2.replace_route API 호출)
    4. DX/VPN이 아닌 NAT GW는 AZ 간 전환에 Route Table 수정이 필요하므로
       이 자동화가 없으면 수동 개입이 필요

  단일 인스턴스 장애:
    ALB 헬스체크 실패 → Target Group에서 자동 제거 ✅
    ASG → 새 인스턴스 자동 생성 ✅
      (원하는 용량 설정에 따라 자동 복구)
```

---

## 실무 팁

- NAT Gateway는 AZ당 $0.045/hr + 데이터 처리비이므로, 비용 민감 환경에서는 단일 AZ NAT + Lambda 장애 전환 자동화를 고려한다. 월 NAT GW 비용: 2개 AZ × $0.045 × 730시간 = ~$66 + 데이터 처리비
- VPC Endpoint(S3, DynamoDB Gateway)는 무료이므로 반드시 설정하여 NAT 비용을 절감한다
- Bastion Host 대신 AWS SSM Session Manager를 사용하면 인스턴스 비용 + SSH 포트 노출을 제거할 수 있다
- RDS Multi-AZ Failover 시간: 일반적으로 60~120초. 애플리케이션에서 DB 연결 재시도 로직이 필요하다

---

## 참고문헌 (References)

- [AWS VPC 멀티 AZ 아키텍처 모범 사례](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-example-private-subnets-nat.html)
- [AWS Well-Architected Framework - 안정성 기둥](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/welcome.html)
- [AWS NAT Gateway 요금](https://aws.amazon.com/vpc/pricing/)
- [Google Cloud 멀티 존 배포 가이드](https://cloud.google.com/architecture/framework/reliability/design-scale-high-availability)
