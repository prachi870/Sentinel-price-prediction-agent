from datetime import datetime, timedelta, timezone
from typing import Any
import pandas as pd
from apify_client import ApifyClient


def _to_utc(value: Any) -> datetime | None:
    if value is None:
        return None
    ts = pd.to_datetime(value, utc=True, errors="coerce")
    if pd.isna(ts):
        return None
    return ts.to_pydatetime()


def _extract_engagement(item: dict[str, Any]) -> tuple[int, int, int, int]:
    likes = int(
        item.get("likes")
        or item.get("likeCount")
        or item.get("upvotes")
        or 0
    )
    reposts = int(
        item.get("reposts")
        or item.get("repostCount")
        or item.get("retweets")
        or item.get("shares")
        or 0
    )
    views = int(
        item.get("views")
        or item.get("viewCount")
        or item.get("impressions")
        or 0
    )
    author = item.get("author") if isinstance(item.get("author"), dict) else {}
    followers = int(
        item.get("authorFollowers")
        or item.get("followersCount")
        or author.get("followers")
        or author.get("followersCount")
        or 1
    )
    return max(likes, 0), max(reposts, 0), max(views, 0), max(followers, 1)


def scrape_social_for_exchange(
    apify_token: str,
    exchange: str,
    tickers_cfg: list[dict[str, Any]],
    actors_cfg: list[dict[str, Any]],
    lookback_days: int = 10,
) -> tuple[pd.DataFrame, list[str]]:
    """
    Runs >=2 Apify actors per exchange over the last `lookback_days` in UTC.
    Returns (normalized_df, list_of_used_actor_ids).
    """
    client = ApifyClient(apify_token)
    cutoff_utc = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    rows: list[dict[str, Any]] = []
    used_actors: list[str] = []

    for actor_entry in actors_cfg:
        actor_id = actor_entry["actor_id"]
        source_name = actor_entry.get("source_name", actor_id)
        
        try:
            used_actors.append(actor_id)

            for asset in tickers_cfg:
                ticker = asset["ticker"]
                queries = [
                    ticker,
                    asset.get("cashtag", ""),
                    asset.get("name", ""),
                    *asset.get("keywords", []),
                ]
                search_query = " ".join(q for q in queries if q).strip()

                run_input = {
                    "query": search_query,
                    "searchTerms": [ticker, asset.get("name", "")],
                    "maxItems": int(actor_entry.get("max_items", 50)),
                }

                run = client.actor(actor_id).call(run_input=run_input)
                dataset_id = run.get("defaultDatasetId")
                if not dataset_id:
                    continue

                for item in client.dataset(dataset_id).iterate_items():
                    ts_utc = _to_utc(
                        item.get("timestamp_utc")
                        or item.get("createdAt")
                        or item.get("date")
                        or item.get("publishedAt")
                    )
                    if ts_utc is None or ts_utc < cutoff_utc:
                        continue

                    text = str(
                        item.get("text")
                        or item.get("body")
                        or item.get("content")
                        or item.get("title")
                        or ""
                    ).strip()
                    if not text:
                        continue

                    likes, reposts, views, followers = _extract_engagement(item)
                    rows.append(
                        {
                            "exchange": exchange,
                            "ticker": ticker,
                            "source": source_name,
                            "actor_id": actor_id,
                            "timestamp_utc": ts_utc,
                            "text": text,
                            "likes": likes,
                            "reposts": reposts,
                            "views": views,
                            "author_followers": followers,
                        }
                    )
        except Exception as e:
            print(f"    Warning: Actor {actor_id} failed ({type(e).__name__}: {str(e)[:100]}). Skipping...")
            continue

    df = pd.DataFrame(rows)
    if not df.empty:
        df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
        df = df.drop_duplicates(subset=["exchange", "ticker", "source", "timestamp_utc", "text"])
        df = df.sort_values("timestamp_utc").reset_index(drop=True)

    return df, sorted(set(used_actors))