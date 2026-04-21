"""
Signal construction layer.

This module takes the raw [SPY, VIX] frame from `vrp.data` and produces the
feature columns we need for the backtest and the evaluation plots:

    log_ret   : daily log return of SPY                       (informational)
    RV        : 21-day trailing realized vol, annualized      (backward-looking)
    IV        : VIX / 100, converted from "vol points" to decimal
    VRP       : IV - RV, contemporaneous — today's IV vs today's trailing RV
    VRP_z     : 252-day rolling z-score of VRP (entry/exit signal)
    fwd_RV    : 21-day FORWARD realized vol, annualized       (ex-post eval only)
    fwd_VRP   : IV_t - fwd_RV_t  — the "true" variance risk premium

Key modeling choices (lifted directly from Section 3.2 of the handoff spec):

* RV uses a 21-trading-day window (~one calendar month). This matches the
  horizon VIX is quoted over — 30 calendar days ≈ 21 trading days — so IV
  and RV are comparable without a horizon mismatch.
* Annualization uses sqrt(252). The convention ("sqrt of trading days") is
  standard in US equity options and makes our numbers line up with how VIX
  is quoted.
* The z-score window is 252 days (~1 year). Long enough to average across
  quiet and stressed regimes, short enough to adapt as vol regimes shift.
* Contemporaneous VRP = IV_t - RV_t uses TRAILING RV. This is a deliberate
  choice because forward RV is not observable at decision time. For the
  academic evaluation ("does the premium exist?") we use fwd_VRP, which uses
  FORWARD RV and can only be computed ex-post.

All functions take pandas Series/DataFrames and return the same — no numpy
arrays floating around, so we preserve the date index at every step.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


# Number of trading days per year. Used to annualize daily stddev of log
# returns. 252 is the industry convention; some academic papers use 260.
TRADING_DAYS_PER_YEAR: int = 252

# Window lengths.
RV_WINDOW: int = 21          # ~30 calendar days, matches VIX horizon
ZSCORE_WINDOW: int = 252     # ~1 year rolling for signal standardization
FWD_WINDOW: int = 21         # forward RV horizon for ex-post VRP evaluation


# ---------------------------------------------------------------------------
# Primitive signals.
# ---------------------------------------------------------------------------
def compute_log_returns(prices: pd.Series) -> pd.Series:
    """
    Daily log returns: r_t = ln(P_t / P_{t-1}).

    We use log (not arithmetic) returns because:
      * They are additive across time, which makes rolling-window std a
        clean estimator of diffusion-like volatility.
      * They have symmetric bounded distribution properties that match the
        Black-Scholes / Geometric Brownian Motion assumption underlying VIX.
    """
    return np.log(prices / prices.shift(1))


def compute_rv(prices: pd.Series, window: int = RV_WINDOW) -> pd.Series:
    """
    Backward-looking realized volatility, annualized.

        RV_t = std(log_ret_{t-window+1 : t}) * sqrt(252)

    `std` is the sample std (ddof=1 by default in pandas). The first
    `window` rows are NaN; that's expected and propagates through.
    """
    log_ret = compute_log_returns(prices)
    return log_ret.rolling(window=window, min_periods=window).std() * np.sqrt(
        TRADING_DAYS_PER_YEAR
    )


def compute_iv(vix: pd.Series) -> pd.Series:
    """
    Convert VIX from quoted vol points (e.g., 18.5) to a decimal (0.185).

    VIX is quoted as an annualized volatility in percentage points — so
    "VIX = 20" means 20% annualized. RV above is already in decimal terms,
    so divide by 100 to make them comparable.
    """
    return vix / 100.0


def compute_vrp(iv: pd.Series, rv: pd.Series) -> pd.Series:
    """
    Contemporaneous variance risk premium:  VRP_t = IV_t - RV_t.

    Positive VRP  => market's implied vol sits above recently-realized vol
                     (the common case; this is the "premium").
    Negative VRP  => recent realized vol exceeds what options are pricing
                     (typically during/after a vol spike while IV is still
                     catching up or has overshot on the way down).

    NOTE the trailing-RV caveat: this is the SIGNAL form of VRP, usable in
    real time. The "true" academic VRP uses forward RV (see `compute_fwd_vrp`).
    """
    return iv - rv


def zscore(series: pd.Series, window: int = ZSCORE_WINDOW) -> pd.Series:
    """
    Rolling z-score: (x_t - rolling_mean) / rolling_std.

    Using a ROLLING rather than expanding window keeps the signal adaptive
    to vol regime changes. A value of +1 means "today's VRP sits one
    standard deviation above its trailing 1-year average" — that's the
    entry threshold in Section 3.3 of the spec.
    """
    roll = series.rolling(window=window, min_periods=window)
    return (series - roll.mean()) / roll.std()


# ---------------------------------------------------------------------------
# Forward-looking (evaluation-only) quantities.
#
# These look into the future of the series, so they CANNOT be used to
# generate positions. They exist only to answer the academic question:
# "does IV systematically overestimate subsequently-realized vol?"
# ---------------------------------------------------------------------------
def compute_forward_rv(prices: pd.Series, window: int = FWD_WINDOW) -> pd.Series:
    """
    Forward-looking realized vol: the RV computed over the NEXT `window`
    trading days, stamped at date t.

    Implementation trick: compute trailing RV, then shift by -window so the
    value observed at future date (t+window) is attributed back to t. This
    is correct for "what will realize over the next N days, as of today".

    The last `window` observations are NaN — we don't know the future.
    """
    trailing_rv = compute_rv(prices, window=window)
    return trailing_rv.shift(-window)


def compute_forward_vrp(iv: pd.Series, fwd_rv: pd.Series) -> pd.Series:
    """
    Academic VRP:  fwd_VRP_t = IV_t - fwd_RV_t.

    A positive mean over the sample is the empirical evidence of the
    variance risk premium. Historically ~3-5 vol points on SPX; we'll
    confirm that in the notebook.
    """
    return iv - fwd_rv


# ---------------------------------------------------------------------------
# One-shot feature pipeline.
# ---------------------------------------------------------------------------
def build_features(raw: pd.DataFrame) -> pd.DataFrame:
    """
    Given the raw ['SPY', 'VIX'] frame from `vrp.data.fetch_data`,
    return a feature DataFrame with everything the backtest and the
    evaluation notebook need.

    Output columns (in order):
        SPY, VIX, log_ret, RV, IV, VRP, VRP_z, fwd_RV, fwd_VRP

    Row filtering: we DO NOT drop NaNs here. The early rows will have NaN
    RV (until the 21-day window fills), NaN VRP_z (until the 252-day window
    fills), and the last 21 rows will have NaN fwd_RV. Downstream consumers
    can drop as needed — the backtest uses `.dropna(subset=[...])` on only
    the columns it actually needs, preserving as much sample as possible.
    """
    # Defensive copy so we don't mutate the caller's frame.
    df = raw.copy()

    # Equity-side quantities.
    df["log_ret"] = compute_log_returns(df["SPY"])
    df["RV"] = compute_rv(df["SPY"], window=RV_WINDOW)

    # Vol-side quantity.
    df["IV"] = compute_iv(df["VIX"])

    # The signal itself and its standardized form.
    df["VRP"] = compute_vrp(df["IV"], df["RV"])
    df["VRP_z"] = zscore(df["VRP"], window=ZSCORE_WINDOW)

    # Ex-post evaluation columns.
    df["fwd_RV"] = compute_forward_rv(df["SPY"], window=FWD_WINDOW)
    df["fwd_VRP"] = compute_forward_vrp(df["IV"], df["fwd_RV"])

    return df
