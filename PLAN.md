# CRM 영업 현황 Streamlit 대시보드 계획

## 개요

실습자료 폴더의 CRM CSV 3개를 기본 데이터로 사용하고, Excel 읽기도 지원하는 Streamlit 대시보드를 구축합니다. 필터 인터랙션과 파일 변경 감지(자동 새로고침)를 함께 제공합니다.

## 현재 데이터 현황

폴더 [`../실습자료`](../../실습자료)에 CRM 데이터 3종 (Excel 없음, CSV만 존재):

| 파일 | 행 수 | 주요 컬럼 |
|------|-------|-----------|
| `sales_data.csv` | ~500 | 거래ID, 거래처명, 지역, 담당영업, 제품군, 수주/매출금액, 미수금, 수주상태, 분기 |
| `customer_data.csv` | ~50 | 거래처ID, 등급(VIP/일반/신규), 누적매출 |
| `activity_data.csv` | ~300 | 활동유형, 활동결과(긍정/부정/보류), 다음액션 |

기존 [`1. 특허 데이터 자동 수집`](../../1.%20특허%20데이터%20자동%20수집) 프로젝트와 동일한 패턴으로 **별도 폴더**에 독립 프로젝트를 생성합니다.

## 프로젝트 구조

```
2. CRM 영업 대시보드/
├── app.py              # Streamlit 메인 UI
├── data_loader.py      # CSV/Excel 로드, 캐시, 파일 변경 감지
├── insights.py         # 규칙 기반 인사이트 생성
├── requirements.txt
├── run.ps1             # streamlit run app.py 실행 스크립트
└── PLAN.md             # 본 계획서
```

데이터 경로: `../실습자료/` (기본값). 사이드바에서 경로 변경 가능.

## 데이터 로딩 전략

[`data_loader.py`](data_loader.py)에서 다음을 처리:

- **파일 탐색**: `sales_data`, `customer_data`, `activity_data` 각각 `.csv` 우선, 없으면 `.xlsx` 시도 (`pandas.read_csv` / `read_excel` + `openpyxl`)
- **캐시 + 실시간 재로드**: `@st.cache_data`의 캐시 키에 파일 **수정 시각(mtime)** 을 포함하여, Excel/CSV가 갱신되면 자동으로 데이터 재적재
- **자동 새로고침**: `streamlit-autorefresh`로 30초 간격 페이지 리프레시 (사이드바에서 간격 조절 가능)
- **전처리**: 날짜 컬럼 파싱, 금액 숫자형 변환, `sales` ↔ `customer`는 `거래처명`으로 left merge

```mermaid
flowchart LR
    subgraph files [DataFiles]
        sales[sales_data.csv/xlsx]
        customer[customer_data.csv/xlsx]
        activity[activity_data.csv/xlsx]
    end
    subgraph loader [data_loader.py]
        detect[파일탐색_mtime]
        cache[st.cache_data]
        merge[조인_전처리]
    end
    subgraph ui [app.py]
        filter[사이드바필터]
        charts[차트_KPI]
        insight[insights.py]
    end
    sales --> detect
    customer --> detect
    activity --> detect
    detect --> cache --> merge --> filter --> charts
    merge --> insight
```

## 대시보드 화면 설계 (4탭)

### 탭 1: 영업 현황 (Overview)

- **KPI 카드 6개**: 총 매출금액, 총 수주금액, 미수금 합계, 완료 건수, 진행중 건수, 취소율
- **시계열 차트**: 분기/월별 매출 추이 (Plotly line chart)
- **수주상태 분포**: 완료 / 진행중 / 취소 (donut chart)
- **지역별 매출**: bar chart

### 탭 2: 매출 분석

- 제품군별 매출, 담당영업별 매출 (horizontal bar)
- 거래처유형별 매출 breakdown
- 미수금 TOP 10 테이블 (경고 하이라이트)

### 탭 3: 고객 & 활동

- 고객 등급별 누적매출 (VIP / 일반 / 신규)
- 활동유형별 건수, 활동결과 분포 (긍정/부정/보류)
- 최근 영업 활동 테이블 (활동일, 거래처, 결과, 다음액션)

### 탭 4: AI 인사이트 (규칙 기반)

[`insights.py`](insights.py)에서 필터 적용 후 데이터를 분석하여 한국어 bullet 인사이트 자동 생성:

- 미수금이 높은 거래/담당영업 경고
- 취소율이 높은 제품군·지역 식별
- 긍정 활동 비율이 높은 담당영업 / 보류·부정이 많은 거래처
- 전분기 대비 매출 증감률
- VIP 고객 매출 집중도

(외부 LLM API 불필요 — pandas 집계 + 임계값 규칙으로 구현)

## 사이드바 필터 (전 탭 공통)

- 연도 / 분기 (sales의 `분기` 컬럼 활용)
- 지역, 담당영업, 제품군, 거래처유형, 수주상태
- 자동 새로고침 ON/OFF 및 간격(초)
- 데이터 폴더 경로 입력

필터 변경 시 `st.session_state` 없이 즉시 재계산 (Streamlit 기본 rerun).

## 의존성

[`requirements.txt`](requirements.txt):

```
streamlit>=1.30.0
pandas>=2.0.0
plotly>=5.18.0
openpyxl>=3.1.0
streamlit-autorefresh>=1.0.1
```

## 실행 방법

```powershell
cd "2. CRM 영업 대시보드"
pip install -r requirements.txt
streamlit run app.py
```

또는 `run.ps1`로 한 번에 실행 (기존 특허 프로젝트 [`run.ps1`](../../1.%20특허%20데이터%20자동%20수집/run.ps1) 패턴 참고).

## UI 스타일

- Streamlit wide layout (`layout="wide"`)
- KPI는 `st.metric` + delta(전기 대비)
- 차트는 Plotly (호버, 줌 지원)
- 한국어 폰트 이슈 없음 (Plotly 기본 렌더링 사용)

## 범위 밖 (이번 작업에서 제외)

- 사용자 인증 / 멀티유저
- DB 연동 (PostgreSQL 등)
- Excel 파일 직접 업로드 UI (향후 확장 가능, 이번엔 폴더 경로 기반)
- LLM API 연동 인사이트

## 구현 현황

| 항목 | 상태 | 비고 |
|------|------|------|
| 프로젝트 폴더 및 `requirements.txt`, `run.ps1` | 완료 | 독립 프로젝트로 구성 |
| `data_loader.py` — CSV/Excel 로드, mtime 캐시, 전처리/조인 | 완료 | 매출 500건, 고객 50사, 활동 300건 로드 검증 |
| `insights.py` — 규칙 기반 한국어 인사이트 | 완료 | 12개 인사이트 자동 생성 |
| `app.py` — 4탭 대시보드, KPI, Plotly 차트, 필터 | 완료 | 영업 현황 / 매출 분석 / 고객 & 활동 / 인사이트 |
| `streamlit-autorefresh` 자동 새로고침 | 완료 | 기본 30초, 사이드바에서 ON/OFF·간격 조절 |
| 실행 검증 | 완료 | `pip install` 및 데이터 로드 테스트 통과 |
