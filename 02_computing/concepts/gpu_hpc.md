# GPU 인스턴스와 HPC

## 등장 배경

전통적인 CPU는 복잡한 연산을 빠르게 순차 처리하도록 설계되었다. 그러나 딥러닝/머신러닝, 과학 시뮬레이션, 영상 렌더링 같은 워크로드는 단순한 연산(행렬 곱셈, 벡터 덧셈 등)을 수십억 번 반복해야 한다. CPU의 소수 코어로는 이 작업이 비효율적이었다. GPU(Graphics Processing Unit)는 원래 3D 그래픽의 대규모 병렬 픽셀 연산을 위해 개발되었지만, 2012년 AlexNet이 GPU를 사용한 딥러닝으로 ImageNet 대회에서 압도적인 성능을 보인 이후, **범용 병렬 컴퓨팅 가속기**로 자리 잡았다.

HPC(High Performance Computing, 고성능 컴퓨팅)는 수백~수천 대의 노드를 고속 네트워크로 연결하여 하나의 대규모 연산을 수행하는 분야다. 기존에는 자체 슈퍼컴퓨터나 온프레미스 클러스터가 필요했지만, 클라우드에서 필요한 만큼만 GPU/CPU 클러스터를 임대하여 사용할 수 있게 되었다.

---

## 1. GPU 인스턴스 유형

### AWS GPU 인스턴스 패밀리

| 패밀리 | GPU | 용도 | 대표 사양 |
|--------|-----|------|----------|
| **P5** | NVIDIA H100 | ML 학습 (대규모) | 8x H100, 640GB HBM3 GPU 메모리 |
| **P4d** | NVIDIA A100 | ML 학습 | 8x A100, 320GB HBM2e GPU 메모리 |
| **G5** | NVIDIA A10G | 추론/그래픽 | 최대 4x A10G |
| **G6** | NVIDIA L4 | 추론/그래픽 | 최대 8x L4 |
| **Inf2** | AWS Inferentia2 | 추론 전용 | 최대 12칩, 비용 효율적 |
| **Trn1** | AWS Trainium | 학습 전용 | 최대 16칩, PyTorch 지원 |

HBM(High Bandwidth Memory): GPU 칩 위에 수직으로 적층하는 메모리로, 일반 GDDR 대비 수 배 높은 대역폭을 제공한다. 대규모 모델의 파라미터를 GPU 메모리에 올리려면 높은 대역폭과 용량이 필요하므로 HBM이 사용된다.

---

## 2. GPU vs CPU — 왜 GPU가 ML에 빠른가?

### SIMT 아키텍처로 이해하는 GPU의 병렬성

CPU와 GPU의 근본적 차이는 **코어 설계 철학**에 있다.

```
CPU 아키텍처:
  - 코어 수: 수십 개 (예: Intel Xeon 8480+ = 56코어)
  - 코어 구조: 각 코어에 대형 캐시(L1/L2/L3), 분기 예측기, 비순차 실행 유닛 탑재
  - 설계 목표: 단일 스레드의 복잡한 순차 작업을 최대한 빠르게 처리
  - 적합 워크로드: 복잡한 조건 분기, 의존 관계가 있는 순차 연산

GPU 아키텍처 (NVIDIA CUDA 기준):
  - 코어 수: 수천~수만 개 (예: H100 = 16,896 CUDA 코어 + 528 Tensor 코어)
  - 코어 구조: 각 코어는 단순한 ALU(산술논리연산장치), 캐시와 제어 유닛을 최소화
  - 실행 모델: SIMT (Single Instruction, Multiple Threads)
    → 하나의 명령어를 수천 개의 스레드가 동시에 실행
    → 32개 스레드를 하나의 "warp" 단위로 묶어 동일 명령을 동시 처리
  - 적합 워크로드: 행렬 곱셈, 컨볼루션 등 동일 연산을 대량 데이터에 적용하는 작업

SIMT(Single Instruction, Multiple Threads):
  NVIDIA GPU의 실행 모델. 하나의 명령어(예: 두 수의 곱셈)를 수천 개의 스레드가
  각자 다른 데이터에 대해 동시에 실행한다. 행렬 곱셈에서 각 원소의 곱셈은
  독립적이므로, 수천 개의 곱셈을 동시에 처리할 수 있다.

Tensor 코어:
  행렬 곱셈-누적(Matrix Multiply-Accumulate) 연산을 하드웨어 수준에서
  한 사이클에 처리하는 전용 유닛. FP16/BF16/INT8 등 저정밀도 연산에 최적화되어
  딥러닝 학습/추론의 핵심 연산을 CUDA 코어 대비 수 배 빠르게 수행한다.
```

### ML 학습 속도 비교

```
ResNet-50 ImageNet 학습 (참고 — 실제 성능은 모델/데이터/설정에 따라 변동):
  CPU (c5.18xlarge, 72 vCPU):     약 100시간
  GPU (p4d.24xlarge, 8x A100):    약 1시간
  → GPU가 ~100배 빠름

이유: ResNet-50의 핵심 연산인 컨볼루션(convolution)은 행렬 곱셈으로 변환되며,
      A100의 312 TFLOPS (FP16 Tensor 코어) 처리량이 CPU의 수십 GFLOPS를 압도한다.

(TFLOPS = Tera Floating-Point Operations Per Second, 초당 1조 번의 부동소수점 연산)
(출처: NVIDIA A100 데이터시트 및 MLPerf Training v2.0 벤치마크 결과 참고)
```

---

## 3. GPU 인스턴스 선택 가이드

```
의사결정 트리:

  대규모 모델 학습? (LLM, Diffusion Model — 파라미터 수십억 개 이상)
  ├─ Yes → P5 (H100) 또는 Trn1 (AWS 자체 칩, 비용 효율)
  │
  └─ No → 소규모 학습 / 파인튜닝? (사전 학습된 모델의 가중치 일부를 재학습)
       ├─ Yes → P4d (A100) 또는 G5 (A10G)
       │
       └─ No → 추론(Inference)? (학습된 모델에 입력을 넣어 결과를 얻는 과정)
            ├─ 높은 처리량 → Inf2 (Inferentia2, 추론 전용 칩으로 최저 비용)
            ├─ 범용 추론 → G5/G6
            └─ 그래픽/렌더링 → G5 (NVIDIA 드라이버 지원)
```

### 비용 비교 (추론 기준, us-east-1)

| 인스턴스 | 시간당 비용 | 특성 |
|---------|-----------|------|
| GPU (g5.xlarge) | $1.006 | NVIDIA A10G, 범용 추론 |
| Inferentia2 (inf2.xlarge) | $0.758 | AWS 자체 추론 칩, ~25% 저렴 |
| Graviton (c7g.4xlarge) | $0.580 | CPU 추론, 경량 모델에 적합 |

(출처: AWS EC2 요금 페이지 — 실제 요금은 시점에 따라 변동)

---

## 4. HPC (High Performance Computing) — 왜 클라우드 HPC인가?

전통적인 HPC는 수천만~수억 달러의 초기 투자가 필요한 슈퍼컴퓨터나 온프레미스 클러스터에서 수행되었다. 문제점은 (1) 초기 비용이 막대하고, (2) 클러스터 활용률이 연구 주기에 따라 크게 변동하며, (3) 하드웨어 세대교체가 느리다는 것이었다. 클라우드 HPC는 **필요한 규모의 클러스터를 즉시 생성하고, 작업 완료 후 삭제**하여 이 문제를 해결한다.

### AWS HPC 아키텍처

```
┌───────────── HPC Cluster ─────────────────┐
│                                            │
│  ┌── Cluster Placement Group ────────────┐│
│  │                                        ││
│  │  [Compute Node] ←─EFA─→ [Compute Node]││
│  │  [Compute Node] ←─EFA─→ [Compute Node]││
│  │  [Compute Node] ←─EFA─→ [Compute Node]││
│  │                                        ││
│  └────────────────────────────────────────┘│
│                                            │
│  [Head Node]  ← 작업 스케줄러 (Slurm)     │
│  [FSx Lustre] ← 고성능 공유 파일시스템     │
│  [S3]         ← 데이터 입출력 스테이징     │
│                                            │
└────────────────────────────────────────────┘

Slurm: 오픈소스 HPC 작업 스케줄러. 사용자가 제출한 작업을 가용 노드에 자동 배분한다.
FSx for Lustre: AWS 관리형 Lustre 파일시스템. Lustre는 HPC 환경에서 널리 사용되는
               대규모 병렬 파일시스템으로, 수천 노드가 동시에 읽기/쓰기 가능하다.
```

### EFA (Elastic Fabric Adapter) — "OS 바이패스"란 무엇인가?

일반적인 네트워크 통신에서 애플리케이션이 데이터를 전송하면, 데이터는 다음 경로를 거친다:

```
일반 네트워크 경로:
  [App] → [Socket API] → [TCP/IP 스택 (커널)] → [NIC 드라이버 (커널)] → [NIC HW]
  → 커널 공간과 사용자 공간 사이의 컨텍스트 스위칭이 발생
  → 데이터가 사용자 버퍼 → 커널 버퍼 → NIC로 복사됨 (메모리 복사 오버헤드)
  → 각 패킷마다 이 과정이 반복되어 지연이 누적

EFA의 OS 바이패스 경로:
  [App] → [Libfabric API] → [NIC HW] (커널을 우회)
  → 애플리케이션이 NIC의 메모리 영역에 직접 읽기/쓰기 (RDMA 방식)
  → 커널 컨텍스트 스위칭 없음, 메모리 복사 없음
  → 지연이 수 마이크로초 수준으로 감소

RDMA (Remote Direct Memory Access): 원격 서버의 메모리에 CPU 개입 없이 직접 접근하는 기술.
Libfabric: 고성능 네트워크 통신을 위한 사용자 공간 라이브러리 (OpenFabrics Alliance 프로젝트)
```

```
EFA 요약:
  - OS 바이패스: 커널 TCP/IP 스택을 우회하여 NIC에 직접 접근 → 초저지연
  - MPI/NCCL 지원: 분산 컴퓨팅/GPU 통신 라이브러리와 호환
  - 대역폭: 최대 400 Gbps (p5.48xlarge)
  - 사용 조건:
    · Cluster Placement Group 배치 (동일 AZ, 근접 랙)
    · 지원 인스턴스 (p4d, p5, c5n, hpc6a 등)
    · 동일 AZ 내 통신
```

---

## 5. 분산 ML 학습 — 왜 분산이 필요한가?

최신 LLM(Large Language Model)은 파라미터가 수천억 개에 달한다. GPT-3는 1,750억 개, GPT-4는 추정 수조 개다. 이 규모의 모델은 (1) 단일 GPU 메모리에 적재 불가 (A100 80GB로도 부족), (2) 단일 GPU로 학습하면 수 년이 소요된다. 그래서 모델과 데이터를 여러 GPU에 분할하여 병렬로 학습하는 **분산 학습**이 필수가 되었다.

### 병렬화 전략

| 전략 | 방법 | 적합한 상황 |
|------|------|-----------|
| **Data Parallelism** | 모델을 각 GPU에 복제하고, 학습 데이터를 분할하여 병렬 처리 | 모델이 단일 GPU에 적재 가능한 경우 |
| **Model Parallelism** | 모델을 레이어 또는 파라미터 단위로 분할하여 여러 GPU에 배치 | 모델이 단일 GPU 메모리를 초과하는 경우 |
| **Pipeline Parallelism** | 모델 레이어를 파이프라인 스테이지로 분할, 마이크로배치를 파이프라인 방식으로 처리 | 대규모 Transformer 모델 |
| **Tensor Parallelism** | 단일 레이어의 텐서(행렬) 연산을 여러 GPU에 분할 | 초대규모 모델 (수천억 파라미터) |

### 분산 학습 프레임워크

```
Data Parallelism:
  PyTorch DDP (DistributedDataParallel)
  → 각 GPU에 모델 전체를 복제
  → 미니배치를 GPU 수만큼 분할하여 각 GPU가 독립적으로 Forward/Backward 수행
  → Gradient All-Reduce: 모든 GPU의 기울기(gradient)를 합산하여 동기화
  → EFA + NCCL로 GPU 간 고속 기울기 전송

  NCCL (NVIDIA Collective Communications Library):
    다중 GPU 간 집합 통신(All-Reduce, All-Gather, Broadcast 등)을 최적화하는 라이브러리.
    GPU 토폴로지(NVLink, PCIe, 네트워크)를 인식하여 최적 경로로 데이터를 전송한다.

Model Parallelism:
  DeepSpeed (Microsoft, ZeRO Optimizer)
  → ZeRO (Zero Redundancy Optimizer): 모델 파라미터, 기울기, 옵티마이저 상태를
    GPU 간에 분할 저장하여 메모리 사용을 최소화
  → ZeRO Stage 3에서 파라미터까지 분할 시, 단일 GPU 메모리의 수 배 크기 모델 학습 가능

  Megatron-LM (NVIDIA):
    Tensor Parallelism + Pipeline Parallelism을 조합한 대규모 LLM 학습 프레임워크.
    Transformer의 Self-Attention과 MLP 레이어의 행렬 연산을 GPU 간에 분할하여
    수천 GPU 규모의 학습을 지원한다. GPT-3급 모델 학습에 사용되었다.
```

---

## 6. AWS ParallelCluster

AWS ParallelCluster는 AWS에서 HPC 클러스터를 손쉽게 배포/관리할 수 있는 오픈소스 도구다. YAML 구성 파일 하나로 Slurm 스케줄러, EFA 네트워크, FSx 스토리지가 자동 설정된 클러스터를 생성한다.

```
AWS ParallelCluster:
  → 오픈소스 HPC 클러스터 관리 도구 (CloudFormation 기반)
  → Slurm 작업 스케줄러 자동 설정
  → 오토스케일링: Slurm 작업 큐의 대기 작업 수에 따라 컴퓨팅 노드 자동 추가/제거

구성 파일 주요 설정:
  Scheduler: Slurm
  Compute:
    InstanceType: hpc6a.48xlarge
    MinCount: 0       (작업 없을 때 노드 0대 → 유휴 비용 0)
    MaxCount: 100     (최대 100노드까지 자동 확장)
    PlacementGroup: Cluster  (동일 AZ, 근접 배치 → 최저 네트워크 지연)
    Efa: Enabled      (고속 인터커넥트)
  Storage:
    FsxLustre:
      Capacity: 7200 GB
      DeploymentType: PERSISTENT_2  (지속형 — 클러스터 삭제 후에도 데이터 유지)
```

---

## 7. HPC/GPU 비용 최적화

| 전략 | 설명 | 절감 효과 |
|------|------|----------|
| **Spot Instance** | GPU Spot (p4d, p5 등) 활용, 체크포인트 필수 | 최대 90% |
| **체크포인트** | 학습 상태를 주기적으로 저장 → Spot 중단 시 이어서 학습 | Spot 활용의 전제 조건 |
| **Right-Sizing** | 학습은 P5(H100), 추론은 Inf2로 분리 | 30~60% |
| **Trainium/Inferentia** | AWS 자체 칩 활용 (NVIDIA 대비 저렴) | 학습 50%, 추론 70% 절감 |
| **혼합 정밀도** | FP16/BF16 학습 → 메모리 절반, Tensor 코어 활용 | 2배 처리량 |
| **클러스터 스케줄링** | 작업 없을 때 노드를 0으로 축소 | 유휴 비용 제거 |

BF16(Brain Float 16): Google이 개발한 16비트 부동소수점 형식. FP32와 동일한 지수(exponent) 범위를 유지하면서 가수(mantissa)를 줄여, 딥러닝 학습의 수치 안정성을 유지하면서 메모리와 연산량을 절반으로 줄인다.

### Spot GPU 활용 전략

```
ML 학습에 Spot GPU 사용:
  1. 체크포인트 주기: 10분마다 S3/FSx에 모델 가중치 + 옵티마이저 상태 저장
  2. 중단 통보 (2분 전):
     → 현재 미니배치/에폭 완료 대기 (가능한 경우)
     → 최종 체크포인트 저장
  3. 재시작 시:
     → 최신 체크포인트를 로드하여 이어서 학습 재개
     → 최대 10분의 학습만 손실 (체크포인트 주기에 따라 결정)
  4. Spot Fleet으로 다양한 GPU 타입 분산
     → p4d, p5, g5 등 다중 타입 지정으로 가용성 확보
```

---

## 실무 팁

- GPU 인스턴스 비용: p5.48xlarge(H100 x8) 약 $98/hr, p4d.24xlarge(A100 x8) 약 $32/hr (us-east-1 On-Demand 기준) — Spot 사용 시 최대 90% 절감 (출처: AWS EC2 요금 페이지)
- Inferentia2(inf2)는 PyTorch/TensorFlow 모델의 추론에서 GPU 대비 최대 4배 비용 효율적이다 (출처: AWS Inferentia2 발표 자료, re:Invent 2022)
- EFA 네트워크 대역폭: p5는 3,200Gbps(8x 400Gbps EFA), p4d는 400Gbps
- FSx for Lustre는 S3와 통합되어 학습 데이터를 자동으로 캐싱하며, 처리량 1,000MB/s부터 시작한다
- 혼합 정밀도(Mixed Precision) 학습: BF16을 사용하면 FP32 대비 메모리 50% 절감, Tensor 코어 활용으로 학습 속도 최대 2배 향상 (출처: NVIDIA Mixed Precision Training 가이드)

### 클라우드별 GPU/HPC 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| **GPU 학습** | P5 (H100), Trn1 (Trainium) | A3 (H100), TPU v5 | ND H100 v5 |
| **GPU 추론** | Inf2 (Inferentia2), G5/G6 | G2 (L4), TPU v5e | NC A100 v4 |
| **HPC 클러스터** | ParallelCluster | HPC VM | CycleCloud |
| **고속 네트워크** | EFA (OS 바이패스) | gVNIC | InfiniBand |

---

## 참고문헌 (References)

- [AWS EC2 가속 컴퓨팅 인스턴스](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/accelerated-computing-instances.html)
- [AWS ParallelCluster 사용 설명서](https://docs.aws.amazon.com/parallelcluster/latest/ug/what-is-aws-parallelcluster.html)
- [AWS EFA 사용 설명서](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/efa.html)
- [NVIDIA H100 데이터시트](https://www.nvidia.com/en-us/data-center/h100/)
- [NVIDIA NCCL 공식 문서](https://docs.nvidia.com/deeplearning/nccl/user-guide/docs/)
- [PyTorch Distributed Data Parallel 문서](https://pytorch.org/docs/stable/notes/ddp.html)
- [DeepSpeed ZeRO 논문](https://arxiv.org/abs/1910.02054)
- [Megatron-LM 논문](https://arxiv.org/abs/1909.08053)
