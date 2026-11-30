"""
kpis.py
-------
Functions that calculate the KPIs and comparison tables used in the dashboard.

Attention: the national rate is not the mean of the department rates.
We use total count / total population x 1,000, so big departments weigh more.
"""

import numpy as np
import pandas as pd


# Basic helpers
def pct_change(new, old):
    """Percentage change between two values. Returns NaN if old is 0 or missing."""
    if old is None or pd.isna(old) or old == 0:
        return np.nan
    return (new - old) / old * 100


def _filter(df, indicator, year=None):
    """Keep one indicator (and optionally one year)."""
    out = df[df["indicator"] == indicator]
    if year is not None:
        out = out[out["year"] == year]
    return out


# National KPIs
def national_total(df, indicator, year):
    """Total number of recorded cases in France for one indicator and year."""
    return int(_filter(df, indicator, year)["count"].sum())


def national_rate(df, indicator, year):
    """National rate per 1,000 inhabitants (weighted by population)."""
    data = _filter(df, indicator, year)
    population = data["population"].sum()
    if population == 0:
        return np.nan
    return data["count"].sum() / population * 1000


def national_series(df, indicator):
    """Yearly national totals and rates (used for the line chart)."""
    data = _filter(df, indicator)
    out = data.groupby("year").agg(count=("count", "sum"), population=("population", "sum")).reset_index()
    out["rate"] = out["count"] / out["population"] * 1000
    out["yoy_pct"] = out["count"].pct_change() * 100   # change vs previous year
    return out


def kpi_summary(df, indicator, year):
    """Return a dictionary with all the executive KPIs for one indicator and year."""
    first_year = int(df["year"].min())
    table = department_table(df, indicator, year)

    total = national_total(df, indicator, year)
    total_prev = national_total(df, indicator, year - 1) if year > first_year else np.nan
    total_base = national_total(df, indicator, first_year)

    top = table.sort_values("rate", ascending=False).iloc[0]
    low = table.sort_values("rate", ascending=True).iloc[0]

    return {
        "total": total,
        "national_rate": national_rate(df, indicator, year),
        "yoy_pct": pct_change(total, total_prev),
        "vs_first_year_pct": pct_change(total, total_base),
        "first_year": first_year,
        "median_rate": table["rate"].median(),
        "top_dept": top["dept_name"],
        "top_rate": top["rate"],
        "low_dept": low["dept_name"],
        "low_rate": low["rate"],
        "n_departments": len(table),
    }


# Department table (ranking + benchmark)
def department_table(df, indicator, year):
    """
    One row per department for the selected indicator and year, with:
    count, rate, national benchmark, difference, change vs previous year and vs first year, rank.
    """
    first_year = int(df["year"].min())
    data = _filter(df, indicator)

    cols = ["dept_code", "dept_name", "dept_label", "region_name", "count", "population", "rate"]
    table = data[data["year"] == year][cols].copy()

    # Rates of the previous year and of the first year
    prev = data[data["year"] == year - 1][["dept_code", "rate"]].rename(columns={"rate": "rate_prev"})
    base = data[data["year"] == first_year][["dept_code", "rate"]].rename(columns={"rate": "rate_base"})
    table = table.merge(prev, on="dept_code", how="left").merge(base, on="dept_code", how="left")

    # Benchmark = national rate
    nat = national_rate(df, indicator, year)
    table["national_rate"] = nat
    table["diff_vs_national"] = table["rate"] - nat
    table["diff_vs_national_pct"] = table["diff_vs_national"] / nat * 100 if nat else np.nan

    # Evolution (inf values appear when the old rate is 0, we replace them by NaN)
    table["yoy_pct"] = (table["rate"] - table["rate_prev"]) / table["rate_prev"] * 100
    table["vs_first_year_pct"] = (table["rate"] - table["rate_base"]) / table["rate_base"] * 100
    table = table.replace([np.inf, -np.inf], np.nan)

    # Rank 1 = highest rate
    table["rank"] = table["rate"].rank(ascending=False, method="min").astype(int)
    return table.sort_values("rank").reset_index(drop=True)


def top_bottom(table, n=10):
    """Return the n highest and the n lowest departments."""
    top = table.sort_values("rate", ascending=False).head(n)
    bottom = table.sort_values("rate", ascending=True).head(n)
    return top, bottom


def region_table(df, indicator, year):
    """Totals and rates by region (population-weighted)."""
    data = _filter(df, indicator, year)
    out = data.groupby("region_name").agg(count=("count", "sum"), population=("population", "sum")).reset_index()
    out["rate"] = out["count"] / out["population"] * 1000
    return out.sort_values("rate", ascending=False).reset_index(drop=True)


def find_outliers(table, column="rate"):
    """Departments that are far from the others (IQR method)."""
    q1, q3 = table[column].quantile([0.25, 0.75])
    iqr = q3 - q1
    upper = q3 + 1.5 * iqr
    lower = q1 - 1.5 * iqr
    return table[(table[column] > upper) | (table[column] < lower)]


def evolution_overview(df, year):
    """
    Change of every main indicator between the first year and the selected year.
    We compare percentage changes because the counting units are different.
    """
    first_year = int(df["year"].min())
    main = df[~df["is_subcategory"]]
    rows = []
    for indicator in sorted(main["indicator"].unique()):
        start = national_total(main, indicator, first_year)
        end = national_total(main, indicator, year)
        rows.append({
            "indicator": indicator,
            "family": main.loc[main["indicator"] == indicator, "family"].iloc[0],
            "count_first_year": start,
            "count_selected_year": end,
            "change_pct": pct_change(end, start),
        })
    return pd.DataFrame(rows).sort_values("change_pct", ascending=False).reset_index(drop=True)
