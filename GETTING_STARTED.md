# Getting Started - Quick Setup Guide

## 🚀 5-Minute Setup

### Step 1: Install Dependencies

```bash
pip install -r requirements.txt
```

This installs:
- Data: `pandas`, `numpy`, `yfinance`
- APIs: `apify-client`, `exa-py`
- ML: `scikit-learn`, `vaderSentiment`
- Reporting: `matplotlib`, `reportlab`
- Config: `pyyaml`, `python-dotenv`

### Step 2: Get API Keys

#### Apify (Social Scraping)
1. Sign up at [https://apify.com/](https://apify.com/)
2. Go to **Account Settings** → **Integrations** → **API Tokens**
3. Copy your token (starts with `apify_api_...`)

#### Exa (News Search)
1. Sign up at [https://exa.ai/](https://exa.ai/)
2. Go to **Dashboard** → **API Keys**
3. Copy your API key

### Step 3: Configure Environment

```bash
# Copy the template
cp .env.example .env

# Edit .env with your keys
# Windows: notepad .env
# Mac/Linux: nano .env
```

Paste your keys:
```bash
APIFY_TOKEN=apify_api_your_token_here
EXA_API_KEY=your_exa_key_here
```

### Step 4: (Optional) Customize Tickers

Edit `config/settings.yaml` to change:
- Tickers (default: 5 HK + 5 KR liquid stocks)
- Apify actors (default: Twitter + StockNews scrapers)
- Model parameters (thresholds, lookback days)

**Default tickers are production-ready** — no changes needed for first run!

### Step 5: Run Pipeline

```bash
python run_pipeline.py
```

Expected output:
```
======================================================================
HengSeng & KRX Sentiment Price Prediction Agent
======================================================================

[Step 0] Setup & Configuration
  Lookback days: 10
  Price warmup days: 20
  HK: 5 tickers
  KR: 5 tickers

[Step 1] Fetching Price Data (yfinance)
  Fetching price data for 0700.HK...
  Fetching price data for 9988.HK...
  ...
  Fetched 300 bars across 10 tickers

[Step 2] Scraping Social Data (Apify)
  Scraping HK exchange...
    Collected 42 posts from 2 actors
  Scraping KR exchange...
    Collected 38 posts from 2 actors
  Total social posts: 80

[Step 3] Fetching News Data (Exa)
  Collected 65 news articles

[Step 4] Computing Divergence & Support/Resistance
  Created feature matrix with 290 complete bars

[Step 5] Out-of-Sample Walk-Forward Validation
  Baseline MAE: 0.023456
  Sentiment MAE: 0.019123
  Sentiment Directional Accuracy: 61.00%

[Step 6] Training Final Model & Predicting n+1
  Generated predictions for 10 tickers

[Step 7] Assigning Positions & Generating PDF Report
  Saved predictions to outputs/predictions_n_plus_1.csv
  Saved OOS metrics to outputs/oos_evaluation.json
  Generated PDF report: outputs/sentiment_report.pdf

======================================================================
Pipeline Complete!
======================================================================
  Predictions: outputs/predictions_n_plus_1.csv
  OOS Metrics: outputs/oos_evaluation.json
  PDF Report: outputs/sentiment_report.pdf
  Run Manifest: outputs/run_manifest.json
======================================================================
```

**Runtime:** 3-8 minutes (varies by API speeds)

---

## 📂 Output Files Explained

### `outputs/predictions_n_plus_1.csv`
Trading signals for all 10 tickers:

```csv
ticker,exchange,asset_name,current_price,predicted_n_plus_1_price,sentiment_score,direction,position,support_level,resistance_level,social_mentions
0700.HK,HK,Tencent Holdings,342.60,348.20,0.42,BULLISH,LONG,335.10,352.00,18
9988.HK,HK,Alibaba Group,89.45,86.30,-0.21,BEARISH,SHORT,85.20,92.10,15
...
```

**Key columns:**
- `direction`: BULLISH/BEARISH/NEUTRAL (expected price move)
- `position`: LONG/SHORT/HOLD (trading action)
- `sentiment_score`: Weighted social sentiment (-1 to +1)
- `social_mentions`: Total posts in last 10 days

### `outputs/sentiment_report.pdf`
Professional PDF with:
- Executive summary (OOS metrics, actors used)
- Per-exchange visual charts (sorted by mentions & sentiment)
- Detailed ticker tables with predictions and S/R levels

**Use case:** Share with stakeholders, portfolio managers, or assessment reviewers

### `outputs/oos_evaluation.json`
Model performance metrics:

```json
{
  "baseline_mae": 0.023456,        // Price-only model error
  "sentiment_mae": 0.019123,       // Sentiment-augmented model error (better!)
  "sentiment_dir_acc": 0.61        // 61% directional accuracy
}
```

**Lower MAE = better price predictions**  
**Higher dir_acc = better up/down predictions**

---

## 🧪 Testing Without API Credits

Set `mock_mode: true` in `config/settings.yaml`:

```yaml
# config/settings.yaml
mock_mode: true  # Skip real API calls
```

This runs the full pipeline with:
- Real price data (yfinance is free)
- Zero-sentiment mock data (no Apify/Exa calls)
- Full modeling and PDF generation

**Use case:** Test pipeline logic, verify outputs, debug without spending API credits

---

## 🔍 Verification Checklist

Run the verification script:

```bash
python verify_setup.py
```

Expected output:
```
✅ SETUP COMPLETE - All checks passed!
Ready to run: python run_pipeline.py
```

If errors appear:
- **Missing dependencies**: Run `pip install -r requirements.txt`
- **.env not found**: Copy `.env.example` to `.env` and add API keys
- **Import errors**: Check Python version (requires 3.11+)

---

## 📊 Expected Results

### Sentiment Model Performance
Typical metrics for 10-day lookback:
- **MAE**: 0.015 - 0.030 (1.5-3% error)
- **Directional Accuracy**: 55-65% (better than random 50%)
- **Sentiment Improvement**: 10-20% MAE reduction vs. baseline

### Social Mentions Distribution
- **High liquidity (Tencent, Samsung)**: 50-100+ mentions
- **Medium liquidity (AIA, NAVER)**: 20-50 mentions
- **Lower liquidity**: 5-20 mentions

### Divergence Detection
- **ALIGNED_BULLISH**: 20-30% of signals (safest trades)
- **RETAIL_OVERHYPE**: 5-15% (caution zones)
- **MIXED_CONFLICT**: 10-20% (avoid or wait)

---

## 🛠️ Troubleshooting

### "No price data fetched"
**Solution:** Check ticker symbols are valid on Yahoo Finance  
**Test:** Try `yfinance.Ticker("0700.HK").history(period="1mo")`

### "APIFY_TOKEN not set"
**Solution:** 
1. Verify `.env` exists (not `.env.example`)
2. Check token format: `APIFY_TOKEN=apify_api_...`
3. No quotes around the token

### "Apify actor returns no data"
**Solution:**
1. Check actor exists at `https://apify.com/[actor_id]`
2. Try alternative actors from Apify Store
3. Enable `mock_mode` to skip social scraping

### "Not enough data for validation"
**Solution:**
- Increase `price_warmup_days` to 30-40 in `config/settings.yaml`
- Use tickers with longer trading history
- Reduce `model.min_train_bars` to 10 (not recommended below this)

### PDF generation fails
**Solution:**
- Check matplotlib backend: `matplotlib.use('Agg')`
- Ensure `outputs/` directory is writable
- Install `reportlab` fonts: `pip install --upgrade reportlab`

---

## 🎯 Success Criteria

Your pipeline is working correctly if:

✅ **All 10 tickers** have predictions in `predictions_n_plus_1.csv`  
✅ **Sentiment MAE < Baseline MAE** (sentiment adds value)  
✅ **PDF report** generates with sorted charts per exchange  
✅ **Social mentions > 0** for at least 5-7 tickers (depends on query quality)  
✅ **Directional accuracy > 50%** (better than random guessing)  

---

## 📚 Next Steps

1. **Review outputs**: Check `outputs/sentiment_report.pdf` for insights
2. **Adjust thresholds**: Tune `sentiment_threshold` in config based on results
3. **Add more actors**: Browse Apify Store for Reddit, StockTwits, news scrapers
4. **Extend tickers**: Add more liquid stocks from each exchange
5. **Backtest**: Run on different time periods to validate robustness

---

## 💡 Pro Tips

### Maximize Social Data Quality
- Use specific keywords (product names, CEO names, sector terms)
- Combine multiple cashtag formats (`$BABA`, `$9988`, `BABA`)
- Target high-engagement sources (Twitter > Reddit > forums)

### Improve Predictions
- Increase `lookback_days` to 15-20 for more data
- Add more Apify actors (3-4 per exchange ideal)
- Filter low-quality posts (< 5 followers, < 2 engagement)

### Optimize API Costs
- Start with `max_items: 30` per actor (increase if needed)
- Use `mock_mode` for development/testing
- Cache raw data (`data/raw/*.parquet`) for re-runs

### Interpret Divergence Signals
- **ALIGNED_BULLISH + LONG**: High conviction buy
- **RETAIL_OVERHYPE + SHORT**: Contrarian opportunity
- **MIXED_CONFLICT + HOLD**: Wait for clarity
- **Near resistance + BULLISH**: Consider profit-taking

---

**Ready to Run?**

```bash
python run_pipeline.py
```

Good luck! 🚀📊
