"""WO-12 (Dec 2026): Engine v2.2 stage and reasons on the Swing pages.

Opportunities shows each NSE Probable's stage and only what it is waiting for;
Review explains why Kronos picked it and why it is (not) tradeable yet.
Display only: reads the Engine Log's latest verdict rows and the bound NSE
technical summary. No evaluation, provider call, write or trading authority.
"""
from __future__ import annotations

from html import escape
from urllib.parse import quote

_provider = None

STAGE_CLASS = {"BUY NOW": "now", "BUY READY": "ready", "WATCH": "watch", "NO TRADE": "none",
               "NOT CHECKED": "none"}
INDEX_SYMBOLS = {"NIFTY", "NIFTY 50", "BANKNIFTY", "NIFTY BANK", "FINNIFTY", "MIDCPNIFTY"}

STYLE = (
    '<style>.wo12-stage{display:inline-block;padding:3px 9px;border-radius:6px;font-weight:700;'
    'font-size:12px;letter-spacing:.04em;border:1px solid rgba(255,255,255,.25)}'
    '.wo12-stage-now{background:#1f7a3a;color:#fff;border-color:#2fbf5a}'
    '.wo12-stage-ready{background:#8a6400;color:#fff;border-color:#e0a800}'
    '.wo12-stage-watch{background:rgba(80,120,170,.25)}'
    '.wo12-stage-none{background:rgba(255,255,255,.06)}'
    '.wo12-card.wo12-hl-now{box-shadow:0 0 0 2px #2fbf5a}.wo12-card.wo12-hl-ready{box-shadow:0 0 0 2px #e0a800}'
    '.wo12-waiting{margin:8px 0 4px;font-size:13px}.wo12-waiting ul{margin:4px 0 0;padding-left:18px}'
    '.wo12-asof{font-size:11px;opacity:.75;margin:4px 0}'
    '.wo12-section{margin:10px 0;padding:10px;border:1px solid rgba(255,255,255,.12);border-radius:8px}'
    '.wo12-section h4{margin:0 0 6px;font-size:13px;letter-spacing:.04em}'
    '.wo12-section ul{margin:0;padding-left:0;list-style:none}.wo12-section li{margin:4px 0;font-size:13px}'
    '.wo12-ok{color:#2fbf5a;font-weight:700}.wo12-no{color:#e06666;font-weight:700}.wo12-na{opacity:.7}'
    '.wo12-card-head{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}'
    '</style>')


def set_provider(fn):
    """Server installs SwingEngineLog.latest_view here."""
    global _provider
    _provider = fn


def engine_view():
    try:
        return None if _provider is None else _provider()
    except Exception:  # a page never fails because the log is unreadable
        return None


def _num(value, nd=2):
    if value is None:
        return "unavailable"
    if isinstance(value, float):
        return f"{value:,.{nd}f}"
    return f"{value:,}" if isinstance(value, int) else str(value)


def stage(instrument, direction, view=None):
    """(stage, waiting lines, engine row or None, as_of or None)."""
    view = engine_view() if view is None else view
    as_of = None if view is None else view.get("as_of")
    if direction == "SHORT":
        return "NO TRADE", ["Not tradeable: Swing is long-only"], None, as_of
    if instrument.upper() in INDEX_SYMBOLS:
        return "NO TRADE", ["Index: Engine v2.2 trades the F&O stock futures only"], None, as_of
    if view is None:
        return "NOT CHECKED", ["Engine checks not run yet: press Run Engine Log now"], None, None
    row = view["rows"].get(instrument)
    if row is None:
        return "NOT CHECKED", ["Not in the Engine v2.2 list of 91 F&O stocks"], None, as_of
    verdict = row.get("verdict") or "NO TRADE"
    if verdict == "BUY NOW":
        lines = ["Entry at the next open; stop " + _num(row.get("stop"))
                 + " (" + _num(row.get("risk_pct")) + "% risk)"]
    else:
        lines = [line.strip() for line in (row.get("waiting_for") or "").split("|") if line.strip()]
        if not lines:
            lines = [line.strip() for line in (row.get("reasons") or "").split("|") if line.strip()]
    return verdict, lines, row, as_of


def _stage_badge(value):
    return ('<span class="wo12-stage wo12-stage-' + STAGE_CLASS.get(value, "none") + '">'
            + escape(value) + '</span>')


def _asof(as_of):
    return ('<p class="wo12-asof">Engine v2.2 checks · daily close of ' + escape(as_of) + '</p>'
            if as_of else '')


def opportunity_card(item, kronos_badges, *, view=None):
    """Compact NSE card: stage + only what it is waiting for + Kronos opinion."""
    instrument, direction = item.canonical_instrument, item.direction.value
    value, lines, _, as_of = stage(instrument, direction, view)
    hl = {"BUY NOW": " wo12-hl-now", "BUY READY": " wo12-hl-ready"}.get(value, "")
    label = "Plan" if value == "BUY NOW" else "Waiting for"
    return (STYLE + '<article class="opportunity native-opportunity wo12-card' + hl + '">'
            '<div class="opp-head"><div class="opp-identity"><h3>' + escape(instrument) + '</h3>'
            '<span class="setup-family">NSE · ' + escape(instrument) + '</span></div>'
            '<span class="direction direction-' + escape(direction.lower()) + '">' + escape(direction)
            + '</span></div><div class="wo12-card-head">' + _stage_badge(value) + '</div>'
            '<div class="wo12-waiting"><strong>' + label + '</strong><ul>'
            + ''.join('<li>' + escape(line) + '</li>' for line in lines) + '</ul></div>'
            + kronos_badges + _asof(as_of)
            + '<p><a class="button" href="/swing/v1-review#nse-' + quote(instrument, safe="")
            + '">Detailed reasons in Review →</a></p></article>')


_TF = {"1W": ("Weekly", "week"), "1D": ("Daily", "day"), "4H": ("4-hour", "4-hour"), "1H": ("Hourly", "hour")}


def _phrase(name, state, unit):
    if name.startswith("close_sma") and state in {"ABOVE", "BELOW"}:
        return "price " + state.lower() + " its " + name[9:] + "-" + unit + " average"
    if name.endswith("_change") and name.startswith("sma") and state in {"RISING", "FALLING"}:
        return name[3:-7] + "-" + unit + " average " + state.lower()
    if name == "candle_direction" and state in {"UP", "DOWN"}:
        return "last candle " + state.lower()
    return None


def why_picked(report, direction):
    """Plain-language lines from the bound four-timeframe technical summary."""
    if report is None:
        return []
    good = {"ABOVE", "RISING", "UP"} if direction == "LONG" else {"BELOW", "FALLING", "DOWN"}
    lines = []
    for frame in report.get("frames", ()):
        title, unit = _TF.get(frame.get("timeframe"), (frame.get("timeframe"), "period"))
        comps = frame.get("comparisons", {})
        with_, against = [], []
        for name, result in comps.items():
            if name == "volume_reference":
                continue
            text = _phrase(name, result.get("state"), unit)
            if text:
                (with_ if result.get("state") in good else against).append(text)
        volume = comps.get("volume_reference", {}).get("state")
        context = str(frame.get("context") or "").replace("_", " ").lower()
        bias = "BULLISH" if direction == "LONG" else "BEARISH"
        ok = bias in str(frame.get("context") or "") or len(with_) > len(against)
        text = title + (" (" + context + ")" if context else "") + ": "
        text += ("; ".join(with_) if with_ else "nothing in favour")
        if against:
            text += ". Against: " + "; ".join(against)
        if volume in {"ABOVE", "BELOW"}:
            text += ". Volume " + volume.lower() + " its usual level"
        lines.append((ok, text + "."))
    return lines


def engine_checks(row):
    """Each Engine v2.2 check with its numbers: (passed or None, text)."""
    if row is None:
        return []
    close, hi50 = row.get("close"), row.get("high_50d")
    checks = []
    nc, ns = row.get("nifty_close"), row.get("nifty_sma200")
    checks.append((None if nc is None or ns is None else nc > ns,
                   "Market: Nifty " + _num(nc, 0) + " vs its 200-day average " + _num(ns, 0)
                   + " (must be above)"))
    rank, of, cut = row.get("momentum_rank"), row.get("momentum_of"), row.get("momentum_cutoff")
    checks.append((row.get("strength_ok") if rank is not None else None,
                   "Strength: momentum rank " + _num(rank) + (" of " + _num(of) if of else "")
                   + "; needs the top " + _num(cut)))
    broke = None if close is None or hi50 is None else close > hi50
    gap = ("" if broke or close in (None, 0) or hi50 is None
           else f" ({(hi50 / close - 1) * 100:.1f}% away)")
    checks.append((broke, "Breakout: daily close above the prior 50-day high " + _num(hi50)
                   + "; now " + _num(close) + gap))
    ext = row.get("ext_atr")
    checks.append((None if ext is None else ext >= 3.0,
                   "Force: at least 3 ATR above the 50-day average (level " + _num(row.get("strong_close_level"))
                   + "); now " + _num(ext) + " ATR"))
    if broke and row.get("fresh_breakout") is False:
        checks.append((False, "Fresh: the close was already above the 50-day high on the previous day, "
                       "so this is not a new breakout"))
    return checks


def _mark(ok):
    if ok is True:
        return '<span class="wo12-ok">✓</span> '
    if ok is False:
        return '<span class="wo12-no">✗</span> '
    return '<span class="wo12-na">–</span> '


def review_card(instrument, direction, report, kronos_html, evidence_html, *, view=None):
    """Review detail card for one NSE candidate."""
    value, lines, row, as_of = stage(instrument, direction, view)
    picked = why_picked(report, direction)
    picked_html = (''.join('<li>' + _mark(ok) + escape(text) + '</li>' for ok, text in picked)
                   if picked else '<li class="wo12-na">Timeframe summary unavailable for this run.</li>')
    if row is None:
        checks_html = ''.join('<li>' + _mark(False if value == "NO TRADE" else None) + escape(line)
                              + '</li>' for line in lines)
        title = "WHY IT IS NOT TRADEABLE" if value == "NO TRADE" else "ENGINE CHECKS"
    else:
        checks_html = ''.join('<li>' + _mark(ok) + escape(text) + '</li>' for ok, text in engine_checks(row))
        title = "ENGINE V2.2 CHECKS" if value == "BUY NOW" else "WHY IT IS NOT TRADEABLE YET"
    if value == "BUY NOW" and row is not None:
        next_html = ('<div class="wo12-section"><h4>TRADE PLAN (PAPER)</h4><ul>'
                     '<li>Entry: ' + escape(str(row.get("plan_entry") or "next session's open")) + '</li>'
                     '<li>Stop: ' + _num(row.get("stop")) + ' (' + _num(row.get("risk_pct")) + '% risk; '
                     '3 ATR or 15%, whichever is smaller)</li>'
                     '<li>Exit: ' + escape(str(row.get("plan_exit") or "close below the 50-day average")) + '</li>'
                     '<li>Typical hold: ' + escape(str(row.get("plan_hold") or "weeks to months")) + '</li>'
                     '<li>Size: 1 futures lot (paper)</li></ul></div>')
    else:
        next_html = ('<div class="wo12-section"><h4>WHAT WOULD MAKE IT TRADEABLE</h4><ul>'
                     + ''.join('<li>' + escape(line) + '</li>' for line in lines) + '</ul></div>')
    hl = {"BUY NOW": " wo12-hl-now", "BUY READY": " wo12-hl-ready"}.get(value, "")
    return (STYLE + '<article id="nse-' + escape(instrument) + '" class="wo07-card wo12-card' + hl + '">'
            '<div class="wo07-card-head"><h3>' + escape(instrument) + '</h3><span class="wo07-direction direction-'
            + escape(direction.lower()) + '">' + escape(direction) + '</span></div>'
            '<div class="wo12-card-head">' + _stage_badge(value) + '</div>' + kronos_html + _asof(as_of)
            + '<div class="wo12-section"><h4>WHY KRONOS PICKED IT</h4><ul>' + picked_html + '</ul></div>'
            '<div class="wo12-section"><h4>' + title + '</h4><ul>' + checks_html + '</ul></div>'
            + next_html
            + ('<details><summary>Evidence (the numbers behind this)</summary>' + evidence_html + '</details>'
               if evidence_html else '')
            + '</article>')
