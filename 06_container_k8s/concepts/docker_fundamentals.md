# Docker 기초

## 등장 배경

2000년대 중반까지 애플리케이션 배포는 "내 로컬에서는 되는데 서버에서는 안 된다"는 문제가 일상이었다. 개발 환경과 운영 환경의 라이브러리 버전, OS 설정, 의존성이 달라 동일한 코드가 다르게 동작했다. VM(가상 머신)이 이 문제를 해결했지만, 각 VM에 Guest OS를 포함해야 해서 수 GB의 용량과 수 분의 부팅 시간이 필요했다.

2013년 Docker가 등장하여 **Linux 커널의 격리 기능(namespace, cgroup)을 활용한 경량 가상화**를 제공했다. 별도의 OS 없이 호스트 커널을 공유하면서도 프로세스를 격리할 수 있어, 이미지 크기가 수십~수백 MB로 줄고 부팅 시간이 수 초로 단축되었다. 이로써 "한 번 빌드하면 어디서든 동일하게 실행"되는 이식성이 실현되었다.

---

## 1. 컨테이너 vs VM

```
┌─── VM ──────────────┐   ┌─── Container ─────────┐
│ [App A]   [App B]   │   │ [App A]   [App B]     │
│ [Bins]    [Bins]    │   │ [Bins]    [Bins]      │
│ [Guest OS][Guest OS]│   │                        │
│ [Hypervisor]        │   │ [Container Runtime]    │
│ [Host OS]           │   │ [Host OS]              │
│ [Hardware]          │   │ [Hardware]             │
└─────────────────────┘   └────────────────────────┘
```

**VM(Virtual Machine, 가상 머신)**: 하이퍼바이저가 하드웨어를 에뮬레이션하여 각 VM에 독립적인 Guest OS를 실행하는 기술이다.

**컨테이너(Container)**: 호스트 OS의 커널을 공유하면서 namespace와 cgroup으로 프로세스를 격리하여 실행하는 기술이다.

| 구분 | VM | 컨테이너 |
|------|-----|---------|
| 격리 수준 | OS 수준 (강함) | 프로세스 수준 (보통) |
| 부팅 시간 | 수 분 | 수 초 |
| 크기 | 수 GB | 수십~수백 MB |
| 리소스 효율 | 낮음 (OS 중복) | 높음 (커널 공유) |
| 이식성 | 하이퍼바이저 의존 | 어디서든 동일 실행 |
| 보안 | 강한 격리 | 커널 공유 위험 |

**왜 컨테이너가 VM보다 빠르고 가벼운가**: VM은 하이퍼바이저 위에 Guest OS 전체를 올려야 하므로 커널 부팅, 시스템 데몬 초기화 등에 수 분이 걸린다. 컨테이너는 이미 실행 중인 호스트 커널 위에 프로세스만 격리하여 실행하므로, 일반 프로세스 시작과 비슷한 수 초 내에 구동된다. IBM Research(2014)의 벤치마크에 따르면 Docker 컨테이너는 KVM VM 대비 CPU 오버헤드가 거의 0%이며, 메모리 사용량은 Guest OS가 없는 만큼 수백 MB 절약된다.

---

## 2. 컨테이너의 핵심 기술 (Linux)

컨테이너는 새로운 가상화 기술이 아니라, Linux 커널에 이미 존재하던 세 가지 기능을 조합한 것이다.

### namespace — 리소스 격리의 메커니즘

**namespace**: Linux 커널이 제공하는 격리 기능으로, 프로세스가 볼 수 있는 시스템 리소스의 범위를 제한한다.

| namespace 종류 | 격리 대상 | 동작 방식 |
|----------------|-----------|-----------|
| **PID** | 프로세스 ID | 컨테이너 내부에서 PID 1번부터 시작하는 독립된 프로세스 트리를 생성한다. 호스트의 다른 프로세스가 보이지 않는다. |
| **NET** | 네트워크 | 컨테이너마다 독립된 네트워크 스택(IP 주소, 라우팅 테이블, 포트 범위)을 할당한다. 컨테이너 A의 80번 포트와 컨테이너 B의 80번 포트가 충돌하지 않는다. |
| **MNT** | 파일시스템 마운트 | 컨테이너마다 독립된 마운트 포인트를 가진다. 호스트의 `/var/data`와 컨테이너의 `/var/data`는 서로 다른 디렉토리를 가리킨다. |
| **UTS** | 호스트네임 | 컨테이너마다 독립된 호스트네임을 설정할 수 있다. |
| **IPC** | 프로세스 간 통신 | 공유 메모리, 세마포어 등 IPC 리소스를 격리한다. |
| **USER** | 사용자/그룹 ID | 컨테이너 내부의 root(UID 0)를 호스트의 비권한 사용자(예: UID 1000)에 매핑할 수 있다. |

namespace는 `clone()` 시스템 콜에 플래그(CLONE_NEWPID, CLONE_NEWNET 등)를 전달하여 생성된다. 각 프로세스는 `/proc/[pid]/ns/` 디렉토리에서 자신이 속한 namespace를 확인할 수 있다.

### cgroup — 리소스 제한의 메커니즘

**cgroup(Control Group)**: Linux 커널이 프로세스 그룹의 CPU, 메모리, 디스크 I/O, 네트워크 대역폭 사용량에 **상한선을 설정**하는 기능이다.

namespace가 "무엇이 보이는가"를 제어한다면, cgroup은 "얼마나 사용할 수 있는가"를 제어한다.

| cgroup 리소스 | 제어 방식 | 예시 |
|--------------|-----------|------|
| **CPU** | `cpu.cfs_quota_us` / `cpu.cfs_period_us` 비율로 CPU 시간 할당 | `cpu.cfs_quota_us=50000` (100000 주기 중 50000 = 0.5 CPU) |
| **메모리** | `memory.limit_in_bytes`로 상한 설정, 초과 시 OOM Killer가 프로세스를 종료 | `memory.limit_in_bytes=536870912` (512Mi) |
| **I/O** | `blkio.throttle.read_bps_device`로 디바이스별 읽기/쓰기 속도 제한 | 초당 100MB로 디스크 읽기 제한 |

Docker에서 `--cpus=0.5 --memory=512m`을 설정하면, 내부적으로 해당 컨테이너 프로세스의 cgroup 파일에 위 값들이 기록된다.

### UnionFS — 레이어 파일시스템

**UnionFS(Union File System)**: 여러 개의 읽기 전용 레이어를 겹쳐서 하나의 파일시스템처럼 보이게 하는 기술이다. Docker는 현재 **OverlayFS**를 기본으로 사용한다.

| 커널 기능 | 역할 | 상세 |
|-----------|------|------|
| **namespace** | 리소스 격리 | PID, NET, MNT, UTS, IPC, USER |
| **cgroup** | 리소스 제한 | CPU, 메모리, I/O 상한 설정 |
| **UnionFS** | 레이어 파일시스템 | OverlayFS로 읽기 전용 레이어 스택 |

---

## 3. Docker 아키텍처

```
┌─ Docker Client ─┐     ┌─ Docker Daemon (dockerd) ─────┐
│  docker build    │────→│  Image 관리                    │
│  docker run      │     │  Container 라이프사이클        │
│  docker pull     │     │  Network / Volume 관리         │
└──────────────────┘     └──────────┬─────────────────────┘
                                    │
                         ┌──────────┴──────────┐
                         │  containerd          │
                         │  (컨테이너 런타임)    │
                         └──────────┬──────────┘
                                    │
                         ┌──────────┴──────────┐
                         │  runc               │
                         │  (OCI 런타임)        │
                         └─────────────────────┘
```

### containerd와 runc가 분리된 이유 — OCI 표준

초기 Docker는 컨테이너 생성부터 이미지 관리까지 모든 기능이 하나의 데몬에 통합되어 있었다. 이 구조에는 두 가지 문제가 있었다:

1. **Docker 데몬 업데이트 시 모든 컨테이너가 재시작**되어 프로덕션 서비스에 영향을 줌
2. **Docker가 사실상 독점 표준**이 되어, 다른 런타임과의 호환성이 없음

이를 해결하기 위해 2015년 **OCI(Open Container Initiative)** 표준이 수립되었다. OCI는 컨테이너 이미지 포맷과 런타임 사양을 표준화하여, 어떤 런타임이든 동일한 이미지를 실행할 수 있게 했다.

| 컴포넌트 | 역할 | 왜 분리했는가 |
|----------|------|--------------|
| **Docker Daemon (dockerd)** | CLI 요청 수신, 이미지/네트워크/볼륨 관리 | 사용자 인터페이스 레이어 |
| **containerd** | 이미지 pull/push, 컨테이너 라이프사이클 관리, 스냅샷 | Docker 없이도 K8s가 직접 사용할 수 있도록 분리. CNCF 졸업 프로젝트 |
| **runc** | OCI 스펙에 따라 실제로 namespace/cgroup을 설정하고 컨테이너 프로세스를 시작 | OCI 표준 준수 런타임. 다른 구현체(gVisor의 runsc, Kata의 kata-runtime)로 교체 가능 |

이 분리 덕분에 Kubernetes는 Docker 없이 containerd만으로 컨테이너를 실행할 수 있게 되었고, 실제로 K8s 1.24(2022년)부터 dockershim이 제거되어 containerd 또는 CRI-O를 직접 사용한다.

---

## 4. 이미지와 레이어 구조

```
Container Layer (R/W) ← 실행 시 추가되는 쓰기 가능 레이어
─────────────────────
Layer 4: CMD ["python", "app.py"]     (R/O)
Layer 3: COPY . /app                   (R/O)
Layer 2: RUN pip install -r req.txt    (R/O)
Layer 1: FROM python:3.11-slim         (R/O)
```

### 왜 레이어 구조를 사용하는가

단일 파일시스템 이미지 대신 레이어 구조를 사용하는 이유는 **저장 공간 절약과 빌드 속도** 때문이다.

- 각 Dockerfile 명령이 하나의 레이어 생성
- 레이어는 이미지 간 **공유** → 저장 공간/빌드 시간 절약. 예를 들어, 10개의 Python 앱이 모두 `python:3.11-slim` 베이스를 사용하면 해당 레이어(약 80MB)는 디스크에 1번만 저장된다.
- 한 레이어 변경 시 **그 레이어와 그 위의 모든 레이어** 캐시가 무효화됨. 따라서 자주 변경되는 소스코드 COPY는 가장 마지막에 배치해야 빌드 캐시를 최대한 활용할 수 있다.

### 레이어 동작 원리 — Copy-on-Write

**Copy-on-Write(CoW)**: 컨테이너가 읽기 전용 레이어의 파일을 수정하려 할 때, 해당 파일을 R/W 레이어로 복사한 후 수정하는 방식이다. 원본 레이어는 변경되지 않으므로 다른 컨테이너와 안전하게 공유할 수 있다.

---

## 5. 멀티스테이지 빌드

### 왜 필요한가

Go, Java, Rust 등 컴파일 언어의 경우, 빌드 시에는 컴파일러, 빌드 도구, 소스코드가 필요하지만 실행 시에는 컴파일된 바이너리만 있으면 된다. 단일 스테이지로 빌드하면 컴파일러(수백 MB)가 최종 이미지에 포함되어 이미지가 불필요하게 커진다.

멀티스테이지 빌드는 빌드 단계와 실행 단계를 분리하여, 최종 이미지에는 실행에 필요한 파일만 포함한다.

```dockerfile
# 1단계: 빌드
FROM golang:1.22 AS builder
WORKDIR /app
COPY go.mod go.sum ./
RUN go mod download          # 의존성 캐싱
COPY . .
RUN CGO_ENABLED=0 go build -o server

# 2단계: 실행 (빌드 도구 제외)
FROM gcr.io/distroless/static
COPY --from=builder /app/server /server
CMD ["/server"]
# 결과: 수백MB → 수MB로 축소
```

예: golang:1.22 이미지는 약 850MB이지만, distroless/static 베이스에 Go 바이너리만 복사하면 최종 이미지를 5~20MB로 줄일 수 있다.

---

## 6. 빌드 최적화 전략

### 왜 이미지 크기와 빌드 시간이 중요한가

이미지가 작을수록 레지스트리 push/pull 시간이 줄고, 노드에 스케줄링되는 시간이 빨라진다. CI/CD에서 이미지 빌드가 분 단위로 느려지면 개발자의 배포 주기에 직접적인 영향을 준다.

| 전략 | 효과 | 동작 원리 |
|------|------|-----------|
| **레이어 캐싱** | 변경 적은 명령을 위에 배치 (COPY go.mod → RUN install → COPY .) | 변경되지 않은 레이어는 캐시에서 재사용하여 빌드 시간 절약 |
| **멀티스테이지** | 빌드 도구를 최종 이미지에서 제거 | 빌드 스테이지의 결과물만 최종 스테이지로 복사 |
| **.dockerignore** | 불필요한 파일 제외 (.git, node_modules, *.md) | Docker 빌드 컨텍스트 전송량 감소 |
| **최소 베이스 이미지** | alpine(5MB), distroless(셸 없음), scratch(빈 이미지) | 불필요한 패키지/셸이 없어 공격 표면도 감소 |
| **레이어 병합** | 여러 RUN을 `&&`로 연결하여 레이어 수 감소 | 중간 파일(apt 캐시 등)이 최종 레이어에 남지 않음 |

### 베이스 이미지 비교

| 이미지 | 크기 | 셸 | 패키지 매니저 | 적합 용도 |
|--------|------|-----|---------------|-----------|
| `scratch` | 0MB | X | X | Go 정적 바이너리 |
| `distroless` | ~2MB | X | X | Java, Python 런타임 |
| `alpine` | ~5MB | O | apk | 범용 경량 |
| `slim` | ~80MB | O | apt | Debian 기반 범용 |
| `ubuntu` | ~75MB | O | apt | 개발/디버깅 |

크기 출처: Docker Hub 공식 이미지 기준 (2025년 기준 amd64 아키텍처). `docker images` 명령으로 실제 크기를 확인할 수 있다.

---

## 7. 컨테이너 네트워킹

### 왜 여러 네트워크 모드가 필요한가

컨테이너마다 용도가 다르다. 외부와 격리해야 하는 DB 컨테이너, 높은 네트워크 성능이 필요한 모니터링 에이전트, 여러 호스트에 걸쳐 통신해야 하는 분산 시스템 등 요구사항이 다르기 때문이다.

| 네트워크 모드 | 설명 | 격리 | 동작 방식 |
|---------------|------|------|-----------|
| **bridge** (기본) | Docker 내부 네트워크 | 컨테이너 간 격리 | docker0 가상 브릿지를 생성하고, 각 컨테이너에 veth pair를 할당하여 연결. iptables NAT로 외부 통신 |
| **host** | 호스트 네트워크 공유 | 격리 없음, 성능 우수 | NET namespace를 생성하지 않고 호스트의 네트워크 스택을 그대로 사용. 포트 충돌 가능 |
| **none** | 네트워크 없음 | 완전 격리 | 루프백(lo) 인터페이스만 존재. 보안이 중요한 배치 작업에 사용 |
| **overlay** | 멀티호스트 네트워크 | Swarm/K8s용 | VXLAN 프로토콜로 서로 다른 호스트의 컨테이너를 같은 L2 네트워크처럼 연결 |

---

## 8. 컨테이너 보안 모범 사례

### 왜 컨테이너 보안이 별도로 필요한가

컨테이너는 호스트 커널을 공유하므로, 컨테이너 내부에서 커널 취약점을 악용하면 호스트 전체가 위험해진다. NIST SP 800-190은 컨테이너 환경의 주요 보안 위험으로 이미지 취약점, 과도한 권한, 시크릿 노출 등을 지적한다.

| 실천 사항 | 왜 필요한가 | 구현 방법 |
|-----------|------------|-----------|
| **비root 사용자** | root로 실행 시 컨테이너 탈출 공격의 피해 범위가 확대됨 | `USER 1001`로 실행 |
| **읽기 전용 rootFS** | 공격자가 악성 바이너리를 쓸 수 없게 함 | `--read-only` 플래그 |
| **이미지 스캔** | 알려진 CVE 취약점이 포함된 패키지를 배포 전에 발견 | Trivy, Grype로 취약점 검사 |
| **서명 검증** | 이미지가 변조되지 않았음을 보장 | cosign으로 이미지 무결성 확인 |
| **시크릿 관리** | 환경변수는 `docker inspect`로 노출 가능 | 환경변수 대신 Secret 마운트 |
| **리소스 제한** | cgroup 미설정 시 한 컨테이너가 호스트 전체 리소스를 소진 | `--memory`, `--cpus` 설정 |

---

## 9. 컨테이너 런타임 비교

### 왜 여러 런타임이 존재하는가

OCI 표준이 런타임 사양을 정의한 덕분에, 용도에 따라 보안 수준과 성능이 다른 런타임을 선택할 수 있다. 일반적인 워크로드는 containerd로 충분하지만, 멀티테넌트 환경에서는 gVisor나 Kata처럼 격리 수준이 높은 런타임이 필요하다.

| 런타임 | 특징 | 격리 방식 | 적합 용도 |
|--------|------|-----------|-----------|
| **containerd** | Docker에서 분리, K8s 기본 런타임 | namespace/cgroup (표준) | 프로덕션 K8s |
| **CRI-O** | K8s 전용 경량 런타임 | namespace/cgroup (표준) | Red Hat/OpenShift |
| **gVisor** | 사용자 공간 커널로 격리 강화 | 호스트 커널 대신 Sentry(Go로 작성된 커널)가 시스템 콜을 가로채 처리. 약 20~30%의 성능 오버헤드 | 멀티테넌트, 보안 중시 |
| **Kata Containers** | 경량 VM으로 격리, OCI 호환 | MicroVM(QEMU/Firecracker) 위에서 컨테이너 실행. VM 수준 격리 + 컨테이너 수준 편의성 | 강한 격리 필요 시 |

---

### 실무 팁

- 프로덕션 이미지 크기 목표: Go 앱 < 20MB, Java 앱 < 200MB, Node.js 앱 < 100MB
- 이미지 스캔은 CI/CD 파이프라인에 필수 통합 (Critical/High 취약점 발견 시 빌드 실패 처리)
- 컨테이너 1개 = 프로세스 1개 원칙을 지키면 로깅, 모니터링, 스케일링이 단순해짐

---

## 참고문헌 (References)

- [Docker Documentation](https://docs.docker.com/get-started/overview/)
- [Dockerfile Best Practices](https://docs.docker.com/develop/develop-images/dockerfile_best-practices/)
- [Open Container Initiative (OCI)](https://opencontainers.org/)
- [Distroless Container Images - Google](https://github.com/GoogleContainerTools/distroless)
- [Container Security - NIST SP 800-190](https://csrc.nist.gov/publications/detail/sp/800-190/final)
- [An Updated Performance Comparison of Virtual Machines and Linux Containers - IBM Research (2014)](https://dominoweb.draco.res.ibm.com/reports/rc25482.pdf)
- [Linux namespaces - man7.org](https://man7.org/linux/man-pages/man7/namespaces.7.html)
