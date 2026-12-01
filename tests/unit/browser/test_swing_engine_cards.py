"""WO-12: engine stage on Opportunities, reasons on Review (display only)."""
import json
from types import SimpleNamespace

from kronos.browser import swing_engine_cards as cards

ROW = {"date": "2026-11-30", "symbol": "WIPRO", "verdict": "WATCH", "close": 193.56, "high_50d": 202.0,
       "sma50": 180.51, "ext_atr": 2.51, "strong_close_level": 196.11, "momentum_rank": 60,
       "momentum_of": 91, "momentum_cutoff": 27, "strength_ok": False, "nifty_close": 26150.55,
       "nifty_sma200": 24001.9, "fresh_breakout": False, "stop": None, "risk_pct": None,
       "waiting_for": "Strength: momentum rank in the top 27 (now 60) | Trend: a fresh strong close at or above 202.00 (now 193.56)",
       "reasons": "Strength: momentum rank 60 of 91; needs to be in the top 27"}
VIEW = {"as_of": "2026-11-30", "market": None, "rows": {"WIPRO": ROW}}
REPORT = {"frames": [
    {"timeframe": "1D", "context": "BULLISH_SWING_REGIME", "comparisons": {
        "close_sma20": {"state": "ABOVE"}, "sma20_change": {"state": "RISING"},
        "close_sma200": {"state": "ABOVE"}, "sma200_change": {"state": "FALLING"},
        "volume_reference": {"state": "ABOVE"}, "candle_direction": {"state": "UP"}}},
    {"timeframe": "1W", "context": "NEUTRAL", "comparisons": {
        "close_sma50": {"state": "BELOW"}, "sma50_change": {"state": "FALLING"}}}]}


def item(sym="WIPRO", direction="LONG"):
    return SimpleNamespace(canonical_instrument=sym, direction=SimpleNamespace(value=direction))


def test_stage_rules():
    assert cards.stage("WIPRO", "LONG", VIEW)[0] == "WATCH"
    assert "202.00" in " ".join(cards.stage("WIPRO", "LONG", VIEW)[1])
    assert cards.stage("NAUKRI", "SHORT", VIEW)[1] == ["Not tradeable: Swing is long-only"]
    assert cards.stage("NIFTY", "LONG", VIEW)[0] == "NO TRADE"
    assert cards.stage("XYZ", "LONG", VIEW)[0] == "NOT CHECKED"
    assert cards.stage("WIPRO", "LONG", {"as_of": "x", "rows": {}})[0] == "NOT CHECKED"
    now = dict(ROW, verdict="BUY NOW", stop=170.0, risk_pct=12.2)
    value, lines, _, _ = cards.stage("WIPRO", "LONG", {"as_of": "x", "rows": {"WIPRO": now}})
    assert value == "BUY NOW" and "stop 170.00" in lines[0]


def test_engine_checks_numbers_and_marks():
    checks = cards.engine_checks(ROW)
    assert checks[0][0] is True and "26,151" in checks[0][1]
    assert checks[1][0] is False and "rank 60 of 91" in checks[1][1]
    assert checks[2][0] is False and "202.00" in checks[2][1] and "4.4% away" in checks[2][1]
    assert checks[3][0] is False and "2.51 ATR" in checks[3][1]


def test_why_picked_plain_language():
    lines = cards.why_picked(REPORT, "LONG")
    assert lines[0][0] is True
    assert "price above its 20-day average" in lines[0][1] and "Against: 200-day average falling" in lines[0][1]
    assert "Volume above its usual level" in lines[0][1]
    assert lines[1][0] is False and "Weekly" in lines[1][1]


def test_opportunity_card_shows_only_stage_and_waiting():
    html = cards.opportunity_card(item(), '<span>Kronos · WAIT</span>', view=VIEW)
    assert "WATCH" in html and "Waiting for" in html and "Kronos · WAIT" in html
    assert "/swing/v1-review#nse-WIPRO" in html
    assert "CHART" not in html and "Question" not in html and "sessions" not in html
    short = cards.opportunity_card(item("NAUKRI", "SHORT"), "", view=VIEW)
    assert "long-only" in short and "NO TRADE" in short


def test_review_card_reasons_plan_and_no_chart_workflow():
    html = cards.review_card("WIPRO", "LONG", REPORT, "<span>Kronos</span>", "<p>EVIDENCE</p>", view=VIEW)
    for text in ("WHY KRONOS PICKED IT", "WHY IT IS NOT TRADEABLE YET", "WHAT WOULD MAKE IT TRADEABLE",
                 'id="nse-WIPRO"', "Evidence (the numbers behind this)", "daily close of 2026-11-30"):
        assert text in html
    assert "CHART MISSING" not in html and "UPLOAD ANSWER" not in html
    now = dict(ROW, verdict="BUY NOW", stop=170.0, risk_pct=12.2, plan_entry="next session's open")
    plan = cards.review_card("WIPRO", "LONG", REPORT, "", "", view={"as_of": "x", "rows": {"WIPRO": now}})
    assert "TRADE PLAN (PAPER)" in plan and "170.00" in plan and "1 futures lot" in plan


def test_provider_failure_never_breaks_a_page():
    cards.set_provider(lambda: (_ for _ in ()).throw(OSError("unreadable")))
    try:
        assert cards.engine_view() is None
        assert cards.stage("WIPRO", "LONG")[0] == "NOT CHECKED"
    finally:
        cards.set_provider(None)


def test_engine_log_latest_view(tmp_path):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from kronos.application.swing_engine_log import SwingEngineLog
    log = SwingEngineLog(application=None, ready=lambda: False, state_root=tmp_path, workbook_root=tmp_path,
                         clock=lambda: datetime(2026, 12, 1, 10, 0, tzinfo=ZoneInfo("Asia/Kolkata")))
    assert log.latest_view() is None
    (tmp_path / "verdicts-2026-11.json").write_text(json.dumps({"days": [{"date": "2026-11-30"}], "rows": [
        dict(ROW, date="2026-11-27", verdict="NO TRADE"), ROW]}))
    view = log.latest_view()
    assert view["as_of"] == "2026-11-30" and view["rows"]["WIPRO"]["verdict"] == "WATCH"


def test_real_nse_opportunity_card_uses_engine_stage_and_mcx_is_unchanged():
    from tests.unit.browser.test_swing_opportunity_sponsor_simplification import fixture
    from kronos.browser.views import _native_opportunity_card
    import kronos.browser.views as views
    assert views.WO12_NSE_ENGINE_CARDS is True
    cards.set_provider(lambda: {"as_of": "2026-11-30", "rows": {"INFY": dict(ROW, symbol="INFY", verdict="BUY READY")}})
    try:
        _, item, intake = fixture(symbol="INFY")
        html = _native_opportunity_card(item, None, native_intake=intake)
        assert "wo12-card" in html and "BUY READY" in html and "Waiting for" in html
        assert "CHART MISSING" not in html and "UPLOAD ANSWER" not in html
        _, mcx, mcx_intake = fixture(symbol="GOLDM", market="MCX")
        assert "wo12-card" not in _native_opportunity_card(mcx, None, native_intake=mcx_intake)
    finally:
        cards.set_provider(None)
