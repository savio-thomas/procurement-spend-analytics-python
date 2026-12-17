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
└── README.md
