# 가상화 기술

## 등장 배경

2000년대 초반까지 대부분의 서버는 하나의 물리 서버에 하나의 OS만 설치하여 운영했다. 그런데 일반적인 서버의 CPU 사용률은 평균 10~15%에 불과했다 (출처: VMware 초기 마케팅 자료 및 McKinsey 2008 데이터센터 보고서). 나머지 85~90%의 자원이 낭비되고 있었던 것이다. 또한 새로운 서비스를 배포하려면 물리 서버를 추가로 구매해야 했으므로 수 주의 조달 시간이 필요했다.

가상화(virtualization)는 **하나의 물리 서버 위에 여러 개의 가상 머신(VM)을 생성하여, 물리 자원을 효율적으로 분할 사용**하는 기술이다. 이를 통해 서버 활용률을 60~80%까지 높일 수 있게 되었고, 새로운 VM을 수 분 내에 생성할 수 있게 되었다. 이 기술이 클라우드 컴퓨팅의 핵심 기반이 되었다.

---

## 1. 하이퍼바이저 (Hypervisor) — 가상화를 가능하게 하는 핵심 소프트웨어

하이퍼바이저(hypervisor)는 물리 서버(호스트) 위에 여러 가상 머신(VM, guest)을 생성하고 관리하는 소프트웨어 계층이다. 각 VM에 CPU, 메모리, 디스크, 네트워크 자원을 분배하고, VM 간의 격리를 보장한다.

### 하이퍼바이저 유형

```
Type 1 (Bare-Metal):
  [VM] [VM] [VM]
  ┌──────────────────┐
  │   Hypervisor     │  ← 하드웨어 위에 직접 설치 (호스트 OS 없음)
  └──────────────────┘
  [Hardware]

  예시: Xen, KVM, VMware ESXi, Microsoft Hyper-V
  특징: 하드웨어와 VM 사이에 호스트 OS가 없어 오버헤드가 적음
        → 서버 가상화의 업계 표준, 클라우드 서비스에 사용

Type 2 (Hosted):
  [VM] [VM]
  ┌──────────────────┐
  │   Hypervisor     │  ← 호스트 OS 위에 애플리케이션으로 설치
  ├──────────────────┤
  │   Host OS        │
  └──────────────────┘
  [Hardware]

  예시: VirtualBox, VMware Workstation, Parallels
  특징: 호스트 OS 위에서 실행되므로 설치가 쉬움
        → 호스트 OS를 경유하는 만큼 성능 오버헤드가 큼
        → 개발/테스트 용도로 주로 사용
```

---

## 2. 가상화 방식 — 왜 HVM이 표준이 되었는가?

### 반가상화(Paravirtualization)에서 전가상화(Full Virtualization)로의 전환

가상화 초기(2003~2006년)에는 x86 CPU가 가상화를 하드웨어로 지원하지 않았다. x86의 특권 명령(privileged instruction)은 Ring 0(커널 모드)에서만 실행 가능한데, 게스트 OS도 자신이 Ring 0에서 실행된다고 가정하고 특권 명령을 실행하면 충돌이 발생했다.

이 문제를 해결하는 두 가지 접근법이 등장했다:

| 구분 | 전가상화 (Full Virtualization) | 반가상화 (Paravirtualization) |
|------|---------------|----------------|
| **접근법** | 특권 명령을 하이퍼바이저가 가로채서 에뮬레이션 | 게스트 OS 커널을 수정하여 특권 명령 대신 하이퍼바이저 API(hypercall) 호출 |
| **Guest OS 수정** | 불필요 | 필요 (커널 수정) |
| **성능** | 에뮬레이션 오버헤드 있음 | 네이티브에 가까움 |
| **호환성** | 모든 OS 지원 (Windows 포함) | 커널을 수정할 수 있는 OS만 가능 (Linux 등) |
| **예시** | VMware (바이너리 트랜슬레이션) | Xen PV |

2005~2006년에 Intel VT-x / AMD-V가 출시되면서 상황이 바뀌었다. 이 기술은 CPU 하드웨어에 가상화 전용 실행 모드(VMX root/non-root)를 추가하여, 게스트 OS의 특권 명령을 하드웨어 수준에서 자동으로 트랩(trap)하고 하이퍼바이저에 전달한다. 이로써 **게스트 OS를 수정하지 않고도 네이티브에 가까운 성능**을 달성할 수 있게 되었다.

### HVM (Hardware Virtual Machine)

```
현대 가상화 표준:
  CPU: Intel VT-x / AMD-V 하드웨어 가상화 지원
  → 게스트 OS를 수정하지 않고 네이티브에 가까운 속도로 실행
  → 전가상화 + 하드웨어 가속 = HVM

AWS 적용:
  모든 현세대 EC2 인스턴스: HVM 전용
  → PV(반가상화) AMI는 레거시로 비권장
  → PV는 구세대 인스턴스(t1, m1 등)에서만 사용되었으며,
    VT-x 지원 CPU가 보편화된 이후 HVM이 표준이 됨
```

---

## 3. AWS Nitro System — 왜 AWS가 자체 가상화 플랫폼을 만들었는가?

기존 소프트웨어 기반 하이퍼바이저(Xen)는 네트워킹, 스토리지 I/O, 보안 처리를 모두 호스트 CPU에서 소프트웨어로 수행했다. 이 오버헤드가 호스트 CPU의 상당 부분(최대 30%)을 소비했고, 이는 고객에게 할당할 수 있는 컴퓨팅 자원의 손실을 의미했다. AWS는 이 문제를 해결하기 위해 Nitro System을 자체 개발하여, 이러한 기능을 **전용 하드웨어 카드로 오프로드(offload, 처리를 별도 하드웨어에 위임)**했다.

### Nitro 아키텍처

```
기존 가상화 (Xen 기반):
  [VM]  [VM]  [VM]
  ┌────────────────────────┐
  │    Hypervisor           │
  │  (네트워크+스토리지+보안  │  ← 모든 I/O를 소프트웨어로 처리
  │   모두 소프트웨어 처리)   │  ← 호스트 CPU 리소스 상당 부분 소비
  └────────────────────────┘

Nitro System:
  [VM]  [VM]  [VM]
  ┌────────────────────────┐
  │  경량 Hypervisor (KVM)  │  ← CPU/메모리 분리만 담당 (최소한의 역할)
  ├────────────────────────┤
  │  Nitro Card (네트워크)  │  ← VPC 네트워킹을 전용 ASIC 칩이 처리
  │  Nitro Card (스토리지)  │  ← EBS I/O를 전용 ASIC 칩이 처리
  │  Nitro Security Chip   │  ← 하드웨어 신뢰 루트(root of trust): 펌웨어 무결성 검증
  └────────────────────────┘

ASIC: Application-Specific Integrated Circuit — 특정 기능만 수행하도록 설계된 전용 칩
```

### Nitro 이점

| 이점 | 설명 |
|------|------|
| **성능** | I/O 처리를 전용 하드웨어로 옮겨 거의 Bare Metal 수준의 성능 달성 |
| **보안** | Nitro Security Chip이 부팅 과정의 펌웨어/소프트웨어 무결성을 하드웨어 수준에서 검증. AWS 운영자도 고객 데이터에 접근 불가 |
| **Bare Metal** | Nitro 카드가 관리 기능을 담당하므로, 하이퍼바이저 없이 물리 하드웨어를 직접 제공하는 EC2 Bare Metal(.metal) 인스턴스 실현 |
| **Nitro Enclaves** | 격리된 연산 환경 (기밀 컴퓨팅) 제공 |

---

## 4. Bare Metal 인스턴스

Bare Metal 인스턴스는 하이퍼바이저 없이 물리 서버의 CPU, 메모리, NIC에 직접 접근하는 EC2 인스턴스다. Nitro 카드가 EBS, VPC 같은 AWS 관리 기능만 처리한다.

```
EC2 Bare Metal (.metal):
  → 하이퍼바이저 없이 물리 하드웨어 직접 접근
  → Nitro System이 관리 기능만 제공 (네트워크/스토리지 오프로드)
  → 물리 서버처럼 사용하면서 EC2의 관리 편의성을 유지

사용 사례:
  - 라이선스 요구: 물리 소켓/코어 수 기반 라이선스 (Oracle 등)
  - 자체 하이퍼바이저: VMware Cloud on AWS에서 ESXi를 직접 설치
  - 하드웨어 직접 접근: 성능 카운터, NUMA 토폴로지 제어 등
  - 컨테이너 런타임: Firecracker를 직접 구동하여 자체 서버리스 플랫폼 구축
```

---

## 5. 컨테이너 격리 기술 — VM과 컨테이너의 트레이드오프

### 왜 컨테이너가 등장했는가?

VM은 강한 격리를 제공하지만, 각 VM이 자체 OS(Guest OS)를 구동하므로 메모리 오버헤드가 수백 MB~수 GB이고, 부팅에 수십 초~수 분이 걸린다. 마이크로서비스 아키텍처처럼 수십~수백 개의 서비스를 배포해야 하는 환경에서 이 오버헤드는 부담이 크다. 컨테이너는 호스트 OS의 커널을 공유하고 프로세스 수준으로 격리하여 이 오버헤드를 획기적으로 줄였다.

### VM vs 컨테이너

```
VM:
  [App] → [Guest OS] → [Hypervisor] → [Host OS] → [HW]
  격리: OS 수준 (각 VM이 독립 커널을 구동 → 강함)
  오버헤드: 높음 (Guest OS의 메모리/CPU 소비)
  부팅: 수십 초~수 분

컨테이너:
  [App] → [Container Runtime] → [Host OS 커널] → [HW]
  격리: 프로세스 수준 (Linux namespace + cgroup으로 격리)
  오버헤드: 낮음 (호스트 OS 커널을 공유하므로 추가 OS 불필요)
  부팅: 수 초

namespace: 프로세스에게 독립된 PID, 네트워크, 파일시스템 뷰를 제공하는 Linux 커널 기능
cgroup (control group): 프로세스 그룹의 CPU, 메모리, I/O 사용량을 제한하는 Linux 커널 기능
```

### 강화된 컨테이너 격리

컨테이너는 호스트 커널을 공유하므로, 커널 취약점을 통한 호스트 탈출(container escape) 위험이 있다. 이 문제를 해결하기 위해 컨테이너에 추가 격리 계층을 더하는 기술들이 등장했다.

| 기술 | 방식 | 부팅 시간 | 메모리 오버헤드 | 사용처 |
|------|------|----------|--------|--------|
| **runc** | namespace + cgroup (표준 컨테이너) | 수백ms | ~1MB | Docker/K8s 기본 런타임 |
| **gVisor** | 유저 공간에서 Linux 커널 API를 재구현한 프록시 커널을 삽입 → 호스트 커널 시스콜을 차단 | 수 초 | 수십MB | GKE Sandbox |
| **Kata Containers** | 경량 VM 내부에서 컨테이너를 실행 → VM 수준 격리 | 수 초 | 수십MB | 보안 중요 환경 |
| **Firecracker** | 최소 기능 MicroVM (virtio 디바이스만 지원) → VM 수준 격리 + 극한의 경량화 | <125ms | <5MB | AWS Lambda, Fargate |

---

## 6. Firecracker MicroVM

Firecracker는 AWS Lambda와 Fargate의 기반 기술로, Amazon이 오픈소스(Apache 2.0)로 공개한 MicroVM 모니터다.

### 왜 Firecracker가 필요했는가?

AWS Lambda는 수백만 개의 함수를 동시에 실행해야 하는데, 일반 VM은 메모리 오버헤드와 부팅 시간이 너무 크고, 일반 컨테이너는 멀티테넌트 환경에서 격리 수준이 부족했다. Firecracker는 이 딜레마를 해결하기 위해, QEMU(기존의 범용 VM 에뮬레이터)에서 서버리스에 불필요한 기능(USB, 그래픽 등)을 모두 제거하고 **VM 수준 격리 + 컨테이너급 경량성**을 달성했다.

```
특성:
  - 부팅 시간: < 125ms (QEMU 대비 약 5배 빠름)
  - 메모리 오버헤드: < 5MB/VM (QEMU 대비 약 20배 적음)
  - 생성 속도: 초당 150+ MicroVM 생성
  - 격리: KVM 기반 VM 수준 격리 (하드웨어 가상화)
  - 관리: REST API로 MicroVM 생성/삭제/설정
```

### 격리 수준과 시작 속도 비교

아래 비교는 각 기술의 상대적 위치를 나타낸다. 왼쪽이 더 강한 격리 / 더 빠른 시작 속도를 의미한다.

```
격리 수준 (강함 → 약함):
  Bare Metal > VM(KVM/Xen) > Firecracker(MicroVM) > Kata Containers > gVisor > Container(runc)
  
  이유: Bare Metal은 물리적 격리, VM은 하드웨어 가상화(VT-x) 격리, 
        Firecracker는 VM 격리이지만 디바이스 모델이 최소화되어 공격 표면이 더 작음,
        Kata는 경량 VM이지만 공유 커널 모듈이 있음,
        gVisor는 시스콜 필터링, Container는 namespace/cgroup만 사용

시작 속도 (빠름 → 느림):
  Container(runc) > Firecracker > gVisor > Kata > VM > Bare Metal
```

---

## 7. 기밀 컴퓨팅 (Confidential Computing)

기밀 컴퓨팅(Confidential Computing)은 데이터가 메모리에서 처리되는 동안에도 암호화를 유지하여, 호스트 OS나 하이퍼바이저 관리자조차 데이터에 접근할 수 없게 하는 기술이다. 기존 암호화는 저장 중(at rest)과 전송 중(in transit)만 보호했지만, 기밀 컴퓨팅은 사용 중(in use)까지 보호 범위를 확장한다.

```
Nitro Enclaves:
  → EC2 인스턴스 내부에 격리된 연산 환경(enclave)을 생성
  → 호스트 OS, 루트 사용자, AWS 운영자도 enclave 내부 데이터에 접근 불가
  → 증명(Attestation): enclave 내부에서 실행 중인 코드의 해시값을
    AWS KMS에 전달하여, 예상된 코드만 복호화 키를 받을 수 있도록 검증

사용 사례:
  - PII (개인식별정보, Personally Identifiable Information) 처리
  - 의료 데이터 분석 (HIPAA 컴플라이언스)
  - 금융 거래 처리
  - 멀티파티 연산 (여러 조직이 데이터를 공유하지 않고 공동 분석)

구조:
  [EC2 인스턴스]
    ├─ 일반 영역 (호스트 앱 — 비민감 로직 처리)
    │      │
    │   vsock (가상 소켓 — enclave와의 유일한 통신 채널)
    │      │
    └─ [Nitro Enclave]
         └─ 민감 데이터 처리
         └─ KMS Attestation 기반 복호화
            (KMS가 enclave의 코드 해시를 검증한 후에만 복호화 키를 전달)
```

---

## 실무 팁

- 현세대 EC2는 모두 HVM이므로 PV(반가상화) AMI를 선택하지 않도록 주의한다. PV AMI는 구세대 인스턴스 타입에서만 부팅 가능하다
- Firecracker MicroVM은 오픈소스(Apache 2.0)이므로 자체 서버리스 플랫폼 구축에 활용할 수 있다 (GitHub: firecracker-microvm/firecracker)
- Nitro Enclaves는 ACM for Nitro Enclaves를 통해 TLS 인증서 개인키를 격리된 환경에서 관리할 수 있다
- 컨테이너 보안이 중요한 환경에서는 gVisor(GKE Sandbox) 또는 Kata Containers를 검토한다

### 클라우드별 기밀 컴퓨팅 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| **기밀 VM** | Nitro Enclaves | Confidential VM (AMD SEV) | Confidential VM (AMD SEV-SNP) |
| **MicroVM** | Firecracker | gVisor (GKE Sandbox) | - |
| **Bare Metal** | EC2 .metal | Sole-Tenant Nodes | Dedicated Host |

AMD SEV(Secure Encrypted Virtualization): AMD CPU가 제공하는 VM 메모리 암호화 기술. SNP(Secure Nested Paging)는 SEV에 무결성 보호를 추가한 확장 버전이다.

---

## 참고문헌 (References)

- [AWS Nitro System 소개](https://aws.amazon.com/ec2/nitro/)
- [AWS Firecracker 공식 문서](https://firecracker-microvm.github.io/)
- [AWS Nitro Enclaves 사용 설명서](https://docs.aws.amazon.com/enclaves/latest/user/nitro-enclave.html)
- [Intel VT-x 기술 문서](https://www.intel.com/content/www/us/en/virtualization/virtualization-technology/intel-virtualization-technology.html)
- [gVisor 공식 문서](https://gvisor.dev/docs/)
- [CNCF Kata Containers 프로젝트](https://katacontainers.io/docs/)
