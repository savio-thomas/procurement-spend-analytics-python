# Indirect Procurement Spend Analytics (Python)

A Python (`pandas` + `matplotlib`) replication of an indirect procurement spend analysis project originally built in SQL. Designed to be portable across Windows, macOS, Linux, and Google Colab with CLI flags and zero hard-coded paths.

## Project Structure

```text
procurement-spend-analytics-python/
├── procurement_analysis.py   # SQL-to-pandas parity script (01–06 checks)
├── generate_charts.py        # matplotlib chart generator
├── spend.db                  # SQLite spend database
├── requirements.txt          # Python dependencies
├── charts/                   # Generated PNG visualisations
├── .gitignore
├── LICENSE
└── README.md
```

## Key Findings

| Metric | Result |
| :--- | :--- |
| **Total Spend / PO Lines / Suppliers / POs** | €92.49M / 13,199 / 109 / 4,400 |
| **Date Range** | `2024-07-01` to `2026-06-28` |
| **Pareto Concentration (80% Spend)** | 14 suppliers (12.8% of supplier base) |
| **ABC Split (A / B / C)** | A: 14 (€72.86M) · B: 34 (€14.85M) · C: 61 (€4.79M) |
| **Best-Price Alignment Savings** | €5.68M (6.1% of spend) |
| **Maverick Spend by BU** | Operations South 23.7% (€5.79M) to Central Functions 11.8% (€3.33M) |
| **Off-Contract Premium / Leakage** | 8.4% avg premium / €1,211k est. leakage |
| **Tail Consolidation Shortlist** | MRO (€534k, 16 exit), Packaging (€184k, 5 exit), Office Supplies (€158k, 14 exit) |

## Charts

![Spend by Category](charts/spend-by-category.png)
![Top 15 Suppliers Pareto](charts/pareto-suppliers.png)
![Top 15 Items by Price Spread](charts/price-variance-reframe.png)
![Maverick Spend by Business Unit](charts/maverick-by-bu.png)

## How to Run

```bash
pip install -r requirements.txt
python3 procurement_analysis.py
python3 generate_charts.py
```

Optional CLI flags:

```bash
python3 procurement_analysis.py --db /path/to/spend.db
python3 generate_charts.py --db /path/to/spend.db --output-dir charts
```

## Credits

The database schema, dataset, and SQL analysis logic are adapted from [ShrutiSMorab/procurement-spend-analytics](https://github.com/ShrutiSMorab/procurement-spend-analytics). The Python (`pandas` + `matplotlib`) scripts and CLI packaging are my own implementation.
