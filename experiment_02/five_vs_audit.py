from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "outputs"
FIGURE_DIR = OUTPUT_DIR / "figures"
REPORT_PATH = ROOT / "Experiment_2_Five_Vs_Audit_Report.pdf"
VALID_REGIONS = {"North", "South", "East", "West"}


def simulate_events(row_count: int = 15_000) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    products = [
        ("Notebook", "Stationery", 4.50),
        ("Pen Set", "Stationery", 8.25),
        ("Desk Lamp", "Electronics", 32.00),
        ("USB Hub", "Electronics", 21.50),
        ("Water Bottle", "Lifestyle", 16.75),
        ("Travel Mug", "Lifestyle", 19.25),
    ]
    product_indices = rng.integers(0, len(products), size=row_count)
    start = pd.Timestamp("2025-03-01 00:00:00")
    rows = []
    for index, product_index in enumerate(product_indices):
        product, category, base_price = products[product_index]
        source = str(rng.choice(["web", "mobile", "store"], p=[0.45, 0.35, 0.20]))
        details = {
            "web": {"browser": str(rng.choice(["Chrome", "Safari", "Firefox"]))},
            "mobile": {"device": str(rng.choice(["iOS", "Android"]))},
            "store": {"store_id": f"S-{int(rng.integers(1, 21)):02d}"},
        }[source]
        rows.append(
            {
                "event_id": f"EVT-{index + 1:07d}",
                "event_time": start + pd.Timedelta(seconds=int(rng.integers(0, 86_400))),
                "source": source,
                "event_type": str(rng.choice(["purchase", "add_to_cart", "refund"], p=[0.84, 0.12, 0.04])),
                "customer_id": f"C-{int(rng.integers(1, 5001)):05d}",
                "product": product,
                "category": category,
                "quantity": int(rng.integers(1, 6)),
                "unit_price": round(base_price * float(rng.uniform(0.9, 1.1)), 2),
                "region": str(rng.choice(sorted(VALID_REGIONS))),
                "source_details": details,
            }
        )

    events = pd.DataFrame(rows)
    quantity_faults = rng.choice(row_count, size=150, replace=False)
    price_faults = rng.choice(row_count, size=90, replace=False)
    region_faults = rng.choice(row_count, size=105, replace=False)
    duplicate_rows = rng.choice(np.arange(row_count // 2, row_count), size=60, replace=False)
    events.loc[quantity_faults, "quantity"] = 0
    events.loc[price_faults, "unit_price"] = -1.0
    events.loc[region_faults, "region"] = "Unknown"
    events.loc[duplicate_rows, "event_id"] = events.loc[np.arange(60), "event_id"].to_numpy()
    return events


def save_input_files(events: pd.DataFrame) -> tuple[Path, Path]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = DATA_DIR / "events.csv"
    jsonl_path = DATA_DIR / "events.jsonl"
    csv_data = events.copy()
    csv_data["event_time"] = csv_data["event_time"].dt.strftime("%Y-%m-%dT%H:%M:%S")
    csv_data["source_details"] = csv_data["source_details"].map(json.dumps)
    csv_data.to_csv(csv_path, index=False)

    documents = []
    for row in events.to_dict(orient="records"):
        documents.append(
            {
                "event_id": row["event_id"],
                "event_time": row["event_time"].isoformat(),
                "source": row["source"],
                "event_type": row["event_type"],
                "customer_id": row["customer_id"],
                "location": {"region": row["region"]},
                "item": {
                    "product": row["product"],
                    "category": row["category"],
                    "quantity": int(row["quantity"]),
                    "unit_price": float(row["unit_price"]),
                },
                "source_details": row["source_details"],
            }
        )
    jsonl_path.write_text("\n".join(json.dumps(doc) for doc in documents) + "\n")
    return csv_path, jsonl_path


def add_text_page(pdf: PdfPages, title: str, paragraphs: list[str]) -> None:
    figure = plt.figure(figsize=(8.27, 11.69), facecolor="white")
    figure.text(0.09, 0.93, title, fontsize=19, weight="bold", color="#174a7e")
    y = 0.87
    for paragraph in paragraphs:
        figure.text(
            0.09, y, paragraph, fontsize=10.5, color="#202830", va="top",
            linespacing=1.5, wrap=True,
        )
        y -= 0.095 if len(paragraph) < 140 else 0.14
    figure.text(0.09, 0.045, "Experiment 2 | Synthetic event stream audit", fontsize=8, color="#65727e")
    pdf.savefig(figure, bbox_inches="tight")
    plt.close(figure)


def add_chart_page(pdf: PdfPages, figure: plt.Figure, title: str) -> None:
    figure.suptitle(title, fontsize=17, weight="bold", color="#174a7e", y=0.98)
    figure.tight_layout(rect=(0.04, 0.04, 0.96, 0.93))
    pdf.savefig(figure, bbox_inches="tight")
    plt.close(figure)


def add_code_pages(pdf: PdfPages) -> None:
    lines = Path(__file__).read_text().splitlines()
    for page_index, start in enumerate(range(0, len(lines), 48), start=1):
        figure = plt.figure(figsize=(8.27, 11.69), facecolor="white")
        figure.text(0.07, 0.96, f"Complete source code ({page_index})", fontsize=14, weight="bold", color="#174a7e")
        chunk = lines[start : start + 48]
        code = "\n".join(f"{line_number + start:03d}  {line}" for line_number, line in enumerate(chunk))
        figure.text(0.06, 0.92, code, family="monospace", fontsize=7.1, va="top", linespacing=1.25)
        pdf.savefig(figure, bbox_inches="tight")
        plt.close(figure)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    events = simulate_events()
    csv_path, jsonl_path = save_input_files(events)

    duplicate_mask = events["event_id"].duplicated(keep="first")
    quantity_bad = events["quantity"] <= 0
    price_bad = events["unit_price"] <= 0
    region_bad = ~events["region"].isin(VALID_REGIONS)
    quality_counts = pd.Series(
        {
            "Invalid quantity": int(quantity_bad.sum()),
            "Invalid price": int(price_bad.sum()),
            "Invalid region": int(region_bad.sum()),
            "Duplicate event ID": int(duplicate_mask.sum()),
        }
    )
    valid_mask = ~(quantity_bad | price_bad | region_bad | duplicate_mask)
    valid_events = events.loc[valid_mask].copy()
    valid_events["event_value"] = np.where(
        valid_events["event_type"].eq("purchase"),
        valid_events["quantity"] * valid_events["unit_price"],
        0.0,
    )

    velocity = events.set_index("event_time").resample("30min").size()
    source_counts = events["source"].value_counts().sort_values()
    event_type_counts = events["event_type"].value_counts().sort_values()
    category_value = (
        valid_events.assign(
            event_value=np.where(
                valid_events["event_type"].eq("purchase"),
                valid_events["quantity"] * valid_events["unit_price"],
                0.0,
            )
        )
        .groupby("category")["event_value"]
        .sum()
        .sort_values()
    )
    total_bytes = csv_path.stat().st_size + jsonl_path.stat().st_size
    quality_pct = len(valid_events) / len(events) * 100
    revenue = float(valid_events["event_value"].sum())

    output = (
        "FIVE Vs AUDIT - SYNTHETIC EVENT STREAM\n"
        f"Volume: {len(events):,} events | CSV + JSONL bytes: {total_bytes:,}\n"
        f"Velocity: peak 30-minute window = {int(velocity.max()):,} events\n"
        f"Variety: {events['source'].nunique()} sources | {events['event_type'].nunique()} event types\n"
        f"Veracity: {len(valid_events):,}/{len(events):,} records pass all checks ({quality_pct:.2f}%)\n"
        f"Value: valid purchase-event value = ${revenue:,.2f}\n\n"
        f"Quality issue counts (checks may overlap):\n{quality_counts.to_string()}\n\n"
        f"Source counts:\n{events['source'].value_counts().to_string()}\n\n"
        f"Event type counts:\n{events['event_type'].value_counts().to_string()}\n\n"
        f"Valid purchase value by category:\n{category_value.to_string(float_format=lambda value: f'${value:,.2f}')}\n\n"
        "First five events:\n" + events.drop(columns="source_details").head().to_string(index=False)
    )
    (OUTPUT_DIR / "analysis_output.txt").write_text(output + "\n")
    events.drop(columns="source_details").head(20).to_csv(OUTPUT_DIR / "preview.csv", index=False)
    quality_counts.to_csv(OUTPUT_DIR / "quality_issues.csv", header=["count"])

    figures = []
    fig, ax = plt.subplots(figsize=(10, 4.8))
    velocity.plot(ax=ax, color="#2878a5", linewidth=1.7)
    ax.set_title("Event arrival rate across the simulated day")
    ax.set_xlabel("Event time (30-minute bins)")
    ax.set_ylabel("Events per 30 minutes")
    ax.grid(axis="y", alpha=0.25)
    figures.append((fig, "Velocity"))

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.8))
    source_counts.plot.barh(ax=axes[0], color="#4c956c")
    axes[0].set_title("Events by source")
    axes[0].set_xlabel("Events")
    event_type_counts.plot.barh(ax=axes[1], color="#e17c35")
    axes[1].set_title("Events by type")
    axes[1].set_xlabel("Events")
    figures.append((fig, "Variety"))

    fig, ax = plt.subplots(figsize=(8, 4.8))
    quality_counts.sort_values().plot.barh(ax=ax, color="#bd4b4b")
    ax.set_title("Injected data quality issues")
    ax.set_xlabel("Affected records per check (checks can overlap)")
    figures.append((fig, "Veracity"))

    fig, ax = plt.subplots(figsize=(8, 4.8))
    category_value.plot.barh(ax=ax, color="#d39b28")
    ax.set_title("Valid purchase value by product category")
    ax.set_xlabel("Value ($)")
    figures.append((fig, "Value"))

    for index, (figure, name) in enumerate(figures, start=1):
        figure.savefig(FIGURE_DIR / f"figure_{index}_{name.lower()}.png", dpi=160, bbox_inches="tight")

    with PdfPages(REPORT_PATH) as pdf:
        add_text_page(
            pdf,
            "Simulating and Auditing the Five Vs",
            [
                "Experiment 2 | Volume, Velocity, Variety, Veracity, and Value",
                "Objective: model a day of retail events from multiple source systems and demonstrate a practical audit for the Five Vs of Big Data.",
                "Dataset: 15,000 deterministic synthetic events over 24 hours, with web, mobile, and store sources; purchase, add-to-cart, and refund event types; and source-specific metadata.",
                "Method: generate flat CSV and nested JSON Lines inputs, measure volume and event rates, inspect source/type diversity, validate event fields and IDs, then calculate purchase value from valid records only.",
                "Reproducibility: run `python3 experiment_02/five_vs_audit.py` from the repository root. The program regenerates inputs, output tables, charts, and this report.",
            ],
        )
        add_text_page(
            pdf,
            "Five Vs: Findings",
            [
                f"Volume: {len(events):,} events were generated. The CSV and JSONL input files together occupy {total_bytes:,} bytes on disk; byte size is a small local proxy, not a distributed-storage benchmark.",
                f"Velocity: the busiest 30-minute interval contains {int(velocity.max()):,} events. This is a simulated arrival pattern, not a production throughput test.",
                f"Variety: {events['source'].nunique()} channels ({', '.join(sorted(events['source'].unique()))}) and {events['event_type'].nunique()} event types are represented, with channel-specific metadata and both tabular and nested formats.",
                f"Veracity: {len(valid_events):,} records ({quality_pct:.2f}%) pass all four validation checks. Fault checks overlap, so their counts must not be summed to infer unique bad records.",
                f"Value: valid purchase events represent ${revenue:,.2f}. Invalid and duplicate events are excluded before the business metric is calculated.",
                "Conclusion: the Five Vs describe different operational concerns. This compact simulation demonstrates measurable indicators and explicit assumptions; it does not claim to reproduce production-scale infrastructure.",
            ],
        )
        add_text_page(
            pdf,
            "Audit Rules and Output",
            [
                "Quantity check: quantity must be greater than zero.",
                "Price check: unit price must be greater than zero.",
                "Region check: region must be one of North, South, East, or West.",
                "Uniqueness check: only the first occurrence of an event ID is retained for metrics.",
                f"All checks combined: {len(events) - len(valid_events):,} records are excluded from valid metrics; {len(valid_events):,} remain.",
                "Full console-style output is in outputs/analysis_output.txt; samples and issue counts are in outputs/preview.csv and outputs/quality_issues.csv.",
            ],
        )
        for figure, title in figures:
            add_chart_page(pdf, figure, title)
        add_code_pages(pdf)

    print(output)
    print(f"\nPDF report: {REPORT_PATH}")


if __name__ == "__main__":
    main()