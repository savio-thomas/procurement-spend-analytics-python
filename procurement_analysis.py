import argparse
import sqlite3
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB = BASE_DIR / "spend.db"


def load_tables(db_path: str = "spend.db") -> dict[str, pd.DataFrame]:
    with sqlite3.connect(db_path) as conn:
        tables = [
            "business_units",
            "categories",
            "suppliers",
            "items",
            "contracts",
            "po_lines",
        ]
        return {t: pd.read_sql_query(f"SELECT * FROM {t}", conn) for t in tables}


def enrich_po_lines(dfs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    po = dfs["po_lines"].copy()
    po["spend"] = po["quantity"] * po["unit_price"]
    po["month"] = po["po_date"].str.slice(0, 7)

    ct = dfs["contracts"][["contract_id", "category_id", "supplier_id", "valid_from", "valid_to"]]
    merged = po.merge(ct, on=["category_id", "supplier_id"], how="left")
    in_window = (merged["po_date"] >= merged["valid_from"]) & (merged["po_date"] <= merged["valid_to"])
    merged["on_contract"] = merged["contract_id"].notna() & in_window

    contract_flag = merged.groupby("po_line_id", as_index=False)["on_contract"].any()
    po = po.merge(contract_flag, on="po_line_id", how="left")
    po["channel"] = po["on_contract"].map({True: "on_contract", False: "off_contract"})
    return po


def run_01_data_quality(dfs: dict[str, pd.DataFrame]) -> None:
    print("\n=== 01_data_quality_checks ===")
    counts = pd.DataFrame([{"table_name": k, "rows": len(v)} for k, v in dfs.items()])
    print(counts.to_string(index=False))

    po = dfs["po_lines"]
    unknown_sup = (~po["supplier_id"].isin(dfs["suppliers"]["supplier_id"])).sum()
    print(f"\nlines_with_unknown_supplier: {unknown_sup}")

    bad_qty = (po["quantity"] <= 0).sum()
    bad_price = (po["unit_price"] <= 0).sum()
    print(f"bad_quantity: {bad_qty} | bad_price: {bad_price}")

    item_cat = po.merge(dfs["items"][["item_id", "category_id"]], on="item_id", suffixes=("_po", "_item"))
    mismatches = (item_cat["category_id_po"] != item_cat["category_id_item"]).sum()
    print(f"category_mismatches: {mismatches}")
    print(f"first_po: {po['po_date'].min()} | last_po: {po['po_date'].max()}")


def run_02_spend_overview(po: pd.DataFrame, dfs: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    print("\n=== 02_spend_overview ===")
    total_spend = po["spend"].sum()
    print(
        f"total_spend_eur_m: {round(total_spend / 1e6, 2)} | "
        f"po_lines: {len(po)} | "
        f"active_suppliers: {po['supplier_id'].nunique()} | "
        f"purchase_orders: {po['po_id'].nunique()}"
    )

    by_cat = (
        po.merge(dfs["categories"], on="category_id")
        .groupby("category_name", as_index=False)["spend"]
        .sum()
    )
    by_cat["spend_eur_m"] = (by_cat["spend"] / 1e6).round(2)
    by_cat["pct_of_total"] = (by_cat["spend"] * 100.0 / total_spend).round(1)
    by_cat = by_cat.sort_values("spend_eur_m", ascending=False)[["category_name", "spend_eur_m", "pct_of_total"]]
    print("\nSpend by Category:\n", by_cat.to_string(index=False))

    by_bu = (
        po.merge(dfs["business_units"], on="bu_id")
        .groupby("bu_name", as_index=False)
        .agg(spend=("spend", "sum"), suppliers_used=("supplier_id", "nunique"))
    )
    by_bu["spend_eur_m"] = (by_bu["spend"] / 1e6).round(2)
    by_bu = by_bu.sort_values("spend_eur_m", ascending=False)[["bu_name", "spend_eur_m", "suppliers_used"]]
    print("\nSpend by Business Unit:\n", by_bu.to_string(index=False))

    monthly = po.groupby("month", as_index=False)["spend"].sum().sort_values("month")
    monthly["spend_eur_k"] = (monthly["spend"] / 1e3).round(0)
    print("\nMonthly Trend (first 6 rows):\n", monthly[["month", "spend_eur_k"]].head(6).to_string(index=False))
    return {"by_cat": by_cat, "by_bu": by_bu, "monthly": monthly}


def run_03_supplier_concentration(po: pd.DataFrame, dfs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    print("\n=== 03_supplier_concentration ===")
    sup = (
        po.merge(dfs["suppliers"], on="supplier_id")
        .groupby(["supplier_id", "supplier_name"], as_index=False)["spend"]
        .sum()
        .sort_values("spend", ascending=False)
    )
    total_spend = sup["spend"].sum()
    sup["spend_eur_m"] = (sup["spend"] / 1e6).round(2)
    sup["pct_of_total"] = (sup["spend"] * 100.0 / total_spend).round(1)
    sup["cum_share"] = sup["spend"].cumsum() / total_spend
    sup["cumulative_pct"] = (sup["cum_share"] * 100.0).round(1)

    print("\nTop 15 Suppliers:\n", sup[["supplier_name", "spend_eur_m", "pct_of_total", "cumulative_pct"]].head(15).to_string(index=False))

    suppliers_80 = (sup["cum_share"] <= 0.80).sum()
    total_sup = len(sup)
    print(
        f"\nsuppliers_for_80_pct: {suppliers_80} | "
        f"total_active_suppliers: {total_sup} | "
        f"pct_of_supplier_base: {round(suppliers_80 * 100.0 / total_sup, 1)}"
    )

    sup["abc_class"] = sup["cum_share"].apply(
        lambda x: "A (top 80% of spend)" if x <= 0.80 else ("B (next 15%)" if x <= 0.95 else "C (tail 5%)")
    )
    abc = sup.groupby("abc_class", as_index=False).agg(suppliers=("supplier_id", "count"), spend=("spend", "sum"))
    abc["spend_eur_m"] = (abc["spend"] / 1e6).round(2)
    print("\nABC Classification:\n", abc[["abc_class", "suppliers", "spend_eur_m"]].sort_values("abc_class").to_string(index=False))
    return sup


def run_04_price_variance(po: pd.DataFrame, dfs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    print("\n=== 04_price_variance ===")
    spread = (
        po.merge(dfs["items"][["item_id", "item_name"]], on="item_id")
        .merge(dfs["categories"], on="category_id")
        .groupby(["item_id", "item_name", "category_name"], as_index=False)
        .agg(
            times_bought=("unit_price", "count"),
            best_price=("unit_price", "min"),
            worst_price=("unit_price", "max"),
        )
    )
    spread = spread[spread["times_bought"] >= 20].copy()
    spread["spread_pct"] = ((spread["worst_price"] / spread["best_price"] - 1) * 100).round(1)
    spread["best_price"] = spread["best_price"].round(2)
    spread["worst_price"] = spread["worst_price"].round(2)
    spread = spread.sort_values("spread_pct", ascending=False)
    print("\nTop 15 Price Spreads:\n", spread[["item_name", "category_name", "times_bought", "best_price", "worst_price", "spread_pct"]].head(15).to_string(index=False))

    best = po.groupby("item_id", as_index=False)["unit_price"].min().rename(columns={"unit_price": "best_price"})
    reprice = po.merge(best, on="item_id")
    actual = reprice["spend"].sum()
    best_spend = (reprice["quantity"] * reprice["best_price"]).sum()
    savings = actual - best_spend
    print(
        f"\nactual_spend_eur_m: {round(actual / 1e6, 2)} | "
        f"best_price_spend_eur_m: {round(best_spend / 1e6, 2)} | "
        f"savings_potential_eur_m: {round(savings / 1e6, 2)} | "
        f"savings_pct: {round(savings * 100.0 / actual, 1)}"
    )
    return spread


def run_05_maverick_spend(po: pd.DataFrame, dfs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    print("\n=== 05_maverick_spend ===")
    po_bu = po.merge(dfs["business_units"], on="bu_id")
    po_bu["maverick_spend"] = po_bu["spend"].where(~po_bu["on_contract"], 0.0)
    bu_mav = po_bu.groupby("bu_name", as_index=False).agg(
        spend=("spend", "sum"),
        maverick=("maverick_spend", "sum"),
    )
    bu_mav["spend_eur_m"] = (bu_mav["spend"] / 1e6).round(2)
    bu_mav["maverick_eur_m"] = (bu_mav["maverick"] / 1e6).round(2)
    bu_mav["maverick_pct"] = (bu_mav["maverick"] * 100.0 / bu_mav["spend"]).round(1)
    bu_mav = bu_mav.sort_values("maverick_pct", ascending=False)[["bu_name", "spend_eur_m", "maverick_eur_m", "maverick_pct"]]
    print("\nMaverick Spend by BU:\n", bu_mav.to_string(index=False))

    on_avg = po[po["on_contract"]].groupby("item_id")["unit_price"].mean().rename("on_avg")
    off_df = po[~po["on_contract"]].groupby("item_id").agg(
        off_avg=("unit_price", "mean"),
        off_qty=("quantity", "sum"),
    )
    per_item = pd.concat([on_avg, off_df], axis=1).dropna()
    avg_premium = ((per_item["off_avg"] / per_item["on_avg"] - 1) * 100).mean()
    leakage_k = (per_item["off_qty"] * (per_item["off_avg"] - per_item["on_avg"])).sum() / 1e3
    print(f"\navg_off_contract_premium_pct: {round(avg_premium, 1)} | est_annualizable_leakage_eur_k: {round(leakage_k, 0)}")
    return bu_mav


def run_06_tail_spend(po: pd.DataFrame, dfs: dict[str, pd.DataFrame]) -> None:
    print("\n=== 06_tail_spend ===")
    sup_cat = po.groupby(["category_id", "supplier_id"], as_index=False)["spend"].sum()
    sup_cat["is_tail"] = sup_cat["spend"] < 100_000
    sup_cat["tail_spend"] = sup_cat["spend"].where(sup_cat["is_tail"], 0.0)

    cat_tail = (
        sup_cat.merge(dfs["categories"], on="category_id")
        .groupby("category_name", as_index=False)
        .agg(
            suppliers_total=("supplier_id", "count"),
            tail_suppliers=("is_tail", "sum"),
            tail_spend=("tail_spend", "sum"),
        )
    )
    cat_tail["tail_spend_eur_k"] = (cat_tail["tail_spend"] / 1e3).round(0)
    print("\nTail Spend by Category:\n", cat_tail.sort_values("tail_suppliers", ascending=False)[["category_name", "suppliers_total", "tail_suppliers", "tail_spend_eur_k"]].to_string(index=False))

    shortlist = cat_tail[cat_tail["tail_suppliers"] >= 5].copy()
    shortlist["est_savings_eur_k"] = (shortlist["tail_spend"] * 0.05 / 1e3).round(0)
    shortlist = shortlist.rename(columns={"tail_suppliers": "suppliers_to_exit", "tail_spend_eur_k": "spend_to_move_eur_k"})
    print("\nConsolidation Shortlist:\n", shortlist.sort_values("spend_to_move_eur_k", ascending=False)[["category_name", "suppliers_to_exit", "spend_to_move_eur_k", "est_savings_eur_k"]].to_string(index=False))


def parse_args():
    parser = argparse.ArgumentParser(description="Procurement spend analysis in pandas.")
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help="Path to SQLite spend database (default: spend.db in the same folder).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if not args.db.exists():
        raise FileNotFoundError(f"Database not found at: {args.db}")

    tables = load_tables(str(args.db))
    po_enriched = enrich_po_lines(tables)
    run_01_data_quality(tables)
    run_02_spend_overview(po_enriched, tables)
    run_03_supplier_concentration(po_enriched, tables)
    run_04_price_variance(po_enriched, tables)
    run_05_maverick_spend(po_enriched, tables)
    run_06_tail_spend(po_enriched, tables)
