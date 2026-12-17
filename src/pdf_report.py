from pathlib import Path
from typing import Any
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _make_exchange_chart(df_ex: pd.DataFrame, exchange: str, out_png: Path) -> Path:
    df_sorted = df_ex.sort_values(
        by=["social_mentions", "sentiment_score"], ascending=[True, True]
    ).reset_index(drop=True)

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2), dpi=200)
    fig.suptitle(f"{exchange} Exchange — Mentions & Sentiment Ranking", fontsize=12, fontweight="bold")

    # Left: Social Mentions (sorted ascending so highest sits at top)
    axes[0].barh(df_sorted["ticker"], df_sorted["social_mentions"], color="#2563EB")
    axes[0].set_title("Social Mentions (Last 10d)")
    axes[0].set_xlabel("Mentions")

    # Right: Sentiment Score colored by Direction
    bar_colors = [
        "#16A34A" if s > 0.05 else ("#DC2626" if s < -0.05 else "#64748B")
        for s in df_sorted["sentiment_score"]
    ]
    axes[1].barh(df_sorted["ticker"], df_sorted["sentiment_score"], color=bar_colors)
    axes[1].axvline(0, color="#334155", linewidth=0.8)
    axes[1].set_xlim(-1.05, 1.05)
    axes[1].set_title("Weighted Sentiment Score")
    axes[1].set_xlabel("Sentiment (-1 to +1)")

    plt.tight_layout()
    plt.savefig(out_png, dpi=200)
    plt.close(fig)
    return out_png


def generate_pdf_report(
    predictions_df: pd.DataFrame,
    oos_metrics: dict[str, Any],
    used_actors: list[str],
    output_pdf_path: str = "outputs/sentiment_report.pdf",
) -> str:
    pdf_path = Path(output_pdf_path)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = pdf_path.parent / "_charts"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    styles = getSampleStyleSheet()
    story: list[Any] = [
        Paragraph("HengSeng & KRX Sentiment Price Prediction Report (n+1)", styles["Title"]),
        Spacer(1, 8),
        Paragraph(
            f"<b>Apify Actors Used:</b> {', '.join(used_actors) if used_actors else 'None / Configured in YAML'}",
            styles["Normal"],
        ),
        Paragraph(
            f"<b>Out-of-Sample Walk-Forward:</b> Baseline MAE={oos_metrics.get('baseline_mae', 'N/A')} | "
            f"Sentiment MAE={oos_metrics.get('sentiment_mae', 'N/A')} | "
            f"Sentiment Dir. Acc={oos_metrics.get('sentiment_dir_acc', 'N/A')}",
            styles["Normal"],
        ),
        Spacer(1, 14),
    ]

    for exchange in ["HK", "KR"]:
        df_ex = predictions_df[predictions_df["exchange"] == exchange].copy()
        if df_ex.empty:
            continue

        df_ex = df_ex.sort_values(
            by=["social_mentions", "sentiment_score"], ascending=[False, False]
        )

        chart_path = _make_exchange_chart(df_ex, exchange, tmp_dir / f"{exchange}_rank.png")
        story.append(Paragraph(f"{exchange} — Sorted by Mentions & Sentiment", styles["Heading2"]))
        story.append(Spacer(1, 6))
        story.append(RLImage(str(chart_path), width=480, height=192))
        story.append(Spacer(1, 10))

        table_data = [
            [
                "Ticker",
                "Asset",
                "Curr",
                "n+1 Pred",
                "Mentions",
                "Sent",
                "Dir",
                "Supp / Res",
                "Pos",
            ]
        ]
        for _, r in df_ex.iterrows():
            # Format prices based on magnitude
            curr_price = float(r['current_price'])
            pred_price = float(r['predicted_n_plus_1_price'])
            supp = float(r['support_level'])
            res = float(r['resistance_level'])
            
            # Format with commas for readability
            if curr_price >= 1000:
                curr_str = f"{int(curr_price):,}"
                pred_str = f"{int(pred_price):,}"
                sr_str = f"{int(supp):,} / {int(res):,}"
            else:
                curr_str = f"{curr_price:.2f}"
                pred_str = f"{pred_price:.2f}"
                sr_str = f"{supp:.2f} / {res:.2f}"
            
            table_data.append(
                [
                    str(r["ticker"]),
                    str(r.get("asset_name", ""))[:14],
                    curr_str,
                    pred_str,
                    str(int(r["social_mentions"])),
                    f"{float(r['sentiment_score']):+.2f}",
                    str(r["direction"]),
                    sr_str,
                    str(r["position"])[:18],  # Truncate long positions
                ]
            )

        tbl = Table(table_data, repeatRows=1, colWidths=[50, 70, 55, 55, 40, 35, 50, 70, 80])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (2, 0), (3, -1), "RIGHT"),  # Right-align price columns
                ]
            )
        )
        story.append(tbl)
        story.append(Spacer(1, 16))

    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4)
    doc.build(story)
    return str(pdf_path)