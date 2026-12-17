#!/usr/bin/env python3
"""
HengSeng & KRX Sentiment Price Prediction Agent
Main pipeline entrypoint
"""

import sys
import json
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from config import load_config, get_env_vars, ensure_directories
from prices import fetch_price_data, add_price_features
from social_apify import scrape_social_for_exchange
from news_exa import fetch_exa_news
from sentiment import (
    score_social_sentiment,
    aggregate_sentiment_to_bars,
    aggregate_news_sentiment_to_bars,
    compute_divergence,
)
from levels_and_features import (
    compute_support_resistance,
    create_target_next_price,
    create_feature_matrix,
    filter_complete_bars,
)
from model import (
    prepare_modeling_data,
    walk_forward_validation,
    train_final_model_and_predict,
    save_oos_metrics,
)
from positions import (
    assign_direction_and_position,
    prepare_final_predictions,
    save_predictions,
)
from pdf_report import generate_pdf_report


def run_pipeline():
    """Execute the complete sentiment prediction pipeline."""
    
    print("=" * 70)
    print("HengSeng & KRX Sentiment Price Prediction Agent")
    print("=" * 70)
    
    # Step 0: Setup
    print("\n[Step 0] Setup & Configuration")
    ensure_directories()
    config = load_config()
    env_vars = get_env_vars()
    
    lookback_days = config.get("lookback_days", 10)
    price_warmup_days = config.get("price_warmup_days", 20)
    mock_mode = config.get("mock_mode", False)
    
    print(f"  Lookback days: {lookback_days}")
    print(f"  Price warmup days: {price_warmup_days}")
    print(f"  Mock mode: {mock_mode}")
    
    # Gather all tickers
    all_tickers = []
    assets_by_exchange = {}
    
    for exchange, exchange_data in config["exchanges"].items():
        tickers = exchange_data.get("tickers", [])
        all_tickers.extend([t["ticker"] for t in tickers])
        assets_by_exchange[exchange] = tickers
        print(f"  {exchange}: {len(tickers)} tickers")
    
    # Step 1: Fetch Price Data
    print(f"\n[Step 1] Fetching Price Data (yfinance)")
    prices_df = fetch_price_data(
        tickers=all_tickers,
        lookback_days=lookback_days,
        warmup_days=price_warmup_days,
    )
    
    if prices_df.empty:
        print("ERROR: No price data fetched. Exiting.")
        return
    
    # Add price features
    prices_df = add_price_features(prices_df)
    prices_df.to_parquet("data/processed/prices.parquet", index=False)
    print(f"  Saved {len(prices_df)} price bars to data/processed/prices.parquet")
    
    # Step 2: Scrape Social Data (Apify)
    print(f"\n[Step 2] Scraping Social Data (Apify)")
    
    if mock_mode:
        print("  Mock mode enabled - skipping real Apify calls")
        prices_df["weighted_social_sentiment"] = 0.0
        prices_df["raw_social_sentiment"] = 0.0
        prices_df["social_mentions"] = 0
        all_used_actors = []
    else:
        all_social_data = []
        all_used_actors = []
        
        for exchange, exchange_data in config["exchanges"].items():
            print(f"  Scraping {exchange} exchange...")
            
            if not env_vars["APIFY_TOKEN"]:
                print(f"    Warning: APIFY_TOKEN not set, skipping {exchange}")
                continue
            
            social_df_ex, used_actors = scrape_social_for_exchange(
                apify_token=env_vars["APIFY_TOKEN"],
                exchange=exchange,
                tickers_cfg=exchange_data.get("tickers", []),
                actors_cfg=exchange_data.get("apify_actors", []),
                lookback_days=lookback_days,
            )
            
            all_social_data.append(social_df_ex)
            all_used_actors.extend(used_actors)
            print(f"    Collected {len(social_df_ex)} posts from {len(used_actors)} actors")
        
        if all_social_data and any(len(df) > 0 for df in all_social_data):
            # Filter out empty dataframes
            non_empty_social = [df for df in all_social_data if len(df) > 0]
            social_df = pd.concat(non_empty_social, ignore_index=True)
            social_df.to_parquet("data/raw/social_posts.parquet", index=False)
            print(f"  Total social posts: {len(social_df)}")
            
            # Score sentiment
            decay_lambda = config.get("sentiment", {}).get("decay_lambda", 0.05)
            credibility_enabled = config.get("sentiment", {}).get("credibility_weight_enabled", True)
            
            social_df = score_social_sentiment(
                social_df,
                decay_lambda=decay_lambda,
                credibility_weight_enabled=credibility_enabled,
            )
            
            # Aggregate to bars
            prices_df = aggregate_sentiment_to_bars(
                social_df,
                prices_df,
                decay_lambda=decay_lambda,
            )
        else:
            print("  No social data collected - using zero-sentiment baseline")
            prices_df["weighted_social_sentiment"] = 0.0
            prices_df["raw_social_sentiment"] = 0.0
            prices_df["social_mentions"] = 0
    
    # Step 3: Fetch News Data (Exa)
    print(f"\n[Step 3] Fetching News Data (Exa)")
    
    if mock_mode:
        print("  Mock mode enabled - skipping real Exa calls")
        prices_df["news_sentiment"] = 0.0
        prices_df["news_count"] = 0
    else:
        if not env_vars["EXA_API_KEY"]:
            print("  Warning: EXA_API_KEY not set, skipping news fetch")
            prices_df["news_sentiment"] = 0.0
            prices_df["news_count"] = 0
        else:
            news_df = fetch_exa_news(
                exa_api_key=env_vars["EXA_API_KEY"],
                assets_by_exchange=assets_by_exchange,
                lookback_days=lookback_days,
            )
            
            if not news_df.empty:
                news_df.to_parquet("data/raw/news_articles.parquet", index=False)
                print(f"  Collected {len(news_df)} news articles")
                
                # Aggregate to bars
                prices_df = aggregate_news_sentiment_to_bars(news_df, prices_df)
            else:
                print("  No news data collected")
                prices_df["news_sentiment"] = 0.0
                prices_df["news_count"] = 0
    
    # Step 4: Compute Divergence & S/R Levels
    print(f"\n[Step 4] Computing Divergence & Support/Resistance")
    
    prices_df = compute_divergence(prices_df)
    prices_df = compute_support_resistance(prices_df, lookback_window=10)
    prices_df = create_target_next_price(prices_df)
    
    # Create feature matrix
    feature_df = create_feature_matrix(prices_df)
    feature_df = filter_complete_bars(feature_df)
    feature_df.to_parquet("data/processed/features.parquet", index=False)
    print(f"  Created feature matrix with {len(feature_df)} complete bars")
    
    # Step 5: Walk-Forward Validation
    print(f"\n[Step 5] Out-of-Sample Walk-Forward Validation")
    
    modeling_df, baseline_features, sentiment_features = prepare_modeling_data(feature_df)
    
    if len(modeling_df) < 20:
        print(f"  Warning: Limited data ({len(modeling_df)} bars) - validation may be unreliable")
    
    min_train_bars = config.get("model", {}).get("min_train_bars", 15)
    walk_forward_steps = config.get("model", {}).get("walk_forward_steps", 5)
    
    oos_metrics = walk_forward_validation(
        modeling_df,
        baseline_features,
        sentiment_features,
        min_train_bars=min_train_bars,
        n_steps=walk_forward_steps,
    )
    
    save_oos_metrics(oos_metrics)
    
    if oos_metrics["sentiment_mae"] is not None:
        print(f"  Baseline MAE: {oos_metrics['baseline_mae']:.6f}")
        print(f"  Sentiment MAE: {oos_metrics['sentiment_mae']:.6f}")
        print(f"  Sentiment Directional Accuracy: {oos_metrics['sentiment_dir_acc']:.2%}")
    
    # Step 6: Train Final Model & Predict n+1
    print(f"\n[Step 6] Training Final Model & Predicting n+1")
    
    predictions_df = train_final_model_and_predict(
        modeling_df,
        sentiment_features,
    )
    
    if predictions_df.empty:
        print("ERROR: No predictions generated. Exiting.")
        return
    
    print(f"  Generated predictions for {len(predictions_df)} tickers")
    
    # Step 7: Assign Positions & Generate Report
    print(f"\n[Step 7] Assigning Positions & Generating PDF Report")
    
    sentiment_threshold = config.get("model", {}).get("sentiment_threshold", 0.05)
    sr_proximity_threshold = config.get("model", {}).get("sr_proximity_threshold", 0.02)
    
    predictions_df = assign_direction_and_position(
        predictions_df,
        sentiment_threshold=sentiment_threshold,
        sr_proximity_threshold=sr_proximity_threshold,
    )
    
    predictions_df = prepare_final_predictions(
        predictions_df,
        config["exchanges"],
    )
    
    save_predictions(predictions_df)
    
    # Generate PDF report
    pdf_path = generate_pdf_report(
        predictions_df=predictions_df,
        oos_metrics=oos_metrics,
        used_actors=all_used_actors if not mock_mode else ["mock_mode"],
        output_pdf_path="outputs/sentiment_report.pdf",
    )
    
    print(f"  Generated PDF report: {pdf_path}")
    
    # Save run manifest
    manifest = {
        "lookback_days": lookback_days,
        "total_tickers": len(all_tickers),
        "total_bars": len(prices_df),
        "social_posts": len(social_df) if not mock_mode and 'social_df' in locals() else 0,
        "apify_actors_used": all_used_actors if not mock_mode else [],
        "mock_mode": mock_mode,
        "oos_metrics": oos_metrics,
    }
    
    with open("outputs/run_manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)
    
    print("\n" + "=" * 70)
    print("Pipeline Complete!")
    print("=" * 70)
    print(f"  Predictions: outputs/predictions_n_plus_1.csv")
    print(f"  OOS Metrics: outputs/oos_evaluation.json")
    print(f"  PDF Report: outputs/sentiment_report.pdf")
    print(f"  Run Manifest: outputs/run_manifest.json")
    print("=" * 70)


if __name__ == "__main__":
    import pandas as pd
    
    try:
        run_pipeline()
    except Exception as e:
        print(f"\nERROR: Pipeline failed with exception:")
        print(f"  {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
