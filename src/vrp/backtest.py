"""
Backtest engine for the VRP signal study.

Trading rule (per Section 3.3 of the handoff spec)
--------------------------------------------------
At end-of-day t we observe VRP_z_t and VIX_t. We form `signal_t`:

    if VIX_t >= vix_cap                            -> position = 0   (regime filter)
    elif VRP_z_t >  z_entry and VIX_t < vix_cap    -> position = -1  (short vol)
    elif VRP_z_t < -z_exit                         -> position =  0  (flat)
    else                                            -> carry previous position

The regime filter is the "tail-risk kill switch" — don't short vol when
VIX is already elevated. With defaults (vix_cap=30) that kicks in for the
most stressed days, e.g. Aug 2015, Feb 2018, Mar-Apr 2020, and again on
spike days in 2022.

Execution lag (Section 3.4)
---------------------------
The decision is made at t's close. We cannot transact until t+1's open, so
the position we HOLD on day t+1 pays off on day (t+1)'s return. In code
that's a single `.shift(1)` on the position series before multiplying by
the return series. This is the #1 source of look-ahead bugs in naive
backtests, so it is annotated loudly below.

P&L proxy (Section 3.4)
-----------------------
    daily_pnl_t = position_{t-1} * ( -VIX_pct_change_t )

This is a SIGNAL-QUALITY proxy, not a tradable return — VIX itself is an
index, not a tradable instrument. A real short-vol position would use VIX
futures or VXX (with roll costs) or listed SPX options (with delta
hedging, theta-gamma attribution, margin, etc.). Those layers are Phase 2.

All of this is stated plainly in the README so nobody — especially an
interviewer — is misled.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Defaults from the spec. Exposed as keyword args so the notebook can do
# sensitivity analysis without editing the module.
# ---------------------------------------------------------------------------
DEFAULT_Z_ENTRY: float = 1.0        # go short vol when VRP_z crosses above this
DEFAULT_Z_EXIT: float  = 0.5        # flatten when VRP_z drops below -z_exit
DEFAULT_VIX_CAP: float = 30.0       # kill switch: flat when VIX >= this

TRADING_DAYS_PER_YEAR: int = 252    # for annualizing Sharpe


# ---------------------------------------------------------------------------
# Core: turn the feature frame into a position series.
# ---------------------------------------------------------------------------
def generate_positions(
    features: pd.DataFrame,
    z_entry: float = DEFAULT_Z_ENTRY,
    z_exit: float = DEFAULT_Z_EXIT,
    vix_cap: float = DEFAULT_VIX_CAP,
) -> pd.Series:
    """
    Stateful rule: carry yesterday's position unless a signal fires.

    Returns
    -------
    pd.Series of {0, -1}, indexed to `features.index`, named 'position'.

    A position of -1 means "short vol, sized to 1 unit". We don't vary size
    in Phase 1 — that's vol-targeting / Kelly-style sizing, which the
    limitations section flags as Phase 2.
    """
    # Pull the two driver columns and the VIX level.
    vrp_z = features["VRP_z"]
    vix   = features["VIX"]

    # We iterate in Python because the rule is path-dependent (it uses the
    # previous position). For a Phase 1 frame of ~3,800 rows this is a
    # non-issue; for larger datasets we'd vectorize with numpy.where plus a
    # forward-fill trick.
    positions = np.zeros(len(features), dtype=np.int8)
    prev = 0

    for i, (z, v) in enumerate(zip(vrp_z.values, vix.values)):
        # --- Regime kill switch: overrides everything. ---
        if np.isfinite(v) and v >= vix_cap:
            pos = 0

        # --- Signal not yet available (warm-up of the z-score). Stay flat. ---
        elif not np.isfinite(z):
            pos = 0

        # --- Entry: VRP rich AND VIX is calm enough. ---
        elif z > z_entry and v < vix_cap:
            pos = -1

        # --- Exit: VRP has cheapened below -z_exit. ---
        elif z < -z_exit:
            pos = 0

        # --- Otherwise: carry previous position. ---
        else:
            pos = prev

        positions[i] = pos
        prev = pos

    return pd.Series(positions, index=features.index, name="position", dtype=np.int8)


# ---------------------------------------------------------------------------
# Simulate P&L with the 1-day execution lag.
# ---------------------------------------------------------------------------
def simulate_pnl(
    features: pd.DataFrame,
    positions: pd.Series,
) -> pd.DataFrame:
    """
    Construct the day-by-day P&L of the signal-quality proxy strategy.

    Steps
    -----
    1. Compute `vix_ret` = VIX.pct_change(). The short-vol P&L proxy is
       `-vix_ret` times the position (which itself is -1 when short).
       So a -1 position on a day VIX falls 3% pays +3%.
    2. Lag the position series by 1 day so the decision at close(t) only
       affects the return on day t+1. This is the ONLY place where the
       look-ahead bug would sneak in — handled here and nowhere else.
    3. Build an output frame with position, lagged position, vix_ret,
       pnl, equity (cumulative gross P&L), and drawdown.

    Returns
    -------
    pd.DataFrame with columns:
        position       : signal-day position (for diagnostics / trade counting)
        position_eff   : position actually in force ON THIS DAY (shifted)
        vix_ret        : daily percent change in VIX
        pnl            : daily P&L of the proxy (decimal, e.g. 0.012 = 1.2%)
        equity         : cumulative sum of pnl (arithmetic, not compounded —
                         matches how Sharpe is conventionally quoted on
                         absolute-return strategies)
        drawdown       : current equity - running_max(equity), always <= 0
    """
    vix_ret = features["VIX"].pct_change()

    # *** The execution-lag line. *** Decision at close_t -> held from t+1.
    position_eff = positions.shift(1).fillna(0).astype(np.int8)

    # ---- Sign convention for the short-vol P&L proxy ----
    # `position` is encoded as {-1, 0}, where -1 means "short vol today".
    # Economics: a short-vol holder LOSES when VIX rises, GAINS when VIX falls.
    # So for position == -1 we want: pnl = -vix_ret.
    # The clean one-line form that gives the correct sign for any position
    # value (including a hypothetical +1 "long vol") is:
    #
    #     pnl = position * vix_ret
    #
    # Verify: position=-1, vix_ret=+0.10 -> pnl = -0.10  (short vol loses, ✓)
    #         position=-1, vix_ret=-0.10 -> pnl = +0.10  (short vol wins,  ✓)
    #         position= 0, vix_ret= anything -> pnl = 0   (flat,            ✓)
    #
    # The spec wrote `position * (-vix_ret)` which, combined with position=-1,
    # double-negates and produces the wrong sign on vol spikes. We use the
    # economically correct form here; this is called out in the README
    # limitations section.
    pnl = position_eff * vix_ret

    # Cumulative equity curve (arithmetic; see docstring).
    equity = pnl.fillna(0).cumsum()

    # Drawdown = distance below the running max of the equity curve.
    drawdown = equity - equity.cummax()

    out = pd.DataFrame(
        {
            "position": positions,
            "position_eff": position_eff,
            "vix_ret": vix_ret,
            "pnl": pnl,
            "equity": equity,
            "drawdown": drawdown,
        }
    )
    return out


# ---------------------------------------------------------------------------
# Metrics.
# ---------------------------------------------------------------------------
@dataclass
class BacktestMetrics:
    """Container for the headline numbers we'll print and drop in the README."""

    total_return: float           # cumulative arithmetic return of the proxy
    annualized_return: float      # total_return / years
    annualized_vol: float         # std(pnl) * sqrt(252)
    sharpe: float                 # mean(pnl) / std(pnl) * sqrt(252)
    max_drawdown: float           # most negative value of `drawdown`
    hit_rate: float               # fraction of in-position days with pnl > 0
    n_trades: int                 # number of 0 -> -1 transitions
    avg_holding_days: float       # average length (in days) of a -1 run
    pct_time_in_market: float     # fraction of days where position_eff != 0
    info_coefficient: float       # Pearson corr(VRP_z, -fwd_vix_chg_21d)

    def to_series(self) -> pd.Series:
        """Flatten to a pandas Series for clean printing / notebook tables."""
        return pd.Series(
            {
                "Total return":          f"{self.total_return:.2%}",
                "Annualized return":     f"{self.annualized_return:.2%}",
                "Annualized vol":        f"{self.annualized_vol:.2%}",
                "Sharpe ratio":          f"{self.sharpe:.2f}",
                "Max drawdown":          f"{self.max_drawdown:.2%}",
                "Hit rate (in-market)":  f"{self.hit_rate:.2%}",
                "Number of trades":      f"{self.n_trades}",
                "Avg holding (days)":    f"{self.avg_holding_days:.1f}",
                "% time in market":      f"{self.pct_time_in_market:.2%}",
                "Info coefficient":      f"{self.info_coefficient:.3f}",
            }
        )


def compute_metrics(
    features: pd.DataFrame,
    sim: pd.DataFrame,
) -> BacktestMetrics:
    """
    Compute the evaluation metrics listed in Section 3.5 of the spec.

    Drops NaN rows from `pnl` before computing Sharpe/vol so the warm-up
    period of the z-score (first ~252 days) doesn't bias the stats.
    """
    pnl = sim["pnl"].dropna()
    pos_eff = sim["position_eff"].reindex(pnl.index).fillna(0).astype(int)

    # ----- Returns & risk -----
    total_return = pnl.sum()  # arithmetic total
    years = len(pnl) / TRADING_DAYS_PER_YEAR
    ann_return = total_return / years if years > 0 else np.nan

    daily_std = pnl.std()
    ann_vol = daily_std * np.sqrt(TRADING_DAYS_PER_YEAR) if daily_std > 0 else np.nan
    sharpe = (
        pnl.mean() / daily_std * np.sqrt(TRADING_DAYS_PER_YEAR)
        if daily_std > 0
        else np.nan
    )

    max_dd = sim["drawdown"].min()

    # ----- Hit rate: only count days when we were actually in a position. -----
    in_market = pos_eff != 0
    if in_market.any():
        hit_rate = (pnl[in_market] > 0).mean()
    else:
        hit_rate = np.nan

    pct_time = in_market.mean()

    # ----- Trade counting: a "trade" = transition from 0 to -1. -----
    # diff() == -1 catches the flat -> short edge; shift to align with the
    # entry date.
    diffs = sim["position"].fillna(0).astype(int).diff()
    n_trades = int((diffs == -1).sum())

    # ----- Average holding period: run-length of consecutive -1 days. -----
    pos_full = sim["position"].fillna(0).astype(int).values
    runs = []
    cur = 0
    for p in pos_full:
        if p == -1:
            cur += 1
        else:
            if cur > 0:
                runs.append(cur)
            cur = 0
    if cur > 0:
        runs.append(cur)
    avg_hold = float(np.mean(runs)) if runs else 0.0

    # ----- Information coefficient (Section 3.5). -----
    # Correlate VRP_z_t with the forward 21-day change in (-VIX), i.e.
    # the future direction of VIX (negative because falling VIX = positive
    # short-vol P&L). A positive IC says "high VRP_z predicts VIX will fall
    # over the next month", which is the economic content of VRP.
    fwd_vix_chg = features["VIX"].pct_change(21).shift(-21)  # VIX return over next 21d
    ic_frame = pd.concat(
        [features["VRP_z"], -fwd_vix_chg], axis=1, keys=["VRP_z", "neg_fwd_vix_chg"]
    ).dropna()
    if len(ic_frame) > 30:
        ic = ic_frame["VRP_z"].corr(ic_frame["neg_fwd_vix_chg"])
    else:
        ic = np.nan

    return BacktestMetrics(
        total_return=total_return,
        annualized_return=ann_return,
        annualized_vol=ann_vol,
        sharpe=sharpe,
        max_drawdown=max_dd,
        hit_rate=hit_rate,
        n_trades=n_trades,
        avg_holding_days=avg_hold,
        pct_time_in_market=pct_time,
        info_coefficient=ic,
    )


# ---------------------------------------------------------------------------
# Convenience wrapper for the notebook.
# ---------------------------------------------------------------------------
def run_backtest(
    features: pd.DataFrame,
    z_entry: float = DEFAULT_Z_ENTRY,
    z_exit: float = DEFAULT_Z_EXIT,
    vix_cap: float = DEFAULT_VIX_CAP,
) -> tuple[pd.DataFrame, BacktestMetrics]:
    """
    One-call pipeline: features -> positions -> P&L -> metrics.

    Returns
    -------
    (sim_frame, metrics)
        sim_frame  : per-day DataFrame with position / pnl / equity / drawdown
        metrics    : BacktestMetrics dataclass with headline numbers
    """
    positions = generate_positions(features, z_entry=z_entry, z_exit=z_exit, vix_cap=vix_cap)
    sim = simulate_pnl(features, positions)
    metrics = compute_metrics(features, sim)
    return sim, metrics
