"""CRM 데이터 로드, 캐시, 전처리."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import pandas as pd
import streamlit as st

DATASET_NAMES = ("sales_data", "customer_data", "activity_data")
SCRIPT_DIR = Path(__file__).resolve().parent


def _default_data_dir() -> Path:
    return SCRIPT_DIR


def resolve_data_dir(data_dir: Path | str) -> Path:
    """상대 경로는 스크립트와 같은 폴더를 기준으로 해석."""
    path = Path(data_dir).expanduser()
    if not path.is_absolute():
        path = SCRIPT_DIR / path
    return path.resolve()


def resolve_data_file(data_dir: Path, base_name: str) -> Optional[Path]:
    """CSV 우선, 없으면 xlsx 파일을 반환."""
    for ext in (".csv", ".xlsx", ".xls"):
        path = data_dir / f"{base_name}{ext}"
        if path.is_file():
            return path
    return None


def _file_mtime_key(path: Optional[Path]) -> str:
    if path is None or not path.is_file():
        return "missing"
    return f"{path}:{path.stat().st_mtime}"


def _read_file(path: Path) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path, encoding="utf-8-sig")
    return pd.read_excel(path)


def _preprocess_sales(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in ("수주금액", "매출금액", "미수금"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    for col in ("수주일", "납품일"):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    if "분기" in df.columns:
        df["연도"] = df["분기"].astype(str).str[:4]
    if "수주일" in df.columns:
        df["월"] = df["수주일"].dt.to_period("M").astype(str)
    return df


def _preprocess_customer(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "누적매출" in df.columns:
        df["누적매출"] = pd.to_numeric(df["누적매출"], errors="coerce").fillna(0)
    if "첫거래일" in df.columns:
        df["첫거래일"] = pd.to_datetime(df["첫거래일"], errors="coerce")
    return df


def _preprocess_activity(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "활동일" in df.columns:
        df["활동일"] = pd.to_datetime(df["활동일"], errors="coerce")
    return df


@st.cache_data(show_spinner="CRM 데이터 로딩 중...")
def load_crm_data(
    data_dir_str: str,
    sales_mtime: str,
    customer_mtime: str,
    activity_mtime: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """파일 mtime을 캐시 키에 포함하여 변경 시 자동 재로드."""
    data_dir = Path(data_dir_str)
    sales_path = resolve_data_file(data_dir, "sales_data")
    customer_path = resolve_data_file(data_dir, "customer_data")
    activity_path = resolve_data_file(data_dir, "activity_data")

    missing = [
        name
        for name, path in zip(DATASET_NAMES, (sales_path, customer_path, activity_path))
        if path is None
    ]
    if missing:
        raise FileNotFoundError(
            f"데이터 폴더({data_dir})에 다음 파일을 찾을 수 없습니다: {', '.join(missing)}"
        )

    sales = _preprocess_sales(_read_file(sales_path))
    customers = _preprocess_customer(_read_file(customer_path))
    activities = _preprocess_activity(_read_file(activity_path))

    merged = sales.merge(
        customers[["거래처명", "등급", "누적매출"]],
        on="거래처명",
        how="left",
        suffixes=("", "_고객"),
    )
    return sales, customers, activities, merged


def get_data_mtime_keys(data_dir: Path) -> tuple[str, str, str]:
    return (
        _file_mtime_key(resolve_data_file(data_dir, "sales_data")),
        _file_mtime_key(resolve_data_file(data_dir, "customer_data")),
        _file_mtime_key(resolve_data_file(data_dir, "activity_data")),
    )


def load_all(data_dir: Path | str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    resolved = resolve_data_dir(data_dir)
    keys = get_data_mtime_keys(resolved)
    return load_crm_data(str(resolved), *keys)


def apply_sales_filters(
    df: pd.DataFrame,
    years: list[str],
    quarters: list[str],
    regions: list[str],
    sales_reps: list[str],
    product_groups: list[str],
    customer_types: list[str],
    statuses: list[str],
) -> pd.DataFrame:
    filtered = df.copy()
    if years and "연도" in filtered.columns:
        filtered = filtered[filtered["연도"].isin(years)]
    if quarters and "분기" in filtered.columns:
        filtered = filtered[filtered["분기"].isin(quarters)]
    if regions and "지역" in filtered.columns:
        filtered = filtered[filtered["지역"].isin(regions)]
    if sales_reps and "담당영업" in filtered.columns:
        filtered = filtered[filtered["담당영업"].isin(sales_reps)]
    if product_groups and "제품군" in filtered.columns:
        filtered = filtered[filtered["제품군"].isin(product_groups)]
    if customer_types and "거래처유형" in filtered.columns:
        filtered = filtered[filtered["거래처유형"].isin(customer_types)]
    if statuses and "수주상태" in filtered.columns:
        filtered = filtered[filtered["수주상태"].isin(statuses)]
    return filtered


def apply_activity_filters(
    df: pd.DataFrame,
    sales_reps: list[str],
) -> pd.DataFrame:
    filtered = df.copy()
    if sales_reps and "담당영업" in filtered.columns:
        filtered = filtered[filtered["담당영업"].isin(sales_reps)]
    return filtered


def format_currency(value: float) -> str:
    if abs(value) >= 1e8:
        return f"{value / 1e8:.1f}억"
    if abs(value) >= 1e4:
        return f"{value / 1e4:.0f}만"
    return f"{value:,.0f}"
