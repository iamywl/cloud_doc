# K8s 스토리지

## 등장 배경

컨테이너의 파일시스템은 기본적으로 **임시(ephemeral)** 이다. 컨테이너가 재시작되거나 삭제되면 내부에 기록한 데이터가 모두 사라진다. 이는 Stateless 앱에는 문제가 없지만, 데이터베이스, 파일 저장소 등 **데이터가 영속되어야 하는 워크로드**에서는 치명적이다.

또한 K8s 환경에서는 Pod가 어떤 노드에 배치될지 모르기 때문에, 특정 노드의 로컬 디스크에 의존할 수 없다. Kubernetes는 이 문제를 **PV(Persistent Volume) / PVC(Persistent Volume Claim) 추상화 계층**으로 해결했다. 애플리케이션(Pod)은 "100Gi 스토리지가 필요하다"라고 PVC로 요청만 하면, 실제 스토리지 프로비저닝(EBS 생성, NFS 마운트 등)은 K8s와 CSI 드라이버가 자동으로 처리한다.

---

## 1. 스토리지 계층 구조

```
Pod
 └─ Volume Mount (컨테이너 내 경로)
     └─ PVC (Persistent Volume Claim, 스토리지 요청)
         └─ PV (Persistent Volume, 실제 스토리지)
             └─ StorageClass (동적 프로비저닝 정의)
                 └─ CSI Driver (스토리지 제공자)
```

### 왜 이렇게 여러 계층으로 나누었는가

**관심사의 분리(Separation of Concerns)** 를 위해서이다:
- **개발자**: "50Gi RWO 스토리지가 필요하다" → PVC만 작성
- **클러스터 관리자**: "gp3 SSD를 사용하고, 암호화를 적용한다" → StorageClass 정의
- **인프라**: CSI 드라이버가 클라우드 API를 호출하여 실제 볼륨 생성

이 분리 덕분에 개발자는 스토리지 구현 세부사항(EBS인지, NFS인지)을 몰라도 되고, 관리자는 정책만 정의하면 된다.

---

## 2. PV / PVC

### PV (Persistent Volume)

**PV(Persistent Volume)**: 클러스터 관리자가 프로비저닝하거나, StorageClass를 통해 자동으로 생성되는 **실제 스토리지 리소스**이다. Pod의 라이프사이클과 독립적이다.

```yaml
apiVersion: v1
kind: PersistentVolume
spec:
  capacity:
    storage: 100Gi
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: gp3
  csi:
    driver: ebs.csi.aws.com
    volumeHandle: vol-0abc123
```

### PVC (Persistent Volume Claim)

**PVC(Persistent Volume Claim)**: 사용자(개발자)가 스토리지를 **요청**하는 오브젝트이다. 조건에 맞는 PV와 바인딩된다.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 50Gi
  storageClassName: gp3
```

### Access Mode — 스토리지 타입별 지원

**Access Mode**: PV에 대한 접근 방식을 정의한다. 실제로 어떤 모드를 사용할 수 있는지는 **스토리지 유형에 따라 결정**된다.

| 모드 | 약어 | 설명 |
|------|------|------|
| ReadWriteOnce | RWO | 단일 노드에서 읽기/쓰기 |
| ReadOnlyMany | ROX | 여러 노드에서 읽기 전용 |
| ReadWriteMany | RWX | 여러 노드에서 읽기/쓰기 |
| ReadWriteOncePod | RWOP | 단일 Pod에서 읽기/쓰기 (K8s 1.27+) |

#### 어떤 스토리지가 어떤 Access Mode를 지원하는가

| 스토리지 유형 | RWO | ROX | RWX | 이유 |
|--------------|-----|-----|-----|------|
| **AWS EBS** | O | X | X | 블록 디바이스는 한 번에 하나의 EC2 인스턴스에만 연결 가능 (io2 Block Express는 Multi-Attach 지원하나 제한적) |
| **AWS EFS** | O | O | O | NFS 기반 파일시스템이므로 여러 노드에서 동시 읽기/쓰기 가능 |
| **GCE Persistent Disk** | O | O | X | 블록 디바이스. ROX는 Multi-Attach로 읽기 전용 공유 가능 |
| **Azure Disk** | O | X | X | EBS와 동일하게 단일 노드 연결 |
| **Azure Files** | O | O | O | SMB/NFS 기반이므로 다중 노드 접근 가능 |
| **Ceph RBD** | O | O | X | 블록 스토리지 |
| **CephFS** | O | O | O | 분산 파일시스템이므로 다중 노드 접근 가능 |
| **NFS** | O | O | O | 네트워크 파일시스템의 설계상 다중 접근 가능 |

**선택 가이드**: 여러 Pod에서 동시에 읽고 써야 하는 경우(RWX) — 예: 공유 미디어 저장소, CMS 업로드 — 는 파일 스토리지(EFS, Azure Files, CephFS, NFS)를 사용해야 한다. 블록 스토리지(EBS, Azure Disk)는 기본적으로 RWO만 지원한다.

### Reclaim Policy

**Reclaim Policy**: PVC가 삭제되었을 때 바인딩되어 있던 PV를 어떻게 처리할지 정의한다.

| 정책 | 동작 | 사용 사례 |
|------|------|-----------|
| **Retain** | PVC 삭제 후 PV 유지 (데이터 보존, 관리자가 수동 정리) | 프로덕션 (데이터 보호) |
| **Delete** | PVC 삭제 시 PV와 실제 스토리지(EBS 볼륨 등)도 함께 삭제 | 개발/테스트 |
| **Recycle** | 데이터 삭제 후 재사용 (deprecated) | - |

---

## 3. StorageClass

### 왜 StorageClass가 필요한가

PV를 관리자가 미리 하나씩 수동으로 생성하는 것은 대규모 클러스터에서 비현실적이다. **StorageClass**는 **동적 프로비저닝(Dynamic Provisioning)** 을 정의하여, PVC가 생성될 때 PV를 자동으로 생성한다.

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-ssd
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  iops: "5000"
  throughput: "250"
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Delete
allowVolumeExpansion: true
```

### Volume Binding Mode

| 모드 | 동작 | 장점 |
|------|------|------|
| **Immediate** | PVC 생성 시 즉시 PV 바인딩 | 빠른 바인딩 |
| **WaitForFirstConsumer** | Pod 스케줄링 시 바인딩 | AZ 일치 보장 |

> `WaitForFirstConsumer`가 권장된다. 이유: EBS 같은 블록 스토리지는 특정 AZ에 생성되며, Pod는 해당 AZ의 노드에서만 해당 볼륨을 마운트할 수 있다. Immediate 모드에서는 PV가 AZ-a에 먼저 생성된 후 Pod가 AZ-b에 스케줄링되면 마운트가 실패한다. WaitForFirstConsumer는 Pod가 스케줄링될 노드의 AZ를 확인한 후 같은 AZ에 PV를 생성하므로 이 문제를 방지한다.

---

## 4. CSI (Container Storage Interface)

### 왜 CSI가 필요한가

K8s 초기에는 스토리지 드라이버가 K8s 코어 코드에 포함(in-tree)되어 있었다. 새로운 스토리지를 지원하려면 K8s 자체를 수정/릴리즈해야 했다. **CSI**는 스토리지 제공자와 K8s를 연결하는 **표준 인터페이스**로, 스토리지 벤더가 K8s 릴리즈와 독립적으로 드라이버를 개발/배포할 수 있게 했다.

| CSI Driver | 스토리지 | 특징 |
|------------|----------|------|
| EBS CSI | AWS EBS | 블록 스토리지, RWO |
| EFS CSI | AWS EFS | 파일 스토리지, RWX |
| GCE PD CSI | Google PD | GKE 블록 스토리지 |
| Ceph CSI | Ceph | 온프레미스, 블록/파일/오브젝트 |
| Longhorn | Longhorn | 경량 분산 스토리지, CNCF 프로젝트 |

---

## 5. ConfigMap

### 왜 ConfigMap이 필요한가

설정값(DB 호스트, 로그 레벨 등)을 컨테이너 이미지에 하드코딩하면, 환경(dev/staging/prod)마다 이미지를 따로 빌드해야 한다. **ConfigMap**은 비밀이 아닌 **설정 데이터**를 키-값 쌍으로 저장하여, 동일한 이미지를 환경별로 다른 설정으로 실행할 수 있게 한다.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config
data:
  DATABASE_HOST: "db-svc"
  LOG_LEVEL: "info"
  nginx.conf: |
    server {
      listen 80;
      location / { proxy_pass http://backend; }
    }
```

### 사용 방법

| 방식 | 용도 | 특징 |
|------|------|------|
| 환경변수 | 단순 키-값 설정 | Pod 생성 시 주입, 변경 시 Pod 재시작 필요 |
| 볼륨 마운트 | 설정 파일 (nginx.conf 등) | 파일로 마운트되며, ConfigMap 업데이트 시 자동 갱신 (수 분 지연) |
| Command Args | 컨테이너 실행 인자 | `$(CONFIG_KEY)` 형태로 참조 |

```yaml
# 환경변수로 사용
envFrom:
- configMapRef:
    name: app-config

# 볼륨으로 마운트
volumes:
- name: config
  configMap:
    name: app-config
```

---

## 6. Secret

### 왜 Secret이 필요한가

비밀번호, API 키 등 민감한 데이터를 ConfigMap에 저장하면 평문으로 노출된다. **Secret**은 **민감한 데이터** (비밀번호, API 키, 인증서)를 저장하며, RBAC으로 접근을 제한하고, etcd 암호화를 활성화할 수 있다.

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: db-credentials
type: Opaque
data:
  username: YWRtaW4=        # base64 인코딩
  password: cGFzc3dvcmQxMjM= # base64 인코딩
```

### Secret 보안 강화

**Base64 인코딩은 암호화가 아니다**. `echo 'YWRtaW4=' | base64 -d`로 즉시 복호화된다. Secret의 보안을 강화하려면 추가 조치가 필요하다.

| 문제 | 해결 방법 | 동작 방식 |
|------|-----------|-----------|
| Base64는 암호화가 아님 | etcd 암호화 활성화 (EncryptionConfiguration) | etcd에 저장될 때 AES-CBC 또는 AES-GCM으로 암호화 |
| RBAC 미설정 | Secret 접근 권한 최소화 | `get secret` 권한을 필요한 ServiceAccount에만 부여 |
| Git에 커밋 | SealedSecrets, SOPS로 암호화 후 저장 | 공개키로 암호화하여 Git에 저장, 클러스터 내 비밀키로만 복호화 |
| 외부 관리 | External Secrets Operator + Vault/AWS SM | 실제 시크릿 값을 클러스터 외부에서 관리 |

### External Secrets Operator

**External Secrets Operator(ESO)**: 외부 시크릿 관리 서비스(HashiCorp Vault, AWS Secrets Manager 등)의 값을 자동으로 K8s Secret으로 동기화하는 Operator이다.

```
┌─────────────┐     ┌──────────────────┐     ┌──────────┐
│ExternalSecret│────→│External Secrets  │────→│ Vault /  │
│ (K8s CRD)   │     │ Operator         │     │ AWS SM   │
└─────────────┘     └───────┬──────────┘     └──────────┘
                            │ 동기화
                    ┌───────┴──────────┐
                    │ K8s Secret       │ ← 자동 생성/갱신
                    │ (실제 값 포함)    │
                    └──────────────────┘
```

---

## 7. 임시 볼륨 (Ephemeral Volume)

| 유형 | 수명 | 용도 | 주의사항 |
|------|------|------|----------|
| **emptyDir** | Pod 수명과 동일 | 컨테이너 간 데이터 공유, 캐시, 정렬용 임시 공간 | Pod 삭제 시 데이터 삭제됨 |
| **hostPath** | 노드 파일시스템 | 노드 로그 접근, 개발 전용 | 보안 위험(노드 파일시스템 접근), 프로덕션 비권장 |
| **projected** | Pod 수명 | SA 토큰, ConfigMap, Secret 병합 | 여러 소스를 하나의 디렉토리에 마운트 |

---

## 8. 클라우드별 스토리지 매핑

| 유형 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 블록 (RWO) | EBS (gp3, io2) | Persistent Disk (pd-ssd) | Azure Disk (Premium SSD) |
| 파일 (RWX) | EFS | Filestore | Azure Files (Premium) |
| 오브젝트 | S3 (CSI Mountpoint) | GCS (CSI) | Blob Storage (CSI) |

### 실무 팁

| 권장 사항 | 이유 |
|-----------|------|
| PVC 용량은 여유 있게 설정 (사용률 85% 초과 시 알림, `allowVolumeExpansion: true` 필수) | 용량 부족 시 Pod가 I/O 에러로 중단될 수 있음 |
| 프로덕션 DB의 Reclaim Policy는 반드시 `Retain` | 실수로 PVC 삭제 시 데이터 보호. Delete 정책이면 EBS 볼륨 자체가 삭제됨 |
| EBS gp3는 gp2 대비 최대 20% 비용 절감 + 기본 3,000 IOPS 제공 | AWS 공식 가격 기준(2024). gp3는 IOPS와 처리량을 볼륨 크기와 독립적으로 설정 가능 |
| Secret을 Git에 저장할 때는 반드시 SealedSecrets 또는 SOPS로 암호화 | 평문 Secret이 Git 이력에 남으면 영구적으로 노출됨 |

---

## 참고문헌 (References)

- [Kubernetes Storage - Official Documentation](https://kubernetes.io/docs/concepts/storage/)
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Amazon EBS CSI Driver](https://docs.aws.amazon.com/eks/latest/userguide/ebs-csi.html)
- [External Secrets Operator](https://external-secrets.io/latest/)
- [ConfigMaps and Secrets](https://kubernetes.io/docs/concepts/configuration/)
- [Amazon EBS Volume Types](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volume-types.html)
- [Access Modes - Kubernetes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#access-modes)
