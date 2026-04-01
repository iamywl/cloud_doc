# 컴퓨팅 고급 문제

> 가상화 기술, HPC, 성능 최적화, 대규모 아키텍처 등 고급 주제를 다루는 문제입니다.

---

## Q1. Bare Metal, VM, Container, Serverless의 격리 수준과 오버헤드를 비교하시오. `고급`

<details>
<summary>답안 보기</summary>

### 왜 여러 수준의 격리가 존재하는가?

격리(isolation)가 강할수록 보안은 높아지지만, 오버헤드(추가 자원 소비)와 시작 시간이 증가한다. 워크로드의 보안 요구사항과 성능/비용 요구사항 사이에서 최적의 균형점을 선택해야 한다.

| 구분 | Bare Metal | VM | Container | Serverless |
|------|-----------|-----|-----------|------------|
| **격리** | 물리적 (최고 — 하드웨어 전체 독점) | OS 수준 (강함 — 하드웨어 가상화로 커널 분리) | 프로세스 (보통 — namespace/cgroup으로 격리) | 함수 (강함 — Firecracker MicroVM 기반) |
| **오버헤드** | 없음 | 높음 (Guest OS가 수백MB 메모리 소비) | 낮음 (호스트 커널 공유) | 중간 (관리형 런타임) |
| **부팅** | 수 분 | 수십 초~분 | 수 초 | 수백ms (Warm Start) |
| **밀도** | 1 앱/서버 | 수십 VM/서버 | 수백 컨테이너/서버 | 이론상 무제한 (서비스형) |
| **관리** | 최고 (HW부터 관리) | 높음 (OS 관리) | 중간 (런타임 관리) | 최저 (코드만 관리) |

namespace: 프로세스에게 독립된 PID, 네트워크, 파일시스템 뷰를 제공하는 Linux 커널 기능
cgroup: 프로세스 그룹의 CPU, 메모리, I/O 사용량을 제한하는 Linux 커널 기능

### 격리 기술 스택

```
강한 격리 ←────────────────────→ 약한 격리
Bare Metal > VM > Firecracker > Kata > gVisor > Container

빠른 시작 ←────────────────────→ 느린 시작
Container > Firecracker > gVisor > Kata > VM > Bare Metal
```

각 기술의 격리 메커니즘:
- **Bare Metal**: 물리 서버 전체를 독점하므로 다른 테넌트와 하드웨어를 공유하지 않음
- **VM (KVM/Xen)**: CPU의 하드웨어 가상화(Intel VT-x/AMD-V)로 커널 수준 격리
- **Firecracker**: KVM 기반 MicroVM이지만 디바이스 모델을 최소화(virtio만)하여 공격 표면을 줄임. <125ms 부팅, <5MB 메모리
- **Kata Containers**: 경량 VM 내에서 컨테이너 실행. VM 수준 격리 + OCI 컨테이너 호환
- **gVisor**: 유저 공간에서 Linux 커널 시스콜(system call)을 가로채는 프록시 커널을 삽입. 호스트 커널과의 직접 접촉을 차단
- **Container (runc)**: namespace + cgroup만으로 격리. 호스트 커널을 공유하므로 커널 취약점 시 탈출 위험

### AWS Firecracker MicroVM

Lambda/Fargate의 기반 기술. VM 수준 격리 + 컨테이너 수준 속도를 동시에 달성한다.
- 부팅: <125ms, 메모리: <5MB/VM, 초당 150+ 생성 가능
- KVM 기반이므로 하드웨어 가상화(VT-x)를 사용하여 VM 수준 격리를 보장
- QEMU의 USB, 그래픽 등 불필요한 기능을 제거하여 경량화

</details>

---

## Q2. AWS Nitro System의 아키텍처와 기존 가상화 대비 이점을 설명하시오. `고급`

<details>
<summary>답안 보기</summary>

### 왜 AWS가 자체 가상화 플랫폼을 만들었는가?

기존 Xen 기반 하이퍼바이저는 네트워킹, 스토리지 I/O, 보안 처리를 모두 호스트 CPU에서 소프트웨어로 수행했다. 이 오버헤드가 호스트 CPU의 상당 부분(최대 30%)을 소비하여, 고객에게 할당할 수 있는 컴퓨팅 자원이 줄어들었다. AWS는 이러한 기능을 **전용 하드웨어 카드(ASIC)로 오프로드**하여 CPU를 거의 100% 고객에게 제공하기 위해 Nitro System을 자체 개발했다.

### Nitro System 아키텍처

```
기존 가상화 (Xen):
  Hypervisor가 네트워크+스토리지+보안 모두 소프트웨어 처리
  → 호스트 CPU 리소스 상당 부분 소비 → 고객 사용 가능 CPU 감소

Nitro System:
  ┌──────────────────────────────┐
  │ 경량 Hypervisor (KVM 기반)    │ ← CPU/메모리 분리만 담당 (최소한의 역할)
  ├──────────────────────────────┤
  │ Nitro Card (네트워크 오프로드) │ ← VPC 네트워킹을 전용 ASIC 칩이 처리
  │ Nitro Card (EBS I/O 오프로드) │ ← EBS 읽기/쓰기를 전용 ASIC 칩이 처리
  │ Nitro Security Chip          │ ← HW 신뢰 루트(root of trust): 부팅 시
  │                               │   펌웨어/소프트웨어 무결성을 검증
  └──────────────────────────────┘

ASIC (Application-Specific Integrated Circuit):
  특정 기능만 수행하도록 설계된 전용 칩. 범용 CPU보다 해당 기능에서
  훨씬 효율적이고 전력 소비가 적다.
```

### Nitro 이점

| 이점 | 설명 |
|------|------|
| **성능** | I/O 처리를 전용 하드웨어로 오프로드하여 거의 Bare Metal 수준의 성능 달성 |
| **보안** | Nitro Security Chip이 부팅 과정의 펌웨어/소프트웨어 무결성을 하드웨어 수준에서 검증. AWS 운영자도 고객 데이터에 접근 불가 |
| **Bare Metal** | Nitro 카드가 관리 기능을 담당하므로, 하이퍼바이저 없이 물리 HW 직접 접근하는 EC2 .metal 인스턴스 제공 가능 |
| **Enclaves** | 격리된 연산 환경(enclave) 제공. 호스트 OS/루트 사용자도 접근 불가. 증명(Attestation)으로 코드 무결성 검증 |

Nitro Enclaves는 PII 처리(개인식별정보), 금융 거래, 의료 데이터 분석 등 기밀 컴퓨팅에 활용된다. AWS KMS와 통합되어, enclave 내부의 코드 해시가 예상값과 일치할 때만 복호화 키를 전달한다.

</details>

---

## Q3. 대규모 분산 ML 학습 인프라를 설계하시오 (수백 GPU 규모). `고급`

<details>
<summary>답안 보기</summary>

### 왜 분산 학습이 필요한가?

최신 LLM(Large Language Model, 대규모 언어 모델)은 파라미터가 수천억 개에 달한다. GPT-3는 1,750억 개, 최신 모델은 수조 개로 추정된다. (1) 단일 GPU 메모리(A100 80GB)로는 모델을 적재할 수 없고, (2) 단일 GPU로 학습하면 수 개월~수 년이 소요된다. 그래서 모델과 데이터를 수백 GPU에 분할하여 병렬로 학습하는 분산 학습이 필수다.

### 아키텍처

```
┌─── HPC Cluster (Cluster Placement Group) ───┐
│                                              │
│  [P5.48xlarge × 32노드]                     │
│  = 256 × H100 GPU                           │
│  = EFA 400Gbps/노드 네트워크                  │
│                                              │
│  분산 학습 전략 (3가지 조합):                  │
│    Data Parallelism (PyTorch DDP)            │
│      → 학습 데이터를 GPU 수만큼 분할           │
│    + Tensor Parallelism (Megatron-LM)        │
│      → 단일 레이어의 행렬 연산을 GPU 간 분할    │
│    + Pipeline Parallelism                     │
│      → 모델 레이어를 파이프라인 스테이지로 분할  │
│                                              │
│  저장소:                                      │
│    FSx for Lustre (학습 데이터, 체크포인트)     │
│    S3 (데이터 스테이징, 최종 모델 아카이브)     │
└──────────────────────────────────────────────┘
```

Megatron-LM: NVIDIA가 개발한 대규모 LLM 학습 프레임워크. Transformer 모델의 Self-Attention과 MLP(Multi-Layer Perceptron) 레이어의 행렬 연산을 여러 GPU에 분할(Tensor Parallelism)하고, 모델 레이어를 파이프라인 스테이지로 분할(Pipeline Parallelism)하여, 수천 GPU 규모의 학습을 효율적으로 수행한다. GPT-3급 모델 학습에 사용되었다 (출처: [Megatron-LM 논문, arXiv:1909.08053](https://arxiv.org/abs/1909.08053)).

PyTorch DDP (DistributedDataParallel): 각 GPU에 모델을 복제하고, 학습 데이터를 GPU 수만큼 분할하여 병렬 처리한 후, Gradient All-Reduce(모든 GPU의 기울기를 합산하여 동기화)를 수행하는 PyTorch 내장 분산 학습 방식.

NCCL (NVIDIA Collective Communications Library): 다중 GPU 간 집합 통신(All-Reduce, All-Gather 등)을 최적화하는 라이브러리. GPU 토폴로지(NVLink, PCIe, 네트워크)를 인식하여 최적 경로로 데이터를 전송한다.

### 비용 최적화

| 전략 | 절감 효과 |
|------|----------|
| Spot Instance (P5) | 최대 90% (체크포인트 필수 — 10분 간격으로 FSx/S3에 저장) |
| Trainium (trn1) | AWS 자체 학습 칩, P4d 대비 약 50% 저렴 (출처: AWS Trainium 발표 자료) |
| 혼합 정밀도 (BF16) | Tensor 코어 활용으로 2배 처리량 향상, 메모리 50% 절감 |
| 클러스터 스케줄링 | Slurm + ParallelCluster: 작업 없을 때 노드 0대로 축소 → 유휴 비용 0 |

BF16 (Brain Float 16): 16비트 부동소수점 형식. FP32와 동일한 지수(exponent) 범위를 유지하면서 가수(mantissa)를 줄여, 딥러닝 학습의 수치 안정성을 유지하며 메모리와 연산량을 절반으로 줄인다.

### 핵심 고려사항

- **EFA (Elastic Fabric Adapter)**: OS 바이패스로 GPU 간 초저지연 통신. 커널 TCP/IP 스택을 우회하여 NIC 하드웨어에 직접 접근(RDMA 방식)하므로 지연이 수 마이크로초 수준
- **Cluster Placement Group**: 동일 AZ, 근접 랙 배치 필수 → 노드 간 네트워크 지연 최소화
- **체크포인트**: 10분 간격으로 모델 가중치 + 옵티마이저 상태를 FSx/S3에 저장 → Spot 회수 시 최대 10분 분량만 손실
- **NCCL 튜닝**: NCCL_TREE_THRESHOLD, NCCL_NET_GDR_LEVEL 등 환경 변수로 GPU 토폴로지에 맞는 통신 최적화

</details>

---

## Q4. Placement Group 3가지 유형의 차이와 각각 적합한 워크로드를 설명하시오. `고급`

<details>
<summary>답안 보기</summary>

### 왜 배치 전략이 필요한가?

EC2 인스턴스는 기본적으로 AWS가 자동으로 물리 서버에 분산 배치한다. 그러나 특정 워크로드는 인스턴스 간 네트워크 지연을 최소화하거나, 반대로 하드웨어 장애를 격리해야 한다. Placement Group은 이러한 **물리적 배치 전략을 사용자가 지정**하는 기능이다.

| 유형 | 배치 | 특성 | 적합 워크로드 |
|------|------|------|-------------|
| **Cluster** | 동일 AZ, 동일/인접 랙 | 인스턴스 간 네트워크 지연 <1ms, 10Gbps+ 대역폭 | HPC, MPI 기반 병렬 컴퓨팅, 분산 ML |
| **Spread** | 서로 다른 물리 HW(랙)에 분산 | AZ당 최대 7개 인스턴스 | 고가용성 마스터 노드, ZooKeeper 앙상블 |
| **Partition** | 파티션(랙 그룹) 단위 분산 | AZ당 최대 7 파티션, 파티션 간 장애 격리 | HDFS, Kafka, Cassandra (랙 인식 복제 활용) |

### 시각화

```
Cluster:
  [랙] [EC2][EC2][EC2][EC2] ← 최저 지연, 최고 대역폭
  장점: 노드 간 통신이 동일 랙/인접 랙을 경유하여 지연 최소화
  위험: 랙/전원 장애 시 전체 인스턴스에 영향

Spread:
  [랙A][EC2]  [랙B][EC2]  [랙C][EC2] ← 각 인스턴스가 다른 랙에 배치
  장점: 한 랙의 전원/네트워크 장애가 다른 인스턴스에 영향 없음
  제약: AZ당 최대 7개 (소규모 고가용성 클러스터용)

Partition:
  [파티션1]      [파티션2]      [파티션3]
  [EC2][EC2]    [EC2][EC2]    [EC2][EC2]
  (독립 랙)     (독립 랙)     (독립 랙)
  장점: 파티션 간 장애 격리 + 파티션 내 확장 가능
  활용: HDFS가 파티션 정보를 랙 ID로 인식하여 복제본을 다른 파티션에 배치
```

### 선택 기준

- 초저지연 + 고대역폭 필수 → **Cluster** (단, 단일 AZ 의존으로 가용성 트레이드오프)
- 소규모(7대 이하) + HW 장애 완전 격리 → **Spread**
- 대규모 분산 시스템 + 랙 인식(rack-aware) 복제 → **Partition**

주의: Placement Group 생성 후 유형 변경 불가. 동일 인스턴스 타입 사용을 권장한다 (타입 혼합 시 특정 타입의 용량 부족으로 배치 실패 가능).

</details>

---

## Q5. 서버리스 vs 컨테이너 vs EC2를 비용/성능/운영 관점에서 종합 비교하고, 워크로드별 최적 선택을 제시하시오. `고급`

<details>
<summary>답안 보기</summary>

### 왜 단일 솔루션이 아닌 혼합이 필요한가?

각 컴퓨팅 모델은 비용 구조, 성능 특성, 운영 부담이 다르다. 서비스 내에서도 컴포넌트별로 요구사항이 다르므로, 각 컴포넌트에 최적의 모델을 선택하여 조합하는 것이 일반적이다.

### 종합 비교

| 관점 | Lambda (서버리스) | Fargate (컨테이너) | EC2 |
|------|--------|---------|-----|
| **비용 모델** | 요청 수 + 실행시간 × 메모리 | vCPU + 메모리 시간당 | 인스턴스 시간당 (상시) |
| **유휴 비용** | 0 (요청 없으면 과금 없음) | 0 (Scale to 0 가능) | 상시 과금 |
| **최대 성능** | 10GB 메모리, GPU 없음 | 16 vCPU, 120GB | 무제한 (GPU, Bare Metal) |
| **실행 시간** | 최대 15분 | 제한 없음 | 제한 없음 |
| **운영 부담** | 최저 (코드만 관리) | 낮음 (컨테이너 이미지 관리) | 높음 (OS 패치, 보안, 스케일링) |
| **Cold Start** | 있음 (수백ms~수초) | 약간 (컨테이너 시작 수초) | 없음 |
| **커스터마이징** | 제한적 (런타임, 라이브러리) | 중간 (컨테이너 이미지 자유) | 최고 (OS부터 완전 제어) |

### 워크로드별 최적 선택

| 워크로드 | 최적 선택 | 이유 |
|---------|----------|------|
| API 백엔드 (소규모, 변동 트래픽) | Lambda | 유휴 비용 0, 자동 확장 |
| API 백엔드 (대규모, 안정 트래픽) | EKS/ECS + EC2 | RI/Spot으로 비용 효율, 세밀한 제어 |
| 이벤트 처리 | Lambda | 이벤트 드리븐 네이티브 |
| 마이크로서비스 | Fargate | 운영 부담 낮음, 독립 배포/스케일링 |
| 배치 처리 | EC2 Spot | 대용량 데이터, 최대 90% 비용 절감 |
| ML 학습 | EC2 GPU (P5/Trn1) | GPU 필수, EFA 고속 네트워크 |
| ML 추론 | Inf2 또는 Lambda | Inf2: 대규모 처리량, Lambda: 간헐적 요청 |
| 레거시 앱 | EC2 | OS 의존성, 마이그레이션 최소화 |

### 비용 전환점 예시

```
API 요청 월 100만 건, 평균 200ms 실행:

  Lambda:  100만 × 0.2초 × 128MB ÷ 1024 = ~$3/월
  Fargate: 0.25 vCPU × 0.5GB × 730hr = ~$14/월
  EC2:     t4g.nano × 730hr = ~$3/월

  → 이 규모에서는 Lambda와 EC2가 비슷
  → 월 1,000만 건 이상이면 EC2가 유리해지기 시작
  → 트래픽 변동이 크면 Lambda가 유리 (유휴 비용 0)
  → 트래픽이 안정적이면 EC2 + RI가 유리 (고정 비용으로 대량 처리)
```

(가격은 us-east-1 기준 추정. 실제 비용은 리전, 메모리, 실행시간에 따라 변동)

</details>

---

## 참고문헌 (References)

- [AWS Nitro System 소개](https://aws.amazon.com/ec2/nitro/)
- [AWS Firecracker 공식 문서](https://firecracker-microvm.github.io/)
- [AWS ParallelCluster 사용 설명서](https://docs.aws.amazon.com/parallelcluster/latest/ug/what-is-aws-parallelcluster.html)
- [AWS EC2 Placement Group 문서](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/placement-groups.html)
- [NVIDIA Megatron-LM 논문](https://arxiv.org/abs/1909.08053)
- [DeepSpeed ZeRO 논문](https://arxiv.org/abs/1910.02054)
- [Google SRE Book - Service Level Objectives](https://sre.google/sre-book/service-level-objectives/)
