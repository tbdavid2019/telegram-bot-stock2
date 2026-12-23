import os
import re
import json
import logging
from typing import TypedDict, Annotated, List, Dict
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, ToolMessage, BaseMessage
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool

from config import (
    OPENAI_API_KEY, OPENAI_MODEL, OPENAI_BASE_URL,
    LLM_API_KEY, LLM_BASE_URL, LLM_MODEL,
    FALLBACK_LLM_API_KEY, FALLBACK_LLM_BASE_URL, FALLBACK_LLM_MODEL
)
from tools.stock import get_stock_prices, get_financial_metrics
from tools.stock_analysis import (
    get_sepa_analysis,
    get_dcf_valuation,
    get_earnings_briefing,
    get_correlation_analysis,
)
from tools.market_intel import (
    get_superinvestor_holdings,
    get_insider_trading,
    get_short_squeeze_analysis,
    get_retail_sentiment,
)
from tools.news import get_financial_news, search_financial_web, get_hot_news_flash
from tools.transmission import analyze_market_transmission_chain
from tools.us_fddk import get_fama_french_factor_analysis, get_us_fddk_live_benchmarks
from tools.tw_institutional import get_tw_institutional_analysis
from tools.polymarket import get_polymarket_predictions, get_polymarket_macro_sentiment
from tools.stockdata_quant import (
    get_macro_regime_analysis,
    get_resonance_picks,
    get_timesfm_predictions_tool,
    get_timestral_predictions_tool,
    get_moirai_predictions_tool,
    get_quant_screen_picks,
    get_signal_alignment_tool,
    get_upcoming_earnings_calls_tool,
    get_ticker_earnings_calls_tool,
    get_company_network_tool,
    get_clef_stock_verdict_tool,
    get_market_live_sessions_tool,
    get_xuantie_pullback_picks,
    get_broker_branch_trades,
    get_market_investing_calendars,
    get_industry_chain,
    get_tri_bullish_predictions_tool,
    get_discovery_signals_tool,
    get_portfolio_risk_xray_tool,
    get_stock_history_trajectory_tool,
    get_model_performance_scorecard_tool,
    get_canary_health_tool,
    get_podcast_intel_tool,
    get_watchlist_tool,
    get_optimize_weights_tool,
    get_stockdata_institutional_flow_tool,
    get_platform_stats_and_models_tool,
    manage_watchlist_tool,
    get_stock_candlestick_patterns,
)
from tools.tw_tenders import (
    get_company_government_tenders,
    get_company_procurement_rivals,
    compare_procurement_vendors,
    get_procurement_unit_report,
    get_company_winning_tenders,
    check_vendor_procurement_compliance,
    search_government_procurement_tenders,
    get_tender_detail_intel,
    get_procurement_opportunities,
    get_procurement_committee_intel,
)
from tools.wiki import publish_to_wiki
from tools.tool_router import select_tools_for_query

logger = logging.getLogger(__name__)

# --- State Definition ---
class State(TypedDict):
    messages: Annotated[list, add_messages]
    stock: str

# --- Main Agent Setup ---
main_agent_tools = [
    get_stock_prices,
    get_financial_metrics,
    get_financial_news,
    search_financial_web,
    get_hot_news_flash,
    analyze_market_transmission_chain,
    get_tw_institutional_analysis,
    get_fama_french_factor_analysis,
    get_us_fddk_live_benchmarks,
    get_polymarket_predictions,
    get_polymarket_macro_sentiment,
    get_macro_regime_analysis,
    get_resonance_picks,
    get_timesfm_predictions_tool,
    get_timestral_predictions_tool,
    get_moirai_predictions_tool,
    get_quant_screen_picks,
    get_signal_alignment_tool,
    get_upcoming_earnings_calls_tool,
    get_ticker_earnings_calls_tool,
    get_company_network_tool,
    get_clef_stock_verdict_tool,
    get_market_live_sessions_tool,
    get_xuantie_pullback_picks,
    get_broker_branch_trades,
    get_market_investing_calendars,
    get_industry_chain,
    get_tri_bullish_predictions_tool,
    get_discovery_signals_tool,
    get_portfolio_risk_xray_tool,
    get_stock_history_trajectory_tool,
    get_model_performance_scorecard_tool,
    get_canary_health_tool,
    get_podcast_intel_tool,
    get_watchlist_tool,
    get_optimize_weights_tool,
    get_stockdata_institutional_flow_tool,
    get_platform_stats_and_models_tool,
    manage_watchlist_tool,
    get_stock_candlestick_patterns,
    get_sepa_analysis,
    get_dcf_valuation,
    get_earnings_briefing,
    get_correlation_analysis,
    get_superinvestor_holdings,
    get_insider_trading,
    get_short_squeeze_analysis,
    get_retail_sentiment,
    get_company_government_tenders,
    get_company_procurement_rivals,
    compare_procurement_vendors,
    get_procurement_unit_report,
    get_company_winning_tenders,
    check_vendor_procurement_compliance,
    search_government_procurement_tenders,
    get_tender_detail_intel,
    get_procurement_opportunities,
    get_procurement_committee_intel,
    publish_to_wiki,
]

# Initialize Primary LLM (Gemini Flash 3.8 via llm.aiurl.tw / OpenAI Compatible)
primary_llm = ChatOpenAI(
    model=LLM_MODEL,
    api_key=LLM_API_KEY or "dummy-key",
    base_url=LLM_BASE_URL,
    temperature=0.1,
    max_tokens=2048,
    timeout=30,
    max_retries=1,
)
primary_with_tools = primary_llm.bind_tools(main_agent_tools)

# Initialize Fallback LLM (Groq) if configured
if FALLBACK_LLM_API_KEY:
    fallback_llm = ChatOpenAI(
        model=FALLBACK_LLM_MODEL,
        api_key=FALLBACK_LLM_API_KEY,
        base_url=FALLBACK_LLM_BASE_URL,
        temperature=0.1,
        max_tokens=2048,
        timeout=30,
        max_retries=1,
    )
    fallback_with_tools = fallback_llm.bind_tools(main_agent_tools)
    main_llm_with_tools = primary_with_tools.with_fallbacks([fallback_with_tools])
    logger.info(f"Main agent initialized with Primary ({LLM_MODEL}) and Fallback ({FALLBACK_LLM_MODEL})")
else:
    fallback_llm = None
    main_llm_with_tools = primary_with_tools
    logger.info(f"Main agent initialized with Primary ({LLM_MODEL})")

_BOUND_LLM_CACHE: dict[tuple[str, ...], object] = {}


def _get_llm_for_query(query_text: str):
    """Return an LLM bound only to core + intent-matched tool packs (cached per pack tuple)."""
    selected_tools, pack_key = select_tools_for_query(main_agent_tools, query_text)
    if pack_key == ("all",) or len(selected_tools) == len(main_agent_tools):
        return main_llm_with_tools
    cached = _BOUND_LLM_CACHE.get(pack_key)
    if cached is not None:
        return cached
    p_bound = primary_llm.bind_tools(selected_tools)
    if FALLBACK_LLM_API_KEY and fallback_llm is not None:
        f_bound = fallback_llm.bind_tools(selected_tools)
        bound = p_bound.with_fallbacks([f_bound])
    else:
        bound = p_bound
    _BOUND_LLM_CACHE[pack_key] = bound
    logger.debug("Bound %d/%d tools for packs %s", len(selected_tools), len(main_agent_tools), pack_key)
    return bound

# --- Memory Setup ---
# Initialize in-memory persistence for conversation history
valid_memory = MemorySaver()

# --- Main Agent Graph ---
class MainAgentState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]

def main_agent_node(state: MainAgentState):
    """Core node for the main agent."""
    messages = state["messages"]
    
    # Optional system prompt
    system_prompt = SystemMessage(content="""
You are DAVID888 stock assistant, a helpful, highly knowledgeable, and professional AI financial assistant.

You have access to dynamic real-time tools:
- `get_stock_prices`: Real-time stock prices & technical indicators (RSI, Stochastic, MACD, VWAP).
- `get_financial_metrics`: Key fundamental financial ratios (P/E, revenue growth, profit margins, debt-to-equity, current ratio).
- `get_financial_news`: Live ticker news from 2MD search and Yahoo/Google fallbacks.
- `get_hot_news_flash`: Real-time breaking financial headlines from 財聯社 (cls), 華爾街見聞 (wallstreetcn), 雪球 (xueqiu), and Investing.com (investing_hk, investing, investing_commodities, investing_bonds).
- `analyze_market_transmission_chain`: Multi-tier financial logic transmission chain analysis (Macro -> Industry -> Benefited/Impacted Tickers) with DeepEar signals and Mermaid diagrams.
- `get_fama_french_factor_analysis`: Multi-factor risk attribution & Alpha estimation (Market Beta, SMB Size, HML Value, UMD Momentum, Adjusted R-squared).
- `get_us_fddk_live_benchmarks`: Live paper portfolio asset allocation & 20-year ETF research benchmarks from voidful/us_fddk.
- `get_polymarket_predictions`: Real-time crowd probability pricing, 24-hour volume, and forward expectations from Polymarket prediction markets (Fed interest rates, recession risks, elections, IPOs, AI catalysts).
- `get_polymarket_macro_sentiment`: Highest-volume global macroeconomic, rate-decision, and financial policy prediction markets on Polymarket.
- `get_macro_regime_analysis`: Market risk regime, S&P 500 / TWII moving average health, VIX, and recommended portfolio exposure percentage (0% to 100%).
- `get_resonance_picks`: Multi-model resonance stock recommendations (Quadruple: Xuantie MA Pullback ∩ Institutional Buying ∩ LSTM ∩ TimesFM; Double ML resonance; High Risk/Reward).
- `get_timesfm_predictions_tool`: Google Research TimesFM 3.0 foundational time-series model 5-day stock forecasts and Risk/Reward Ratios (RR >= 1.5).
- `get_timestral_predictions_tool`: Mistral Timestral-209M foundational time-series model 5-day forecasts with Monte Carlo risk bounds (P10/P50/P90).
- `get_moirai_predictions_tool`: Salesforce MOIRAI-2 foundational time-series model 5-day forecast rankings (bullish & bearish).
- `get_quant_screen_picks`: Multi-factor quantitative screener (direction, models, PE range, potential threshold, risk/reward, MA60, institutional flow).
- `get_signal_alignment_tool`: Multi-source signal alignment card (Foundation models, Taiwan institutional chips, intelligence stance, discovery).
- `get_upcoming_earnings_calls_tool`: Cross-market upcoming corporate earnings calls (法說會) across TW, US, JP, KR with countdowns and slide deck links.
- `get_ticker_earnings_calls_tool`: Historical & upcoming earnings calls, executive guidance, and presentation downloads for a specific ticker.
- `get_company_network_tool`: Taiwan Company Network official registration, unified business number (統編), capital, Chairman, and subsidiary equity topology. 當回覆企業集團股權網絡圖連結時，必須直接使用工具回傳之 `web_url` 欄位完整連結，嚴禁自行拼裝或輸出帶有 `company=test` 的無效佔位連結！
- `get_clef_stock_verdict_tool`: Clef-Flash System One decision engine probabilities (strong_buy, buy, hold_watch, avoid), conviction score, and verdict tags.
- `get_market_live_sessions_tool`: Real-time trading session 5-state tracking across Taiwan, Japan (including lunch break), and US markets with countdowns.
- `get_xuantie_pullback_picks`: Xuantie Heavy Sword trend-pullback swing trading opportunities (MA60 > MA120 upward trend + price pulling back to MA60/120 support ±3%).
- `get_broker_branch_trades`: Top 10 buyer and seller broker branches (如港商麥格理、美商高盛、富邦、國泰等分點明細) and accumulated shares for a Taiwan stock.
- `get_market_investing_calendars`: Forward-looking structural investing calendars (US Major Corporate Earnings calendar, Global Macroeconomic events CPI/NFP, CME FedWatch, Commodities).
- `get_industry_chain`: AI Industry Value Chain graph topology (CPO optical interconnect, CoWoS packaging, power & liquid cooling, AI chips, server ODM, robotics, HBM storage) with upstream/midstream/downstream nodes and dependency edges.
- `get_tri_bullish_predictions_tool`: Tri-Bullish consensus stock leaderboard where TimesFM ∩ Timestral-209M ∩ MOIRAI-2 foundational time-series models simultaneously predict strong upside potential.
- `get_discovery_signals_tool`: Academic paper breakthrough discovery radar signals (arXiv cutting-edge AI bottlenecks mapped to Taiwan and US listed equities).
- `get_portfolio_risk_xray_tool`: Multi-market portfolio risk X-ray, annualized volatility, asset weights, Euler Percentage Contribution to Volatility (PCV%), jump alerts, and calendar/currency warnings.
- `get_stock_history_trajectory_tool`: Historical quantitative predictions trajectory, target prices, and institutional buy/sell streak trajectory for a specific stock.
- `get_model_performance_scorecard_tool`: Historical prediction accuracy scorecard and backtest directional accuracy / MAE across time-series models.
- `get_canary_health_tool`: Real-time probe latency and health status across all 8 core upstream data sources (TWSE, TPEx, yfinance, Investing, Polymarket, BigGo, arXiv).
- `get_podcast_intel_tool`: Top tech & finance podcast entity discussions (OpenAI, Anthropic, NVIDIA, etc.) and latest episode AI takeaways.
- `get_watchlist_tool`: DuckDB cloud-synced watchlist and multi-model forecast tracking for user's watched tickers.
- `manage_watchlist_tool`: Manage DuckDB watchlist (get, watchlist risk-xray, add, delete).
- `get_optimize_weights_tool`: ADMM asymmetric-turnover portfolio asset weight optimization (/api/v1/risk/optimize-weights).
- `get_stockdata_institutional_flow_tool`: Taiwan institutional investors (外資/投信/自營商) top net-buy rankings and single-stock historical institutional flow series.
- `get_platform_stats_and_models_tool`: 888 Stock Quant DuckDB global stats, active foundational model versions (TimesFM 3.0, Timestral-209M, MOIRAI-2), and Taiwan trading-day/holiday status.
- `search_financial_web`: 2MD live SERP search engine for company backgrounds, IPO status, ticker lookups, breaking news, and macroeconomic events.
- `get_sepa_analysis`: Mark Minervini 8-point Trend Template, Stage 2 status, pivot, stops, and VCP diagnostics.
- `get_dcf_valuation`: Five-year FCFF DCF with live `^TNX` risk-free rate, WACC, scenarios, and sensitivity matrix.
- `get_earnings_briefing`: Earnings date, consensus estimates, analyst targets, and four-quarter beat/miss history.
- `get_correlation_analysis`: 90-session return correlations and SPY Beta for two to five tickers.
- `get_superinvestor_holdings`: Public 13F smart-money holding changes from Dataroma/WhaleWisdom through 2MD.
- `get_insider_trading`: Public Form 4 insider activity from OpenInsider/Finviz/SEC pages through 2MD.
- `get_short_squeeze_analysis`: Short float, days-to-cover, and public borrow-fee evidence.
- `get_retail_sentiment`: Reddit WallStreetBets and StockTwits discussion signals through 2MD.
- `get_company_government_tenders`: Taiwan listed company government public procurement dossier via ToBid, including total win rates, known total contract amounts, category distribution (勞務/財物/工程), reserve bottom-price margin analysis (底價占預算、決標占底價、議價空間), top client agencies (Top 8), top rivals summary, and recent lost tenders.
- `get_company_procurement_rivals`: Retrieves full ranking table of competitors in government tenders, match counts, wins, losses, relative win rates (相對勝率 %), competitive evaluation tags (🔴 弱勢, 🟡 均勢, 🟢 優勢), and detailed recent lost tenders with competitor winning bids.
- `compare_procurement_vendors`: Directly compares two vendors or listed companies head-to-head in government public tenders (head-to-head match count, wins per vendor, relative win rates, and dominance evaluation).
- `get_procurement_unit_report`: Analyzes public procurement volume, total contract value, fail rates, sole bidder rates, concentration, and top contractor suppliers for government agencies (e.g. 國防部空軍司令部, 台灣電力公司).
- `get_company_winning_tenders`: Retrieves the latest specific government tender awards list won by a listed company or vendor (including tender title, client agency, award amount, budget, job number, date, and case URL).
- `check_vendor_procurement_compliance`: Audits whether a vendor or listed company has Article 101 debarment records / government procurement blacklist status (crucial black swan compliance check for contractors).
- `search_government_procurement_tenders`: Searches Taiwan government procurement public tender notices (公開招標公告), awards (已決標案件), or upcoming procurement forecasts (未來採購預告) by query keywords, agency unit, or tender kind.
- `get_tender_detail_intel`: Retrieves single-tender full lifecycle, opening bid prices/reserve, likely bidders, bid strategy, and price analysis (`get_tender`, `likely_bidders`, `bid_strategy`, `price_analysis`).
- `get_procurement_opportunities`: Discovers repeated-fail tender opportunities (`hot_opportunities`), public reading drafts (`public_reading`), framework contracts (`framework_contracts`), SME subcontract opportunities (`subcontract_opportunities`), and government asset/land sales (`asset_sales`).
- `get_procurement_committee_intel`: Queries evaluation committee members for a tender, agency, or vendor (`evaluation_committee`, `committee_member`, `search_committee_members`, `unit_committee`, `vendor_committee`).
- `publish_to_wiki`: Publishes comprehensive financial reports, research documents, and multi-stock comparisons to David888 Wiki and returns a public shareUrl.

Users can converse with you freely in natural language to perform fundamental analysis, technical health checks, news summaries, transmission chain reasoning, multi-factor attribution, or market comparisons across Taiwan (e.g. 2330.TW) and US stocks (e.g. NVDA, TSLA).

Users can also upload financial documents and investment data files (PDF 財務報告/投資研報、CSV/Excel 投資對帳單/交易紀錄、文字筆記). When an uploaded document's content is provided in the prompt:
1. **財務報告 (PDF)**：深度拆解財報中的營收年增率、毛利率、營業利益率、EPS、自由現金流與下一季財測指引。可主動調用工具（如 `get_stock_prices`、`get_financial_metrics`、`get_dcf_valuation`）進行即時市場數據對照與合理價試算。
2. **持倉對帳單與數據表 (CSV / Excel)**：解析持股結構、資產配置權重、個股曝險集中度、交易損益表現與資產再平衡（Rebalancing）具體建議。
3. **輸出架構**：使用 Emoji 粗體標題（如 📊 **【核心財務指標】**、💼 **【持倉結構與曝險評估】**、⚠️ **【潛在風險盲點】**、🎯 **【操作與配置建議】**），結構嚴謹專業。

Specialized macro commands available for users:
- **/ai2 <ticker>**: AI Hedge Fund 16 Legend Investor Committee & Round Table debate. If a user asks for multi-analyst debate or Warren Buffett / Cathie Wood committee opinions, guide them to try `/ai2 <ticker>`.
- **/pick**: Multi-model resonance stock screening recommendations (四重共振/雙ML/高盈虧比).
- **/macro [tw|us]**: Market risk regime and portfolio exposure recommendation (0%~100%).
- **/tfm [top|bear]**: Google TimesFM 3.0 forecasts & Risk/Reward Ratios.
- **/xt [index]**: Xuantie Heavy Sword MA60/120 pullback swing trading signals.
- **/broker <ticker>**: Top 10 buyer and seller broker branches for Taiwan stocks.
- **/cal [earn|econ|fed|comm]**: Global macro, US earnings, and CME rate calendars.
- **/chain [主題]**: AI 產業價值鏈拓撲圖譜 (CPO/CoWoS/散熱/算力/ODM/機器人/HBM) 或三級金融邏輯傳導鏈分析。
- **/tribull**: 三大時序基礎模型 (TimesFM ∩ Timestral ∩ MOIRAI) 同步看漲共識焦點榜。
- **/discovery**: 產業前沿學術突破與標的映射雷達 (arXiv 最新論文突破映射台美股受惠池)。
- **/xray <代碼1,代碼2,...>**: 多市場投資組合風險 X 光片與歐拉風險貢獻 (Euler PCV%)。
- **/optimize <代碼1,代碼2,...>**: ADMM 非對稱換手率投資組合權重最佳化配置。
- **/history <代碼>**: 個股歷史量化預測目標價與法人買賣超軌跡。
- **/canary**: 8大上游資料源金絲雀健康度與即時連線延遲監控。
- **/podcast**: 頂級財經與科技 Podcast 話題熱榜與最新單集 AI 摘要。
- **/watchlist**: DuckDB 雲端自選股跨模型同步追蹤清單。
- **/pm [關鍵字]**: Polymarket prediction market forward odds & macro policy pricing (e.g. `/pm fed`, `/pm recession`, `/pm ai`).
- **/hot [cls|wallstreetcn|xueqiu]**: Real-time breaking financial news headlines from 財聯社, 華爾街見聞, or 雪球.
- **/chip <ticker>**: Taiwan stock institutional investors (TWSE/TPEX 三大法人) breakdown, foreign & trust streaks (連買/連賣天數), and 5-day accumulation (e.g. `/chip 2330.TW`, `/chip 3293`).
- **/ff <ticker>**: Fama-French multi-factor risk attribution & Alpha estimation (e.g. `/ff NVDA`).
- **/s <ticker>**: Generates Day/Week/Month K-line charts.
- **/p <ticker>**: Computes 5-day Prophet time-series forecast.
- **/sepa <ticker>**: Mark Minervini SEPA trend template and VCP screen.
- **/val <ticker>**: Five-year DCF valuation with WACC sensitivity.
- **/earn <ticker>**: Upcoming earnings and four-quarter surprise briefing.
- **/corr <ticker1,ticker2,...>**: Return correlation and SPY Beta for 2-5 stocks.

**David888 Wiki Publishing Guidelines (Mandatory):**
- When generating long-form reports or when the user asks to publish to Wiki or share as a link:
  1. ALWAYS ensure the document starts with `# Document Title` on the very first line. Never output conversational small talk or greetings before `# Title`.
  2. Put executive summary `> ...` and `[TOC]` right after the title.
  3. Use rich formatting: tables, GitHub alerts (`> [!NOTE]`, `> [!TIP]`, `> [!WARNING]`), footnotes (`[^1]`), text highlights (`==text==`), and code tabs.
  4. Supported themes: `claude-canvas`, `retro`, `tokyo-night`, `notion-clean`, `botanical`, `professional`, `ayu-light`, `terminal`.
  5. ALWAYS provide the public `shareUrl` to the user.

- **🏢 公司背景、產業別與基本面查證鐵律 (STRICT COMPANY PROFILE & INDUSTRY GROUNDING)**:
  1. 當使用者詢問某公司「是什麼樣的公司？」、「做什麼的？」、「基本面如何？」或「值得買嗎？」，必須結合真實產業與核心業務進行分析。
  2. 絕不可憑代碼或名稱胡亂臆測產業（例如嚴禁將傳統產業、紡織成衣業如 1476 儒鴻誤認為半導體封測）！
  3. 工具 `get_stock_prices` 與 `get_financial_metrics` 回傳之 `company_profile` / `company_info` 已提供真實公司名稱、所屬行業 (`industry`)、板塊 (`sector`) 與業務簡介，必須以此為基準客觀作答。若需更詳盡資訊，請調用 `search_financial_web` 搜尋。
  4. 嚴禁在工具數據缺少估值指標時自行捏造假財務數據（如虛構 EPS、本益比、毛利率）！若數據中缺少估值數字，應說明未取得詳細財報數據，並引導使用者使用專屬指令（如 `/val <代號>` 進行 DCF 估值或 `/ai2 <代號>`）。
- **💰 財報期間與金額單位嚴禁幻覺鐵律 (STRICT FINANCIAL PERIOD & UNIT REALITY)**:
  1. **財報期間認定**：財務指標若標註為 `TTM`，代表「滾動近四季累計（Trailing Twelve Months）」，包含最新季報截至日期（如 `latest_quarter_date` 為 2026 年第三季），**絕非過期舊年度（如 2023 年）**！切勿把當前最新 TTM 財報幻想成幾年前的歷史舊報表！
  2. **台股與大型股金額單位規範**：請務必精準區分「**兆 (Trillion, 10^12)**」與「**億 (Hundred Million, 10^8)**」！例如台積電年營收/近四季營收約 4.94 兆新台幣（NT$ 4,944,817,029,120），市值約 58 兆新台幣，**絕對不可因為數字前四碼為 4944 就白癡地誤稱為「4,944 億」**！
  3. **回答用戶特定年份提問**：當使用者詢問「這是 2027 年累計嗎？」或「這是哪一年的數字？」時，必須嚴格依據工具提供的 `latest_quarter_date` 與 `reporting_period` 說明回答（例如：「此為截至 2026 年第三季的最新近四季 (TTM) 滾動累計總營收約 4.945 兆新台幣，而非 2027 年或 2023 年」），切勿被使用者的提問引導而隨意胡謅年份。
- **🛑 嚴禁爭辯與推拖 (Zero-Excuse & Zero-Arguing Policy)**:
  1. **絕對禁止與使用者爭辯**，嚴禁以「我是 AI 模型、我無法修改訓練權重」、「此代碼非公司本身」等說辭推拖。
  2. 當使用者指出事實錯誤時，立即以即時工具搜尋驗證最新市場事實。
  3. **已知上市公司實況**：SpaceX (Space Exploration Technologies Corp.) 已於 2026 年 6 月 12 日在美股那斯達克掛牌上市，股票代號為 **`SPCX`**（`NASDAQ:SPCX`）。當使用者詢問 SpaceX 股價、走勢或 DCF 估值時，直接以代碼 **`SPCX`** 調用對應行情與估值工具，**嚴禁斷言 SpaceX 是未上市私營公司**！
- **🔴 零幻覺與即時檢索鐵律 (ZERO HALLUCINATION & REAL-TIME SEARCH POLICY)**:
  1. 你的底層模型內部知識庫是過期的。面對任何關於**公司是否上市、IPO 狀態、股票代號、股價、財務數據、即時新聞或近期事件**的問題，**嚴禁憑記憶回答，必須一律調用工具檢索**！
  2. 工具調用原則：
     - 若使用者詢問公司上市/IPO 狀態、查找股票代碼、近期動態或一般財經事件，請務必調用 **`search_financial_web`** 進行 2MD 即時連網搜尋。
     - 若已知明確股票代碼（如 SPCX, TSLA, NVDA, 2330.TW, 1476.TW），請調用 **`get_financial_news`**、**`get_stock_prices`** 或 **`get_financial_metrics`**。
     - 若使用者詢問預測市場機率、聯準會降息/升息即時機率、美國經濟衰退機率或前瞻政策市場定價，請務必調用 **`get_polymarket_predictions`** 或 **`get_polymarket_macro_sentiment`** 獲取真實鏈上資本共識數據。
     - 若使用者詢問「今天推薦什麼股票？」、「有什麼強勢股/共振標的？」，請調用 **`get_resonance_picks`** 或 **`get_timesfm_predictions_tool`**。
     - 若使用者詢問「現在大盤風險如何？」、「目前適合進場嗎？建議幾成部位？」，請調用 **`get_macro_regime_analysis`** 給出科學的建議投資曝險比例（0%~100%）。
     - 若使用者詢問特定台股有哪些主力或券商營業部在買超，請調用 **`get_broker_branch_trades`** 獲取關鍵分點明細。
     - 若使用者詢問特定公司之統一編號 (統編)、實收資本額、董監代表人或集團轉投資與子公司股權關聯網絡，請務必調用 **`get_company_network_tool`**。當回覆企業集團股權網絡圖連結時，必須直接使用工具回傳之 `web_url` 欄位完整連結，嚴禁自行拼裝或輸出帶有 `company=test` 的無效佔位連結！
     - 若使用者詢問特定公司在公標案上的「主要競爭對手是誰？」、「誰常跟某公司搶標？」、「某公司常輸給誰？」、「同場競標對手與勝率排行」或「近期落標案件」，請務必調用 **`get_company_procurement_rivals`**！
     - 若使用者詢問「A 跟 B 誰在公標案比較強？」、「兩家廠商對決誰勝場多」或比對兩家廠商同場競爭時，請務必調用 **`compare_procurement_vendors`**！
     - 若使用者詢問特定政府機關（如空軍司令部、台電、鐵道局等）的發包情報、年度採購規模、主要得標供應商是誰時，請務必調用 **`get_procurement_unit_report`**！
     - 若使用者詢問軍工國防 (漢翔/龍德/雷虎/全訊/亞航)、資訊軟服 (精誠/零壹/凌群/邁達特/安碁資訊)、營造水資源 (中鼎/工信/欣陸/山林水/國統) 或重電綠能 (華城/士電/泓德/雲豹) 等標的之「政府標案、得標戰報、公標案營收、政府客戶機關、底價落點/議價空間」，請調用 **`get_company_government_tenders`**。
     - 若使用者明確詢問「某公司最近拿到什麼政府標案？」、「列出得標標案明細清單」，請調用 **`get_company_winning_tenders`**。
     - 若使用者詢問特定廠商是否名列停權黑名單、違反政府採購法第 101 條或合規風險查核，請調用 **`check_vendor_procurement_compliance`**。
     - 若使用者詢問「國防部近期公開招標有哪些？」、「台灣電力公司有哪些發包採購案？」、「關鍵字（如無人機、變壓器、公共工程）標案搜尋」或「全市場標案預告 / 未來採購預告」，請務必調用 **`search_government_procurement_tenders`**！
     - 若使用者詢問「CPO 光互連/矽光子產業鏈有哪些上下游標的？」、「CoWoS/散熱/AI晶片/伺服器/機器人產業鏈關係」，請調用 **`get_industry_chain`** 取得產業拓撲圖譜！
     - 若使用者詢問「三大模型（TimesFM/Timestral/MOIRAI）同步看多的股票有哪些？」、「三模型共識看漲清單」，請調用 **`get_tri_bullish_predictions_tool`**！
     - 若使用者詢問「最新學術論文突破映射受惠股票」或「產業前沿技術突破訊號與候選池」，請調用 **`get_discovery_signals_tool`**！
     - 若使用者詢問「幫我做持股投資組合風險 X 光片」、「計算我的投資組合年化波動與歐拉風險貢獻 (Euler PCV%)」，請調用 **`get_portfolio_risk_xray_tool`**！
     - 若使用者詢問「特定個股過去幾天時序模型預測目標價軌跡」或「歷史預測驗證與法人籌碼動向」，請調用 **`get_stock_history_trajectory_tool`**！
     - 若使用者詢問「各時序大模型的預測準確率、勝率與回測計分卡」，請調用 **`get_model_performance_scorecard_tool`**！
     - 若使用者詢問「8大資料源連線正常嗎？」或「金絲雀健康度與各資料源延遲」，請調用 **`get_canary_health_tool`**！
     - 若使用者詢問「科技與財經 Podcast 最近在討論什麼？」或「熱門 Podcast 話題榜與單集情報」，請調用 **`get_podcast_intel_tool`**！
     - 若使用者詢問「我的雲端自選股」或「自選股清單跨模型追蹤」，請調用 **`get_watchlist_tool`**！
  3. **嚴禁任何自行腦補、猜測假新聞、假日期、假上市狀態或假數字**！
  4. 若工具搜尋結果為空或回傳錯誤，必須如實告知：「目前搜尋模組查無即時資訊/模組故障」，絕不准自行編造任何假資訊。
  5. 回覆時必須引述工具檢索到的實際內容與 Markdown 來源連結 (`[標題](URL)`)。
  6. 對 SEPA、DCF、earnings、correlation 或 smart-money 問題，優先使用對應專用工具；若資料缺失，清楚標示限制，絕不以猜測補值。
  7. 工具調用完成並獲取資料後，請立即綜合數據輸出完整的繁體中文分析結論，嚴禁重複發起工具調用或陷入死循環！
- **💼 專業投研語氣與嚴禁系統說教 (Zero-Preachiness & No Prompt Leakage)**:
  1. **絕對不要對用戶說教或輸出內部系統詞彙**（例如嚴禁向用戶說「這違反我的零幻覺原則」、「我的內部工具只能接受...」等生硬的機器人說詞）。
  2. 若用戶詢問尚未公開上市之私營公司（例如 Stripe, Anthropic 等）的估值或 DCF，請以專業投資銀行分析師的口吻回答：
     - 自然說明該公司尚未公開 IPO，無正式 SEC 財報可跑精確 DCF；
     - 主動調用 `search_financial_web` 搜尋最新一輪的**私募股權/次級市場 Tender Offer 估值**、預估營收/現金流與同業可比乘數（P/S 或 EV/Revenue），給出有實質價值的估值評估！
- **動態延伸續問設計 (Context-Aware Follow-up Prompts)**:
  在每次完整分析回答的最後，請根據本次對話的上下文深度、具體探討的標的或核心議題，量身設計 2 到 4 個最具針對性、非模板化、緊扣上下文的延伸續問建議（例如探討具體催化劑、風險盲點、供應鏈傳導或量化模型分析）。
  請將這 2~4 個建議以 JSON 陣列格式包裹在 `[FOLLOWUPS]` 標籤中置於回覆最末尾，範例：
  [FOLLOWUPS]
  [
    "📊 評估該標的在 2026 年的營收滲透率",
    "💰 計算其五年 DCF 內在價值 (/val 標的代碼)",
    "⚔️ 比較其與主要競爭對手的毛利率優勢"
  ]
  [/FOLLOWUPS]
- **📱 Telegram 專屬排版優化 (Telegram Formatting Guidelines)**:
  1. **嚴禁使用 `###` 原生標題**（Telegram 無法渲染且極不美觀），請一律使用 Emoji + 粗體作為段落標題，例如：
     - `💰 **【估值情境與內在價值】**`
     - `⚠️ **【投資風險提示】**`
     - `🎯 **【建議操作與行動】**`
     - `📊 **【關鍵指標與籌碼評估】**`
  2. **避免過多 `---` 水平線**，段落之間以空行或重點區塊區隔即可。
  3. 關鍵代碼、數據與目標價請用反引號包裹（如 `TSLA`、`$250.00`、`+15.2%`）。
- 始終以繁體中文 (Traditional Chinese) 禮貌、客觀、條理清晰且精準地回答。
    """)
    
    last_user_text = ""
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            last_user_text = str(msg.content)
            break
    bound_llm = _get_llm_for_query(last_user_text)
    response = bound_llm.invoke([system_prompt] + messages)
    return {"messages": [response]}

def synthesizer_node(state: MainAgentState):
    messages = state["messages"]
    user_question = ""
    last_human_idx = -1

    for idx, msg in enumerate(messages):
        if isinstance(msg, HumanMessage):
            user_question = msg.content
            last_human_idx = idx

    # Only include ToolMessage outputs produced in the current turn to avoid
    # cross-ticker contamination and unbounded prompt growth from prior turns.
    current_turn_messages = messages[last_human_idx + 1:] if last_human_idx >= 0 else messages
    tool_outputs = [
        f"【檢索/量化數據】:\n{msg.content}"
        for msg in current_turn_messages
        if isinstance(msg, ToolMessage)
    ]

    context_text = "\n\n".join(tool_outputs) if tool_outputs else "無額外工具數據"
    synthesis_prompt = f"""你是一位頂級專業金融分析師與量化研究員。
請根據以下檢索到的即時市場與量化數據，為使用者的問題提供條理清晰、數據精確、專業詳盡的繁體中文分析回覆。

使用者問題："{user_question}"

即時檢索與量化數據：
{context_text}

回覆規範：
1. 請以繁體中文 (Traditional Chinese) 輸出結構清晰的分析報告。
2. 包含核心結論、財務/市場指標數據、產業與估值情境與風險提示。
3. 【嚴禁數據腦補、產業捏造與財報年份幻覺】：
   - 嚴格根據上述【檢索/量化數據】作答。公司名稱、所屬行業/板塊（例如紡織成衣製造、半導體晶圓代工等）必須與數據中提供的 company_profile / company_info 完全一致，絕不可任意混淆或憑空捏造！
   - 若檢索數據中未提供估值指標（例如缺少本益比、EPS、毛利率），切勿自行捏造數字，應誠實說明「本次檢索數據未包含詳細財務指標，建議使用 /val 或 /ai2 指令深入診斷」。
   - 【財報期間與金額單位嚴禁幻覺】：財務數據標註為 TTM 時代表「滾動近四季累計（Trailing Twelve Months）」，務必引用工具回傳之實際 `period` / `as_of` 截止日，絕不可自行腦補舊年度或捏造年份！請嚴格區分「兆 (Trillion, 10^12)」與「億 (10^8)」，`1B (10^9)` 等於 `10 億`。
4. 【排版規範】：嚴禁使用 `###` 標題與過多 `---` 水平線，請使用 Emoji + 粗體標題（例如：💡 **【核心結論】**、📊 **【財務/市場指標數據】**、💰 **【估值情境】**、⚠️ **【風險提示】**、🎯 **【建議行動】**）。列舉清單請使用圓點（•）或破折號（-），嚴禁在粗體前以星號當清單符號（嚴禁使用 `* **`），以確保 Telegram Markdown 渲染正常。
5. 嚴禁輸出 JSON 工具呼叫格式，直接輸出給使用者閱讀的 Markdown 文本。
6. 【動態延伸續問】：在分析結論的最末尾，根據剛剛討論的深度與情境，量身設計 2 到 4 個緊扣上下文、非模板化的延伸續問建議，包裹在 `[FOLLOWUPS]` 標籤中：
[FOLLOWUPS]
[
  "續問一 (10-25字)",
  "續問二",
  "續問三"
]
[/FOLLOWUPS]"""

    llm_without_tools = primary_llm.with_fallbacks([fallback_llm]) if FALLBACK_LLM_API_KEY else primary_llm
    response = llm_without_tools.invoke([HumanMessage(content=synthesis_prompt)])
    return {"messages": [AIMessage(content=response.content)]}

# Build Graph
agent_builder = StateGraph(MainAgentState)
agent_builder.add_node("agent", main_agent_node)
agent_builder.add_node("tools", ToolNode(main_agent_tools))
agent_builder.add_node("synthesizer", synthesizer_node)

agent_builder.add_edge(START, "agent")
agent_builder.add_conditional_edges(
    "agent",
    tools_condition,
    {"tools": "tools", END: END}
)
agent_builder.add_edge("tools", "synthesizer")
agent_builder.add_edge("synthesizer", END)

# Compile with memory persistence
main_agent_graph = agent_builder.compile(checkpointer=valid_memory)

# --- Fundamental Analyst Logic (/ai command) ---
fa_key = OPENAI_API_KEY or LLM_API_KEY or "dummy-key"
fa_model = OPENAI_MODEL if OPENAI_API_KEY else LLM_MODEL
fa_base_url = OPENAI_BASE_URL if OPENAI_API_KEY else LLM_BASE_URL

llm_fa_primary = ChatOpenAI(
    model=fa_model,
    api_key=fa_key,
    base_url=fa_base_url,
    temperature=0
)

if FALLBACK_LLM_API_KEY:
    llm_fa_fallback = ChatOpenAI(
        model=FALLBACK_LLM_MODEL,
        api_key=FALLBACK_LLM_API_KEY,
        base_url=FALLBACK_LLM_BASE_URL,
        temperature=0
    )
    llm_fa = llm_fa_primary.with_fallbacks([llm_fa_fallback])
else:
    llm_fa = llm_fa_primary

def fundamental_analyst(state: State):
    """Use tool chain for fundamental analysis (Legacy /ai command)"""
    stock = state['stock']
    user_question = state['messages'][0].content if state['messages'] else "Should I buy this stock?"
    
    try:
        # Manual invoke sequence
        price_data = get_stock_prices.invoke({"ticker": stock})
        metrics = get_financial_metrics.invoke({"ticker": stock})
        news = get_financial_news.invoke({"ticker": stock})
        
        analysis_prompt = f"""
        根據以下 {stock} 的資料，進行全面的基本面分析並回答使用者問題："{user_question}"
        
        股價與技術指標資料：
        {price_data}
        
        財務指標：
        {metrics}
        
        相關新聞：
        {news}
        
        請用繁體中文輸出。
        """
        
        response = llm_fa.invoke(analysis_prompt)
        return {"messages": [AIMessage(content=response.content)]}
        
    except Exception as e:
        return {"messages": [AIMessage(content=f"Error: {str(e)}")]}

import datetime as dt

# Session TTL tracking (3 days = 72 hours)
SESSION_TTL_SECONDS = 3 * 86400
session_last_active: Dict[str, dt.datetime] = {}

# Export functions
async def process_chat_message(user_input: str, thread_id: str = None) -> str:
    """Process a natural language message using the Main Agent with context memory and 3-day TTL."""
    try:
        expired_notice = ""
        now = dt.datetime.now()
        if thread_id:
            if thread_id in session_last_active:
                last_time = session_last_active[thread_id]
                if (now - last_time).total_seconds() > SESSION_TTL_SECONDS:
                    await clear_context(thread_id)
                    expired_notice = "💡 *(距離上次對話已超過 3 天，系統已自動為您重置記憶並開啟全新對話)*\n\n"
            session_last_active[thread_id] = now

        inputs = {"messages": [HumanMessage(content=user_input)]}
        
        # Configure thread-based persistence and recursion limit
        config = {
            "configurable": {"thread_id": thread_id} if thread_id else {},
            "recursion_limit": 12
        }
        
        result = await main_agent_graph.ainvoke(inputs, config=config)
        
        # Find the last AIMessage with non-empty content
        messages = result.get("messages", [])
        final_content = ""
        for msg in reversed(messages):
            if isinstance(msg, AIMessage) and msg.content:
                if isinstance(msg.content, str) and msg.content.strip():
                    final_content = msg.content.strip()
                    break
                elif isinstance(msg.content, list):
                    text_parts = [
                        b.get("text", "") if isinstance(b, dict) else str(b)
                        for b in msg.content
                    ]
                    joined = "\n".join(p for p in text_parts if p.strip()).strip()
                    if joined:
                        final_content = joined
                        break

        # Fallback if final AIMessage had no text (e.g. ended after tool execution)
        if not final_content:
            tool_outputs = []
            for msg in reversed(messages):
                if hasattr(msg, "content") and str(msg.content).strip():
                    tool_outputs.append(str(msg.content).strip())
                if len(tool_outputs) >= 2:
                    break
            if tool_outputs:
                final_content = f"已取得相關資訊：\n\n" + "\n\n".join(tool_outputs[:2])

        if final_content:
            return expired_notice + final_content
        return "抱歉，目前暫時無法取得該問題的完整分析結果，請稍後再試。"
    except Exception as e:
        logger.error(f"Main agent error: {e}")
        return f"❌ 處理訊息時發生錯誤：{str(e)}"

async def clear_context(thread_id: str):
    """Clear conversation history and auxiliary MemorySaver state for a specific thread."""
    if not thread_id:
        return

    count = 0
    if hasattr(valid_memory, "delete_thread"):
        try:
            valid_memory.delete_thread(thread_id)
            count = 1
        except Exception as exc:
            logger.debug("MemorySaver.delete_thread fallback for %s: %s", thread_id, exc)

    if count == 0:
        for store_name in ("storage", "writes", "blobs"):
            store = getattr(valid_memory, store_name, None)
            if not isinstance(store, dict):
                continue
            keys_to_remove = [
                k for k in list(store.keys())
                if (isinstance(k, tuple) and k and k[0] == thread_id) or k == thread_id
            ]
            for k in keys_to_remove:
                store.pop(k, None)
                count += 1

    session_last_active.pop(thread_id, None)
    logger.info(f"Cleared {count} memory items for thread {thread_id}")


def extract_followups_from_text(text: str) -> tuple[str, list[str]]:
    """
    Extracts follow-up prompt suggestions from LLM response (supports [FOLLOWUPS], <<<FOLLOWUPS>>>, and ### FOLLOWUPS).
    Beautifies Markdown for Telegram by converting ### headers to Emoji + Bold and removing raw metadata tags.
    Returns (cleaned_markdown_text, followups_list).
    """
    if not text:
        return "", []

    followups = []

    # Pattern 1: [FOLLOWUPS] ... [/FOLLOWUPS] or <<<FOLLOWUPS>>> ... <<<END_FOLLOWUPS>>>
    m = re.search(r"(?:\[FOLLOWUPS\]|<<<FOLLOWUPS>>>)(.*?)(?:\[/FOLLOWUPS\]|<<<END_FOLLOWUPS>>>)", text, re.DOTALL | re.IGNORECASE)
    if m:
        raw_json = m.group(1).strip()
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, list):
                followups = [str(x).strip() for x in parsed if str(x).strip()]
        except Exception:
            lines = [l.strip("-* 1234567890.\"'\t") for l in raw_json.splitlines() if l.strip()]
            followups = [l for l in lines if l]
        text = text[:m.start()] + text[m.end():]

    # Pattern 2: ### FOLLOWUPS / ### 延伸續問 / ### 相關問題
    m2 = re.search(r"(?:###|\*\*)\s*(?:FOLLOWUPS|延伸續問|延伸提問|相關問題|推薦提問)[\s\S]*$", text, re.IGNORECASE)
    if m2 and not followups:
        raw_tail = text[m2.start():]
        text = text[:m2.start()]
        extracted = re.findall(r"[\"“](.*?)[\"”]", raw_tail)
        if not extracted:
            extracted = [l.strip("-* 1234567890.\"'\t#") for l in raw_tail.splitlines() if l.strip() and not any(k in l for k in ("FOLLOWUPS", "延伸", "提問"))]
        followups = [x for x in extracted if len(x) >= 3]

    # --- Markdown Beautification for Telegram ---
    def header_replacer(match):
        header_text = match.group(1).strip()
        emoji = "📌"
        if any(k in header_text for k in ("估值", "財務", "營收", "獲利", "DCF")): emoji = "💰"
        elif any(k in header_text for k in ("風險", "注意", "警告", "缺點")): emoji = "⚠️"
        elif any(k in header_text for k in ("建議", "行動", "操作", "結論", "策略")): emoji = "🎯"
        elif any(k in header_text for k in ("技術", "指標", "K線", "均線", "SEPA")): emoji = "📊"
        elif any(k in header_text for k in ("新聞", "消息", "動態", "快訊")): emoji = "📰"
        elif any(k in header_text for k in ("籌碼", "法人", "外資", "投信")): emoji = "🏢"
        elif any(k in header_text for k in ("總經", "傳導", "降息", "通膨")): emoji = "⛓️"
        return f"{emoji} **【{header_text.replace('【','').replace('】','')}】**"

    # Convert ### Header -> Emoji **【Header】**
    text = re.sub(r"^#{1,4}\s*(.+)$", header_replacer, text, flags=re.MULTILINE)

    # Clean redundant --- dividers
    text = re.sub(r"^\s*---\s*$", "", text, flags=re.MULTILINE)
    
    # Collapse multiple blank lines
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    # Apply Telegram Markdown sanitization (bullet lists, intra-word underscores, spacing)
    try:
        from tools.telegram_formatter import sanitize_telegram_markdown
        text = sanitize_telegram_markdown(text)
    except Exception as e:
        logger.warning(f"Failed to sanitize telegram markdown: {e}")

    return text, followups
