import pandas as pd
import numpy as np


def compute_support_resistance(
    df: pd.DataFrame,
    lookback_window: int = 10,
) -> pd.DataFrame:
    """
    Compute rolling support (swing lows) and resistance (swing highs) levels.
    
    Args:
        df: DataFrame with OHLC data per ticker
        lookback_window: Number of bars to look back for swing points
    
    Returns:
        DataFrame with support_level and resistance_level columns
    """
    if df.empty:
        return df
    
    df = df.copy()
    
    for ticker in df["ticker"].unique():
        mask = df["ticker"] == ticker
        ticker_df = df[mask].copy()
        
        # Support = rolling minimum of lows
        support = ticker_df["low"].rolling(window=lookback_window, min_periods=1).min()
        
        # Resistance = rolling maximum of highs
        resistance = ticker_df["high"].rolling(window=lookback_window, min_periods=1).max()
        
        df.loc[mask, "support_level"] = support.values
        df.loc[mask, "resistance_level"] = resistance.values
    
    # Compute distance to support/resistance
    df["pct_to_support"] = (df["close"] - df["support_level"]) / df["close"]
    df["pct_to_resistance"] = (df["resistance_level"] - df["close"]) / df["close"]
    
    return df


def create_target_next_price(df: pd.DataFrame) -> pd.DataFrame:
    """
    Create n+1 target: next bar's price and return (strict shift to avoid lookahead).
    
    Args:
        df: DataFrame with price data per ticker
    
    Returns:
        DataFrame with target_next_price and target_next_return columns
    """
    if df.empty:
        return df
    
    df = df.copy()
    
    for ticker in df["ticker"].unique():
        mask = df["ticker"] == ticker
        ticker_df = df[mask].copy()
        
        # Shift close price backward (next bar's close at current bar index)
        df.loc[mask, "target_next_price"] = ticker_df["close"].shift(-1)
    
    # Compute target return
    df["target_next_return"] = (df["target_next_price"] / df["close"]) - 1.0
    
    return df


def create_feature_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """
    Combine all features into a clean feature matrix for modeling.
    
    Args:
        df: DataFrame with all computed features
    
    Returns:
        DataFrame with selected feature columns
    """
    if df.empty:
        return df
    
    # Feature columns (price + sentiment)
    feature_cols = [
        "ticker",
        "exchange",
        "timestamp_utc",
        "close",
        "ret_1",
        "log_ret_1",
        "rolling_vol_5",
        "hl_spread",
        "sma_5",
        "sma_10",
        "price_to_sma5",
        "price_to_sma10",
        "support_level",
        "resistance_level",
        "pct_to_support",
        "pct_to_resistance",
        "weighted_social_sentiment",
        "raw_social_sentiment",
        "social_mentions",
        "news_sentiment",
        "news_count",
        "divergence_score",
        "divergence_regime",
        "target_next_price",
        "target_next_return",
    ]
    
    # Keep only available columns
    available_cols = [col for col in feature_cols if col in df.columns]
    
    return df[available_cols].copy()


def filter_complete_bars(df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove bars with missing target (last bar has no n+1 target).
    
    Args:
        df: DataFrame with target columns
    
    Returns:
        DataFrame with only complete bars (non-null target)
    """
    if df.empty:
        return df
    
    # Drop rows where target is NaN
    df = df[df["target_next_return"].notna()].copy()
    
    return df
