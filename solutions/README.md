# 클라우드 면접 풀이집

> 개념 설명부터 차근차근 정리한 풀이집입니다.
>
> 관련 개념을 **링크로 연결**하여 나무위키처럼 탐색할 수 있습니다.

---

## 카테고리별 풀이

| # | 카테고리 | 핵심 개념 | 문제집 |
|---|---------|----------|--------|
| 01 | [네트워킹](01_networking.md) | VPC, 서브넷, DNS/CDN, VPN/DC, 로드밸런서, 서비스메시, Zero Trust | [문제](../questions/01_networking.md) |
| 02 | [컴퓨팅](02_computing.md) | EC2 인스턴스, 비용최적화, 오토스케일링, EBS, 서버리스, 컨테이너, 가상화 | [문제](../questions/02_computing.md) |
| 03 | [스토리지·DB](03_storage_db.md) | S3, RDBMS/NoSQL, CAP, 샤딩, 복제지연, CQRS, 분산트랜잭션, 마이그레이션 | [문제](../questions/03_storage_db.md) |
| 04 | [보안](04_security.md) | 공유책임모델, IAM, 암호화, WAF/DDoS, Secrets, 컨테이너보안, 침해대응 | [문제](../questions/04_security.md) |
| 05 | [아키텍처 설계](05_architecture.md) | 아키텍처패턴, MSA, 이벤트드리븐, 분산시스템패턴, 시스템설계실전 | [문제](../questions/05_architecture.md) |
| 06 | [컨테이너·K8s](06_container_k8s.md) | Docker, K8s아키텍처, 워크로드, 네트워킹, 스케일링, 보안, 운영 | [문제](../questions/06_container_k8s.md) |
| 07 | [DevOps·CI/CD](07_devops_cicd.md) | CI/CD, 브랜칭, IaC/Terraform, GitOps, 배포전략, Chaos, SRE | [문제](../questions/07_devops_cicd.md) |
| 08 | [모니터링·SRE](08_monitoring_sre.md) | Observability, Prometheus, Golden Signals, 트레이싱, 알림, SLO | [문제](../questions/08_monitoring_sre.md) |
| 09 | [대규모 시스템](09_large_scale.md) | 캐싱, 메시지큐, 검색, 데이터처리, 글로벌아키텍처, CDN | [문제](../questions/09_large_scale.md) |
| 10 | [시나리오·실무](10_scenario.md) | 트러블슈팅, 비용최적화, MSA전환, 멀티클라우드, On-Call | [문제](../questions/10_scenario.md) |

---

## 활용법

각 풀이 문서는 다음 구조로 되어 있습니다:

1. **개념 설명**: 해당 주제의 핵심 원리를 처음부터 설명
2. **내부 링크**: 같은 문서 내 관련 개념으로 바로 이동 (앵커 링크)
3. **외부 링크**: 다른 풀이집이나 개념서로 이동 (파일 간 링크)
4. **문제 연결**: 각 개념 설명 끝에 관련 문제로 돌아가는 링크

```
예시: "캐싱 전략" 풀이를 읽다가
  → "Redis" 링크 클릭 → 스토리지·DB 풀이집으로 이동
  → "로드밸런서" 링크 클릭 → 네트워킹 풀이집으로 이동
  → "개념서" 링크 클릭 → system_design 원본 문서로 이동
```

---

[메인 README로 돌아가기](../README.md) | [개념서](../system_design/) | [문제집](../questions/)
