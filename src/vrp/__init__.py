"""
vrp — Variance Risk Premium research package (Phase 1).

Submodules:
    data      : yfinance fetch + parquet cache for SPY / ^VIX.
    signals   : realized vol, implied vol (VIX/100), VRP, z-score, forward RV.
    backtest  : position generation + P&L simulation with 1-day execution lag.

The public API is intentionally small; see the notebook
`notebooks/analysis.ipynb` for the end-to-end pipeline.
"""

__version__ = "0.1.0"
