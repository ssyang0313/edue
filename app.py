"""CRM 영업 현황 Streamlit 대시보드."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_autorefresh import st_autorefresh

from data_loader import (
    _default_data_dir,
    apply_activity_filters,
    apply_sales_filters,
    format_currency,
    load_all,
)
from insights import generate_insights

st.set_page_config(
    page_title="CRM 영업 대시보드",
    page_icon="📊",
    layout="wide",
)

DEFAULT_DATA_DIR = _default_data_dir()


def _multiselect_options(series: pd.Series) -> list[str]:
    return sorted(series.dropna().astype(str).unique().tolist())


def render_data_settings() -> tuple[Path, bool, int]:
    st.sidebar.header("데이터 설정")
    data_dir = Path(
        st.sidebar.text_input("데이터 폴더 경로", value=str(DEFAULT_DATA_DIR))
    )
    st.sidebar.divider()
    st.sidebar.subheader("자동 새로고침")
    auto_refresh = st.sidebar.checkbox("자동 새로고침", value=True)
    refresh_interval = st.sidebar.slider("간격 (초)", 10, 120, 30, 5)
    return data_dir, auto_refresh, refresh_interval


def render_filters(sales: pd.DataFrame) -> dict:
    st.sidebar.header("필터")

    years = _multiselect_options(sales["연도"]) if "연도" in sales.columns else []
    quarters = _multiselect_options(sales["분기"]) if "분기" in sales.columns else []
    regions = _multiselect_options(sales["지역"]) if "지역" in sales.columns else []
    sales_reps = _multiselect_options(sales["담당영업"]) if "담당영업" in sales.columns else []
    product_groups = _multiselect_options(sales["제품군"]) if "제품군" in sales.columns else []
    customer_types = _multiselect_options(sales["거래처유형"]) if "거래처유형" in sales.columns else []
    statuses = _multiselect_options(sales["수주상태"]) if "수주상태" in sales.columns else []

    return {
        "years": st.sidebar.multiselect("연도", years, default=years),
        "quarters": st.sidebar.multiselect("분기", quarters, default=quarters),
        "regions": st.sidebar.multiselect("지역", regions, default=regions),
        "sales_reps": st.sidebar.multiselect("담당영업", sales_reps, default=sales_reps),
        "product_groups": st.sidebar.multiselect("제품군", product_groups, default=product_groups),
        "customer_types": st.sidebar.multiselect("거래처유형", customer_types, default=customer_types),
        "statuses": st.sidebar.multiselect("수주상태", statuses, default=statuses),
    }


def render_kpi_row(sales: pd.DataFrame, all_sales: pd.DataFrame) -> None:
    total_revenue = sales["매출금액"].sum()
    total_order = sales["수주금액"].sum()
    total_unpaid = sales["미수금"].sum()
    completed = (sales["수주상태"] == "완료").sum() if "수주상태" in sales.columns else 0
    in_progress = (sales["수주상태"] == "진행중").sum() if "수주상태" in sales.columns else 0
    cancel_rate = (
        (sales["수주상태"] == "취소").sum() / len(sales) * 100 if len(sales) else 0
    )

    delta_revenue = None
    if "분기" in all_sales.columns and "분기" in sales.columns and len(sales) > 0:
        quarter_rev = all_sales.groupby("분기")["매출금액"].sum().sort_index()
        filtered_quarters = sorted(sales["분기"].dropna().unique().tolist())
        if filtered_quarters:
            q = filtered_quarters[-1]
            idx = quarter_rev.index.tolist()
            if q in idx and idx.index(q) > 0:
                prev_revenue = quarter_rev.iloc[idx.index(q) - 1]
                curr_revenue = sales[sales["분기"] == q]["매출금액"].sum()
                if prev_revenue > 0:
                    delta_revenue = f"{(curr_revenue - prev_revenue) / prev_revenue * 100:+.1f}%"

    cols = st.columns(6)
    cols[0].metric("총 매출금액", format_currency(total_revenue), delta=delta_revenue)
    cols[1].metric("총 수주금액", format_currency(total_order))
    cols[2].metric("미수금 합계", format_currency(total_unpaid))
    cols[3].metric("완료 건수", f"{completed:,}")
    cols[4].metric("진행중 건수", f"{in_progress:,}")
    cols[5].metric("취소율", f"{cancel_rate:.1f}%")


def tab_overview(sales: pd.DataFrame, all_sales: pd.DataFrame) -> None:
    render_kpi_row(sales, all_sales)

    col1, col2 = st.columns(2)

    with col1:
        if "분기" in sales.columns:
            quarter_df = sales.groupby("분기", as_index=False)["매출금액"].sum()
            fig = px.line(
                quarter_df,
                x="분기",
                y="매출금액",
                markers=True,
                title="분기별 매출 추이",
            )
            fig.update_layout(yaxis_title="매출금액 (원)", xaxis_title="분기")
            st.plotly_chart(fig, use_container_width=True)

        if "월" in sales.columns:
            month_df = sales.groupby("월", as_index=False)["매출금액"].sum()
            fig_month = px.line(
                month_df,
                x="월",
                y="매출금액",
                markers=True,
                title="월별 매출 추이",
            )
            fig_month.update_layout(yaxis_title="매출금액 (원)", xaxis_title="월")
            st.plotly_chart(fig_month, use_container_width=True)

    with col2:
        if "수주상태" in sales.columns:
            status_df = sales.groupby("수주상태", as_index=False).size().rename(columns={"size": "건수"})
            fig_donut = px.pie(
                status_df,
                names="수주상태",
                values="건수",
                hole=0.45,
                title="수주상태 분포",
            )
            st.plotly_chart(fig_donut, use_container_width=True)

        if "지역" in sales.columns:
            region_df = sales.groupby("지역", as_index=False)["매출금액"].sum()
            region_df = region_df.sort_values("매출금액", ascending=True)
            fig_region = px.bar(
                region_df,
                x="매출금액",
                y="지역",
                orientation="h",
                title="지역별 매출",
            )
            fig_region.update_layout(xaxis_title="매출금액 (원)", yaxis_title="지역")
            st.plotly_chart(fig_region, use_container_width=True)


def tab_sales_analysis(sales: pd.DataFrame) -> None:
    col1, col2 = st.columns(2)

    with col1:
        if "제품군" in sales.columns:
            product_df = sales.groupby("제품군", as_index=False)["매출금액"].sum()
            product_df = product_df.sort_values("매출금액", ascending=True)
            fig = px.bar(
                product_df,
                x="매출금액",
                y="제품군",
                orientation="h",
                title="제품군별 매출",
            )
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        if "담당영업" in sales.columns:
            rep_df = sales.groupby("담당영업", as_index=False)["매출금액"].sum()
            rep_df = rep_df.sort_values("매출금액", ascending=True)
            fig = px.bar(
                rep_df,
                x="매출금액",
                y="담당영업",
                orientation="h",
                title="담당영업별 매출",
            )
            st.plotly_chart(fig, use_container_width=True)

    if "거래처유형" in sales.columns:
        type_df = sales.groupby("거래처유형", as_index=False)["매출금액"].sum()
        fig_type = px.bar(
            type_df,
            x="거래처유형",
            y="매출금액",
            title="거래처유형별 매출",
        )
        st.plotly_chart(fig_type, use_container_width=True)

    st.subheader("미수금 TOP 10")
    unpaid_cols = ["거래ID", "거래처명", "담당영업", "매출금액", "미수금", "수주상태"]
    unpaid_cols = [c for c in unpaid_cols if c in sales.columns]
    unpaid_top = sales[sales["미수금"] > 0].nlargest(10, "미수금")[unpaid_cols]
    if unpaid_top.empty:
        st.info("미수금이 있는 거래가 없습니다.")
    else:
        display = unpaid_top.copy()
        for col in ("매출금액", "미수금"):
            if col in display.columns:
                display[col] = display[col].map(lambda v: f"{v:,.0f}")
        st.dataframe(display, use_container_width=True, hide_index=True)


def tab_customer_activity(
    customers: pd.DataFrame,
    activities: pd.DataFrame,
) -> None:
    col1, col2 = st.columns(2)

    with col1:
        if "등급" in customers.columns:
            grade_df = customers.groupby("등급", as_index=False)["누적매출"].sum()
            fig = px.bar(
                grade_df,
                x="등급",
                y="누적매출",
                title="고객 등급별 누적매출",
                color="등급",
            )
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        if "활동유형" in activities.columns:
            act_type_df = activities.groupby("활동유형", as_index=False).size().rename(columns={"size": "건수"})
            fig_type = px.bar(act_type_df, x="활동유형", y="건수", title="활동유형별 건수")
            st.plotly_chart(fig_type, use_container_width=True)

        if "활동결과" in activities.columns:
            result_df = activities.groupby("활동결과", as_index=False).size().rename(columns={"size": "건수"})
            fig_result = px.pie(
                result_df,
                names="활동결과",
                values="건수",
                title="활동결과 분포",
            )
            st.plotly_chart(fig_result, use_container_width=True)

    st.subheader("최근 영업 활동")
    activity_cols = ["활동일", "거래처명", "담당영업", "활동유형", "활동결과", "다음액션"]
    activity_cols = [c for c in activity_cols if c in activities.columns]
    if activities.empty:
        st.info("활동 데이터가 없습니다.")
    else:
        recent = activities.sort_values("활동일", ascending=False).head(20)[activity_cols]
        st.dataframe(recent, use_container_width=True, hide_index=True)


def tab_insights(
    sales: pd.DataFrame,
    customers: pd.DataFrame,
    activities: pd.DataFrame,
) -> None:
    st.subheader("자동 인사이트")
    st.caption("필터 적용 데이터를 기반으로 규칙 기반 인사이트를 생성합니다.")

    for item in generate_insights(sales, customers, activities):
        st.markdown(f"- {item}")


def main() -> None:
    st.title("CRM 영업 현황 대시보드")
    st.caption("실습자료 CRM 데이터를 실시간으로 분석합니다.")

    data_dir, auto_refresh, refresh_interval = render_data_settings()

    if auto_refresh:
        st_autorefresh(interval=refresh_interval * 1000, key="crm_autorefresh")

    if not data_dir.is_dir():
        st.error(f"데이터 폴더를 찾을 수 없습니다: {data_dir}")
        st.stop()

    try:
        _, customers_raw, activities_raw, merged_raw = load_all(data_dir)
    except FileNotFoundError as exc:
        st.error(str(exc))
        st.stop()

    filters = render_filters(merged_raw)

    sales = apply_sales_filters(
        merged_raw,
        filters["years"],
        filters["quarters"],
        filters["regions"],
        filters["sales_reps"],
        filters["product_groups"],
        filters["customer_types"],
        filters["statuses"],
    )
    activities = apply_activity_filters(activities_raw, filters["sales_reps"])

    st.sidebar.caption(
        f"매출 {len(sales):,}건 · 고객 {len(customers_raw):,}사 · 활동 {len(activities):,}건"
    )

    tab1, tab2, tab3, tab4 = st.tabs(
        ["영업 현황", "매출 분석", "고객 & 활동", "인사이트"]
    )

    with tab1:
        tab_overview(sales, merged_raw)
    with tab2:
        tab_sales_analysis(sales)
    with tab3:
        tab_customer_activity(customers_raw, activities)
    with tab4:
        tab_insights(sales, customers_raw, activities)


if __name__ == "__main__":
    main()
