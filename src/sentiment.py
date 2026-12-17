from datetime import datetime, timezone
import pandas as pd
import numpy as np
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer


def score_social_sentiment(
    social_df: pd.DataFrame,
    decay_lambda: float = 0.05,
    credibility_weight_enabled: bool = True,
) -> pd.DataFrame:
    """
    Score social posts sentiment with credibility weighting and time decay.
    
    Args:
        social_df: DataFrame from social_apify.py with text, engagement, timestamps
        decay_lambda: Time decay factor (per hour)
        credibility_weight_enabled: Whether to apply credibility weighting
    
    Returns:
        DataFrame with added sentiment_score and credibility_weight columns
    """
    if social_df.empty:
        return social_df
    
    df = social_df.copy()
    analyzer = SentimentIntensityAnalyzer()
    
    # Score each post's text
    df["raw_sentiment"] = df["text"].apply(
        lambda txt: float(analyzer.polarity_scores(str(txt))["compound"])
    )
    
    if credibility_weight_enabled:
        # Credibility weight from engagement and followers
        df["credibility_weight"] = (
            np.log1p(df["author_followers"].clip(lower=1))
            * np.log1p(
                1
                + df["likes"].clip(lower=0)
                + 2 * df["reposts"].clip(lower=0)
                + 0.01 * df["views"].clip(lower=0)
            )
        )
    else:
        df["credibility_weight"] = 1.0
    
    # Normalize credibility weights per ticker (avoid extreme outliers)
    for ticker in df["ticker"].unique():
        mask = df["ticker"] == ticker
        weights = df.loc[mask, "credibility_weight"]
        if weights.sum() > 0:
            df.loc[mask, "credibility_weight"] = weights / weights.mean()
    
    # Apply time decay (computed later when aggregating by bar)
    df["sentiment_score"] = df["raw_sentiment"]
    
    return df


def aggregate_sentiment_to_bars(
    social_df: pd.DataFrame,
    price_df: pd.DataFrame,
    decay_lambda: float = 0.05,
) -> pd.DataFrame:
    """
    Aggregate weighted social sentiment to price bars with exponential time decay.
    
    Args:
        social_df: DataFrame with scored social posts
        price_df: DataFrame with price bars (timestamp_utc, ticker)
        decay_lambda: Time decay factor (per hour)
    
    Returns:
        DataFrame with aggregated sentiment per bar
    """
    if social_df.empty or price_df.empty:
        return price_df.copy()
    
    result_rows = []
    
    for ticker in price_df["ticker"].unique():
        ticker_prices = price_df[price_df["ticker"] == ticker].copy()
        ticker_social = social_df[social_df["ticker"] == ticker].copy()
        
        if ticker_social.empty:
            # No social data for this ticker
            ticker_prices["weighted_social_sentiment"] = 0.0
            ticker_prices["raw_social_sentiment"] = 0.0
            ticker_prices["social_mentions"] = 0
            result_rows.append(ticker_prices)
            continue
        
        for idx, row in ticker_prices.iterrows():
            bar_time = row["timestamp_utc"]
            
            # Get all posts up to this bar's timestamp
            relevant_posts = ticker_social[ticker_social["timestamp_utc"] <= bar_time].copy()
            
            if relevant_posts.empty:
                ticker_prices.loc[idx, "weighted_social_sentiment"] = 0.0
                ticker_prices.loc[idx, "raw_social_sentiment"] = 0.0
                ticker_prices.loc[idx, "social_mentions"] = 0
                continue
            
            # Compute time decay
            relevant_posts["age_hours"] = (
                bar_time - relevant_posts["timestamp_utc"]
            ).dt.total_seconds() / 3600.0
            
            relevant_posts["time_decay"] = np.exp(-decay_lambda * relevant_posts["age_hours"])
            relevant_posts["final_weight"] = (
                relevant_posts["credibility_weight"] * relevant_posts["time_decay"]
            )
            
            # Weighted sentiment
            total_weight = relevant_posts["final_weight"].sum()
            if total_weight > 0:
                weighted_sent = (
                    relevant_posts["sentiment_score"] * relevant_posts["final_weight"]
                ).sum() / total_weight
            else:
                weighted_sent = 0.0
            
            raw_sent = relevant_posts["sentiment_score"].mean()
            mentions = len(relevant_posts)
            
            ticker_prices.loc[idx, "weighted_social_sentiment"] = weighted_sent
            ticker_prices.loc[idx, "raw_social_sentiment"] = raw_sent
            ticker_prices.loc[idx, "social_mentions"] = mentions
        
        result_rows.append(ticker_prices)
    
    final_df = pd.concat(result_rows, ignore_index=True)
    return final_df


def aggregate_news_sentiment_to_bars(
    news_df: pd.DataFrame,
    price_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Aggregate news sentiment to price bars (simple average of articles up to bar time).
    
    Args:
        news_df: DataFrame with news articles and sentiment scores
        price_df: DataFrame with price bars
    
    Returns:
        DataFrame with aggregated news sentiment per bar
    """
    if news_df.empty or price_df.empty:
        price_df = price_df.copy()
        price_df["news_sentiment"] = 0.0
        price_df["news_count"] = 0
        return price_df
    
    result_rows = []
    
    for ticker in price_df["ticker"].unique():
        ticker_prices = price_df[price_df["ticker"] == ticker].copy()
        ticker_news = news_df[news_df["ticker"] == ticker].copy()
        
        if ticker_news.empty:
            ticker_prices["news_sentiment"] = 0.0
            ticker_prices["news_count"] = 0
            result_rows.append(ticker_prices)
            continue
        
        for idx, row in ticker_prices.iterrows():
            bar_time = row["timestamp_utc"]
            
            # Get all news articles published up to this bar's timestamp
            relevant_news = ticker_news[ticker_news["timestamp_utc"] <= bar_time].copy()
            
            if relevant_news.empty:
                ticker_prices.loc[idx, "news_sentiment"] = 0.0
                ticker_prices.loc[idx, "news_count"] = 0
            else:
                ticker_prices.loc[idx, "news_sentiment"] = relevant_news["news_sentiment"].mean()
                ticker_prices.loc[idx, "news_count"] = len(relevant_news)
        
        result_rows.append(ticker_prices)
    
    final_df = pd.concat(result_rows, ignore_index=True)
    return final_df


def compute_divergence(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute retail vs. news divergence score and regime labels.
    
    Args:
        df: DataFrame with weighted_social_sentiment and news_sentiment
    
    Returns:
        DataFrame with divergence_score and divergence_regime columns
    """
    if df.empty:
        return df
    
    df = df.copy()
    
    # Divergence = social - news
    df["divergence_score"] = df["weighted_social_sentiment"] - df["news_sentiment"]
    
    # Regime labels
    def label_regime(row):
        social = row.get("weighted_social_sentiment", 0.0)
        news = row.get("news_sentiment", 0.0)
        div = row.get("divergence_score", 0.0)
        
        if social > 0.05 and news > 0.05:
            return "ALIGNED_BULLISH"
        elif social < -0.05 and news < -0.05:
            return "ALIGNED_BEARISH"
        elif social > 0.1 and news < -0.05:
            return "RETAIL_OVERHYPE"
        elif abs(div) > 0.3:
            return "MIXED_CONFLICT"
        else:
            return "NEUTRAL"
    
    df["divergence_regime"] = df.apply(label_regime, axis=1)
    
    return df
