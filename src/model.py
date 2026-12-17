import json
import pandas as pd
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error


def prepare_modeling_data(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str], list[str]]:
    """
    Prepare data for modeling by selecting features.
    
    Args:
        df: Feature DataFrame
    
    Returns:
        (clean_df, baseline_features, sentiment_features)
    """
    # Baseline features (price/technical only)
    baseline_features = [
        "ret_1",
        "log_ret_1",
        "rolling_vol_5",
        "hl_spread",
        "price_to_sma5",
        "price_to_sma10",
        "pct_to_support",
        "pct_to_resistance",
    ]
    
    # Sentiment features (adds to baseline)
    sentiment_features = baseline_features + [
        "weighted_social_sentiment",
        "raw_social_sentiment",
        "social_mentions",
        "news_sentiment",
        "news_count",
        "divergence_score",
    ]
    
    # Remove any features not present
    baseline_features = [f for f in baseline_features if f in df.columns]
    sentiment_features = [f for f in sentiment_features if f in df.columns]
    
    # Drop rows with NaN in features or target
    required_cols = list(set(sentiment_features + ["target_next_return"]))
    df_clean = df.dropna(subset=required_cols).copy()
    
    return df_clean, baseline_features, sentiment_features


def walk_forward_validation(
    df: pd.DataFrame,
    baseline_features: list[str],
    sentiment_features: list[str],
    min_train_bars: int = 15,
    n_steps: int = 5,
) -> dict:
    """
    Perform walk-forward (expanding window) out-of-sample validation.
    
    Args:
        df: Clean feature DataFrame sorted by timestamp
        baseline_features: Price-only feature list
        sentiment_features: Price + sentiment feature list
        min_train_bars: Minimum training bars required
        n_steps: Number of validation steps
    
    Returns:
        Dictionary with OOS metrics for baseline and sentiment models
    """
    if len(df) < min_train_bars + n_steps:
        print(f"  Warning: Not enough data for walk-forward validation (need {min_train_bars + n_steps}, got {len(df)})")
        return {
            "baseline_mae": None,
            "baseline_rmse": None,
            "baseline_dir_acc": None,
            "sentiment_mae": None,
            "sentiment_rmse": None,
            "sentiment_dir_acc": None,
        }
    
    # Sort by timestamp to ensure chronological order
    df = df.sort_values("timestamp_utc").reset_index(drop=True)
    
    # Split indices for expanding window
    total_bars = len(df)
    test_size = max(1, (total_bars - min_train_bars) // n_steps)
    
    baseline_preds = []
    sentiment_preds = []
    actuals = []
    
    for step in range(n_steps):
        train_end = min_train_bars + step * test_size
        test_start = train_end
        test_end = min(train_end + test_size, total_bars)
        
        if test_start >= test_end:
            break
        
        train_df = df.iloc[:train_end]
        test_df = df.iloc[test_start:test_end]
        
        X_train_base = train_df[baseline_features].values
        X_train_sent = train_df[sentiment_features].values
        y_train = train_df["target_next_return"].values
        
        X_test_base = test_df[baseline_features].values
        X_test_sent = test_df[sentiment_features].values
        y_test = test_df["target_next_return"].values
        
        # Train baseline model (Ridge regression)
        model_base = Ridge(alpha=1.0)
        model_base.fit(X_train_base, y_train)
        y_pred_base = model_base.predict(X_test_base)
        
        # Train sentiment model (Gradient Boosting)
        model_sent = HistGradientBoostingRegressor(
            max_iter=100,
            learning_rate=0.05,
            max_depth=3,
            random_state=42,
        )
        model_sent.fit(X_train_sent, y_train)
        y_pred_sent = model_sent.predict(X_test_sent)
        
        baseline_preds.extend(y_pred_base)
        sentiment_preds.extend(y_pred_sent)
        actuals.extend(y_test)
    
    if not actuals:
        return {
            "baseline_mae": None,
            "baseline_rmse": None,
            "baseline_dir_acc": None,
            "sentiment_mae": None,
            "sentiment_rmse": None,
            "sentiment_dir_acc": None,
        }
    
    # Compute metrics
    baseline_mae = mean_absolute_error(actuals, baseline_preds)
    baseline_rmse = np.sqrt(mean_squared_error(actuals, baseline_preds))
    baseline_dir_acc = np.mean(
        (np.array(actuals) > 0) == (np.array(baseline_preds) > 0)
    )
    
    sentiment_mae = mean_absolute_error(actuals, sentiment_preds)
    sentiment_rmse = np.sqrt(mean_squared_error(actuals, sentiment_preds))
    sentiment_dir_acc = np.mean(
        (np.array(actuals) > 0) == (np.array(sentiment_preds) > 0)
    )
    
    return {
        "baseline_mae": float(baseline_mae),
        "baseline_rmse": float(baseline_rmse),
        "baseline_dir_acc": float(baseline_dir_acc),
        "sentiment_mae": float(sentiment_mae),
        "sentiment_rmse": float(sentiment_rmse),
        "sentiment_dir_acc": float(sentiment_dir_acc),
    }


def train_final_model_and_predict(
    df: pd.DataFrame,
    sentiment_features: list[str],
) -> pd.DataFrame:
    """
    Train final model on all available data and predict n+1 for the last bar per ticker.
    
    Args:
        df: Clean feature DataFrame
        sentiment_features: Feature list to use
    
    Returns:
        DataFrame with ticker, current_price, predicted_n_plus_1_return, predicted_n_plus_1_price
    """
    predictions = []
    
    for ticker in df["ticker"].unique():
        ticker_df = df[df["ticker"] == ticker].copy().sort_values("timestamp_utc")
        
        if len(ticker_df) < 5:
            print(f"  Warning: Not enough data for {ticker} to train model")
            continue
        
        # Use all bars except the last one for training (last bar has no target)
        train_df = ticker_df[:-1].copy()
        last_bar = ticker_df.iloc[-1]
        
        if train_df.empty:
            continue
        
        X_train = train_df[sentiment_features].values
        y_train = train_df["target_next_return"].values
        
        # Train model
        model = HistGradientBoostingRegressor(
            max_iter=100,
            learning_rate=0.05,
            max_depth=3,
            random_state=42,
        )
        model.fit(X_train, y_train)
        
        # Predict for last bar
        X_last = last_bar[sentiment_features].values.reshape(1, -1)
        pred_return = model.predict(X_last)[0]
        
        current_price = last_bar["close"]
        predicted_price = current_price * (1.0 + pred_return)
        
        predictions.append({
            "ticker": ticker,
            "exchange": last_bar["exchange"],
            "current_price": current_price,
            "predicted_n_plus_1_return": pred_return,
            "predicted_n_plus_1_price": predicted_price,
            "support_level": last_bar.get("support_level", current_price * 0.98),
            "resistance_level": last_bar.get("resistance_level", current_price * 1.02),
            "weighted_social_sentiment": last_bar.get("weighted_social_sentiment", 0.0),
            "social_mentions": int(last_bar.get("social_mentions", 0)),
            "news_sentiment": last_bar.get("news_sentiment", 0.0),  # Pass through for fallback
        })
    
    return pd.DataFrame(predictions)


def save_oos_metrics(metrics: dict, output_path: str = "outputs/oos_evaluation.json"):
    """Save out-of-sample metrics to JSON file."""
    with open(output_path, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"  Saved OOS metrics to {output_path}")
