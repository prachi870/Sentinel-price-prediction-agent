# HengSeng & KRX Sentiment Price Prediction Agent

Production-grade Python sentiment and price prediction pipeline for Hong Kong (HK) and South Korea (KR) exchanges, delivering **n+1** (next-bar) price forecasts using social sentiment, news sentiment, and technical analysis.

## 🎯 Overview

This agent analyzes **10 assets** (5 per exchange) over the **last 10 days** using:

- **Apify** for multi-source social media scraping (≥2 sources per exchange)
- **Exa** for recent news ingestion and sentiment analysis
- **yfinance** for UTC-aligned OHLCV price data
- **Scikit-learn** for walk-forward out-of-sample model validation
- **Matplotlib + ReportLab** for professional PDF report generation

### Key Features

✅ **Credibility-Weighted Sentiment**: Social posts weighted by engagement (likes, reposts, views) and author followers  
✅ **Exponential Time Decay**: Recent posts weighted higher than older ones  
✅ **Retail vs. News Divergence**: Detects when social sentiment conflicts with news sentiment  
✅ **Support/Resistance Levels**: Rolling swing high/low detection with proximity-aware position sizing  
✅ **Walk-Forward Validation**: Out-of-sample evaluation without lookahead bias (Baseline vs. Sentiment models)  
✅ **PDF Visual Report**: Per-exchange sorted rankings by mentions and sentiment with n+1 forecasts

---

## 📁 Project Structure

```
hengseng-krx-sentiment-agent/
├── .env.example                      # API keys template
├── requirements.txt                   # Python dependencies
├── README.md                          # This file
├── AGENT_BUILD_SPEC.md               # Detailed build specification
├── config/
│   └── settings.yaml                  # Tickers, keywords, Apify actors, model params
├── data/
│   ├── raw/                           # Cached Apify & Exa outputs
│   │   ├── social_posts.parquet
│   │   └── news_articles.parquet
│   └── processed/                     # UTC-aligned features & targets
│       ├── prices.parquet
│       └── features.parquet
├── outputs/
│   ├── predictions_n_plus_1.csv       # Final per-ticker predictions
│   ├── oos_evaluation.json            # Out-of-sample metrics
│   ├── sentiment_report.pdf           # Visual PDF report
│   └── run_manifest.json              # Run metadata
├── src/
│   ├── __init__.py
│   ├── config.py                      # Config loader & env vars
│   ├── prices.py                      # yfinance OHLCV fetcher + features
│   ├── social_apify.py                # Multi-source social scraper (UTC-aligned)
│   ├── news_exa.py                    # Exa news ingestion + sentiment
│   ├── sentiment.py                   # Credibility weighting, time decay, divergence
│   ├── levels_and_features.py         # Support/resistance, feature matrix, n+1 targets
│   ├── model.py                       # Walk-forward validation + final model training
│   ├── positions.py                   # Direction & position assignment
│   └── pdf_report.py                  # PDF generation with sorted visual charts
└── run_pipeline.py                    # Main CLI entrypoint
```

---

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

**Required packages:**
- `pandas`, `numpy` — Data manipulation
- `yfinance` — Price data
- `apify-client` — Social scraping
- `exa-py` — News ingestion
- `scikit-learn` — ML models
- `matplotlib`, `reportlab` — PDF report generation
- `vaderSentiment` — Sentiment scoring
- `pyyaml`, `python-dotenv` — Config management

### 2. Configure API Keys

Copy `.env.example` to `.env` and add your credentials:

```bash
cp .env.example .env
```

Edit `.env`:

```bash
APIFY_TOKEN=your_apify_token_here
EXA_API_KEY=your_exa_api_key_here

# Optional: Advanced sentiment scoring
OPENAI_API_KEY=
GEMINI_API_KEY=
```

**Where to get API keys:**
- **Apify**: [https://apify.com/](https://apify.com/) (Sign up → Account Settings → API Tokens)
- **Exa**: [https://exa.ai/](https://exa.ai/) (Sign up → Dashboard → API Keys)

### 3. Configure Tickers & Apify Actors

Edit `config/settings.yaml` to customize:

- **Tickers**: Modify the 5 HK and 5 KR tickers (pre-configured with liquid stocks)
- **Apify Actors**: Update `actor_id` fields with your preferred scrapers
  - Current defaults: `apify/twitter-scraper`, `curious_coder/stock-news-scraper`
  - Browse actors at [https://apify.com/store](https://apify.com/store)
  - **Minimum requirement: 2 distinct actors per exchange**

**Example Apify actor configuration:**

```yaml
apify_actors:
  - actor_id: "apify/twitter-scraper"
    source_name: "Twitter"
    max_items: 50
  
  - actor_id: "curious_coder/stock-news-scraper"
    source_name: "StockNews"
    max_items: 30
```

### 4. Run the Pipeline

```bash
python run_pipeline.py
```

**Pipeline Steps:**
1. Fetch price data (yfinance) with UTC alignment
2. Scrape social posts (Apify) across configured actors
3. Fetch recent news (Exa) and score sentiment
4. Compute credibility-weighted sentiment + time decay
5. Calculate support/resistance levels and divergence
6. Walk-forward out-of-sample validation (Baseline vs. Sentiment models)
7. Train final model and predict n+1 prices
8. Assign trading positions (LONG/SHORT/HOLD) with S/R awareness
9. Generate PDF report sorted by exchange, mentions, and sentiment

**Expected runtime:** 3-8 minutes (depends on API rate limits and actor speeds)

---

## 📊 Output Files

### `outputs/predictions_n_plus_1.csv`

Per-ticker predictions with columns:

| Column | Description |
|--------|-------------|
| `ticker` | Ticker symbol (e.g., `0700.HK`) |
| `exchange` | Exchange code (`HK` or `KS`) |
| `asset_name` | Full asset name (e.g., "Tencent Holdings") |
| `current_price` | Latest close price (USD/HKD/KRW) |
| `predicted_n_plus_1_price` | Predicted next-bar price |
| `sentiment_score` | Weighted social sentiment (-1.0 to +1.0) |
| `direction` | `BULLISH` / `BEARISH` / `NEUTRAL` |
| `position` | `LONG` / `SHORT` / `HOLD` / `HOLD_NEAR_SUPPORT` / `HOLD_NEAR_RESISTANCE` |
| `support_level` | Rolling swing low (10-bar) |
| `resistance_level` | Rolling swing high (10-bar) |
| `social_mentions` | Total social posts in last 10 days |

### `outputs/oos_evaluation.json`

Out-of-sample walk-forward metrics:

```json
{
  "baseline_mae": 0.023456,
  "baseline_rmse": 0.034567,
  "baseline_dir_acc": 0.52,
  "sentiment_mae": 0.019123,
  "sentiment_rmse": 0.028901,
  "sentiment_dir_acc": 0.61
}
```

**Interpretation:**
- Lower MAE/RMSE = better price prediction accuracy
- Higher directional accuracy = better up/down movement prediction
- Sentiment model should outperform baseline if social/news signals are informative

### `outputs/sentiment_report.pdf`

Professional PDF report with:

1. **Executive Summary**: OOS metrics and Apify actors used
2. **Per-Exchange Visual Charts**: 
   - Tickers sorted by social mentions (bar chart)
   - Tickers sorted by sentiment score with color-coded direction (bar chart)
3. **Per-Ticker Tables**: All prediction details in sortable tables

---

## 🔧 Configuration Options

### `config/settings.yaml`

| Parameter | Default | Description |
|-----------|---------|-------------|
| `lookback_days` | 10 | Days of social/news/predictions |
| `price_warmup_days` | 20 | Additional price history for indicators |
| `mock_mode` | `false` | Skip API calls for offline testing |
| `model.walk_forward_steps` | 5 | Number of OOS validation steps |
| `model.min_train_bars` | 15 | Minimum bars to train a model |
| `model.sentiment_threshold` | 0.05 | Threshold for BULLISH/BEARISH classification |
| `model.sr_proximity_threshold` | 0.02 | 2% threshold for near S/R position adjustment |
| `sentiment.decay_lambda` | 0.05 | Exponential time decay factor (per hour) |
| `sentiment.credibility_weight_enabled` | `true` | Enable engagement-based weighting |

---

## 🧪 Testing & Development

### Offline Testing (Mock Mode)

For development without spending API credits:

```yaml
# config/settings.yaml
mock_mode: true
```

This skips real Apify/Exa calls and generates zero-sentiment data for testing the pipeline logic.

### Adding New Tickers

1. Find the ticker symbol on Yahoo Finance (must end with `.HK` for Hong Kong or `.KS`/`.KQ` for Korea)
2. Add to `config/settings.yaml`:

```yaml
exchanges:
  HK:
    tickers:
      - ticker: "0700.HK"
        name: "Tencent Holdings"
        cashtag: "$TCEHY"
        keywords: ["Tencent", "WeChat", "gaming"]
```

3. Update keywords for better social scraping relevance

### Adding New Apify Actors

1. Browse [Apify Store](https://apify.com/store) for scrapers (Twitter, Reddit, StockTwits, etc.)
2. Add to `config/settings.yaml`:

```yaml
apify_actors:
  - actor_id: "your-username/your-actor"
    source_name: "CustomSource"
    max_items: 50
```

3. Ensure the actor returns fields compatible with `src/social_apify.py` schema:
   - `timestamp_utc` or `createdAt` (datetime)
   - `text` or `content` (string)
   - `likes`, `reposts`, `views` (engagement metrics)
   - `author.followers` (credibility metric)

---

## 📈 Model Details

### Walk-Forward Validation

**Approach:** Expanding-window chronological splits (no random shuffle to prevent lookahead)

**Models:**
- **Baseline**: Ridge regression with price/technical features only
- **Sentiment**: Gradient Boosting with price + social + news + divergence features

**Metrics:**
- MAE (Mean Absolute Error)
- RMSE (Root Mean Squared Error)
- Directional Accuracy (% of correctly predicted up/down moves)

### Feature Engineering

**Price Features:**
- `ret_1`, `log_ret_1` — 1-bar returns
- `rolling_vol_5` — 5-bar rolling volatility
- `hl_spread` — High-low spread normalized by close
- `price_to_sma5`, `price_to_sma10` — Price relative to moving averages
- `pct_to_support`, `pct_to_resistance` — Distance to S/R levels

**Sentiment Features:**
- `weighted_social_sentiment` — Credibility & time-decay weighted
- `raw_social_sentiment` — Simple average of post sentiments
- `social_mentions` — Total post count
- `news_sentiment` — Average news article sentiment
- `news_count` — Total news article count
- `divergence_score` — `social_sentiment - news_sentiment`

**Divergence Regimes:**
- `ALIGNED_BULLISH` — Both social and news positive
- `ALIGNED_BEARISH` — Both social and news negative
- `RETAIL_OVERHYPE` — Social bullish but news bearish (warning signal)
- `MIXED_CONFLICT` — Large divergence (>0.3)
- `NEUTRAL` — Low sentiment signals

---

## 🛠️ Troubleshooting

### "No price data fetched"

**Causes:**
- Invalid ticker symbols (check Yahoo Finance format)
- Network/firewall blocking yfinance requests
- Market closed (data may lag by 1 day)

**Solutions:**
- Verify tickers on [Yahoo Finance](https://finance.yahoo.com/)
- Check internet connection
- Increase `price_warmup_days` if recent data is sparse

### "APIFY_TOKEN not set, skipping"

**Cause:** Missing or invalid Apify API token

**Solution:**
1. Check `.env` file exists (not `.env.example`)
2. Verify token at [Apify Account Settings](https://console.apify.com/account/integrations)
3. Restart pipeline after updating `.env`

### "Warning: Not enough data for walk-forward validation"

**Cause:** Fewer than `min_train_bars + n_steps` bars available after filtering

**Solutions:**
- Increase `price_warmup_days` in `config/settings.yaml`
- Reduce `model.min_train_bars` (not recommended below 10)
- Use tickers with more liquid trading history

### Apify actor returns no data

**Causes:**
- Actor rate limits exceeded
- Query terms too specific / no matching posts
- Actor may be deprecated or changed API

**Solutions:**
- Check actor documentation at `https://apify.com/[actor_id]`
- Broaden keywords in `config/settings.yaml`
- Try alternative actors from Apify Store
- Enable `mock_mode` to test pipeline without actors

---

## 📝 Citation & License

Built for the **AI Agents Developer Internship Assessment** (HengSeng & KRX Sentiment Analysis Track).

**Key Technologies:**
- [Apify](https://apify.com/) — Social media scraping
- [Exa](https://exa.ai/) — News search & retrieval
- [yfinance](https://github.com/ranaroussi/yfinance) — Market data
- [VADER Sentiment](https://github.com/cjhutto/vaderSentiment) — Sentiment scoring
- [Scikit-learn](https://scikit-learn.org/) — Machine learning

**Author:** Prachi Singh  
**Date:** December 2026

---

## 🚀 Next Steps

1. **Enhance Sentiment Scoring**: Integrate OpenAI/Gemini LLM for context-aware sentiment (requires API keys)
2. **Add More Exchanges**: Extend to Japan (JPX), Singapore (SGX), or Taiwan (TWSE)
3. **Real-Time Streaming**: Replace batch pipeline with real-time WebSocket feeds
4. **Portfolio Optimization**: Add position sizing and risk management (Kelly criterion, CVaR)
5. **Backtesting**: Extend walk-forward validation to full historical backtest with transaction costs

---

**Questions or Issues?**  
Open an issue or contact via the assessment submission portal.

Happy Trading! 📊🚀
