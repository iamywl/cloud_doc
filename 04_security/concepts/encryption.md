# 암호화와 키 관리

## 등장 배경

데이터 유출은 IT 역사에서 가장 빈번하고 비용이 큰 보안 사고 유형이다. IBM의 "Cost of a Data Breach Report 2023"에 따르면, 데이터 유출 사고의 평균 비용은 건당 445만 달러이며, 암호화를 적용한 조직은 그렇지 않은 조직보다 평균 피해 비용이 약 36만 달러 낮았다.

초기에는 데이터를 저장소에 평문(plaintext)으로 저장하는 것이 일반적이었다. 그러나 디스크 도난, 네트워크 도청, 내부자 접근 등으로 데이터가 유출되는 사고가 반복되면서, **저장 시(At-Rest)와 전송 중(In-Transit) 모두 암호화가 필수**라는 원칙이 확립되었다.

클라우드 환경에서는 추가적인 문제가 발생했다. 물리적 저장소를 CSP가 관리하므로, 고객은 "내 데이터가 CSP 직원이나 다른 테넌트에게 노출되지 않는가?"를 우려하게 되었다. 이를 해결하기 위해 **KMS(Key Management Service, 키 관리 서비스)**와 같은 중앙 집중식 암호화 키 관리 서비스가 등장했고, 고객이 암호화 키를 직접 제어하면서 CSP에게 데이터 관리를 위임할 수 있게 되었다.

## 1. 암호화 범위: 왜 세 가지 계층이 필요한가

데이터는 세 가지 상태로 존재하며, 각 상태에서 서로 다른 공격 벡터에 노출된다. 따라서 각 상태에 맞는 암호화 기법이 필요하다.

```
┌───────────────────────────────────────────┐
│  전송 중 암호화 (In-Transit)               │
│  → 공격 벡터: 네트워크 도청, MITM 공격     │
│  TLS 1.2/1.3 │ VPN(IPsec) │ mTLS         │
├───────────────────────────────────────────┤
│  저장 시 암호화 (At-Rest)                  │
│  → 공격 벡터: 디스크 탈취, 내부자 접근      │
│  서버 측(SSE) │ 클라이언트 측(CSE)          │
├───────────────────────────────────────────┤
│  사용 중 암호화 (In-Use) - 신기술          │
│  → 공격 벡터: 메모리 덤프, 사이드채널 공격   │
│  AWS Nitro Enclaves │ Confidential Computing│
└───────────────────────────────────────────┘
```

- **전송 중 암호화**: 데이터가 네트워크를 통해 이동할 때 도청을 방지한다. TLS(Transport Layer Security)는 클라이언트와 서버 사이에 암호화된 터널을 생성한다.
- **저장 시 암호화**: 디스크나 스토리지에 저장된 데이터를 보호한다. SSE(Server-Side Encryption, 서버 측 암호화)는 CSP 서버에서 데이터를 쓸 때 자동으로 암호화하고, 읽을 때 자동으로 복호화한다.
- **사용 중 암호화**: 메모리에서 처리되는 데이터를 보호하는 최신 기술이다. AWS Nitro Enclaves는 격리된 가상머신 내에서 데이터를 처리하여 호스트 OS에서도 접근할 수 없게 한다.

## 2. 전송 중 암호화

| 기술 | 용도 | 설명 |
|------|------|------|
| TLS 1.3 | HTTPS 통신 | ACM으로 인증서 무료 발급/자동 갱신 |
| VPN (IPsec) | 온프레미스 연결 | Site-to-Site VPN, Client VPN |
| mTLS | 서비스 간 통신 | 양방향 인증서 검증 (App Mesh, Istio) |
| Private Link | AWS 서비스 접근 | 인터넷 경유 없이 프라이빗 연결 |

- **TLS 1.3**: TLS 1.2 대비 핸드셰이크 과정이 2-RTT에서 1-RTT로 줄어 지연이 감소했고, 취약한 암호화 알고리즘(RC4, 3DES 등)이 제거되었다.
- **mTLS(mutual TLS)**: 일반 TLS는 서버만 인증서를 제시하지만, mTLS는 클라이언트도 인증서를 제시하여 양방향 인증을 수행한다. 마이크로서비스 간 통신에서 서비스 신원을 확인하는 데 사용한다.

### TLS 인증서 관리 (ACM)

ACM(AWS Certificate Manager)은 TLS 인증서를 무료로 발급하고 자동 갱신하는 서비스다.

```
[ACM] ──발급──→ [인증서]
                    │
        ┌───────────┼───────────┐
        ▼           ▼           ▼
   [CloudFront]  [ALB/NLB]  [API Gateway]
   (자동 갱신)   (자동 갱신)  (자동 갱신)

   주의: EC2에는 ACM 인증서 직접 배포 불가
         → EC2는 자체 인증서 또는 NLB/ALB 경유
```

## 3. 저장 시 암호화

### S3 서버 측 암호화 유형

| 유형 | 키 관리 | 특징 |
|------|---------|------|
| SSE-S3 | AWS 관리 | 가장 간단, S3 기본 암호화 (AES-256 사용) |
| SSE-KMS | KMS (고객/AWS 관리형) | 감사 추적, 키 로테이션, 세밀한 접근제어 |
| SSE-C | 고객 제공 (요청마다 전달) | 키 관리 전적으로 고객 책임 |
| CSE | 클라이언트 측 암호화 | 전송 전 암호화, S3는 암호문만 저장 |

- **SSE-S3**: AWS가 키를 완전히 관리한다. 고객은 키에 대한 제어권이 없지만, 설정이 가장 간단하다.
- **SSE-KMS**: 고객이 KMS를 통해 키를 관리한다. 키 사용 내역이 CloudTrail에 기록되어 "누가 언제 데이터를 복호화했는가"를 감사할 수 있다.
- **SSE-C**: 고객이 직접 암호화 키를 HTTP 요청 헤더에 포함하여 전달한다. AWS는 키를 저장하지 않으므로, 키를 분실하면 데이터를 영구적으로 복구할 수 없다.

### 주요 서비스별 암호화

| 서비스 | 암호화 방식 | 기본 활성화 |
|--------|-----------|------------|
| S3 | SSE-S3 (기본), SSE-KMS | O (2023~) |
| EBS | AES-256, KMS 지원 | 계정 설정으로 기본 활성화 가능 |
| RDS | TDE 또는 KMS | 생성 시 선택 (이후 변경 불가) |
| DynamoDB | AWS 소유 키 또는 KMS | O |
| EFS | KMS 기반 | 생성 시 설정 |
| Secrets Manager | KMS 연동 | O |

## 4. KMS 심화

### Envelope Encryption: 왜 DEK가 필요한가

KMS의 CMK(Customer Master Key, 고객 마스터 키)로 데이터를 직접 암호화하면 **최대 4KB**까지만 처리할 수 있다. 이는 KMS API가 네트워크 호출이며, 대용량 데이터를 매번 KMS 서버로 전송하면 지연과 비용이 급증하기 때문이다.

이 문제를 해결하기 위해 **Envelope Encryption(봉투 암호화)** 방식을 사용한다. 핵심 아이디어는 **데이터를 암호화하는 키(DEK)와 DEK를 암호화하는 키(CMK)를 분리**하는 것이다.

```
[CMK] ──GenerateDataKey──→ [DEK 평문 + DEK 암호문]
                                │
                    DEK 평문으로 데이터 암호화 (로컬에서 수행, 빠름)
                                │
                    DEK 평문 삭제 (메모리에서만 사용)
                                │
                    [암호화된 데이터 + DEK 암호문] 저장

복호화:
  [CMK] ──Decrypt──→ DEK 암호문 → DEK 평문
                                      │
                          DEK 평문으로 데이터 복호화 (로컬에서 수행)
```

**성능 이점**: DEK(Data Encryption Key, 데이터 암호화 키)를 로컬 메모리에서 사용하므로 AES-256 하드웨어 가속의 이점을 받을 수 있다. 1GB 파일을 암호화할 때, KMS API를 직접 사용하면 4KB씩 256,000번 네트워크 호출이 필요하지만, Envelope Encryption은 KMS API 호출 1번 + 로컬 AES 연산만 수행한다. AWS 공식 문서에 따르면, S3의 SSE-KMS도 내부적으로 Envelope Encryption을 사용하여 객체별로 고유한 DEK를 생성한다.

### 키 유형 비교

| 유형 | 관리 주체 | 자동 로테이션 | 비용 | 사용 예 |
|------|----------|-------------|------|---------|
| AWS 소유 키 | AWS | AWS 관리 | 무료 | DynamoDB 기본 |
| AWS 관리형 키 | AWS | 1년 | 무료 | `aws/s3`, `aws/ebs` |
| 고객 관리형 키 (CMK) | 고객 | 설정 가능 (1년) | $1/월 | 규제 요건, 세밀한 제어 |
| 외부 키 임포트 | 고객 | 수동 | $1/월 | 온프레미스 키 활용 |

### KMS 키 정책

KMS에서는 IAM 정책만으로는 키에 접근할 수 없다. 반드시 **키 정책(Key Policy, KMS 키에 직접 부착되는 리소스 기반 정책)**에서 IAM을 통한 접근을 허용해야 한다. 이는 키의 소유자가 명시적으로 접근을 통제할 수 있도록 하는 이중 안전장치다.

```
키 정책 = 리소스 기반 정책 (키에 직접 부착)

구성 요소:
  - Key Administrator: 키 관리 (생성/삭제/로테이션)
  - Key User: 키 사용 (암/복호화)
  - Key Grant: 임시 권한 위임 (다른 서비스에 일시적으로 키 사용 허용)

핵심: IAM 정책만으로는 KMS 접근 불가
      키 정책에서 IAM을 통한 접근을 허용해야 함
```

## 5. CloudHSM

CloudHSM(Hardware Security Module)은 전용 하드웨어 장비에서 암호화 키를 생성하고 관리하는 서비스다. KMS와 달리 고객이 HSM 장비를 단독으로 사용하며(단일 테넌트), **AWS조차 키에 접근할 수 없다**.

```
[KMS]                    [CloudHSM]
  │                          │
  관리형 서비스               전용 하드웨어 장비
  공유 테넌시                 단일 테넌트
  AWS가 H/W 관리             고객이 키 완전 제어
  FIPS 140-2 Level 3         FIPS 140-2 Level 3
  KMS API                    PKCS#11, JCE, CNG
                             AWS 접근 불가 (고객만)
```

- **FIPS 140-2 Level 3**: 미국 연방정보처리표준(Federal Information Processing Standard)의 암호화 모듈 보안 인증 등급이다. Level 3은 물리적 변조 시도 시 키를 자동 삭제하는 탬퍼 방지(tamper-evident) 기능을 요구한다.

| 사용 사례 | KMS | CloudHSM |
|----------|-----|----------|
| 일반 암호화 | 적합 | 과도 |
| 규제 요건 (FIPS Level 3) | 적합 | 적합 |
| 계약상 전용 HSM 필요 | 불가 | 적합 |
| SSL/TLS 오프로딩 | 불가 | 적합 |
| Oracle TDE 키 관리 | 불가 | 적합 |

## 6. 인증서 관리 전략

| 구분 | ACM (Public) | ACM (Private) | 자체 관리 |
|------|-------------|--------------|----------|
| 발급 | 무료 | CA당 $400/월 | 자체 CA 또는 외부 구매 |
| 갱신 | 자동 (DNS/이메일 검증) | 자동 | 수동 (만료 위험) |
| 배포 대상 | ALB, CloudFront, API GW | EC2, 컨테이너, IoT | 모든 리소스 |
| 사용 사례 | 공개 웹 서비스 | 내부 서비스 mTLS | 특수 요건 |

## 7. 암호화 설계 원칙

| 원칙 | 설명 |
|------|------|
| 기본 암호화 | 모든 저장소 암호화 기본 활성화 |
| 키 분리 | 환경별(dev/prod), 서비스별 별도 CMK |
| 자동 로테이션 | KMS 자동 로테이션 활성화 (1년) |
| 접근 감사 | KMS API 호출을 CloudTrail로 기록 |
| 키 삭제 보호 | 삭제 대기 기간 설정 (7~30일) |
| 재해 복구 | Multi-Region 키 또는 키 복제 전략 |

## 8. 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 키 관리 서비스 | KMS | Cloud KMS | Azure Key Vault |
| 전용 HSM | CloudHSM | Cloud HSM | Azure Dedicated HSM |
| 인증서 관리 | ACM | Certificate Manager | App Service Certificates |
| 시크릿 관리 | Secrets Manager | Secret Manager | Key Vault Secrets |
| 기밀 컴퓨팅 | Nitro Enclaves | Confidential VMs | Confidential Computing |

## 주의사항

- **KMS 스로틀링**: KMS API 호출에는 리전별 초당 요청 제한이 있다 (기본 5,500~30,000 TPS, AWS KMS 공식 문서 "Request quotas" 참조). 스로틀링이 발생하는 주요 원인은 대량의 S3 객체를 SSE-KMS로 암호화/복호화할 때 객체마다 KMS API를 호출하기 때문이다. **해결 방법**: (1) DEK 캐싱으로 KMS API 호출 최소화, (2) S3 Bucket Key 활성화로 KMS 호출을 최대 99% 절감 (AWS 공식 블로그, 2020), (3) KMS 쿼터 증가 요청.
- **RDS 암호화 제약**: RDS 인스턴스 생성 후 암호화 활성화 불가. 암호화된 스냅샷에서 복원하는 방식으로 마이그레이션 필요.
- **S3 버킷 키**: SSE-KMS 사용 시 S3 Bucket Key를 활성화하면 KMS API 호출을 최대 99% 절감한다 (AWS 공식 문서 참조). 동작 원리는 S3가 버킷 레벨의 DEK를 생성하여 일정 기간 캐싱하고, 개별 객체는 이 버킷 DEK에서 파생된 키로 암호화하는 방식이다.

---

## 참고문헌 (References)

- [AWS KMS 공식 문서](https://docs.aws.amazon.com/kms/latest/developerguide/)
- [AWS KMS Request Quotas](https://docs.aws.amazon.com/kms/latest/developerguide/requests-per-second.html)
- [AWS Encryption Best Practices 백서](https://docs.aws.amazon.com/whitepapers/latest/kms-best-practices/welcome.html)
- [AWS S3 Bucket Key 소개 블로그 (2020)](https://aws.amazon.com/blogs/aws/s3-bucket-keys-reduce-the-cost-of-server-side-encryption-with-aws-key-management-service-sse-kms/)
- [IBM Cost of a Data Breach Report 2023](https://www.ibm.com/reports/data-breach)
- [Google Cloud KMS 문서](https://cloud.google.com/kms/docs)
- [Azure Key Vault 문서](https://learn.microsoft.com/en-us/azure/key-vault/)
- [NIST SP 800-57 - Key Management Recommendations](https://csrc.nist.gov/publications/detail/sp/800-57-part-1/rev-5/final)
