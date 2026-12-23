"""LangChain @tool wrappers for the 888 Stock Quant Platform.

Kept separate from tools/stockdata_quant.py fetchers and tools/stockdata_formatters.py
cards so agent tool schemas stay easy to inspect, trim, and maintain.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

try:
    from langchain_core.tools import tool
except ImportError:
    def tool(fn):
        fn.invoke = lambda args: fn(**args) if isinstance(args, dict) else fn(args)
        return fn

from tools import stockdata_quant as _sd

logger = logging.getLogger(__name__)


@tool
def get_macro_regime_analysis(market: str = "tw") -> Dict[str, Any]:
    """
    Analyzes overall stock market risk regime, S&P 500 / TWII moving average health, VIX, and recommended portfolio exposure percentage (0% to 100%).
    ALWAYS call this tool when users ask:
    - '現在大盤風險如何？'
    - '目前適合買股票嗎？建議幾成部位？'
    - '台股/美股多空體質與風控曝險評估'
    """
    logger.info(f"=== [Tool] get_macro_regime_analysis called for: {market} ===")
    data = _sd.fetch_macro_regime(market)
    summary = _sd.format_macro_regime_markdown(data)
    return {
        "market": market,
        "exposure": data.get("exposure", 0.0),
        "regime_name": data.get("regime_name", ""),
        "vix": data.get("vix", 0.0),
        "warnings": data.get("warnings", []),
        "formatted_summary": summary
    }



@tool
def get_resonance_picks(index_name: str = "台灣50", limit: int = 8) -> Dict[str, Any]:
    """
    Finds high-probability stock recommendations from the Multi-Model Resonance Hierarchy:
    - Quadruple Resonance: Xuantie MA Pullback ∩ Institutional Accumulation ∩ LSTM Bullish ∩ TimesFM Bullish.
    - Triple Resonance: Technical Support ∩ Institutional Buying ∩ ML Bullish ∩ Reasonable Valuation (P/E < 25).
    - Double ML Resonance: LSTM & TimesFM simultaneous bullish agreement.
    ALWAYS call this tool when users ask:
    - '今天有推薦什麼股票？'
    - '有哪些多重共振強勢標的？'
    - '推薦符合技術面與籌碼面的股票'
    """
    logger.info(f"=== [Tool] get_resonance_picks called for: {index_name} ===")
    picks = _sd.fetch_resonance_picks(index_name, limit)
    summary = _sd.format_resonance_markdown(picks)
    return {
        "index_name": index_name,
        "count": len(picks),
        "picks": picks,
        "formatted_summary": summary
    }



@tool
def get_timesfm_predictions_tool(ticker_or_type: str = "bullish", limit: int = 8) -> Dict[str, Any]:
    """
    Fetches Google Research TimesFM 3.0 foundational time-series model 5-day stock forecasts and Risk/Reward Ratios (RR >= 1.5).
    Provides P10 downside defensive stops, P50 median targets, and P90 upside profit targets.
    Use when users ask:
    - 'TimesFM 大模型預測排行榜'
    - '用 Google 時序大模型預測股票走勢與盈虧比'
    - '有哪些高勝率與高盈虧比的股票？'
    """
    logger.info(f"=== [Tool] get_timesfm_predictions_tool called for: {ticker_or_type} ===")
    raw_arg = ticker_or_type.strip()
    is_bear = "bear" in raw_arg.lower() or "跌" in raw_arg
    is_mode = raw_arg.lower() in {"", "bullish", "bearish", "top", "看漲", "看跌", "避險"}
    ticker = None if is_mode or is_bear else raw_arg
    items = _sd.fetch_timesfm_predictions("bearish" if is_bear else "bullish", limit, ticker)
    summary = _sd.format_timesfm_markdown(items, is_bearish=is_bear)
    return {
        "type": "bearish" if is_bear else "bullish",
        "count": len(items),
        "predictions": items,
        "formatted_summary": summary
    }



@tool
def get_xuantie_pullback_picks(index_name: str = "台灣50", limit: int = 8) -> Dict[str, Any]:
    """
    Fetches Xuantie Heavy Sword trend-pullback swing trading opportunities (MA60 > MA120 upward trend + price pulling back to MA60/120 support ±3%).
    Use when users ask:
    - '玄鐵重劍策略推薦股票'
    - '回踩季線或半年線支撐的波段買點'
    - '拉回低吸起漲股推薦'
    """
    logger.info(f"=== [Tool] get_xuantie_pullback_picks called for: {index_name} ===")
    items = _sd.fetch_xuantie_pullbacks(index_name, limit)
    summary = _sd.format_xuantie_markdown(items)
    return {
        "index_name": index_name,
        "count": len(items),
        "picks": items,
        "formatted_summary": summary
    }


@tool
def get_stock_candlestick_patterns(
    ticker: str,
    lookback_bars: int = 60,
    recent_window: int = 5,
    direction: str = "all",
    include_top_wick: bool = True,
) -> Dict[str, Any]:
    """
    Detects 61 standard TA-Lib Japanese candlestick patterns (e.g., Engulfing, Morning Star, Hammer, Shooting Star, Three White Soldiers)
    plus Top-Wick + Volume surge bearish rejection signals from stockdata.david888.com.
    Use when users ask:
    - '2330 最近有什麼 K 線形態或反轉訊號？'
    - '檢查 NVDA 有沒有出現長上影爆量（Top Wick）或吞噬/晨星？'
    - '幫我辨識這檔股票的蠟燭圖技術形態'
    """
    logger.info(f"=== [Tool] get_stock_candlestick_patterns called for: {ticker} ===")
    data = _sd.fetch_candlestick_patterns(
        ticker=ticker,
        lookback_bars=lookback_bars,
        recent_window=recent_window,
        direction=direction,
        include_top_wick=include_top_wick,
    )
    summary = data.get("summary") or {}
    recent = (data.get("recent_events") or [])[:8]
    lines = [f"🕯️ <b>{data.get('ticker', ticker)} K 線形態辨識</b> (引擎: {data.get('engine', 'ta-lib')})"]
    if not data.get("available"):
        lines.append(data.get("message") or "暫無日 K 歷史資料。")
    else:
        lines.append(
            f"近期偏向: <b>{summary.get('bias', 'neutral')}</b> | "
            f"近 {recent_window} 日看多 {summary.get('recent_bullish_count', 0)} / 看空 {summary.get('recent_bearish_count', 0)} | "
            f"長上影爆量: {summary.get('top_wick_count', 0)} 次"
        )
        for ev in recent:
            icon = "🟢" if ev.get("direction") == "bullish" else "🔴"
            lines.append(f"{icon} {ev.get('date')} · {ev.get('name_zh', ev.get('pattern_code'))}")
    return {
        "ticker": data.get("ticker", ticker),
        "available": bool(data.get("available")),
        "summary": summary,
        "recent_events": recent,
        "formatted_summary": "\n".join(lines),
    }



@tool
def get_broker_branch_trades(ticker: str, days: int = 20) -> Dict[str, Any]:
    """
    Fetches the top buyer and seller broker branches (如港商麥格理、美商高盛、富邦、國泰等分點明細), latest branch trades, and cumulative flow trend for a Taiwan stock.
    Use when users ask:
    - '台積電 2330 最近有哪些券商主力分點在買？'
    - '查詢特定股票的關鍵券商營業部進出明細與累計趨勢'
    - '主力分點籌碼集中度'
    """
    logger.info(f"=== [Tool] get_broker_branch_trades called for: {ticker} (days: {days}) ===")
    data = _sd.fetch_broker_summary(ticker, days)
    trend = _sd.fetch_broker_trend(ticker)
    trades = _sd.fetch_broker_trades(ticker, limit=10)
    summary = _sd.format_broker_summary_markdown(data)
    return {
        "ticker": ticker,
        "days": days,
        "data": data,
        "trend": trend,
        "recent_trades": trades,
        "formatted_summary": summary
    }



@tool
def get_market_investing_calendars(category: str = "all") -> Dict[str, Any]:
    """
    Fetches forward-looking investing calendars:
    - US Major Corporate Earnings calendar (ORCL, ADBE, etc.)
    - Global Macroeconomic events calendar (CPI, Non-Farm Payrolls, PMI)
    - CME FedWatch official interest rate probabilities
    - Global commodities cyclical updates (Gold, Crude Oil, Copper)
    Use when users ask:
    - '本週有哪些重要美股財報？'
    - '近期有什麼重大總經數據要公布？'
    - '查詢 CME FedWatch 利率決策機率'
    - '黃金與原油等大宗商品走勢'
    """
    logger.info(f"=== [Tool] get_market_investing_calendars called for: {category} ===")
    normalized_category = _sd.normalize_calendar_category(category)
    data = _sd.fetch_calendar_data(normalized_category)
    summary = _sd.format_calendar_markdown(data, cat=normalized_category)
    return {
        "category": category,
        "data": data,
        "formatted_summary": summary
    }



@tool
def get_timestral_predictions_tool(ticker_or_type: str = "bullish", limit: int = 8) -> Dict[str, Any]:
    """
    Fetches Mistral Timestral-209M time-series foundation model 5-day stock forecasts and Monte Carlo risk intervals (P10 downside, P50 median target, P90 upside).
    Use when users ask:
    - 'Timestral 時序大模型預測'
    - '查詢 Mistral 209M 大模型看漲或看跌名單'
    - 'Timestral 蒙地卡羅風控區間'
    """
    logger.info(f"=== [Tool] get_timestral_predictions_tool called for: {ticker_or_type} ===")
    raw_arg = ticker_or_type.strip()
    is_bear = "bear" in raw_arg.lower() or "跌" in raw_arg
    is_mode = raw_arg.lower() in {"", "bullish", "bearish", "top", "看漲", "看跌", "避險"}
    ticker = None if is_mode or is_bear else raw_arg
    items = _sd.fetch_timestral_predictions("bearish" if is_bear else "bullish", limit, ticker)
    return {
        "model": "Mistral Timestral-209M",
        "direction": "bearish" if is_bear else "bullish",
        "count": len(items),
        "predictions": items
    }



@tool
def get_moirai_predictions_tool(direction: str = "bullish", limit: int = 8) -> Dict[str, Any]:
    """
    Fetches Salesforce MOIRAI-2 foundational time-series model 5-day stock forecast rankings and targets (bullish or bearish).
    - direction: 'bullish' (看漲) or 'bearish' (看跌/避險)
    Use when users ask:
    - 'MOIRAI-2 時序模型推薦標的'
    - 'Salesforce MOIRAI 大模型看漲或看跌清單'
    """
    logger.info(f"=== [Tool] get_moirai_predictions_tool called (direction={direction}, limit={limit}) ===")
    is_bear = str(direction or "bullish").strip().lower() in ("bear", "bearish", "看空", "看跌", "空")
    items = _sd.fetch_moirai_predictions("bearish" if is_bear else "bullish", limit)
    return {
        "model": "Salesforce MOIRAI-2",
        "direction": "bearish" if is_bear else "bullish",
        "count": len(items),
        "predictions": items
    }



@tool
def get_quant_screen_picks(
    direction: str = "bullish",
    models: Optional[str] = None,
    pe_range: Optional[str] = None,
    min_potential: Optional[float] = None,
    risk_reward: Optional[float] = None,
    ma60: Optional[str] = None,
    institutional: Optional[str] = None,
    limit: int = 10
) -> Dict[str, Any]:
    """
    Executes a multi-factor quantitative screener across fundamental and technical constraints:
    - direction: 'bullish' (看多) or 'bearish' (看空)
    - models: comma-separated AI models, e.g. 'TimesFM,Timestral,MOIRAI-2'
    - pe_range: e.g. '0-25'
    - min_potential: minimum forecast gain percentage, e.g. 5.0
    - risk_reward: minimum Risk/Reward ratio, e.g. 1.5
    - ma60: moving average support condition ('above', 'pullback', 'breakout')
    - institutional: institutional buying streak ('buying', 'foreign', 'trust', 'both')
    """
    logger.info(f"=== [Tool] get_quant_screen_picks called ===")
    items = _sd.fetch_quant_screen(
        direction=direction,
        models=models,
        pe_range=pe_range,
        min_potential=min_potential,
        risk_reward=risk_reward,
        ma60=ma60,
        institutional=institutional,
        limit=limit
    )
    return {
        "count": len(items),
        "picks": items
    }



@tool
def get_signal_alignment_tool(ticker: str) -> Dict[str, Any]:
    """
    Fetches the multi-source Signal Alignment card for a ticker, synthesizing consensus across:
    - Time-Series Foundation Models (TimesFM, Timestral, MOIRAI-2)
    - Taiwan Institutional Chips (Foreign & Trust streaks)
    - Intelligence Sentiment Stance
    - Industry Frontier Discovery Signals
    Use when users ask:
    - '台積電 2330 各模型與籌碼訊號一致度如何？'
    - '多指標共識評估'
    """
    logger.info(f"=== [Tool] get_signal_alignment_tool called for: {ticker} ===")
    data = _sd.fetch_signal_alignment(ticker)
    return {
        "ticker": ticker,
        "alignment_data": data
    }



@tool
def get_upcoming_earnings_calls_tool(market: str = "ALL", limit: int = 10) -> Dict[str, Any]:
    """
    Fetches upcoming corporate earnings calls (法人說明會 / 法說會) across Taiwan (TW), US, Japan (JP), and Korea (KR):
    - Dual timezone alignment
    - Days countdown
    - Presentation PDF and audio/video replay links
    Use when users ask:
    - '近期有哪些重量級法說會？'
    - '台股/美股即將召開法說會的清單與簡報'
    """
    logger.info(f"=== [Tool] get_upcoming_earnings_calls_tool called for: {market} ===")
    data = _sd.fetch_upcoming_earnings_calls(market, limit)
    return data



@tool
def get_ticker_earnings_calls_tool(ticker: str) -> Dict[str, Any]:
    """
    Fetches historical and upcoming earnings calls, executive guidance (revenue, gross margin, Capex), and slide deck PDF downloads for a specific ticker.
    Use when users ask:
    - '查詢特定公司歷史法說會與最新展望'
    - '下載法說會簡報 PDF'
    """
    logger.info(f"=== [Tool] get_ticker_earnings_calls_tool called for: {ticker} ===")
    data = _sd.fetch_ticker_earnings_calls(ticker)
    return data



@tool
def get_company_network_tool(ticker: str) -> Dict[str, Any]:
    """
    Fetches Taiwan Company Network official Ministry of Economic Affairs registration data:
    - Unified Business Number (統一編號 / 統編)
    - Paid-in capital (實收資本額)
    - Chairman / Board representative
    - Upstream holding companies and downstream subsidiaries / investment relations
    - Interactive corporate equity graph URL (web_url)
    Use when users ask:
    - '查詢台積電的統一編號、資本額與董監事'
    - '某公司的集團轉投資與子公司股權關係'
    """
    logger.info(f"=== [Tool] get_company_network_tool called for: {ticker} ===")
    data = _sd.fetch_company_network(ticker)
    if not isinstance(data, dict):
        data = {}
    data = _sd._sanitize_company_network_payload(data, ticker)
    web_url = data.get("web_url")
    return {
        "ticker": ticker,
        "web_url": web_url,
        "company_network": data
    }



@tool
def get_clef_stock_verdict_tool(ticker: str) -> Dict[str, Any]:
    """
    Fetches Clef-Flash System One Decision Model verdict:
    - Action probabilities: strong_buy, buy, hold_watch, avoid
    - Conviction score and favorable entry flag
    - Recommendation tag (e.g. 🟢建議佈局, 👀建議觀察, 🔴建議迴避)
    Use when users ask:
    - 'Clef 決策模型對台積電的評分是什麼？'
    - 'System One 勝率與動作機率預測'
    """
    logger.info(f"=== [Tool] get_clef_stock_verdict_tool called for: {ticker} ===")
    data = _sd.fetch_clef_stock_verdict(ticker)
    return data



@tool
def get_market_live_sessions_tool() -> Dict[str, Any]:
    """
    Fetches live real-time market trading session states across Taiwan (TWSE), Japan (TSE), and US (NYSE/NASDAQ):
    - Current session (pre_market, regular, lunch_break, after_hours, closed)
    - Seconds to next session transition and countdown
    - Tokyo Stock Exchange lunch break tracking
    Use when users ask:
    - '現在台股/美股/日股開盤了嗎？'
    - '距離開盤/收盤還有多久？'
    - '交易時段查詢'
    """
    logger.info("=== [Tool] get_market_live_sessions_tool called ===")
    data = _sd.fetch_market_sessions()
    return {
        "sessions": data
    }



@tool
def get_industry_chain(theme: str = "ALL") -> Dict[str, Any]:
    """
    Fetches the AI Industry Value Chain graph topology (Upstream/Midstream/Downstream nodes, current prices, potentials, and dependencies like 大客戶依賴, 資本開支):
    - Supported themes: ALL, CPO_OPTICAL (cpo), ADV_PACKAGING (cowos, pkg), POWER_COOLING (cooling, power), AI_CHIPS (chip, gpu), SERVER_ODM (server, odm), ROBOTICS (robot), HBM_STORAGE (hbm)
    Use when users ask:
    - '查詢 CPO 光互連/矽光子產業鏈上下游標的'
    - 'CoWoS 先進封裝供應鏈關係與關鍵台美股'
    - '散熱液冷或 AI 晶片價值鏈圖譜'
    """
    logger.info(f"=== [Tool] get_industry_chain called for theme: {theme} ===")
    canonical_theme = _sd.resolve_industry_theme(theme)
    data = _sd.fetch_industry_chain_graph(canonical_theme)
    summary = _sd.format_industry_chain_markdown(data)
    return {
        "theme": canonical_theme,
        "graph_data": data,
        "formatted_summary": summary,
    }



@tool
def get_tri_bullish_predictions_tool(limit: int = 8) -> Dict[str, Any]:
    """
    Fetches the Tri-Bullish Consensus stock leaderboard where all 3 foundational time-series models (Google TimesFM ∩ Mistral Timestral-209M ∩ Salesforce MOIRAI-2) simultaneously predict strong bullish gains.
    Use when users ask:
    - '有哪些三模型同步看漲的股票？'
    - 'TimesFM、Timestral 與 MOIRAI 同步看多的交集標的'
    - '三大時序模型共識推薦'
    """
    logger.info(f"=== [Tool] get_tri_bullish_predictions_tool called with limit: {limit} ===")
    items = _sd.fetch_tri_bullish_predictions(limit)
    summary = _sd.format_tri_bullish_markdown(items)
    return {
        "count": len(items),
        "predictions": items,
        "formatted_summary": summary,
    }



@tool
def get_discovery_signals_tool(limit: int = 6) -> Dict[str, Any]:
    """
    Fetches technological bottleneck breakthroughs, academic papers, and discovery radar signals (arXiv frontier breakthroughs mapped to Taiwan and US listed equities).
    Use when users ask:
    - '最新學術論文突破映射受惠股票'
    - '產業前沿技術雷達與突破候選標的'
    - '前沿論文發現訊號'
    """
    logger.info(f"=== [Tool] get_discovery_signals_tool called with limit: {limit} ===")
    signals = _sd.fetch_discovery_signals(limit)
    candidates = _sd.fetch_discovery_candidates(limit)
    papers = _sd.fetch_discovery_papers(min(limit, 5))
    summary = _sd.format_discovery_markdown({"signals": signals, "candidates": candidates, "papers": papers})
    return {
        "signals_count": len(signals),
        "candidates_count": len(candidates),
        "papers_count": len(papers),
        "signals": signals,
        "candidates": candidates,
        "papers": papers,
        "formatted_summary": summary,
    }



@tool
def get_portfolio_risk_xray_tool(tickers: str, window: int = 60) -> Dict[str, Any]:
    """
    Computes multi-market portfolio risk X-ray analysis, annualized total volatility, asset weights, and Euler Percentage Contribution to Volatility (PCV%), plus corporate action/jump alerts.
    - tickers: comma-separated or space-separated ticker symbols (e.g. '2330.TW,NVDA,2317.TW')
    - window: historical lookback window in trading days (default: 60)
    Use when users ask:
    - '幫我做投資組合風險 X 光片'
    - '計算我持股的年化波動度與歐拉風險貢獻 (PCV%)'
    - '多市場投資組合波動風險診斷'
    """
    logger.info(f"=== [Tool] get_portfolio_risk_xray_tool called for: {tickers} (window: {window}) ===")
    raw_list = re.split(r"[,;\s]+", (tickers or "").strip())
    ticker_list = [t.strip().upper() for t in raw_list if t.strip()]
    data = _sd.fetch_portfolio_risk_xray(ticker_list, window)
    summary = _sd.format_portfolio_risk_xray_markdown(data)
    return {
        "tickers": ticker_list,
        "window": window,
        "risk_data": data,
        "formatted_summary": summary,
    }



@tool
def get_stock_history_trajectory_tool(ticker: str, limit: int = 10) -> Dict[str, Any]:
    """
    Fetches the historical quantitative predictions trajectory and institutional chips flow across prior trading days for a specific stock.
    Use when users ask:
    - '查詢台積電 2330 過去幾天模型的預測目標價軌跡'
    - '個股歷史量化預測驗證與法人買賣超走勢'
    """
    logger.info(f"=== [Tool] get_stock_history_trajectory_tool called for: {ticker} ===")
    data = _sd.fetch_stock_history_trajectory(ticker, limit)
    summary = _sd.format_stock_history_markdown(data)
    return {
        "ticker": ticker,
        "history_data": data,
        "formatted_summary": summary,
    }



@tool
def get_model_performance_scorecard_tool(market: str = "ALL", horizon: int = 5) -> Dict[str, Any]:
    """
    Fetches the historical prediction accuracy scorecard and backtest metrics across time-series models (TimesFM, Timestral, MOIRAI-2).
    - market: 'ALL', 'TW', 'US', or 'JP'
    - horizon: forecast horizon in days (default: 5)
    Use when users ask:
    - '各時序大模型的預測準確率與回測計分卡'
    - 'TimesFM 或 Timestral 在台股/美股的勝率如何？'
    """
    logger.info(f"=== [Tool] get_model_performance_scorecard_tool called for market: {market} ===")
    data = _sd.fetch_model_performance_scorecard(market, horizon)
    summary = _sd.format_model_performance_markdown(data)
    return {
        "market": market,
        "horizon": horizon,
        "performance_data": data,
        "formatted_summary": summary,
    }



@tool
def get_canary_health_tool() -> Dict[str, Any]:
    """
    Fetches the real-time probe latency and health status across all 8 core upstream data sources (TWSE, TPEx, yfinance, Investing, Polymarket, BigGo, arXiv).
    Use when users ask:
    - '資料源連線正常嗎？'
    - '查詢金絲雀健康度與各資料源延遲'
    - '系統上游 API 狀態'
    """
    logger.info("=== [Tool] get_canary_health_tool called ===")
    data = _sd.fetch_canary_health()
    summary = _sd.format_canary_health_markdown(data)
    return {
        "health_data": data,
        "formatted_summary": summary,
    }



@tool
def get_podcast_intel_tool(limit: int = 8) -> Dict[str, Any]:
    """
    Fetches top tech & finance podcast entity discussions (OpenAI, Anthropic, NVIDIA, etc.) and latest episode AI takeaways.
    Use when users ask:
    - '科技財經 Podcast 最近在討論什麼？'
    - 'Podcast 熱門話題榜與單集摘要'
    """
    logger.info(f"=== [Tool] get_podcast_intel_tool called with limit: {limit} ===")
    data = _sd.fetch_podcast_intel(limit)
    summary = _sd.format_podcast_intel_markdown(data)
    return {
        "podcast_data": data,
        "formatted_summary": summary,
    }



@tool
def get_watchlist_tool() -> Dict[str, Any]:
    """
    Fetches the DuckDB cloud-synced watchlist and multi-model forecast tracking for user's watched tickers.
    Use when users ask:
    - '查詢我的雲端自選股'
    - '自選股清單與各標的最新潛力'
    """
    logger.info("=== [Tool] get_watchlist_tool called ===")
    data = _sd.fetch_watchlist()
    summary = _sd.format_watchlist_markdown(data)
    return {
        "watchlist_data": data,
        "formatted_summary": summary,
    }



@tool
def get_optimize_weights_tool(tickers: str, window: int = 60) -> Dict[str, Any]:
    """
    Computes optimal portfolio asset weights using StockData's ADMM asymmetric-turnover optimizer (/api/v1/risk/optimize-weights).
    - tickers: comma-separated or space-separated ticker symbols (e.g. '2330.TW,NVDA,2317.TW')
    - window: lookback trading days (default: 60)
    Use when users ask:
    - '幫我計算這幾檔股票的最佳投資組合權重比例'
    - 'ADMM 投資組合權重配置最佳化'
    """
    logger.info(f"=== [Tool] get_optimize_weights_tool called for: {tickers} ===")
    raw_list = re.split(r"[,;\s]+", (tickers or "").strip())
    ticker_list = [t.strip().upper() for t in raw_list if t.strip()]
    data = _sd.fetch_optimize_weights(ticker_list, window)
    summary = _sd.format_optimize_weights_markdown(data)
    return {
        "tickers": ticker_list,
        "window": window,
        "optimization_data": data,
        "formatted_summary": summary,
    }



@tool
def get_stockdata_institutional_flow_tool(ticker_or_mode: str = "top", limit: int = 10) -> Dict[str, Any]:
    """
    Fetches Taiwan Stock institutional investors (外資/投信/自營商) top net-buy rankings OR historical institutional flow time-series for a single ticker from StockData DuckDB.
    - ticker_or_mode: 'top' for market-wide institutional net-buy leaderboard, or a Taiwan ticker like '2330.TW' for historical daily flows.
    """
    logger.info(f"=== [Tool] get_stockdata_institutional_flow_tool called: {ticker_or_mode} ===")
    arg = (ticker_or_mode or "top").strip()
    if arg.lower() in ("top", "rank", "all", "排行", ""):
        items = _sd.fetch_institutional_top(limit)
        summary = _sd.format_institutional_flow_markdown(items, ticker=None)
        return {"mode": "top", "count": len(items), "items": items, "formatted_summary": summary}
    items = _sd.fetch_institutional_ticker_history(arg, limit)
    summary = _sd.format_institutional_flow_markdown(items, ticker=arg)
    return {"mode": "ticker", "ticker": arg, "count": len(items), "items": items, "formatted_summary": summary}



@tool
def get_platform_stats_and_models_tool() -> Dict[str, Any]:
    """
    Fetches 888 Stock Quant platform DuckDB statistics, active foundational model versions (TimesFM 3.0, Timestral-209M, MOIRAI-2), and Taiwan trading-day status.
    Use when users ask:
    - '目前量化平台追蹤幾檔股票？時序模型版本是什麼？'
    - '今天台股有開盤嗎？什麼時候休市？'
    """
    logger.info("=== [Tool] get_platform_stats_and_models_tool called ===")
    data = _sd.fetch_platform_stats()
    holidays = _sd.fetch_market_holidays("TW", limit=6)
    summary = _sd.format_platform_stats_markdown(data)
    return {
        "platform_stats": data,
        "upcoming_tw_holidays": holidays,
        "formatted_summary": summary,
    }



@tool
def manage_watchlist_tool(action: str = "get", ticker: str = "", tags: str = "") -> Dict[str, Any]:
    """
    Manages the DuckDB cloud-synced watchlist or computes Watchlist Risk X-Ray:
    - action: 'get' (list), 'xray' (watchlist risk xray), 'add' (requires ticker & optional STOCKDATA_API_KEY), 'delete' (requires ticker)
    """
    logger.info(f"=== [Tool] manage_watchlist_tool called: action={action}, ticker={ticker} ===")
    act = (action or "get").strip().lower()
    if act in ("xray", "risk"):
        res = _sd.fetch_watchlist_risk_xray()
        return {"action": "xray", "data": res}
    if act in ("add", "post", "delete", "remove", "del") and ticker.strip():
        return _sd.manage_watchlist_item(act, ticker.strip(), tags=tags)
    data = _sd.fetch_watchlist()
    return {"action": "get", "watchlist_data": data, "formatted_summary": _sd.format_watchlist_markdown(data)}

