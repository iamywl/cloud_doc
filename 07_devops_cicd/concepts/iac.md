# Infrastructure as Code (IaC)

## 등장 배경

클라우드 이전 시대에는 서버를 프로비저닝(provisioning, 인프라 자원을 사용 가능한 상태로 준비하는 과정)하려면 물리 서버를 주문하고, 데이터센터에 설치하고, OS를 설치하고, 네트워크를 설정하는 데 수주~수개월이 걸렸다.

클라우드가 등장하면서 AWS 콘솔에서 클릭 몇 번으로 수 분 만에 서버를 생성할 수 있게 되었지만, 새로운 문제가 발생했다:

1. **구성 드리프트(Configuration Drift)**: 콘솔에서 수동으로 설정한 인프라는 시간이 지나면서 문서와 실제 상태가 어긋난다. 누군가 콘솔에서 보안 그룹 규칙을 변경했는데 문서에 반영하지 않으면, 문서를 보고 재현한 환경은 원본과 다르다.
2. **스노우플레이크 서버(Snowflake Server)**: 서버마다 미세한 설정 차이가 축적되어 "이 서버에서만 되고 저 서버에서는 안 되는" 상황이 발생한다.
3. **감사 불가**: 누가, 언제, 왜 어떤 변경을 했는지 추적할 수 없다.

IaC는 이 문제를 해결하기 위해 등장했다. **인프라의 원하는 상태(Desired State)를 코드로 선언하고, 도구가 실제 인프라를 그 상태로 맞추는 방식**이다. 코드이므로 Git으로 버전 관리하고, PR로 코드 리뷰하고, CI/CD로 자동 적용할 수 있다.

## IaC의 핵심 원리 — 왜 State가 필수인가 (Why)

IaC 도구(특히 Terraform)가 동작하려면 **"현재 클라우드에 실제로 존재하는 리소스"와 "코드에 선언된 원하는 리소스"를 비교**할 수 있어야 한다. 이 비교를 위해 State(상태 파일)가 존재한다.

### State가 필요한 이유

클라우드 API는 "내가 관리하는 리소스 목록"을 알려주지 않는다. AWS 계정에 VPC가 10개 있을 때, 그중 어떤 것이 Terraform이 만든 것이고 어떤 것이 수동으로 만든 것인지 클라우드 API만으로는 구분할 수 없다. State 파일은 이 매핑 정보를 저장한다:

```
State 파일의 역할:
  코드 리소스 ID         ↔  클라우드 실제 리소스 ID
  aws_vpc.main          ↔  vpc-0abc123def456
  aws_subnet.public[0]  ↔  subnet-0xyz789abc
```

`terraform plan`을 실행하면 다음 3가지를 비교한다:
1. **코드(.tf 파일)**: 원하는 상태
2. **State 파일**: Terraform이 마지막으로 알고 있는 상태
3. **클라우드 API 조회**: 실제 현재 상태

이 3자 비교를 통해 "무엇을 생성/수정/삭제해야 하는지" 계산한다.

### Backend의 역할

**Backend**란 State 파일을 저장하는 장소이다. 기본값은 로컬 파일(`terraform.tfstate`)이지만, 팀 협업 시에는 원격 Backend를 사용해야 한다. 여러 사람이 동시에 로컬 State를 수정하면 State가 꼬여서 인프라가 망가질 수 있기 때문이다.

```hcl
# 원격 Backend 설정 (팀 협업 필수)
terraform {
  backend "s3" {
    bucket         = "my-tf-state"
    key            = "prod/terraform.tfstate"
    region         = "ap-northeast-2"
    dynamodb_table = "tf-lock"    # 동시 수정 방지 — DynamoDB에 Lock 레코드를 생성하여
                                  # 다른 사람이 동시에 apply하는 것을 차단한다
    encrypt        = true         # State에는 DB 비밀번호 등 민감 정보가 평문으로
                                  # 포함될 수 있으므로 반드시 암호화한다
  }
}
```

### Drift(드리프트)가 발생하는 원인

드리프트란 코드에 선언된 상태와 실제 클라우드 인프라의 상태가 달라지는 현상이다. 주요 발생 원인:

1. **수동 콘솔 변경**: 누군가 긴급 상황에서 AWS 콘솔에서 직접 보안 그룹 규칙을 추가했지만 코드에 반영하지 않음
2. **자동 업데이트**: 클라우드 공급자가 관리형 서비스(RDS 등)의 마이너 버전을 자동 업그레이드
3. **다른 도구의 변경**: Terraform이 아닌 다른 IaC 도구나 스크립트가 같은 리소스를 수정

드리프트를 방치하면 `terraform plan` 결과가 예측 불가능해진다. 정기적으로(예: 일 1회) `terraform plan`을 실행하고, 차이가 발견되면 코드를 업데이트하거나 수동 변경을 되돌려야 한다.

## IaC의 동작 방식 (How) — 선언적 vs 명령적

**선언적(Declarative)** 방식은 "원하는 최종 상태"를 기술한다. 도구가 현재 상태와 비교하여 필요한 작업을 자동 결정한다 (예: Terraform, CloudFormation).

**명령적(Imperative)** 방식은 "수행할 작업 순서"를 기술한다. "이 패키지를 설치하고, 이 파일을 복사하고, 이 서비스를 시작하라" (예: Ansible).

```
전통적 방식: 콘솔 클릭 → 문서 기록 → 수동 재현 (불일치 발생)
IaC 방식:    코드 작성 → Git 관리 → 자동 적용 (일관성 보장)
```

## Terraform 핵심 워크플로우

```
Write (.tf) → Init (플러그인) → Plan (변경 미리보기) → Apply (적용)
                                     ↓
                              terraform.tfstate (상태 저장)
```

- **Init**: Provider 플러그인(AWS, GCP 등 클라우드 API를 호출하는 라이브러리)을 다운로드하고 Backend를 초기화한다
- **Plan**: State와 코드를 비교하여 변경 사항을 계산하고 화면에 표시한다. 실제 인프라에는 아무 변경도 하지 않는다
- **Apply**: Plan 결과를 실제 클라우드 API를 호출하여 인프라에 적용하고, 결과를 State 파일에 기록한다

## IaC 도구 비교 (What)

| 도구 | 언어 | 접근 방식 | 멀티클라우드 | 상태 관리 |
|------|------|-----------|-------------|-----------|
| **Terraform** | HCL | 선언적 | O | State 파일 |
| **CloudFormation** | JSON/YAML | 선언적 | X (AWS) | 스택 |
| **Pulumi** | TS/Python/Go | 선언적+명령적 | O | Pulumi Cloud |
| **CDK** | TS/Python 등 | 명령적→선언적 | X (AWS) | CloudFormation |
| **Ansible** | YAML | 명령적 | O | 없음 (멱등성) |
| **Crossplane** | YAML (K8s CRD) | 선언적 | O | K8s etcd |

**멱등성(Idempotency)**이란 같은 작업을 여러 번 실행해도 결과가 동일한 성질이다. Ansible은 State 파일 없이 멱등성으로 일관성을 유지한다 — 예를 들어 "nginx를 설치하라"를 10번 실행해도 nginx는 1번만 설치된다.

### 상태(State) 관리 모범 사례

| 모범 사례 | 설명 |
|-----------|------|
| 원격 Backend | S3 + DynamoDB Lock으로 팀 공유 |
| 환경 분리 | dev/staging/prod 별도 State |
| 서비스 분리 | network/database/app 별도 State — 한 apply의 영향 범위(Blast Radius)를 축소 |
| Drift Detection | 정기적 `terraform plan`으로 수동 변경 감지 |

## 모듈화 전략

**모듈(Module)**이란 관련된 리소스를 하나의 재사용 가능한 패키지로 묶은 것이다. 함수처럼 입력(variables)을 받고 출력(outputs)을 반환한다.

```
modules/
├── vpc/           # 네트워크 모듈
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
├── eks/           # Kubernetes 클러스터 모듈
└── rds/           # 데이터베이스 모듈

# 모듈 사용 예시
module "vpc" {
  source      = "./modules/vpc"
  cidr_block  = "10.0.0.0/16"
  environment = "prod"
}
```

## 환경 관리 패턴

| 패턴 | 방식 | 장단점 |
|------|------|--------|
| **Workspace** | `terraform workspace` 명령 | 간단하지만 환경 차이 표현 제한 |
| **디렉토리 분리** | envs/dev, envs/prod | 명확하지만 코드 중복 가능 |
| **Terragrunt** | DRY 설정 래퍼 | 중복 제거, 학습 곡선 존재 |

## 정책 검증 도구

```
코드 작성 → 정책 검증 → Plan → 승인 → Apply

정책 검증 도구:
  - OPA/Conftest: 범용 정책 엔진 (Rego 언어로 규칙 작성)
  - Sentinel: Terraform Enterprise 전용 정책 엔진
  - Checkov/tfsec: 보안 모범 사례 자동 검사 (예: S3 버킷 퍼블릭 접근 차단 여부)
  - Infracost: 비용 추정 (PR 코멘트로 "이 변경으로 월 $50 추가" 표시)
```

## CloudFormation vs Terraform

| 비교 항목 | CloudFormation | Terraform |
|-----------|---------------|-----------|
| 클라우드 지원 | AWS 전용 | 멀티클라우드 |
| 상태 관리 | AWS 자동 관리 (사용자가 State를 신경 쓸 필요 없음) | 사용자 관리 필요 (S3 Backend 등 직접 설정) |
| Drift Detection | 내장 지원 (콘솔에서 클릭으로 확인) | `plan` 명령으로 수동 확인 |
| 롤백 | 자동 롤백 지원 (스택 생성 실패 시 이전 상태로) | 수동 (이전 버전 apply) |
| 모듈 공유 | Nested Stack | Terraform Registry |

## Pulumi 특징

Pulumi는 HCL 같은 전용 언어 대신 일반 프로그래밍 언어(TypeScript, Python, Go 등)로 인프라를 정의할 수 있는 IaC 도구이다.

```python
# Pulumi: 일반 프로그래밍 언어로 인프라 정의
import pulumi_aws as aws

vpc = aws.ec2.Vpc("my-vpc", cidr_block="10.0.0.0/16")

# 조건문, 반복문, 함수 등 자유롭게 활용 가능
for i in range(3):
    aws.ec2.Subnet(f"subnet-{i}",
        vpc_id=vpc.id,
        cidr_block=f"10.0.{i}.0/24")
```

## 주의사항

```
1. State 파일에는 민감 정보(DB 비밀번호 등)가 평문으로 포함될 수 있다
   → 반드시 원격 Backend + 암호화 설정
   → Terraform은 리소스 생성 시 사용된 모든 속성을 State에 기록하므로,
     aws_db_instance의 password 필드도 State에 남는다

2. terraform destroy는 매우 위험
   → CI/CD에서 destroy 명령 실행 금지 정책 수립
   → lifecycle { prevent_destroy = true } 활용 — 실수로 destroy해도 Terraform이 거부한다

3. 모듈 버전을 고정하지 않으면 예기치 않은 변경 발생
   → source = "hashicorp/consul/aws" version = "~> 0.1.0"

4. 클라우드별 IaC 네이티브 서비스
   - AWS: CloudFormation, CDK
   - GCP: Deployment Manager, Config Connector
   - Azure: ARM Templates, Bicep
```

---

> **관련 자료**: [Terraform 멀티 환경 예제](../examples/terraform_multi_env.md) | [GitOps](gitops.md)

---

## 참고문헌 (References)

- [Terraform 공식 문서](https://developer.hashicorp.com/terraform/docs)
- [Terraform Best Practices](https://developer.hashicorp.com/terraform/cloud-docs/recommended-practices)
- [AWS CloudFormation 사용자 가이드](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/Welcome.html)
- [Crossplane 공식 문서 - CNCF 프로젝트](https://docs.crossplane.io/)
- [Pulumi 공식 문서](https://www.pulumi.com/docs/)
