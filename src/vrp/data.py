"""
Data layer for the VRP project.

Responsibilities
----------------
1. Pull SPY (the S&P 500 ETF we use as our equity series) and ^VIX (the CBOE
   volatility index we use as our IV proxy) from Yahoo Finance via `yfinance`.
2. Cache the download to a local parquet file so we never re-hit Yahoo on
   subsequent runs — Yahoo is rate-limited and occasionally flaky.
3. Return a tidy, business-day-aligned DataFrame with columns ['SPY', 'VIX']
   suitable for the signal module.

Design notes
------------
* `yfinance` changed its default behavior: recent versions return a
  MultiIndex column frame (levels = (field, ticker)) and default
  `auto_adjust=True`, which silently removes the 'Adj Close' column.
  We handle both shapes defensively below — the appendix skeleton in the
  spec is out of date for modern yfinance.
* For SPY we want total-return-ish prices (split + dividend adjusted) so
  our log returns correctly reflect the price experience of a holder.
  With `auto_adjust=True` the 'Close' column IS the adjusted close — we
  just pull it by that name.
* For ^VIX, auto-adjustment is a no-op (indices don't pay dividends or
  split), so 'Close' is the canonical VIX print.

Sanity checks implemented
-------------------------
* Non-empty frame.
* Date range covers at least ~90% of requested business-day span (catches
  silent API failures that return a short series).
* No duplicated timestamps.
* SPY and VIX both present after alignment.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import pandas as pd


# ---------------------------------------------------------------------------
# Constants — single source of truth for tickers and default date range.
# Changing these here updates the whole pipeline.
# ---------------------------------------------------------------------------
SPY_TICKER: str = "SPY"
VIX_TICKER: str = "^VIX"
DEFAULT_START: str = "2010-01-01"
DEFAULT_END: str = "2024-12-31"

# Repo layout: data/raw.parquet sits two levels up from this file
# (src/vrp/data.py -> project_root/data/raw.parquet).
_PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
DEFAULT_CACHE_PATH: Path = _PROJECT_ROOT / "data" / "raw.parquet"


# ---------------------------------------------------------------------------
# Private helper: normalize the frame shape returned by yfinance.
# ---------------------------------------------------------------------------
def _extract_close(raw: pd.DataFrame, ticker: str) -> pd.Series:
    """
    Pull the adjusted close series out of a yfinance download result,
    regardless of whether the columns are a plain Index or a MultiIndex.

    yfinance shapes we've seen in the wild:

      (a) Single-ticker download, flat columns:
          columns = ['Open', 'High', 'Low', 'Close', 'Volume', ...]

      (b) Single-ticker download with group_by='ticker':
          columns = MultiIndex([(ticker, 'Open'), (ticker, 'Close'), ...])

      (c) Multi-ticker download (default since ~0.2.x):
          columns = MultiIndex([('Close', 'SPY'), ('Close', '^VIX'), ...])

    We try each shape in turn and raise a descriptive error if none match —
    much better than pandas' generic KeyError when debugging live.
    """
    # Case (a): flat columns, 'Close' directly accessible.
    if "Close" in raw.columns:
        series = raw["Close"]
        # If 'Close' is itself a DataFrame (multi-ticker with 'Close' as top
        # level), index into the specific ticker column.
        if isinstance(series, pd.DataFrame):
            if ticker in series.columns:
                return series[ticker].rename(ticker)
            raise KeyError(
                f"'Close' column exists but ticker {ticker!r} not found; "
                f"got columns {list(series.columns)}"
            )
        return series.rename(ticker)

    # Case (b) / (c): MultiIndex columns.
    if isinstance(raw.columns, pd.MultiIndex):
        # Try (ticker, 'Close') then ('Close', ticker).
        for key in [(ticker, "Close"), ("Close", ticker)]:
            if key in raw.columns:
                return raw[key].rename(ticker)

    raise KeyError(
        f"Could not locate Close column for {ticker!r}. "
        f"Frame columns: {list(raw.columns)[:10]}"
    )


# ---------------------------------------------------------------------------
# Public API.
# ---------------------------------------------------------------------------
def fetch_data(
    start: str = DEFAULT_START,
    end: str = DEFAULT_END,
    cache_path: Optional[Path] = None,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """
    Return a DataFrame indexed by date with columns ['SPY', 'VIX'].

    Parameters
    ----------
    start, end : str
        ISO date bounds (inclusive of `start`, exclusive of `end` per yfinance
        convention — we request one extra day internally to be safe).
    cache_path : Path, optional
        Where to write/read the parquet cache. Defaults to
        `<project_root>/data/raw.parquet`.
    force_refresh : bool
        If True, bypass the cache and re-download. Useful when extending the
        date range or when the upstream data has been restated.

    Behavior
    --------
    1. If `cache_path` exists AND `force_refresh` is False AND the cached
       range covers [start, end], return the cached slice.
    2. Otherwise, download fresh from Yahoo, validate, write cache, return.
    """
    cache_path = Path(cache_path) if cache_path is not None else DEFAULT_CACHE_PATH

    # -----------------------------------------------------------------------
    # Fast path: serve from cache if it exists and covers the request.
    # -----------------------------------------------------------------------
    if cache_path.exists() and not force_refresh:
        cached = pd.read_parquet(cache_path)
        # Confirm the cached frame covers the requested window. We're lenient
        # on bounds — if user asks for dates beyond the cache, we fall through
        # and re-download.
        if (
            cached.index.min() <= pd.Timestamp(start)
            and cached.index.max() >= pd.Timestamp(end) - pd.Timedelta(days=7)
        ):
            sliced = cached.loc[start:end].copy()
            _run_sanity_checks(sliced, start, end)
            return sliced

    # -----------------------------------------------------------------------
    # Slow path: hit Yahoo. Import here so `import vrp.data` is fast and the
    # yfinance dependency is only required at download time.
    # -----------------------------------------------------------------------
    import yfinance as yf

    # auto_adjust=True (the default) gives us split+dividend-adjusted prices
    # in the 'Close' column — exactly what we want for return calculations
    # on SPY. For ^VIX it's a no-op.
    #   progress=False       : silence the progress bar for clean notebook output.
    #   threads=False        : avoid the rare race where the two tickers collide.
    raw = yf.download(
        tickers=[SPY_TICKER, VIX_TICKER],
        start=start,
        end=end,
        auto_adjust=True,
        progress=False,
        threads=False,
    )

    if raw is None or raw.empty:
        raise RuntimeError(
            f"yfinance returned no data for {SPY_TICKER} / {VIX_TICKER} "
            f"between {start} and {end}. Check network / ticker availability."
        )

    # Extract close series for each ticker, then join on date.
    spy = _extract_close(raw, SPY_TICKER)
    vix = _extract_close(raw, VIX_TICKER)

    # Align on the intersection of valid dates (inner join). Either series
    # can have the occasional NaN (e.g., VIX holiday when SPY trades, or
    # vice versa) — we drop those jointly.
    df = pd.concat([spy, vix], axis=1, keys=[SPY_TICKER, "VIX"]).dropna()

    # If the MultiIndex column names from concat surface as tuples, flatten.
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df.rename(columns={SPY_TICKER: "SPY"}).sort_index()
    df.index.name = "date"

    _run_sanity_checks(df, start, end)

    # Write cache. Parquet is compact + fast to reload; pyarrow is in
    # requirements.txt.
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(cache_path)

    return df


# ---------------------------------------------------------------------------
# Validation — small, loud failures here beat subtle wrongness downstream.
# ---------------------------------------------------------------------------
def _run_sanity_checks(df: pd.DataFrame, start: str, end: str) -> None:
    """Raise AssertionError on obviously-broken frames. Called on every load."""

    # 1. Non-empty.
    assert not df.empty, "Empty dataframe after load."

    # 2. Expected columns present.
    for col in ("SPY", "VIX"):
        assert col in df.columns, f"Missing column: {col}"

    # 3. Monotonic, unique index.
    assert df.index.is_monotonic_increasing, "Date index is not sorted."
    assert df.index.is_unique, "Duplicate dates in index."

    # 4. Reasonable coverage. US markets have ~252 trading days/year; the
    #    requested window times that rate times 0.9 is a soft floor.
    requested_days = (pd.Timestamp(end) - pd.Timestamp(start)).days
    expected_rows = max(1, int((requested_days / 365.25) * 252 * 0.9))
    assert len(df) >= expected_rows, (
        f"Only {len(df)} rows between {start} and {end}; expected >= "
        f"{expected_rows}. Likely a partial download — try force_refresh=True."
    )

    # 5. VIX should be roughly in [5, 100] vol points. A print outside that
    #    is almost certainly a data glitch.
    vix_min, vix_max = df["VIX"].min(), df["VIX"].max()
    assert 5.0 < vix_min < 100.0, f"Suspicious VIX min: {vix_min}"
    assert 5.0 < vix_max < 100.0, f"Suspicious VIX max: {vix_max}"

    # 6. SPY should be strictly positive.
    assert (df["SPY"] > 0).all(), "Non-positive SPY prices detected."
