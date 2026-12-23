"""Intent-based tool pack router for the Main Conversational Agent.

Instead of binding all 58 tool JSON schemas on every chat turn (inflating latency,
token cost, and tool-selection errors), always bind the compact `core` pack and
attach specialized domain packs only when the user's latest message mentions them.
Zero extra LLM round-trips required.
"""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Mapping, Sequence, Tuple

# Ordered domain trigger patterns (case-insensitive regexes)
DOMAIN_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    (
        "tobid",
        re.compile(
            r"標案|採購|招標|得標|決標|流標|停權|黑名單|101\s*條|評選委員|宿敵|政府標|機關|廠商|"
            r"tobid|tender|procurement|bid|award|vendor|debarment|rfp|漢翔|中鼎|亞航|大陸工程",
            re.IGNORECASE,
        ),
    ),
    (
        "polymarket",
        re.compile(
            r"polymarket|預測市場|降息機率|升息機率|衰退機率|勝選機率|賭盤|押注|隱含機率|crowd\s*odds",
            re.IGNORECASE,
        ),
    ),
    (
        "wiki",
        re.compile(
            r"\bwiki\b|發布報告|發佈報告|發到\s*wiki|寫成報告|上架報告|存到\s*wiki|分享連結|publish",
            re.IGNORECASE,
        ),
    ),
    (
        "smart_money",
        re.compile(
            r"13f|巴菲特|段永平|索羅斯|cathie|內部人|form\s*4|高階主管|做空|放空|軋空|short\s*squeeze|"
            r"散戶情緒|wsb|reddit|聰明錢|法人排行|外資買超|投信買超|institutional",
            re.IGNORECASE,
        ),
    ),
    (
        "quant_advanced",
        re.compile(
            r"timestral|moirai|玄鐵|回踩|回調|季線|半年線|三模型|共識榜|論文|arxiv|前沿|探索|"
            r"screener|篩選|選股器|alignment|對齊|scorecard|計分卡|準確率|勝率|回測|model\s*perf",
            re.IGNORECASE,
        ),
    ),
    (
        "portfolio_risk",
        re.compile(
            r"fama|french|alpha|多因子|fddk|etf\s*基準|紙上交易|風險\s*x\s*光|x-?ray|歐拉|euler|"
            r"最佳化|optimize|admm|權重配置|歷史軌跡|history|自選股|watchlist|追蹤清單|平台統計|stats|model\s*list",
            re.IGNORECASE,
        ),
    ),
    (
        "industry_intel",
        re.compile(
            r"產業鏈|供應鏈|拓撲|cpo|cowos|散熱|液冷|hbm|odm|機器人|子公司|轉投資|集團|網絡|network|"
            r"法說會|earnings\s*call|行事曆|calendar|fomc|cpi|非農|podcast|播客|傳導鏈|因果|deepear|"
            r"canary|金絲雀|健康度|延遲|clef|綜合裁決",
            re.IGNORECASE,
        ),
    ),
)

# Canonical tool-name membership per pack (covers all 58 tools in ai_core.main_agent_tools)
TOOL_PACKS: Mapping[str, Tuple[str, ...]] = {
    "core": (
        "get_stock_prices",
        "get_financial_metrics",
        "get_financial_news",
        "search_financial_web",
        "get_hot_news_flash",
        "get_sepa_analysis",
        "get_dcf_valuation",
        "get_earnings_briefing",
        "get_correlation_analysis",
        "get_macro_regime_analysis",
        "get_resonance_picks",
        "get_timesfm_predictions_tool",
        "get_tw_institutional_analysis",
        "get_broker_branch_trades",
        "get_market_live_sessions_tool",
    ),
    "quant_advanced": (
        "get_timestral_predictions_tool",
        "get_moirai_predictions_tool",
        "get_quant_screen_picks",
        "get_signal_alignment_tool",
        "get_xuantie_pullback_picks",
        "get_tri_bullish_predictions_tool",
        "get_discovery_signals_tool",
        "get_model_performance_scorecard_tool",
        "get_stock_candlestick_patterns",
    ),
    "portfolio_risk": (
        "get_fama_french_factor_analysis",
        "get_us_fddk_live_benchmarks",
        "get_portfolio_risk_xray_tool",
        "get_optimize_weights_tool",
        "get_stock_history_trajectory_tool",
        "get_watchlist_tool",
        "manage_watchlist_tool",
        "get_platform_stats_and_models_tool",
    ),
    "industry_intel": (
        "analyze_market_transmission_chain",
        "get_upcoming_earnings_calls_tool",
        "get_ticker_earnings_calls_tool",
        "get_company_network_tool",
        "get_clef_stock_verdict_tool",
        "get_market_investing_calendars",
        "get_industry_chain",
        "get_podcast_intel_tool",
        "get_canary_health_tool",
    ),
    "smart_money": (
        "get_superinvestor_holdings",
        "get_insider_trading",
        "get_short_squeeze_analysis",
        "get_retail_sentiment",
        "get_stockdata_institutional_flow_tool",
    ),
    "polymarket": (
        "get_polymarket_predictions",
        "get_polymarket_macro_sentiment",
    ),
    "tobid": (
        "get_company_government_tenders",
        "get_company_procurement_rivals",
        "compare_procurement_vendors",
        "get_procurement_unit_report",
        "get_company_winning_tenders",
        "check_vendor_procurement_compliance",
        "search_government_procurement_tenders",
        "get_tender_detail_intel",
        "get_procurement_opportunities",
        "get_procurement_committee_intel",
    ),
    "wiki": (
        "publish_to_wiki",
    ),
}


def _tool_name(t: object) -> str:
    return str(getattr(t, "name", None) or getattr(t, "__name__", ""))


def detect_tool_packs(query_text: str) -> List[str]:
    """Return ordered list of active pack names for the given user text."""
    packs = ["core"]
    text = str(query_text or "")
    if not text.strip():
        return packs
    for pack_name, pattern in DOMAIN_PATTERNS:
        if pattern.search(text):
            packs.append(pack_name)
    return packs


def select_tools_for_query(all_tools: Sequence[object], query_text: str) -> Tuple[List[object], Tuple[str, ...]]:
    """Filter all_tools down to core + matched domain packs.

    Returns (selected_tools, active_pack_key) so callers can cache bind_tools() per pack combo.
    """
    active_packs = tuple(detect_tool_packs(query_text))
    allowed_names = set()
    for pack in active_packs:
        allowed_names.update(TOOL_PACKS.get(pack, ()))

    selected = [t for t in all_tools if _tool_name(t) in allowed_names]
    if not selected:
        return list(all_tools), ("all",)
    return selected, active_packs


def verify_all_tools_categorized(all_tools: Iterable[object]) -> List[str]:
    """Return any tool names in all_tools not assigned to at least one TOOL_PACKS group."""
    assigned = {name for names in TOOL_PACKS.values() for name in names}
    return [name for t in all_tools if (name := _tool_name(t)) not in assigned]
