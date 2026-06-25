"""규칙 기반 CRM 인사이트 생성."""

from __future__ import annotations

import pandas as pd

from data_loader import format_currency


def _cancellation_rate(df: pd.DataFrame) -> float:
    if df.empty or "수주상태" not in df.columns:
        return 0.0
    total = len(df)
    cancelled = (df["수주상태"] == "취소").sum()
    return cancelled / total * 100 if total else 0.0


def _quarter_revenue(df: pd.DataFrame) -> pd.Series:
    if df.empty or "분기" not in df.columns:
        return pd.Series(dtype=float)
    return df.groupby("분기")["매출금액"].sum().sort_index()


def generate_insights(
    sales: pd.DataFrame,
    customers: pd.DataFrame,
    activities: pd.DataFrame,
) -> list[str]:
    """필터 적용된 데이터에서 한국어 인사이트 bullet 목록 생성."""
    insights: list[str] = []

    if sales.empty:
        return ["필터 조건에 해당하는 매출 데이터가 없습니다. 사이드바 필터를 조정해 보세요."]

    total_revenue = sales["매출금액"].sum()
    total_unpaid = sales["미수금"].sum()
    insights.append(
        f"선택 구간 총 매출은 {format_currency(total_revenue)}원, "
        f"미수금 합계는 {format_currency(total_unpaid)}원입니다."
    )

    # 미수금 경고
    unpaid = sales[sales["미수금"] > 0].sort_values("미수금", ascending=False)
    if not unpaid.empty:
        top = unpaid.iloc[0]
        insights.append(
            f"미수금 최대 거래: {top['거래처명']} ({format_currency(top['미수금'])}원) — "
            f"담당 {top['담당영업']}, 상태 {top['수주상태']}"
        )
        rep_unpaid = unpaid.groupby("담당영업")["미수금"].sum().sort_values(ascending=False)
        if len(rep_unpaid) > 0:
            rep_name = rep_unpaid.index[0]
            insights.append(
                f"미수금이 가장 많은 담당영업은 {rep_name} "
                f"({format_currency(rep_unpaid.iloc[0])}원)입니다."
            )

    # 취소율 — 제품군·지역
    cancel_rate = _cancellation_rate(sales)
    insights.append(f"전체 취소율은 {cancel_rate:.1f}%입니다.")

    if "제품군" in sales.columns and "수주상태" in sales.columns:
        by_product = sales.groupby("제품군")["수주상태"].apply(
            lambda s: (s == "취소").sum() / len(s) * 100 if len(s) else 0
        )
        if not by_product.empty:
            worst_product = by_product.idxmax()
            insights.append(
                f"취소율이 가장 높은 제품군은 {worst_product} "
                f"({by_product.max():.1f}%)입니다."
            )

    if "지역" in sales.columns and "수주상태" in sales.columns:
        by_region = sales.groupby("지역")["수주상태"].apply(
            lambda s: (s == "취소").sum() / len(s) * 100 if len(s) else 0
        )
        if not by_region.empty:
            worst_region = by_region.idxmax()
            insights.append(
                f"취소율이 가장 높은 지역은 {worst_region} "
                f"({by_region.max():.1f}%)입니다."
            )

    # 분기 대비 매출 증감
    quarter_rev = _quarter_revenue(sales)
    if len(quarter_rev) >= 2:
        prev_q, curr_q = quarter_rev.index[-2], quarter_rev.index[-1]
        prev_val, curr_val = quarter_rev.iloc[-2], quarter_rev.iloc[-1]
        if prev_val > 0:
            change = (curr_val - prev_val) / prev_val * 100
            direction = "증가" if change >= 0 else "감소"
            insights.append(
                f"{prev_q} 대비 {curr_q} 매출이 {abs(change):.1f}% {direction}했습니다 "
                f"({format_currency(prev_val)} → {format_currency(curr_val)}원)."
            )

    # VIP 매출 집중도
    if "등급" in sales.columns:
        grade_rev = sales.groupby("등급")["매출금액"].sum()
        if total_revenue > 0 and "VIP" in grade_rev.index:
            vip_share = grade_rev.get("VIP", 0) / total_revenue * 100
            insights.append(f"VIP 고객 매출 비중은 {vip_share:.1f}%입니다.")

    # 영업 활동 인사이트
    if not activities.empty and "활동결과" in activities.columns:
        result_counts = activities["활동결과"].value_counts()
        total_acts = len(activities)
        positive = result_counts.get("긍정", 0)
        negative = result_counts.get("부정", 0)
        pending = result_counts.get("보류", 0)
        insights.append(
            f"영업 활동 {total_acts}건 중 긍정 {positive}건, 보류 {pending}건, 부정 {negative}건입니다."
        )

        if "담당영업" in activities.columns:
            rep_positive = activities.groupby("담당영업")["활동결과"].apply(
                lambda s: (s == "긍정").sum() / len(s) * 100 if len(s) else 0
            )
            if not rep_positive.empty:
                best_rep = rep_positive.idxmax()
                insights.append(
                    f"긍정 활동 비율이 가장 높은 담당영업은 {best_rep} "
                    f"({rep_positive.max():.1f}%)입니다."
                )

        if "거래처명" in activities.columns:
            neg_pending = activities[activities["활동결과"].isin(["부정", "보류"])]
            if not neg_pending.empty:
                troubled = neg_pending["거래처명"].value_counts().head(3)
                names = ", ".join(troubled.index.tolist())
                insights.append(f"부정·보류 활동이 많은 거래처: {names}")

    # 고객 등급
    if not customers.empty and "등급" in customers.columns:
        grade_counts = customers["등급"].value_counts()
        vip_count = grade_counts.get("VIP", 0)
        insights.append(f"등록 고객 {len(customers)}사 중 VIP {vip_count}사입니다.")

    return insights
