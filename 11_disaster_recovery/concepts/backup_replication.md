# 백업 및 복제 전략

## 등장 배경

데이터 보호의 역사는 컴퓨팅의 역사와 함께한다. 초기에는 테이프에 전체 데이터를 복사하는 풀 백업만 존재했지만, 데이터 규모가 TB, PB 단위로 성장하면서 매일 전체 백업을 수행하는 것은 시간적, 비용적으로 불가능해졌다. 예를 들어 1TB 데이터를 S3에 풀 백업하면 약 15~30분이 소요되지만(네트워크 대역폭 10Gbps 기준), 100TB라면 25~50시간이 걸린다.

이 문제를 해결하기 위해 **증분 백업**(변경된 부분만 백업)과 **차등 백업**(마지막 풀 백업 이후 변경분 백업)이 등장했다. 더 나아가 클라우드 환경에서는 **교차리전 복제**(Cross-Region Replication)로 백업 자체를 물리적으로 분리된 장소에 자동으로 유지하는 방식이 표준이 되었다.

2017년 GitLab 사고는 이 모든 것의 중요성을 보여주는 사례다. 운영 엔지니어가 실수로 프로덕션 DB를 삭제했을 때, 5가지 백업 방법(일반 pg_dump, DB 스냅샷, LVM 스냅샷, Azure 백업, S3 동기화) 중 단 1가지만 부분적으로 작동하여 약 6시간의 데이터(약 5,000개 프로젝트, 5,000개 댓글)를 손실했다.

---

## 1. 백업 유형 비교

### 왜 세 가지 유형이 필요한가?

백업은 **백업 속도(시간)**, **저장 용량(비용)**, **복원 속도(RTO)**의 세 가지 변수 사이의 트레이드오프다. 풀 백업은 복원이 빠르지만 매일 전체를 복사하면 저장 비용이 폭증한다. 증분 백업은 저장 비용이 최소이지만 복원 시 모든 체인을 순서대로 적용해야 한다. 차등 백업은 이 둘의 중간 지점이다.

```
풀 백업 (Full)     증분 백업 (Incremental)    차등 백업 (Differential)

월: [████████]     월: [████████]             월: [████████]
화: [████████]     화: [▲변경분]               화: [▲월 이후 변경]
수: [████████]     수: [▲변경분]               수: [▲▲월 이후 변경]
목: [████████]     목: [▲변경분]               목: [▲▲▲월 이후 변경]

용량: 매우 큼       용량: 작음                  용량: 중간
복원: 빠름          복원: 느림(체인 필요)        복원: 중간(풀+최신 차등)
```

### 복원 과정의 차이가 중요한 이유

- **풀 백업 복원**: 해당 백업 1개만 적용하면 완료. 100GB 기준 약 15~30분.
- **증분 백업 복원**: 풀 백업 + 이후 모든 증분 백업을 순서대로 적용. 월요일 풀 + 화/수/목 증분 3개를 모두 적용해야 목요일 상태로 복원. 중간 체인 1개가 손상되면 이후 모든 데이터를 복원 불가.
- **차등 백업 복원**: 풀 백업 + 최신 차등 백업 1개만 적용. 체인 의존성이 없어 안정적.

| 유형 | 백업 속도 | 저장 용량 | 복원 속도 | 복원 복잡도 |
|------|----------|----------|----------|-----------|
| **풀 백업** | 느림 | 매우 큼 | 빠름 | 낮음 (단일 파일) |
| **증분 백업** | 매우 빠름 | 작음 | 느림 | 높음 (전체 체인 필요) |
| **차등 백업** | 중간 | 중간 | 중간 | 중간 (풀+차등 1개) |

### 실무 권장 조합

```
주간: 풀 백업 (일요일 새벽)
일간: 증분 백업 (매일 새벽)
보관: 30일 보관 후 S3 Glacier로 이동 (Lifecycle 정책)
```

---

## 2. 스냅샷 (Snapshot)

### 왜 백업 대신 스냅샷을 쓰는가?

전통적 백업은 파일 단위로 복사하므로 시간이 오래 걸린다. 스냅샷은 **디스크의 블록 레벨에서 특정 시점의 상태를 캡처**하는 방식으로, Copy-on-Write(CoW) 기법을 사용한다. CoW는 스냅샷 생성 시 실제 데이터를 복사하지 않고 블록 포인터만 기록한 뒤, 이후 해당 블록이 변경될 때만 원본 블록을 보존하는 방식이다. 덕분에 스냅샷 생성이 수 초~수 분이면 완료되고, 저장 공간도 변경된 블록만큼만 추가로 사용한다.

### AWS 주요 스냅샷 서비스

| 서비스 | 대상 | 특징 |
|--------|------|------|
| **EBS Snapshot** | EBS 볼륨 | 증분 방식, S3에 저장, 교차리전 복사 가능 |
| **RDS Snapshot** | RDS 인스턴스 | 자동/수동, 최대 35일 자동 보관 |
| **Aurora Backtrack** | Aurora DB | 시점 복구 (최대 72시간), 스냅샷 없이 DB를 특정 시점으로 되감기 |
| **DynamoDB PITR** | DynamoDB | 연속 백업, 35일 내 임의 시점 복구. PITR(Point-In-Time Recovery)은 특정 초 단위 시점으로 복원할 수 있는 기능이다 |

### EBS 스냅샷 자동화 예시

```python
# AWS Backup 정책 (Terraform)
resource "aws_backup_plan" "daily" {
  name = "daily-backup-plan"

  rule {
    rule_name         = "daily-rule"
    target_vault_name = aws_backup_vault.main.name
    schedule          = "cron(0 3 * * ? *)"  # 매일 03:00 UTC

    lifecycle {
      cold_storage_after = 30   # 30일 후 Cold Storage
      delete_after       = 365  # 365일 후 삭제
    }

    copy_action {
      destination_vault_arn = aws_backup_vault.dr_region.arn  # 교차리전
    }
  }
}
```

---

## 3. 교차리전 복제 (Cross-Region Replication)

### 왜 교차리전 복제가 필요한가?

같은 리전 내 백업만으로는 리전 전체 장애(자연재해, 네트워크 장애, 전력 장애 등)에 대응할 수 없다. 2012년 AWS us-east-1 리전이 대규모 폭풍으로 장애를 겪었을 때, 해당 리전에만 백업을 보관한 기업들은 복구가 불가능했다. 교차리전 복제는 **물리적으로 수백 km 이상 떨어진 다른 리전에 데이터를 자동으로 복제**하여 이 위험을 제거한다.

### S3 Cross-Region Replication (CRR)

```
┌──────────────────┐         ┌──────────────────┐
│  서울 리전 (원본)  │         │  도쿄 리전 (복제본) │
│                  │  CRR    │                  │
│  s3://my-bucket  │────────►│ s3://my-bucket-dr│
│  (버저닝 활성화)   │  비동기  │ (버저닝 활성화)    │
└──────────────────┘         └──────────────────┘
```

### CRR 설정 요구사항

- 원본/대상 버킷 모두 **버저닝 활성화** 필수. 버저닝(Versioning)은 같은 키(파일명)로 새 객체를 업로드해도 이전 버전을 보존하는 S3 기능이다. CRR은 버전 ID를 기반으로 복제 대상을 식별하므로 버저닝이 필수다.
- IAM Role에 복제 권한 부여
- 기존 객체는 자동 복제 안 됨 (S3 Batch Replication 사용)

### 데이터베이스 교차리전 복제

| DB 서비스 | 복제 방식 | 복제 지연 | 리전 수 |
|----------|----------|----------|--------|
| **Aurora Global Database** | 스토리지 레벨 복제 (물리적 블록 단위로 복제하여 논리적 SQL 재생보다 빠름) | < 1초 (AWS 공식 문서 기준, 일반적으로 100ms 미만) | 최대 5개 리전 |
| **DynamoDB Global Tables** | 다중 마스터 복제 (모든 리전에서 읽기/쓰기 가능) | 수 초 | 모든 리전 |
| **RDS Read Replica** | 비동기 논리 복제 (SQL 문 또는 행 변경을 재생) | 수 초~수 분 | 최대 5개 |
| **ElastiCache Global Datastore** | 비동기 복제 | < 1초 | 최대 2개 리전 |

---

## 4. 백업 검증 및 관리

### 3-2-1 백업 원칙

이 원칙은 미국 사진작가 피터 크로(Peter Krogh)가 디지털 자산 관리 저서에서 제안한 것으로, 이후 업계 표준이 되었다.

```
3 : 데이터 사본 최소 3개 유지
    → 원본 1개 + 백업 2개. 1개가 손상되어도 2개가 남으므로 동시 손실 확률이 극히 낮아진다.
2 : 서로 다른 2가지 매체에 저장
    → 예: EBS(디스크) + S3(오브젝트 스토리지). 동일 매체의 공통 장애 모드를 회피한다.
1 : 최소 1개는 오프사이트(다른 리전/지역)에 보관
    → 자연재해, 리전 전체 장애에도 데이터가 살아남는다.
```

### 백업 검증 체크리스트

```
[ ] 백업이 정상적으로 완료되었는가? (성공/실패 알림)
[ ] 백업에서 실제 복원이 가능한가? (월 1회 복원 테스트)
[ ] 복원된 데이터의 무결성이 확인되었는가? (체크섬 검증)
[ ] 백업 보관 정책이 규제 요건을 충족하는가?
[ ] 암호화가 적용되었는가? (저장 시 + 전송 시)
```

---

## 5. 백업 비용 최적화

| 전략 | 설명 | 절감 효과 |
|------|------|----------|
| S3 Lifecycle 정책 | Standard → IA → Glacier 자동 전환. IA(Infrequent Access)는 자주 접근하지 않는 데이터용 저비용 스토리지 클래스다. | 50~80% (AWS 공식 요금 기준: Standard $0.025/GB vs Glacier $0.004/GB, 약 84% 절감) |
| 스냅샷 정리 | 오래된 스냅샷 자동 삭제 | 20~40% |
| 압축/중복제거 | 백업 전 데이터 압축 | 30~60% |
| 선택적 백업 | 핵심 데이터만 백업, 재생성 가능 데이터 제외 | 가변적 |

---

## 6. 클라우드별 백업/복제 서비스 매핑

| 역할 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 중앙 백업 관리 | AWS Backup | Backup and DR Service | Azure Backup |
| 오브젝트 스토리지 복제 | S3 CRR/SRR | Dual-Region / Turbo Replication | Blob GRS/RA-GRS |
| 관계형 DB 복제 | Aurora Global DB, RDS Read Replica | Cloud SQL Cross-Region Replica | SQL Geo-Replication |
| NoSQL 복제 | DynamoDB Global Tables | Firestore Multi-Region | Cosmos DB Multi-Region |
| 콜드 스토리지 | S3 Glacier Deep Archive | Cloud Storage Archive Class | Azure Archive Storage |

### 실무 팁

- S3 Glacier Deep Archive는 복원에 12~48시간이 소요되므로, 빠른 복원이 필요한 백업은 S3 Glacier Instant Retrieval(밀리초 복원)을 사용한다.
- Aurora 자동 백업은 35일까지만 보관 가능하다. 장기 보관이 필요하면 수동 스냅샷(만료 없음)을 별도로 생성한다.
- RDS 스냅샷 교차리전 복사는 암호화 키(KMS)도 대상 리전에 별도로 존재해야 한다. KMS(Key Management Service)는 암호화 키를 생성하고 관리하는 AWS 서비스로, 리전 간 키 공유가 불가능하므로 대상 리전에서 새 키를 생성하거나 멀티리전 키를 사용해야 한다.

---

## 참고문헌

- [AWS Backup 개발자 가이드](https://docs.aws.amazon.com/aws-backup/latest/devguide/whatisbackup.html)
- [Amazon S3 Replication 설정 가이드](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication.html)
- [Aurora Global Database 사용 가이드](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-global-database.html)
- [Google Cloud Backup and DR Service 개요](https://cloud.google.com/backup-disaster-recovery/docs/concepts/overview)
- [Azure Backup 개요](https://learn.microsoft.com/ko-kr/azure/backup/backup-overview)
- [GitLab 데이터베이스 삭제 사고 포스트모템 (2017)](https://about.gitlab.com/blog/2017/02/10/postmortem-of-database-outage-of-january-31/)
