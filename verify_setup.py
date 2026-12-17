#!/usr/bin/env python3
"""
Quick verification script to check project setup.
"""

import sys
from pathlib import Path

def verify_setup():
    """Verify all required files and directories exist."""
    
    print("=" * 70)
    print("HengSeng & KRX Sentiment Agent - Setup Verification")
    print("=" * 70)
    
    root = Path(__file__).parent
    errors = []
    warnings = []
    
    # Check required files
    required_files = [
        "requirements.txt",
        ".env.example",
        "README.md",
        "AGENT_BUILD_SPEC.md",
        "run_pipeline.py",
        "config/settings.yaml",
        "src/__init__.py",
        "src/config.py",
        "src/prices.py",
        "src/social_apify.py",
        "src/news_exa.py",
        "src/sentiment.py",
        "src/levels_and_features.py",
        "src/model.py",
        "src/positions.py",
        "src/pdf_report.py",
    ]
    
    print("\n[1] Checking Required Files...")
    for file in required_files:
        path = root / file
        if path.exists():
            print(f"  ✓ {file}")
        else:
            print(f"  ✗ {file} (MISSING)")
            errors.append(f"Missing file: {file}")
    
    # Check directories
    required_dirs = [
        "config",
        "data/raw",
        "data/processed",
        "outputs",
        "src",
    ]
    
    print("\n[2] Checking Directories...")
    for dir_path in required_dirs:
        path = root / dir_path
        if path.exists() and path.is_dir():
            print(f"  ✓ {dir_path}/")
        else:
            path.mkdir(parents=True, exist_ok=True)
            print(f"  ✓ {dir_path}/ (created)")
    
    # Check .env file
    print("\n[3] Checking Environment Configuration...")
    env_file = root / ".env"
    if env_file.exists():
        print("  ✓ .env file exists")
        # Check for API keys
        with open(env_file, "r") as f:
            content = f.read()
            if "APIFY_TOKEN=" in content and "your_apify_token_here" not in content:
                print("  ✓ APIFY_TOKEN configured")
            else:
                warnings.append("APIFY_TOKEN not configured in .env")
                print("  ⚠ APIFY_TOKEN not configured")
            
            if "EXA_API_KEY=" in content and "your_exa_api_key_here" not in content:
                print("  ✓ EXA_API_KEY configured")
            else:
                warnings.append("EXA_API_KEY not configured in .env")
                print("  ⚠ EXA_API_KEY not configured")
    else:
        warnings.append(".env file not found - copy .env.example to .env")
        print("  ⚠ .env file not found (copy .env.example to .env)")
    
    # Check Python imports
    print("\n[4] Checking Python Dependencies...")
    try:
        import pandas
        print("  ✓ pandas")
    except ImportError:
        errors.append("pandas not installed")
        print("  ✗ pandas (run: pip install -r requirements.txt)")
    
    try:
        import numpy
        print("  ✓ numpy")
    except ImportError:
        errors.append("numpy not installed")
        print("  ✗ numpy")
    
    try:
        import yfinance
        print("  ✓ yfinance")
    except ImportError:
        errors.append("yfinance not installed")
        print("  ✗ yfinance")
    
    try:
        from apify_client import ApifyClient
        print("  ✓ apify-client")
    except ImportError:
        errors.append("apify-client not installed")
        print("  ✗ apify-client")
    
    try:
        from exa_py import Exa
        print("  ✓ exa-py")
    except ImportError:
        errors.append("exa-py not installed")
        print("  ✗ exa-py")
    
    try:
        import sklearn
        print("  ✓ scikit-learn")
    except ImportError:
        errors.append("scikit-learn not installed")
        print("  ✗ scikit-learn")
    
    try:
        import matplotlib
        print("  ✓ matplotlib")
    except ImportError:
        errors.append("matplotlib not installed")
        print("  ✗ matplotlib")
    
    try:
        import reportlab
        print("  ✓ reportlab")
    except ImportError:
        errors.append("reportlab not installed")
        print("  ✗ reportlab")
    
    try:
        import yaml
        print("  ✓ pyyaml")
    except ImportError:
        errors.append("pyyaml not installed")
        print("  ✗ pyyaml")
    
    try:
        from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
        print("  ✓ vaderSentiment")
    except ImportError:
        errors.append("vaderSentiment not installed")
        print("  ✗ vaderSentiment")
    
    # Summary
    print("\n" + "=" * 70)
    if errors:
        print(f"❌ SETUP INCOMPLETE - {len(errors)} error(s) found:")
        for error in errors:
            print(f"  • {error}")
        if warnings:
            print(f"\n⚠ {len(warnings)} warning(s):")
            for warning in warnings:
                print(f"  • {warning}")
        print("\nFix errors above before running the pipeline.")
        return False
    elif warnings:
        print(f"✅ SETUP COMPLETE with {len(warnings)} warning(s):")
        for warning in warnings:
            print(f"  • {warning}")
        print("\nYou can run the pipeline, but configure API keys for full functionality.")
        return True
    else:
        print("✅ SETUP COMPLETE - All checks passed!")
        print("\nReady to run: python run_pipeline.py")
        return True


if __name__ == "__main__":
    success = verify_setup()
    sys.exit(0 if success else 1)
