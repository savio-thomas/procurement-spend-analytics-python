import argparse
from pathlib import Path
import matplotlib.pyplot as plt
from procurement_analysis import (
    enrich_po_lines,
    load_tables,
    run_02_spend_overview,
    run_03_supplier_concentration,
    run_04_price_variance,
    run_05_maverick_spend,
)

BASE_DIR = Path(__file__).resolve().parent


def create_charts(db_path: str = "spend.db", output_dir: str = "charts") -> None:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    dfs = load_tables(db_path)
    po = enrich_po_lines(dfs)

    overview = run_02_spend_overview(po, dfs)
    sup_df = run_03_supplier_concentration(po, dfs)
    spread_df = run_04_price_variance(po, dfs)
    mav_df = run_05_maverick_spend(po, dfs)

    # 1. spend-by-category.png
    cat_plot = overview["by_cat"].sort_values("spend_eur_m", ascending=True)
    fig, ax = plt.subplots(figsize=(9, 5))
    bars = ax.barh(cat_plot["category_name"], cat_plot["spend_eur_m"], color="#2563eb")
    ax.set_title("Indirect Spend by Category (EUR M)")
    ax.set_xlabel("Spend (EUR Millions)")
    for bar, pct in zip(bars, cat_plot["pct_of_total"]):
        ax.text(bar.get_width() + 0.3, bar.get_y() + bar.get_height() / 2, f"{pct:.1f}%", va="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "spend-by-category.png", dpi=150)
    plt.close(fig)

    # 2. pareto-suppliers.png
    top15 = sup_df.head(15).copy()
    fig, ax1 = plt.subplots(figsize=(10, 5.5))
    ax1.bar(top15["supplier_name"], top15["spend_eur_m"], color="#1e40af", alpha=0.85, label="Spend (EUR M)")
    ax1.set_ylabel("Spend (EUR Millions)")
    ax1.tick_params(axis="x", rotation=45)
    plt.setp(ax1.get_xticklabels(), ha="right")

    ax2 = ax1.twinx()
    ax2.plot(top15["supplier_name"], top15["cumulative_pct"], color="#dc2626", marker="o", label="Cumulative %")
    ax2.axhline(80, color="#dc2626", linestyle="--", linewidth=1, alpha=0.6)
    ax2.set_ylabel("Cumulative % of Total Spend")
    ax2.set_ylim(0, 105)

    ax1.set_title("Top 15 Suppliers — Pareto Concentration (80% Line)")
    fig.tight_layout()
    fig.savefig(out / "pareto-suppliers.png", dpi=150)
    plt.close(fig)

    # 3. price-variance-reframe.png
    top_var = spread_df.head(15).sort_values("spread_pct", ascending=True)
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.barh(top_var["item_name"], top_var["spread_pct"], color="#d97706")
    ax.set_title("Top 15 Items by Unit Price Spread (%)")
    ax.set_xlabel("Max vs Min Price Spread (%)")
    fig.tight_layout()
    fig.savefig(out / "price-variance-reframe.png", dpi=150)
    plt.close(fig)

    # 4. maverick-by-bu.png
    mav_plot = mav_df.sort_values("maverick_pct", ascending=True)
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    bars = ax.barh(mav_plot["bu_name"], mav_plot["maverick_pct"], color="#b91c1c")
    ax.axvline(5, color="#16a34a", linestyle="--", linewidth=1.2, label="Target (<5%)")
    ax.set_title("Maverick Spend Rate by Business Unit (%)")
    ax.set_xlabel("Maverick Spend (% of BU Spend)")
    for bar, eur_m in zip(bars, mav_plot["maverick_eur_m"]):
        ax.text(bar.get_width() + 0.4, bar.get_y() + bar.get_height() / 2, f"€{eur_m:.2f}M", va="center", fontsize=8.5)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out / "maverick-by-bu.png", dpi=150)
    plt.close(fig)


def parse_args():
    parser = argparse.ArgumentParser(description="Generate matplotlib charts for spend analysis.")
    parser.add_argument("--db", type=Path, default=BASE_DIR / "spend.db")
    parser.add_argument("--output-dir", type=Path, default=BASE_DIR / "charts")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    create_charts(db_path=str(args.db), output_dir=str(args.output_dir))
    print(f"Charts saved to: {args.output_dir}")
