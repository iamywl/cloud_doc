# 상태 유지 애플리케이션 K8s 배포 예제

## 등장 배경

Stateless 애플리케이션(API 서버, 웹 프론트엔드)은 K8s의 Deployment로 쉽게 배포할 수 있다. 그러나 **데이터베이스, 캐시, 메시지 큐** 같은 Stateful 애플리케이션은 다음과 같은 추가 요구사항이 있어 배포와 운영이 훨씬 복잡하다:

- **데이터 영속성**: Pod가 재시작되어도 데이터가 유지되어야 함
- **고유 ID**: DB의 Primary/Replica를 구분해야 함
- **자동 페일오버**: Primary 장애 시 수 초 내에 Replica를 승격해야 함
- **백업/복구**: 데이터 손실에 대비한 정기 백업과 시점 복구(PITR)

이 예제에서는 PostgreSQL과 Redis를 K8s에 배포하며, 이러한 요구사항을 어떻게 해결하는지 다룬다.

---

## 시나리오

PostgreSQL Primary-Replica 클러스터와 Redis 캐시를 K8s에 배포한다. 데이터 영속성, 고가용성, 자동 페일오버를 보장해야 한다.

---

## 1. PostgreSQL 배포 (CloudNativePG Operator)

### 왜 Operator를 사용하는가

StatefulSet으로 PostgreSQL을 직접 배포할 수 있지만, 페일오버, 백업, 버전 업그레이드 같은 **Day-2 운영을 수동으로 처리해야 한다**. Primary가 죽었을 때 "어떤 Replica를 승격할지, 나머지 Replica를 어떻게 재구성할지" 를 스크립트로 구현하는 것은 복잡하고 오류가 발생하기 쉽다.

**CloudNativePG**: CNCF Sandbox 프로젝트로, PostgreSQL 운영 전문 지식을 K8s Operator로 구현한 것이다.

| 항목 | 직접 관리 (StatefulSet) | Operator (CloudNativePG) |
|------|------------------------|--------------------------|
| 페일오버 | 수동 또는 스크립트 | 자동 감지 + 승격 (~10초) |
| 백업 | CronJob 직접 구성 | CRD로 선언적 관리 |
| 롤링 업데이트 | 수동 순서 관리 | 자동 (Replica → Primary) |
| 모니터링 | 직접 구성 | 내장 Prometheus 메트릭 제공 |

### CloudNativePG 클러스터 정의

```yaml
apiVersion: postgresql.cnpg.io/v1
kind: Cluster
metadata:
  name: pg-cluster
spec:
  instances: 3          # 1 Primary + 2 Replica
  
  postgresql:
    parameters:
      max_connections: "200"
      shared_buffers: "512MB"
  
  storage:
    size: 100Gi
    storageClass: gp3-encrypted
  
  backup:
    barmanObjectStore:
      destinationPath: s3://pg-backup/cluster1
      s3Credentials:
        accessKeyId:
          name: s3-creds
          key: ACCESS_KEY_ID
      wal:
        compression: gzip
    retentionPolicy: "30d"
  
  resources:
    requests:
      cpu: "1"
      memory: "2Gi"
    limits:
      cpu: "2"
      memory: "4Gi"
  
  affinity:
    topologyKey: topology.kubernetes.io/zone  # AZ 분산
```

### 자동 페일오버 흐름

```
정상 상태:
  pg-cluster-1 (Primary, AZ-a) ← 쓰기
  pg-cluster-2 (Replica, AZ-b) ← 읽기
  pg-cluster-3 (Replica, AZ-c) ← 읽기

Primary 장애 시:
  1. Operator가 Primary 헬스체크 실패 감지 (~10초)
  2. 가장 최신 WAL을 가진 Replica를 Primary로 승격
  3. 나머지 Replica가 새 Primary를 바라봄
  4. Service 엔드포인트 자동 업데이트
  5. 기존 Primary Pod 재시작 후 Replica로 합류
```

#### WAL(Write-Ahead Log)이란

**WAL(Write-Ahead Log)**: PostgreSQL이 데이터를 변경하기 전에 **먼저 로그 파일에 변경 내용을 기록**하는 메커니즘이다.

WAL이 필요한 이유:
1. **장애 복구**: 데이터 파일에 쓰기 도중 PostgreSQL이 비정상 종료되면, 재시작 시 WAL을 재생(replay)하여 미완료 트랜잭션을 롤백하고 완료된 트랜잭션을 복구한다.
2. **복제(Replication)**: Primary의 WAL을 Replica에 전송하여 동일한 데이터를 유지한다. Replica는 수신된 WAL을 순서대로 재생하여 Primary와 동기화한다.
3. **시점 복구(PITR)**: 전체 백업 + 이후의 WAL을 순서대로 재생하면 특정 시점의 상태로 복구할 수 있다.

Operator가 "가장 최신 WAL을 가진 Replica"를 승격하는 이유: 해당 Replica가 Primary와 가장 가까운 상태이므로 데이터 손실이 최소화된다.

---

## 2. Redis 배포 (StatefulSet)

### 왜 Redis에 StatefulSet을 사용하는가

Redis는 인메모리 데이터 저장소이지만, RDB/AOF 파일로 디스크에 지속하는 경우 Pod별 전용 스토리지가 필요하다. 또한 Sentinel이 각 인스턴스를 식별하려면 고정된 네트워크 ID가 필요하다.

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: redis
spec:
  serviceName: redis-headless
  replicas: 3
  selector:
    matchLabels:
      app: redis
  template:
    spec:
      containers:
      - name: redis
        image: redis:7.2-alpine
        ports:
        - containerPort: 6379
        command: ["redis-server", "/conf/redis.conf"]
        resources:
          requests:
            cpu: "500m"
            memory: "1Gi"
        volumeMounts:
        - name: data
          mountPath: /data
        - name: config
          mountPath: /conf
      volumes:
      - name: config
        configMap:
          name: redis-config
  volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes: ["ReadWriteOnce"]
      storageClassName: gp3
      resources:
        requests:
          storage: 20Gi
```

### Redis Sentinel 구성

**Redis Sentinel**: Redis의 고가용성 솔루션으로, Primary를 모니터링하고 장애 시 자동으로 Replica를 Primary로 승격하는 역할을 한다.

```
┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│ Sentinel    │  │ Sentinel    │  │ Sentinel    │
│ (감시/투표) │  │ (감시/투표) │  │ (감시/투표) │
└──────┬──────┘  └──────┬──────┘  └──────┬──────┘
       │                │                │
┌──────┴──────┐  ┌──────┴──────┐  ┌──────┴──────┐
│ redis-0     │  │ redis-1     │  │ redis-2     │
│ (Primary)   │  │ (Replica)   │  │ (Replica)   │
│ [PVC 20Gi]  │  │ [PVC 20Gi]  │  │ [PVC 20Gi]  │
└─────────────┘  └─────────────┘  └─────────────┘
```

#### Sentinel 투표 과정

**왜 Sentinel이 최소 3개 필요한가**: Sentinel도 etcd의 Raft와 마찬가지로 **과반수 투표(Quorum)** 로 페일오버를 결정한다. 2개의 Sentinel에서는 1개가 다운되면 과반수를 달성할 수 없어 페일오버가 불가능하다.

| Sentinel 수 | Quorum (과반수) | 허용 가능 장애 |
|-------------|----------------|---------------|
| 3 | 2 | 1대 장애까지 페일오버 가능 |
| 5 | 3 | 2대 장애까지 페일오버 가능 |

**투표 과정**:

```
1. Primary 장애 감지:
   - 각 Sentinel이 Primary에 1초 간격으로 PING 전송
   - 응답 없으면 해당 Sentinel이 SDOWN(Subjectively Down) 판정
     (단일 Sentinel의 주관적 판단)

2. 객관적 판정:
   - SDOWN 판정한 Sentinel이 다른 Sentinel에 확인 요청
   - quorum 수 이상의 Sentinel이 동의하면 ODOWN(Objectively Down) 확정
     (과반수의 객관적 판단)

3. 리더 선출:
   - ODOWN 확정 후, Sentinel 중 1개가 페일오버를 실행할 리더로 선출됨
   - 리더 선출도 과반수 투표로 결정 (Raft와 유사한 방식)

4. 페일오버 실행:
   - 리더 Sentinel이 Replica 중 최신 데이터를 가진 인스턴스를 선택
   - 해당 Replica에 SLAVEOF NO ONE 명령을 전송하여 Primary로 승격
   - 나머지 Replica를 새 Primary에 연결
   - 클라이언트에 새 Primary 주소 알림
```

프로덕션에서는 **최소 3개의 Sentinel을 서로 다른 노드(AZ)에 배치**해야 한다. Sentinel이 Redis 인스턴스와 동일한 노드에 있으면, 노드 장애 시 Sentinel도 함께 다운되어 투표가 불가능해진다.

---

## 3. 스토리지 설계

### 왜 암호화된 고성능 SSD가 필요한가

DB의 디스크 I/O 성능은 쿼리 응답 시간에 직접 영향을 미친다. 또한 DB에 저장되는 데이터는 민감한 경우가 많아 저장 시 암호화(encryption at rest)가 필수이다.

```yaml
# 암호화된 고성능 SSD
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: gp3-encrypted
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  encrypted: "true"
  iops: "5000"
  throughput: "250"
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Retain    # 데이터 보호
allowVolumeExpansion: true
```

**gp3 파라미터 설명**:
- `iops: "5000"`: 초당 I/O 작업 수. gp3 기본값 3,000에서 5,000으로 증가. PostgreSQL의 동시 쿼리 처리에 필요
- `throughput: "250"`: 초당 처리량(MB/s). gp3 기본값 125MB/s에서 250MB/s로 증가. 대용량 순차 읽기(백업, WAL 복구)에 필요
- AWS 가격(2024, ap-northeast-2 기준): gp3 기본은 $0.08/GB-month, 추가 IOPS는 $0.005/IOPS-month

### 볼륨 확장

```bash
# PVC 용량 확장 (다운타임 없음)
kubectl patch pvc data-pg-cluster-1 \
  -p '{"spec":{"resources":{"requests":{"storage":"200Gi"}}}}'
```

EBS gp3는 온라인 볼륨 확장을 지원한다. Pod를 재시작하지 않고 PVC spec만 변경하면 EBS CSI 드라이버가 자동으로 볼륨을 확장한다.

---

## 4. 백업/복구 전략

### 왜 여러 종류의 백업이 필요한가

단일 백업 방식은 복구 시나리오를 모두 커버하지 못한다. WAL 아카이브는 실시간이지만 전체 백업 없이는 복구할 수 없고, 전체 백업만으로는 마지막 백업 이후의 데이터를 복구할 수 없다.

| 유형 | 주기 | 보존 | 도구 | 목적 |
|------|------|------|------|------|
| WAL 아카이브 | 실시간 | 7일 | CloudNativePG → S3 | 시점 복구(PITR)를 위한 연속 로그 |
| 전체 백업 | 일 1회 | 30일 | CloudNativePG barman | PITR의 시작점(base backup) |
| PVC 스냅샷 | 일 1회 | 14일 | VolumeSnapshot | 빠른 전체 복구, 테스트 환경 구성 |
| etcd 백업 | 6시간 | 7일 | etcdctl snapshot | K8s 클러스터 자체의 상태 복구 |

### 시점 복구 (PITR)

**PITR(Point-In-Time Recovery)**: 전체 백업을 기반으로, 특정 시점까지의 WAL을 순서대로 재생하여 원하는 시점의 DB 상태를 복구하는 기술이다.

```yaml
# 특정 시점으로 복구 (새 클러스터 생성)
apiVersion: postgresql.cnpg.io/v1
kind: Cluster
metadata:
  name: pg-restored
spec:
  instances: 3
  bootstrap:
    recovery:
      source: pg-cluster
      recoveryTarget:
        targetTime: "2026-04-01T10:00:00Z"  # 이 시점으로 복구
```

복구 과정:
1. `targetTime` 이전의 가장 최근 전체 백업을 S3에서 다운로드
2. 해당 시점부터 `targetTime`까지의 WAL을 순서대로 재생
3. 새 클러스터(`pg-restored`)로 생성. 기존 클러스터에 영향 없음

---

## 5. 모니터링

### PostgreSQL 핵심 지표

| 지표 | 임계값 | 의미 | 대응 방법 |
|------|--------|------|-----------|
| Replication Lag | > 1초 | Replica가 Primary보다 1초 이상 뒤처짐 | 네트워크/디스크 I/O 확인, Replica 리소스 증가 |
| Active Connections | > 80% max | 연결 풀 부족 임박 | PgBouncer 도입 또는 max_connections 증가 |
| Transaction Rate | 급변 | 이상 트래픽 (버그, 공격 등) | 쿼리 분석, 원인 파악 |
| Disk Usage | > 80% | 용량 부족 경고 | PVC 확장, VACUUM 실행 |

### Redis 핵심 지표

| 지표 | 임계값 | 의미 | 대응 방법 |
|------|--------|------|-----------|
| Memory Usage | > 80% maxmemory | 메모리 부족 | maxmemory 증가 또는 eviction 정책 확인 |
| Hit Rate | < 90% | 캐시 효율 저하 | TTL 조정, 캐시 키 패턴 분석 |
| Evicted Keys | 증가 추세 | 메모리 부족으로 키가 삭제되고 있음 | 메모리 증가 또는 불필요한 키 정리 |
| Connected Clients | > 1000 | 연결 과다 | 연결 풀링 도입, 불필요한 연결 정리 |

---

## 6. 운영 고려사항

| 항목 | 권장 사항 | 이유 |
|------|-----------|------|
| **PDB** | minAvailable: 2 (최소 2개 Pod 유지) | 노드 drain 시에도 Primary + 최소 1개 Replica 유지 |
| **리소스** | Request = Limit (Guaranteed QoS) | DB Pod가 다른 Pod에 의해 리소스를 빼앗기지 않도록 보장. Burstable QoS에서는 OOM Kill 우선순위가 높아짐 |
| **Taint** | DB 전용 노드 격리 (app=db:NoSchedule) | DB 워크로드와 앱 워크로드의 리소스 경합 방지. DB의 I/O와 메모리가 다른 Pod에 영향받지 않음 |
| **Anti-Affinity** | AZ 분산 배치 (필수) | 단일 AZ 장애 시에도 Primary 또는 Replica가 다른 AZ에서 동작 |
| **업그레이드** | Replica → Primary 순서 (CloudNativePG 자동) | Replica를 먼저 업그레이드하여 검증하고, 마지막에 Primary를 업그레이드하여 위험 최소화 |

**QoS Class(Quality of Service Class)**: K8s가 메모리 부족 시 어떤 Pod를 먼저 종료할지 결정하는 우선순위. Request = Limit이면 **Guaranteed**(최고 우선순위), 그렇지 않으면 **Burstable** 또는 **BestEffort**(최저)이다. DB Pod는 반드시 Guaranteed QoS를 사용해야 한다.

---

## 참고문헌 (References)

- [CloudNativePG Documentation](https://cloudnative-pg.io/documentation/)
- [Redis on Kubernetes - Best Practices](https://redis.io/docs/latest/operate/kubernetes/)
- [StatefulSet - Kubernetes Documentation](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Persistent Volumes - Kubernetes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Amazon EBS CSI Driver](https://docs.aws.amazon.com/eks/latest/userguide/ebs-csi.html)
- [Redis Sentinel Documentation](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [PostgreSQL WAL Documentation](https://www.postgresql.org/docs/current/wal-intro.html)
