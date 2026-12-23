# AGENTS.md - Repository Guidelines for AI Coding Agents (Codex / AGY / Antigravity)

This document contains instructions, architectural rules, code conventions, and constraints for AI coding agents (such as Antigravity / AGY, Codex, Claude Code, and Cursor) working within the `telegram-bot-stock2` repository.

---

## 🎯 Project Overview & Core Mission

`telegram-bot-stock2` is an asynchronous Telegram bot built with Python (`python-telegram-bot` v20+) providing real-time stock quotes, technical K-line charts, Prophet time-series forecasts, fundamental indicator evaluations, and an **AI Hedge Fund Investment Committee** powered by 16 legend investor personas with multi-round round table debates.

- **Primary Repository**: `https://github.com/tbdavid2019/telegram-bot-stock2.git`
- **Default Git Author**: `tbdavid2019 <tbdavid2019@gmail.com>`
- **Docker Image**: `tbdavid2019/telegram-bot-stock2:latest`

---

## 🏗️ Repository Structure & Module Responsibilities

```
telegram-bot-stock2/
├── main.py                   # Application entry point; registers PTB command & message handlers
├── config.py                 # Environment variables loader & service URL constants
├── ai_core.py                # LangGraph StateGraph engine (Main Conversational Agent + Memory + Tools)
├── handlers/
│   ├── ai_cmds.py            # Handlers for /ai, /ai2 (16 gurus), roundtable, backtest, /llm
│   ├── stock_cmds.py         # Handlers for /s (K-lines), /n (US news), /ny (TW news), /p (Prophet)
│   └── general.py            # Handlers for /start (memory reset + keyboard), /h (tools help), text routing
├── tools/
│   ├── ai_hedge_fund.py      # AI Hedge Fund API v2 client, payload builders & formatter
│   ├── cache_util.py         # Thread-safe TTLCache & SingleFlight anti-thundering-herd utilities
│   ├── file_intel.py         # Google Magika local file identification & parser (PDF, CSV, Excel, TXT)
│   ├── telegram_formatter.py # 3-tier Telegram HTML/Markdown/Plain delivery, cards & get_target_message
│   ├── stock.py              # LangChain tools: get_stock_prices, get_financial_metrics
│   ├── stock_analysis.py     # Quant tools: SEPA, DCF valuation, earnings briefing, correlation
│   ├── market_intel.py       # Smart money & sentiment: 13F, Form 4, short squeeze, retail sentiment
│   ├── transmission.py       # Transmission chain & DeepEar signals: analyze_market_transmission_chain
│   ├── polymarket.py         # Polymarket Gamma/CLOB crowd odds & macro predictions via 2MD
│   ├── stockdata_quant.py    # 888 Stock Quant Platform fetchers, caches & backward-compat re-exports
│   ├── stockdata_formatters.py # Pure Telegram HTML card formatters for StockData payloads
│   ├── stockdata_tools.py    # LangChain @tool wrappers for StockData endpoints
│   ├── tool_router.py        # Intent-based tool pack router (core + 7 domain packs for 58 tools)
│   ├── tw_stocker.py         # Live TWSE STOCK_DAY / TPEx tradingStock OHLCV fallback + voidful/tw_stocker archive fallback
│   ├── tw_institutional.py   # TWSE/TPEX institutional investors (T86/QFIIS/3itrade) official chip tracker
│   ├── tw_tenders.py         # Taiwan government procurement tenders & Article 101 compliance via ToBid MCP
│   ├── us_fddk.py            # Fama-French multi-factor analysis & ETF live paper benchmarks (voidful/us_fddk)
│   ├── news.py               # News tools: 2MD news, NewsNow hot news (CLS, WallstreetCN, Xueqiu, Investing RSS)
│   └── wiki.py               # LangChain tool & helper: publish_to_wiki (David888 Wiki REST API)
├── check_and_update_yfinance.sh # Canonical yfinance checker, commit/push and Docker redeploy flow
├── auto_update_yfinance.sh   # Legacy cron compatibility wrapper for the canonical checker
├── deploy.sh                 # Docker build, tag, run, and push script
├── docker-run.sh             # Local Docker launch script using .env
├── Dockerfile                # Debian-slim Python 3.13 image with gcc/g++ for Prophet
├── requirements.txt          # Python dependencies
├── AGENTS.md                 # Agent instructions (this file)
├── CHANGELOG.md              # Detailed version history
└── README.md                 # User-facing documentation
```

---

## 🚨 Critical Rules for AI Agents (MUST ALWAYS FOLLOW)

### 1. 🛑 Zero-Excuse & Zero-Arguing Policy (嚴禁推拖與爭辯)
- **NEVER** argue with the user or lecture the user by saying "身為 AI 助理，我無法修改模型權重/訓練資料" or claiming a listed ticker is not real.
- When the user points out a factual discrepancy, correction, or says you are mistaken:
  1. **Immediately use search tools (`search_financial_web` / 2MD API)** to look up the latest live reality.
  2. Ground your response on actual live facts.
  3. Update relevant project rule files (`AGENTS.md`, `README.md`, configs) so future actions stay aligned.

### 2. 🌐 Zero-Hallucination & Live Reality Rule (零幻覺與即時檢索鐵律)
- Your internal static training weights have a knowledge cutoff and **MUST NOT** be trusted for:
  - Real-time stock prices, tickers, and financial market quotes.
  - Corporate IPO / listing status (e.g. SpaceX, Stripe, new market entrants).
  - Recent corporate actions, acquisitions, earnings reports, or breaking news.
- **SpaceX Listing Reality**:
  - **SpaceX (Space Exploration Technologies Corp.) has been publicly traded on Nasdaq under ticker `SPCX` (`NASDAQ:SPCX`) since June 12, 2026** (IPO price $135/share, ~$1.77T valuation).
  - **NEVER** argue that SpaceX is an unlisted private company or that SPCX is only a SPAC ETF.
  - Always resolve `SpaceX` / `SPCX` to `SPCX` (`NASDAQ:SPCX`).

### 3. ❌ Dify API is Permanently Discontinued
- The external Dify service (`http://llm.glsoft.ai/v1/chat-messages`) has been decommissioned.
- **NEVER** re-introduce Dify API calls, `DIFY_API_KEY`, or `DIFY_BASE_URL` into this repository.
- Natural language queries (`/llm` or plain text messages) are routed through the **LangGraph Main Conversational Agent** in `ai_core.py`.

### 4. ⏳ Session Context Memory & 3-Day Auto-Expiration (72h TTL)
- **Persistence Mechanism**: Uses LangGraph `MemorySaver` keyed by Telegram `chat_id` (`thread_id`).
- **3-Day Auto-Expiration**: When a user's idle time exceeds 3 days (72 hours), the system automatically invokes `clear_context(thread_id)` upon next query and prepends `💡 *(距離上次對話已超過 3 天，系統已自動為您重置記憶並開啟全新對話)*\n\n`.
- **Manual Reset**: Users can explicitly clear context anytime using `/new`, `/clear`, or `/start`.

### 5. 🏛️ AI Hedge Fund API v2 (`/ai2`) Standards
- **Base URL**: `https://hedgeapi.afpicapital.com` (configurable via `AI2_BASE_URL` / endpoint-specific variables).
- **Endpoints**: `/api/analysis`, `/api/analysis/async`, `/api/task/{task_id}`, `/api/round_table`, `/api/backtest/grid`, `/api/backtest/runs/{run_id}`, `/api/health`.
- **All 16 Analyst Personas**:
  - `warren_buffett`, `charlie_munger`, `ben_graham`, `cathie_wood`, `bill_ackman`, `nancy_pelosi`, `michael_burry`, `peter_lynch`, `phil_fisher`, `wsb`, `technical_analyst`, `fundamentals_analyst`, `sentiment_analyst`, `valuation_analyst`, `stanley_druckenmiller`, `decision_model`.
- **Request Payload Parameters**:
  - `tickers`: Ticker string or comma-separated ticker string (e.g., `"TSLA,NVDA"`, `"2330.TW"`, `"0001.HK"`).
  - `selectedAnalysts`: Array containing registry keys; an empty array uses all 16 analysts.
  - `modelName`: Required by the live Swagger contract; default project value is `openai/gpt-oss-20b`.
  - `modelProvider`: Default project value is `Groq`; `clef-flash` models use `TypeSafe`.
  - `enableRoundTable`: Boolean controlling committee debate.
  - `roundTableRounds`: Integer from 1 to 3.
  - `initialCash`: Starting portfolio cash (default: 100,000.0, minimum: 100.0). Supports aliases `initial_cash`, `initialCapital`, `capital`, `cash`. Directly controls risk manager position limits and recommended shares.
  - `portfolio`: Optional dated snapshot with `as_of`, `cash`, `currency`, and signed `positions`.
  - `pointInTime`: Optional strict historical availability filtering.
  - `startDate` / `endDate`: Optional `YYYY-MM-DD` analysis window.
- **Response Structure**:
  - `decisions`: Execution action (`buy`, `sell`, `short`, `hold`), confidence score, share quantity, and rationale.
  - `round_table`: Committee `consensus_view`, `dissenting_opinions`, and `discussion_summary`.
  - `analyst_signals`: Individual signals, confidence, and reasoning per persona.
  - `point_in_time`: Coverage, exclusions, cutoff and survivorship-bias disclosure when enabled.
- **Language**: Output is bilingual (English and Traditional Chinese `【繁體中文解析】`). Responses sent to Telegram users should emphasize Traditional Chinese.

### 6. ⚡ Async & Event Loop Safety (python-telegram-bot v20+)
- PTB handlers are `async def`.
- Any blocking synchronous operations (e.g. `yf.download`, `t.history`, `t.info`, `matplotlib` plotting, `Prophet.fit/predict`, `BeautifulSoup` network scraping) **MUST NEVER** be run directly in the async handler.
- Always use `await loop.run_in_executor(None, synchronous_fn)` to offload blocking tasks to worker threads.

### 7. 📈 yfinance & Pandas MultiIndex Compatibility
- Modern versions of `yfinance` (>=0.2.44, 1.6.0+) often return DataFrames with `pd.MultiIndex` columns (e.g. `('Close', 'TSLA')`).
- Always flatten columns immediately after `yf.download`:
  ```python
  if isinstance(df.columns, pd.MultiIndex):
      df.columns = df.columns.get_level_values(0)
  elif len(df.columns) > 0 and isinstance(df.columns[0], tuple):
      df.columns = [i[0] for i in df.columns]
  ```
- Always ensure Series are coerced to numeric (`pd.to_numeric(..., errors='coerce')`) before calculating indicators or sending to `matplotlib`.

### 8. 🌐 2MD Web Reader, Financial Search & Anti-Thundering-Herd Architecture
- **Purpose**: High-speed, rate-limit resilient news search & reader service for financial queries.
- **Endpoints Strategy**:
  - **Primary**: `https://2md.david888.com/`
  - **Backup 1**: `https://2md.glsoft.ai/`
  - **Backup 2**: `https://create360.ai/`
- **Timeouts & Resilience**:
  - Search: Timeout set to **8.5s** (provides sufficient headroom for SERP retrieval).
  - Reader: Timeout set to **12.0s**.
- **Anti-Thundering-Herd & Caching Policy (`tools/cache_util.py`)**:
  - **SingleFlight (Request Coalescing)**: Any 2MD or external query must pass through `SingleFlight` to ensure concurrent identical queries share a single execution rather than bombarding upstreams.
  - **Tiered TTLCache**: News searches (10m), full-text articles (1h), 13F holdings (2h), Form 4 (30m), short squeeze (20m).
  - **Stale-While-Revalidate**: If all 2MD endpoints timeout, return stale cache data if present to prevent cascading failures to scraping fallbacks.
- **Fallback Sequence**: Always prioritize 2MD Search -> Investing.com RSS -> yfinance news API -> Yahoo Finance direct scraper -> Google News.

### 9. 💬 Telegram Message Length & Markdown Fallback
- Telegram enforces a strict **4096 character limit** per message.
- For lengthy outputs (such as `/ai2` 16-guru breakdown and committee debate), split the content into logical sequential messages.
- Always wrap markdown sends in a try/except block to fallback to plain text if Markdown syntax errors occur (e.g. unescaped underscores or brackets from external data).

### 10. 📖 MANDATORY Documentation & Versioning Policy (嚴格執行 CHANGELOG.md 與 README.md 維護)
- **100% 同步鐵律 (Continuous Sync Rule)**：無論是新增功能、修改架構、修復 Bug、優化 Prompt、刪除或整併指令，**AI 代理人必須在同一輪改動中立即同步更新 `CHANGELOG.md` 與 `README.md`，絕對不可推延或遺漏！**
- **嚴禁殘留廢棄指令 (No Obsolete Syntax Residuals)**：當指令被整併或廢除（例如 `/ai`、`/llm` 改為自然語言直接對話），必須徹底清查 `README.md` 中的「功能一覽」、「指令速查表」、「環境變數範例」與「快速鍵盤說明」，絕不准出現相互矛盾或過期的指令文字。
- **標準化版本號與變更紀錄**：在 `CHANGELOG.md` 中詳細記錄每一次版本號（如 `[2.2.0]`）、分類（`⚡ 全面非阻塞併發升級`、`💬 自然語言深度整合`、`🛠️ CI/CD 自動化建置` 等）與改動條目。
### 11. 🌐 David888 Wiki Publishing Standards & Architecture
- **Endpoint**: `https://wiki.david888.com/api/<path>` (configurable via `WIKI_BASE_URL` / `WIKI_API_URL`).
- **Mandatory Document Structure Rule**:
  - Markdown content **MUST start with `# Document Title` on line 1**.
  - **NEVER** prefix output with conversational small talk (e.g. "好的，這是為您整理的報告").
  - Insert executive summary `> ...` and `[TOC]` right after the title.
  - Utilize rich formatting: tables, GitHub alerts (`> [!NOTE]`, `> [!TIP]`, `> [!WARNING]`), footnotes (`[^1]`), and highlights (`==text==`).
- **URL Handling**:
  - Always extract and return `data.shareUrl` (public read-only URL) to users.
  - **NEVER** give the internal edit `url` to users.

### 12. 🔮 Polymarket Prediction Markets & Taiwan DNS Sinkhole Mitigation
- **Keyless Public REST Endpoints**:
  - Discovery & Metadata: Gamma API (`gamma-api.polymarket.com/markets` & `/events`).
  - Order Book & Spread: CLOB API (`clob.polymarket.com/book`).
- **Mandatory 2MD Proxy Routing (Taiwan ISP Sinkhole)**:
  - Taiwan ISPs (Chunghwa Telecom, etc.) sinkhole `polymarket.com` to `182.173.0.181` (triggering SSL self-signed cert Error 60).
  - **ALWAYS** route Polymarket requests through the 2MD proxy cluster (`https://2md.david888.com` / `https://create360.ai`).
  - Automatically filter out regional block pages (`법적 사유로 이용 불가`).
- **Zero Heavy Web3 Dependencies**:
  - **NEVER** add `web3`, `eth-account`, or `py_clob_client`. All read operations must remain pure lightweight HTTP REST.
- **Anti-Thundering-Herd & Caching**:
  - Wrapped in `tools/cache_util.py` 5-minute `TTLCache` and `SingleFlight` request coalescing.
- **Compliance & Disclaimer**:
  - Data is strictly for market sentiment, crowd consensus, and macroeconomic forward-looking intelligence.
  - Never provide order-execution, betting, or account-binding features. Always attach the disclaimer.

### 13. 🏛️ ToBid Taiwan Government Procurement & Competitor Intelligence Standards
- **Authenticated MCP & REST Hybrid Architecture**:
  - MCP JSON-RPC 2.0 endpoint: `https://api.tobid.tw/mcp` (configurable via `TOBID_MCP_URL`, optional Bearer token via `TOBID_API_TOKEN` / `TOBID_MCP_TOKEN` required by ToBid since 2026-10-29).
  - Web dataset profile endpoint: `https://api.tobid.tw/api/vendor_report?name={name}` with `Referer: https://tobid.tw/` as primary, MCP `vendor_report` as fallback.
- **Dedicated Tools Portfolio (`tools/tw_tenders.py`)**:
  - `get_company_government_tenders`: Comprehensive dossier (total contract value, win rates, sole-bid rates, bottom-price reserve margins, category distribution, core products, top 8 client agencies, top 5 rivals).
  - `get_company_procurement_rivals`: Full competitor ranking table, head-to-head encounters, wins/losses, relative win rates (`win_rate_vs %`), competitive battle evaluation tags (🔴 弱勢, 🟡 均勢, 🟢 優勢), and recent loss bidding prices.
  - `compare_procurement_vendors`: Head-to-head duel between two vendors/tickers (match count, wins, relative win rates calculated from total awarded wins, dominance evaluation).
  - `get_procurement_unit_report`: Agency procurement intelligence (volume, fail rates, sole bidder rates, concentration, top contractor rankings, seasonal peak months).
  - `get_company_winning_tenders`: Explicit list of latest won public contracts with case links (`vendor_awards` primary + `search_tenders` fallback).
  - `search_government_procurement_tenders`: Broad tender exploration (`tender`, `award`, `forecast`, `all`), including 1~3 month forward procurement forecast (`procurement_forecast`).
  - `check_vendor_procurement_compliance`: Government Procurement Act Article 101 debarment status & blacklist risk auditing.
  - `get_tender_detail_intel`: Single-tender full lifecycle, opening bids, likely bidders, bid strategy, and price/reserve analysis (`get_tender`, `likely_bidders`, `bid_strategy`, `price_analysis`).
  - `get_procurement_opportunities`: Hot repeated-fail opportunities, public reading drafts, framework contracts, SME subcontract opportunities, and government asset/land sales (`hot_opportunities`, `public_reading`, `framework_contracts`, `subcontract_opportunities`, `asset_sales`).
  - `get_procurement_committee_intel`: Procurement evaluation committee intelligence (`evaluation_committee`, `committee_member`, `search_committee_members`, `unit_committee`, `vendor_committee`).
- **Entity Resolution**:
  - Auto-resolves stock codes and aliases (`2634` -> 漢翔, `3703` -> 大陸工程股份有限公司, etc.) and falls back to ToBid `find_entity`.
- **Anti-Thundering-Herd & Caching**:
  - Protected by `SingleFlight` and tiered `TTLCache` (1h for tenders/rivals, 2h for compliance/units).

---

## ⚙️ Environment Variables Reference

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `TELEGRAM_BOT_TOKEN` | ✅ | - | Telegram Bot API Token from @BotFather |
| `AI2_BASE_URL` | ❌ | `https://hedgeapi.afpicapital.com` | Base URL for AI Hedge Fund API v2 |
| `AI2_API_URL` | ❌ | `{AI2_BASE_URL}/api/analysis` | Full endpoint for AI2 analysis |
| `AI2_ROUND_TABLE_URL` | ❌ | `{AI2_BASE_URL}/api/round_table` | Standalone round-table endpoint |
| `AI2_BACKTEST_GRID_URL` | ❌ | `{AI2_BASE_URL}/api/backtest/grid` | Resumable backtest grid endpoint |
| `AI2_BACKTEST_RUN_URL` | ❌ | `{AI2_BASE_URL}/api/backtest/runs` | Backtest run lookup prefix |
| `AI2_HEALTH_URL` | ❌ | `{AI2_BASE_URL}/api/health` | API health endpoint |
| `AI2_MODEL_NAME` | ❌ | `openai/gpt-oss-20b` | Default v2 model name |
| `AI2_MODEL_PROVIDER` | ❌ | `Groq` | Default v2 model provider |
| `AI2_TIMEOUT` | ❌ | `180` | API request timeout in seconds |
| `TWOMD_PRIMARY_URL` | ❌ | `https://2md.david888.com` | Primary 2MD search & web reader endpoint |
| `TWOMD_BACKUP1_URL` | ❌ | `https://2md.glsoft.ai` | Backup 1 2MD search endpoint |
| `TWOMD_BACKUP2_URL` | ❌ | `https://create360.ai` | Backup 2 2MD search endpoint |
| `WIKI_BASE_URL` | ❌ | `https://wiki.david888.com` | Base URL for David888 Wiki Publisher |
| `STOCKDATA_BASE_URL` | ❌ | `https://stockdata.david888.com` | Base URL for 888 Stock Quant Platform (TimesFM 3.0, resonance, regime) |
| `STOCKDATA_API_KEY` | ❌ | - | Optional API Key for authenticated StockData endpoints (`/api/v1/alerts`, watchlist writes) |
| `TOBID_MCP_URL` | ❌ | `https://api.tobid.tw/mcp` | ToBid Taiwan government procurement MCP endpoint |
| `TOBID_API_TOKEN` | ❌ | - | Optional Bearer Token (`TOBID_API_TOKEN` / `TOBID_MCP_TOKEN`) for ToBid MCP (required since 2026-10-29) |
| `OPENAI_API_KEY` | ❌ | - | OpenAI API Key (Optional) |
| `OPENAI_MODEL` | ❌ | `gpt-4o` | Model name for OpenAI endpoint |
| `OPENAI_BASE_URL` | ❌ | `None` | Optional custom base URL for OpenAI endpoint |
| `LLM_API_KEY` | ❌ | - | API Key for Main Agent (Gemini Flash 3.8, DeepSeek, Groq, OpenAI) |
| `LLM_BASE_URL` | ❌ | `https://llm.glsoft.ai/v1` | Base URL for Main Agent endpoint |
| `LLM_MODEL` | ❌ | `auto/gemini-4-hydrogen` | Model name for conversational agent |
| `FALLBACK_LLM_API_KEY` | ❌ | - | Fallback API Key (Groq / FALLBACK_LLM_API_KEY or GROQ_API_KEY) |
| `FALLBACK_LLM_BASE_URL` | ❌ | `https://api.groq.com/openai/v1` | Base URL for Fallback agent endpoint |
| `FALLBACK_LLM_MODEL` | ❌ | `openai/gpt-oss-20b` | Fallback model name |

---

## 🛠️ Build, Test & Deployment Commands

### Local Testing & Execution
```bash
# Verify Python syntax across all modules
python3 -m py_compile main.py config.py ai_core.py handlers/*.py tools/*.py scripts/*.py

# Run bot locally
python3 main.py
```

### Docker Execution
```bash
# Run with docker-run.sh
bash docker-run.sh

# Or manual Docker build & run
docker build -t tbdavid2019/telegram-bot-stock2:latest .
docker run -d --name telegram-bot-stock2 --restart unless-stopped --label "com.centurylinklabs.watchtower.enable=true" --env-file .env tbdavid2019/telegram-bot-stock2:latest
```

### Automated yfinance Update Cron
```bash
# Checks PyPI, bumps requirements.txt, commits, pushes, and rebuilds container if updated
bash check_and_update_yfinance.sh
```

---

## 📝 Conventions for Future Edits
- Keep dependencies updated and unpinned or loosely pinned in `requirements.txt`.
- When adding or modifying bot commands:
  1. Define handler in `handlers/<category>_cmds.py` (with async/run_in_executor pattern).
  2. Register `CommandHandler` in `main.py`.
  3. Update `BotCommand` list in `handlers/general.py` (`reset_commands`).
  4. **MANDATORY**: Fully update `README.md` (all sections) and `CHANGELOG.md` with version bump.
