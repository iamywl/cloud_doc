# EC2 기본 개념

## 등장 배경

클라우드 컴퓨팅 이전에는 서버를 운영하려면 물리 하드웨어를 직접 구매하고 데이터센터에 설치해야 했다. 서버 한 대를 조달하는 데 수 주에서 수 개월이 소요되었고, 트래픽이 감소해도 구매한 하드웨어 비용은 회수할 수 없었다. 2006년 AWS는 이 문제를 해결하기 위해 EC2(Elastic Compute Cloud)를 출시했다. EC2는 가상 서버를 수 분 내에 생성하고, 사용한 시간만큼만 비용을 지불하며, 필요 없으면 즉시 삭제할 수 있는 서비스다. "Elastic"이라는 이름은 수요에 따라 컴퓨팅 자원을 탄력적으로 늘리고 줄일 수 있다는 의미에서 붙여졌다.

---

## 1. 왜 인스턴스 유형이 다양한가?

워크로드마다 CPU, 메모리, 네트워크, 스토리지에 대한 요구 비율이 다르다. 웹 서버는 CPU와 메모리를 균형 있게 사용하지만, 인메모리 데이터베이스는 메모리를, 영상 인코딩은 CPU를 집중적으로 사용한다. AWS는 이러한 다양한 요구를 최적 비용으로 충족시키기 위해 인스턴스를 패밀리(family)로 분류하여 제공한다.

### 네이밍 규칙

인스턴스 타입 이름은 패밀리, 세대, 추가 속성, 크기 4가지 요소로 구성된다.

```
m7g.2xlarge
│││  └── 크기 (nano, micro, small, medium, large, xlarge, 2xlarge, ... metal)
││└── 추가 속성 (g=Graviton, a=AMD, i=Intel, n=네트워크강화, d=로컬NVMe)
│└── 세대 (숫자가 클수록 최신, 성능/가성비 향상)
└── 패밀리 (워크로드 유형)
```

### 패밀리별 특성

| 패밀리 | 시리즈 | vCPU:메모리 비율 | 핵심 워크로드 |
|--------|--------|-----------|-------------|
| **범용** | M, T | 1:4 | 웹서버, 소규모 DB, 개발환경 |
| **컴퓨팅 최적화** | C | 1:2 | 배치 처리, 과학 연산, 인코딩 |
| **메모리 최적화** | R, X | 1:8~1:16 | 인메모리 DB, SAP HANA |
| **스토리지 최적화** | I, D | 고속 NVMe/HDD | NoSQL, DW, 분산 파일시스템 |
| **가속 컴퓨팅** | P, G, Inf, Trn | GPU/칩 탑재 | ML 학습, 추론, 렌더링 |

vCPU:메모리 비율은 해당 패밀리에서 vCPU 1개당 할당되는 메모리(GiB) 양을 의미한다. 예를 들어 1:4는 vCPU 4개 인스턴스에 메모리 16GiB가 할당된다는 뜻이다.

### T 시리즈 CPU 크레딧 — 왜 존재하는가?

많은 워크로드(개발 서버, 소규모 웹앱 등)는 대부분의 시간 동안 CPU를 10~20%만 사용하고, 간헐적으로 높은 CPU가 필요하다. 이런 워크로드에 M 시리즈를 배정하면 남는 CPU 자원만큼 비용이 낭비된다. T 시리즈는 **낮은 평균 사용률 워크로드의 비용을 최적화하기 위해** 설계되었다. 평소에는 저렴한 기본 성능(베이스라인)을 제공하고, 필요한 순간에만 크레딧을 소비하여 100%까지 버스트(burst, 일시적으로 성능을 높이는 동작)하는 구조다.

```
CPU 크레딧 메커니즘 (t3.medium 기준):

  베이스라인: 20% CPU (vCPU 2개 중 합산 20%를 기본 성능으로 보장)
  크레딧 축적: CPU 사용률 < 20% → 시간당 24 크레딧 축적 (1 크레딧 = 1 vCPU × 100% × 1분)
  버스트:     CPU 사용률 > 20% → 축적된 크레딧을 소비하여 최대 100%까지 사용
  
  Standard 모드:  크레딧이 0이 되면 → CPU가 20%로 제한됨
  Unlimited 모드: 크레딧이 0이 되어도 → 추가 과금으로 버스트 유지
                  (vCPU-시간당 $0.05 추가 — AWS EC2 T3 요금 페이지 기준, us-east-1)

  주의: Unlimited 모드에서 지속적으로 버스트하면 m5보다 비쌀 수 있음
  → CloudWatch의 CPUCreditBalance 지표를 모니터링하여, 크레딧이 지속적으로 감소하면
    M 시리즈 전환을 검토한다
```

---

## 2. AMI (Amazon Machine Image)

### 왜 AMI가 필요한가?

EC2 인스턴스를 생성할 때마다 OS를 설치하고, 소프트웨어를 구성하고, 보안 패치를 적용하면 시간이 오래 걸리고 인스턴스마다 설정 차이가 발생할 수 있다. AMI는 이 문제를 해결하는 **부팅 이미지 템플릿**으로, OS + 소프트웨어 + 설정을 하나의 스냅샷으로 패키징하여 동일한 환경의 인스턴스를 수 분 내에 반복 생성할 수 있게 한다.

```
AMI 구성:
  ├─ 루트 볼륨 스냅샷 (OS + 설치된 소프트웨어의 디스크 이미지)
  ├─ 시작 권한 (공개 / 비공개 / 특정 계정에만 허용)
  └─ 블록 디바이스 매핑 (추가 EBS 볼륨 정의 — 인스턴스 시작 시 자동 연결)
```

### Golden AMI 전략

Golden AMI는 조직의 보안/운영 표준을 사전에 반영한 "표준 이미지"다. 모든 인스턴스를 이 이미지에서 시작하면 보안 수준이 일관되고, 인스턴스 부팅 시 추가 설정 시간이 줄어든다.

```
Golden AMI 파이프라인:
  [Packer 템플릿] → [기본 AMI 시작]
       ↓
  [보안 패치] → [에이전트 설치] → [하드닝]
       ↓
  [Inspector 스캔] → [CIS 벤치마크 테스트]
       ↓
  [AMI 등록 + 태그] → [Launch Template 업데이트]
       ↓
  [이전 AMI Deprecate]

포함 항목:
  - 최신 보안 패치 OS
  - CloudWatch Agent (메트릭/로그 수집 에이전트), SSM Agent (원격 관리 에이전트)
  - 보안 에이전트 (EDR — Endpoint Detection and Response, 엔드포인트 위협 탐지/대응 소프트웨어)
  - CIS 하드닝 설정 (CIS Benchmarks — 미국 인터넷 보안 센터가 정의한 보안 구성 표준)
  - 주기: 월 1회 이상 재빌드

Packer: HashiCorp가 만든 오픈소스 이미지 빌드 자동화 도구
Inspector: AWS의 자동 취약점 스캐닝 서비스
```

---

## 3. EBS (Elastic Block Store)

### 왜 EBS가 필요한가?

EC2 인스턴스는 가상 머신이므로 물리 디스크가 직접 연결되어 있지 않다. EBS는 네트워크를 통해 EC2에 연결되는 **블록 스토리지 서비스**로, 인스턴스를 중지하거나 종료해도 데이터가 유지된다. 블록 스토리지(block storage)란 데이터를 고정 크기 블록 단위로 읽고 쓰는 저장 방식으로, OS 부팅 볼륨이나 데이터베이스 파일 저장에 적합하다.

### 볼륨 유형 비교

| 유형 | 카테고리 | 최대 IOPS | 최대 처리량 | 주요 용도 |
|------|---------|-----------|-----------|----------|
| **gp3** | 범용 SSD | 16,000 | 1,000 MB/s | 대부분 워크로드 (기본 권장) |
| **io2 Block Express** | 프로비저닝 SSD | 256,000 | 4,000 MB/s | 고성능 DB |
| **st1** | 처리량 HDD | 500 | 500 MB/s | 빅데이터, 로그 |
| **sc1** | 콜드 HDD | 250 | 250 MB/s | 아카이브 |

IOPS(Input/Output Operations Per Second)는 초당 읽기/쓰기 작업 횟수를 의미하며, 데이터베이스처럼 작은 데이터를 빈번하게 읽고 쓰는 워크로드에서 중요한 성능 지표다. 처리량(throughput)은 초당 전송할 수 있는 데이터 양(MB/s)으로, 대용량 파일을 순차적으로 읽는 워크로드에서 중요하다.

### gp3 vs gp2 — 어떻게 비용이 줄어드는가?

gp2는 IOPS가 볼륨 크기에 종속되어 있어, 높은 IOPS가 필요하면 불필요하게 큰 볼륨을 구매해야 했다. gp3는 이 종속성을 분리하여 IOPS와 처리량을 독립적으로 설정할 수 있게 했다.

```
gp2: IOPS = 볼륨 크기(GB) × 3 (최소 100, 최대 16,000)
  → 높은 IOPS 필요 시 큰 볼륨 구매 필수 (용량이 아닌 IOPS 때문에 비용 증가)

gp3: IOPS와 처리량을 볼륨 크기와 독립적으로 설정
  → 기본 3,000 IOPS + 125 MB/s가 무료로 포함
  → 필요 시 추가 IOPS/처리량만 과금
  → AWS 공식 문서 기준 동일 성능에서 최대 20% 저렴
    (출처: AWS EBS 볼륨 유형 비교 페이지)
```

---

## 4. 인스턴스 스토어

EBS와 달리, 인스턴스 스토어(instance store)는 EC2 호스트 서버에 물리적으로 장착된 NVMe SSD/HDD에 직접 접근하는 방식이다. 네트워크를 거치지 않으므로 지연 시간이 극히 낮지만, 인스턴스를 중지하거나 종료하면 **데이터가 영구 삭제**된다.

| 구분 | EBS | 인스턴스 스토어 |
|------|-----|--------------|
| **지속성** | 인스턴스 중지/종료 후 유지 | 인스턴스 중지/종료 시 삭제 |
| **성능** | 네트워크 연결 (좋음) | 물리 디스크 직접 연결 (최고) |
| **용도** | 영구 데이터, 부팅 볼륨 | 임시 데이터, 캐시, 버퍼 |
| **백업** | 스냅샷 지원 | 수동 복제 필요 |

```
인스턴스 스토어 적합 용도:
  - 임시 작업 디렉토리
  - OS 캐시, 스왑
  - 분산 시스템 로컬 캐시 (Kafka, Cassandra — 자체적으로 데이터를 복제하므로 단일 노드 손실에 안전)
  - 고속 I/O 배치 처리의 중간 데이터
```

---

## 5. Placement Group

### 왜 배치 전략이 필요한가?

AWS 데이터센터 내에서 EC2 인스턴스는 기본적으로 여러 물리 랙(rack, 서버를 수십 대 탑재하는 물리적 프레임)에 분산 배치된다. 그러나 HPC(고성능 컴퓨팅)처럼 인스턴스 간 네트워크 지연을 최소화해야 하는 경우나, 반대로 고가용성을 위해 의도적으로 다른 하드웨어에 분산해야 하는 경우가 있다. Placement Group은 이러한 **물리적 배치 전략을 지정**하는 기능이다.

| 유형 | 배치 전략 | 제약 | 사용 사례 |
|------|---------|------|----------|
| **Cluster** | 동일 AZ, 근접 배치 | 단일 AZ, 랙 장애 위험 | HPC, 분산 ML 학습 |
| **Spread** | 서로 다른 HW에 분산 | AZ당 최대 7개 | 고가용성 마스터 노드 |
| **Partition** | 파티션(랙 그룹) 단위 분산 | AZ당 최대 7 파티션 | HDFS, Kafka, Cassandra |

```
Cluster:  [EC2][EC2][EC2][EC2]  ← 동일 랙, 10Gbps+ 네트워크, 인스턴스 간 지연 < 1ms
Spread:   [EC2]  [EC2]  [EC2]  ← 각각 다른 랙, 한 랙 장애 시 다른 인스턴스에 영향 없음
Partition: [EC2,EC2] [EC2,EC2] [EC2,EC2] ← 파티션별 독립 랙, HDFS 등에서 랙 인식 복제에 활용
```

---

## 6. 네트워크 관련

### ENI (Elastic Network Interface)

ENI는 EC2 인스턴스에 연결되는 **가상 네트워크 카드**다. 물리 서버의 NIC(Network Interface Card)에 대응하는 개념으로, IP 주소, 보안 그룹, MAC 주소 등의 네트워크 속성을 보유한다.

```
ENI 속성:
  - Primary Private IP (변경 불가 — 인스턴스 생성 시 할당)
  - Secondary Private IP (추가 가능 — 하나의 인스턴스에 여러 IP 할당)
  - Elastic IP (Public IP 고정 — 인스턴스를 교체해도 동일한 공인 IP 유지)
  - Security Group (최대 5개 — 인바운드/아웃바운드 트래픽 필터링 규칙)
  - MAC 주소 (MAC 기반 라이선스에 활용)
  → 인스턴스 간 ENI 이동 가능: 장애 발생 시 ENI를 대기 인스턴스로 옮겨 IP를 유지한 채 빠르게 전환
```

### Enhanced Networking

기본 ENI는 소프트웨어로 네트워크 패킷을 처리하므로 CPU 오버헤드가 발생한다. Enhanced Networking은 SR-IOV(Single Root I/O Virtualization, 하드웨어 수준에서 NIC를 가상 분할하는 기술)를 사용하여 하이퍼바이저를 우회하고 NIC 하드웨어에 직접 접근한다. 결과적으로 높은 대역폭과 낮은 지연을 달성한다.

| 기술 | 특성 | 사용 사례 |
|------|------|----------|
| **ENA** (Elastic Network Adapter) | 최대 100 Gbps, SR-IOV 기반 | 대부분 최신 인스턴스의 기본 네트워크 |
| **EFA** (Elastic Fabric Adapter) | OS 바이패스 + MPI/NCCL 지원 | HPC, 분산 ML 학습 |

EFA의 "OS 바이패스"란 네트워크 패킷이 리눅스 커널의 TCP/IP 스택을 거치지 않고, 애플리케이션이 NIC 하드웨어에 직접 읽기/쓰기하는 방식이다. 커널 컨텍스트 스위칭과 프로토콜 처리 오버헤드를 제거하여 지연을 수 마이크로초 수준으로 낮춘다. 이는 온프레미스 HPC 환경의 InfiniBand RDMA(Remote Direct Memory Access)와 유사한 원리다. MPI(Message Passing Interface)는 분산 노드 간 메시지를 교환하는 표준 라이브러리이고, NCCL(NVIDIA Collective Communications Library)은 GPU 간 집합 통신을 최적화하는 NVIDIA 라이브러리다.

---

## 7. 인스턴스 메타데이터

인스턴스 메타데이터(instance metadata)는 EC2 인스턴스 내부에서 자기 자신의 정보(인스턴스 ID, IP 주소, IAM Role 자격증명 등)를 HTTP로 조회할 수 있는 서비스다. 인스턴스 내부에서만 접근 가능한 링크 로컬 주소(169.254.169.254)를 사용한다.

```bash
# 인스턴스 메타데이터 조회 (IMDSv2 — 토큰 기반 인증이 추가된 2세대 방식)
TOKEN=$(curl -X PUT "http://169.254.169.254/latest/api/token" \
  -H "X-aws-ec2-metadata-token-ttl-seconds: 21600")

# 인스턴스 ID
curl -H "X-aws-ec2-metadata-token: $TOKEN" \
  http://169.254.169.254/latest/meta-data/instance-id

# IAM Role 자격증명 (임시 Access Key/Secret Key를 자동 발급)
curl -H "X-aws-ec2-metadata-token: $TOKEN" \
  http://169.254.169.254/latest/meta-data/iam/security-credentials/MyRole

# User Data (인스턴스 최초 부팅 시 실행되는 초기화 스크립트)
curl -H "X-aws-ec2-metadata-token: $TOKEN" \
  http://169.254.169.254/latest/user-data

IMDSv2 강제:
  → HttpTokens: required (IMDSv1 비활성화)
  → 이유: IMDSv1은 단순 GET 요청으로 자격증명을 조회할 수 있어,
    SSRF(Server-Side Request Forgery — 서버가 공격자의 의도대로 내부 URL에 요청하는 취약점)
    공격에 노출될 수 있다. IMDSv2는 PUT 요청으로 토큰을 먼저 발급받아야 하므로
    SSRF를 통한 메타데이터 탈취를 차단한다.
```

---

## 실무 팁

- 신규 워크로드는 최신 세대(7세대) + Graviton(g 접미사)을 기본 선택한다. AWS 공식 발표에 따르면 Graviton3 프로세서는 동일 가격의 x86 인스턴스 대비 최대 25% 높은 성능을 제공하며, 동일 성능 기준 약 20% 저렴하다 (출처: AWS re:Invent 2021 발표 및 [AWS Graviton 프로세서 페이지](https://aws.amazon.com/ec2/graviton/))
- gp2 → gp3 마이그레이션은 온라인 볼륨 수정(Elastic Volumes)으로 다운타임 없이 가능하다
- IMDSv2를 계정 수준에서 강제하여 SSRF 공격을 원천 차단한다
- EBS io2 Block Express는 단일 볼륨에서 256,000 IOPS를 지원하며, Oracle/SQL Server 같은 고성능 DB에 적합하다

### 클라우드별 컴퓨팅 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| **VM** | EC2 | Compute Engine | Virtual Machines |
| **블록 스토리지** | EBS | Persistent Disk | Managed Disks |
| **이미지** | AMI | Machine Image | VM Image |
| **배치 그룹** | Placement Group | Sole-Tenant Nodes | Proximity Placement Groups |

---

## 참고문헌 (References)

- [AWS EC2 사용 설명서](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/concepts.html)
- [AWS EBS 볼륨 유형 비교](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volume-types.html)
- [AWS Graviton 프로세서 소개](https://aws.amazon.com/ec2/graviton/)
- [AWS EC2 T3 CPU 크레딧 설명](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-credits-baseline-concepts.html)
- [AWS EFA 사용 설명서](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/efa.html)
- [Google Compute Engine 문서](https://cloud.google.com/compute/docs/instances)
- [Azure Virtual Machines 문서](https://learn.microsoft.com/ko-kr/azure/virtual-machines/overview)
