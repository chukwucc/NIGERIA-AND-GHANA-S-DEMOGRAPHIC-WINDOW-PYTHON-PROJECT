"""
un_wpp.py
=========
Second, independent data source: United Nations, World Population Prospects 2024 (WPP 2024).

The UN Population Division publishes WPP 2024 as an official R data package
(https://github.com/PPgp/wpp2024). This module:
  1. downloads the raw text files for population by single year of age (men and women),
     total fertility rate and life expectancy from that repository,
  2. keeps only Nigeria (UN code 566) and Ghana (UN code 288),
  3. saves the extracts in data/raw/un_wpp2024/,
  4. computes the dependency ratios and the working-age share from the population counts.

If there is no internet, it uses the saved extracts.
Population values in WPP are in thousands, on 1 July of each year.
"""

import os

import pandas as pd
import requests

WPP_URL = "https://raw.githubusercontent.com/PPgp/wpp2024/main/data-raw/"
UN_CODES = {566: "Nigeria", 288: "Ghana"}

# raw file in the UN repository  ->  name of the saved extract
FILES = {
    "popM.txt": "pop_male_by_age_estimates_1949_2023.csv",
    "popF.txt": "pop_female_by_age_estimates_1949_2023.csv",
    "popMprojMed.txt": "pop_male_by_age_projection_medium_2024_2100.csv",
    "popFprojMed.txt": "pop_female_by_age_projection_medium_2024_2100.csv",
    "tfr.txt": "total_fertility_rate_1950_2023.csv",
    "e0B.txt": "life_expectancy_both_sexes_1950_2023.csv",
}


def get_wpp_files(folder):
    """Download the UN files (or use the saved copies) and return them as tables."""
    os.makedirs(folder, exist_ok=True)
    tables = {}
    for raw_name, saved_name in FILES.items():
        saved_path = os.path.join(folder, saved_name)
        try:
            response = requests.get(WPP_URL + raw_name, timeout=120)
            response.raise_for_status()
            from io import StringIO

            data = pd.read_csv(StringIO(response.text), sep="\t")
            data = data[data["country_code"].isin(UN_CODES.keys())]
            data.to_csv(saved_path, index=False)
            print(f"UN WPP 2024: downloaded {raw_name}")
        except Exception as error:
            if not os.path.exists(saved_path):
                raise SystemExit(f"Could not get {raw_name} ({type(error).__name__}) and no saved copy exists.")
            data = pd.read_csv(saved_path)
            print(f"UN WPP 2024: using saved copy of {raw_name}")
        tables[raw_name] = data
    return tables


def _to_long(table, value_name):
    """Wide UN table (one column per year) -> long table."""
    year_cols = [c for c in table.columns if str(c).isdigit()]
    id_cols = [c for c in ["country_code", "age"] if c in table.columns]
    long = table.melt(id_vars=id_cols, value_vars=year_cols, var_name="year", value_name=value_name)
    long["year"] = long["year"].astype(int)
    long["country"] = long["country_code"].map(UN_CODES)
    return long


def indicators_from_population(male, female):
    """Dependency ratios and working-age share from population by single year of age."""
    m = _to_long(male, "male")
    f = _to_long(female, "female")
    pop = m.merge(f, on=["country_code", "country", "age", "year"])
    pop["age"] = pop["age"].astype(str).str.replace("+", "", regex=False).astype(int)
    pop["total"] = pop["male"] + pop["female"]

    def group(row_ages):
        return pop[pop["age"].isin(row_ages)].groupby(["country", "year"])["total"].sum()

    children = group(range(0, 15))
    working = group(range(15, 65))
    elderly = group(range(65, 101))
    everyone = pop.groupby(["country", "year"])["total"].sum()

    out = pd.DataFrame(
        {
            "population_millions": everyone / 1000,
            "adr_total": (children + elderly) / working * 100,
            "adr_young": children / working * 100,
            "adr_old": elderly / working * 100,
            "was": working / everyone * 100,
        }
    ).reset_index()
    return out


def build_wpp_tables(folder):
    """Return (estimates 1950-2023, projections 2024-2100, fertility and life expectancy)."""
    t = get_wpp_files(folder)
    estimates = indicators_from_population(t["popM.txt"], t["popF.txt"])
    estimates = estimates[estimates["year"] >= 1950]
    projection = indicators_from_population(t["popMprojMed.txt"], t["popFprojMed.txt"])

    tfr = _to_long(t["tfr.txt"].drop(columns=["country", "last.observed"], errors="ignore"), "tfr")
    e0 = _to_long(t["e0B.txt"].drop(columns=["country", "last.observed"], errors="ignore"), "life_expectancy")
    drivers = tfr.merge(e0, on=["country_code", "country", "year"])[
        ["country", "year", "tfr", "life_expectancy"]
    ]
    return estimates, projection, drivers
