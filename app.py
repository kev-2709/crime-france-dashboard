"""
app.py
------
Streamlit dashboard: recorded crime in France by department (2016-2025).

Run with:  streamlit run app.py

Story: Hook -> Context -> Executive KPIs -> Analysis -> Comparison -> Insight -> Decision support
"""

import json

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from src import kpis
from src.load_data import BASE_DIR, SUBCATEGORY_INDICATORS, load_data, load_quality_report

# Page setup and colours (same colours everywhere in the dashboard)
st.set_page_config(page_title="Crime in France - BI Dashboard", layout="wide")

FAMILY_COLORS = {
    "Violence against people": "#C0392B",
    "Theft and burglary": "#2874A6",
    "Damage and fraud": "#B7950B",
    "Drugs": "#6C3483",
}
FRANCE_COLOR = "#34495E"   # benchmark = France
REGION_COLOR = "#17A589"
DEPT_COLOR = "#E67E22"     # selected department
HIGH_COLOR = "#C0392B"
LOW_COLOR = "#2874A6"



# Small helper functions
def fmt_rate(x):
    """Format a rate per 1,000 inhabitants (more decimals for very small rates)."""
    if pd.isna(x):
        return "n/a"
    return f"{x:.3f}" if abs(x) < 0.1 else f"{x:.2f}"


def fmt_pct(x, with_sign=True):
    """Format a percentage."""
    if pd.isna(x):
        return "n/a"
    return f"{x:+.1f}%" if with_sign else f"{x:.1f}%"


@st.cache_data
def get_geojson():
    """Load the GeoJSON of the departments (metropolitan France only, for a readable map)."""
    path = BASE_DIR / "data" / "departements.geojson"
    with open(path, encoding="utf-8") as f:
        geo = json.load(f)
    geo["features"] = [ft for ft in geo["features"] if not ft["properties"]["code"].startswith("97")]
    return geo


@st.cache_data
def region_year_table(df, indicator):
    """Rate per region and per year (population-weighted)."""
    data = df[df["indicator"] == indicator]
    out = data.groupby(["region_name", "year"]).agg(
        count=("count", "sum"), population=("population", "sum")).reset_index()
    out["rate"] = out["count"] / out["population"] * 1000
    return out



# Chart functions (used in several tabs)
def fig_evolution(ev, first_year, year):
    """Horizontal bars: % change of every indicator between two years."""
    data = ev.sort_values("change_pct")
    fig = px.bar(data, x="change_pct", y="indicator", color="family", orientation="h",
                 color_discrete_map=FAMILY_COLORS,
                 labels={"change_pct": f"Change {first_year} to {year} (%)", "indicator": "", "family": "Family"})
    fig.update_traces(texttemplate="%{x:+.0f}%", textposition="outside")
    fig.add_vline(x=0, line_color="black", line_width=1)
    fig.update_layout(height=560, margin=dict(l=0, r=30, t=10, b=0))
    return fig


def fig_rank(data, nat, color, title):
    """Horizontal bar chart of departments, with the national rate as a dashed line."""
    fig = px.bar(data, x="rate", y="dept_label", orientation="h", color_discrete_sequence=[color],
                 hover_data={"region_name": True, "count": True, "rate": ":.3f", "dept_label": False},
                 labels={"rate": "Rate per 1,000 inhabitants", "dept_label": ""})
    fig.add_vline(x=nat, line_dash="dash", line_color=FRANCE_COLOR,
                  annotation_text="France", annotation_position="top")
    fig.update_layout(title=title, height=420, margin=dict(l=0, r=10, t=50, b=0),
                      yaxis=dict(categoryorder="array", categoryarray=list(data["dept_label"])[::-1]))
    return fig


def fig_drugs(df):
    """Stacked bars: drug use with and without the AFD fine procedure."""
    drug = df[df["indicator"].isin(SUBCATEGORY_INDICATORS)].groupby(
        ["year", "indicator"])["count"].sum().reset_index()
    fig = px.bar(drug, x="year", y="count", color="indicator", barmode="stack",
                 color_discrete_map={"Drug use (AFD fine)": "#6C3483", "Drug use (non-AFD)": "#BB8FCE"},
                 labels={"count": "Recorded cases", "year": "Year", "indicator": ""})
    fig.update_xaxes(type="category")
    fig.update_layout(height=380, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h", y=-0.2))
    return fig



# Load data
df = load_data()
first_year = int(df["year"].min())
last_year = int(df["year"].max())
main_df = df[~df["is_subcategory"]]   # we hide the AFD sub-categories in the filters


# Sidebar: filters
st.sidebar.title("Filters")

families = ["All families"] + sorted(main_df["family"].unique())
family = st.sidebar.selectbox("1. Indicator family", families)
if family == "All families":
    indicator_options = sorted(main_df["indicator"].unique())
else:
    indicator_options = sorted(main_df.loc[main_df["family"] == family, "indicator"].unique())
default_index = indicator_options.index("Home burglaries") if "Home burglaries" in indicator_options else 0
indicator = st.sidebar.selectbox("2. Indicator", indicator_options, index=default_index)

year = st.sidebar.slider("3. Year", first_year, last_year, last_year)

all_regions = sorted(df["region_name"].unique())
selected_regions = st.sidebar.multiselect("4. Region(s)", all_regions, placeholder="All regions")
regions_in_use = selected_regions if selected_regions else all_regions

dept_choices = df[df["region_name"].isin(regions_in_use)][["dept_code", "dept_label"]].drop_duplicates()
dept_choices = dept_choices.sort_values("dept_code")
dept_label = st.sidebar.selectbox("5. Department (drill-down)", ["All departments"] + list(dept_choices["dept_label"]))
selected_code = None if dept_label == "All departments" else dept_label.split(" - ")[0]

st.sidebar.markdown("---")
st.sidebar.caption("Source: data.gouv.fr - recorded crime by department (police and gendarmerie). "
                   "Rates are recomputed per 1,000 inhabitants.")


# Calculations used by the whole page
unit = df.loc[df["indicator"] == indicator, "unit"].iloc[0]
table = kpis.department_table(df, indicator, year)                  # all departments
table_view = table[table["region_name"].isin(regions_in_use)]       # filtered by region
nat_rate = kpis.national_rate(df, indicator, year)
kpi = kpis.kpi_summary(df, indicator, year)


# Title + hook
st.title("Crime in France: where should we look first?")
ev_last = kpis.evolution_overview(df, last_year)
sex_change = ev_last.loc[ev_last["indicator"] == "Sexual violence", "change_pct"].iloc[0]
burg_change = ev_last.loc[ev_last["indicator"] == "Home burglaries", "change_pct"].iloc[0]
st.markdown(
    f"**Why it matters:** between {first_year} and {last_year}, recorded sexual violence changed by "
    f"**{sex_change:+.0f}%** while home burglaries changed by **{burg_change:+.0f}%**. "
    "Crime does not evolve in the same way everywhere or for every offence. "
    "Decision-makers need to know where to act first."
)


# EXECUTIVE OVERVIEW (always visible, national level)
st.header("Executive overview")
st.caption(f"Indicator: **{indicator}** | Year: **{year}** | Counting unit: {unit} | "
           "KPIs describe France as a whole. Compare with the previous year and with the first year of the data.")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Recorded cases in France", f"{kpi['total']:,}",
          delta=None if pd.isna(kpi["yoy_pct"]) else f"{kpi['yoy_pct']:+.1f}% vs {year - 1}",
          delta_color="inverse")
c2.metric("National rate per 1,000 inhabitants", fmt_rate(kpi["national_rate"]))
c3.metric(f"Change vs {first_year}", fmt_pct(kpi["vs_first_year_pct"]),
          help="Change of the number of recorded cases between the first year and the selected year.")
c4.metric("Median department rate (per 1,000)", fmt_rate(kpi["median_rate"]),
          help="Half of the departments are above this value, half below.")

c5, c6, c7 = st.columns(3)
c5.metric("Highest-rate department", kpi["top_dept"], f"{fmt_rate(kpi['top_rate'])} per 1,000", delta_color="off")
c6.metric("Lowest-rate department", kpi["low_dept"], f"{fmt_rate(kpi['low_rate'])} per 1,000", delta_color="off")
n_above = int((table["rate"] > nat_rate).sum())
c7.metric("Departments above the national rate", f"{n_above} / {len(table)}",
          help="Areas that may require attention.")


# Tabs
tab_context, tab_trends, tab_map, tab_bench, tab_quality, tab_decision = st.tabs([
    "1. Context", "2. Trends over time", "3. Map & ranking",
    "4. Benchmark & drill-down", "5. Data quality", "6. Decision Support / Recommendations"])

# ===========================================================================
# TAB 1: CONTEXT
# ===========================================================================
with tab_context:
    st.subheader("Who is this dashboard for?")
    st.write(
        "A **prefect's office or a regional crime observatory**. "
        "This person must decide **where to send resources first** and **which types of crime to monitor**."
    )

    st.subheader("Business questions")
    st.markdown(
        "1. **How has each type of crime evolved since 2016?** (tab 2)\n"
        "2. **Which departments have the highest and the lowest rates?** (tab 3)\n"
        "3. **How does a department compare with its region and with France?** (tab 4)\n"
        "4. **Which departments are outliers, and which trends may not be real?** (tabs 4, 5 and 6)"
    )

    st.subheader("What does the dataset describe?")
    st.write(
        f"Number of **offences recorded by the police and the gendarmerie** in each French department, "
        f"from {first_year} to {last_year}. There are {df['dept_code'].nunique()} departments, "
        f"{df['indicator'].nunique()} indicators and {len(df):,} rows. "
        "Each row gives the number of cases, the population and a rate per 1,000 inhabitants."
    )
    family_table = (main_df.groupby("family")["indicator"].apply(lambda s: ", ".join(sorted(s.unique())))
                    .reset_index().rename(columns={"family": "Family", "indicator": "Indicators"}))
    st.dataframe(family_table, hide_index=True, width="stretch")

    st.info("**Important:** these are *recorded* offences, not the real level of crime. "
            "More recorded cases can also mean that more victims report to the police.")

    st.subheader("How to use the dashboard")
    st.write("Use the filters in the sidebar (family, indicator, year, region, department). "
             "Then read the tabs from left to right: trends, territories, comparison, data quality, decisions.")

# ===========================================================================
# TAB 2: TRENDS
# ===========================================================================
with tab_trends:
    st.subheader("Q1 - How has crime evolved over time?")

    # Chart 1: national line chart
    series = kpis.national_series(df, indicator)
    fig = px.line(series, x="year", y="count", markers=True,
                  labels={"count": "Recorded cases in France", "year": "Year"},
                  color_discrete_sequence=[FRANCE_COLOR])
    fig.add_vline(x=2020, line_dash="dot", line_color="gray",
                  annotation_text="COVID-19 lockdowns", annotation_position="top left")
    fig.add_vline(x=year, line_color=DEPT_COLOR, line_width=2)
    fig.update_xaxes(dtick=1)
    fig.update_layout(title=f"{indicator}: recorded cases in France (orange line = selected year)",
                      height=380, margin=dict(l=0, r=0, t=50, b=0))
    st.plotly_chart(fig, width="stretch")

    # Chart 2: evolution of all indicators
    st.markdown(f"**Which types of crime changed the most between {first_year} and {year}?**")
    st.caption("Percentage changes are compared, not totals, because the counting units are different "
               "(victims, offences, suspects, vehicles).")
    ev = kpis.evolution_overview(df, year)
    if year == first_year:
        st.info("Select a later year in the sidebar to see the evolution.")
    else:
        st.plotly_chart(fig_evolution(ev, first_year, year), width="stretch", key="evolution_trends")

    # Chart 3: heatmap by region
    st.markdown(f"**Where is {indicator.lower()} highest, region by region and year by year?**")
    reg_year = region_year_table(df, indicator)
    if selected_regions:
        reg_year = reg_year[reg_year["region_name"].isin(selected_regions)]
    pivot = reg_year.pivot(index="region_name", columns="year", values="rate")
    pivot = pivot.loc[pivot[last_year].sort_values(ascending=False).index]
    fig = px.imshow(pivot, color_continuous_scale="Reds", aspect="auto",
                    labels=dict(color="Rate per 1,000", x="Year", y=""))
    fig.update_xaxes(type="category")
    fig.update_layout(height=max(300, 30 * len(pivot) + 100), margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(fig, width="stretch")

# ===========================================================================
# TAB 3: MAP AND RANKING
# ===========================================================================
with tab_map:
    st.subheader("Q2 - Which departments have the highest and lowest rates?")

    # Map
    map_df = table_view[~table_view["dept_code"].str.startswith("97")]
    try:
        geo = get_geojson()
        if map_df.empty:
            st.info("The selected regions are overseas: they are shown in the ranking but not on the map.")
        else:
            low, high = table["rate"].quantile(0.05), table["rate"].quantile(0.95)
            fig = px.choropleth(map_df, geojson=geo, locations="dept_code", featureidkey="properties.code",
                                color="rate", color_continuous_scale="Reds", range_color=(low, high),
                                hover_name="dept_label",
                                hover_data={"dept_code": False, "rate": ":.3f", "count": True, "rank": True},
                                labels={"rate": "Rate per 1,000", "count": "Cases", "rank": "Rank"})
            fig.update_geos(fitbounds="locations", visible=False)
            fig.update_layout(height=550, margin=dict(l=0, r=0, t=0, b=0))
            st.plotly_chart(fig, width="stretch")
            st.caption("Metropolitan departments only. The colour scale stops at the 5th and 95th percentiles "
                       "so that extreme values do not hide the differences between the other departments.")
    except FileNotFoundError:
        st.warning("File data/departements.geojson not found. The map cannot be displayed.")

    # Top / bottom N
    n = st.slider("Number of departments in the Top / Bottom charts", 5, 15, 10)
    top, bottom = kpis.top_bottom(table_view, n)
    col_a, col_b = st.columns(2)
    col_a.plotly_chart(fig_rank(top, nat_rate, HIGH_COLOR, f"Top {n}: highest rates"), width="stretch")
    col_b.plotly_chart(fig_rank(bottom, nat_rate, LOW_COLOR, f"Bottom {n}: lowest rates"), width="stretch")

    # Interactive table + download
    st.markdown("**Full ranking (click on a column header to sort)**")
    show = table_view[["rank", "dept_label", "region_name", "count", "population", "rate",
                       "diff_vs_national_pct", "yoy_pct", "vs_first_year_pct"]].copy()
    show.columns = ["Rank (France)", "Department", "Region", "Cases", "Population", "Rate per 1,000",
                    "Diff. vs France (%)", f"Change vs {year - 1} (%)", f"Change vs {first_year} (%)"]
    st.dataframe(
        show, hide_index=True, width="stretch",
        column_config={
            "Rate per 1,000": st.column_config.NumberColumn(format="%.3f"),
            "Diff. vs France (%)": st.column_config.NumberColumn(format="%.1f"),
            f"Change vs {year - 1} (%)": st.column_config.NumberColumn(format="%.1f"),
            f"Change vs {first_year} (%)": st.column_config.NumberColumn(format="%.1f"),
            "Cases": st.column_config.NumberColumn(format="%d"),
            "Population": st.column_config.NumberColumn(format="%d"),
        })
    file_name = f"ranking_{indicator.replace(' ', '_')}_{year}.csv"
    st.download_button("Download this table (CSV)", show.to_csv(index=False).encode("utf-8"),
                       file_name=file_name, mime="text/csv")

# ===========================================================================
# TAB 4: BENCHMARK AND DRILL-DOWN
# ===========================================================================
with tab_bench:
    st.subheader("Q3 - How does a department compare with its region and with France?")
    reg_tbl = kpis.region_table(df, indicator, year)

    if selected_code is None:
        st.info("Choose a department in the sidebar (filter 5) to see its benchmark. "
                "Below, the regions are compared with the national rate.")
    else:
        row = table[table["dept_code"] == selected_code].iloc[0]
        reg_rate = reg_tbl.loc[reg_tbl["region_name"] == row["region_name"], "rate"].iloc[0]
        st.markdown(f"### {row['dept_label']} ({row['region_name']}) - rank **{row['rank']} / {len(table)}** in {year}")

        # Benchmark table: Actual | Benchmark | Difference | % difference
        bench = pd.DataFrame([
            {"Benchmark": "France", "Actual (department)": row["rate"], "Benchmark value": nat_rate},
            {"Benchmark": f"Region: {row['region_name']}", "Actual (department)": row["rate"], "Benchmark value": reg_rate},
        ])
        bench["Difference"] = bench["Actual (department)"] - bench["Benchmark value"]
        bench["Difference (%)"] = bench["Difference"] / bench["Benchmark value"] * 100
        st.dataframe(bench, hide_index=True, width="stretch", column_config={
            "Actual (department)": st.column_config.NumberColumn(format="%.3f"),
            "Benchmark value": st.column_config.NumberColumn(format="%.3f"),
            "Difference": st.column_config.NumberColumn(format="%.3f"),
            "Difference (%)": st.column_config.NumberColumn(format="%.1f"),
        })
        st.caption("All values are rates per 1,000 inhabitants.")

        # Line chart: department vs region vs France
        dept_series = df[(df["indicator"] == indicator) & (df["dept_code"] == selected_code)][["year", "rate"]]
        dept_series = dept_series.assign(Level=row["dept_label"])
        reg_series = region_year_table(df, indicator)
        reg_series = reg_series[reg_series["region_name"] == row["region_name"]][["year", "rate"]]
        reg_series = reg_series.assign(Level=f"Region: {row['region_name']}")
        fr_series = kpis.national_series(df, indicator)[["year", "rate"]].assign(Level="France")
        lines = pd.concat([dept_series, reg_series, fr_series])
        fig = px.line(lines, x="year", y="rate", color="Level", markers=True,
                      color_discrete_map={row["dept_label"]: DEPT_COLOR,
                                          f"Region: {row['region_name']}": REGION_COLOR, "France": FRANCE_COLOR},
                      labels={"rate": "Rate per 1,000 inhabitants", "year": "Year"})
        fig.update_xaxes(dtick=1)
        fig.update_layout(height=380, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h", y=-0.25))
        st.plotly_chart(fig, width="stretch")

    # Regions vs France
    st.markdown("**Regions compared with the national rate**")
    reg_plot = reg_tbl[reg_tbl["region_name"].isin(regions_in_use)]
    fig = px.bar(reg_plot, x="rate", y="region_name", orientation="h", color_discrete_sequence=[REGION_COLOR],
                 labels={"rate": "Rate per 1,000 inhabitants", "region_name": ""})
    fig.add_vline(x=nat_rate, line_dash="dash", line_color=FRANCE_COLOR,
                  annotation_text="France", annotation_position="top")
    fig.update_layout(height=max(300, 30 * len(reg_plot) + 100), margin=dict(l=0, r=0, t=30, b=0),
                      yaxis=dict(categoryorder="array", categoryarray=list(reg_plot["region_name"])[::-1]))
    st.plotly_chart(fig, width="stretch")

    # Distribution and outliers
    st.subheader("Q4 - Which departments are outliers?")
    col_a, col_b = st.columns(2)

    with col_a:
        fig = px.box(table, y="rate", points="all", hover_name="dept_label",
                     color_discrete_sequence=[FRANCE_COLOR],
                     labels={"rate": "Rate per 1,000 inhabitants"})
        fig.add_hline(y=nat_rate, line_dash="dash", line_color=HIGH_COLOR,
                      annotation_text="National rate", annotation_position="top right")
        fig.update_layout(title="Distribution of department rates", height=420, margin=dict(l=0, r=0, t=50, b=0))
        st.plotly_chart(fig, width="stretch")

    with col_b:
        scatter_df = table.copy()
        scatter_df["Group"] = np.where(scatter_df["dept_code"] == selected_code, "Selected", "Other")
        fig = px.scatter(scatter_df, x="population", y="rate", log_x=True, color="Group",
                         hover_name="dept_label", color_discrete_map={"Selected": DEPT_COLOR, "Other": "#95A5A6"},
                         labels={"population": "Population (log scale)", "rate": "Rate per 1,000 inhabitants"})
        fig.update_layout(title="Population vs rate", height=420, margin=dict(l=0, r=0, t=50, b=0))
        st.plotly_chart(fig, width="stretch")

    outliers = kpis.find_outliers(table)
    st.markdown(f"**{len(outliers)} outlier department(s)** for *{indicator}* in {year} "
                "(more than 1.5 x IQR away from the middle 50% of departments):")
    st.dataframe(outliers[["dept_label", "region_name", "population", "rate", "diff_vs_national_pct"]]
                 .rename(columns={"dept_label": "Department", "region_name": "Region", "population": "Population",
                                  "rate": "Rate per 1,000", "diff_vs_national_pct": "Diff. vs France (%)"}),
                 hide_index=True, width="stretch",
                 column_config={"Rate per 1,000": st.column_config.NumberColumn(format="%.3f"),
                                "Diff. vs France (%)": st.column_config.NumberColumn(format="%.1f")})
    st.caption("An outlier is not an error: it is a department to look at more closely "
               "(for example Paris, where visitors and commuters are not counted in the resident population).")

# ===========================================================================
# TAB 5: DATA QUALITY
# ===========================================================================
with tab_quality:
    st.subheader("How was the data cleaned and checked?")
    st.markdown(
        "**Cleaning steps**\n"
        "1. Read the CSV with the right separator (`;`), decimal comma and encoding (UTF-8 with BOM).\n"
        "2. Keep department codes as text (`01`, `2A`).\n"
        "3. Rename columns and translate indicators into English.\n"
        "4. Check missing values and duplicates (none found).\n"
        "5. **Recompute the rate per 1,000 inhabitants** from cases and population.\n"
        "6. Group the 18 indicators into 4 families and add region and department names.\n"
        "7. Hide the two drug sub-categories from the filters to avoid double counting."
    )
    st.dataframe(load_quality_report(), hide_index=True, width="stretch")

    st.subheader("Example of a data issue: drug use and the AFD fine")
    st.write("The AFD (fixed criminal fine) procedure started in 2020. Cases handled with an AFD are counted "
             "as drug use, so the strong increase after 2020 may come from a change of procedure, not only "
             "from more drug use.")
    st.plotly_chart(fig_drugs(df), width="stretch", key="drugs_quality")

    st.subheader("Download the cleaned dataset")
    st.download_button("Download cleaned data (CSV)", df.to_csv(index=False).encode("utf-8"),
                       file_name="crime_france_clean.csv", mime="text/csv")
    st.dataframe(df.head(20), hide_index=True, width="stretch")

# ===========================================================================
# TAB 6: DECISION SUPPORT (fixed on the latest year, independent of the sidebar)
# ===========================================================================
with tab_decision:
    st.subheader("Decision Support / Recommendations")
    st.caption(f"This page always compares {first_year} with {last_year}. It does not depend on the sidebar filters.")

    # numbers used in the text
    def change_of(name):
        return ev_last.loc[ev_last["indicator"] == name, "change_pct"].iloc[0]

    theft_table = kpis.department_table(df, "Thefts without violence", last_year)
    theft_nat = kpis.national_rate(df, "Thefts without violence", last_year)
    theft_top = theft_table.iloc[0]
    n_theft_out = len(kpis.find_outliers(theft_table))

    afd_last = kpis.national_total(df, "Drug use (AFD fine)", last_year)
    drug_last = kpis.national_total(df, "Drug use (total)", last_year)
    nonafd_first = kpis.national_total(df, "Drug use (non-AFD)", first_year)
    nonafd_last = kpis.national_total(df, "Drug use (non-AFD)", last_year)

    sex_table = kpis.department_table(df, "Sexual violence", last_year)
    sex_nat = kpis.national_rate(df, "Sexual violence", last_year)

    # three key insights
    st.markdown("## Three key insights")

    st.markdown("### Insight 1 - Violence against people is rising while many thefts are falling")
    st.write(
        f"Between {first_year} and {last_year}, recorded sexual violence changed by "
        f"**{change_of('Sexual violence'):+.0f}%** and domestic physical violence by "
        f"**{change_of('Domestic physical violence'):+.0f}%**. At the same time, violent thefts without weapon "
        f"changed by **{change_of('Violent thefts without weapon'):+.0f}%** and home burglaries by "
        f"**{change_of('Home burglaries'):+.0f}%**."
    )
    st.caption("Evidence: observed data (chart below). Assumption: part of the rise in violence may come from "
               "more victims reporting to the police. The data cannot separate the two effects.")
    st.plotly_chart(fig_evolution(ev_last, first_year, last_year), width="stretch", key="evolution_decision")

    st.markdown("### Insight 2 - Territorial differences are very large")
    st.write(
        f"For thefts without violence in {last_year}, **{theft_top['dept_name']}** has "
        f"**{theft_top['rate']:.1f}** cases per 1,000 inhabitants, which is "
        f"**{theft_top['rate'] / theft_nat:.1f} times the national rate** ({theft_nat:.1f}). "
        f"{n_theft_out} department(s) are statistical outliers."
    )
    st.caption("Evidence: observed data (chart below). Assumption: very high rates in big cities are partly "
               "explained by visitors and commuters, who are not in the resident population.")
    top_theft, _ = kpis.top_bottom(theft_table, 10)
    st.plotly_chart(fig_rank(top_theft, theft_nat, HIGH_COLOR, "Thefts without violence: top 10 departments"),
                    width="stretch")

    st.markdown("### Insight 3 - Some trends come from procedures, not only from behaviour")
    st.write(
        f"Recorded drug use rose strongly after 2020, but in {last_year} **{afd_last / drug_last * 100:.0f}%** "
        f"of the cases come from the AFD procedure, which did not exist before 2020. "
        f"Cases outside the AFD went from {nonafd_first:,} to {nonafd_last:,} "
        f"(**{kpis.pct_change(nonafd_last, nonafd_first):+.0f}%**)."
    )
    st.caption("Evidence: observed data (chart below). A rise in recorded cases is not automatically a rise in the "
               "real phenomenon.")
    st.plotly_chart(fig_drugs(df), width="stretch", key="drugs_decision")

    # two recommendations
    st.markdown("## Two recommendations")

    st.markdown("### Recommendation 1 - Review the departments with the highest sexual violence rates")
    st.write(
        "Start a targeted review (prevention, victim support, reporting channels) in the departments "
        "with the highest rates of sexual violence, and check whether their rates are also rising fast. "
        "This follows Insight 1 and the table below."
    )
    rec_table = sex_table.head(5)[["rank", "dept_label", "region_name", "rate", "diff_vs_national_pct",
                                   "vs_first_year_pct"]]
    rec_table.columns = ["Rank", "Department", "Region", "Rate per 1,000", "Diff. vs France (%)",
                         f"Change vs {first_year} (%)"]
    st.dataframe(rec_table, hide_index=True, width="stretch", column_config={
        "Rate per 1,000": st.column_config.NumberColumn(format="%.3f"),
        "Diff. vs France (%)": st.column_config.NumberColumn(format="%.1f"),
        f"Change vs {first_year} (%)": st.column_config.NumberColumn(format="%.1f")})
    st.caption(f"Top 5 departments for sexual violence in {last_year}. National rate: {sex_nat:.2f} per 1,000.")

    st.markdown("### Recommendation 2 - Monitor drug use with and without the AFD separately")
    st.write(
        "Before moving resources because of the increase in drug use, analyse AFD cases and other cases "
        "separately, and compare them with other sources (for example health surveys). "
        "This follows Insight 3 and the chart above."
    )

    # one limitation
    st.markdown("## One limitation")
    st.warning(
        "**Do not conclude that a department is 'more dangerous' or that crime 'really' increased.** "
        "The data contains offences recorded by the police and the gendarmerie. These numbers depend on "
        "reporting behaviour, police activity, changes of procedure (such as the AFD) and the resident population "
        "(approximate after 2023). The dashboard shows differences and trends, not their causes."
    )