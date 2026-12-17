import pandas as pd
import numpy as np


def assign_direction_and_position(
    predictions_df: pd.DataFrame,
    sentiment_threshold: float = 0.05,
    sr_proximity_threshold: float = 0.02,
) -> pd.DataFrame:
    """
    Assign trading direction (BULLISH/BEARISH/NEUTRAL) and position (LONG/SHORT/HOLD).
    Uses Exa news_sentiment as fallback when social_mentions == 0.
    
    Args:
        predictions_df: DataFrame with predictions and sentiment
        sentiment_threshold: Threshold for directional classification
        sr_proximity_threshold: Threshold for near support/resistance (2%)
    
    Returns:
        DataFrame with direction and position columns
    """
    if predictions_df.empty:
        return predictions_df
    
    df = predictions_df.copy()
    
    # Use news_sentiment as fallback when social data is unavailable
    def get_final_sentiment(row):
        social_mentions = row.get("social_mentions", 0)
        social_sentiment = row.get("weighted_social_sentiment", 0.0)
        news_sentiment = row.get("news_sentiment", 0.0)
        
        if social_mentions > 0:
            # Use social sentiment when available
            return social_sentiment
        else:
            # Fallback to news sentiment (clamped to [-1.0, 1.0])
            return np.clip(news_sentiment, -1.0, 1.0)
    
    df["sentiment_score"] = df.apply(get_final_sentiment, axis=1)
    
    # Determine direction based on predicted return and sentiment
    def get_direction(row):
        pred_ret = row.get("predicted_n_plus_1_return", 0.0)
        sentiment = row["sentiment_score"]
        
        # Combined signal: prediction + sentiment
        combined_signal = pred_ret + 0.3 * sentiment  # Weight sentiment 30%
        
        if combined_signal > sentiment_threshold:
            return "BULLISH"
        elif combined_signal < -sentiment_threshold:
            return "BEARISH"
        else:
            return "NEUTRAL"
    
    df["direction"] = df.apply(get_direction, axis=1)
    
    # Determine position based on direction and S/R proximity
    def get_position(row):
        direction = row["direction"]
        current = row["current_price"]
        support = row["support_level"]
        resistance = row["resistance_level"]
        
        # Distance to support and resistance
        pct_to_support = abs(current - support) / current
        pct_to_resistance = abs(resistance - current) / current
        
        # Position logic
        if direction == "BULLISH":
            if pct_to_resistance < sr_proximity_threshold:
                return "HOLD_NEAR_RESISTANCE"
            else:
                return "LONG"
        elif direction == "BEARISH":
            if pct_to_support < sr_proximity_threshold:
                return "HOLD_NEAR_SUPPORT"
            else:
                return "SHORT"
        else:
            # NEUTRAL - check proximity
            if pct_to_support < sr_proximity_threshold:
                return "HOLD_NEAR_SUPPORT"
            elif pct_to_resistance < sr_proximity_threshold:
                return "HOLD_NEAR_RESISTANCE"
            else:
                return "HOLD"
    
    df["position"] = df.apply(get_position, axis=1)
    
    return df


def prepare_final_predictions(
    predictions_df: pd.DataFrame,
    assets_config: dict,
) -> pd.DataFrame:
    """
    Enrich predictions with asset names from config and format prices cleanly.
    
    Args:
        predictions_df: DataFrame with predictions
        assets_config: Config dict with ticker -> name mapping
    
    Returns:
        DataFrame with asset_name column added and prices formatted
    """
    if predictions_df.empty:
        return predictions_df
    
    df = predictions_df.copy()
    
    # Build ticker -> name mapping from config
    ticker_to_name = {}
    for exchange, exchange_data in assets_config.items():
        for asset in exchange_data.get("tickers", []):
            ticker_to_name[asset["ticker"]] = asset.get("name", asset["ticker"])
    
    # Add asset names
    df["asset_name"] = df["ticker"].map(ticker_to_name).fillna(df["ticker"])
    
    # Format prices cleanly based on magnitude
    def format_price(price):
        if price >= 1000:
            return round(price, 0)  # No decimals for large prices (KRW)
        else:
            return round(price, 2)  # 2 decimals for small prices (HKD, USD)
    
    # Apply formatting to price columns
    price_cols = ["current_price", "predicted_n_plus_1_price", "support_level", "resistance_level"]
    for col in price_cols:
        if col in df.columns:
            df[col] = df[col].apply(format_price)
    
    # Round sentiment score to 2 decimals
    if "sentiment_score" in df.columns:
        df["sentiment_score"] = df["sentiment_score"].round(2)
    
    # Reorder columns for clean output
    output_cols = [
        "ticker",
        "exchange",
        "asset_name",
        "current_price",
        "predicted_n_plus_1_price",
        "sentiment_score",
        "direction",
        "position",
        "support_level",
        "resistance_level",
        "social_mentions",
    ]
    
    # Keep only available columns
    available_cols = [col for col in output_cols if col in df.columns]
    
    return df[available_cols].copy()


def save_predictions(df: pd.DataFrame, output_path: str = "outputs/predictions_n_plus_1.csv"):
    """Save predictions to CSV file."""
    df.to_csv(output_path, index=False)
    print(f"  Saved predictions to {output_path}")
