# Terraform 멀티 환경 인프라 관리 예제

## 등장 배경

실제 서비스 운영에서는 최소 3개 환경(dev, staging, prod)이 필요하다. 문제는 이 환경들이 **구조는 동일하지만 설정값(인스턴스 크기, 노드 수, Multi-AZ 여부 등)이 다르다**는 점이다. 환경마다 완전히 별도의 Terraform 코드를 작성하면 코드 중복이 발생하고, 한 환경에서 수정한 내용을 다른 환경에 반영하는 것을 잊는 실수가 생긴다.

이 예제는 **모듈화**와 **환경 분리**를 통해 코드 중복을 최소화하면서 환경별 차이를 안전하게 관리하는 방법을 보여준다.

## 시나리오

dev/staging/prod 3개 환경의 AWS 인프라를 Terraform으로 관리한다. 모듈화와 환경 분리를 통해 코드 중복을 최소화한다.

## 디렉토리 구조 — 왜 이렇게 구성하는가

```
terraform/
├── modules/                  # 재사용 가능한 모듈 — 인프라의 "설계도"
│   ├── vpc/                  # 네트워크 모듈
│   │   ├── main.tf           # 리소스 정의
│   │   ├── variables.tf      # 입력 변수 (환경별로 달라지는 값)
│   │   └── outputs.tf        # 출력 값 (다른 모듈에서 참조)
│   ├── eks/                  # Kubernetes 클러스터 모듈
│   └── rds/                  # 데이터베이스 모듈
├── envs/                     # 환경별 설정 — 설계도에 "값"을 넣는 곳
│   ├── dev/
│   │   ├── main.tf           # 모듈 호출 + dev 전용 설정값
│   │   ├── variables.tf      # 변수 선언
│   │   ├── terraform.tfvars  # 환경별 값 (실제 숫자)
│   │   └── backend.tf        # State 저장 위치 (dev 전용 State)
│   ├── staging/
│   └── prod/
└── terragrunt.hcl            # (선택) DRY 설정 래퍼
```

이 구조에서 `modules/`는 "어떤 리소스를 만들 것인가"를 정의하고, `envs/`는 "그 리소스의 크기와 수량을 얼마로 할 것인가"를 정의한다. 모듈 코드를 한 번 작성하면 3개 환경에서 재사용한다.

## VPC 모듈 (modules/vpc/main.tf)

```hcl
variable "environment" { type = string }
variable "cidr_block"  { type = string }
variable "az_count"    { type = number, default = 2 }

resource "aws_vpc" "main" {
  cidr_block           = var.cidr_block
  enable_dns_hostnames = true
  tags = { Name = "${var.environment}-vpc" }
}

resource "aws_subnet" "public" {
  count             = var.az_count
  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(var.cidr_block, 8, count.index)
  availability_zone = data.aws_availability_zones.az.names[count.index]
  tags = { Name = "${var.environment}-public-${count.index}" }
}

resource "aws_subnet" "private" {
  count             = var.az_count
  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(var.cidr_block, 8, count.index + 10)
  availability_zone = data.aws_availability_zones.az.names[count.index]
  tags = { Name = "${var.environment}-private-${count.index}" }
}

output "vpc_id"             { value = aws_vpc.main.id }
output "public_subnet_ids"  { value = aws_subnet.public[*].id }
output "private_subnet_ids" { value = aws_subnet.private[*].id }
```

`cidrsubnet(var.cidr_block, 8, count.index)`는 CIDR 블록을 서브넷으로 분할하는 Terraform 내장 함수이다. 예: `10.2.0.0/16`을 8비트 추가하여 `10.2.0.0/24`, `10.2.1.0/24` 등으로 분할한다.

## 환경별 설정 (envs/prod/main.tf)

```hcl
module "vpc" {
  source      = "../../modules/vpc"
  environment = "prod"
  cidr_block  = "10.2.0.0/16"
  az_count    = 3              # prod는 3 AZ — 하나의 AZ가 장애 나도 서비스 유지
}

module "eks" {
  source           = "../../modules/eks"
  environment      = "prod"
  vpc_id           = module.vpc.vpc_id
  subnet_ids       = module.vpc.private_subnet_ids
  node_instance_type = "m5.xlarge"
  min_nodes        = 3
  max_nodes        = 10
}

module "rds" {
  source          = "../../modules/rds"
  environment     = "prod"
  vpc_id          = module.vpc.vpc_id
  subnet_ids      = module.vpc.private_subnet_ids
  instance_class  = "db.r6g.xlarge"
  multi_az        = true       # prod만 Multi-AZ — standby 인스턴스를 다른 AZ에 유지하여
                               # 주 인스턴스 장애 시 자동 failover
}
```

## 환경별 차이 (terraform.tfvars)

| 설정 | dev | staging | prod |
|------|-----|---------|------|
| AZ 수 | 2 | 2 | 3 |
| EKS 노드 타입 | t3.medium | m5.large | m5.xlarge |
| RDS 인스턴스 | db.t3.medium | db.r6g.large | db.r6g.xlarge |
| Multi-AZ | false | false | true |
| 최소 노드 수 | 1 | 2 | 3 |

dev는 비용을 최소화하고, staging은 prod와 유사한 구조(하지만 작은 사양)로, prod는 고가용성과 성능을 최우선으로 설정한다.

## Backend 설정 (envs/prod/backend.tf)

각 환경의 State 파일은 반드시 분리해야 한다. dev의 `terraform apply`가 prod State에 영향을 주면 안 되기 때문이다.

```hcl
terraform {
  backend "s3" {
    bucket         = "company-tf-state"
    key            = "prod/terraform.tfstate"    # 환경별 다른 key
    region         = "ap-northeast-2"
    dynamodb_table = "tf-lock"
    encrypt        = true
  }
}
```

## CI/CD 통합 (GitHub Actions)

```yaml
name: Terraform
on:
  pull_request:
    paths: ['terraform/**']    # terraform/ 디렉토리 변경 시에만 실행

jobs:
  plan:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        env: [dev, staging, prod]    # 3개 환경을 병렬로 Plan
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
      - run: |
          cd terraform/envs/${{ matrix.env }}
          terraform init
          terraform plan -out=plan.tfplan
      - name: PR에 Plan 결과 코멘트
        uses: borchero/terraform-plan-comment@v2
        with:
          plan-file: terraform/envs/${{ matrix.env }}/plan.tfplan
```

PR에 Plan 결과를 코멘트로 표시하면, 코드 리뷰어가 "이 변경으로 어떤 리소스가 생성/수정/삭제되는지"를 머지 전에 확인할 수 있다.

## 정책 검증 (Checkov)

**Checkov**는 Terraform 코드의 보안 모범 사례 준수 여부를 자동으로 검사하는 정적 분석 도구이다. 예: S3 버킷에 암호화가 설정되어 있는지, 보안 그룹이 0.0.0.0/0을 허용하지 않는지 등.

```yaml
      - name: 보안 정책 검사
        uses: bridgecrewio/checkov-action@master
        with:
          directory: terraform/envs/${{ matrix.env }}
          framework: terraform
          soft_fail: false    # 위반 시 파이프라인 실패
```

## Terragrunt으로 DRY 구성

**Terragrunt**은 Terraform의 래퍼(wrapper) 도구로, 환경 간 중복되는 backend 설정, provider 설정 등을 한 곳에서 관리할 수 있게 한다. DRY(Don't Repeat Yourself) 원칙을 Terraform에 적용한다.

```hcl
# terragrunt.hcl (루트) — 모든 환경에 공통 적용되는 설정
remote_state {
  backend = "s3"
  config = {
    bucket         = "company-tf-state"
    key            = "${path_relative_to_include()}/terraform.tfstate"
    region         = "ap-northeast-2"
    dynamodb_table = "tf-lock"
    encrypt        = true
  }
}

# envs/prod/terragrunt.hcl — prod 환경 전용 값
include "root" {
  path = find_in_parent_folders()
}
inputs = {
  environment = "prod"
  cidr_block  = "10.2.0.0/16"
}
```

`${path_relative_to_include()}`는 현재 디렉토리의 상대 경로를 반환한다. `envs/prod/`에서 실행하면 State key가 `envs/prod/terraform.tfstate`가 되어 환경별 자동 분리가 이루어진다.

## 실무 팁

```
1. Terraform Plan을 PR 코멘트로 반드시 공유한다
   - 예상치 못한 리소스 삭제/재생성을 사전에 발견
   - Infracost를 추가하면 비용 변화도 함께 표시 (예: "이 변경으로 월 $150 추가")

2. prod 환경은 반드시 수동 승인(Manual Approval)을 거친다
   - GitHub Environments의 Required Reviewers 활용
   - 최소 2인 이상 승인 정책 권장
   - dev/staging은 자동 apply 허용 가능

3. State 분리 기준
   - 네트워크 / 데이터베이스 / 애플리케이션별로 분리
   - Blast Radius 축소: 한 apply가 영향 주는 범위 제한
     예: 네트워크 State에서 실수로 VPC를 삭제해도 DB State는 영향 없음
   - 참조는 terraform_remote_state 또는 SSM Parameter Store

4. 환경별 비용 벤치마크 (예시, 2024년 서울 리전 기준)
   - dev: 월 $200~500 (최소 사양, 업무 시간만 가동)
   - staging: 월 $500~1,500 (prod 유사 사양)
   - prod: 월 $3,000+ (Multi-AZ, 고사양)
   (실제 비용은 서비스 규모에 따라 크게 달라진다)
```

---

> **관련 자료**: [IaC 개념](../concepts/iac.md) | [GitOps](../concepts/gitops.md)

---

## 참고문헌 (References)

- [Terraform 공식 문서 - Backend Configuration](https://developer.hashicorp.com/terraform/language/settings/backends/s3)
- [Terragrunt - DRY Terraform](https://terragrunt.gruntwork.io/docs/)
- [Checkov - IaC 보안 스캔](https://www.checkov.io/1.Welcome/Quick%20Start.html)
- [Infracost - 비용 추정](https://www.infracost.io/docs/)
- [HashiCorp Terraform Modules Registry](https://registry.terraform.io/)
