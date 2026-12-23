# 📜 變更紀錄 (CHANGELOG)

All notable changes to the `telegram-bot-stock2` project are documented in this file.

## [2.26.7] - 2026-12-23

### 🧹 清除 `create360.ai` 舊 2MD 節點與同步文件 (`config.py`, `tools/polymarket.py`, `.env.example`, `README.md`)
- 2MD 節點清單統一為 `https://2md.david888.com`（主力）＋ `https://2md.glsoft.ai`（備援），徹底移除 `create360.ai`。
- 同步更新 [`README.md`](README.md) 之 StockData `ma-pullback`／K 線形態說明與 2MD 雙節點設定範例。

## [2.26.6] - 2026-12-23

### ✨ 新增 61 種 TA-Lib K 線形態與長上影爆量查詢工具 (`tools/stockdata_quant.py`, `tools/stockdata_tools.py`, `tools/tool_router.py`, `ai_core.py`)
- 新增 `fetch_candlestick_patterns` 與 LangChain 工具 `get_stock_candlestick_patterns`，串接核心平台 `/api/v1/market/patterns/{ticker}`，支援直接於 Telegram 查詢 61 種蠟燭圖形態與 `TOP_WICK_VOLUME` 反轉警示。

## [2.26.5] - 2026-12-23

### 🐛 修復 StockData 已下架端點與 2MD 主端點切換 (`tools/stockdata_quant.py`, `config.py`)
- **將 `/api/v1/predictions/xuantie` 遷移至 `/api/v1/predictions/ma-pullback`**：對齊 `stockdata.david888.com` 最新路由規格，避免 404 失敗；新增 `fetch_ma_pullbacks` 並保留 `fetch_xuantie_pullbacks` 向後相容別名。
- **切換預設 2MD 主端點至 `https://2md.david888.com`**：移除已下架的 `2md.aiurl.tw`，維持 `https://2md.glsoft.ai` 為第一備援。

## [2.26.4] - 2026-12-20

### ⚡ 主力對話模型切換為 `auto/gemini-4-hydrogen`
- **切換預設 `LLM_MODEL` 至 `auto/gemini-4-hydrogen`**（`config.py`, `.env.example`, `README.md`, `AGENTS.md`）。
- 經正式主機 `git.glsoft.ai` 實測純問答與 OpenAI Function/Tool Calling 均回傳 `HTTP 200 OK`。

## [2.26.3] - 2026-12-20

### 🔧 主力 LLM 預設端點切換與 Polymarket 工具參數容錯
- **切換預設 `LLM_BASE_URL` 至 `https://llm.glsoft.ai/v1`**（`config.py`, `.env.example`, `README.md`, `AGENTS.md`）。
- **修復 `get_polymarket_predictions` 參數別名相容性 (`tools/polymarket.py`)**：
  - 支援 `topic`、`keyword`、`query` 作為 `keyword_or_topic` 別名，避免呼叫方以不同關鍵字傳入時被忽略回傳全站熱門市場。
  - 新增對應回歸測試於 `tests/test_p2_polish_and_hardening.py`。

## [2.26.2] - 2026-12-20

### 🐛 緊急修復
- **修復 `/s` (`stock_info`) 呼叫 `is_taiwan_stock` 缺少參數 `query` 的錯誤 (`handlers/stock_cmds.py`)**：
  - `stock_info` 補傳 `context.args[0]` 並將 `is_taiwan_stock(symbol, query="")` 的 `query` 改為選填預設空字串，避免 `/s 2330` / `/s NVDA` 拋出 `TypeError`。
  - 新增 `test_stock_info_switches_buttons_for_tw_vs_us` 端對端回歸測試（涵蓋台股 `/s 2330` 與美股 `/s NVDA` 按鈕切換）。

## [2.26.1] - 2026-12-20

### 🔒 日誌安全加固
- **抑制 `httpx` / `httpcore` INFO 日誌 (`main.py`)**：
  - 將 `httpx` 與 `httpcore` logger 層級調高至 `WARNING`，防止 Telegram Bot Token 隨 `getUpdates` 請求 URL 寫入 `docker logs` 與 `bot.log`。

## [2.26.0] - 2026-12-20

### 🏗️ 大型架構重構：`stockdata_quant.py` 拆層、58 工具意圖分群與靜態註冊表瘦身
- **拆解 `tools/stockdata_quant.py` 巨檔（3,039 → 1,510 行，-50.3%）**：
  - 抽出純 Telegram HTML 卡片層至 `tools/stockdata_formatters.py`（18 個 `format_*_markdown` 函式，零全域狀態）。
  - 抽出 28 個 LangChain `@tool` 包裝層至 `tools/stockdata_tools.py`。
  - `tools/stockdata_quant.py` 保留完整 backward-compatible re-export 與原有 `_get_json`/`_post_json`/`_request_json` 介面，既有呼叫與單元測試零破壞。
- **58 工具意圖分群動態綁定 (`tools/tool_router.py`, `ai_core.py`)**：
  - 將 58 個工具明確歸類為 `core`（15 個常駐）＋ 7 個領域擴充包（`quant_advanced`、`portfolio_risk`、`industry_intel`、`smart_money`、`polymarket`、`tobid`、`wiki`）。
  - 一般個股對話僅綁定 15 個核心工具（**工具 schema 體積減少約 74%**），無額外 LLM 轉發延遲，並依組合快取 `bind_tools()` 結果。
- **靜態股票註冊表瘦身 (`data/*_registry.json`, `scripts/update_stock_registries.py`)**：
  - 7 份全球股票 JSON 註冊表由 251,325 行縮減為單行緊湊 JSON（**6.30 MB → 4.58 MB，節省 27.4%**），同步更新 `scripts/update_stock_registries.py` 移除 `indent=2`。
- **測試與文件**：
  - 新增 `tests/test_refactor_v226.py` 驗證拆層 re-export、工具全覆蓋、意圖分群與註冊表壓縮格式。
  - 同步更新 `AGENTS.md` 模組結構與版本號至 `2.26.0`。

## [2.25.0] - 2026-12-20

### ✨ 真實 OHLC K 線圖、UX 瘦身、安全加固與衛生清理（完成 Impeccable × EGM 全部改善）
- **升級真實 OHLC K 線圖與成交量圖 (`handlers/stock_cmds.py`)**：
  - `generate_stock_charts` 由收盤均價折線圖全面升級為真實 **OHLC K 線柱體（台股紅漲綠跌）＋ MA5/MA20 均線 ＋ 成交量副圖**，補上價格 y 軸標籤、日期刻度與照片 caption 股號。
  - `stock_info` (`/s`) 新增載入提示訊息並於完成或例外時正確刪除。
- **UX 瘦身與漸進式揭露 (`handlers/general.py`, `handlers/ai_cmds.py`)**：
  - `/start` / `/help` 精簡為任務分組式導覽並附上投資研究免責聲明；常駐 `ReplyKeyboardMarkup` 由 5×2（10 顆硬編碼股號）縮減為 1×4 精簡列；`BotCommand` 選單由 38 個扁平指令收斂為 16 個核心指令（所有指令別名仍於 `main.py` 註冊可用）。
  - 移除 `handlers/general.py` 中遮蔽共用函式的重複 `split_telegram_text`，並為 `PROMPT_CACHE` 加入 2,000 筆 FIFO 上限。
  - `/backtest`、`/backtest_status`、`/ai2health` 改用 `format_card()` 呈現，取代裸 Markdown JSON 區塊。
- **Telegram Formatter 防護 (`tools/telegram_formatter.py`)**：
  - `sanitize_telegram_markdown` 於處理底線與星號前保護 code block、inline code 與 URL，避免破壞連結與程式碼。
- **檔案解析、快取與記憶體加固 (`tools/file_intel.py`, `tools/cache_util.py`, `tools/tw_institutional.py`, `tools/transmission.py`, `ai_core.py`, `requirements.txt`)**：
  - `tools/file_intel.py` 攔截高風險巨集/腳本/壓縮副檔名，新增 `.xlsx` 解壓縮炸彈上限（50MB / 200 項）並使用 `with pd.ExcelFile(...)` 確實關閉句柄；`requirements.txt` 補上 `tabulate`。
  - `tools/cache_util.py` 修正 `TTLCache.set` 先檢查鍵是否存在才淘汰舊項，並為 `get_stale` 支援選填 `max_stale_seconds`。
  - `tools/tw_institutional.py` 改用 `_atomic_write_json()` 暫存檔原子替換寫入磁碟快取。
  - `tools/transmission.py` 改用執行緒安全 `TTLCache`。
  - `ai_core.py`：`clear_context()` 改優先呼叫 `MemorySaver.delete_thread` 並清理 `storage`/`writes`/`blobs` 與 `session_last_active`；移除系統提示詞中硬編碼的單季營收錨點。
- **數值與安全邊界修正 (`tools/stock_analysis.py`, `tools/tw_tenders.py`)**：
  - 修正 DCF 計算中將合法 `0.0`（如 `beta=0`、`tax_rate=0`、`growth=0`）覆寫為預設值的 falsy-zero 問題。
  - `tools/tw_tenders.py` 的 `_format_currency(None)` 回傳 `"未公開"`（區分 `0 元`）。
- **部署、文件與死碼清理 (`docker-run.sh`, `.dockerignore`, `.gitignore`, `config.py`, `.env.example`, `README.md`, `AGENTS.md`)**：
  - 移除 `docker-run.sh` 直接 `source .env` 的 shell 執行風險；擴充 `.dockerignore` 排除快取/日誌/測試/衝突檔；`.gitignore` 補上 `.yfinance_update.lock` 與 `*.sync-conflict-*`。
  - 刪除無引用之根目錄死碼 `news.py`、`config.py` 未使用的 `FONT_URL` 與洩漏暫存目錄的 `TEMP_DIR`。
  - 補齊 `.env.example` 缺漏的現役環境變數；修正 `README.md` `/broker` 為 Top 5 與 `AGENTS.md` 章節編號、模組清單與 `py_compile` 指令。
  - 更新 `tests/test_upstream_upgrades.py` 版本斷言至 `2.25.0` / `2026-12-20`。

## [2.24.0] - 2026-12-20

### 🔧 P1 功能缺陷修復、UX 改善與容器營運補強
- **修復已知功能 Bug**：
  - `tools/stockdata_quant.py`：修正 `fetch_company_network` 中 `.replace(".TW", "").replace(".TWO", "")` 順序錯誤（避免 `6488.TWO` 被誤截為 `6488O`）；`fetch_clef_stock_verdict` 與 `fetch_portfolio_risk_xray` 改走共用 `_post_json()` 以正確帶上 `STOCKDATA_API_KEY`；修正 `format_macro_regime_markdown` 不再將合法 `0.0` 曝險值吞掉。
  - `tools/cache_util.py` & `tools/stockdata_quant.py`：為 `TTLCache` 新增 `delete(key)`，並於 `manage_watchlist_item` 新增/刪除自選股成功後立即清除 `_watchlist_cache`。
  - `tools/news.py`：補上 `"investing_forex"` 至 `NEWSNOW_SOURCES`，修復 `/hot fx` 與 `/hot forex` 靜默退回財聯社的問題。
  - `tools/stock.py`：移除 `_TW_NAME_TO_CODE.get(ticker)` 錯誤方向查詢，並將 `.replace(".TWO", "")` 置於 `.replace(".TW", "")` 之前。
  - `handlers/stock_cmds.py` & `news.py`：修正 Yahoo 新聞爬蟲去重邏輯（改用 `seen_urls` 集合）；修復 `/tfm bear 2330` 忽略第二個參數股號的問題。
- **LLM 逾時防護與提示詞修正 (`ai_core.py`)**：
  - 為 `primary_llm` 與 `fallback_llm` 明確設定 `timeout=30, max_retries=1`，避免上游無回應時長時間卡死 worker 執行緒。
  - 修正系統提示詞中的 `14 Legend Investor` 過時數字為 `16 Legend Investor`。
- **日誌與啟動退出碼 (`main.py`)**：
  - `logging.basicConfig` 加入 `force=True` 並改用 `RotatingFileHandler`（5MB × 3 份），修復 `bot.log` 從未寫入的問題；缺少 `TELEGRAM_BOT_TOKEN` 時改為 `sys.exit(1)`。
- **UX 與格式安全改善 (`handlers/general.py`, `handlers/stock_cmds.py`, `tools/telegram_formatter.py`)**：
  - 拆分 `/help` (`help_cmd`) 與 `/start`：查指令說明**不再清空對話記憶**。
  - 移除 `document_message_handler` 未設定 `parse_mode` 所裸露的 `**` / `` ` `` 符號。
  - `stock_info` 修正 `currentPrice: None` 與浮點 `Volume` 防護，且美股卡片改顯示 `/earn`、`/ff` 按鈕（不再誤放台股專用 `/chip`、`/broker`）。
  - `format_sepa_card`、`format_dcf_card`、`format_earn_card`、`format_corr_card` 錯誤訊息補齊 `html.escape()`。
  - `prophet_predict` (`/p`) 結束或失敗時正確刪除「請稍候」暫時訊息。
  - `safe_reply_formatted` 於 HTML → Markdown fallback 前先剝除 HTML 標籤，避免原始標籤外洩。
- **Docker 中文字型與 Watchtower Scope 一致化 (`Dockerfile`, `deploy.sh`, `docker-run.sh`, `check_and_update_yfinance.sh`, `handlers/stock_cmds.py`)**：
  - `Dockerfile` 安裝 `fonts-noto-cjk` 並於 `handlers/stock_cmds.py` 自動偵測並套用 Noto Sans CJK / 系統中文字型（解決圖表方框 `□□□`）。
  - 統一於 `Dockerfile`、`deploy.sh`、`docker-run.sh` 與 `check_and_update_yfinance.sh` 補上 `com.centurylinklabs.watchtower.scope=stockbot` 標籤。
- **回歸測試**：
  - 新增 `tests/test_p1_fixes.py` 驗證上述修復。

## [2.23.1] - 2026-12-20

### 🛡️ P0 安全性、穩定性與數值正確性修復（Impeccable × EGM 聯合審查）
- **移除硬編碼金鑰 (`config.py`, `.env.example`, `README.md`, `AGENTS.md`, `CHANGELOG.md`)**：
  - 移除 `config.py` 中 `LLM_API_KEY` 硬編碼預設值（改為 `os.getenv("LLM_API_KEY")`），範例檔與文件全面改為佔位符 `your_llm_api_key_here`，並遮蔽 `[2.19.0]` 舊紀錄中之金鑰字串（請同步於服務商端輪換金鑰）。
- **修復行內按鈕 CallbackQuery `AttributeError` 崩潰 (`tools/telegram_formatter.py`, `handlers/ai_cmds.py`, `handlers/stock_cmds.py`, `handlers/general.py`)**：
  - 抽出共用 `get_target_message(update)` 函式至 `tools/telegram_formatter.py`，統一替換 `handlers/ai_cmds.py` 全部指令與 `stock_news`、`prophet_predict`、`hot_news_query` 對 `update.message` 的直接存取，修復點擊「🏛️ 16 大師圓桌辯論」及 `/p`、`/n`、`/ny`、`/hot` 按鈕時的 `NoneType` 崩潰。
  - 於 `callback_prompt_handler` 的斜線指令派發區加入例外攔截與錯誤提示，避免按鈕失敗無聲無息。
- **為 `/ai2` Telegram 決策訊息加上風險免責聲明 (`handlers/ai_cmds.py`)**：
  - 保留自動發布至 David888 Wiki 行為，同時於 Telegram 端委員會決策訊息末尾補上繁體中文研究免責聲明。
- **修復非台幣金額 10 倍單位錯誤 (`tools/stock.py`)**：
  - 修正 `_format_financial_amount()` 中 `abs_val >= 1e9` 將 `billions` 誤標為「億」的錯誤（如 `$1.5B` 修正為 `$15.00 億 USD / 1.50B`）。
- **恢復 TWSE/TPEx TLS 憑證驗證 (`tools/tw_institutional.py`)**：
  - 移除 `SSL_CONTEXT.check_hostname = False` 與 `ssl.CERT_NONE`，改回標準 `ssl.create_default_context()` 驗證。
- **消除 Event Loop 阻塞與啟動預載 (`handlers/stock_cmds.py`, `main.py`)**：
  - 新增 `_resolve_ticker_async()` 並將 `stock_info`、`sepa_analysis`、`valuation_analysis`、`earnings_briefing`、`correlation_analysis`、`prophet_predict`、`timesfm_predictions_query`、`broker_trades_query`、`stock_history_query` 與 `hot_news_query` 的同步查詢全部移至 `run_in_executor`。
  - 於 `main.py` 啟動輪詢前預載靜態股票註冊表 `_init_registries()`。
- **改用執行緒安全 Matplotlib OO API (`handlers/stock_cmds.py`)**：
  - `generate_stock_charts` 與 `prophet_predict` 移除全域 `matplotlib.pyplot` 與 `plt.close('all')`，改用 `Figure()` + `FigureCanvasAgg`，避免多執行緒併發繪圖互刪圖表。
- **修復多輪工具記憶污染 (`ai_core.py`)**：
  - `synthesizer_node` 改為只切片最後一個 `HumanMessage` 之後的當前輪 `ToolMessage`，消除跨標的歷史數據污染與 Prompt 膨脹。
- **補強文件 Prompt Injection 邊界跳脫 (`tools/file_intel.py`)**：
  - `build_document_analysis_prompt` 新增 `_escape_untrusted_fence_tags()`，跳脫文件內容、檔名與備註中的 `<untrusted_document_data>` / `</untrusted_document_data>` 標籤。
- **清理與測試**：
  - 移除 7 個本地 Syncthing 衝突暫存檔（`*.sync-conflict-20261108-*-BHTICVD.py`）。
  - 新增 `tests/test_p0_security_fixes.py` 驗證上述全部修復。

## [2.23.0] - 2026-11-17

### 🔄 上游套件、API 端點與台股即時備援全面升級
- **台股行情備援升級為 TWSE / TPEx 官方即時日 K (`tools/tw_stocker.py`)**：
  - 因應上游 `voidful/tw_stocker` 倉庫自 2026-07-16 起轉為歷史封存不再日更，重構 `fetch_tw_stocker_df`：優先直連台灣證交所 (`STOCK_DAY`) 與櫃買中心新版 (`tradingStock`) JSON 端點取得近 3 個月即時日 K（`成交張數` 自動換算股數、民國日期轉 `Asia/Taipei` DatetimeIndex、`SingleFlight` 併發合併），僅於官方端點無法取得時降級讀取 `voidful/tw_stocker` 歷史 CSV 封存。
- **888 Stock Quant 上游 v2.6.0 擴充整合 & TimesFM 3.0 對齊 (`tools/stockdata_quant.py`, `handlers/stock_cmds.py`)**：
  - 對齊上游 `/api/v1/models` 實況，將系統提示詞、指令說明與文件之 TimesFM 版本全面升級為 **Google TimesFM 3.0**。
  - 新增 **ADMM 投資組合權重最佳化 (`/optimize`, `/opt`)** 與 `get_optimize_weights_tool`（串接 `POST /api/v1/risk/optimize-weights`），並於 `/xray` 卡片加入一鍵跳轉按鈕。
  - 擴充 `get_moirai_predictions_tool` 支援看跌榜 (`/api/v1/predictions/moirai/top-bearish`)；`get_broker_branch_trades` 同步回傳分點明細 (`/api/v1/market/broker/trades/{ticker}`) 與累計買賣超趨勢 (`/api/v1/market/broker/trend/{ticker}`)；`get_discovery_signals_tool` 整合 arXiv 前沿論文清單 (`/api/v1/discovery/papers`)。
  - 新增 `get_stockdata_institutional_flow_tool`（`/api/v1/market/institutional/top` 與 `/{ticker}`）、`get_platform_stats_and_models_tool`（`/api/v1/stats/summary`、`/api/v1/models`、`/api/v1/market/calendar/status` 與 `holidays`）、`manage_watchlist_tool`（含 `/api/v1/watchlist/risk-xray` 與新增/刪除），以及 `manage_quant_alerts`（`/api/v1/alerts` 與 `STOCKDATA_API_KEY` 認證支援）。
- **ToBid 政府標案 MCP 全 22 項工具覆蓋與認證支援 (`tools/tw_tenders.py`, `config.py`)**：
  - 支援 `TOBID_API_TOKEN` / `TOBID_MCP_TOKEN` Bearer Token 認證與 SSE 回應解析；主動偵測 ToBid MCP 自 2026-10-29 起之 `【需要登入】` 回應並輸出清晰設定指引（取代過去靜默回傳查無資料）。
  - 升級 `get_company_winning_tenders` 優先使用 `vendor_awards`；新增三大整合工具覆蓋剩餘 15 項上游能力：`get_tender_detail_intel`（`get_tender` / `likely_bidders` / `bid_strategy` / `price_analysis`）、`get_procurement_opportunities`（`hot_opportunities` / `public_reading` / `framework_contracts` / `subcontract_opportunities` / `asset_sales`）與 `get_procurement_committee_intel`（`evaluation_committee` / `committee_member` / `search_committee_members` / `unit_committee` / `vendor_committee`，附合議制聲明）。
- **AI Hedge Fund API v2 全球清冊與代號解析 (`tools/ai_hedge_fund.py`, `handlers/ai_cmds.py`)**：
  - `HedgeFundAPIClient` 新增 `resolve_stock`（`GET/POST /api/stock/resolve`）與 `get_registry_status`（`GET /api/stock/registry/status`），並整合至 `/ai2health` 健康回報。

## [2.22.0] - 2026-11-12

### 🚀 888 Stock Quant 上游全功能進階模組整合 (AI 產業鏈拓撲/三模型看漲/前沿論文雷達/組合風險X光片/歷史軌跡/模型計分卡/金絲雀健康/Podcast話題/自選股)
- **AI 產業價值鏈拓撲圖譜 (`/chain [主題]`, `/industry [主題]`)**：
  - 串接 `stockdata.david888.com` 上游 `/api/v1/industry-chain/themes` 與 `/api/v1/industry-chain/graph`。
  - 完整支援別名解析（CPO、CoWoS、散熱液冷、AI晶片算力、伺服器ODM、機器人、HBM高頻寬記憶體、全部主題總覽）。
  - 輸出原生 `<pre><code>` 卡片，涵蓋上游/中游/下游核心標的（現價、漲跌%、雙模型共振、投信外資連買連賣）與關鍵依賴關係 (`大客戶依賴`, `產業鏈`, `資本開支` 等)。
  - 附帶 4 排 8 鍵行內切換按鈕，可一鍵直連切換各大 AI 核心產業主題。
  - 註冊 LangChain Tool：`get_industry_chain`。
- **三模型同步看漲專屬共識榜 (`/tribull`, `/tribullish`)**：
  - 串接 `/api/v1/predictions/tri-bullish`、`/api/v1/predictions/dual-bullish`、`/api/v1/predictions/dual-bearish`。
  - 展示 Google TimesFM ∩ Mistral Timestral-209M ∩ Salesforce MOIRAI-2 三大 AI 時序基礎大模型同步看多標的、目標價、各模型預期漲幅與籌碼估值。
  - 註冊 LangChain Tool：`get_tri_bullish_predictions_tool`。
- **產業前沿雷達與技術論文瓶頸突破 (`/discovery`, `/frontier`)**：
  - 串接 `/api/v1/discovery/signals` 與 `/api/v1/discovery/candidates`。
  - 深度解析 arXiv 前沿學術突破，映射至受惠台美股核心標的（含情感評分、催化劑摘要、美股錨點連動）。
  - 註冊 LangChain Tool：`get_discovery_signals_tool`。
- **多市場投資組合風險 X 光片 (`/xray [代碼1,代碼2,...]`, `/risk`)**：
  - POST 串接 `/api/v1/risk/xray`，未指定代碼時預設提供範例組合 (`2330.TW,NVDA,2317.TW`)。
  - 計算投資組合年化波動率、有效資產數 (Effective N)、各標的權重與歐拉波動貢獻 (Euler PCV%)、異常跳空事件 (Corporate Action / Jump) 警示與跨市場交易日曆/未避險匯率提示。
  - 註冊 LangChain Tool：`get_portfolio_risk_xray_tool`。
- **個股歷史量化預測軌跡 (`/history [代碼]`, `/thist`)**：
  - 串接 `/api/v1/predictions/history/{ticker}`。
  - 追蹤特定標的在歷史各交易日之時序大模型預測目標價、實際價格與三大法人籌碼連買連賣軌跡。
  - 註冊 LangChain Tool：`get_stock_history_trajectory_tool`。
- **時序模型回測計分卡 (`/api/v1/performance/models`)**：
  - 串接 `/api/v1/performance/models`，支援跨市場 (TW/US/JP/ALL) 與天數視窗參數防護（針對非 TW/US/JP 參數進行優雅過濾防止 422 錯誤）。
  - 展示時序基礎大模型歷史預測方向勝率 (Directional Accuracy) 與 MAE 回測計分。
  - 註冊 LangChain Tool：`get_model_performance_scorecard_tool`。
- **上游資料源金絲雀健康度探針 (`/canary`)**：
  - 串接 `/api/v1/stats/canary-health`。
  - 即時監控 TWSE, TPEx, yfinance, Investing, Polymarket, BigGo, AnswerBook, arXiv 等 8 大資料源延遲 (ms) 與在線健康狀態。
  - 註冊 LangChain Tool：`get_canary_health_tool`。
- **頂級財經與科技 Podcast 話題熱榜 (`/podcast`, `/pod`)**：
  - 串接 `/api/v1/podcast/topics` 與 `/api/v1/podcast/episodes`。
  - 統計熱門科技實體（OpenAI、Anthropic、Claude、輝達等）討論次數排行與最新單集 AI 繁中核心論點摘要與提及標的。
  - 註冊 LangChain Tool：`get_podcast_intel_tool`。
- **DuckDB 自選股雲端監控清單 (`/watchlist`, `/wl`)**：
  - 串接 `/api/v1/watchlist`。
  - 呈現使用者 DuckDB 自選股跨模型每日預測追蹤與潛力評估。
  - 註冊 LangChain Tool：`get_watchlist_tool`。
- **Telegram 機器人核心與指令系統全面整合**：
  - `main.py` 註冊所有新指令，支援雙別名。
  - `handlers/general.py` 全面升級 `BOT_VERSION` 為 `2.22.0`，在 `callback_prompt_handler` 加入按鈕高速直連，在 `reset_commands` 中登錄所有 BotCommand。
  - `ai_core.py` 註冊 9 大全新 LangChain 工具與系統提示詞零幻覺調用原則。
  - **OpenCode + Codex + OMP 三方全量審查修復**：修正 `handlers/stock_cmds.py` 缺少 `import re` 缺陷、全面實裝上游 API `null` 欄位型別安全萃取防護、修復 `/chain` 雙字宏觀關鍵詞（如降息、關稅）轉導判定、補充 `chain_analysis` 之 CallbackQuery 防護、以及 Podcast 雙端點超時降級 Stale Cache 機制。
  - `tests/test_telegram_formatter_cards.py` 增加 12 項完整測試案例（含 null 欄位邊界回歸測試），全套 86 項單元測試 100% 通過。

## [2.21.0] - 2026-11-12

### 💳 Telegram 原生卡片化重構與全功能 Inline Keyboard 互動按鈕矩陣 (`<pre><code>` 卡片風)
- **核心排版引擎升級與三軌容錯發送 (`tools/telegram_formatter.py`)**：
  - **原生卡片化構建器 (`format_card`)**：將核心量化數據以 HTML `<b>標題</b>` 與 `<pre><code>等寬內容</code></pre>` 包裹，並支援可選的 `footer` 說明。徹底解決中英混排與手機版窄螢幕折行轉彎破版問題，打造高質感等寬卡片視覺。
  - **三軌智慧發送調度 (`safe_reply_formatted`)**：
    - 自動偵測 HTML 標籤（如 `<pre>`, `<code>`, `<b>`, `<button>` 等），優先啟用 HTML Parse Mode 原生渲染。
    - 若 HTML 模式解析遇例外，自動平滑降級至 Markdown 模式；若 Markdown 仍失敗，自動剔除標籤降級至乾淨純文字（`strip_html_and_markdown_tags`），達成 100% 訊息投遞可靠度。
  - **HTML 行內按鈕解析器 (`parse_html_button_rows`)**：支援解析 `<button ...>` 及 `<button ... />` 自閉合標籤轉為 Telegram `InlineKeyboardButton`，無縫相容 Telegram 新版行內按鈕穿插設計。
  - **Inline Keyboard 64-byte 安全保護 (`build_inline_keyboard`)**：自動檢查並裁剪 UTF-8 編碼長度超過 64 bytes 的 `callback_data`，徹底杜絕 Telegram 400 Bad Request: `BUTTON_DATA_INVALID`。
- **15 大股市指令全量卡片化與互動按鈕矩陣 (`handlers/stock_cmds.py`)**：
  - **即時報價與技術指標 (`/s`, `/stock`)**：呈現即時股價、漲跌幅、成交量、均線排列與籌碼評分，附帶快捷按鈕：`[估值分析]`、`[籌碼分析]`、`[AI 解讀]`、`[集團網絡]`、`[分點明細]`。
  - **SEPA 突破動能評估 (`/sepa`)**：量化輸出趨勢模板、RS 相對強弱與波動收縮評分卡片。
  - **估值模型與 DCF 現金流折現 (`/val`, `/dcf`)**：呈現估值區間、本益比河流圖與安全邊際。
  - **財報與營收 EPS 摘要 (`/earn`, `/earning`)**：歷史每股盈餘、營收年增率與毛利率卡片。
  - **板塊與大盤相關係數矩陣 (`/corr`)**：個股對大盤指數與同業類股 Beta 相關性等寬矩陣。
  - **三大法人籌碼分析 (`/chip`)**：外資、投信、自營商連買連賣統計與主力籌碼集中度卡片。
  - **主力券商進出分點明細 (`/broker`)**：關鍵買超分點與賣超分點進出張數與均價卡片。
  - **恐懼與貪婪指數 (`/ff`)**：CNN / 綜合市場情緒指標卡片。
  - **股價趨勢預測 (`/p`, `/prophet`)**：時序趨勢預測區間與支撐壓力位卡片。
  - **總體經濟與宏觀風控 (`/macro`, `/regime`)**：宏觀風控象限、流動性與利率環境卡片。
  - **多因子量化共振選股 (`/pick`, `/resonance`)**：👑四重共振與🏆三重共振清單卡片。
  - **時序大模型預測 (`/tfm`, `/timesfm`)**：Google TimesFM 時序基礎模型未來 5 日目標價預測卡片。
  - **玄鐵均線戰法 (`/xt`, `/xuantie`)**：玄鐵均線回踩買點與多頭排列回測卡片。
  - **跨市場財經行事曆 (`/cal`, `/calendar`)**：重量級除權息、法說會與重要經濟數據時程卡片。
  - **Polymarket 預測市場 (`/pm`, `/polymarket`)**：即時大選與總經預測事件機率走勢卡片。
  - **全面強化防禦性程式碼**：加入 `_get_target_message` 與對 `update.message` / `update.callback_query` 的全域 NoneType 檢查，徹底消除在 Callback Context 下調用 `update.message.reply_text` 產生的 `AttributeError`。
- **量化工具端卡片化輸出與行事曆升級 (`tools/stockdata_quant.py`)**：
  - 將宏觀風控、多模型共振選股、TimesFM 預測、玄鐵均線、券商分點與行事曆的文字輸出全面改寫為無贅詞 `<pre><code>` 卡片格式，並加入嚴密的空值安全防護（Null-safe guards）。
  - **行事曆升級跨市場法說會暨財報行事曆 (`/api/v1/earnings-call/upcoming`)**：對齊 `stockdata.david888.com` 最新法人說明會與官方 IR 行事曆，優先整合今日進行中與未來 14 天重磅權值股法說日程（如鴻海 2317、廣達 2382、輝達 NVDA 等）。
  - **總經摘要快速聚合 (`/api/v1/macro/investing/summary`)**：以單次快速快取取得 CME 聯準會利率期貨與大宗商品行情，避免直連爬蟲端逾時。
  - **大宗商品漲跌幅格式修復**：防禦清除重複之 `+`、`-` 與 `%` 符號，徹底解決 `++0.11%%` 排版問題，並移除空資料區塊之殘留標題。
- **按鈕點擊高速直連路由 (`handlers/general.py`)**：
  - 在 `callback_prompt_handler` 中擴充完整快取路由，點擊按鈕可直接跳轉執行 `/s`, `/val`, `/dcf`, `/macro`, `/regime`, `/pick`, `/resonance`, `/tfm`, `/timesfm`, `/xt`, `/xuantie`, `/broker`, `/cal`, `/calendar`, `/pm`, `/polymarket` 等指令。
- **單元測試全覆蓋 (`tests/test_telegram_formatter_cards.py`)**：
  - 新增 26 項完整單元測試，涵蓋 `format_card`、HTML/Markdown/純文字三軌容錯、`parse_html_button_rows`、64-byte 安全截斷、NoneType 防禦與 callback 快捷路由。

## [2.20.2] - 2026-11-09

### 🛡️ 台灣集團企業股權網絡圖譜 (Company Network) 防偽與佔位符防禦清洗架構
- **徹底阻絕 `company=test` 與殘缺圖譜連結污染 (`tools/stockdata_quant.py`)**：
  - **嚴密 URL 驗證器 (`_is_invalid_network_url`)**：透過 `urllib.parse.urlparse` 與 `parse_qs` 精確解析 URL query 參數，精準阻絕 `company=test`、`company=undefined`、`null`、`none`、空值及缺少 `company` 參數之殘缺圖譜連結；同時完全避免子字串匹配誤殺真實企業（如德律科技 Test Research, Inc.）。
  - **Payload 深度清洗與自動修復 (`_sanitize_company_network_payload`)**：
    - 採用 `copy.deepcopy` 保障快取不可變性與執行緒安全（避免原地修改破壞快取字典）。
    - 支援數值代碼轉型防護（`str(ticker)`），徹底消除整數代碼引發之 `AttributeError`。
    - 針對 `relationships`（無論為 `list` 還是包含 `upstream` / `downstream` / `nodes` / `links` 之 `dict`）全面執行子關聯 URL 自動校正與 `image_url` 測試佔位符剔除。
    - 支援乾淨編碼（`urllib.parse.quote(..., safe='')`）與無有效實體時的安全回退（`web_url = None`，絕不拼裝假連結）。
  - **LangChain Tool 頂層注入真實 `web_url` (`get_company_network_tool`)**：在回傳結構頂層提供標準化之 `web_url` 供模型直接引用。
- **Prompt 反造假與反佔位符強制規範 (`ai_core.py`)**：
  - 在 System Prompt 明確規範 Agent 當回覆企業集團股權網絡圖連結時，必須直接使用工具回傳之 `web_url` 欄位完整連結，嚴禁自行拼裝或輸出帶有 `company=test` 的無效佔位連結。
- **單元測試全覆蓋 (`tests/test_company_network_sanitizer.py`)**：
  - 新增 10 項完整單元測試，覆蓋 URL 邊界、真實公司名稱（含 Test）、upstream/downstream 字典關聯、整數代碼型別安全、深拷貝不可變性與上游污染修復。

## [2.20.1] - 2026-11-09

### 🎨 Telegram 訊息排版與 Markdown 解析重大加固（三軌容錯：Markdown ➔ HTML ➔ 純文字清洗）
- **徹底解決 Telegram Markdown 實體解析崩潰與整篇降級為生硬純文字之重大缺陷 (`tools/telegram_formatter.py`)**：
  - **清單符號防穿透 (`sanitize_telegram_markdown`)**：將模型產生的星號清單符號 `* ` 與 `+ ` 全面自動轉為圓點符號 `• `，徹底消除 Telegram Markdown v1 將首字星號誤判為未閉合粗體（`* **` 奇數星號引發 `Can't parse entities`）之致命問題。
  - **識別字下劃線防傾斜衝突**：自動偵測並轉義單詞與變數內部下劃線（如 `魏_家`、`action_decision`、`2330_TW` 等轉義為 `\_`），避免觸發未閉合斜體錯誤。
  - **粗體/斜體空白符號智能收緊**：自動去除 `** text **` 內部空格，避免標籤失去粗體語意。
  - **三軌階梯式防禦調度 (`safe_reply_formatted`)**：
    - **第 1 軌 (Markdown)**：以清洗過的高相容 Markdown 優先發送。
    - **第 2 軌 (HTML 自動轉換)**：若 Markdown 解析因複雜符號拋出異常，自動即時轉為 Telegram 原生 HTML 標籤（`<b>`, `<i>`, `<code>`, `<pre>`, `<a>`）發送，完全免疫底線與星號解析衝突。
    - **第 3 軌 (純文字語法標籤過濾)**：若 HTML 發送仍遇極端錯誤，自動剔除殘留之 `**`、`*`、`` ` `` 等符號，確保使用者永遠看到乾淨整齊的純文字，絕不出現破碎的符號。
- **全局訊息發送器重構 (`handlers/general.py`, `handlers/ai_cmds.py`, `handlers/stock_cmds.py`, `ai_core.py`)**：
  - 全面將原本容易靜默失敗並降級為生硬純文字的 `safe_reply_chunks`、`safe_reply_markdown`、`safe_reply_analysis` 與 `safe_reply_news` 統一重構為 `safe_reply_formatted`。
  - 在 `ai_core.py` 提示詞中明確加入 Telegram 排版清單規範，並於 `extract_followups_from_text` 階段實施預先清洗。

## [2.20.0] - 2026-11-09

### 🧠 888 Stock Quant v2.6.0 量化大腦與 Agent Skill 全面接入
- **本機 Antigravity Agent Skill 整合 (`~/.gemini/skills/888-stock-quant/SKILL.md`)**：
  - 成功掛載 `888-stock-quant` 專業級量化大腦技能，同步最新規範至 `~/.gemini/skills/` 與 `~/.gemini/config/skills/`。
  - 支援四步法操盤分析工作流（宏觀風控 ➔ 👑四重/🏆三重共振 ➔ 時序大模型/玄鐵回踩 ➔ 分位數區間與風控防守）。
- **9 大進階量化與情報工具鏈接入 (`tools/stockdata_quant.py`, `ai_core.py`)**：
  - 🔮 **Mistral Timestral-209M 時序大模型 (`get_timestral_predictions_tool`)**：自回歸預測未來 5 日目標價，提供 P10、P50、P90 蒙地卡羅風險區間。
  - 🔮 **Salesforce MOIRAI-2 時序基礎大模型 (`get_moirai_predictions_tool`)**：5 日目標價走勢預測與潛力排行榜。
  - 🎯 **多因子量化選股濾網 (`get_quant_screen_picks`)**：支援多模型、多方向（多/空）、本益比區間、最低預期漲幅、風報比、MA60 均線型態與法人連買條件自訂複合篩選。
  - 📶 **多維訊號共識卡 (`get_signal_alignment_tool`)**：整合時序大模型（TimesFM、Timestral、MOIRAI-2）、籌碼（外資/投信連買）、情報立場與產業前沿發現的共識評價。
  - 🎙️ **跨市場法說會即時追蹤 (`get_upcoming_earnings_calls_tool` & `get_ticker_earnings_calls_tool`)**：涵蓋台、美、日、韓跨國重量級法人說明會時程、倒數天數、簡報 PDF 與會議重溫影音直連，並支援查詢特定個股之歷史法說會與管理層財務展望。
  - 🌐 **台灣集團企業關聯與董監統編圖譜 (`get_company_network_tool`)**：串接經濟部商工登記資料，即時查詢公司統一編號、實收資本額、董監代表人與母子集團轉投資股權關聯網絡。
  - ⚡ **Clef-Flash System One 決策大腦評分 (`get_clef_stock_verdict_tool`)**：提供強烈買進、買進、觀望、迴避四象限動作機率、信心評分與進場優勢判定。
  - ⏱️ **台美日即時交易時段狀態監控 (`get_market_live_sessions_tool`)**：追蹤台股、日股（含東證午休盤）與美股之盤前、盤中、盤後與休市狀態及切換倒數秒數。
- **LangGraph 主 Agent 工具註冊與 Prompt 擴充 (`ai_core.py`)**：
  - 在 `ai_core.py` 的 `main_agent_tools` 完整綁定 9 大新工具，並於 System Prompt 明確指引模型在自然語言對話中主動調用。
- **全架構高可用快取與 SingleFlight 防穿透加固**：
  - 各新工具配置專屬 `TTLCache`（交易時段 2 分鐘、預測/共振 10 分鐘、法說會 15 分鐘、企業統編圖譜 1 小時）與例外安全平滑降級。

## [2.19.0] - 2026-11-09

### ⚡ 主力對話模型升級為 Gemini 3.8 Flash (OpenAI-compatible) 並保留 Groq 雙軌自動容錯 Fallback
- **主力 LLM 升級為 Gemini 3.8 Flash (`config.py` & `ai_core.py`)**：
  - 第一順位端點全面切換至 `https://llm.aiurl.tw/v1` (OpenAI API compatible)，預設模型設定為 `gemini-3.8-flash`（亦支援 `antigravity/gemini-3.8-flash`）。
  - 認證金鑰改由環境變數 `LLM_API_KEY` 注入（嚴禁硬編碼，舊紀錄金鑰已遮蔽）。
  - 完成 LangChain `ChatOpenAI` 與 LangGraph `ToolNode` / `bind_tools` 完整雙向驗證，支援 Function Calling 工具調用生命週期與繁體中文金融推論。
- **保留 Groq 自動降級容錯 (Fallback)**：
  - 備援端點維持原 Groq 架構 (`https://api.groq.com/openai/v1`)，模型採用 `openai/gpt-oss-20b`。
  - 當主力模型遇到超時或錯誤時，由 LangChain `with_fallbacks` 自動切換至 Groq 備援，確保主對話助理 24/7 不斷線。
- **同步專案配置與環境變數文件**：
  - 更新 `.env.example`、`AGENTS.md`、`README.md` 中的環境變數說明與示例。
- **生產主機部署與 Watchtower Scope 隔離加固 (`docker-compose.yml`, `start-watchtower.sh`)**：
  - 排查正式伺服器 `bitnami@git.glsoft.ai` 部署狀態，修正 Watchtower 範圍標籤由 `--scope none` 改為獨立具名 `--scope stockbot`，解決多個 Watchtower 實例互斥踢除問題。
  - 同步更新遠端主機代碼 (`git pull origin master`) 與 `.env` 配置檔，重新建立並以 Docker Compose 啟動 `telegram-bot-stock2` 容器，確認正式載入最新 Gemini 3.8 Flash 配置。
- **財報數值期間與「兆/億」大額貨幣單位防幻覺加固 (`tools/stock.py`, `ai_core.py`)**：
  - 徹底解決模型將台積電最新近四季營收約 4.94 兆新台幣（NT$ 4,944,817,029,120）幻覺誤認為「4,944 億」且腦補為「2023 年財報」之重大缺陷。
  - `get_financial_metrics` 工具新增 `reporting_period`（明確標註最新季報截止日 `latest_quarter_date`）、`_format_financial_amount`（大於 10^12 自動換算為「兆 TWD」，大於 10^8 換算為「億 TWD」）與 `unit_guidance` 單位指引。
  - 在 `main_agent_node` 與 `synthesizer_node` 提示詞中增設「財報期間與金額單位嚴禁幻覺鐵律」，強制模型回答財務問題時參照最新 TTM 季報日期，嚴禁依提問猜測過期舊年度。

## [2.18.1] - 2026-10-15

### ⚔️ ToBid 公標案深度情報旗艦升級：同場宿敵對抗雷達、機關採購情報與全市場廣域標案檢索
- **公標案宿敵對抗雷達 (`get_company_procurement_rivals`)**：
  - 新增完整同場競爭對手排行榜（交手次數、本公司勝場、對手勝場、相對勝率 %）。
  - 自動標記對抗強弱評級：🔴 遭遇強敵 (勝率 < 35%)、🟡 勢均力敵 (35%~65%)、🟢 絕對優勢 (勝率 > 65%)。
  - 深度揭露近期落標（未得標）案件與競爭者搶標明細，精確比對得標對手報價 vs 本公司報價與法定落標事由。
- **廠商兩造對決頭對頭比對 (`compare_procurement_vendors`)**：
  - 支援兩家廠商在政府公標案歷史上的同場對決分析（交手總次數、雙方各得標勝場、相對勝率對比與戰力領先評價）。
- **政府發包機關情報報告 (`get_procurement_unit_report`)**：
  - 查詢中央與地方機關（如空軍司令部、台電、鐵道局等）的採購體質：歷史招標公告總數、歷史已知決標總額、平均投標家數、流標率、單一投標率、前五大供應商集中度、主要得標承包廠商排行榜與歷史發案旺季月份。
- **全市場廣域標案檢索與採購預告 (`search_government_procurement_tenders`)**：
  - 支援跨機關、跨領域廣域關鍵字探勘（例如「無人機」、「變壓器」、「公部門資安」）。
  - 支援「招標中標案 (`kind=tender`)」、「已決標標案 (`kind=award`)」、「未來採購預告 (`kind=forecast`)」與「綜合檢索 (`kind=all`)」。
  - 針對採購預告 (`procurement_forecast`) 支援提前 1~3 個月預知機關即將發包之重大案件與預估預算。
- **綜合得標戰報全面對齊 ToBid 卡片佈局 (`get_company_government_tenders`)**：
  - 新增「得標時的底價落點與議價空間分析」（最低標/最有利標之決標占底價、底價占預算、決標占預算與議價空間解讀）。
  - 新增「承接標案類別」（勞務類、財物類、工程類件數）與「主力承接業務關鍵字」。
  - 擴充主要發包政府客戶排行榜 (Top 8) 與公標案同場對手排行榜 (Top 5)。
  - 增加若統計數據庫延遲時自動降級檢索近期已決標案件之高可用 Fallback 機制。
- **實體對應擴充與法規黑名單加固 (`check_vendor_procurement_compliance`)**：
  - 補足 3703 欣陸對應至實際公標案承接旗艦「大陸工程股份有限公司」（累計得標 519 場、2,171 億 NTD）。
  - 擴充 23 檔公標案主力股簡稱與別名字典。
  - 保留歷史停權期間 (`period`) 與申訴審議狀態 (`status`) 之向下相容解析。
- **Codex 嚴格代碼審查通過**：
  - 依據 Codex 審查反饋，消除 forecast 搜尋與 general 搜尋混淆缺陷、加固合規日期字段解析、修正雙方勝率計算基準為總決標勝場數，並嚴格限制綜合檢索筆數不超標。通過全模組無任何確認缺陷驗證。

## [2.18.0] - 2026-10-15

### 🏛️ ToBid 台灣政府標案情報與採購法合規風控 (公標案營收先行指標 & 停權黑天鵝排查)
- **ToBid 公開 MCP 整合 (`tools/tw_tenders.py`)**：
  - 串接 ToBid 台灣政府採購公開數據平台 (`https://api.tobid.tw/mcp`，免 API Key / 標準 JSON-RPC 2.0 規格)。
  - 新增 `get_company_government_tenders` 工具：即時查詢上市櫃公司投標歷史、得標次數、勝率 (%)、單一投標獨得率、歷年累計決標金額（億元 NTD）、前五大發包政府機關、主要同場競爭對手勝負紀錄，以及近期代表性決標標案。
  - 新增 `get_company_winning_tenders` 工具：直接查詢特定廠商或上市櫃公司實際得標的最新政府公標案明細清單（包含標案名稱、發包機關、決標金額、案號、決標日期與 ToBid 案件連結）。
  - 新增 `check_vendor_procurement_compliance` 工具：審查上市櫃公司是否名列行政院工程會採購法第 101 條「拒絕往來廠商（停權生效中）」黑名單與爭議案件，防範重大營收黑天鵝風險。
- **實體名稱解析 (Entity Mapping)**：
  - 內建台股國防軍工 (2634 漢翔、6753 龍德、8033 雷虎、2630 亞航)、資訊軟服 (6214 精誠、3029 零壹、2453 凌群、6112 邁達特)、營造水資源 (9933 中鼎、5521 工信、3703 欣陸、8473 山林水、8936 國統) 與重電綠能 (1519 華城、1503 士電、6873 泓德、6869 雲豹) 之代號/簡稱至官方登記全名自動映射，並支援 ToBid `find_entity` 動態補位。
- **高可用快取與防驚群保護**：
  - 整合 `tools/cache_util.py`，標案戰報 1 小時 TTL、合規查核 2 小時 TTL 分級快取。
  - 全流程受 `SingleFlight` 保護，確保高併發請求時只發起單次上游查詢，具備 Stale-While-Revalidate 降級容錯。
- **LangGraph 主對話助理無縫整合 (`ai_core.py`)**：
  - 註冊至 `main_agent_tools`，優化系統提示詞引導規則，使用者自然語言詢問特定標的之公標案戰報或停權合規時自動觸發。
  - 依照 Telegram 排版規範美化輸出，提供乾淨之 Emoji 粗體標題與 ToBid 查核外鏈。

## [2.17.2] - 2026-10-15

### 🛡️ 數值邊界全面加固：OverflowError 防護、非字串 Alias 防呆與回測費率有限性檢驗
- **超大整數 OverflowError 防護 (P1)**：
  - 在 `_validate_initial_cash()` 中顯式捕獲超大整數（如 `10**1000`）轉 float 時引發的 `OverflowError`，保證統一由 `HedgeFundAPIError` 返回可讀的錯誤訊息，避免未處理例外與 HTTP 500 崩潰。
- **別名解析防呆加固**：
  - `_extract_cash_option()` 增加對 `None` 與非字串值的型別安全防護，並攔截指數超大整數字串（如 `1e1000`）之 `OverflowError`。
- **回測多維度費率有限性檢驗**：
  - 在 `build_backtest_payload()` 中對 `transactionFeeRate`、`slippageRate`、`marginRatio` 增加 `math.isfinite()` 檢驗與 `OverflowError` 攔截，確保所有 JSON 數值符合 RFC 8259 嚴格規範。
- **回歸測試與版本標記**：
  - 補足 `10**1000`、`None` 輸入與費率非有限數值的全面測試，版本號升至 `v2.17.2`（更新日 `2026-10-15`）。

## [2.17.1] - 2026-10-15

### 🛡️ PR-Agent 程式碼審查加固：NaN/Infinity 防禦、別名衝突檢驗與 Async Mock 測試
- **數值防禦加固 (P1)**：
  - 抽取共用 `_validate_initial_cash()` 函式，導入 `math.isfinite()` 徹底阻絕 `float("nan")`、`float("inf")`、`float("-inf")` 與 `bool` 繞過門檻驗證，杜絕非法 JSON 與不合理的風控上限。
- **別名衝突偵測與 Command 層防護 (P2)**：
  - 加固 `_extract_cash_option`，當使用者輸入衝突且數值相異的多重別名（例如 `cash=50000 capital=60000`）時，主動拋出明確錯誤提示而非靜默覆寫；相同數值則和諧相容。
  - 同步於解析層攔截 `nan`、`inf` 與空字串輸入。
- **測試完整度提升 (P2)**：
  - 在 `tests/test_ai_hedge_fund.py` 增設 `NaN`、`Inf`、所有別名、非數值與多別名衝突測試。
  - 新增 `AIHedgeFundAsyncClientTests`，使用 `unittest.mock` 驗證 `analyze_async()` (POST, 202) 與 `get_task_status()` (GET) 之 HTTP 請求規格、路徑與空字串防護。
  - 版本標記升級至 `v2.17.1`（更新日 `2026-10-15`）。

## [2.17.0] - 2026-10-15

### 💰 AI Hedge Fund 支援期初資金自訂與第 16 位大師 Jev 決策模型正名
- **期初資金 (`initialCash`) 彈性設定與風控連動**：
  - `/ai2` 與 `/backtest` 完整支援多種別名輸入：`cash=`, `initial_cash=`, `capital=`, `initialcapital=`, `initialCash=`。
  - 客戶端與邊界層強制校驗最低金額門檻 $\ge \$100.0$（預設 $\$100,000.0$），低於 100、負數或非數值時即時阻斷並回傳明確繁中引導訊息。
  - 決策訊息與報告中明確顯示「💰 **期初配置資金**：`$xx,xxx`」，使風控模型推算之建議股數 (`recommended_shares`) 與曝險上限有明確依據。
- **16 位大師與量化模型全面正名**：
  - 全面更新 Telegram Bot `/ai2` 說明、快速鍵盤按鈕（`🏛️ 16 大師圓桌辯論`）、BotCommand 選單與內部註解，將歷史殘留之「14 大師 / 15 位」全數統一為 16 位。
  - 明確將最新加入的第 16 位分析師 `decision_model`（🧠 Jev 決策模型 / JEV Decision Model：SystemOne 高速結構化評估、T+1~T+3 方向機率與 PEAD drift）納入說明與測試案例。
- **非同步分析與任務輪詢客戶端擴充**：
  - 在 `tools/ai_hedge_fund.py` 中新增 `analyze_async()` (`POST /api/analysis/async`) 與 `get_task_status()` (`GET /api/task/{taskId}`) 方法，提供非同步任務支援。
- **合約測試與版本標記**：
  - 新增 `initialCash` 低於 100 門檻拒絕測試與非同步端點 URL 測試，版本標記升至 `v2.17.0`（更新日 `2026-10-15`）。

## [2.16.5] - 2026-10-14

### 🧠 Hedge Fund 委員會新增 Jev Decision Model
- 依 API v2 Swagger registry 新增合法 analyst key `decision_model` 至 `/ai2` 預設分析師清單與 Telegram 分析師顯示表。
- 同步更新 `/help`、README 與 AGENTS.md 的 16 位分析師說明；版本日期維持 2026-10-14。

## [2.16.4] - 2026-10-14

### 🔭 Watchtower 多實例共存修復
- 修正股票 Bot Watchtower 缺少 scope 導致清理其他實例的問題；明確採用 `--scope none`、自身 scope label 與股票 Bot 名稱過濾。
- 同步 Docker Compose 與啟動腳本，恢復 url2md 專用 scoped Watchtower。

## [2.16.3] - 2026-10-14

### 🔧 yfinance 版本比較與 Docker 發布鏈修復
- 實際部署啟動發現 `backtest-status` 無效指令名稱導致反覆重啟；保留合法 `/backtest_status` 並新增完整 handler 註冊測試。
- 正式主機確認 `/help` 仍是 14 位舊版：既有 Watchtower scope 為 url2md，股票 Bot 容器停留在 9/10。建立股票 Bot 專用監控，並將啟動腳本與 Compose 限定監控 telegram-bot-stock2。
- 查核正式主機每 4 小時 cron 日誌，1.7.0 同版均直接退出；同步主機 repository 並註解保留重複 cron，升版統一由 GitHub Actions 執行。
- 查核 Actions #41、#42、#43：commit/push step 均為 skipped；這些日常紀錄屬版本檢查。Docker workflow 歷史顯示 9/10 後至 10/14 程式改動才再次建置。
- 修正版本僅以字串不相等判斷升級的缺陷：workflow 與 shell 共用數值比較，較舊、相同或數值等價版本維持檔案與 Git 歷史；異常格式中止。
- 修正使用 `GITHUB_TOKEN` push 後無法觸發另一個 push workflow 的發布鏈缺口；升版成功後明確呼叫 reusable Docker workflow，並傳入新 commit SHA。
- 映像 SHA tag 與 revision label 取實際 checkout commit；`/help` 版本標記為 v2.16.3，固定版本更新日 2026-10-14。
- 新增實際執行 workflow Python 的同版、舊版、新版測試，以及隔離 Git repository 的 shell 無變更測試。

## [2.16.2] - 2026-10-14

### 🔄 yfinance CI/CD 檢查流程修復
- GitHub Actions 每日檢查會在 Step Summary 明確顯示目前版本、PyPI 最新版本，以及「No update; no commit or push」結果。
- 加入 workflow concurrency，避免手動執行與排程同時更新。
- 只有 `requirements.txt` 產生實際 staged diff 時才允許 commit/push。
- 修正 `check_and_update_yfinance.sh` 吞掉 `git pull`/`git commit` 錯誤的問題；`auto_update_yfinance.sh` 改為相容性代理入口，統一使用 canonical updater。

## [2.16.1] - 2026-10-14

### 📌 Telegram `/help` 版本辨識標記
- `/help` 與 `/start` 訊息新增 `v2.16.1` 版本標記與固定版本更新日，方便直接確認目前部署版本；日期只在改版時變更。

## [2.16.0] - 2026-10-14

### 🏛️ AI Hedge Fund API v2 全面相容與回測端點補全
- 依據 `https://hedgeapi.afpicapital.com/skill.md` 與 live Swagger v2.0.0，將 AI Hedge Fund 預設端點更新為 `https://hedgeapi.afpicapital.com`。
- 新增 `tools/ai_hedge_fund.py` API 邊界層，集中處理 15 位分析師 registry、`modelName`/`modelProvider`、portfolio snapshot、point-in-time、錯誤回應與大小寫安全的多標的解析。
- `/ai2` 支援逗號分隔多標的、模型/提供商、1~3 輪圓桌、分析師子集、歷史日期與 point-in-time 參數，並保留 David888 Wiki 深度報告發布。
- 新增 `/roundtable`、`/backtest`、`/backtest_status`、`/ai2health`，覆蓋獨立圓桌、可續接回測網格、回測結果查詢與 API 健康檢查。
- 補上 Telegram 長訊息分段、第三方 JSON 回應契約檢查與 15 位分析師回歸測試。
- 同步更新 `.env.example`、`README.md` 與指令選單，避免保留舊 API 位址與 14 位分析師描述。

## [2.15.2] - 2026-09-10

### 🇬🇧 倫敦證交所 (LSE) 與 🇪🇺 泛歐證交所 (Euronext) 官方清冊全量整合，全球 7 大交易所 32,000+ 檔大滿貫
- **LSE (倫敦證券交易所) 官方週度證券名冊全量整合 (`data/lse_stock_registry.json`)**：
  - 深入實踐倫敦證交所公開官方管道，透過公開頁面 CMS API 直接檢索並下載每週官方發布之 4 大類 XLSX 證券清冊（SETS、SETSqx CCP、SETSqx Non-CCP、EQS），全量收錄 **6,319 檔** 倫敦上市公司、國際 ADR、ETP 與各類股本證券。
  - 解析 Mnemonic（代號）、ISIN 國際證券識別碼、Issuer Name（發行機構名稱）、Security Type（證券類別）與 Currency（計價幣別），代號自動映射 Yahoo Finance 標準 `.L` 後綴（如 `SHEL.L`、`AZN.L`、`BP.L`、`HSBA.L`、`ULVR.L`、`BARC.L`、`LSEG.L`）。
  - 內建英國富時指數成分股高頻中文別名映射（匯豐控股 `HSBA.L`、殼牌 `SHEL.L`、阿斯利康 `AZN.L`、英國石油 `BP.L`、聯合利華 `ULVR.L`、葛蘭素史克 `GSK.L`、力拓 `RIO.L`、巴克萊 `BARC.L`、渣打 `STAN.L`、勞斯萊斯 `RR.L`、倫敦證交所 `LSEG.L` 等）。
- **Euronext (泛歐證券交易所) 官方全市場產品目錄清冊整合 (`data/euronext_stock_registry.json`)**：
  - 串接泛歐交易所 (Euronext) 官方 Product Directory 數據端點，收錄巴黎 (Paris)、阿姆斯特丹 (Amsterdam)、布魯塞爾 (Brussels)、里斯本 (Lisbon)、都柏林 (Dublin)、米蘭 (Milan)、奧斯陸 (Oslo) 共 7 大歐洲核心金融市場 **3,841 檔** 股票。
  - 依據交易市場自動精準映射 Yahoo Finance 交易所後綴：巴黎 `.PA`、阿姆斯特丹 `.AS`、布魯塞爾 `.BR`、里斯本 `.LS`、都柏林 `.IR`、米蘭 `.MI`、奧斯陸 `.OL`。
  - 內建歐洲藍籌巨頭中文別名（LVMH `MC.PA`、愛馬仕 `RMS.PA`、歐萊雅 `OR.PA`、道達爾 `TTE.PA`、空中巴士 `AIR.PA`、艾司摩爾歐股 `ASML.AS`、海尼根 `HEIA.AS`、法拉利 `RACE.MI`、挪威國家石油 `EQNR.OL` 等）。
- **全球 7 大主流交易所清冊大滿貫（官方清冊總量突破 32,050 檔）**：
  - 1. 🇹🇼 台股 TWSE / TPEx：2,234 檔
  - 2. 🇺🇸 美股 6 大交易所 (SEC EDGAR)：10,407 檔
  - 3. 🇭🇰 港股 HKEX：3,237 檔
  - 4. 🇯🇵 日股 JPX：4,003 檔
  - 5. 🇨🇳 陸股 A 股 SSE / SZSE：2,009 檔
  - 6. 🇬🇧 英股 LSE：6,319 檔
  - 7. 🇪🇺 歐股 Euronext：3,841 檔
- **跨市場解析引擎架構優化 (`tools/stock.py`)**：
  - 抽象出 `_get_market_and_display_name` 統一跨市場識別函式，精確輸出官方交易所全稱與中英雙語公司名。
  - 全面支援 `LSE:`、`EURONEXT:`、`UK:`、`EU:` 前綴，以及 `.L`、`.PA`、`.AS`、`.BR`、`.LS`、`.IR`、`.MI`、`.OL` 等國際後綴。
  - 嚴格遵守「台北跨日首查觸發 (Asia/Taipei 00:00)」+「SingleFlight 併發防驚群」+「Stale-While-Revalidate 災備平滑降級」體系。

## [2.15.1] - 2026-09-10

### 🌍 全球主流交易所清冊全量整合與「台北跨日首查觸發 (Lazy On-Demand)」每日更新體系
- **日股 (JPX) 與陸股 A 股 (SSE/SZSE) 官方清冊正式導入**：
  - **日本東京證券交易所 (`data/jpx_stock_registry.json`)**：收錄 **4,003 檔** Prime、Standard、Growth 與 ETF 標的，映射 `.T` 後綴，支援日文名稱與中文別名（如 `豐田` ➔ `7203.T`、`索尼` ➔ `6758.T`、`任天堂` ➔ `7974.T`、`軟銀` ➔ `9984.T`）。
  - **中國 A 股上交所與深交所 (`data/cn_stock_registry.json`)**：收錄 **2,009 檔** A 股與科創板標的，自動映射 `.SS` 與 `.SZ`，支援中文公司名稱與簡稱（如 `貴州茅台` ➔ `600519.SS`、`寧德時代` ➔ `300750.SZ`、`比亞迪A股` ➔ `002594.SZ`）。
  - **全球官方清冊總量突破 21,890 檔**：涵蓋 TWSE/TPEx (2,234)、全美 6 大交易所 (10,407)、HKEX (3,237)、JPX (4,003)、SSE/SZSE (2,009)。
- **落實「台北跨日首查觸發 + 併發收斂 + 災備降級」五星級每日更新架構 (`tools/stock.py`)**：
  - **日界線精準錨定**：以台北標準時區 `00:00 (Asia/Taipei)` 為每日更新分界，杜絕跨時區錯位。
  - **延遲求值 (Lazy On-Demand)**：不設半夜空轉定時任務，台北時間跨日後「第一次有人查詢時」（如 09:15）才觸發全球清冊最新檢索，無縫避開交易所半夜維護窗。
  - **全日共用 (24h Shared Cache)**：當天首次更新後，全日所有用戶與所有指令共用同一份本機快取，查詢耗時 0.0001 秒。
  - **併發收斂 (SingleFlight)**：跨日首發多個並發請求自動合併為單一任務，杜絕驚群效應。
  - **平滑降級 (Stale-While-Revalidate)**：若某交易所端點超時或連線重置，自動返回本機上一份資料並標記 `stale: True`，對話與查詢 0 報錯、0 中斷。

## [2.15.0] - 2026-09-10

### 🌐 美股與港股全市場官方清冊導入、跨市場智慧代碼映射與防幻覺強化
- **美股全市場官方清冊封裝 (`data/us_stock_registry.json`)**：
  - 串接美國證券交易委員會 (SEC EDGAR) 官方 `company_tickers.json`，收錄全美 **10,407 檔** 上市公司、ETF 與外國企業 ADR，提供官方 CIK 法人登記編號與正式英文全名。
  - 內建高頻美股中文別名映射表（如 `蘋果` ➔ `AAPL`、`微軟` ➔ `MSFT`、`輝達` ➔ `NVDA`、`特斯拉` ➔ `TSLA`、`台積電ADR` ➔ `TSM`、`波克夏` ➔ `BRK-B`、`SpaceX` ➔ `SPCX` 等 80+ 檔熱門標的）。
- **港股全市場官方清冊封裝 (`data/hk_stock_registry.json`)**：
  - 串接香港交易所 (HKEX) 官方 `ListOfSecurities_c.xlsx`，收錄主板與 GEM 共 **3,237 檔** 股本證券、ETF 與 REITs，提供原生繁體中文名稱、每手股數與 ISIN 國際證券識別碼。
  - 支援港股純數字代碼（如 `700`、`0700`、`00700` 自動標準化為 `0700.HK`，`9988` ➔ `9988.HK`，`3690` ➔ `3690.HK`）與繁體中文名稱直接查詢（如 `騰訊` ➔ `0700.HK`、`阿里巴巴` ➔ `9988.HK`、`美團` ➔ `3690.HK`、`小米` ➔ `1810.HK`、`比亞迪` ➔ `1211.HK`、`匯豐` ➔ `0005.HK`）。
- **跨市場代碼解析引擎升級 (`tools/stock.py`)**：
  - 統一台股 (2,234 檔)、港股 (3,237 檔)、美股 (10,407 檔) 三大市場的解析邏輯，優先序：已知別名 ➔ 中文精確匹配 ➔ 國際後綴 ➔ 數位代號判斷 (ETF / 台股 / 港股) ➔ 美股英文代號 ➔ 中文子字串搜尋 ➔ 2MD 網路搜尋。
  - 在 `get_stock_prices` 與 `get_financial_metrics` 工具中，針對台股、港股、美股自動附加對應官方名稱、所屬交易所市場（TWSE/TPEx/HKEX/US）與產業資訊，徹底杜絕 LLM 在各市場個股背景上的幻覺。
- **自動化清冊維護腳本 (`scripts/update_stock_registries.py`)**：
  - 提供一鍵自動下載並更新 SEC EDGAR 與 HKEX 最新官方名冊的自動化工具。

## [2.14.4] - 2026-09-10

### 🛡️ 全架構離線韌性、災備降級與多級快取體系 (Full-Architecture Data Resilience)
- **888 Stock Quant 全量化指令全面接入 Stale-While-Revalidate 災備降級 (`tools/stockdata_quant.py`)**：
  - 為 `/macro`（總經風控）、`/pick`（共振強勢選股）、`/tfm`（TimesFM 時序預測）、`/xt`（玄鐵回檔選股）、`/broker`（主力分點籌碼）以及 `/cal`（全球總經與美股重磅行事曆）全面補強 `_cache.get_stale()` 容錯降級機制。
  - 當上游伺服器維護、網路瞬斷或 API 超時時，自動無縫回傳最後已知有效數據（Stale Cache），並於日誌標註降級事件，確保 Telegram Bot 永不中斷服務。
- **全庫數據依賴模組離線生存能力盤點與架構統一**：
  - 嚴格落實「內建靜態底座 (Tier-1) ➔ 本機持久化快取 (Tier-2) ➔ 多節點分散式探測 (Tier-3) ➔ 過期平滑降級 (Tier-4)」的四層韌性架構。

## [2.14.3] - 2026-09-10

### 🛡️ 台股智慧代碼解析、Prophet 5日時序預測升級與產業幻覺根除
- **台股上市/上櫃全市場自動映射與內建離線備援 (`tools/stock.py`)**：
  - 徹底解決純數字股票代碼（如 `1476`, `2330`, `3293`, `0050`）在 Yahoo Finance 查無數據的嚴重問題。
  - 內建封裝包含 TWSE (上市 1,331 檔) 與 TPEx (上櫃 903 檔) 共 2,234 檔股票與中文全名稱對照表（`data/tw_stock_registry.json`），打包進 Docker 映像檔，具備 100% 零網路依賴（Offline-Ready）離線啟動能力。
  - 運行時採 Tier-1（內建清冊）-> Tier-2（法人機構日報動態快取更新）雙層架構，自動將代號精準映射為 `.TW` 或 `.TWO`，並支援中文公司名稱直接識別（如 `儒鴻` -> `1476.TW`、`鈊象` -> `3293.TWO`）。
- **根除公司產業與估值幻覺 (Zero Hallucination Grounding)**：
  - 在 `get_stock_prices` 與 `get_financial_metrics` 工具回傳資料中強制附加公司真確資訊 (`company_profile`: 公司名稱、所屬板塊、所屬產業與業務摘要)，直接將 1476 儒鴻定位為 `Apparel Manufacturing (紡織成衣製造業)`，杜絕 LLM 誤認或臆測為「半導體封測」。
  - 在 `ai_core.py` 系統提示詞與 `synthesizer_node` 綜合生成節點中加入強約束防線，嚴禁在缺少財報資料時憑空編造 EPS、本益比或毛利率等偽數字。
- **Prophet 5 日時序預測指令全面強化 (`/p`)**：
  - 指令輸入自動支援純數字台股代號（如 `/p 1476` 自動解析為 `1476.TW`）。
  - 新增 `voidful/tw_stocker` 歷史數據零延遲備援，遇 Yahoo Finance 缺值或連線異常自動容錯。
  - 修復 `Date` / `Datetime` 欄位與時區索引問題，並將輸出升級為格式化 Markdown 預測表格（日期、預測價格、樂觀上限、保守下限、預期幅度 %），附帶置信區間圖表。
- **全系列分析指令全面支援純數字代碼**：
  - 包括 `/s`、`/p`、`/sepa`、`/val`、`/earn`、`/corr`、`/tfm`、`/broker`、`/ai`、`/ai2` 全面接入 `resolve_ticker`。

## [2.14.2] - 2026-09-10

### 🛡️ 全面修復午夜邊界問題 (Midnight Boundary Problem) 與時區臨界防禦
- **`tools/stock.py`**：修復 `yf.download` 的 `end=dt.datetime.now()` 在午夜 00:00~00:05 區間調用時因左閉右開（exclusive）截斷而漏失前一日 K 線收盤數據的重大 Bug，改採 `period="3mo"` 安全週期。
- **`tools/tw_institutional.py`**：修復伺服器 UTC 與台股台北時區午夜錯位問題。全面導入 `ZoneInfo("Asia/Taipei")`，並設置 15:30 證交所 T86/QFIIS 法人籌碼發布時間閘門，未滿 15:30 自動從前一交易日推算，杜絕盤前向證交所發送無效請求。
- **`tools/stock_analysis.py`**：修復美股財報日程與 UTC 午夜邊界錯位。將 `get_earnings_briefing` 的比較基準日由 UTC 改為美東時間 `America/New_York`，防止美東晚間盤後 20:00 (EDT) 分析時因 UTC 跨入次日而誤將當天盤後剛發布的財報提早淘汰。
- **`tools/tw_stocker.py`**：日線 Resample (`1D`) 聚合前明確轉換為 `Asia/Taipei` 台北標準時區，確保 Daily DatetimeIndex 錨定在台灣交易日午夜，避免被 UTC 00:00:00 邊界切割。
- **`Dockerfile` & `requirements.txt`**：在容器中安裝 `tzdata` 並設置 `ENV TZ=Asia/Taipei`，確保底層 Debian 容器時區與系統日誌一律與台灣交易市場保持同步。

## [2.14.1] - 2026-09-10

### 🛠️ 量化指令與外部 API 相容性修復
- 修正 `/pm top` 被當成一般關鍵字而回傳空結果的問題，並確保熱門市場備援列表仍會排除體育賽事。
- 修正 `/tfm <ticker>`：改讀取 888 Stock Quant 的單一標的預測歷史，只保留依標準化時間（ISO 8601／Unix 秒／Unix 毫秒／`YYYY/MM/DD` 斜線日期）倒序排列的 TimesFM 項目，缺少時間欄位時安全排到末端；`/tfm top` 維持排行榜模式。
- 支援行事曆別名 `/cal macro`、`/cal economic`、`/cal rate`、`/cal commodities`，並修正 FedWatch API `target_rates/current_probability` 欄位映射。
- `/macro` 顯示使用者要求的市場；若上游回傳市場代碼不一致，明確標示 API 契約警告。
- `/chip` 同時附加近 20 日 Top 3 買超與賣超券商分點。
- 新增受約束的 `xlrd>=2.0.2,<3.0.0` 依賴以支援舊式 `.xls` 試算表；明確隔離 `XLRDError` 與一般解析例外，避免損毀檔案造成程序中斷；並限制上傳文件注入 LLM 的內容長度、隔離不可信文件指令。
- 補上量化整合回歸測試，涵蓋外部 API 欄位與指令別名相容性。

## [2.14.0] - 2026-09-10

### 👑 888 Stock Quant 量化平台全量導入：共振選股、TimesFM、大盤風控與主力分點
- **全新量化工具模組 `tools/stockdata_quant.py`**：
  - 串接 `stockdata.david888.com` 官方 REST API，全模組配備 `SingleFlight` 並發合併與 `TTLCache` 防驚群快取保護。
- **👑 多模型交集共振焦點選股推薦 (`/pick` / `/resonance`)**：
  - 終結機器人只能被動問答的限制，實現盤前「主動推薦強勢標的」。
  - 涵蓋 `👑 四重共振`（玄鐵買點 ∩ 法人鎖碼 ∩ LSTM ∩ TimesFM）、`🏆 三重共振`、`🔮 雙 ML 共振` 與 `⚖️ 高盈虧比` 清單，標註預期潛力、P/E 與法人連續買超張數。
- **🛡️ 宏觀市場風控制度與建議投資曝險比例 (`/macro` / `/regime`)**：
  - 監控加權指數 (`^TWII`)、S&P 500 (`SPY`)、費城半導體 (`^SOX`) 季線與 VIX 恐慌指數。
  - 科學輸出具體的建議投資曝險比例（0% ~ 100%）與半導體動態警戒（如「費半破季線科技股上限 30%」）。
- **🧠 Google TimesFM 2.5 500M 時序基礎大模型預測 (`/tfm` / `/timesfm`)**：
  - 升級傳統 Prophet，引入 Google Research 預訓練 500M 參數時序 Decoder 大模型。
  - 提供 1~5 日中位目標價預測與真實盈虧比（Risk/Reward Ratio: $RR = \frac{P_{50}-P_0}{P_0-P_{10}}$），支援看漲榜與看跌避險榜。
- **🗡️ 玄鐵重劍波段回調技術買點 (`/xt` / `/xuantie`)**：
  - 「順大勢 (MA60>MA120) 逆小勢 (回踩季線/半年線支撐帶 ±3%)」低吸起漲策略，與 Minervini SEPA 突破追高策略形成完美互補。
- **🏢 台灣個股券商關鍵主力分點明細 (`/broker`) 與 `/chip` 雙重升級**：
  - 查詢特定台股近 20 日前 10 大買超與賣超券商分點（如港商麥格理、美商高盛、凱基台北等）及精確張數。
  - `/chip` 自動附帶近 20 日主力買超分點 Top 3，法人與分點情報一網打盡。
- **📅 全球總經、美股重磅財報與 CME 官方利率行事曆 (`/cal` / `/calendar`)**：
  - 結構化美股重量級企業財報行事曆（Oracle, Adobe 等）及預期 EPS。
  - 全球重磅總經指標（CPI、非農、PMI）公布日程。
  - CME FedWatch 官方聯準會利率目標區間機率與 FOMC 倒數。
  - 黃金、WTI 原油、銅博士週期行情總結。
- **🤖 LangGraph 主 Agent 全自動工具調用**：
  - 主 Agent 注入六大新工具（`get_resonance_picks`、`get_macro_regime_analysis`、`get_timesfm_predictions_tool`、`get_xuantie_pullback_picks`、`get_broker_branch_trades`、`get_market_investing_calendars`）。
  - 使用者以自然語言詢問「今天推薦買什麼？」、「現在大盤風險多大？」、「台積電有哪些分點在買？」，AI 皆可主動調用對應量化工具。
- **🧪 README 測試指南與 Telegram 提問範例完整收錄**：
  - 於 `README.md` 增設專屬「測試指南與 Telegram 提問範例」專章，整理斜線指令測試清單與自然語言常用問句範本，支援一鍵複製實測。

---

## [2.13.0] - 2026-09-10

### 🔮 Polymarket 預測市場前瞻情報與總經政策定價導入
- **全新工具模組 `tools/polymarket.py`**：
  - **100% 免 API Key 直連**：串接 Polymarket Gamma API 公開端點，讀取市場元數據、即時賠率定價（`outcomePrices`）、24小時成交額（`volume24hr`）、總流動性（`liquidityNum`）與結算日期。
  - **真金白銀市場共識定價**：提供傳統新聞與社交情緒缺乏的「前瞻真實機率（Skin-in-the-game Forward Odds）」，涵蓋聯準會降息/升息幅度分布、美國經濟衰退、全球關稅政策、大選與重要科技催化劑（OpenAI、IPO 等）。
  - **文字進度條與排版美化**：輸出直觀的 ASCII/Unicode 百分比進度條（如 `[████░░░░] 45.5%`），清晰標註 24h 成交額與流動性深度。
- **專屬指令 `/pm [關鍵字]` 與快捷互動**：
  - `/pm` 或 `/pm top`：自動掃描全球總經、利率政策與商業科技最熱門的高流動性預測合約，並過濾純體育賽事雜訊。
  - `/pm fed` / `/pm recession` / `/pm ai`：依關鍵字與 Polymarket Tag 智能檢索指定主題的精確機率。
  - 隨附動態 Inline Keyboard（`[🔮 聯準會利率路徑]`、`[🔮 2026 經濟衰退]`、`[🔮 AI 與科技催化劑]`、`[⛓️ 利率傳導鏈分析]`）。

### 🛡️ 台灣 ISP DNS 劫持防禦與 2MD 集群穿透架構
- **徹底避開 182.173.0.181 污染 Sinkhole**：
  - 實測發現台灣主要 ISP（如中華電信）因預測市場法規監管，會以 DNS 污染將 `polymarket.com` 導向警政警示 IP `182.173.0.181`，引發 `SSL: self-signed certificate (Error 60)`。
  - 全面將 Polymarket 請求導向現有 2MD 代理集群（`https://2md.aiurl.tw` / `https://create360.ai`），以純 REST 模式在海外節點解析轉發，100% 毫秒級通暢直達。
  - **自動排除區域封鎖節點**：智能識別並跳過南韓 IP 封鎖頁面（`법적 사유로 이용 불가`），確保高可用性。
- **零額外依賴與極致輕量化**：
  - 拒絕引入需要編譯的龐大 `py_clob_client` / `web3` / `eth-account` 套件，純 HTTP REST + `requests`/`aiohttp` 實現，保證 Docker 映像檔輕量與快速建置。
  - 內建 `tools/cache_util.py` 5 分鐘 `TTLCache` 與 `SingleFlight` 防驚群請求合併。

### ⛓️ 金融邏輯傳導鏈 (`/chain`) 與 LangGraph Agent 深度賦能
- **傳導鏈定量機率加權 (`tools/transmission.py`)**：
  - `/chain` 在推導總經與地緣事件時，自動呼叫 Polymarket 提取當前鏈上機率共識，將原本純「定性因果推導」升級為「定量情境加權評估」。
- **LangGraph 主 Agent (`ai_core.py`) 雙工具注入**：
  - 註冊 `get_polymarket_predictions` 與 `get_polymarket_macro_sentiment` 工具。
  - 自然語言對話支援（如「*Polymarket 現在對聯準會 9 月降息的機率是多少？*」），AI 自動調用即時市場定價並進行專業分析。

---

## [2.12.0] - 2026-09-08

### 📂 Google Magika 本地深度學習檔案類型識別與安全防護
- **全面整合 Google Magika (`tools/file_intel.py`)**：
  - **100% 本地 CPU 推論**：採用內建的 1MB ONNX 模型與 `onnxruntime`，單檔識別延遲僅約 5ms，零網路傳輸與外部 API 依賴。
  - **Docker Build 映像檔原生內建**：依賴直接納入 `requirements.txt`，映像檔打包階段即自帶完整模型檔，啟動即用。
  - **深層雙重安全過濾 (Security Gate)**：
    1. **副檔名主動防禦**：阻截 `.exe`、`.sh`、`.bat`、`.ps1`、`.apk` 等潛在危險副檔名。
    2. **Magika 內容深度學習審查**：防止惡意執行檔（ELF、PEbin、Mach-O）或 Shell 腳本偽裝成 `.txt`/`.csv`，保障伺服器安全。

### 📊 財務研報 (PDF) 與投資對帳單 (CSV / Excel) 智慧解析路由
- **Telegram Document 檔案上傳無縫處理 (`MessageHandler(filters.Document.ALL)`)**：
  - 支援使用者在聊天室直接發送文件，並可附帶說明文字（如「*請分析這份台積電財報的毛利率展望*」或「*這是我的持股對帳單，請評估集中度風險*」）。
  - **PDF 財務與投資研報 (`pypdf`)**：自動讀取並萃取前 20 頁文字（上限 15,000 字元），標註文字層完整度。
  - **CSV / TSV 投資數據與對帳單 (`pandas`)**：自適應多編碼（UTF-8、Big5、CP950），解析數據維度、欄位清單、前 15 筆表格預覽與數值統計摘要 (`describe()`)。
  - **Excel 財務試算表 (`openpyxl`)**：支援多工作表掃描、結構解析與表格預覽。
  - **TXT / Markdown / JSON 筆記**：安全編碼解碼與上下文長度適配。
- **AI 專家智慧串接與 Telegram 4096 字元安全分段**：
  - 將萃取出的結構化數據注入 LangGraph 主 Agent，AI 專家可主動調用即時行情（`get_stock_prices`）、估值（`get_dcf_valuation`）等工具進行交叉驗證。
  - 實作 `split_telegram_text` 與 `safe_reply_chunks`，長篇分析自動切分發送，避免超過 Telegram 單則 4096 字元限制。

---

## [2.11.0] - 2026-09-04

### 🛡️ 2MD 快取防護、防驚群 SingleFlight 與 Timeout 調優
- **新增 `tools/cache_util.py` (TTLCache & SingleFlight)**：
  - **分級記憶體 TTL 快取**：針對 2MD SERP 搜尋（10分鐘）、URL Markdown 讀取（1小時）、個股新聞（10分鐘）、13F 持倉（2小時）、Form 4 內部人（30分鐘）、軋空指標（20分鐘）建立線程安全之 TTL 快取，快取命中時延遲從數秒降至 0.0001 秒，降載 80%+。
  - **防驚群 SingleFlight (請求合併)**：實作並發互斥等待機制，當多個用戶/群組同時查詢相同標的或快取過期時，僅由單一請求打向外部 2MD，其餘並發請求等待並共享相同結果，徹底根除「驚群效應 (Thundering Herd Problem)」。
  - **Stale-While-Revalidate 容災降級**：當外部 2MD 節點遭遇臨時網路波動或連續超時時，優先回傳剛過期的歷史快取（Stale Cache），防止所有流量雪崩穿透並衝垮末端的 Yahoo / Google 爬蟲。
- **2MD 逾時時間合理化**：
  - 將 2MD 搜尋逾時從 6.0 秒調升至 8.5 秒，提供充足的 SERP 檢索餘裕，避免誤判中斷。
  - 網頁內文 Reader 逾時調優至 12.0 秒。

### ⚡ Investing.com 官方無反爬 RSS 高速快訊整合
- **多頻道官方 RSS 直連**：
  - 整合 Investing.com 原生 RSS，包含繁體中文焦點快訊 (`investing_hk`)、全球股市 (`investing`)、大宗商品期貨 (`investing_commodities`)、全球公債與利率 (`investing_bonds`)、外匯市場 (`investing_forex`)。
  - 享有毫秒級超低延遲（<0.5s）與零 Cloudflare 反爬阻擋優勢。
- **`/hot` 即時快訊擴充**：
  - `/hot` 指令支援 `/hot investing_hk` (繁中焦點)、`/hot commodities` (原油/黃金大宗商品)、`/hot bonds` (美債利率)、`/hot forex` (外匯)。
- **個股新聞備援鏈升級**：在 `tools/news.py` 中將 Investing.com RSS 納入個股快訊比對備援，進一步強化整體新聞高可用性。

---

## [2.10.0] - 2026-09-01

### 💬 Telegram 動態主動續問按鈕 (Dynamic Follow-up Prompts)
- **情境智慧按鈕生成 (`generate_followup_keyboard`)**：當 LLM 完成對話回覆後，系統會自動提煉對話中的個股標的（如 `2330`、`TSLA`、`NVDA`、`台積電`）或總體經濟主題（如 `降息`、`通膨`、`關稅`），在訊息底部動態附帶 2~4 個高關聯度的一鍵續問按鈕（如 `[🏢 查三大法人籌碼]`、`[💰 計算 DCF 合理價]`、`[📐 檢驗 SEPA 趨勢]`、`[🏛️ 召開 14 大師圓桌辯論]`）。
- **`CallbackQueryHandler` 無縫事件分發**：點擊按鈕即可立即觸發量化運算或下一輪對話，實現連續探索式的流暢人機互動體驗。

### 🔄 yfinance 每日自動追版與全自動 CI/CD 流水線
- **新增 `.github/workflows/auto-update-yfinance.yml`**：每日台灣時間早上 08:30 自動向 PyPI 查詢 `yfinance` 最新版本。
- **自動化依賴升級與映像檔建置**：一旦發現新版本，自動更新 `requirements.txt`、提交 Git Commit 並推送到 `master`，無縫觸發 Docker Multi-Arch Build 並推送到 Docker Hub。

---

## [2.9.0] - 2026-09-01

### 📰 台美股智慧新聞路由整併 (`/n` 支援代碼與中文名)
- **新聞指令智慧整合 (`/n`)**：整併原先分散的 `/n` (美股新聞) 與 `/ny` (台股新聞)，支援自動識別台股（如 `2330`、`台積電`、`2330.TW`）與美股/全球市場（如 `TSLA`、`特斯拉`、`IBM`、`NVDA`、`SpaceX`）。
- **多來源智慧分流**：
  - 台股自動調用 2MD 繁體中文即時搜尋與 Yahoo 股市新聞備援。
  - 美股自動調用 2MD 財經快讀與 yfinance 即時新聞 API。
- **保留 `/ny` 相容別名**：`/ny` 自動轉發至 `/n` 智慧路由處理，確保舊使用者使用習慣不中斷。
- **自然語言對話無縫銜接**：主對話 Agent 深度整合 `get_financial_news` 與 `search_financial_web`，使用者無需記誦指令，直接在聊天中詢問「*台積電最近有什麼利多消息*」或「*特斯拉最新財經新聞*」，即可取得即時摘要與來源連結。

---

## [2.8.0] - 2026-09-01

### ⏳ 對話 Session 3 天自動過期機制 (72h TTL) 與 `/new` 指令
- **Session 72 小時自動過期 (TTL)**：自動追蹤每位使用者的最後活動時間戳記，當閒置超過 3 天時自動呼叫 `clear_context(thread_id)` 清理舊上下文記憶，並於回覆頂部附帶溫馨提示 `💡 *(距離上次對話已超過 3 天，系統已自動為您重置記憶並開啟全新對話)*`。
- **新增手動清空記憶指令**：支援 `/new` 與 `/clear` 指令，使用者可隨時手動重置對話上下文並開啟全新主題。
- **選單與快捷鍵盤升級**：在 `/start` 鍵盤與 Telegram 官方指令清單中註冊 `/new` 與 `/clear`。

---

## [2.7.0] - 2026-09-01

### 🏢 台灣證交所 (TWSE) 與 櫃買中心 (TPEX) 三大法人官方籌碼整合
- **新增 `tools/tw_institutional.py`**：直接串接台灣證券交易所（TWSE T86 買賣超明細報表、MI_QFIIS 外資持股統計）與證券櫃檯買賣中心（TPEX 3itrade 上櫃三大法人買賣超）官方開放 REST API。
- **張數精確統計與籌碼指標計算**：
  - **當日籌碼明細**：外資（含陸資）、投信、自營商（自行買賣與避險）精確買賣超「張數」與三大法人合計。
  - **連買連賣指標**：追蹤外資與投信連續買超/賣超天數（連買天數、連賣天數）。
  - **多日累計籌碼**：計算近 5 日、10 日、20 日外資、投信與三大法人累計買賣超張數。
  - **外資持股比重**：取得全體外資及陸資總持股比例 (%) 與持股張數。
- **本地磁碟快取與多執行緒加速**：建置 `data/cache/institutional/` 磁碟快取機制，搭配 `ThreadPoolExecutor` 平行擷取歷史交易日，實現毫秒級響應並避免頻繁請求官方 API 遭遇 Rate Limit。
- **新增 `/chip <股票代碼>` 指令**：支援一鍵產出三大法人籌碼日報卡片（例如 `/chip 2330.TW`、`/chip 3293.TWO`、`/chip 2603`）。
- **量化指令排版全面卡片化**：徹底移除 `/sepa`、`/val`、`/earn`、`/corr` 之原始 JSON 格式傾倒，全面升級為排版優美、富含 Emoji 與關鍵指標診斷的 Telegram Markdown 卡片，並修復快捷鍵盤指令提取邏輯。
- **LangGraph 主對話 Agent 深度整合**：註冊 `get_tw_institutional_analysis` 工具，支援自然語言直接詢問台股法人籌碼動態。

---

## [2.6.0] - 2026-08-31

### 📊 台股每日全市場資料庫整合 (`voidful/tw_stocker`)
- **新增 `tools/tw_stocker.py`**：整合 voidful/tw_stocker 台股歷史 OHLCV 資料庫（包含 1000+ 檔台股與 ETF），提供標準化日 K 與 5 分鐘聚合解析。
- **yfinance 台股高可用備援機制**：在 `tools/stock.py` 與 `tools/stock_analysis.py` 中建立自動 Fallback，當 Yahoo Finance 遭遇 Rate Limit 或網路連線異常時，自動切換至 GitHub 靜態資料庫，實現台股行情與技術指標查詢零失敗率。

### 🏛️ 美股 Fama-French 多因子風險歸因與 20 年 ETF 基準 (`voidful/us_fddk`)
- **新增 `tools/us_fddk.py`**：實作 Fama-French 多因子模型 (Market $\beta_{mkt}$, Size $\beta_{SMB}$, Value $\beta_{HML}$, Momentum $\beta_{UMD}$) 與年化超額選股 Alpha ($\alpha$) 歸因。
- **新增 `/ff <股票代碼>` 指令**：支援一鍵計算個股因子曝險（例如 `/ff NVDA`、`/ff AAPL`），精確診斷成長/價值與大小市值風格。
- **ETF 跨資產配置基準**：對接 voidful/us_fddk 實盤 Paper 交易狀態（v25 80% VUG / 20% GLD vs SPY），提供全天候資產配置參考。
- **Agent 工具庫註冊**：新增 `get_fama_french_factor_analysis` 與 `get_us_fddk_live_benchmarks` 至 LangGraph 主對話代理人。

---

## [2.5.0] - 2026-08-31

### ⛓️ 金融邏輯傳導鏈與事件因果分析 (Financial Transmission Chain)
- **新增 `tools/transmission.py`**：整合 DeepEar Lite 即時信號與事件傳導鏈引擎，針對宏觀政策、地緣政治、產業異動自動拆解「一級直接影響 ➔ 二級產業鏈傳導 ➔ 三級台美股受惠/受害個股標的與代號」，並附帶邏輯證偽條件。
- **Mermaid 因果圖視覺化**：自動產出標準 Mermaid 流程圖語法，在 Telegram 與 David888 Wiki 直觀呈現傳導路徑。
- **新增 `/chain <事件或主題>` 指令**：支援快速傳導鏈分析（如 `/chain 聯準會降息`、`/chain 中東地緣政治`）。

### 🔥 華語高頻重大即時快訊 (NewsNow API Integration)
- **多源盤中快訊擴充**：於 `tools/news.py` 整合 NewsNow 模組，支援即時抓取 **財聯社 (CLS 盤中快訊)**、**華爾街見聞 (全球宏觀)** 與 **雪球 (熱門討論榜)**。
- **新增 `/hot [cls|wallstreetcn|xueqiu]` 指令**：供使用者一鍵掌握最新盤中突發頭條與熱搜趨勢。
- **Agent 工具庫註冊**：新增 `analyze_market_transmission_chain` 與 `get_hot_news_flash` 至 LangGraph 主對話代理人，自然語言即可觸發。

---

## [2.4.0] - 2026-08-30

### 📐 對沖基金量化研究工具
- 新增 `tools/stock_analysis.py`：Mark Minervini SEPA 8 項 Trend Template、Stage 2/VCP 診斷、pivot 與風險停損。
- 新增五年 FCFF DCF：以即時 `^TNX` 10 年期殖利率估算風險自由利率與 WACC，提供 Bull/Base/Bear 情境及 WACC/終值成長敏感度矩陣。
- 新增 Earnings Briefing：財報日期、EPS/營收共識、分析師目標價及最近四季 beat/miss 紀錄；資料缺失時保留限制。
- 新增 2 至 5 檔股票的 90 日報酬相關矩陣與 S&P 500 Beta 分析。

### 🧭 2MD Smart Money 與社群情報
- 新增 `tools/market_intel.py`：Dataroma/WhaleWisdom 13F、OpenInsider/Finviz/SEC Form 4、short squeeze/借券費率及 Reddit WSB/StockTwits 情緒工具。
- 所有外部情報查詢依序使用 `2md.aiurl.tw`、`2md.glsoft.ai`、`create360.ai`，保留來源摘錄並在資料不足時明確回報。

### 🤖 Agent 與 Telegram 整合
- 將八項新工具註冊至 LangGraph 主對話 Agent，並加入量化資料不完整時不得猜測的提示規則。
- 新增 `/sepa`、`/val`、`/earn`、`/corr` 快速指令與 `/help` 說明指令；同步更新 Telegram 官方指令選單 (`set_my_commands`)。
- 優化 `/start` 與 `/help` 說明文字（加入量化與 13F/內部人自然語言範例）與底部快捷鍵盤 (`ReplyKeyboardMarkup`)。
- 新指令將 yfinance、計算與 JSON 報告透過 executor 執行，並以 4096 字元限制及 Markdown fallback 安全傳送。

## [2.3.0] - 2026-08-28

### 🌐 David888 Wiki 智能發布工具鏈整合 (David888 Wiki Publisher)
- **實作 `publish_to_wiki` LangGraph Tool**：遵循 `wiki.david888.com` 最新規範，嚴格遵守「開頭第一行必為 `# Document Title`、移除前置客套對話、自動配置 `[TOC]` 與美化主題（支援 `claude-canvas`、`retro`、`tokyo-night` 等）」，並保證永遠回傳公開閱讀連結 `shareUrl`。
- **主對話 Agent 自主長文發布**：LLM 大腦在產出深度研究報告、跨公司比較或使用者要求生成分享網址時，可自主調用 `publish_to_wiki` 生成高階排版 Wiki 網頁。
- **`/ai2` 14 位大師投資委員會全自動 Wiki 發布**：在執行 `/ai2` 時，自動在背景將 14 位投資大師個別深入論點、圓桌會議辯論共識/分歧、建議倉位與執行理由打包發布至 David888 Wiki，並於 Telegram 訊息末尾提供一鍵網頁閱讀連結。

---

## [2.2.0] - 2026-08-27

### ⚡ 全面非阻塞併發升級 (Non-Blocking Concurrency)
- **PTB 全局並發更新引擎**：啟用 `concurrent_updates=True`，使每個使用者的訊息與指令皆作為獨立 `asyncio.Task` 平行處理，徹底解決請求排隊卡死瓶頸。
- **背景執行緒池擴容**：配置 32 個並發 worker (`ThreadPoolExecutor(max_workers=32)`)，支撐多人同時查詢 yfinance、新聞爬蟲與 Prophet 運算。
- **圖表繪製非阻塞與記憶體化**：`/s`（日/週/月 K 線）與 `/p`（Prophet 預測圖）繪圖運算全面移至背景執行緒，並改用 `io.BytesIO` 記憶體串流傳輸，不再凍結事件迴圈。
- **思考狀態提示與自動刪除**：LLM 處理期間發送 `⏳ 思考與處理中，請稍候...` 提示，回應完成後自動刪除，保持聊天室清爽。

### 💬 自然語言深度整合與指令精簡
- **整合 `/ai` 與 `/llm` 至主對話代理**：使用者可直接以自然語言詢問（如「分析 2330.TW 基本面與技術面」），系統自動調用即時行情、財務指標、新聞與 2MD 搜尋，並具備上下文記憶。
- **Telegram 指令選單與鍵盤清理**：從 Telegram 左下角選單與底部鍵盤中清理冗餘的 `/ai` 與 `/llm`，專注於自然語言對話與核心指令 (`/ai2`, `/s`, `/p`, `/n`, `/ny`, `/h`, `/start`)，並對舊指令維持向後相容。

### 🛠️ CI/CD 自動化建置工作流
- **GitHub Actions 自動建置與雙架構推送**：新增 `.github/workflows/docker-publish.yml`，在每次 `git push` 到 master 時自動在 GitHub 雲端環境打包 **`linux/amd64` (x64) 與 `linux/arm64` (ARM64)** 雙架構 Docker 映像檔並推送至 Docker Hub (`tbdavid2019/telegram-bot-stock2:latest`)，真正打通跨平台與 Watchtower 自動拉取無縫重啟流程。

---

## [2.1.0] - 2026-08-27

### 🚀 新增功能與自動化運維 (DevOps & Automation)
- **Watchtower 無人值守自動更新整合**：
  - 新增 `docker-compose.yml` 配置 `watchtower` 服務（定時自動拉取 Docker Hub 最新映像檔並重啟）。
  - 新增 `start-watchtower.sh` 快速啟動 Watchtower 容器。
  - 在 `Dockerfile` 中加入 `LABEL com.centurylinklabs.watchtower.enable="true"` 支援標籤過濾更新。
- **yfinance 自主排程檢查與 Docker 自動重建**：
  - 新增 `check_and_update_yfinance.sh`，可藉由 cron 定期排程檢查 PyPI 上的 `yfinance` 最新版本。
  - 若有新版本自動 bump `requirements.txt`、commit & push 到 Git，並觸發 `docker build --no-cache` 與映像檔推送。
- **2MD 搜尋引擎即時檢索與全域零幻覺鐵律實裝**：
  - 全面整合 `2md.aiurl.tw`、`2md.glsoft.ai` 與 `create360.ai` 即時財經新聞與全網實體檢索。
  - 在主對話代理人中加入 `search_financial_web` 工具，避免公司上市/IPO狀態、代號或時事產生模型幻覺。

---

## [2.0.0] - 2026-08-26

### 🚀 重大更新與架構升級 (Major Enhancements)

#### 1. 🏛️ 升級 AI 對沖基金 14 位投資大師委員會與圓桌辯論 (`/ai2`)
- **全新微服務 API 對接**：整合 `http://dns.glsoft.ai:6000/api/analysis` 全新架構。
- **14 位傳奇投資大師與專家陣容**：
  - 👴 華倫·巴菲特 (`warren_buffett`)：護城河、可預測現金流、ROE > 15%、安全邊際。
  - 🧓 查理·蒙格 (`charlie_munger`)：逆向思維、定價權、商業模式持續性。
  - 📚 班傑明·葛拉漢 (`ben_graham`)：淨清算價值 (Net-Net)、保守估值倍數。
  - 👩‍💼 凱西·伍德 (`cathie_wood`)：破壞性創新、5年 S 曲線、AI 與機器人高複合成長。
  - 🦈 比爾·艾克曼 (`bill_ackman`)：積極主義價值投資、高進入壁壘、營運催化劑。
  - 🏛️ 南西·裴洛西 (`nancy_pelosi`)：國會議員交易揭露、政策法案與補貼紅利。
  - 👁️ 邁克爾·貝瑞 (`michael_burry`)：反向深價值、自由現金流收益率、資產負債表隱性負債審查。
  - 🛍️ 彼得·林區 (`peter_lynch`)：生活選股、PEG < 1.0、十倍股成長潛力。
  - 🔍 菲利普·費雪 (`phil_fisher`)：15項質化調查、研發回報率、長期複利。
  - 🦍 華爾街賭場 (`wsb`)：散戶動能、軋空行情、選擇權 Gamma 擠壓、社群熱度。
  - 📉 技術分析師 (`technical_analyst`)：均線系統、RSI、MACD、布林通道與支撐壓力。
  - 📈 基本面分析師 (`fundamentals_analyst`)：財務報表審計、營收利潤率成長趨勢。
  - 🌐 市場情緒分析師 (`sentiment_analyst`)：全球新聞情緒評分、內部人 Form 4 交易。
  - ⚖️ 估值分析師 (`valuation_analyst`)：現金流折現 (DCF)、EV/EBITDA 與同業估值比率。
- **多輪委員會圓桌會議辯論 (Round Table Debate)**：
  - 支援多輪委員會內部辯論，呈現成長與估值之間的碰撞與分歧觀點。
  - 自動生成委員會共識報告 (`consensus_view`) 與分歧意見 (`dissenting_opinions`)。
- **全方位雙語輸出支援**：全面支援英文與繁體中文（【繁體中文解析】）。
- **訊息超長防禦與雙向排版**：針對 Telegram 單則 4096 字元限制進行自動分段發送，避免 Markdown 解析異常中斷。

#### 2. 🧹 移除 Dify API 依賴與清理
- 移除已失效的 Dify API 程式碼與測試檔案 (`dify2.py`)。
- 將 `/llm <問題>` 指令全面改由內建 **LangGraph 主對話代理人 (Main Conversational Agent)** 驅動：
  - 具備短期對話記憶 (`MemorySaver`)。
  - 整合即時工具鏈（股價查詢、技術指標計算、即時財報與新聞檢索）。
  - 支援 Groq, DeepSeek, OpenAI, Gemini 等任何相容 OpenAI 介面之模型。
- 清理 `.env.example`、`config.py`、`docker-run.sh`、`README.md` 中的 `DIFY_API_KEY` 與 `DIFY_BASE_URL` 設定。

#### 3. 📦 yfinance 與金融數據解析優化
- 相容最新版 `yfinance`（含 `1.6.0` / `0.2.x`）：
  - 強化 `MultiIndex` 欄位結構自動展平 (`get_level_values(0)`)，防止最新版本下載多級表頭時引發的計算例外。
  - 優化新聞結構解析器，同時支援最新 `clickThroughUrl`、`canonicalUrl` 與傳統格式。
  - 增強數值型態強制轉換與防空值機制。

#### 4. 🌐 引入 2MD 高速搜尋與 Web Reader 引擎 (多主機自動備援)
- 整合 2MD 高速網頁搜尋 API，大幅提升美股與台股即時新聞檢索品質並徹底規避傳統財經來源之 IP 頻率限制 (429 Too Many Requests)。
- 多主機自動容錯切換：
  - **主力端點**：`https://2md.aiurl.tw/`
  - **備援端點 1**：`https://2md.glsoft.ai/`
  - **備援端點 2**：`https://create360.ai/`
- 全面升級 `/n` (美股新聞)、`/ny` (台股新聞) 及 LangGraph 工具鏈 `get_financial_news`，提供標題、超連結及摘要預覽。

#### 5. 📄 系統文件與開發規格完備
- 新增 `AGENTS.md`：詳盡記錄整體系統架構、代理人節點、14位大師 Persona 規格、2MD 規範、API 端點及生命週期管理。
- 更新 `README.md`：全面同步最新指令、部署說明、架構圖與環境變數範例。
- 修正 Git 帳號環境為 `tbdavid2019`。
