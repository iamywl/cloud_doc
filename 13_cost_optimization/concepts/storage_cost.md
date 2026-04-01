# 스토리지 비용 최적화

## 등장 배경

클라우드 스토리지의 데이터는 시간이 지남에 따라 계속 누적된다. 로그, 백업, 이미지, 분석 데이터 등이 삭제 없이 쌓이면서 스토리지 비용이 매월 증가하는 것이 일반적이다. 그런데 모든 데이터가 같은 빈도로 접근되지는 않는다. 업로드 직후에는 자주 읽히지만, 30일 후에는 접근이 크게 줄고, 1년 후에는 거의 접근되지 않는 데이터가 대부분이다.

### WHY: 계층형 스토리지(Tiered Storage)가 존재하는 이유

계층형 스토리지의 존재 이유는 **접근 빈도(Access Frequency)와 검색 비용(Retrieval Cost) 사이의 트레이드오프(Trade-off)**에 있다.

스토리지의 물리적 구조에서 이 트레이드오프가 발생한다:
- **자주 접근하는 데이터**: SSD/NVMe 기반 고성능 스토리지에 저장. 읽기 지연시간이 수 밀리초(ms)이지만, 디스크 단가가 높아 저장 비용이 비싸다
- **가끔 접근하는 데이터**: HDD 기반 스토리지에 저장. 읽기 지연시간이 수십 ms이지만, 저장 비용이 낮다
- **거의 접근하지 않는 데이터**: 테이프 스토리지 또는 오프라인 아카이브에 저장. 복원에 수 시간~수십 시간이 소요되지만, 저장 비용이 극히 낮다 (S3 Standard 대비 96% 절감)

AWS S3의 스토리지 클래스는 이 물리적 구조 차이를 추상화한 것이다. 접근 빈도가 낮은 데이터를 저렴한 클래스로 이동하면 저장 비용을 크게 절감할 수 있지만, 해당 데이터를 다시 읽을 때 추가 검색 비용이 발생한다.

## 1. WHAT: S3 스토리지 클래스별 비용

| 클래스 | 저장 비용 (GB/월) | 검색 비용 | 최소 보관 | 적합 데이터 | 물리적 기반 |
|--------|-----------------|----------|----------|------------|-----------|
| S3 Standard | $0.023 | 없음 | 없음 | 자주 접근하는 데이터 | SSD, 3개 AZ 복제 |
| S3 Standard-IA | $0.0125 | $0.01/GB | 30일 | 월 1~2회 접근 | HDD, 3개 AZ 복제 |
| S3 One Zone-IA | $0.01 | $0.01/GB | 30일 | 재생성 가능한 데이터 | HDD, 1개 AZ만 |
| S3 Glacier IR | $0.004 | $0.01/GB | 90일 | 분기 1회 접근 | 아카이브 스토리지 |
| S3 Glacier FR | $0.0036 | 분~시간 | 90일 | 연 1~2회 접근 | 아카이브, 복원 필요 |
| S3 Glacier DA | $0.00099 | 12~48시간 | 180일 | 컴플라이언스 아카이브 | 테이프 수준 오프라인 |

(출처: AWS S3 Pricing, 버지니아 북부 리전 기준)

**비용 차이의 원인**: Standard($0.023)와 Glacier DA($0.00099)의 23배 가격 차이는 물리적 스토리지 미디어(SSD vs 테이프)의 원가 차이, 3-AZ vs 단일 AZ 복제 비용 차이, 즉시 접근 가능한 인덱스 유지 비용 차이에서 발생한다.

## 2. HOW: 라이프사이클 정책

라이프사이클 정책(Lifecycle Policy)은 객체의 생성 시점부터 경과일 수에 따라 자동으로 스토리지 클래스를 전환하거나 삭제하는 규칙이다. 수동으로 관리하면 누락과 지연이 발생하므로 자동화가 필수이다.

```
S3 라이프사이클 정책 예시:

[업로드 (Standard)] — 즉시 접근 가능, 저장 비용 $0.023/GB-월
    │
    ├── 30일 후 → Standard-IA (46% 절감)
    │   → 30일 이내 접근 확률이 높은 데이터는 이미 충분히 활용됨
    │
    ├── 90일 후 → Glacier Instant Retrieval (83% 절감)
    │   → 90일 이후 접근은 드문 경우가 대부분
    │
    ├── 365일 후 → Glacier Deep Archive (96% 절감)
    │   → 1년 이후 접근은 컴플라이언스/감사 목적에 한정
    │
    └── 730일 후 → 삭제
        → 보관 의무 기간 만료 후 삭제

JSON 설정 예시:
{
  "Rules": [{
    "ID": "archive-and-delete",
    "Status": "Enabled",
    "Transitions": [
      {"Days": 30, "StorageClass": "STANDARD_IA"},
      {"Days": 90, "StorageClass": "GLACIER_IR"},
      {"Days": 365, "StorageClass": "DEEP_ARCHIVE"}
    ],
    "Expiration": {"Days": 730}
  }]
}
```

## 3. S3 Intelligent-Tiering

**S3 Intelligent-Tiering**은 객체별 접근 패턴을 자동 모니터링하여 최적 스토리지 계층으로 이동하는 서비스이다. 접근 패턴을 사전에 예측할 수 없는 데이터에 적합하다.

```
Intelligent-Tiering 내부 동작:

AWS 내부적으로 각 객체의 마지막 접근 시간을 추적하는 인덱스를 유지한다.
이 인덱스 유지에 모니터링 비용($0.0025/1000 객체)이 발생한다.

[Frequent Access (기본)] — Standard와 동일 성능/비용
    │ 30일 미접근
    ↓
[Infrequent Access] ← 접근 시 자동 복귀 (검색 비용 없음)
    │ 90일 미접근
    ↓
[Archive Instant Access] ← 접근 시 자동 복귀 (검색 비용 없음)
    │ 180일 미접근 (옵션 활성화 시)
    ↓
[Archive Access] ← 복원 후 접근 (3~5시간)
    │ 730일 미접근 (옵션 활성화 시)
    ↓
[Deep Archive Access] ← 복원 후 접근 (12시간)

비용: 저장 비용(계층별 차등) + 모니터링 비용 ($0.0025/1000 객체)
장점: Glacier 계층까지 검색 비용 없음(Archive 옵션 제외), 접근 패턴 예측 불필요
적합: 접근 패턴이 불규칙하거나 예측 불가능한 데이터
부적합: 소용량 파일(< 128KB)이 대량인 경우 → 모니터링 비용이 저장 비용보다 클 수 있음
```

## 4. EBS 비용 최적화

**EBS(Elastic Block Store)**는 EC2 인스턴스에 연결되는 블록 스토리지(Block Storage, 데이터를 고정 크기 블록 단위로 저장하는 방식)이다.

| 전략 | 절감 효과 | 설명 |
|------|----------|------|
| gp2 → gp3 전환 | 20% | 동일 기본 성능(3,000 IOPS/125 MiB/s)이면서 가격 20% 저렴. gp3는 IOPS와 처리량을 독립적으로 설정 가능 |
| 미사용 볼륨 삭제 | 100% | EC2 종료 시 추가 EBS 볼륨은 자동 삭제되지 않아 Available 상태로 잔존, 과금 지속 |
| 스냅샷 정리 | 가변 | 90일 이상 오래된 스냅샷 삭제. DLM으로 자동 보관 정책 설정 |
| io1 → io2 전환 | 내구성 향상 | 동일 비용, 99.999% 내구성 (io1은 99.8~99.9%) |
| 볼륨 사이즈 축소 | 가변 | 실사용 대비 과잉 할당 정리 (EBS는 축소 불가이므로 새 볼륨 생성 후 데이터 이전 필요) |

```
EBS 스냅샷 비용 관리:

[Amazon Data Lifecycle Manager (DLM)]
    │
    ├── 자동 생성: 매일/매주 스냅샷 생성
    ├── 보관 정책: 최근 7개만 유지 (이전 스냅샷 자동 삭제)
    └── 크로스 리전: DR용 복제 스냅샷 관리

비용 계산 원리:
  스냅샷은 증분(Incremental) 방식으로 저장
  → 첫 스냅샷: 전체 볼륨 크기만큼 저장
  → 이후 스냅샷: 이전 대비 변경된 블록만 추가 저장
  → 비용: $0.05/GB-month (S3 Standard $0.023 대비 약 2배)
  → 변경이 적은 볼륨의 증분 스냅샷은 매우 작음 (수 MB~수백 MB)
```

## 5. 압축과 중복 제거

```
데이터 축소 전략:

1. 압축 (Compression, 알고리즘으로 데이터 크기를 줄이는 기술)
   → S3 업로드 전 gzip/zstd 압축 (60~80% 절감)
     zstd는 gzip 대비 압축 속도가 3~5배 빠르면서 압축률이 유사
   → CloudFront에서 자동 gzip 압축 전송
   → RDS: InnoDB 페이지 압축

2. 중복 제거 (Deduplication, 동일 데이터의 중복 저장을 제거하는 기술)
   → S3: 동일 파일 해시 비교 후 중복 업로드 방지 (앱 레벨 구현)
   → EFS: 파일 수준 중복 제거 미지원 → 앱 레벨 처리
   → 백업: AWS Backup 중복 제거 자동 적용

3. 데이터 포맷 최적화
   → CSV → Parquet/ORC 변환 (80% 절감 + 쿼리 가속)
     Parquet: 열 기반(Columnar) 포맷으로, 필요한 컬럼만 읽어 I/O 감소
   → JSON → Protocol Buffers (50~70% 절감)
     Protocol Buffers: 바이너리 직렬화 포맷으로 텍스트 기반 JSON보다 작음
   → 이미지: WebP/AVIF 변환 (30~50% 절감)
     WebP: JPEG 대비 동일 화질에서 25~35% 작음 (Google 공개 벤치마크 기준)

4. 로그 최적화
   → CloudWatch Logs 보관 기간 설정 (기본값 무기한 → 90일로 변경)
     WHY: CloudWatch Logs는 기본 보관 기간이 "무기한"이므로,
     설정을 변경하지 않으면 데이터가 영구 누적되어 비용이 매월 증가
   → S3 Export 후 Glacier 아카이브
   → 로그 레벨 조정 (DEBUG → INFO, 운영 환경에서 DEBUG 로그는 비용만 증가시킴)
```

## 6. 스토리지 비용 최적화 체크리스트

```
월간 점검 체크리스트:

S3:
  □ Intelligent-Tiering 적용 여부 확인 (접근 패턴 불명확한 버킷)
  □ 라이프사이클 정책 리뷰 (접근 패턴 변화 반영)
  □ 불완전 멀티파트 업로드 정리 (AbortIncompleteMultipartUpload)
    → 멀티파트 업로드가 실패하면 부분 파트가 S3에 잔존하여 과금 지속
  □ 버전 관리 활성 버킷의 이전 버전 정리
    → S3 버전 관리가 활성화된 버킷은 이전 버전도 저장 비용 발생

EBS:
  □ Available 상태 볼륨 삭제 (Trusted Advisor에서 확인 가능)
  □ gp2 → gp3 전환 대상 확인
  □ 오래된 스냅샷 정리 (DLM 보관 정책 설정)

CloudWatch:
  □ 로그 그룹 보관 기간 설정 확인 (기본 무기한 → 90일 권장)
  □ 미사용 로그 그룹 삭제
```

---

> **핵심 정리**: 스토리지 비용 최적화는 **올바른 클래스 선택 + 라이프사이클 자동화 + 데이터 축소**의 3가지 축으로 접근한다. 계층형 스토리지는 "접근 빈도 ↔ 검색 비용"의 트레이드오프를 활용한 것이며, Intelligent-Tiering은 이 트레이드오프를 자동으로 관리해준다.

## 주의사항

```
1. Intelligent-Tiering 모니터링 비용($0.0025/1000 객체)은 소량 파일(< 128KB)에서 오히려 비쌀 수 있음
   → 128KB 미만 파일은 Intelligent-Tiering 대상에서 자동 제외됨
2. Glacier에서 Expedited 복원 비용은 건당 $0.03 + $10/GB → 대량 복원 시 예산 초과 위험
   → 대량 복원은 Bulk 옵션($0.0025/GB, 5~12시간 소요) 사용 권장
3. S3 버전 관리 활성 시 이전 버전도 저장 비용 발생 → 비현재 버전 만료 규칙 필수
4. gp2 → gp3 전환은 온라인으로 가능하지만, 볼륨 수정 후 6시간 대기 필요
   (같은 볼륨을 다시 수정하려면 6시간 쿨다운)
5. 불완전 멀티파트 업로드는 S3 Storage Lens로 확인 가능
```

## 멀티 클라우드 스토리지 서비스 비교

| 항목 | AWS | Azure | GCP |
|------|-----|-------|-----|
| 오브젝트 | S3 | Blob Storage | Cloud Storage |
| 블록 | EBS | Managed Disks | Persistent Disk |
| 파일 | EFS | Azure Files | Filestore |
| 아카이브 | Glacier Deep Archive | Archive Storage | Archive Storage |

## 참고문헌 (References)

- [AWS S3 스토리지 클래스](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html)
- [AWS S3 Intelligent-Tiering](https://docs.aws.amazon.com/AmazonS3/latest/userguide/intelligent-tiering.html)
- [AWS EBS 볼륨 유형](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volume-types.html)
- [Azure Blob Storage 액세스 계층](https://learn.microsoft.com/en-us/azure/storage/blobs/access-tiers-overview)
- [GCP Cloud Storage 클래스](https://cloud.google.com/storage/docs/storage-classes)
- [AWS S3 Pricing](https://aws.amazon.com/s3/pricing/)
