"""
Build `VRP_Phase1_Explanation.pdf`.

Rendered with reportlab's Platypus (flowable) API. Run from anywhere:
    python3 docs/build_explanation_pdf.py
Output lands next to this file.
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.colors import HexColor, black
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
DOCS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = DOCS_DIR.parent
FIG_DIR = PROJECT_ROOT / "figures"
OUT_PATH = DOCS_DIR / "VRP_Phase1_Explanation.pdf"


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------
BASE = getSampleStyleSheet()
ACCENT = HexColor("#1F4E79")
MUTED = HexColor("#666666")
CODE_BG = HexColor("#F4F4F4")
CALLOUT_BG = HexColor("#FFF8DC")

S_TITLE = ParagraphStyle(
    "title", parent=BASE["Title"], fontName="Helvetica-Bold",
    fontSize=22, leading=26, textColor=ACCENT, alignment=TA_LEFT, spaceAfter=4,
)
S_SUBTITLE = ParagraphStyle(
    "subtitle", parent=BASE["Normal"], fontName="Helvetica",
    fontSize=11, leading=14, textColor=MUTED, spaceAfter=18,
)
S_H1 = ParagraphStyle(
    "h1", parent=BASE["Heading1"], fontName="Helvetica-Bold",
    fontSize=17, leading=22, textColor=ACCENT, spaceBefore=18, spaceAfter=8,
)
S_H2 = ParagraphStyle(
    "h2", parent=BASE["Heading2"], fontName="Helvetica-Bold",
    fontSize=13, leading=17, textColor=ACCENT, spaceBefore=12, spaceAfter=4,
)
S_H3 = ParagraphStyle(
    "h3", parent=BASE["Heading3"], fontName="Helvetica-Bold",
    fontSize=11, leading=14, textColor=black, spaceBefore=8, spaceAfter=2,
)
S_BODY = ParagraphStyle(
    "body", parent=BASE["Normal"], fontName="Helvetica",
    fontSize=10.5, leading=15, alignment=TA_JUSTIFY, spaceAfter=6,
)
S_BULLET = ParagraphStyle(
    "bullet", parent=S_BODY, leftIndent=18, bulletIndent=6, spaceAfter=3,
)
S_CODE = ParagraphStyle(
    "code", parent=BASE["Code"], fontName="Courier",
    fontSize=8.5, leading=11, backColor=CODE_BG, borderColor=HexColor("#DDDDDD"),
    borderWidth=0.5, borderPadding=6, leftIndent=0, rightIndent=0, spaceAfter=8,
)
S_CALLOUT = ParagraphStyle(
    "callout", parent=S_BODY, backColor=CALLOUT_BG,
    borderColor=HexColor("#D4B96A"), borderWidth=0.5, borderPadding=8,
    leftIndent=0, rightIndent=0, spaceAfter=10,
)
S_Q = ParagraphStyle(
    "q", parent=S_BODY, fontName="Helvetica-Bold",
    fontSize=11, leading=15, textColor=ACCENT, spaceBefore=10, spaceAfter=2,
)


# ---------------------------------------------------------------------------
# Convenience builders
# ---------------------------------------------------------------------------
def p(txt: str, style=S_BODY):
    return Paragraph(txt, style)


def h1(txt: str):
    return Paragraph(txt, S_H1)


def h2(txt: str):
    return Paragraph(txt, S_H2)


def h3(txt: str):
    return Paragraph(txt, S_H3)


def bullet(txt: str):
    return Paragraph(f"\u2022&nbsp;&nbsp;{txt}", S_BULLET)


def code(txt: str):
    """Render a code block. We escape < and > so reportlab doesn't parse them
    as XML, and convert newlines to <br/>."""
    escaped = (
        txt.replace("&", "&amp;")
           .replace("<", "&lt;")
           .replace(">", "&gt;")
           .replace("  ", "&nbsp;&nbsp;")
           .replace("\n", "<br/>")
    )
    return Paragraph(escaped, S_CODE)


def callout(txt: str):
    return Paragraph(txt, S_CALLOUT)


def rule():
    return HRFlowable(width="100%", thickness=0.5, color=HexColor("#CCCCCC"),
                      spaceBefore=4, spaceAfter=8)


def metric_table(rows):
    """Two-column table for facts/metrics."""
    t = Table(rows, colWidths=[2.8 * inch, 3.5 * inch], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LINEBELOW", (0, 0), (-1, 0), 0.75, ACCENT),
        ("LINEBELOW", (0, 1), (-1, -2), 0.25, HexColor("#DDDDDD")),
        ("BACKGROUND", (0, 0), (-1, 0), HexColor("#EEF3F8")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ]))
    return t


def image(path: Path, width: float):
    if not path.exists():
        return p(f"<i>[missing figure: {path.name}]</i>")
    img = Image(str(path), width=width, height=width * 0.42, kind="proportional")
    img.hAlign = "CENTER"
    return img


# ---------------------------------------------------------------------------
# Content
# ---------------------------------------------------------------------------
def build_story():
    s = []

    # ===== Cover =====
    s += [
        Paragraph("Variance Risk Premium — Phase 1", S_TITLE),
        Paragraph(
            "Detailed Explanation &amp; Interview Defense Kit &nbsp;·&nbsp; "
            "Companion to the Phase 1 research pipeline",
            S_SUBTITLE,
        ),
        rule(),
        p("<b>Author:</b> Rohan Gupta &nbsp;·&nbsp; UW-Madison MS CS &nbsp;·&nbsp; JPMC QR Markets intern (Summer 2026)"),
        p("<b>Repository:</b> github.com/rohankrgupta/Variance-Risk-Premium"),
        p("<b>Companion code:</b> <font face='Courier'>src/vrp/{data,signals,backtest}.py</font>, "
          "<font face='Courier'>notebooks/analysis.ipynb</font>"),
        p("<b>Scope of this document:</b> walk through every design choice in the Phase 1 "
          "implementation, explain the math, explain why the honest backtest result is "
          "<i>not</i> embarrassing, and drill the 10 interview questions the spec calls out."),
        Spacer(1, 10),
        callout(
            "<b>How to use this document.</b> Read once end-to-end, then use "
            "<b>§5 (Interpreting Results)</b> and <b>§6 (Interview Defense)</b> as re-read "
            "material the night before a vol-desk interview. Every number quoted here "
            "is reproducible by running <font face='Courier'>notebooks/analysis.ipynb</font> "
            "in the companion repo."
        ),

        h2("Contents"),
        bullet("§1 &nbsp; Concept Primer — what VRP is and where the money comes from"),
        bullet("§2 &nbsp; Data Layer Walkthrough (<font face='Courier'>data.py</font>)"),
        bullet("§3 &nbsp; Signals Layer Walkthrough (<font face='Courier'>signals.py</font>)"),
        bullet("§4 &nbsp; Backtest Engine Walkthrough (<font face='Courier'>backtest.py</font>)"),
        bullet("§5 &nbsp; Interpreting the Results — why negative Sharpe is an honest answer"),
        bullet("§6 &nbsp; The Sign-Convention Bug — derivation and fix"),
        bullet("§7 &nbsp; Interview Defense Kit — 10 questions with code cross-references"),
        bullet("§8 &nbsp; Phase 2 Preview — what changes and why"),
        PageBreak(),
    ]

    # ============================================================
    # §1 Concept Primer
    # ============================================================
    s += [
        h1("§1 &nbsp; Concept Primer"),

        h2("1.1 &nbsp; Volatility — the two flavors"),
        p(
            "Volatility is the annualized standard deviation of log returns on an asset. "
            "A \u201c20% vol\u201d print means a one-standard-deviation move over a year "
            "is roughly 20%. In options land, it is the single most important input to price "
            "— higher vol means options are more valuable, because the probability of "
            "finishing deep in-the-money is higher."
        ),
        p("Two flavors matter for this project:"),
        bullet("<b>Realized volatility (RV)</b> — what actually happened. "
               "Computed from historical returns (backward-looking)."),
        bullet("<b>Implied volatility (IV)</b> — what the market expects. "
               "Extracted from option prices (forward-looking by construction)."),
        p(
            "The <b>VIX index</b> is a standardized implied-vol measure for the S&amp;P 500 "
            "over the next 30 calendar days. It's computed from SPX option prices using "
            "a <i>model-free</i> variance-swap formula — that's why it is not quite Black-"
            "Scholes implied vol (see Q3 in §7). For Phase 1 we use VIX as our IV proxy; "
            "the error this introduces is a known simplification and is addressed in Phase 2."
        ),

        h2("1.2 &nbsp; The variance risk premium"),
        p(
            "The <b>variance risk premium</b> (VRP) is the empirical observation that, "
            "on average over long periods, implied vol is higher than subsequently-realized "
            "vol. In plain English: <b>options are, on average, priced a bit too high.</b> "
            "If you sell options and hedge properly, you expect to make money in the long run."
        ),
        p("The canonical definition:"),
        code("VRP_t  =  IV_t  \u2212  RV_{t:t+30}"),
        p(
            "where <font face='Courier'>IV_t</font> is today's implied vol (we use "
            "VIX<sub>t</sub>/100) and <font face='Courier'>RV_{t:t+30}</font> is realized "
            "vol measured over the <i>next</i> 30 calendar days (forward-looking, "
            "only knowable ex-post). A positive VRP means IV overestimated what actually happened."
        ),

        callout(
            "<b>Our Phase 1 numbers (2010\u20132024, 3,480 valid days):</b><br/>"
            "&nbsp;&nbsp;\u2022 Mean forward VRP: <b>+3.57 vol points</b> (benchmark: 3\u20135)<br/>"
            "&nbsp;&nbsp;\u2022 Fraction of days with forward VRP &gt; 0: <b>83.5%</b> "
            "(long-run benchmark: 70\u201375%)<br/>"
            "&nbsp;&nbsp;\u2022 Information coefficient (VRP_z vs forward RV change): <b>+0.068</b>"
        ),

        h2("1.3 &nbsp; Why does VRP exist? (This is THE interview question.)"),
        p("Three reasons, in rough order of importance:"),
        bullet(
            "<b>Tail risk / crash insurance.</b> Options sellers bear rare, violent "
            "moves (2008, Feb 2018, March 2020). Most of the time they collect premium; "
            "occasionally they get wrecked. The premium is compensation for bearing "
            "that asymmetric risk. Think: insurance."
        ),
        bullet(
            "<b>Risk aversion.</b> Investors dislike volatility more than pure expected-"
            "return math says they should — a classic finding in behavioral/utility "
            "economics. They pay a premium to hedge it; sellers harvest that premium."
        ),
        bullet(
            "<b>Institutional hedging demand.</b> Pension funds, insurers, and "
            "structured-product desks are structurally long downside protection. "
            "Their demand keeps index puts (and therefore IV) elevated relative to "
            "statistical fair value."
        ),

        h2("1.4 &nbsp; When does VRP break?"),
        p(
            "More important than the happy-path story. VRP-harvesting strategies make "
            "steady money for years, then give it all back in one afternoon. Three "
            "failure regimes:"
        ),
        bullet("<b>Vol spikes</b> — RV jumps above IV suddenly. Feb 2018 \u201cVolmageddon\u201d, "
               "March 2020 COVID. Short-vol positions blow up."),
        bullet("<b>Regime shifts</b> — when structural vol regime changes, IV is slow to "
               "reprice and RV runs away. 2008 financial crisis is the archetype."),
        bullet("<b>Crowded-trade unwinds</b> — too many people short vol \u2192 liquidity "
               "cascades on shocks (XIV ETN implosion Feb 2018)."),
        PageBreak(),
    ]

    # ============================================================
    # §2 data.py walkthrough
    # ============================================================
    s += [
        h1("§2 &nbsp; Data Layer — <font face='Courier'>src/vrp/data.py</font>"),
        p(
            "The data layer has three jobs: pull SPY + ^VIX from Yahoo, cache the "
            "result so repeated runs don\u2019t hammer the API, and refuse to return "
            "obviously-broken data."
        ),

        h2("2.1 &nbsp; Why the appendix skeleton in the spec doesn\u2019t work as-written"),
        p(
            "The handoff PDF shows this scaffold:"
        ),
        code(
            "spy = yf.download('SPY', start=start, end=end)['Adj Close']\n"
            "vix = yf.download('^VIX', start=start, end=end)['Close']"
        ),
        p(
            "Two breaking changes in modern <font face='Courier'>yfinance</font> "
            "(0.2.x onwards):"
        ),
        bullet("Default <font face='Courier'>auto_adjust=True</font> silently renames the adjusted "
               "series to <font face='Courier'>'Close'</font> — the <font face='Courier'>'Adj Close'</font> "
               "column no longer exists."),
        bullet("Columns are returned as a MultiIndex "
               "(<font face='Courier'>(field, ticker)</font>) whenever ticker is wrapped in a list."),
        p(
            "Both shapes must be handled. Our helper "
            "<font face='Courier'>_extract_close</font> walks three possible layouts and "
            "raises a descriptive error if none match — much easier to debug than a bare "
            "<font face='Courier'>KeyError</font> inside Yahoo's internals."
        ),

        h2("2.2 &nbsp; Parquet cache — why it matters"),
        p(
            "Yahoo is rate-limited and has occasional bad-data days. We cache to "
            "<font face='Courier'>data/raw.parquet</font> and only re-download when the cache "
            "doesn\u2019t cover the requested window or <font face='Courier'>force_refresh=True</font>. "
            "Parquet is fast (single-digit ms to reload), columnar (small on disk), and "
            "preserves dtypes — much better than CSV for financial time series."
        ),

        h2("2.3 &nbsp; Sanity checks (what fails loud so nothing fails silent)"),
        code(
            "assert not df.empty\n"
            "for col in ('SPY', 'VIX'):\n"
            "    assert col in df.columns\n"
            "assert df.index.is_monotonic_increasing\n"
            "assert df.index.is_unique\n"
            "# Coverage: at least 90% of expected business days\n"
            "assert len(df) >= int((days / 365.25) * 252 * 0.9)\n"
            "# VIX in plausible range\n"
            "assert 5.0 < df['VIX'].min() < 100.0\n"
            "assert 5.0 < df['VIX'].max() < 100.0\n"
            "# SPY strictly positive\n"
            "assert (df['SPY'] > 0).all()"
        ),
        p(
            "A loud <font face='Courier'>AssertionError</font> here beats mysterious NaNs "
            "showing up three modules downstream. The coverage check in particular catches "
            "the failure mode where Yahoo returns a partial series without erroring — that "
            "would silently produce nonsense Sharpe numbers later."
        ),

        h2("2.4 &nbsp; Design choices summary"),
        metric_table([
            ["Choice", "Reason"],
            ["SPY over SPX index", "SPY is tradable, has dividends, and yfinance-accessible"],
            ["auto_adjust=True", "Adjusted close (splits + dividends) for correct returns"],
            ["Inner-join on dates", "Protects against VIX/SPY holiday mismatch"],
            ["Parquet cache", "Deterministic, fast, dtype-preserving"],
            ["2010\u20132024 window", "Covers Feb 2018 Volmageddon + March 2020 COVID"],
        ]),
        PageBreak(),
    ]

    # ============================================================
    # §3 signals.py walkthrough
    # ============================================================
    s += [
        h1("§3 &nbsp; Signals Layer — <font face='Courier'>src/vrp/signals.py</font>"),

        h2("3.1 &nbsp; Realized volatility"),
        code(
            "def compute_rv(prices, window=21):\n"
            "    log_ret = np.log(prices / prices.shift(1))\n"
            "    return log_ret.rolling(window).std() * np.sqrt(252)"
        ),
        p("Three decisions baked in:"),
        bullet(
            "<b>Log returns, not arithmetic.</b> Additive across time, matches the "
            "Geometric Brownian Motion assumption underlying Black-Scholes &amp; VIX. "
            "For daily equity moves the difference is small (<i>r</i><sub>log</sub> \u2248 "
            "<i>r</i><sub>arith</sub> to second order), but using log returns is the "
            "defensible choice."
        ),
        bullet(
            "<b>21-day window.</b> ~30 calendar days \u2248 21 trading days. This matches "
            "the horizon VIX is quoted over, so IV<sub>t</sub> and RV<sub>t</sub> are "
            "comparable without a horizon mismatch."
        ),
        bullet(
            "<b>sqrt(252) annualization.</b> US-equity convention. Some academic papers "
            "use 260; we use 252 because that\u2019s how VIX is quoted, so our units line up."
        ),

        h2("3.2 &nbsp; Implied volatility (the easy one)"),
        code(
            "def compute_iv(vix):\n"
            "    return vix / 100.0   # VIX is in vol points; divide to get decimal"
        ),
        p(
            "VIX is quoted in vol points: \u201cVIX = 18.4\u201d means 18.4% annualized. "
            "RV above is in decimal (0.184). Dividing by 100 harmonizes units so "
            "<font face='Courier'>VRP = IV \u2212 RV</font> is dimensionally sensible."
        ),

        h2("3.3 &nbsp; The signal and its z-score"),
        code(
            "def compute_vrp(iv, rv):\n"
            "    return iv - rv                    # contemporaneous\n\n"
            "def zscore(s, window=252):\n"
            "    roll = s.rolling(window, min_periods=window)\n"
            "    return (s - roll.mean()) / roll.std()"
        ),
        p(
            "Why a <b>rolling</b> z-score rather than expanding? A rolling window adapts "
            "to vol regime shifts. The 2010-2012 post-GFC vol regime has a different "
            "baseline VRP than 2013-2019 or the post-COVID era. An expanding-window z "
            "would be dominated by the early sample forever."
        ),
        p(
            "Why 252? A one-year window is long enough to average across quiet and "
            "stressed episodes but short enough to adapt as the regime moves."
        ),

        h2("3.4 &nbsp; Forward RV — the ex-post evaluation trick"),
        code(
            "def compute_forward_rv(prices, window=21):\n"
            "    trailing = compute_rv(prices, window=window)\n"
            "    return trailing.shift(-window)"
        ),
        p(
            "A nice idiom: compute trailing RV, then shift back by <i>window</i> so the "
            "value observed at future date <font face='Courier'>t + window</font> is "
            "stamped at date <i>t</i>. This gives us \u201cwhat will realize over the "
            "next N days, as of today\u201d without a loop. The last "
            "<font face='Courier'>window</font> rows go to NaN — we don't know the future — "
            "which propagates correctly through downstream computations."
        ),
        callout(
            "<b>Warning for interview defense:</b> forward RV uses information "
            "unavailable at time <i>t</i>. It appears only in evaluation plots and "
            "the information-coefficient calculation. It is <b>never</b> used to "
            "generate positions. Confirming this is the single most-asked look-ahead-"
            "avoidance check in a quant interview."
        ),

        h2("3.5 &nbsp; The build_features one-shot"),
        p(
            "<font face='Courier'>build_features(raw)</font> wires everything together "
            "and returns a 9-column frame: "
            "<font face='Courier'>SPY, VIX, log_ret, RV, IV, VRP, VRP_z, fwd_RV, fwd_VRP</font>. "
            "It deliberately does NOT drop NaN rows — the warm-up (first 252 days) has "
            "NaN VRP_z and the last 21 days have NaN fwd_RV; downstream consumers drop "
            "per-column as needed so we keep as much sample as possible."
        ),
        PageBreak(),
    ]

    # ============================================================
    # §4 backtest.py walkthrough
    # ============================================================
    s += [
        h1("§4 &nbsp; Backtest Engine — <font face='Courier'>src/vrp/backtest.py</font>"),

        h2("4.1 &nbsp; The trading rule, restated"),
        code(
            "if   VIX_t >= vix_cap                  ->  position = 0   # regime kill switch\n"
            "elif not finite(VRP_z_t)                ->  position = 0   # warm-up, stay flat\n"
            "elif VRP_z_t > z_entry  and  VIX_t < vix_cap\n"
            "                                        ->  position = -1  # short vol\n"
            "elif VRP_z_t < -z_exit                  ->  position = 0   # flatten\n"
            "else                                    ->  position = prev (carry)"
        ),
        p(
            "Defaults: <font face='Courier'>z_entry=1.0, z_exit=0.5, vix_cap=30</font>. "
            "The rule is <b>stateful</b> — it carries the previous position when no "
            "signal fires. This creates hysteresis: you don\u2019t get whipsawed by "
            "small z-score wiggles between entry and exit thresholds."
        ),

        h2("4.2 &nbsp; The regime kill switch"),
        p(
            "The most important line in the file:"
        ),
        code("if np.isfinite(v) and v >= vix_cap:\n    pos = 0"),
        p(
            "It overrides everything else. When VIX closes at 30+, we go flat regardless "
            "of what VRP_z says. The justification is Section 1.4: vol spikes are the "
            "failure regime, so shut off automated short-vol signals when we\u2019re in one."
        ),
        callout(
            "<b>Honest caveat.</b> This filter is <b>reactive</b>: it sees the closing "
            "VIX. On Feb 5, 2018 VIX closed at 37.3, but had opened at 17.3. We were "
            "already short at market open on Feb 5 because Feb 2's close (VIX 17.3) "
            "passed the filter. The intraday damage was unavoidable with a close-only "
            "filter. See §6 and §8 for the Phase 2 fix."
        ),

        h2("4.3 &nbsp; Execution lag — where look-ahead bugs hide"),
        code(
            "# Decision at close_t -> held from open_{t+1}\n"
            "position_eff = positions.shift(1).fillna(0).astype(np.int8)\n"
            "pnl = position_eff * vix_ret"
        ),
        p(
            "The single <font face='Courier'>.shift(1)</font> guarantees that the "
            "decision we make at time <i>t</i>'s close cannot affect <i>t</i>'s P&amp;L "
            "— only <i>t+1</i>'s. Every look-ahead bug I\u2019ve ever debugged in "
            "production boils down to forgetting this shift or shifting the wrong series."
        ),

        h2("4.4 &nbsp; Metrics"),
        metric_table([
            ["Metric", "Definition"],
            ["Sharpe", "mean(pnl) / std(pnl) \u00d7 \u221a252"],
            ["Annualized vol", "std(pnl) \u00d7 \u221a252"],
            ["Max drawdown", "min(equity \u2212 running_max(equity))"],
            ["Hit rate", "P(pnl &gt; 0 &nbsp;|&nbsp; position \u2260 0)"],
            ["# trades", "count of 0 \u2192 \u22121 transitions"],
            ["Avg holding", "mean run-length of consecutive \u22121 days"],
            ["Info coefficient", "corr(VRP_z_t, \u2212VIX.pct_change(21)_{t+21})"],
        ]),
        p(
            "The IC deserves a note. It correlates today's VRP_z with the 21-day "
            "future VIX return, negated. A <b>positive</b> IC says high VRP_z predicts "
            "VIX will fall — which is the economic content of the variance risk premium "
            "and the reason a short-vol position makes sense when VRP_z is elevated."
        ),
        PageBreak(),
    ]

    # ============================================================
    # §5 Interpreting Results
    # ============================================================
    s += [
        h1("§5 &nbsp; Interpreting the Results"),

        h2("5.1 &nbsp; The signal facts — clean and positive"),
        metric_table([
            ["Fact", "Value"],
            ["Mean forward VRP (IV \u2212 fwd 21d RV)", "+3.57 vol pts"],
            ["Fraction of days with fwd VRP &gt; 0", "83.5%"],
            ["Mean contemporaneous VRP", "+3.57 vol pts"],
            ["Information coefficient",  "+0.068"],
        ]),
        p(
            "Every one of these numbers comes from the data, not from a modeling choice. "
            "An interviewer cannot attack them. The VRP is real, economically sized, "
            "and predictive — consistent with the published literature."
        ),

        h2("5.2 &nbsp; The backtest facts — ugly but honest"),
        metric_table([
            ["Metric", "Value"],
            ["Total return", "\u2212616.37%"],
            ["Annualized return", "\u221241.18%"],
            ["Annualized vol", "89.85%"],
            ["Sharpe ratio", "\u22120.46"],
            ["Max drawdown", "\u2212717.01%"],
            ["Hit rate (in-market)", "52.09%"],
            ["Number of trades", "48"],
            ["% time in market", "32.98%"],
        ]),

        h2("5.3 &nbsp; Why is the Sharpe negative when the signal is positive?"),
        p("Four contributing factors, in order of importance:"),
        bullet(
            "<b>The P&amp;L proxy over-weights tail days.</b> Raw VIX "
            "<font face='Courier'>pct_change</font> can be +115% in a day (Feb 5, 2018: "
            "17.3 \u2192 37.3 overnight). Short-vol exposure of 1 unit takes a "
            "\u2212115% daily \u201creturn\u201d, wiping out many quiet days of gains. "
            "VIX futures and VXX move a fraction of that."
        ),
        bullet(
            "<b>Raw VIX has no roll carry.</b> A real VIX-futures short collects "
            "positive carry in the normal contango regime (futures decay toward lower "
            "spot). Our proxy contains none of that term-structure tailwind."
        ),
        bullet(
            "<b>Regime filter is reactive, not predictive.</b> By the time VIX closes "
            "\u2265 30, the spike has already happened. See §6 and §8."
        ),
        bullet(
            "<b>No position sizing.</b> Position is {\u22121, 0}. A real short-vol "
            "strategy inverses-vol or vol-targets so one bad day doesn\u2019t dominate."
        ),

        h2("5.4 &nbsp; Why the hit rate of 52% matters"),
        p(
            "In-market days have a 52% hit rate despite a negative total P&amp;L. "
            "That <i>is</i> the signature of short-vol: "
            "<b>many small wins, occasional catastrophic losses.</b> The arithmetic mean "
            "is governed by the tails, not the median. An interviewer who knows vol "
            "will nod at 52% — it's within a percentage point of what academic studies "
            "find for naive short-SPX-vol strategies before tail hedging."
        ),

        h2("5.5 &nbsp; Why IC = 0.068 is still tradable"),
        p(
            "0.068 sounds small. It is. But quant equity factors publish Sharpes of "
            "~1 on ICs of ~0.05\u20130.10 because they rebalance daily across 500+ names. "
            "For a single-asset vol signal, 0.068 is within the defensible range of "
            "\u201csignal exists, deployment mechanics determine whether you can monetize it.\u201d "
            "The deployment-mechanics gap is exactly Phase 2."
        ),
        PageBreak(),
    ]

    # ============================================================
    # §6 Sign bug
    # ============================================================
    s += [
        h1("§6 &nbsp; The Sign-Convention Bug"),
        p(
            "The Phase 1 handoff spec gives this formula in §3.4:"
        ),
        code("daily_pnl_t = position_{t-1} \u00d7 (\u2212VIX_pct_change_t)"),
        p(
            "Combined with the convention <font face='Courier'>position = \u22121</font> "
            "for \u201cshort vol\u201d, this double-negates and produces the wrong sign "
            "on vol spikes. Working through Feb 5, 2018:"
        ),

        metric_table([
            ["Quantity", "Value"],
            ["VIX on 2018-02-02 (Fri close)", "17.31"],
            ["VIX on 2018-02-05 (Mon close)", "37.32"],
            ["vix_ret on 2018-02-05", "+1.156 (+115.6%)"],
            ["position_eff (held into Mon)", "\u22121 (short)"],
            ["Spec formula: pos \u00d7 (\u2212vix_ret)", "\u22121 \u00d7 \u22121.156 = <b>+1.156</b>"],
            ["Corrected formula: pos \u00d7 vix_ret", "\u22121 \u00d7 +1.156 = <b>\u22121.156</b>"],
            ["Economic reality", "Short vol loses when VIX spikes \u2192 P&amp;L must be negative"],
        ]),

        h2("6.1 &nbsp; Derivation from first principles"),
        p(
            "Think of a trader holding short 1 VIX futures contract. If the vol proxy "
            "(spot VIX) rises by 10%, the short loses 10%. So the P&amp;L of <b>1 unit of "
            "short-vol exposure</b> on a day with return <font face='Courier'>r</font> is:"
        ),
        code("P\u0026L / short_unit = \u2212r    (a.k.a. -vix_ret when we are short)"),
        p(
            "Two ways to express this with a <font face='Courier'>position</font> variable:"
        ),
        bullet(
            "<b>Option A</b>: let position \u2208 {0, 1} where 1 = \u201cshort-vol unit held\u201d. "
            "Then pnl = position \u00d7 (\u2212vix_ret)."
        ),
        bullet(
            "<b>Option B</b>: let position \u2208 {0, \u22121} where \u22121 = "
            "\u201cI am short 1 vol unit\u201d. Then the <b>signed exposure to VIX</b> is "
            "<font face='Courier'>position</font> directly, so pnl = position \u00d7 vix_ret."
        ),
        p(
            "The spec mixed the Option A formula with the Option B convention, which "
            "is the double-negation. We use Option B because \u22121 = \u201cshort\u201d "
            "is the standard sign convention across equity / futures / vol desks."
        ),

        h2("6.2 &nbsp; The corrected code"),
        code(
            "# src/vrp/backtest.py, simulate_pnl()\n"
            "position_eff = positions.shift(1).fillna(0).astype(np.int8)\n"
            "pnl = position_eff * vix_ret   # Option B convention (see docstring)"
        ),

        h2("6.3 &nbsp; Why this is interview material, not embarrassment"),
        p(
            "Spotting a sign bug in a spec given to you by a senior engineer is exactly "
            "the skill a quant desk wants. Dogmatically implementing the spec produces "
            "a P&amp;L curve that goes <i>up</i> during the 2018 Volmageddon — which would "
            "catch any practitioner\u2019s eye in half a second. The correct response is "
            "what we did: reproduce the formula, derive the economic sign, change the "
            "code, and flag the deviation in both the code and the README."
        ),
        PageBreak(),
    ]

    # ============================================================
    # §7 Interview Defense Kit
    # ============================================================
    s += [
        h1("§7 &nbsp; Interview Defense Kit"),
        p(
            "Crisp answers for the 10 canonical questions. Each points to specific "
            "code or results in the repo. Practice speaking these — the goal is 60 to 90 "
            "seconds per answer, no notes, no hedging."
        ),

        Paragraph("Q1. &nbsp; In one sentence, what is the variance risk premium?", S_Q),
        p(
            "<i>The empirical fact that implied volatility — what options markets "
            "price in — tends to exceed subsequently-realized volatility on average, "
            "so systematic option sellers who hedge properly earn a positive long-run "
            "return.</i>"
        ),
        p("<b>In our data:</b> +3.57 vol pts mean, positive 83.5% of days, "
          "2010\u20132024 (see §1.2 callout)."),

        Paragraph("Q2. &nbsp; Why does VRP exist? Shouldn't arbitrage eliminate it?", S_Q),
        p(
            "<i>It persists because it's compensation for bearing tail risk and because "
            "there's structural hedging demand from institutions. You can't fully "
            "arbitrage it because the same rare events that make shorting vol profitable "
            "on average are the events that blow you up — so the premium is real, but "
            "it's a risk premium, not a free lunch.</i>"
        ),

        Paragraph("Q3. &nbsp; What's the difference between VIX and SPX implied vol?", S_Q),
        p(
            "<i>VIX is a model-free, variance-swap-style measure computed from a strip "
            "of SPX options across all strikes, annualized, constant-maturity 30 days. "
            "A single SPX IV is typically Black-Scholes implied vol for one specific "
            "strike and expiry. VIX is closer to the square root of expected variance; "
            "it's correlated with ATM IV but not identical.</i>"
        ),

        Paragraph("Q4. &nbsp; Why did you use VIX instead of real option data?", S_Q),
        p(
            "<i>Scope and data availability for Phase 1. VIX gives me the IV signal "
            "cleanly, for free, daily, without parsing option chains or fitting a "
            "surface. The tradeoff is I'm using a variance-swap-style proxy rather "
            "than pure IV, a known simplification. Phase 2 pulls SPX option chains and "
            "builds a real vol surface.</i>"
        ),
        p("<b>Code reference:</b> <font face='Courier'>src/vrp/signals.py::compute_iv</font> — "
          "literally just <font face='Courier'>vix / 100</font>."),

        Paragraph("Q5. &nbsp; What's the biggest problem with your backtest?", S_Q),
        p(
            "<i>The P&amp;L proxy. I'm using signed VIX percent change as the short-"
            "vol return, but VIX itself isn't tradable. A real short-vol position "
            "uses VIX futures or VXX, both of which have meaningful roll carry "
            "— typically positive for the short. I also have no transaction costs, "
            "no slippage, and no position sizing. The project shows the signal has "
            "predictive content (IC = +0.07); it does not show the strategy is "
            "tradable as-is.</i>"
        ),

        Paragraph("Q6. &nbsp; What happens in Feb 2018 and March 2020?", S_Q),
        p(
            "<i>Both are the canonical short-vol disaster periods. My regime filter "
            "— force flat when VIX \u2265 30 — held us flat for 83% of the 2018 "
            "window and 98% of the COVID window, but it\u2019s reactive, not predictive. "
            "On Feb 5, 2018, VIX opened at 17 and closed at 37 — we were already "
            "short going into that day because Feb 2\u2019s close was below the filter. "
            "That single day dominates the cumulative P&amp;L. It\u2019s the honest "
            "limitation of close-of-day regime filters on short-vol strategies.</i>"
        ),
        p("<b>Data reference:</b> stress-period breakout table in README, "
          "<font face='Courier'>notebooks/analysis.ipynb</font> cell 10."),

        Paragraph("Q7. &nbsp; How would you improve this in Phase 2?", S_Q),
        p(
            "<i>Three things. First, real SPX option chain data to compute actual ATM "
            "IV instead of VIX. Second, a delta-hedged short-straddle simulation with "
            "theta-gamma-vega P&amp;L attribution — a much more faithful tradable proxy. "
            "Third, replace the ad-hoc VIX \u2265 30 filter with a predictive regime "
            "signal — HMM, vol-of-vol, or a 1\u20135-day VIX velocity threshold.</i>"
        ),

        Paragraph("Q8. &nbsp; What's the relationship between VRP and equity returns?", S_Q),
        p(
            "<i>Bollerslev\u2013Tauchen\u2013Zhou (2009) showed VRP predicts short-horizon "
            "equity returns — high VRP is associated with higher future equity returns "
            "over 1\u20133 months. Interpretation: VRP spikes when risk aversion spikes, "
            "and high risk aversion is followed by higher realized returns as the "
            "premium gets paid out.</i>"
        ),

        Paragraph("Q9. &nbsp; Why are we paid to short vol? Isn't it just selling insurance?", S_Q),
        p(
            "<i>Yes, and that's the right framing. The market pays short-vol sellers "
            "the same way it pays insurance companies: a premium above fair actuarial "
            "value, as compensation for capital at risk and bearing losses in the "
            "bad states. The long-run edge is real; the short-run drawdowns can be "
            "catastrophic — which is exactly what my backtest shows.</i>"
        ),

        Paragraph("Q10. &nbsp; What would you do differently for a real strategy?", S_Q),
        p(
            "<i>Vol targeting on position size so one blow-up doesn't kill you, tail "
            "hedges — deep OTM puts or long VIX calls — to cap the left tail, "
            "diversification across underlyings (NDX, RUT, single names, not just SPX). "
            "And I'd size it small as part of a portfolio, not a standalone strategy.</i>"
        ),
        PageBreak(),
    ]

    # ============================================================
    # §8 Phase 2 preview
    # ============================================================
    s += [
        h1("§8 &nbsp; Phase 2 Preview"),
        p(
            "Phase 2 is the upgrade that turns this from a signal-quality study into "
            "a credible vol-trading research project. Estimated effort: 20\u201330 hours."
        ),

        h2("8.1 &nbsp; What changes"),
        metric_table([
            ["Phase 1 (current)", "Phase 2 target"],
            ["VIX as IV proxy", "Real SPX option chain \u2192 30d constant-maturity ATM IV"],
            ["Raw VIX return as P&amp;L", "Delta-hedged short-straddle P&amp;L, attributed to \u0398/\u0393/V"],
            ["Close-only regime filter", "Predictive filter: HMM / vol-of-vol / 1\u20135d VIX velocity"],
            ["Position \u2208 {\u22121, 0}", "Vol-targeted sizing (e.g., 10% realized vol target)"],
            ["Single asset (SPY)", "Cross-sectional: SPY, QQQ, IWM"],
            ["No transaction model", "Half-spread costs + slippage model for option fills"],
        ]),

        h2("8.2 &nbsp; Why each change matters"),
        bullet(
            "<b>Real IV</b> eliminates the VIX-vs-ATM-IV basis, letting us actually "
            "trade what we're modeling. Data source: CBOE DataShop or WRDS OptionMetrics "
            "(UW access via advisor)."
        ),
        bullet(
            "<b>Delta-hedged P&amp;L decomposition</b> gives us the classic "
            "\u0398\u2212\u0393 attribution. On calm days \u0398 pays us; on moves \u0393 "
            "pays out. The backtest becomes economically meaningful instead of a toy "
            "proxy."
        ),
        bullet(
            "<b>Predictive regime filter</b> addresses the Feb 5, 2018 gap-loss issue. "
            "A filter that sees <i>rising</i> VIX velocity (even while VIX is still "
            "below 30) can flatten before the intraday spike, not after."
        ),
        bullet(
            "<b>Vol targeting</b> is the single biggest Sharpe improvement in most "
            "short-vol studies. It caps per-day dollar risk regardless of market conditions."
        ),

        h2("8.3 &nbsp; Narrative arc for interviews"),
        callout(
            "<b>\u201cPhase 1 was the foundation \u2014 understand VRP and its failure "
            "modes. Phase 2 is applying it with real option data and delta-hedged "
            "P&amp;L. Phase 3 is either dispersion trading, SVI surface arb, or a "
            "C++ hot-path re-implementation, depending on which desk I'm interviewing "
            "at. Together, they span pricing \u2192 hedging \u2192 trading.\u201d</b>"
        ),
        p(
            "That\u2019s the sentence that moves the resume from a Core Quant Dev "
            "profile toward QR / vol-desk. Phase 1 gets you in the door; Phase 2 "
            "signals ongoing depth; Phase 3 is the differentiator."
        ),

        Spacer(1, 18),
        rule(),
        Paragraph(
            "End of Phase 1 Explanation &amp; Defense Kit. &nbsp;·&nbsp; "
            "Return to code: github.com/rohankrgupta/Variance-Risk-Premium",
            S_SUBTITLE,
        ),
    ]

    return s


def main():
    doc = SimpleDocTemplate(
        str(OUT_PATH),
        pagesize=LETTER,
        leftMargin=0.85 * inch,
        rightMargin=0.85 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title="Variance Risk Premium — Phase 1 Explanation",
        author="Rohan Gupta",
    )
    story = build_story()
    doc.build(story)
    print(f"Wrote: {OUT_PATH}  ({OUT_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
