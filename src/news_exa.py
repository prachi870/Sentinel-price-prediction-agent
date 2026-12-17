from datetime import datetime, timedelta, timezone
from typing import Any
import pandas as pd
from exa_py import Exa
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer


def fetch_exa_news(
    exa_api_key: str,
    assets_by_exchange: dict[str, list[dict[str, Any]]],
    lookback_days: int = 10,
    num_results: int = 8,
) -> pd.DataFrame:
    """
    Fetches recent news via Exa over the last `lookback_days` and scores sentiment.
    """
    exa = Exa(api_key=exa_api_key)
    analyzer = SentimentIntensityAnalyzer()
    start_published_utc = (
        datetime.now(timezone.utc) - timedelta(days=lookback_days)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    records: list[dict[str, Any]] = []

    for exchange, assets in assets_by_exchange.items():
        for asset in assets:
            ticker = asset["ticker"]
            name = asset.get("name", ticker)
            query = f"{name} ({ticker}) stock market news earnings outlook"

            response = exa.search_and_contents(
                query=query,
                type="auto",
                start_published_date=start_published_utc,
                num_results=num_results,
                text={"max_characters": 600},
                highlights={"num_sentences": 2},
            )

            for res in getattr(response, "results", []) or []:
                title = getattr(res, "title", "") or ""
                url = getattr(res, "url", "") or ""
                pub_raw = getattr(res, "published_date", None)
                ts_utc = pd.to_datetime(pub_raw, utc=True, errors="coerce")
                if pd.isna(ts_utc):
                    ts_utc = pd.Timestamp.now(tz="UTC")

                highlights = getattr(res, "highlights", None) or []
                snippet = getattr(res, "text", None) or ""
                combined_text = " ".join([title, *highlights, snippet]).strip()
                if not combined_text:
                    continue

                sent_score = float(analyzer.polarity_scores(combined_text)["compound"])
                records.append(
                    {
                        "exchange": exchange,
                        "ticker": ticker,
                        "asset_name": name,
                        "title": title,
                        "url": url,
                        "timestamp_utc": ts_utc,
                        "news_sentiment": sent_score,
                    }
                )

    df = pd.DataFrame(records)
    if not df.empty:
        df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
        df = df.drop_duplicates(subset=["ticker", "url", "title"])
        df = df.sort_values("timestamp_utc").reset_index(drop=True)

    return df