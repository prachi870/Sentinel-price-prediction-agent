# System Architecture - HengSeng & KRX Sentiment Agent

## 📐 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        USER INTERFACE                                │
│                   python run_pipeline.py                             │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      CONFIGURATION LAYER                             │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────┐   │
│  │settings.yaml │  │    .env      │  │   src/config.py        │   │
│  │  - Tickers   │  │  - API Keys  │  │   - Load & validate    │   │
│  │  - Actors    │  │  - Tokens    │  │   - Ensure directories │   │
│  │  - Params    │  │              │  │                        │   │
│  └──────────────┘  └──────────────┘  └────────────────────────┘   │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      DATA INGESTION LAYER                            │
│  ┌──────────────────┐  ┌────────────────┐  ┌────────────────────┐  │
│  │  src/prices.py   │  │social_apify.py │  │  src/news_exa.py   │  │
│  │  ┌────────────┐  │  │ ┌────────────┐ │  │  ┌──────────────┐ │  │
│  │  │  yfinance  │  │  │ │   Apify    │ │  │  │     Exa      │ │  │
│  │  │   OHLCV    │  │  │ │  Actors    │ │  │  │  News API    │ │  │
│  │  │  bars      │  │  │ │ (Twitter,  │ │  │  │  (Articles)  │ │  │
│  │  │  (UTC)     │  │  │ │ StockNews) │ │  │  │              │ │  │
│  │  └────────────┘  │  │ └────────────┘ │  │  └──────────────┘ │  │
│  │        │         │  │       │        │  │        │          │  │
│  │        ▼         │  │       ▼        │  │        ▼          │  │
│  │ Price Features   │  │  Social Posts  │  │   News Articles   │  │
│  │ - returns        │  │  - text        │  │   - title         │  │
│  │ - volatility     │  │  - engagement  │  │   - sentiment     │  │
│  │ - moving avgs    │  │  - followers   │  │   - timestamp     │  │
│  │ - timestamps     │  │  - timestamp   │  │                   │  │
│  └──────────────────┘  └────────────────┘  └────────────────────┘  │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   FEATURE ENGINEERING LAYER                          │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │             src/sentiment.py                                    │ │
│  │  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────┐ │ │
│  │  │  Score Posts     │→ │  Credibility     │→ │ Time Decay   │ │ │
│  │  │  (VADER)         │  │  Weighting       │  │ (Exponential)│ │ │
│  │  └──────────────────┘  └──────────────────┘  └──────────────┘ │ │
│  │                              ↓                                  │ │
│  │  ┌──────────────────────────────────────────────────────────┐  │ │
│  │  │  Aggregate to Price Bars (UTC-aligned)                   │  │ │
│  │  │  - weighted_social_sentiment                             │  │ │
│  │  │  - raw_social_sentiment                                  │  │ │
│  │  │  - social_mentions                                       │  │ │
│  │  └──────────────────────────────────────────────────────────┘  │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │             src/levels_and_features.py                          │ │
│  │  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────┐ │ │
│  │  │ Support/         │  │  Feature Matrix  │  │  n+1 Target  │ │ │
│  │  │ Resistance       │  │  Creation        │  │  (Shifted)   │ │ │
│  │  │ (Rolling S/H)    │  │                  │  │              │ │ │
│  │  └──────────────────┘  └──────────────────┘  └──────────────┘ │ │
│  │                              ↓                                  │ │
│  │  ┌──────────────────────────────────────────────────────────┐  │ │
│  │  │  Divergence: social_sentiment - news_sentiment           │  │ │
│  │  │  Regimes: ALIGNED_BULLISH, RETAIL_OVERHYPE, etc.         │  │ │
│  │  └──────────────────────────────────────────────────────────┘  │ │
│  └────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      MODELING LAYER                                  │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                     src/model.py                                │ │
│  │                                                                 │ │
│  │  ┌─────────────────────────────────────────────────────────┐  │ │
│  │  │         Walk-Forward Out-of-Sample Validation           │  │ │
│  │  │  ┌──────────────────┐    ┌──────────────────────────┐  │  │ │
│  │  │  │  Baseline Model  │    │   Sentiment Model        │  │  │ │
│  │  │  │  (Ridge)         │    │   (GradientBoosting)     │  │  │ │
│  │  │  │  Price features  │    │   Price + Social + News  │  │  │ │
│  │  │  │  only            │    │   + Divergence           │  │  │ │
│  │  │  └──────────────────┘    └──────────────────────────┘  │  │ │
│  │  │             ↓                         ↓                 │  │ │
│  │  │  ┌──────────────────────────────────────────────────┐  │  │ │
│  │  │  │  Expanding Window Splits (5 steps)              │  │  │ │
│  │  │  │  Train: 1-15 → Test: 16-18                      │  │  │ │
│  │  │  │  Train: 1-18 → Test: 19-21                      │  │  │ │
│  │  │  │  ...                                             │  │  │ │
│  │  │  └──────────────────────────────────────────────────┘  │  │ │
│  │  │             ↓                                           │  │ │
│  │  │  ┌──────────────────────────────────────────────────┐  │  │ │
│  │  │  │  Metrics: MAE, RMSE, Directional Accuracy        │  │  │ │
│  │  │  └──────────────────────────────────────────────────┘  │  │ │
│  │  └─────────────────────────────────────────────────────────┘  │ │
│  │                              ↓                                  │ │
│  │  ┌─────────────────────────────────────────────────────────┐  │ │
│  │  │  Final Model Training (All Data)                        │  │ │
│  │  │  → Predict n+1 price for last bar per ticker           │  │ │
│  │  └─────────────────────────────────────────────────────────┘  │ │
│  └────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     POSITION LOGIC LAYER                             │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                   src/positions.py                              │ │
│  │  ┌──────────────────────────────────────────────────────────┐  │ │
│  │  │  Direction Assignment                                     │  │ │
│  │  │  - BULLISH: pred_return + 0.3*sentiment > threshold      │  │ │
│  │  │  - BEARISH: pred_return + 0.3*sentiment < -threshold     │  │ │
│  │  │  - NEUTRAL: otherwise                                    │  │ │
│  │  └──────────────────────────────────────────────────────────┘  │ │
│  │                              ↓                                  │ │
│  │  ┌──────────────────────────────────────────────────────────┐  │ │
│  │  │  Position Assignment (S/R-Aware)                         │  │ │
│  │  │  - LONG: Bullish + not near resistance                   │  │ │
│  │  │  - SHORT: Bearish + not near support                     │  │ │
│  │  │  - HOLD_NEAR_RESISTANCE: Bullish but near ceiling        │  │ │
│  │  │  - HOLD_NEAR_SUPPORT: Bearish but near floor             │  │ │
│  │  │  - HOLD: Neutral or S/R proximity unclear                │  │ │
│  │  └──────────────────────────────────────────────────────────┘  │ │
│  └────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       OUTPUT LAYER                                   │
│  ┌────────────────┐  ┌──────────────────┐  ┌────────────────────┐  │
│  │      CSV       │  │       JSON       │  │        PDF         │  │
│  │  predictions_  │  │  oos_evaluation  │  │  sentiment_report  │  │
│  │  n_plus_1.csv  │  │      .json       │  │      .pdf          │  │
│  │                │  │                  │  │                    │  │
│  │  Per-ticker:   │  │  - baseline_mae  │  │  - Exec Summary    │  │
│  │  - ticker      │  │  - sentiment_mae │  │  - Visual Charts   │  │
│  │  - price       │  │  - dir_acc       │  │  - Per-Exchange    │  │
│  │  - prediction  │  │  - rmse metrics  │  │  - Sorted Tables   │  │
│  │  - sentiment   │  │                  │  │                    │  │
│  │  - direction   │  │                  │  │  src/pdf_report.py │  │
│  │  - position    │  │                  │  │  - matplotlib      │  │
│  │  - support     │  │                  │  │  - reportlab       │  │
│  │  - resistance  │  │                  │  │                    │  │
│  └────────────────┘  └──────────────────┘  └────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Data Flow Diagram

```
┌─────────┐
│ Config  │ settings.yaml + .env
└────┬────┘
     │
     ▼
┌──────────────────────────────────────────┐
│          Step 1: Price Ingestion         │
│  yfinance → OHLCV bars → UTC normalize   │
│  → Technical features (ret, vol, MA)     │
└────────────────┬─────────────────────────┘
                 │ prices_df (ticker × timestamp_utc)
                 ▼
┌──────────────────────────────────────────┐
│       Step 2: Social Scraping            │
│  Apify actors → Social posts             │
│  → Engagement + followers                │
│  → VADER sentiment scoring               │
│  → Credibility weighting                 │
│  → Time decay aggregation                │
└────────────────┬─────────────────────────┘
                 │ social_df → aggregate to bars
                 │ prices_df += [weighted_social_sentiment,
                 │               social_mentions]
                 ▼
┌──────────────────────────────────────────┐
│         Step 3: News Ingestion           │
│  Exa API → News articles                 │
│  → VADER sentiment scoring               │
│  → Aggregate to bars                     │
└────────────────┬─────────────────────────┘
                 │ news_df → aggregate to bars
                 │ prices_df += [news_sentiment,
                 │               news_count]
                 ▼
┌──────────────────────────────────────────┐
│    Step 4: Feature Engineering           │
│  Divergence: social - news               │
│  Support/Resistance: rolling swing points│
│  Distance to S/R                         │
│  Target n+1: shift(-1) no lookahead      │
└────────────────┬─────────────────────────┘
                 │ feature_df (complete bars only)
                 ▼
┌──────────────────────────────────────────┐
│    Step 5: Walk-Forward Validation       │
│  Baseline (Ridge, price features)        │
│  Sentiment (GradBoost, all features)     │
│  → Expanding window splits               │
│  → Compute MAE, RMSE, dir_acc            │
└────────────────┬─────────────────────────┘
                 │ oos_metrics
                 ▼
┌──────────────────────────────────────────┐
│    Step 6: Final Model Training          │
│  Train on all data (per ticker)          │
│  Predict n+1 for last bar                │
└────────────────┬─────────────────────────┘
                 │ predictions_df
                 ▼
┌──────────────────────────────────────────┐
│    Step 7: Position Assignment           │
│  Direction: BULLISH/BEARISH/NEUTRAL      │
│  Position: LONG/SHORT/HOLD (S/R-aware)   │
│  Enrich with asset names                 │
└────────────────┬─────────────────────────┘
                 │
     ┌───────────┴────────────┬─────────────┐
     ▼                        ▼             ▼
┌─────────┐           ┌────────────┐  ┌──────────┐
│   CSV   │           │    JSON    │  │   PDF    │
│  Export │           │  Metrics   │  │  Report  │
└─────────┘           └────────────┘  └──────────┘
```

---

## 🧩 Module Dependencies

```
run_pipeline.py
 │
 ├─→ src/config.py
 │    └─→ pyyaml, python-dotenv
 │
 ├─→ src/prices.py
 │    └─→ yfinance, pandas, numpy
 │
 ├─→ src/social_apify.py (pre-existing)
 │    └─→ apify-client, pandas
 │
 ├─→ src/news_exa.py (pre-existing)
 │    └─→ exa-py, pandas, vaderSentiment
 │
 ├─→ src/sentiment.py
 │    └─→ pandas, numpy, vaderSentiment
 │
 ├─→ src/levels_and_features.py
 │    └─→ pandas, numpy
 │
 ├─→ src/model.py
 │    └─→ pandas, numpy, scikit-learn
 │
 ├─→ src/positions.py
 │    └─→ pandas, numpy
 │
 └─→ src/pdf_report.py (pre-existing)
      └─→ matplotlib, reportlab, pandas
```

**Dependency Layers:**
1. **Core**: pandas, numpy (data manipulation)
2. **Data Sources**: yfinance, apify-client, exa-py
3. **ML**: scikit-learn
4. **Sentiment**: vaderSentiment
5. **Visualization**: matplotlib, reportlab
6. **Config**: pyyaml, python-dotenv

---

## 🔐 Security & Error Handling

### Environment Variables
```
.env (not committed to git)
  ├─ APIFY_TOKEN (sensitive)
  ├─ EXA_API_KEY (sensitive)
  └─ Optional: OPENAI_API_KEY, GEMINI_API_KEY

.env.example (template, committed to git)
  └─ Placeholder values
```

### Graceful Degradation
```
Price data fails
  ↓ Exit with clear error (required)

Social scraping fails
  ↓ Continue with zero-sentiment data

News ingestion fails
  ↓ Continue with zero-news sentiment

Insufficient data for validation
  ↓ Skip validation, train on all data

PDF generation fails
  ↓ CSV/JSON still exported
```

### UTC Timestamp Handling
```
All timestamps normalized to timezone-aware UTC:
  - yfinance: pd.to_datetime(..., utc=True)
  - Apify: _to_utc() helper function
  - Exa: pd.to_datetime(..., utc=True)

Avoids timezone hell, ensures consistent joins.
```

---

## 📊 Performance Considerations

### Data Volume
- **Price bars**: 10 tickers × 30 days × daily = ~300 bars
- **Social posts**: 10 tickers × 2 actors × 50 items = ~1,000 posts (variable)
- **News articles**: 10 tickers × 8 articles = ~80 articles

**Total memory footprint**: < 50 MB (pandas DataFrames)

### API Rate Limits
- **yfinance**: No strict limits (public data)
- **Apify**: Depends on plan (Free tier: ~100 runs/month)
- **Exa**: Depends on plan (Free tier: ~1,000 searches/month)

**Optimization**: Cache raw data to `data/raw/*.parquet` for re-runs

### Computation Time
- **Price fetching**: 30-60 seconds (network-bound)
- **Social scraping**: 1-3 minutes per actor (Apify runtime)
- **News fetching**: 30-60 seconds (Exa API)
- **ML training**: 10-30 seconds (CPU-bound, 300 bars)
- **PDF generation**: 10-20 seconds (matplotlib rendering)

**Total**: 3-8 minutes end-to-end

---

## 🧪 Testing Strategy

### Unit Testing (Manual)
```python
# Test each module independently
python -c "from src.prices import fetch_price_data; print(fetch_price_data(['0700.HK']))"
python -c "from src.sentiment import score_social_sentiment; print('OK')"
```

### Integration Testing
```bash
# Full pipeline with mock mode
# Edit config/settings.yaml: mock_mode: true
python run_pipeline.py
```

### Validation
```bash
# Verify setup
python verify_setup.py

# Check outputs
ls outputs/
# Should see: predictions_n_plus_1.csv, oos_evaluation.json, sentiment_report.pdf
```

---

## 🔧 Configuration Matrix

| Config Parameter | Default | Range | Impact |
|------------------|---------|-------|--------|
| `lookback_days` | 10 | 5-30 | More data = better validation, slower |
| `price_warmup_days` | 20 | 10-60 | More warmup = better indicators |
| `model.min_train_bars` | 15 | 10-30 | Lower = more validation steps |
| `model.walk_forward_steps` | 5 | 3-10 | More = better OOS estimate |
| `model.sentiment_threshold` | 0.05 | 0.01-0.20 | Lower = more signals |
| `model.sr_proximity_threshold` | 0.02 | 0.01-0.05 | Lower = more holds |
| `sentiment.decay_lambda` | 0.05 | 0.01-0.20 | Higher = faster decay |

---

## 📈 Scalability

### Horizontal Scaling (More Assets)
- Current: 10 tickers (5 HK + 5 KR)
- Easy: Add 10-20 more tickers (edit `config/settings.yaml`)
- Challenging: 100+ tickers (need parallel API calls, database)

### Vertical Scaling (More Features)
- Current: 20+ features per bar
- Easy: Add more technical indicators (RSI, Bollinger Bands)
- Challenging: LLM sentiment (requires GPU, API costs)

### Temporal Scaling (Longer History)
- Current: 10-day lookback, 20-day warmup
- Easy: Extend to 30-60 days
- Challenging: 1+ year (need efficient storage, incremental training)

---

## 🎯 Design Principles

### 1. Modularity
Each module has a single responsibility:
- `prices.py` → Price data only
- `sentiment.py` → Sentiment scoring only
- `model.py` → ML training only

**Benefit**: Easy to test, modify, or replace individual components.

### 2. Configuration-Driven
All parameters externalized to `config/settings.yaml`:
- No hardcoded tickers
- No hardcoded thresholds
- Easy to adapt to new exchanges/assets

### 3. Fail-Safe
Graceful degradation on API failures:
- Price data fails → Exit (critical)
- Social/news fails → Continue with zero-sentiment (non-critical)

### 4. Reproducibility
- Fixed random seeds (where applicable)
- Run manifest tracks actors used
- Configuration versioned alongside code

### 5. Time-Safety
Strict lookahead prevention:
- All features use data ≤ bar timestamp
- Target shifted backward (`shift(-1)`)
- Walk-forward validation (no future data in training)

---

**Last Updated**: December 17, 2026  
**Author**: Prachi Singh  
**Version**: 1.0.0 (Production-Ready)
