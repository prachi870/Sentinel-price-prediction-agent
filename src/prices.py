from datetime import datetime, timedelta, timezone
from typing import Any
import pandas as pd
import numpy as np
import yfinance as yf


def fetch_price_data(
    tickers: list[str],
    lookback_days: int = 10,
    warmup_days: int = 20,
) -> pd.DataFrame:
    """
    Fetch historical OHLCV data for all tickers using yfinance.
    
    Args:
        tickers: List of ticker symbols (e.g., ['0700.HK', '005930.KS'])
        lookback_days: Days to fetch for analysis (default: 10)
        warmup_days: Additional days for indicator warmup (default: 20)
    
    Returns:
        DataFrame with columns: timestamp_utc, open, high, low, close, volume, 
                                ticker, exchange, ret_1, log_ret_1, rolling_vol_5, hl_spread
    """
    total_days = lookback_days + warmup_days
    start_date = (datetime.now(timezone.utc) - timedelta(days=total_days)).strftime("%Y-%m-%d")
    end_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    
    all_data = []
    
    for ticker in tickers:
        print(f"  Fetching price data for {ticker}...")
        
        try:
            # Download data from yfinance
            df = yf.download(
                ticker,
                start=start_date,
                end=end_date,
                progress=False,
                auto_adjust=False,
            )
            
            if df.empty:
                print(f"    Warning: No data returned for {ticker}")
                continue
            
            # Normalize column names (yfinance returns multi-index for single ticker)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.droplevel(1)
            
            # Rename columns to lowercase
            df = df.rename(columns={
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume",
                "Adj Close": "adj_close",
            })
            
            # Reset index to make Date a column
            df = df.reset_index()
            
            # Ensure timestamp is timezone-aware UTC
            if "Date" in df.columns:
                df["timestamp_utc"] = pd.to_datetime(df["Date"], utc=True)
                df = df.drop(columns=["Date"])
            elif "Datetime" in df.columns:
                df["timestamp_utc"] = pd.to_datetime(df["Datetime"], utc=True)
                df = df.drop(columns=["Datetime"])
            else:
                df["timestamp_utc"] = pd.to_datetime(df.index, utc=True)
            
            # Add ticker and exchange
            df["ticker"] = ticker
            df["exchange"] = ticker.split(".")[-1] if "." in ticker else "US"
            
            # Compute returns and volatility
            df["ret_1"] = df["close"].pct_change()
            df["log_ret_1"] = np.log(df["close"] / df["close"].shift(1))
            df["rolling_vol_5"] = df["ret_1"].rolling(window=5, min_periods=1).std()
            df["hl_spread"] = (df["high"] - df["low"]) / df["close"]
            
            # Select final columns
            df = df[[
                "timestamp_utc", "open", "high", "low", "close", "volume",
                "ticker", "exchange", "ret_1", "log_ret_1", "rolling_vol_5", "hl_spread"
            ]]
            
            all_data.append(df)
            
        except Exception as e:
            print(f"    Error fetching {ticker}: {e}")
            continue
    
    if not all_data:
        return pd.DataFrame()
    
    # Concatenate all tickers
    final_df = pd.concat(all_data, ignore_index=True)
    final_df = final_df.sort_values(["ticker", "timestamp_utc"]).reset_index(drop=True)
    
    print(f"  Fetched {len(final_df)} bars across {len(tickers)} tickers")
    
    return final_df


def add_price_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add additional price-based technical features.
    
    Args:
        df: DataFrame with OHLCV data
    
    Returns:
        DataFrame with additional features
    """
    if df.empty:
        return df
    
    df = df.copy()
    
    # Simple moving averages
    for ticker in df["ticker"].unique():
        mask = df["ticker"] == ticker
        df.loc[mask, "sma_5"] = df.loc[mask, "close"].rolling(window=5, min_periods=1).mean()
        df.loc[mask, "sma_10"] = df.loc[mask, "close"].rolling(window=10, min_periods=1).mean()
        
        # Price relative to moving averages
        df.loc[mask, "price_to_sma5"] = df.loc[mask, "close"] / df.loc[mask, "sma_5"] - 1.0
        df.loc[mask, "price_to_sma10"] = df.loc[mask, "close"] / df.loc[mask, "sma_10"] - 1.0
    
    return df
