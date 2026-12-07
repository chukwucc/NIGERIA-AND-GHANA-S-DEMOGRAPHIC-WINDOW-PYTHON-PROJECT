# Nigeria and Ghana's Demographic Window: Python Analysis (2000-2023)

Data and code for the research paper:

**"Nigeria and Ghana's Demographic Window: Changes in the Age-Dependency Ratio and Working-Age Share, 2000-2023"**
by **Chukwu Chioma Christian**

The analysis uses only real, official data:

- **World Bank, World Development Indicators (WDI)**, the main source for the paper's numbers.
- **United Nations, World Population Prospects 2024 (WPP 2024)**, used as an independent check, for fertility and
  life expectancy, and for the UN projection to 2100.

---

## Main results (WDI)

| | Nigeria 2000 | Nigeria 2023 | Ghana 2000 | Ghana 2023 |
|---|---|---|---|---|
| Total age dependency ratio (dependents per 100 aged 15-64) | 87.88 | 80.25 | 83.18 | 66.14 |
| Youth dependency ratio (0-14) | 82.17 | 74.79 | 77.43 | 60.11 |
| Old-age dependency ratio (65+) | 5.71 | 5.46 | 5.75 | 6.03 |
| Working-age share, 15-64 (% of population) | 53.23 | 55.48 | 54.59 | 60.19 |

- Nigeria's dependency ratio **rose** to a peak of **90.38 in 2012**, then fell by 10.13 points to 2023.
- Ghana's ratio fell **every year** and went **below 70 in 2019** (69.46). It has stayed below 70 since.
- UN WPP 2024 total fertility rate, 2000 to 2023: Nigeria 6.12 to 4.48; Ghana 4.83 to 3.40 births per woman.
- UN medium projection: Nigeria's dependency ratio may fall below 70 around **2030**.

![Figure 1](outputs/figures/figure_1_age_dependency_ratio.png)

---

## Quick start

```bash
git clone https://github.com/<your-username>/nigeria-ghana-demographic-window.git
cd nigeria-ghana-demographic-window

python -m venv venv
source venv/bin/activate        # Linux / Mac
# venv\Scripts\activate         # Windows

pip install -r requirements.txt
python src/demographic_window.py          # downloads the data again and rebuilds every table and figure
jupyter notebook notebooks/analysis.ipynb # optional: step-by-step notebook
```

Without internet, the script uses the saved copies in `data/raw/`.

---

## Repository structure

```
nigeria-ghana-demographic-window/
├── README.md
├── requirements.txt
├── LICENSE
├── CITATION.cff
├── src/
│   ├── demographic_window.py   # main script: WDI data, checks, tables, figures
│   └── un_wpp.py               # UN WPP 2024 data: download, extract, compute indicators
├── notebooks/
│   └── analysis.ipynb          # the same analysis, step by step
├── data/
│   ├── raw/
│   │   ├── wdi_raw.csv                 # World Bank WDI, 4 indicators, 2000-2023
│   │   ├── retrieved_on.txt            # download dates and database version
│   │   └── un_wpp2024/                 # UN WPP 2024 extracts for Nigeria and Ghana
│   │       ├── pop_male_by_age_estimates_1949_2023.csv
│   │       ├── pop_female_by_age_estimates_1949_2023.csv
│   │       ├── pop_male_by_age_projection_medium_2024_2100.csv
│   │       ├── pop_female_by_age_projection_medium_2024_2100.csv
│   │       ├── total_fertility_rate_1950_2023.csv
│   │       └── life_expectancy_both_sexes_1950_2023.csv
│   └── processed/
│       ├── wdi_nigeria_ghana_2000_2023.csv
│       ├── un_wpp2024_indicators_1950_2023.csv
│       ├── un_wpp2024_projection_medium_2024_2100.csv
│       └── un_wpp2024_fertility_life_expectancy_1950_2023.csv
├── outputs/
│   ├── summary.txt                     # data checks and split year
│   ├── tables/                         # every table in the paper (CSV)
│   └── figures/                        # Figures 1-5 (PNG, 300 dpi)
└── report/
    ├── Nigeria_and_Ghana_Demographic_Window_2000_2023_Chukwu_Chioma_Christian.docx
    ├── Nigeria_and_Ghana_Demographic_Window_2000_2023_Chukwu_Chioma_Christian.pdf
    └── REFERENCE_REPORTS.md            # official UN and World Bank reports on the topic
```

---

## Data

### World Bank WDI

| WDI code | Indicator |
|---|---|
| SP.POP.DPND | Age dependency ratio, total (% of working-age population) |
| SP.POP.DPND.YG | Age dependency ratio, young (% of working-age population) |
| SP.POP.DPND.OL | Age dependency ratio, old (% of working-age population) |
| SP.POP.1564.TO.ZS | Population ages 15-64 (% of total population) |

Countries: Nigeria (NGA), Ghana (GHA). Years: 2000-2023. Retrieved 2 December 2026 from the World Bank API
(WDI database last updated 11 November 2026).

**Note on SP.POP.1564.TO.ZS.** On 2 December 2026 the API request for this one series failed. In the saved file it is
filled with the exact identity `100 / (1 + SP.POP.DPND / 100)` and marked in the `note` column. Both series come
from the same population counts, so the values are the same. Run the script with internet to replace them with the
official series.

### UN World Population Prospects 2024

Taken from the official UN Population Division data package (https://github.com/PPgp/wpp2024): population by sex and
single year of age (thousands, 1 July), total fertility rate, life expectancy at birth, and the medium-variant
projection. Only the rows for Nigeria (UN code 566) and Ghana (UN code 288) are stored here.

---

## Methods

- Total age dependency ratio (ADR) = (population 0-14 + population 65+) / population 15-64 × 100
- Working-age share (WAS) = population 15-64 / total population × 100, so WAS = 100 / (1 + ADR/100)
- Demographic window: ADR below 70 (the same as WAS above 58.82%)
- UN rule (extra information): children 0-14 below 30% of the population and persons 65+ below 15%
- Sub-periods: split at Nigeria's peak year (2012). Change `SPLIT_YEAR` in the script to use another year.
- Change measures: change in points, average change per year, compound annual growth rate

## Data checks (from `outputs/summary.txt`)

- 24 yearly observations for each country, no gaps.
- Youth ratio + old-age ratio = total ratio (largest difference 0.000000 points).
- WDI compared with the UN WPP 2024 values computed from population by age: mean absolute difference 0.32 points for
  the total ratio (largest 0.72) and 0.10 points for the working-age share (largest 0.22). The small differences come from
  World Bank staff adjustments to the UN estimates; the trends are the same.

## Outputs

| File | Content |
|---|---|
| `table_4_1.csv` | Dependency ratio and working-age share at benchmark years, with Nigeria-Ghana gaps (Table 4.1) |
| `table_4_2.csv` | Youth, old-age and total dependency, population shares, window status (Table 4.2) |
| `table_drivers_fertility_life_expectancy.csv` | Fertility and life expectancy, UN WPP 2024 (Table 4.3) |
| `table_change_rates.csv` | Change, average yearly change and growth rate, full period and two sub-periods |
| `table_window_thresholds.csv` | Peak year, first year below 70, UN rule check |
| `table_un_projection_window.csv` | UN medium projection: when each country goes below 70 |
| `table_wdi_vs_un_wpp2024.csv` | WDI next to UN WPP 2024, year by year |
| `appendix_all_years.csv` | All years for both countries (appendix) |
| `figure_1` to `figure_5` | Dependency ratio; working-age share; youth and old-age ratios; fertility; UN projection to 2060 |

## Sources

- World Bank (2026). *World Development Indicators*. https://data.worldbank.org/ (CC BY 4.0)
- United Nations, Department of Economic and Social Affairs, Population Division (2024). *World Population Prospects 2024*.
  https://population.un.org/wpp/ (CC BY 3.0 IGO)
- United Nations, Department of Economic and Social Affairs, Population Division (2024). *World Population Prospects 2024:
  Summary of Results* (UN DESA/POP/2024/TR/NO. 9).
- Canning, D., Raja, S. and Yazbeck, A. S. (eds.) (2015). *Africa's Demographic Transition: Dividend or Disaster?* World Bank.

## Licence

Code: MIT. Data: World Bank WDI (CC BY 4.0) and UN WPP 2024 (CC BY 3.0 IGO). See `LICENSE`.
