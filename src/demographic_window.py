"""
demographic_window.py
=====================
Nigeria and Ghana's demographic window: changes in the age-dependency ratio
and the working-age share, 2000-2023.

Author: Chukwu Chioma Christian

What this script does, step by step:
  1. Gets four indicators from the World Bank World Development Indicators (WDI).
  2. Gets the UN World Population Prospects 2024 (WPP 2024) data: population by age,
     fertility and life expectancy, and the UN medium projection to 2100.
  3. Checks that the data are complete and add up, and compares WDI with the UN figures.
  4. Builds the tables used in the paper and saves them in outputs/tables.
  5. Draws the figures and saves them in outputs/figures.

How to run it (from the main folder of the repository):
    pip install -r requirements.txt
    python src/demographic_window.py

All numbers in the paper come from the files in "outputs".
If there is no internet, the script uses the saved copies in "data/raw".
"""

import datetime
import os
import sys

import matplotlib

matplotlib.use("Agg")  # save figures without opening a window
import matplotlib.pyplot as plt
import pandas as pd
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from un_wpp import build_wpp_tables  # noqa: E402

# ----------------------------------------------------------------------------
# 1. SETTINGS
# ----------------------------------------------------------------------------
START_YEAR = 2000
END_YEAR = 2023

COUNTRIES = {"NGA": "Nigeria", "GHA": "Ghana"}

INDICATORS = {
    "SP.POP.DPND": "adr_total",       # age dependency ratio, total (% of working-age population)
    "SP.POP.DPND.YG": "adr_young",    # age dependency ratio, young (ages 0-14)
    "SP.POP.DPND.OL": "adr_old",      # age dependency ratio, old (ages 65+)
    "SP.POP.1564.TO.ZS": "was",       # population ages 15-64 (% of total population)
}

BENCHMARK_YEARS = [2000, 2003, 2006, 2009, 2012, 2015, 2018, 2020, 2021, 2022, 2023]

# Demographic window rule used in the paper: total dependency ratio below 70.
# Because WAS = 100 / (1 + ADR/100), this is the same as a working-age share above 58.82%.
ADR_THRESHOLD = 70.0
WAS_THRESHOLD = 100 / (1 + ADR_THRESHOLD / 100)
# UN Population Division rule (extra information): children under 15 below 30% of the
# population and people 65+ below 15%.
CHILD_SHARE_THRESHOLD = 30.0
ELDERLY_SHARE_THRESHOLD = 15.0

# None = split the period at the year when Nigeria's dependency ratio was highest
SPLIT_YEAR = None

# Colours: Nigeria blue, Ghana orange (colour-blind safe pair)
COLOURS = {"Nigeria": "#257de0", "Ghana": "#f47230"}
MARKERS = {"Nigeria": "o", "Ghana": "s"}

# Folders
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
WPP_DIR = os.path.join(RAW_DIR, "un_wpp2024")
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
TAB_DIR = os.path.join(BASE_DIR, "outputs", "tables")
FIG_DIR = os.path.join(BASE_DIR, "outputs", "figures")
RAW_FILE = os.path.join(RAW_DIR, "wdi_raw.csv")
DATE_FILE = os.path.join(RAW_DIR, "retrieved_on.txt")


# ----------------------------------------------------------------------------
# 2. GET THE WORLD BANK DATA
# ----------------------------------------------------------------------------
def download_from_wdi():
    """Download the four indicators from the World Bank API (long format)."""
    pieces = []
    last_updated = ""
    country_codes = ";".join(COUNTRIES.keys())
    for code, short_name in INDICATORS.items():
        url = f"https://api.worldbank.org/v2/country/{country_codes}/indicator/{code}"
        params = {"format": "json", "date": f"{START_YEAR}:{END_YEAR}", "per_page": 200}
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        payload = response.json()
        if len(payload) < 2 or payload[1] is None:
            raise ValueError(f"The World Bank API returned no data for {code}")
        last_updated = payload[0].get("lastupdated", last_updated)
        rows = [
            {
                "iso3": r["countryiso3code"],
                "year": int(r["date"]),
                "indicator": short_name,
                "wdi_code": code,
                "value": r["value"],
                "note": f"World Bank API v2, WDI last updated {payload[0].get('lastupdated', '')}",
            }
            for r in payload[1]
        ]
        pieces.append(pd.DataFrame(rows))
    return pd.concat(pieces, ignore_index=True), last_updated


def get_wdi_data():
    """Try the World Bank API first. If there is no internet, use the saved copy."""
    try:
        long_data, last_updated = download_from_wdi()
        long_data.to_csv(RAW_FILE, index=False)
        with open(DATE_FILE, "w") as f:
            f.write(
                f"WDI data retrieved on {datetime.date.today().isoformat()} from the World Bank "
                f"API v2 (WDI database last updated {last_updated}).\n"
                "UN WPP 2024 files from https://github.com/PPgp/wpp2024 (official UN Population "
                "Division R data package).\n"
            )
        print("WDI: data downloaded and saved to data/raw/wdi_raw.csv")
    except Exception as error:
        print(f"WDI: could not download the data ({type(error).__name__}).")
        if not os.path.exists(RAW_FILE):
            raise SystemExit("No saved copy of the WDI data found. Connect to the internet and run again.")
        print("WDI: using the saved copy data/raw/wdi_raw.csv")
        long_data = pd.read_csv(RAW_FILE)
    return long_data


def tidy(long_data):
    """One row per country and year, plus population shares."""
    long_data = long_data.dropna(subset=["value"])
    wide = long_data.pivot_table(index=["iso3", "year"], columns="indicator", values="value").reset_index()
    wide.columns.name = None
    wide["country"] = wide["iso3"].map(COUNTRIES)
    wide = wide[(wide["year"] >= START_YEAR) & (wide["year"] <= END_YEAR)]
    wide = wide.sort_values(["country", "year"]).reset_index(drop=True)
    # shares of the total population (children 0-14 and elderly 65+)
    wide["child_share"] = wide["adr_young"] * wide["was"] / 100
    wide["old_share"] = wide["adr_old"] * wide["was"] / 100
    return wide


# ----------------------------------------------------------------------------
# 3. CHECKS
# ----------------------------------------------------------------------------
def run_checks(df, wpp):
    lines = []
    expected = END_YEAR - START_YEAR + 1
    for country in COUNTRIES.values():
        n = int((df["country"] == country).sum())
        lines.append(f"{country}: {n} yearly observations (expected {expected})")

    gap1 = (100 / (1 + df["adr_total"] / 100) - df["was"]).abs().max()
    lines.append(f"Largest difference between WDI working-age share and 100/(1+ADR/100): {gap1:.3f} points")
    gap2 = (df["adr_young"] + df["adr_old"] - df["adr_total"]).abs().max()
    lines.append(f"Largest difference between (youth + old-age ratio) and total ratio: {gap2:.6f} points")

    both = df.merge(wpp, on=["country", "year"], suffixes=("_wdi", "_wpp"))
    for col in ["adr_total", "adr_young", "adr_old", "was"]:
        diff = (both[f"{col}_wdi"] - both[f"{col}_wpp"]).abs()
        lines.append(f"WDI vs UN WPP 2024, {col}: mean absolute difference {diff.mean():.2f}, largest {diff.max():.2f} points")
    return lines


# ----------------------------------------------------------------------------
# 4. TABLES
# ----------------------------------------------------------------------------
def by_country(df, country):
    return df[df["country"] == country].set_index("year")


def make_table_4_1(df):
    ng, gh = by_country(df, "Nigeria"), by_country(df, "Ghana")
    table = pd.DataFrame({"Nigeria total ADR (%)": ng["adr_total"], "Ghana total ADR (%)": gh["adr_total"]})
    table["ADR gap (NG - GH)"] = table["Nigeria total ADR (%)"] - table["Ghana total ADR (%)"]
    table["Nigeria working-age share (%)"] = ng["was"]
    table["Ghana working-age share (%)"] = gh["was"]
    table["WAS gap (GH - NG)"] = table["Ghana working-age share (%)"] - table["Nigeria working-age share (%)"]
    table = table.loc[BENCHMARK_YEARS]
    change = table.loc[END_YEAR] - table.loc[START_YEAR]
    table = table.round(2)
    table.loc[f"Change ({START_YEAR}-{END_YEAR}), points"] = change.round(2)
    table.index.name = "Year"
    return table


def window_status(adr_value):
    if adr_value < ADR_THRESHOLD:
        return f"Window open (ADR below {ADR_THRESHOLD:.0f})"
    return f"Pre-window (ADR {ADR_THRESHOLD:.0f} or above)"


def make_table_4_2(df):
    rows = [
        ("Total age dependency ratio (%)", "adr_total"),
        ("Youth dependency ratio, 0-14 (%)", "adr_young"),
        ("Old-age dependency ratio, 65+ (%)", "adr_old"),
        ("Working-age share, 15-64 (%)", "was"),
        ("Child population share, 0-14 (%)", "child_share"),
        ("Elderly population share, 65+ (%)", "old_share"),
    ]
    ng, gh = by_country(df, "Nigeria"), by_country(df, "Ghana")
    records = []
    for label, col in rows:
        records.append(
            {
                "Indicator": label,
                f"Nigeria ({START_YEAR})": ng.loc[START_YEAR, col],
                f"Nigeria ({END_YEAR})": ng.loc[END_YEAR, col],
                "Nigeria change (points)": ng.loc[END_YEAR, col] - ng.loc[START_YEAR, col],
                f"Ghana ({START_YEAR})": gh.loc[START_YEAR, col],
                f"Ghana ({END_YEAR})": gh.loc[END_YEAR, col],
                "Ghana change (points)": gh.loc[END_YEAR, col] - gh.loc[START_YEAR, col],
            }
        )
    table = pd.DataFrame(records).set_index("Indicator").round(2).astype(object)
    table.loc[f"Demographic window status ({END_YEAR})"] = [
        "", window_status(ng.loc[END_YEAR, "adr_total"]), "",
        "", window_status(gh.loc[END_YEAR, "adr_total"]), "",
    ]
    return table


def make_change_table(df, split_year):
    periods = [
        ("Full period", START_YEAR, END_YEAR),
        ("Sub-period I", START_YEAR, split_year),
        ("Sub-period II", split_year, END_YEAR),
    ]
    indicators = [("adr_total", "Total ADR (%)"), ("adr_young", "Youth ADR (%)"), ("was", "Working-age share (%)")]
    rows = []
    for country in COUNTRIES.values():
        d = by_country(df, country)
        for col, label in indicators:
            for period_name, y0, y1 in periods:
                n_years = y1 - y0
                if n_years <= 0:
                    continue
                v0, v1 = d.loc[y0, col], d.loc[y1, col]
                rows.append(
                    {
                        "Country": country, "Indicator": label, "Period": period_name,
                        "From": y0, "To": y1, "Start value": v0, "End value": v1,
                        "Change (points)": v1 - v0,
                        "Average change per year (points)": (v1 - v0) / n_years,
                        "Compound annual growth rate (%)": ((v1 / v0) ** (1 / n_years) - 1) * 100,
                    }
                )
    return pd.DataFrame(rows).round(3)


def make_threshold_table(df):
    rows = []
    for country in COUNTRIES.values():
        d = by_country(df, country)
        below = d.index[d["adr_total"] < ADR_THRESHOLD]
        if len(below) > 0:
            first_year = int(below.min())
            stays = bool((d.loc[first_year:, "adr_total"] < ADR_THRESHOLD).all())
            first_text, sustained_text = str(first_year), ("Yes" if stays else "No")
        else:
            first_text, sustained_text = "Not reached", "-"
        above = d.index[d["was"] > WAS_THRESHOLD]
        first_was = str(int(above.min())) if len(above) > 0 else "Not reached"
        last = d.loc[END_YEAR]
        un_rule = last["child_share"] < CHILD_SHARE_THRESHOLD and last["old_share"] < ELDERLY_SHARE_THRESHOLD
        rows.append(
            {
                "Country": country,
                "Peak ADR year": int(d["adr_total"].idxmax()),
                "Peak ADR (%)": round(d["adr_total"].max(), 2),
                f"First year ADR below {ADR_THRESHOLD:.0f}": first_text,
                "Stays below afterwards": sustained_text,
                f"First year working-age share above {WAS_THRESHOLD:.2f}": first_was,
                f"ADR in {END_YEAR} (%)": round(last["adr_total"], 2),
                f"Working-age share in {END_YEAR} (%)": round(last["was"], 2),
                f"Child share in {END_YEAR} (%)": round(last["child_share"], 2),
                f"UN rule met in {END_YEAR} (child share < 30% and 65+ < 15%)": "Yes" if un_rule else "No",
            }
        )
    return pd.DataFrame(rows)


def make_full_table(df):
    ng, gh = by_country(df, "Nigeria"), by_country(df, "Ghana")
    table = pd.DataFrame(
        {
            "Nigeria total ADR": ng["adr_total"], "Nigeria youth ADR": ng["adr_young"],
            "Nigeria old-age ADR": ng["adr_old"], "Nigeria working-age share": ng["was"],
            "Ghana total ADR": gh["adr_total"], "Ghana youth ADR": gh["adr_young"],
            "Ghana old-age ADR": gh["adr_old"], "Ghana working-age share": gh["was"],
        }
    ).round(2)
    table.index.name = "Year"
    return table


def make_comparison_table(df, wpp):
    """WDI values next to the values computed from UN WPP 2024 population counts."""
    both = df.merge(wpp, on=["country", "year"], suffixes=(" (WDI)", " (UN WPP 2024)"))
    cols = ["country", "year"]
    for c in ["adr_total", "adr_young", "adr_old", "was"]:
        both[f"{c} difference"] = both[f"{c} (WDI)"] - both[f"{c} (UN WPP 2024)"]
        cols += [f"{c} (WDI)", f"{c} (UN WPP 2024)", f"{c} difference"]
    return both[cols].round(2)


def make_drivers_table(drivers):
    """Total fertility rate and life expectancy (UN WPP 2024) at benchmark years."""
    d = drivers[drivers["year"].isin(BENCHMARK_YEARS)]
    table = d.pivot_table(index="year", columns="country", values=["tfr", "life_expectancy"])
    table.columns = [
        f"{country} {'total fertility rate (births per woman)' if v == 'tfr' else 'life expectancy at birth (years)'}"
        for v, country in table.columns
    ]
    table.index.name = "Year"
    return table.round(2)


def make_projection_table(projection):
    """UN medium-variant projection: when does each country's ADR fall below 70?"""
    rows = []
    for country in COUNTRIES.values():
        p = projection[projection["country"] == country].set_index("year")
        below = p.index[p["adr_total"] < ADR_THRESHOLD]
        child = p.index[p["adr_young"] * p["was"] / 100 < CHILD_SHARE_THRESHOLD]
        rows.append(
            {
                "Country": country,
                "Projected ADR 2030 (%)": round(p.loc[2030, "adr_total"], 2),
                "Projected ADR 2040 (%)": round(p.loc[2040, "adr_total"], 2),
                "Projected ADR 2050 (%)": round(p.loc[2050, "adr_total"], 2),
                "First projected year ADR below 70": int(below.min()) if len(below) else "After 2100",
                "First projected year child share below 30%": int(child.min()) if len(child) else "After 2100",
                "Lowest projected ADR (%)": round(p["adr_total"].min(), 2),
                "Year of lowest projected ADR": int(p["adr_total"].idxmin()),
            }
        )
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------
# 5. FIGURES
# ----------------------------------------------------------------------------
def style(ax, xlabel, ylabel):
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
    ax.grid(axis="x", visible=False)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    for side in ["left", "bottom"]:
        ax.spines[side].set_color("#9c9c9c")
    ax.tick_params(colors="#444444")


def draw_line_chart(data, column, ylabel, filename, threshold=None, threshold_label="", x0=START_YEAR, x1=END_YEAR):
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    for country in COUNTRIES.values():
        d = data[(data["country"] == country) & (data["year"].between(x0, x1))]
        ax.plot(d["year"], d[column], color=COLOURS[country], linewidth=2, marker=MARKERS[country],
                markersize=4 if x1 - x0 <= 30 else 0, label=country)
        last = d.iloc[-1]
        ax.annotate(f"{country} {last[column]:.1f}", (last["year"], last[column]), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=9, color="#222222")
    if x1 > END_YEAR:
        ax.axvline(END_YEAR + 0.5, color="#bbbbbb", linewidth=1)
        ax.text(END_YEAR + 1, ax.get_ylim()[1], "UN medium projection →", va="top", fontsize=8, color="#666666")
    if threshold is not None:
        ax.axhline(threshold, linestyle="--", color="#9c9c9c", linewidth=1)
        ax.text(x0 + 0.3, threshold, f" {threshold_label}", va="bottom", fontsize=8, color="#666666")
    style(ax, "Year", ylabel)
    ax.set_xlim(x0, x1 + (x1 - x0) * 0.12)
    ax.legend(frameon=False, loc="best")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, filename), dpi=300)
    plt.close(fig)


def draw_components(df, filename):
    """Youth and old-age dependency, one panel per country, same scale."""
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), sharey=True)
    for ax, country in zip(axes, COUNTRIES.values()):
        d = by_country(df, country)
        ax.plot(d.index, d["adr_young"], color=COLOURS[country], linewidth=2, label="Youth (0-14)")
        ax.plot(d.index, d["adr_old"], color=COLOURS[country], linewidth=2, linestyle=":", label="Old-age (65+)")
        ax.set_title(country, fontsize=11, loc="left")
        style(ax, "Year", "Dependents per 100 persons aged 15-64" if country == "Nigeria" else "")
        ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, filename), dpi=300)
    plt.close(fig)


# ----------------------------------------------------------------------------
# 6. MAIN PROGRAM
# ----------------------------------------------------------------------------
def main():
    for folder in [RAW_DIR, WPP_DIR, PROC_DIR, TAB_DIR, FIG_DIR]:
        os.makedirs(folder, exist_ok=True)

    df = tidy(get_wdi_data())
    missing = set(INDICATORS.values()) - set(df.columns)
    if missing:
        raise SystemExit(f"These indicators are missing from the data: {missing}")

    wpp_est, wpp_proj, drivers = build_wpp_tables(WPP_DIR)
    wpp_window = wpp_est[wpp_est["year"].between(START_YEAR, END_YEAR)]

    # processed data files
    df.to_csv(os.path.join(PROC_DIR, "wdi_nigeria_ghana_2000_2023.csv"), index=False)
    wpp_est.round(4).to_csv(os.path.join(PROC_DIR, "un_wpp2024_indicators_1950_2023.csv"), index=False)
    wpp_proj.round(4).to_csv(os.path.join(PROC_DIR, "un_wpp2024_projection_medium_2024_2100.csv"), index=False)
    drivers.round(4).to_csv(os.path.join(PROC_DIR, "un_wpp2024_fertility_life_expectancy_1950_2023.csv"), index=False)

    summary = ["CHECKS"] + run_checks(df, wpp_window)
    if os.path.exists(DATE_FILE):
        with open(DATE_FILE) as f:
            summary.append(f.read().strip())

    nigeria = by_country(df, "Nigeria")
    split_year = SPLIT_YEAR if SPLIT_YEAR is not None else int(nigeria["adr_total"].idxmax())
    summary.append(f"Split year used for the sub-periods: {split_year}")

    tables = {
        "table_4_1.csv": (make_table_4_1(df), True),
        "table_4_2.csv": (make_table_4_2(df), True),
        "table_change_rates.csv": (make_change_table(df, split_year), False),
        "table_window_thresholds.csv": (make_threshold_table(df), False),
        "table_drivers_fertility_life_expectancy.csv": (make_drivers_table(drivers), True),
        "table_un_projection_window.csv": (make_projection_table(wpp_proj), False),
        "table_wdi_vs_un_wpp2024.csv": (make_comparison_table(df, wpp_window), False),
        "appendix_all_years.csv": (make_full_table(df), True),
    }
    for name, (table, keep_index) in tables.items():
        table.to_csv(os.path.join(TAB_DIR, name), index=keep_index)

    # figures
    draw_line_chart(df, "adr_total", "Dependents per 100 persons aged 15-64",
                    "figure_1_age_dependency_ratio.png", ADR_THRESHOLD, f"window threshold: {ADR_THRESHOLD:.0f}")
    draw_line_chart(df, "was", "Population aged 15-64 (% of total)",
                    "figure_2_working_age_share.png", WAS_THRESHOLD, f"window threshold: {WAS_THRESHOLD:.2f}")
    draw_components(df, "figure_3_youth_and_old_age_dependency.png")
    draw_line_chart(drivers, "tfr", "Births per woman (UN WPP 2024)", "figure_4_total_fertility_rate.png")
    history_and_projection = pd.concat([wpp_est[wpp_est["year"] >= START_YEAR], wpp_proj])
    draw_line_chart(history_and_projection, "adr_total", "Dependents per 100 persons aged 15-64 (UN WPP 2024)",
                    "figure_5_un_projection_to_2060.png", ADR_THRESHOLD, "window threshold: 70",
                    x0=START_YEAR, x1=2060)

    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 20)
    for name, (table, _) in tables.items():
        if name.startswith("table_wdi_vs") or name.startswith("appendix"):
            continue
        print(f"\n=== {name} ===")
        print(table.to_string())
    print("\n" + "\n".join(summary))
    with open(os.path.join(BASE_DIR, "outputs", "summary.txt"), "w") as f:
        f.write("\n".join(summary) + "\n")
    print("\nDone. Tables and figures are in the outputs folder.")


if __name__ == "__main__":
    main()
