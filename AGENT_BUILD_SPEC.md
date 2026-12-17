# AGENT_BUILD_SPEC.md — HengSeng & KRX Sentiment Price Prediction Agent

## Role & Goal

You are building a production-grade Python sentiment and price prediction pipeline (n+1 forecast) for an AI Agents Developer internship assessment.

- **Target Exchanges:** Hong Kong / Hang Seng (HK) and South Korea / KRX (KR) — **5 assets per exchange** (10 assets total), analyzed over the **last 10 days**.

- **Core Data Sources:**

  1. **Apify** (`apify-client`) for social posts across **at least 2 distinct social sources per exchange** (configurable via Actor IDs, with UTC timestamp alignment, post text, engagement metrics like likes/reposts/views, and author follower counts).

  2. **Exa** (`exa-py`) for recent 10-day news ingestion and news sentiment per asset.

  3. **Market Price Data** (`yfinance`) for OHLCV bars aligned strictly to **UTC**.

- **Key Deliverables:**

  - Per-ticker output: `ticker`, `asset_name`, `current_price`, `sentiment_score`, `direction` (BULLISH / BEARISH / NEUTRAL), `position` (LONG / SHORT / HOLD), `support_level`, `resistance_level`, and `predicted_n_plus_1_price`.

  - **Out-of-sample (walk-forward) validation** comparing a price-only baseline model vs. a sentiment-augmented model (strictly no data leakage).

  - **Visual Report in PDF (`outputs/sentiment_report.pdf`)** sorting tickers **per exchange** by **social mentions** and **sentiment score & direction**, along with n+1 forecasts, support/resistance levels, and out-of-sample validation results.

---

## Implementation Status

✅ **Complete** — All components implemented and integrated:

### Configuration & Setup
- `requirements.txt` — All dependencies specified
- `.env.example` — API key template
- `config/settings.yaml` — Full configuration with 5 HK + 5 KR tickers, ≥2 Apify actors per exchange
- `src/config.py` — Config loader and environment variable management

### Data Ingestion
- `src/prices.py` — yfinance OHLCV fetcher with UTC alignment and technical features
- `src/social_apify.py` — Multi-actor social scraper (pre-existing, preserved)
- `src/news_exa.py` — Exa news ingestion with sentiment scoring (pre-existing, preserved)

### Feature Engineering
- `src/sentiment.py` — Credibility weighting, exponential time decay, divergence computation
- `src/levels_and_features.py` — Support/resistance levels, feature matrix creation, n+1 target generation

### Modeling & Prediction
- `src/model.py` — Walk-forward OOS validation, final model training, n+1 forecasts
- `src/positions.py` — Direction/position assignment with S/R proximity awareness

### Reporting
- `src/pdf_report.py` — PDF generation with sorted charts (pre-existing, preserved)

### Pipeline
- `run_pipeline.py` — End-to-end CLI entrypoint executing all 7 steps

### Documentation
- `README.md` — Comprehensive setup, usage, and troubleshooting guide
- `AGENT_BUILD_SPEC.md` — This specification document

---

## Acceptance Checklist

✅ At least 2 distinct Apify social sources configured per exchange (HK and KR) with UTC timestamps, text, engagement, and follower counts.

✅ Exa recent news integrated and UTC-aligned.

✅ All 5 assets per exchange have ticker, asset_name, current_price, sentiment_score, direction, position, support_level, resistance_level, and predicted_n_plus_1_price.

✅ Out-of-sample walk-forward evaluation completed without lookahead leakage.

✅ `outputs/sentiment_report.pdf` generated with tickers sorted per exchange by social mentions / sentiment score and direction.

---

## Usage

```bash
# Install dependencies
pip install -r requirements.txt

# Configure API keys
cp .env.example .env
# Edit .env with your APIFY_TOKEN and EXA_API_KEY

# Run pipeline
python run_pipeline.py
```

**Output files:**
- `outputs/predictions_n_plus_1.csv` — Per-ticker predictions
- `outputs/oos_evaluation.json` — Out-of-sample metrics
- `outputs/sentiment_report.pdf` — Visual PDF report
- `outputs/run_manifest.json` — Run metadata

---

## Architecture Overview

```
Data Sources          Feature Engineering       Modeling              Output
                                                                      
┌─────────────┐       ┌──────────────────┐     ┌─────────────┐      ┌──────────────┐
│   Apify     │──────>│ Social Sentiment │────>│ Walk-Forward│─────>│  CSV Export  │
│  (Social)   │       │ + Credibility    │     │  Validation │      │   + Metrics  │
└─────────────┘       │ + Time Decay     │     └─────────────┘      └──────────────┘
                      └──────────────────┘              │                    │
┌─────────────┐       ┌──────────────────┐             │                    │
│    Exa      │──────>│ News Sentiment   │─────────────┤                    │
│   (News)    │       │ + Aggregation    │             │                    │
└─────────────┘       └──────────────────┘             v                    v
                                                   ┌─────────────┐      ┌──────────────┐
┌─────────────┐       ┌──────────────────┐       │   Final     │      │  PDF Report  │
│  yfinance   │──────>│ Price Features   │──────>│   Model     │─────>│  (Sorted by  │
│  (Prices)   │       │ + Support/Resist │       │   Train     │      │   Exchange)  │
└─────────────┘       └──────────────────┘       └─────────────┘      └──────────────┘
                              │                         │
                              v                         v
                      ┌──────────────────┐       ┌─────────────┐
                      │   Divergence     │       │  Position   │
                      │   Detection      │──────>│  Assignment │
                      └──────────────────┘       └─────────────┘
```

---

## Key Design Decisions

### 1. UTC Timestamp Alignment
All timestamps (prices, social posts, news) are normalized to timezone-aware UTC to ensure consistent temporal joins and time-decay calculations.

### 2. Credibility-Weighted Sentiment
Social posts are weighted by:
- **Engagement**: `log1p(1 + likes + 2*reposts + 0.01*views)`
- **Author credibility**: `log1p(followers)`
- **Time decay**: `exp(-lambda * hours_elapsed)`

This reduces noise from low-quality or stale posts.

### 3. Walk-Forward Validation
Expanding-window chronological splits prevent lookahead bias:
- Train on bars 1 to N
- Test on bars N+1 to N+M
- Expand training window and repeat

No random shuffling — strictly respects temporal order.

### 4. Retail vs. News Divergence
`divergence_score = social_sentiment - news_sentiment`

Regimes:
- **ALIGNED_BULLISH/BEARISH**: Both agree (high confidence)
- **RETAIL_OVERHYPE**: Social bullish, news bearish (caution signal)
- **MIXED_CONFLICT**: Large divergence (uncertainty)

### 5. Support/Resistance Position Logic
Positions adjusted by proximity to S/R:
- **LONG** → **HOLD_NEAR_RESISTANCE** if within 2% of resistance
- **SHORT** → **HOLD_NEAR_SUPPORT** if within 2% of support

Prevents buying into immediate resistance or shorting into support.

---

## Future Enhancements

1. **LLM Sentiment Scoring**: Replace VADER with GPT-4/Gemini for context-aware sentiment
2. **Real-Time Streaming**: WebSocket feeds for live predictions
3. **Multi-Asset Portfolio**: Add portfolio optimization and risk budgeting
4. **Extended Backtesting**: Full historical simulation with transaction costs
5. **Additional Exchanges**: JPX (Japan), SGX (Singapore), TWSE (Taiwan)

---

**Status**: ✅ Production-Ready  
**Last Updated**: December 17, 2026  
**Author**: Prachi Singh
