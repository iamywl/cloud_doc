# 블록 스토리지 & 파일 스토리지

## 등장 배경

서버에 직접 연결된 물리 디스크(DAS, Direct Attached Storage)는 해당 서버만 사용할 수 있고, 디스크가 고장 나면 데이터가 손실되며, 용량을 늘리려면 서버를 중단하고 디스크를 교체해야 했다. 클라우드 환경에서는 가상 머신(VM)이 물리 서버를 옮겨 다닐 수 있어야 하므로, 스토리지를 서버와 물리적으로 분리할 필요가 생겼다.

이 요구에서 등장한 것이 **네트워크 블록 스토리지**다. 데이터를 고정 크기의 블록(block, 예: 512B 또는 4KB) 단위로 나누어 네트워크를 통해 읽고 쓴다. VM 입장에서는 로컬 디스크와 동일하게 보이지만, 실제 데이터는 네트워크 너머의 스토리지 클러스터에 저장된다. AWS EBS가 대표적이다.

한편, 여러 서버가 동시에 같은 파일에 접근해야 하는 경우(예: 웹 서버 클러스터의 공유 콘텐츠)에는 블록 스토리지로는 부족하다. 이때 **파일 스토리지**가 필요하다. NFS(Network File System, UNIX/Linux용 네트워크 파일 공유 프로토콜)나 SMB(Server Message Block, Windows용 네트워크 파일 공유 프로토콜)를 통해 여러 서버가 동시에 마운트하여 파일 단위로 읽고 쓸 수 있다. AWS EFS가 대표적이다.

---

## 1. 스토리지 유형 비교

| 구분 | 블록 (EBS) | 파일 (EFS/FSx) | 오브젝트 (S3) |
|------|-----------|---------------|--------------|
| 접근 방식 | 블록 단위 I/O (OS가 파일 시스템을 직접 구성) | 파일 시스템 프로토콜 (NFS/SMB) | HTTP API (REST) |
| 연결 범위 | 단일 EC2 (io2 Multi-Attach 예외) | 다수 EC2 동시 마운트 | 무제한 동시 접근 |
| 지연시간 | 서브밀리초 ~ ms (동일 AZ 네트워크) | ms (AZ 간 네트워크 경유) | ms ~ 수 시간 (스토리지 클래스에 따라) |
| 변경 방식 | 블록 단위 덮어쓰기 (파일 일부만 수정 가능) | 파일 단위 수정 | 객체 전체 교체 (부분 수정 불가) |
| 용도 | OS 부팅, DB, 고성능 I/O | 공유 파일, CMS, ML 학습 | 백업, 미디어, 데이터 레이크 |

## 2. EBS (Elastic Block Store)

### 왜 여러 볼륨 유형이 있는가

워크로드마다 I/O 패턴이 다르다. DB는 작은 블록을 무작위로 읽고 쓰므로 IOPS(초당 I/O 연산 수)가 중요하고, 로그 분석은 큰 블록을 순차적으로 읽으므로 처리량(MB/s)이 중요하다. EBS는 이 두 가지 축에서 최적화된 여러 볼륨 유형을 제공한다.

### 볼륨 유형별 비교

| 유형 | IOPS 최대 | 처리량 최대 | 지연시간 | 용도 |
|------|----------|-----------|---------|------|
| gp3 | 16,000 | 1,000 MB/s | 서브밀리초 | 범용 (비용 대비 최적) |
| gp2 | 16,000 | 250 MB/s | 서브밀리초 | 범용 (레거시) |
| io2 Block Express | 256,000 | 4,000 MB/s | 서브밀리초 | 고성능 DB (Oracle, SAP) |
| st1 | 500 | 500 MB/s | ms | 빅데이터, 로그 (순차 읽기) |
| sc1 | 250 | 250 MB/s | ms | 콜드 데이터 아카이브 |

### gp3 vs gp2 핵심 차이 -- 버스트 크레딧 메커니즘

gp2는 **버스트 크레딧 모델**을 사용한다. 이 메커니즘을 상세히 설명하면:

```
gp2 버스트 크레딧 모델:
  1. 기본 IOPS = 볼륨 크기(GB) × 3 (최소 100 IOPS, 최대 16,000 IOPS)
     - 예: 100GB 볼륨 → 기본 300 IOPS
     - 예: 1TB 볼륨 → 기본 3,000 IOPS

  2. 버스트 한도 = 최대 3,000 IOPS (볼륨 크기 무관)

  3. 크레딧 메커니즘:
     - 초기 크레딧: 5,400,000 I/O (30분간 3,000 IOPS 사용 가능)
     - 크레딧 충전: 기본 IOPS 미만으로 사용 시, 차이만큼 초당 적립
     - 크레딧 소진: 기본 IOPS를 초과하여 사용 시, 초과분만큼 차감
     - 크레딧이 0이 되면 기본 IOPS로 제한 (성능 급락)

  예: 100GB gp2 (기본 300 IOPS)
     → 유휴 시 크레딧 충전, 버스트 시 최대 3,000 IOPS
     → 크레딧 소진 시 300 IOPS로 하락 (10배 성능 저하)
     → 5,334GB 이상이면 기본 IOPS가 16,000이므로 버스트가 불필요

gp3 독립 프로비저닝 모델:
  1. 기본 성능: 3,000 IOPS + 125 MB/s (볼륨 크기 무관)
  2. 추가 성능: IOPS와 처리량을 독립적으로 추가 구매 가능
     - 최대 16,000 IOPS, 최대 1,000 MB/s
  3. 크레딧 개념 없음 → 성능이 예측 가능

→ gp3는 크레딧 소진으로 인한 성능 급락이 없으므로,
  대부분의 워크로드에서 gp3가 비용 효율적이다 (평균 20% 절감, AWS 공식 블로그 기준).
```

### EBS 스냅샷

```
[EBS 볼륨] ──스냅샷──→ [S3에 증분 저장]
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
         다른 AZ로      다른 리전으로   AMI 생성
         복원 가능      복사 가능       (부팅 볼륨)
```

- **증분(Incremental) 백업**: 첫 스냅샷은 전체 볼륨을 저장하고, 이후 스냅샷은 변경된 블록만 저장한다. 내부적으로 S3에 저장되며, 각 스냅샷은 독립적으로 복원 가능하다 (이전 스냅샷을 삭제해도 무방).
- **Fast Snapshot Restore (FSR)**: 스냅샷에서 복원한 볼륨은 보통 첫 접근 시 S3에서 블록을 가져오느라 지연이 발생한다. FSR을 활성화하면 복원 즉시 최대 성능을 제공한다 (AZ당 시간 단위 과금).
- **스냅샷 아카이브**: 90일 이상 보관하는 스냅샷을 아카이브 계층으로 이동하면 75% 비용을 절감한다. 복원 시 24~72시간 소요.
- **Recycle Bin**: 실수로 삭제한 스냅샷을 설정한 보존 기간 동안 복구할 수 있다.

## 3. EFS (Elastic File System)

### 왜 EFS가 필요한가

여러 EC2 인스턴스가 동시에 같은 파일에 접근해야 하는 워크로드(웹 서버 클러스터의 공유 콘텐츠, 머신러닝 학습 데이터 공유 등)에서 EBS는 사용할 수 없다 -- EBS는 기본적으로 단일 EC2에만 연결된다. EFS는 NFS v4.1 프로토콜을 사용하여 수천 개의 EC2 인스턴스가 동시에 마운트할 수 있는 공유 파일 시스템이다.

### 아키텍처와 Multi-AZ 복제 메커니즘

```
┌──────────────────────────────────────┐
│              VPC                      │
│  ┌────────┐  ┌────────┐  ┌────────┐ │
│  │ EC2-1  │  │ EC2-2  │  │ EC2-3  │ │
│  │ (AZ-a) │  │ (AZ-b) │  │ (AZ-c) │ │
│  └───┬────┘  └───┬────┘  └───┬────┘ │
│      │           │           │      │
│  [Mount Target] [Mount Target] [Mount Target]
│      │           │           │      │
│      └──────┬────┴──────┬────┘      │
│             │           │           │
│      [EFS Storage Layer]            │
│      (데이터를 여러 AZ에 자동 복제)    │
└──────────────────────────────────────┘
```

EFS의 Multi-AZ 복제는 다음과 같이 동작한다:

1. 각 AZ에 **마운트 타겟(Mount Target)**이 생성된다. 마운트 타겟은 해당 AZ 서브넷의 ENI(Elastic Network Interface, 가상 네트워크 인터페이스)로, EC2가 NFS 연결을 맺는 접점이다.
2. 클라이언트가 파일을 쓰면, EFS 스토리지 계층이 데이터를 리전 내 여러 AZ에 자동으로 복제한다. AWS는 정확한 복제본 수를 공개하지 않으나, 공식 문서에서 "리전 내 여러 AZ에 중복 저장"이라고 명시하고 있다.
3. 쓰기 요청은 **복제가 완료된 후** 클라이언트에 확인 응답(ack)을 반환한다. 이로 인해 EBS 대비 지연시간이 다소 높다 (EBS: 서브밀리초, EFS: 수 밀리초).
4. 한 AZ가 전체 장애를 겪어도 다른 AZ의 마운트 타겟을 통해 데이터에 접근할 수 있다.

### 스토리지 클래스

| 스토리지 클래스 | 설명 |
|---------------|------|
| Standard | 자주 접근하는 데이터. 3개 이상의 AZ에 저장 |
| IA (Infrequent Access) | 비빈번 접근 (Standard 대비 최대 92% 스토리지 비용 절감, 대신 접근 시 GB당 읽기 비용 발생) |
| Archive | 연간 수회 접근 (Standard 대비 최대 95% 절감) |

- **Lifecycle 정책**: 설정한 기간(예: 30일) 동안 접근되지 않은 파일을 IA/Archive로 자동 전환한다.
- **성능 모드**: General Purpose (지연시간 최적, 대부분의 워크로드 적합) vs Max I/O (처리량 최적, 수천 EC2 동시 접근 시)
- **처리량 모드**: Bursting(파일 시스템 크기에 비례) vs Provisioned(고정 처리량 지정) vs Elastic(워크로드에 따라 자동 확장)

## 4. FSx 패밀리

### 왜 FSx가 별도로 존재하는가

EFS는 NFS 프로토콜만 지원하며, POSIX 호환 파일 시스템을 제공한다. 그러나 Windows 워크로드(Active Directory 통합, SMB 프로토콜)나 HPC/ML 워크로드(Lustre 파일 시스템의 수백 GB/s 처리량)는 EFS로 충족할 수 없다. FSx는 이러한 특수 파일 시스템을 관리형 서비스로 제공한다.

| FSx 유형 | 프로토콜 | 핵심 용도 |
|----------|---------|----------|
| FSx for Windows | SMB | Active Directory 통합, Windows 워크로드 |
| FSx for Lustre | POSIX | HPC, ML 학습, 고처리량 컴퓨팅 |
| FSx for NetApp ONTAP | NFS/SMB/iSCSI | 온프레미스 마이그레이션, 멀티프로토콜 |
| FSx for OpenZFS | NFS | Linux 워크로드, 데이터 압축/복제 |

### FSx for Lustre + S3 연동

```
[S3 버킷] ←── 자동 연동 ──→ [FSx for Lustre]
  (영구 저장)                   (고성능 캐시 계층)
                                    │
                               [컴퓨팅 클러스터]
                               (ML 학습, HPC)
```

- S3 데이터를 자동으로 Lustre에 로드한다 (Lazy Loading -- 첫 접근 시에만 S3에서 가져오므로, 전체 데이터셋을 미리 복사할 필요가 없다).
- 처리 완료 후 결과를 S3로 자동 Export한다.
- 최대 수백 GB/s 처리량을 지원한다 (SSD 기반 Lustre 파일 시스템 기준).

## 5. 선택 가이드

| 요구사항 | 추천 스토리지 | 이유 |
|---------|-------------|------|
| EC2 부팅 디스크 / DB 저장소 | EBS gp3 또는 io2 | 서브밀리초 지연, 블록 단위 I/O |
| 여러 EC2에서 공유 파일 접근 | EFS | NFS 동시 마운트 |
| Windows 파일 공유 | FSx for Windows | SMB + Active Directory |
| ML/HPC 고성능 파일 시스템 | FSx for Lustre | 수백 GB/s 처리량 |
| 대용량 비정형 데이터 저장 | S3 | 무제한 용량, 저비용 |
| 온프레미스 NAS 마이그레이션 | FSx for NetApp ONTAP | NFS/SMB/iSCSI 멀티프로토콜 |

## 6. 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 블록 스토리지 | EBS | Persistent Disk | Managed Disks |
| 공유 파일 (NFS) | EFS | Filestore | Azure Files (NFS) |
| Windows 파일 공유 | FSx for Windows | - | Azure Files (SMB) |
| 고성능 파일 시스템 | FSx for Lustre | - | Azure Managed Lustre |

## 실무 팁

- **gp3 마이그레이션**: 기존 gp2 볼륨은 온라인 상태에서 gp3로 변경 가능하다 (다운타임 없음, AWS 공식 블로그 기준 평균 20% 비용 절감). `aws ec2 modify-volume` API로 볼륨 유형을 변경하면 백그라운드에서 마이그레이션이 진행된다.
- **EBS 최적화 인스턴스**: EC2에서 EBS와의 I/O에 전용 네트워크 대역폭을 할당하는 옵션이다. 이를 사용하지 않으면 일반 네트워크 트래픽과 EBS I/O가 대역폭을 경쟁하여 I/O 성능이 불안정해진다.
- **EFS 비용 관리**: EFS Standard는 GB당 $0.30/월로 EBS gp3($0.08/GB)보다 비싸다. EFS IA + Lifecycle 정책을 조합하면 비빈번 접근 파일을 자동 전환하여 실질 비용을 크게 절감할 수 있다 (AWS 사례에서 접근 빈도가 낮은 파일이 80%인 환경에서 총 비용 85% 절감 보고).

---

## 참고문헌 (References)

- [Amazon EBS 공식 문서](https://docs.aws.amazon.com/ebs/latest/userguide/)
- [Amazon EFS 공식 문서](https://docs.aws.amazon.com/efs/latest/ug/)
- [Amazon FSx 공식 문서](https://docs.aws.amazon.com/fsx/)
- [Google Cloud Persistent Disk 문서](https://cloud.google.com/compute/docs/disks)
- [Azure Managed Disks 문서](https://learn.microsoft.com/en-us/azure/virtual-machines/managed-disks-overview)
- [EBS gp2 버스트 크레딧 상세](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volume-types.html#EBSVolumeTypes_gp2)
- [EFS 성능 가이드](https://docs.aws.amazon.com/efs/latest/ug/performance.html)
