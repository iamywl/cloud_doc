# 검색 엔진 (Search Engine)

## 등장 배경

데이터베이스의 기본 검색은 `SELECT * FROM articles WHERE content LIKE '%클라우드%'` 와 같은 방식이다. 이 쿼리는 **모든 행을 순차적으로 스캔(Full Table Scan)**하므로 데이터가 100만 건이면 100만 번의 문자열 비교가 필요하다. 또한 "클라우드 컴퓨팅"으로 검색하면 "클라우드"와 "컴퓨팅"이 떨어져 있는 문서는 찾지 못하고, 한국어의 조사("을", "를" 등)나 어미 변화도 처리하지 못한다.

이 문제를 해결하기 위해 **역인덱스(Inverted Index)** 자료구조를 기반으로 한 전문 검색 엔진이 등장했다. 역인덱스를 미리 구축해두면 검색 시 해당 단어를 포함하는 문서 목록을 O(1)에 가까운 속도로 즉시 조회할 수 있다.

---

## 1. 검색 엔진의 핵심 원리 (Why → How)

### 역인덱스 (Inverted Index)란?

일반적인 데이터베이스 인덱스는 "문서 ID → 문서 내용" 방향으로 매핑한다. 역인덱스는 이를 뒤집어 **"단어 → 해당 단어를 포함하는 문서 ID 목록"**으로 매핑한다.

```
일반 인덱스 (문서 → 단어):
  Doc1 → ["클라우드", "컴퓨팅", "서버"]
  Doc2 → ["클라우드", "보안", "네트워크"]

역인덱스 (단어 → 문서):
  "클라우드"  → [Doc1, Doc2]
  "컴퓨팅"   → [Doc1]
  "보안"     → [Doc2]
  "서버"     → [Doc1]
```

검색 시 "클라우드 보안" 쿼리가 들어오면:
1. "클라우드"의 문서 목록: [Doc1, Doc2]
2. "보안"의 문서 목록: [Doc2]
3. 교집합(AND 연산): [Doc2]

이 과정은 해시 테이블 조회 + 정렬된 리스트의 교집합 연산이므로, Full Table Scan보다 수십~수백 배 빠르다.

---

## 2. Elasticsearch 아키텍처 (What)

Elasticsearch는 Apache Lucene 라이브러리를 기반으로 한 분산 검색/분석 엔진이다. 단일 Lucene 인스턴스가 처리할 수 있는 데이터 크기와 처리량에는 한계가 있으므로, Elasticsearch는 데이터를 여러 노드에 분산하여 수평 확장을 가능하게 한다.

```
┌──────────────────────────────────────────┐
│           Elasticsearch Cluster          │
│  ┌────────────┐  ┌────────────┐          │
│  │Master Node │  │Master Node │ ×3       │
│  │(클러스터 관리)│  │(후보)      │          │
│  ├────────────┤  ├────────────┤          │
│  │Data Node   │  │Data Node   │ ×N 확장  │
│  │(저장/검색)  │  │(저장/검색)  │          │
│  ├────────────┤  ├────────────┤          │
│  │Coord Node  │  │Coord Node  │ LB 뒤    │
│  │(요청 라우팅)│  │(결과 취합)  │          │
│  └────────────┘  └────────────┘          │
└──────────────────────────────────────────┘
```

### 노드 역할

| 노드 | 역할 | 권장 |
|------|------|------|
| **Master** | 클러스터 상태 관리, 샤드 할당/재배치 결정. 데이터 처리는 하지 않는다 | 3대 (과반수 투표로 Split-Brain 방지) |
| **Data** | 역인덱스 저장, 인덱싱/검색/집계 연산 수행 | 수평 확장 가능 |
| **Coordinating** | 클라이언트 요청을 받아 관련 Data 노드에 분산하고(Scatter), 결과를 취합하여 반환(Gather) | Load Balancer 뒤에 배치 |
| **Ingest** | 인덱싱 전 데이터 전처리 (필드 추출, 변환 등) | 전처리 부하가 클 때 별도 분리 |

---

## 3. 형태소 분석 (Analyzer)

형태소 분석기(Analyzer)는 입력 텍스트를 검색 가능한 토큰(token, 단어 단위)으로 분리하는 컴포넌트이다. 한국어 검색에서 형태소 분석기가 핵심인 이유는, "컴퓨팅을"이라는 단어에서 조사 "을"을 제거하고 어근 "컴퓨팅"만 추출해야 "컴퓨팅"으로 검색했을 때 매칭되기 때문이다.

```
입력: "클라우드 컴퓨팅을 활용한 서버리스 아키텍처"

Nori Analyzer 처리 과정:
  1. Character Filter: 특수문자 정리
  2. Tokenizer: 형태소 단위로 분리 → ["클라우드", "컴퓨팅", "을", "활용", "한", "서버리스", "아키텍처"]
  3. Token Filter: 조사("을", "한") 제거, 어근 추출
  → 최종 토큰: ["클라우드", "컴퓨팅", "활용", "서버리스", "아키텍처"]
```

| 분석기 | 언어 | 특징 |
|--------|------|------|
| **Nori** | 한국어 | ES 기본 제공. 사용자 사전으로 신조어/브랜드명 추가 가능 |
| **Kuromoji** | 일본어 | 형태소 분석 + 읽기(히라가나) 변환 |
| **Standard** | 범용 | 공백/구두점 기반 토큰화. 한국어에는 부적합 |
| **ICU** | 다국어 | 유니코드 정규화, CJK(중국어/일본어/한국어) 문자 지원 |

---

## 4. 검색 최적화 기법

### 인덱스 설계

| 전략 | 설명 |
|------|------|
| **시계열 인덱스** | `logs-2026-04-01` 처럼 날짜별로 인덱스를 분리한다. ILM(Index Lifecycle Management)으로 오래된 인덱스를 자동 삭제/축소 |
| **샤드 크기** | 샤드(인덱스의 데이터 분할 단위)당 20~40GB가 권장된다 (출처: [Elastic 공식 가이드](https://www.elastic.co/guide/en/elasticsearch/reference/current/size-your-shards.html)). 너무 작으면 샤드 수가 과도해지고, 너무 크면 리밸런싱이 느려진다 |
| **매핑 최적화** | 정확 일치 검색용 필드는 `keyword` 타입, 전문 검색용 필드는 `text` 타입으로 구분한다. 검색/집계에 사용되지 않는 필드는 `enabled: false`로 비활성화하여 인덱싱 비용을 줄인다 |
| **Alias** | 인덱스 별칭(Alias)을 사용하면 `products_v1`에서 `products_v2`로 인덱스를 교체할 때 클라이언트 코드 변경 없이 무중단 전환 가능 |

### ILM (Index Lifecycle Management)

시간이 지남에 따라 데이터의 접근 빈도가 줄어드므로, 단계별로 저비용 저장소로 이동한다.

```
Hot (SSD, 0~7일) → Warm (HDD, 7~30일) → Cold (30~90일) → Delete
  고성능 검색        읽기 전용으로 전환    최소 리소스 사용    자동 삭제
```

---

## 5. 자동완성 (Autocomplete)

```
[사용자 입력: "클라"]
     ↓
[Completion Suggester / Edge N-gram]
     ↓
["클라우드", "클라우드 컴퓨팅", "클라이언트"]
```

### 구현 방식 비교

| 방식 | 원리 | 장점 | 단점 |
|------|------|------|------|
| **Completion Suggester** | FST(Finite State Transducer, 유한 상태 변환기) 자료구조를 메모리에 올려 접두사 매칭 수행 | 메모리 내 연산으로 마이크로초 단위 응답 | 접두사(prefix) 매칭만 지원. 중간 단어 매칭 불가 |
| **Edge N-gram** | 인덱싱 시 "클라우드"를 ["클", "클라", "클라우", "클라우드"]로 분리 저장. 검색 시 일반 매칭으로 처리 | 중간 매칭 가능, 유연한 쿼리 | 인덱스 크기가 원본 대비 수 배 증가 |
| **Search-as-you-type** | ES 내장 필드 타입. Edge N-gram + Shingle(연속 토큰 조합)을 자동 설정 | 설정이 간단하다 | ES 7.2+ 필요 |

---

## 6. 검색 관련성 튜닝

### TF-IDF와 BM25 스코어링

검색 결과의 순위를 매기려면, 각 문서가 검색어와 얼마나 관련 있는지를 점수로 계산해야 한다. 이를 위해 가장 먼저 등장한 개념이 **TF-IDF**이다.

**TF-IDF의 직관적 이해:**
- **TF(Term Frequency, 단어 빈도)**: 검색 단어가 해당 문서에 많이 나올수록 관련성이 높다. 예: "캐싱"이라는 단어가 3번 나오는 문서는 1번 나오는 문서보다 "캐싱"에 대한 문서일 가능성이 높다.
- **IDF(Inverse Document Frequency, 역문서 빈도)**: 모든 문서에 흔하게 나오는 단어(예: "그리고", "있다")는 중요도가 낮다. 전체 10,000개 문서 중 9,000개에 나오는 단어보다, 50개에만 나오는 단어가 더 특징적이므로 높은 점수를 받는다.

수식으로 표현하면:
```
TF-IDF = TF(t, d) × IDF(t)

TF(t, d) = 문서 d에서 단어 t의 출현 횟수
IDF(t) = log(전체 문서 수 / 단어 t를 포함하는 문서 수)
```

**BM25**는 TF-IDF를 개선한 실용적 스코어링 알고리즘으로, Elasticsearch의 기본 랭킹 알고리즘이다. TF-IDF의 두 가지 문제를 보완한다:

1. **TF 포화(Saturation)**: TF-IDF에서는 단어가 100번 나오면 1번 나오는 것의 100배 점수를 받는다. 하지만 실제로는 일정 횟수 이상 나오면 관련성이 비례적으로 증가하지 않는다. BM25는 파라미터 `k1`(기본값 1.2)로 TF의 증가를 억제하여, 단어 빈도가 높아질수록 점수 증가폭이 줄어드는 포화 곡선을 만든다.

2. **문서 길이 정규화**: 1,000 단어 문서에서 "캐싱"이 5번 나오는 것과, 100 단어 문서에서 5번 나오는 것은 후자가 더 집중적으로 다루는 문서이다. BM25는 파라미터 `b`(기본값 0.75)로 문서 길이 대비 단어 밀도를 반영한다.

```
BM25 score ≈ IDF × (TF × (k1 + 1)) / (TF + k1 × (1 - b + b × (문서길이/평균문서길이)))
```

요약하면: BM25 = **희소한 단어(높은 IDF)** × **적절한 출현 빈도(포화 TF)** × **짧은 문서에서의 매칭 우대(길이 정규화)**

### 부스팅 전략

```json
{
  "query": {
    "bool": {
      "should": [
        { "match": { "title": { "query": "클라우드", "boost": 3 }}},
        { "match": { "body": { "query": "클라우드", "boost": 1 }}}
      ]
    }
  }
}
```

- `title` 필드 매칭에 3배 가중치를 부여한다. 제목에 검색어가 포함된 문서가 더 관련성 높을 가능성이 크기 때문이다.
- `function_score`로 인기도(조회수), 최신성(발행일), 사용자 선호도 등 비즈니스 로직을 반영할 수도 있다.

---

## 7. 운영 모니터링 핵심 지표

| 지표 | 정상 기준 | 이상 시 조치 |
|------|----------|------------|
| 검색 지연시간 | P99 < 200ms | 쿼리 최적화, 샤드 수 조정, Coordinating Node 분리 |
| 인덱싱 속도 | 목표 TPS 유지 | Bulk 요청 크기 조정, refresh_interval 늘리기 |
| JVM Heap 사용률 | < 75% | 노드 추가, 필드 데이터 캐시 축소 |
| 디스크 사용률 | < 85% | ILM 정책으로 오래된 인덱스 삭제, 노드 추가 |

---

## 주의사항

- Elasticsearch는 `mapping explosion`에 주의하라. 동적 매핑으로 필드가 무한히 생성되면 클러스터가 불안정해진다. `index.mapping.total_fields.limit`(기본 1,000)을 활용하고, 가능하면 strict 매핑을 사용하라.
- 한국어 검색에서 Nori 분석기의 사용자 사전(`user_dict`)은 정기적으로 업데이트해야 한다. 신조어, 브랜드명 등이 분석되지 않으면 검색 품질이 급락한다.
- 대용량 집계(Aggregation)는 `doc_values`를 활용하며, text 필드 대신 keyword 필드에서 수행하라.

### 클라우드 서비스 매핑

| 기능 | AWS | GCP | Azure |
|------|-----|-----|-------|
| 관리형 Elasticsearch | Amazon OpenSearch Service | Elastic Cloud on GCP | Azure Cognitive Search |
| 로그 분석 | OpenSearch + CloudWatch Logs | Cloud Logging + BigQuery | Azure Monitor Logs |

---

## 참고문헌

- [Elasticsearch: The Definitive Guide](https://www.elastic.co/guide/en/elasticsearch/reference/current/index.html)
- [Elastic Nori Korean Analysis Plugin](https://www.elastic.co/guide/en/elasticsearch/plugins/current/analysis-nori.html)
- [Amazon OpenSearch Service Best Practices](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/bp.html)
- [Elasticsearch Index Lifecycle Management](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-lifecycle-management.html)
- [Elasticsearch Similarity Module - BM25](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-modules-similarity.html)
- [Elastic Shard Sizing Guide](https://www.elastic.co/guide/en/elasticsearch/reference/current/size-your-shards.html)
