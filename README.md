# 🤖 Telegram 股票資訊與 AI 投資分析機器人 (`telegram-bot-stock2`)

這是一個基於 Python 與 `python-telegram-bot` 開發的高效能 **Telegram 股票與 AI 投資分析機器人**。提供即時台股/美股行情、多週期 K 線圖、Prophet 股價預測、基本面技術面評估，以及強大的 **16 位投資大師 AI 對沖基金委員會與圓桌會議辯論**。

---

## 📸 功能展示

![Overview](image-3.png)
![Charts](image.png)
![Forecast](image-1.png)
![Guru Analysis](image-2.png)

![](orca-paste-1792108928420-4f8f6e83-5f44-4567-9521-40a375eaeb28.png)

---

## 🌟 核心功能一覽

### 1. 💬 智能金融助理自由對話（直接傳送文字）
- **對話記憶 (Memory)**：具備對話記憶能力，支援自然語言連續追問與多輪討論。
- **即時工具動態調用**：在對話中動態查詢最新即時股價、技術指標（RSI/MACD/VWAP）、公司基本面財務比率（P/E、營收成長率、毛利率等）、即時新聞以及 **2MD 全網連網即時檢索**。
- **David888 Wiki 智能發布 (`publish_to_wiki`)**：當生成長篇深度分析報告、多股橫向對比或使用者要求分享連結時，Agent 自動調用執行器將報告發布至 [David888 Wiki](https://wiki.david888.com)（支援 `[TOC]` 目錄、美化主題、表格與註腳）並回傳專屬 `shareUrl`。
- **零幻覺保證**：嚴格實時聯網驗證公司上市/IPO 狀態、代號與即時消息，杜絕模型幻覺。
- **重置記憶**：輸入 `/start` 即可重置對話上下文；`/start` 與 `/help` 會顯示目前版本與版本更新日，方便確認部署是否完成。版本更新日只在改版時變更。

### 2. 🏛️ AI 對沖基金投資委員會 (`/ai2 股票代碼`)
- **16 位傳奇投資大師與專家 Persona**：
  - 👴 **巴菲特** (護城河/內在價值)、🧓 **蒙格** (定價權/逆向思維)、📚 **葛拉漢** (淨流動資產/深價值)、👩‍💼 **伍德** (破壞性創新)、🦈 **艾克曼** (催化劑/積極主義)、🏛️ **裴洛西** (國會交易揭露)、👁️ **貝瑞** (反向放空/隱性負債)、🛍️ **林區** (十倍股/生活選股)、🔍 **費雪** (15項質化調查)、🦍 **WSB** (散戶熱度/軋空)、📉 **技術分析師**、📈 **基本面分析師**、🌐 **情緒分析師**、⚖️ **估值分析師**、🌍 **杜肯米勒** (總經與成長拐點)、🧠 **Jev Decision Model** (JEV SystemOne 結構化評估、T+1~T+3 方向機率與 PEAD drift)。
- **圓桌辯論 (Round Table Debate)**：大師們就「成長 vs 估值」展開激烈多輪辯論，產出委員會共識 (`Consensus`) 與分歧觀點 (`Dissenting Opinions`)。
- **配置建議與 Wiki 報告**：輸出最終操作決策（買入 / 賣出 / 做空 / 持有）、建議股數與信心度評分，並**自動在背景發布完整大師論述至 David888 Wiki**，隨附一鍵網頁閱讀連結。
- **API v2 擴充**：支援逗號分隔多標的、模型選擇、1~3 輪辯論、明確 portfolio snapshot、point-in-time 資料聲明與歷史日期範圍。
- **完整端點指令**：`/roundtable` 呼叫獨立圓桌、`/backtest` 執行可續接回測網格、`/backtest_status` 查詢已保存結果、`/ai2health` 檢查服務狀態。

#### AI Hedge Fund API v2 請求選項

`/ai2` 預設送出完整 16 位分析師、`modelName=openai/gpt-oss-20b`、`modelProvider=Groq`、2 輪圓桌與 `initialCash=100000`（最低門檻 $100.0）。可用 `key=value` 擴充：

- **自訂期初資金 (`initialCash`)**：支援 `cash=`, `initial_cash=`, `capital=`, `initialCapital=` 等別名，數值必須 $\ge 100.0$，會直接連動風控模組計算建議配置股數與部位上限。
- **範例指令**：

```text
/ai2 TSLA,NVDA cash=50000 model=clef-flash provider=TypeSafe rounds=3 analysts=cathie_wood,michael_burry,decision_model point_in_time=true start=2026-01-01 end=2026-10-01
```

`portfolio` 使用 API v2 的 JSON 物件格式，包含 `as_of`、`cash`、`currency`、`positions`；`positions` 的 `quantity` 支援正數多頭與負數空頭。獨立圓桌需要將分析師訊號 JSON 作為第二個參數：

```text
/roundtable NVDA {"cathie_wood":{"NVDA":{"signal":"bullish","confidence":90,"reasoning":"AI infrastructure growth"}}}
```

回測網格要求 `runId`、標的、起始日與結束日。可用 `policy=none`、`fee=0.001`、`slippage=0.0005`、`margin=0.5`、`analysts=technical_analyst` 調整執行設定；同一 `runId` 可續接原始快照。

### 3. 📈 即時股價與 K 線圖 (`/s 股票代碼`)
- 查詢即時最新成交價、開高低收、成交量，並由背景線程自動繪製產生 **日K、週K、月K 線圖**。
- 支援美股（例如 `TSLA`、`NVDA`、`AAPL`）與台股（例如 `2330.TW`、`2002.TW`、`0050.TW`）。

### 4. 🔮 Prophet 股價時間序列預測 (`/p 股票代碼`)
- 採用 Facebook Prophet 模型預測未來 5 個交易日之價格趨勢走勢圖與信賴區間數據。

### 5. 📰 即時美股、台股、Investing.com 與重大盤中快訊 (`/n` / `/ny` / `/hot`)
- `/n 股票代碼`：查詢美股或台股即時財經新聞（支援代碼如 `2330`、`TSLA` 或中文名稱如 `台積電`、`特斯拉`）。
- `/ny 股票代碼`：查詢台股即時新聞（相容別名）。
- `/hot [cls|wallstreetcn|xueqiu|investing_hk|commodities|bonds]`：即時抓取 **財聯社 (CLS 盤中快訊)**、**華爾街見聞 (全球宏觀)**、**雪球 (熱門討論榜)** 或 **Investing.com 官方 RSS**（繁中焦點快訊、原油/黃金大宗商品、美債殖利率）。

### 6. ⛓️ 金融邏輯傳導鏈分析 (`/chain 事件或主題`)
- 整合 **DeepEar Lite** 即時市場信號與傳導鏈推導引擎。
- 面對宏觀政策（如降息）、地緣政治、產業異動，自動拆解三級因果：
  1. 一級直接衝擊 (利率/匯率/原物料)
  2. 二級產業鏈成本轉嫁與庫存週期
  3. 三級受惠與受害台美股標的 (包含具體代號如 `2330.TW`, `NVDA`)
  4. 邏輯證偽條件與 **Mermaid 因果流程圖** 視覺化輸出。
- **深度整合 Polymarket 前瞻機率**：自動引入鏈上真實押注機率對傳導情境進行加權，提升推論精準度。

### 7. 🔮 Polymarket 預測市場前瞻情報與總經定價 (`/pm [關鍵字]`)
- **全球最大預測市場真金白銀定價**：以鏈上資本真實押注機率，克服傳統民調或社交情緒的口水雜訊。
- **總經黑天鵝、利率政策與科技催化劑**：即時掌握聯準會降息幅度分布、美國經濟衰退機率、關稅政策、大選預期與重大商業科技進展（如 OpenAI 產品發表、IPO 等）。
- **2MD 專屬代理集群穿透**：全面經由 `2md.aiurl.tw` / `create360.ai` 轉發，100% 避開台灣 ISP DNS 劫持（Sinkhole 182.173.0.181），毫秒級極速回應。
- **視覺化進度條與成交量**：輸出百分比進度條（如 `[████░░░░] 45.5%`）、24 小時成交額、流動性深度與原始合約連結。
- **動態延伸按鈕**：查詢後附帶快捷推薦按鈕（聯準會利率路徑、2026 經濟衰退、AI 科技催化劑、利率傳導鏈）。

### 8. 📐 量化研究與 Fama-French 多因子模型 (`/ff` / `/sepa` / `/val` / `/earn` / `/corr`)
- `/ff 股票代碼`：**Fama-French 多因子模型風險歸因**，計算市場 Beta ($\beta_{mkt}$)、市值 Size ($\beta_{SMB}$)、估值 Value ($\beta_{HML}$)、動能 Momentum ($\beta_{UMD}$) 及年化選股超額報酬 Alpha ($\alpha$) 與 Adj. $R^2$。
- `/sepa 股票代碼`：以 50/150/200 日均線、52 週高低點與 SPY 相對強度檢查 Minervini 8 項 SEPA Trend Template，並提供 pivot、風險停損與 VCP 收縮診斷。
- `/val 股票代碼`：以最新 `^TNX` 10 年期美債殖利率建立 WACC，投射五年 FCFF，輸出 Bull/Base/Bear 公允價與 WACC/終值成長敏感度矩陣。負現金流公司會明確降級為 P/S 或 EV/Revenue 參考。
- `/earn 股票代碼`：整理下一次財報日期、EPS/營收共識、分析師目標價與最近四季 beat/miss 驚喜紀錄。
- `/corr 股票1,股票2,...`：以最近 90 個交易日計算 2 至 5 檔股票的日報酬相關矩陣及相對 SPY Beta。

### 9. 🏢 台股三大法人籌碼分析 (`/chip 股票代碼`)
- **官方 API 直連**：串接台灣證券交易所 (**TWSE T86** 買賣超明細報表、**MI_QFIIS** 外資持股統計) 與證券櫃檯買賣中心 (**TPEX 3itrade** 上櫃三大法人)。
- **精確到張數**：外資（含陸資）、投信、自營商（自行買賣與避險）精確買賣超張數與三大法人合計。
- **連買連賣指標**：自動計算外資與投信連續買超或賣超天數（連買天數、連賣天數），快速識別法人認養股。
- **累計買賣超與外資持股**：近 5 日、10 日、20 日累計買賣超張數，以及外資總持股比例 (%) 變化。
- **關鍵券商分點同步連動**：深度整合 `stockdata.david888.com`，在籌碼報告末端自動附帶 Top 3 買超主力分點與 Top 3 賣超分點進出張數。
- **多執行緒與本地磁碟快取**：內建 `data/cache/institutional/` 磁碟快取與 `ThreadPoolExecutor` 平行擷取，毫秒級極速回傳。

### 10. ⚡ 888 Stock Quant 智能量化平台深層整合 (`/pick` / `/macro` / `/tfm` / `/xt` / `/broker` / `/cal` / `/chain` / `/tribull` / `/discovery` / `/xray` / `/optimize` / `/history` / `/canary` / `/podcast` / `/watchlist` 與自然語言工具)
- ⛓️ **AI 產業價值鏈拓撲圖譜 (`/chain [主題]` 或 `/industry [主題]`)**：以原生 `<pre><code>` 卡片展示 AI 核心主題（CPO光互連、CoWoS先進封裝、散熱液冷、AI晶片算力、伺服器ODM、機器人具身智能、HBM高頻寬記憶體與全產業鏈總覽）之上游、中游、下游核心標的（帶現價、漲跌%、雙模型共振標籤）與關鍵依賴關係 (`大客戶依賴`, `產業鏈`, `資本開支` 等)，附帶 8 鍵行內切換按鈕。
- 🏆 **三模型同步看漲共識焦點榜 (`/tribull` 或 `/tribullish`)**：展示 Google TimesFM ∩ Mistral Timestral-209M ∩ Salesforce MOIRAI-2 三大 AI 時序基礎大模型同步看多標的、目標價、各模型預期漲幅與籌碼估值。
- 🛰️ **產業前沿學術突破與標的映射雷達 (`/discovery` 或 `/frontier`)**：解析 arXiv 前沿學術突破與技術瓶頸，精準映射至受惠台美股核心標的（含情感評分、催化劑摘要、美股錨點連動與最新論文清單）。
- 🩻 **多市場投資組合風險 X 光片 (`/xray [代碼1,代碼2,...]` 或 `/risk`)**：計算多市場投資組合年化波動率、有效資產數 (Effective N)、各標的權重與歐拉波動貢獻 (Euler PCV%)、異常跳空事件 (Corporate Action / Jump) 警示與跨市場交易日曆/未避險匯率提示。
- ⚖️ **ADMM 投資組合權重最佳化 (`/optimize [代碼1,代碼2,...]` 或 `/opt`)**：串接 StockData 純 NumPy ADMM 非對稱換手率凸優化引擎，計算各標的建議目標權重、現金保留水位與單邊預估換手率。
- 📈 **個股歷史量化預測軌跡 (`/history [代碼]` 或 `/thist`)**：追蹤特定標的在歷史各交易日之時序大模型預測目標價、實際價格與三大法人籌碼連買連賣軌跡。
- 🐤 **上游資料源金絲雀健康度探針 (`/canary`)**：即時監控 TWSE, TPEx, yfinance, Investing, Polymarket, BigGo, AnswerBook, arXiv 等 8 大資料源延遲 (ms) 與在線健康狀態。
- 🎙️ **頂級財經與科技 Podcast 話題熱榜 (`/podcast` 或 `/pod`)**：統計熱門科技實體（OpenAI、Anthropic、Claude、輝達等）討論次數排行與最新單集 AI 繁中核心論點摘要與提及標的。
- ⭐ **DuckDB 雲端自選股監控清單 (`/watchlist` 或 `/wl`)**：呈現使用者 DuckDB 自選股跨模型每日預測追蹤與潛力評估（支援自然語言管理與自選股風險 X 光片）。
- 👑 **四維共振飆股雷達 (`/pick` 或 `/resonance`)**：四維指標共振（趨勢動能/籌碼法人/型態/波動）∩ 雙模型交集篩選（雙重機器學習模型）∩ 高風報比過濾，精選當前市場最強勢主升段標的與進出場點位。
- 🛡️ **宏觀市場體制與部位建議 (`/macro` 或 `/regime`)**：即時市場週期狀態判定（Bullish Trend / High Volatility / Risk-Off），動態提供股票部位曝險指引（0%~100%），有效抵禦系統性下行風險。
- 🧠 **Google TimesFM 3.0 時間序列大模型預測 (`/tfm 股票代碼`)**：採用 Google 最新 TimesFM 3.0 時間序列基礎大模型，計算未來目標價、預期漲幅、ATR 動態波動度、建議進場價、停損價與風報比 (R/R Ratio)。
- 🔮 **Mistral Timestral-209M 時序大模型**：自回歸推論未來 5 日目標價，提供 P10、P50（中位數預期漲幅）與 P90 蒙地卡羅情境風控區間。
- 🔮 **Salesforce MOIRAI-2 基礎時序大模型**：提供跨市場 5 日走勢預測與多空潛力標的排行。
- 🎯 **多因子複合量化篩選 (Multi-Factor Screener)**：依據多空方向、指定模型組、PE 範圍、預期漲幅門檻、風報比、MA60 均線型態與法人連買條件自訂動態篩選。
- 📶 **多維訊號共識卡 (Signal Alignment)**：一鍵統整時序大模型、台股法人籌碼（外資投信連買）、情報立場與產業前沿發現，評估各因子方向一致度。
- 🎙️ **跨市場法說會即時追蹤 (Earnings Calls)**：涵蓋台、美、日、韓跨國重量級法人說明會時程、倒數天數、簡報 PDF 與會議重溫影音直連，並支援查詢特定個股之歷史法說會與管理層財務展望。
- 🌐 **台灣集團企業關聯與董監統編圖譜 (Company Network)**：串接經濟部商工登記資料，即時查詢公司統一編號、實收資本額、董監代表人與母子集團轉投資股權關聯網絡；具備互動式集團股權拓撲圖連結 (`web_url`) 與端到端防偽清洗機制（嚴格阻絕測試佔位符與殘缺連結）。
- ⚡ **Clef-Flash System One 決策大腦評分 (Verdict & Action Probabilities)**：提供強烈買進、買進、觀望、迴避四象限動作機率、信心評分與進場優勢判定。
- ⏱️ **台美日即時交易時段狀態監控 (5-State Live Sessions)**：追蹤台股、日股（含東證午休盤）與美股之盤前、盤中、盤後與休市狀態及切換倒數秒數。
- 🗡️ **玄鐵重劍突破拉回戰法 (`/xt` 或 `/xuantie`)**：基於經典均線策略（MA60 季線 / MA120 半年線），捕捉強勢突破後健康回測關鍵支撐之右側進場轉折標的。
- 🏢 **台股關鍵券商分點追蹤 (`/broker 股票代碼`)**：即時解析主力分點籌碼進出，列出買超 Top 3 與賣超 Top 3 分點券商名稱及買賣超張數，掌握在地主力與大戶進出動向。
- 📅 **結構化全球財經與跨市場法說會日曆 (`/cal [類別]`)**：跨市場重磅法說會與財報日曆 (`earn`/`earnings`/`call`/`tw`/`us`)、全球宏觀央行/CPI/非農 (`econ`/`macro`)、CME 聯準會利率會議點陣圖 (`fed`) 與大宗商品原物料行情 (`comm`/`commodities`)。

### 11. 🧭 Smart Money 與散戶市場情報（自然語言調用）
- 13F：透過 2MD 三節點備援讀取 Dataroma/WhaleWisdom 公開資料，整理超級投資人買入、賣出或持有摘錄。
- Form 4：透過 2MD 讀取 OpenInsider、Finviz/SEC 公開頁面，區分公開市場買賣與 option/grant。
- Short squeeze：整合 yfinance short float、days to cover 與 2MD 借券費率摘錄。
- Retail sentiment：以 2MD SERP 掃描 Reddit WallStreetBets 與 StockTwits 提及、方向與催化劑摘錄。

以上情報工具可直接用自然語言提問，例如「整理 TSLA 最近的 13F 與內部人交易」或「分析 GME 的 short squeeze 風險」。搜尋結果不足時會保留資料限制，不以猜測補值。

### 12. 📂 智慧文件與對帳單解析（Google Magika 驅動）
- **直接上傳檔案與對話結合**：在聊天室直接發送文件並可附帶說明文字（例如「*幫我分析這份季報的營收與毛利趨勢*」或「*這是我的美股對帳單，請檢視集中度風險*」）。
- **Google Magika 100% 本地深度學習辨識**：
  - 映像檔內建 1MB ONNX 模型，運行時於本機 CPU 推論（延遲僅 ~5ms，零外部連網與 API 依賴）。
  - **深層安全攔截**：主動阻絕可執行檔（ELF、PEbin）、腳本（Shell、Batch）與惡意偽裝副檔名。
- **多格式智慧解析與數據提取**：
  - **PDF 財務/研究報告 (`pypdf`)**：自動萃取前 20 頁數位文字層（上限 15,000 字元）。
  - **CSV / TSV 投資數據與對帳單 (`pandas`)**：支援 UTF-8、Big5、CP950 多編碼，解析總筆數、欄位清單、前 15 筆表格預覽與數值統計 (`describe`)。
  - **Excel 財務試算表 (`openpyxl` / `xlrd>=2.0.2,<3.0.0`)**：支援 `.xlsx` 與舊式 `.xls`，自動遍歷活頁簿工作表並擷取預覽表格；損毀或不支援格式會安全回傳解析錯誤。
  - **TXT / Markdown / JSON 筆記**：文字清洗與上下文注入。
- **AI 專家交叉驗證**：自動將結構化文字注入 LangGraph 主 Agent，AI 專家可主動調用即時報價、DCF 與估值工具進行對照分析。

### 13. 🏛️ ToBid 台灣政府標案情報與採購法合規風控 (公標案營收先行指標 & 宿敵對抗雷達)
- **公標案綜合得標戰報 (`get_company_government_tenders`)**：
  - 專為台灣國防軍工 (漢翔 2634、龍德 6753、雷虎 8033、亞航 2630)、資訊軟體資安 (精誠 6214、零壹 3029、凌群 2453、邁達特 6112)、營造水資源工程 (中鼎 9933、工信 5521、欣陸 3703/大陸工程、山林水 8473、國統 8936) 與重電綠能 (華城 1519、士電 1503、泓德 6873、雲豹 6869) 等公標案營收佔比極高的標的打造。
  - 即時查詢歷史投標次數、累計得標次數、勝率 (%)、單一投標獨得率、歷史已知決標總額、承接標案類別（勞務類/財物類/工程類）、得標時底價落點與議價空間分析（決標占底價、底價占預算、決標占預算）、前八大發包政府機關、主要同場競爭對手勝率與近期落標提醒。
- **公標案宿敵對抗雷達 (`get_company_procurement_rivals`)**：
  - 深度查詢特定上市櫃公司的同場競爭對手排行榜、交手次數、各自勝場次數與**相對勝率 (%)**。
  - 自動標記對抗評級：🔴 遭遇強敵 (勝率 < 35%)、🟡 勢均力敵 (35%~65%)、🟢 絕對優勢 (勝率 > 65%)。
  - 揭露近期落標（未得標）案件與競爭者搶標明細，精準比對得標對手報價 vs 本公司報價與法定落標原因。
- **兩造同場對決比對 (`compare_procurement_vendors`)**：
  - 支援兩家廠商在政府公標案歷史上的同場對決分析（交手總次數、雙方各得標勝場、相對勝率對比與戰力領先評價，例如「比對漢翔與亞航的標案勝負」）。
- **政府發包機關情報報告 (`get_procurement_unit_report`)**：
  - 查詢中央與地方機關（如空軍司令部、台灣電力公司、鐵道局等）的採購體質：歷史發包規模、流標率、單一投標率、供應商集中度、主要承包商排行榜與發案旺季月份。
- **得標廠商標案明細調用 (`get_company_winning_tenders`)**：
  - 支援針對特定上市櫃公司或廠商代碼/名稱，直接拉取實際得標的最新標案清單。
  - 列出標案名稱、發包機關、標案案號、決標金額、預算金額、決標日期以及直達 ToBid 標案詳情的案件連結 (`https://tobid.tw/?case={unit_id}|{job_number}`)。
- **全市場廣域標案檢索與採購預告 (`search_government_procurement_tenders`)**：
  - 支援跨機關、跨領域廣域關鍵字探勘（例如「國防部近期招標有哪些？」、「查詢無人機相關標案」、「台灣電力公司有哪些發包採購案？」）。
  - 支援未來 1~3 個月**採購預告 (`procurement_forecast`)**，搶先預知公部門即將正式招標的預算規模與規劃時程。
- **採購法第 101 條停權黑名單查核 (`check_vendor_procurement_compliance`)**：
  - 上市櫃公司重大黑天鵝排查：精確核對該廠商是否遭政府刊登為「目前拒絕往來（停權生效中）」，或曾有採購法 101 條爭議案件。
- **對話直接觸發**：在 Telegram 對話中直接發送自然語言訊息，Main Agent 會自動調用 ToBid 引擎進行檢索與精準分析。

#### 💡 ToBid 公標案常見對話提問範例 (可直接複製傳送給機器人)

| 查詢維度 | 自然語言提問範例 (直接傳送) | 調用工具與核心返回內容 |
| :--- | :--- | :--- |
| **⚔️ 競標對手排行榜** | `漢翔在標案上主要競爭對手是？`<br>`誰常跟漢翔搶標？` | 調用 `get_company_procurement_rivals`，輸出完整對手排行、交手次數、本公司/對手勝場、**相對勝率 (%)**、強弱評價 (🔴/🟡/🟢) 與近期落標搶標明細（得標對手報價 vs 本公司報價）。 |
| **🥊 兩造廠商頭對頭對決** | `漢翔跟亞航在標案上誰比較強？`<br>`比對漢翔與亞航的公標案勝負` | 調用 `compare_procurement_vendors`，輸出雙方同場交手總次數、各自得標勝場、相對勝率對比與戰力領先評價。 |
| **🏛️ 個股綜合得標戰報** | `漢翔的公標案得標戰報如何？`<br>`華城電機拿到多少政府標案？` | 調用 `get_company_government_tenders`，輸出歷史得標總額、勝率、獨得率、承接類別（勞務/財物/工程）、**得標底價落點與議價空間**（最低標/最有利標決標占底價）、前 8 大客戶機關與 Top 5 對手。 |
| **📜 得標案件明細清單** | `漢翔最近拿到什麼政府標案？`<br>`列出漢翔的得標標案明細` | 調用 `get_company_winning_tenders`，輸出最新實際已決標案件清單（案號、機關、決標金額、日期與直達 ToBid 案件連結）。 |
| **🏢 政府機關採購情報** | `空軍司令部主要發包給誰？`<br>`台灣電力公司的主要承包商有哪些？` | 調用 `get_procurement_unit_report`，輸出機關發包規模、流標率、平均投標家數、供應商集中度、主要承包商排行榜與發案旺季月份。 |
| **📢 全市場標案廣域檢索** | `國防部近期公開招標標案有哪些？`<br>`有沒有無人機相關的政府標案？` | 調用 `search_government_procurement_tenders`，跨機關廣域檢索正在公告招標中案件或已決標清單。 |
| **🔮 未來採購預告提前知** | `查詢國防部近期的採購預告`<br>`近期有沒有變壓器的採購預告？` | 調用 `search_government_procurement_tenders`，提前 1~3 個月預知公部門即將正式招標之預算規劃與時程。 |
| **🛡️ 採購法 101 條黑天鵝** | `漢翔有沒有被政府停權？`<br>`中鼎有沒有名列採購法黑名單？` | 調用 `check_vendor_procurement_compliance`，查核工程會採購法第 101 條拒絕往來廠商（停權生效中）狀態與爭議案件。 |

### 14. 🛠️ 其他量化工具連結 (`/h`)
- 提供台股 LSTM 預測、潛力股預測模型與 HuggingFace 空間快速入口。

---

## ⌨️ 指令速查表 (Command Reference)

| 指令 | 說明 | 範例 |
| :--- | :--- | :--- |
| **直接傳送文字** | 💬 智能金融助理自由問答 (整合量化模型、2MD 全網情報、傳導鏈、Polymarket 預測、快訊、三大法人籌碼、Fama-French、**ToBid 政府公標案與宿敵雷達** 與 Wiki 發布) | `分析 2330.TW 基本面`、`漢翔在標案上主要競爭對手是？`、`漢翔跟亞航誰勝場多？` 或 `國防部近期招標有哪些？` |
| **直接傳送文件/檔案** | 📂 智慧文件與對帳單解析 (Google Magika 本地識別、PDF 財報、CSV/Excel 數據、安全檢測) | 發送 `tsmc_q3.pdf` 附文字「*分析毛利率展望*」或發送 `portfolio.csv` |
| `/start` | 🔄 啟動機器人並重置對話記憶 (顯示版本與更新日) | `/start` |
| `/new` / `/clear` | 🧹 手動清空對話記憶開啟全新對話 (3 天無互動自動重置) | `/new` 或 `/clear` |
| `/pm` | 🔮 Polymarket 預測市場前瞻機率與總經政策定價 | `/pm fed`、`/pm recession` 或 `/pm ai` |
| `/pick` | 👑 四維共振精選飆股雷達 (雙模型交集與高風報比) | `/pick` 或 `/resonance` |
| `/macro` | 🛡️ 宏觀市場體制與建議投資部位曝險 (0%~100%) | `/macro` 或 `/regime` |
| `/tfm` | 🧠 Google TimesFM 3.0 時間序列深度預測與風報比；指定代碼時讀取該標的最新 TimesFM 預測 | `/tfm 2330.TW`、`/tfm NVDA` 或 `/tfm top` |
| `/xt` | 🗡️ 玄鐵重劍戰法突破回測均線選股 | `/xt` 或 `/xuantie` |
| `/broker` | 🏢 台股關鍵券商分點進出明細 (Top 3 買賣超主力) | `/broker 2330.TW` 或 `/broker 3293.TWO` |
| `/cal` | 📅 結構化全球財經與跨市場法說會日曆 (法說會/財報/宏觀/聯準會/商品) | `/cal`、`/cal earn`、`/cal macro`、`/cal fed` 或 `/cal commodities` |
| `/chain` / `/industry` | ⛓️ AI 產業價值鏈拓撲圖譜 (CPO/CoWoS/散熱/算力/ODM) 或金融傳導鏈 | `/chain cpo`、`/chain cooling` 或 `/chain 聯準會降息` |
| `/tribull` / `/tribullish` | 🏆 三大時序大模型 (TimesFM ∩ Timestral ∩ MOIRAI) 同步看漲共識榜 | `/tribull` 或 `/tribullish` |
| `/discovery` / `/frontier` | 🛰️ 產業前沿學術突破與標的映射雷達 (arXiv 最新技術瓶頸突破) | `/discovery` 或 `/frontier` |
| `/xray` / `/risk` | 🩻 多市場投資組合風險 X 光片與歐拉風險貢獻 (Euler PCV%) | `/xray 2330.TW,NVDA,2317.TW` 或 `/risk` |
| `/optimize` / `/opt` | ⚖️ ADMM 非對稱換手率投資組合權重最佳化配置 | `/optimize 2330.TW,NVDA,2317.TW` 或 `/opt` |
| `/history` / `/thist` | 📈 個股歷史量化預測目標價與三大法人買賣超軌跡 | `/history 2330.TW` 或 `/thist NVDA` |
| `/canary` | 🐤 8 大上游核心資料源金絲雀健康度與連線延遲監控 | `/canary` |
| `/podcast` / `/pod` | 🎙️ 頂級財經與科技 Podcast 話題熱榜與最新單集 AI 摘要 | `/podcast` 或 `/pod` |
| `/watchlist` / `/wl` | ⭐ DuckDB 雲端自選股跨模型同步追蹤清單 | `/watchlist` 或 `/wl` |
| `/hot` | 🔥 即時快訊：財聯社/華爾街見聞/雪球/Investing.com (繁中焦點、大宗商品、美債利率) | `/hot`、`/hot investing_hk` 或 `/hot commodities` |
| `/chip` | 🏢 台股三大法人買賣超、連買連賣與關鍵券商分點 | `/chip 2330.TW` 或 `/chip 3293.TWO` |
| `/ff` | 📊 Fama-French 多因子風險歸因與 Alpha | `/ff NVDA` 或 `/ff TSLA` |
| `/ai2` | 🏛️ 16 位投資大師 AI 委員會與圓桌辯論 (自動生成 Wiki 報告) | `/ai2 NVDA,TSLA` 或 `/ai2 2330.TW` |
| `/roundtable` | 🗣️ 使用預先分析訊號執行獨立圓桌辯論 | `/roundtable NVDA {"cathie_wood":{"NVDA":{"signal":"bullish"}}}` |
| `/backtest` | 🧪 執行或續接 point-in-time 回測網格 | `/backtest trial-1 AAPL,2330.TW 2026-01-05 2026-01-30` |
| `/backtest_status` | 📋 查詢已保存的回測結果 | `/backtest_status trial-1` |
| `/ai2health` | 💓 查詢 AI Hedge Fund API v2 健康狀態 | `/ai2health` |
| `/s` | 📈 查詢即時股價與日/週/月 K 線圖 (支援純代碼自動映射與 TWSE/TPEx 即時備援) | `/s 2330.TW` 或 `/s 1476` 或 `/s TSLA` |
| `/p` | 🔮 Facebook Prophet 模型預測未來 5 天股價區間 (Markdown 表格 + 信賴帶圖表) | `/p META`、`/p 1476` 或 `/p 2330` |
| `/sepa` | 📐 Minervini SEPA 8 項趨勢模板與 VCP 分析 | `/sepa TSLA` 或 `/sepa 1476` |
| `/val` | 💰 五年 DCF 內在價值、WACC 與敏感度矩陣 | `/val AAPL` 或 `/val 1476` |
| `/earn` | 🗓️ 財報日期、共識預估與最近四季驚喜 | `/earn NVDA` 或 `/earn 1476` |
| `/corr` | 🔗 2-5 檔股票相關矩陣與 SPY Beta | `/corr TSLA,NVDA,AAPL` |
| `/n` | 📰 智慧檢索台美股即時財經新聞 (支援代碼與中文公司名) | `/n 2330`、`/n 儒鴻`、`/n 台積電` 或 `/n TSLA` |
| `/ny` | 📰 智慧檢索台股即時財經新聞 (相容別名) | `/ny 2330.TW` 或 `/ny 1476` |
| `/h` | 🛠️ 顯示其他機器學習模型與量化工具連結 | `/h` |

---

## 🧪 測試指南與 Telegram 提問範例 (Testing Guide & Query Examples)

您可以直接在 Telegram 與機器人的對話視窗中，使用以下兩種方式進行測試與驗證：

### 建議第一步：重置記憶並刷新選單
在聊天室直接發送：
```text
/start
```
> **說明**：重置上下文對話記憶，並向 Telegram 註冊最新的底部快捷選單與 BotFather 指令清單。

---

### 方式 A：使用「斜線指令」直接測試（精準、快速）

直接複製以下指令傳送給機器人，逐一驗證各項量化模型與功能：

| 測試功能 | 直接在 Telegram 輸入 | 預期返回內容 |
| :--- | :--- | :--- |
| 👑 **四維共振飆股雷達** | `/pick` 或 `/resonance` | 通過四維指標共振 ∩ 雙 ML 模型的強勢飆股、ATR 波動度、建議進場價、保護性停損價與風報比 (R/R)。 |
| 🛡️ **宏觀市場體制與部位建議** | `/macro` 或 `/regime` | 目前市場體制狀態（Bullish / High Volatility / Risk-Off）、建議投資部位曝險比例（0%~100%）與避險指引。 |
| 🧠 **Google TimesFM 3.0 預測** | `/tfm 2330.TW` 或 `/tfm NVDA` | 該標的最新 TimesFM 3.0 預測目標價、預期漲幅與風報比；歷史時間支援 ISO／Unix 秒／Unix 毫秒／`YYYY/MM/DD` 與缺值安全排序；`/tfm top` 顯示排行榜。 |
| 🗡️ **玄鐵重劍突破拉回戰法** | `/xt` 或 `/xuantie` | 強勢突破後回測 MA60（季線）或 MA120（半年線）關鍵支撐的強勢選股清單。 |
| 🏢 **台股關鍵券商分點追蹤** | `/broker 2330.TW` | 該檔股票當日 **Top 3 買超主力分點** 與 **Top 3 賣超分點** 的淨進出張數。 |
| 🏢 **三大法人 + 券商分點聯動** | `/chip 2330.TW` | 外資/投信/自營商連買連賣數據，並**自動在報告末端附帶 Top 3 關鍵券商分點**。 |
| 📅 **法說會暨財報日曆** | `/cal` | 跨市場台股、美股重磅企業法人說明會、財報日程、倒數天數與 EPS 預估。 |
| 📅 **全球宏觀經濟數據** | `/cal macro` | 全球央行決議、美國 CPI 通膨數據、非農就業 (NFP) 日程與前值預期。 |
| 📅 **聯準會點陣圖與利率** | `/cal fed` | CME FOMC 利率決議日程與降息預期。 |
| 📅 **大宗商品期貨結算** | `/cal commodities` | 原油、黃金等重大期貨結算與交割日曆。 |
| 🔮 **Polymarket 預測市場** | `/pm fed` 或 `/pm recession` | 鏈上真實資本押注的降息機率分布或美國經濟衰退定價進度條。 |
| ⛓️ **AI 產業價值鏈拓撲圖譜** | `/chain cpo` 或 `/chain cooling` | CPO、先進封裝或散熱等核心主題之上中下游核心標的現價、漲跌%、雙模型共振與關鍵依賴關係 (`大客戶依賴`, `產業鏈`, `資本開支`)。 |
| 🏆 **三模型同步看漲共識榜** | `/tribull` 或 `/tribullish` | TimesFM ∩ Timestral ∩ MOIRAI-2 三大 AI 時序模型同步看多焦點股、目標價與籌碼估值。 |
| 🛰️ **前沿技術論文瓶頸突破** | `/discovery` 或 `/frontier` | arXiv 最新學術論文突破映射至受惠台美股核心池、情感分與美股錨點。 |
| 🩻 **多市場組合風險 X 光片** | `/xray 2330.TW,NVDA,2317.TW` | 投資組合年化波動率、有效資產數、各標的權重與歐拉波動貢獻 (Euler PCV%)、異常跳空事件警示。 |
| 📈 **個股歷史預測與籌碼軌跡** | `/history 2330.TW` | 追蹤特定標的在歷史各交易日之時序大模型預測目標價、實際價格與三大法人籌碼連買連賣軌跡。 |
| 🐤 **上游資料源金絲雀健康度** | `/canary` | TWSE、TPEx、yfinance、Investing、Polymarket、BigGo、arXiv 等 8 大資料源延遲與在線健康狀態。 |
| 🎙️ **科技財經 Podcast 話題熱榜** | `/podcast` 或 `/pod` | OpenAI、Anthropic、輝達等實體討論熱度與最新單集 AI 繁中核心論點摘要。 |
| ⭐ **DuckDB 雲端自選股清單** | `/watchlist` 或 `/wl` | 呈現使用者 DuckDB 自選股跨模型每日預測追蹤與潛力評估。 |

---

### 方式 B：用「自然語言」直接提問（測試 AI 助理動態工具調用）

無需輸入斜線指令，像與專業量化分析師對話一樣，直接傳送繁體中文日常句子：

- **詢問選股與進場時機**：
  > 🗣️ *「今天系統有沒有推薦哪些共振飆股可以留意？」*  
  > 🗣️ *「幫我看看最近有哪些股票符合季線或半年線拉回支撐的買點？」*
- **詢問大盤風險與部位配置**：
  > 🗣️ *「現在整體大盤宏觀體制安全嗎？建議我放幾成資金在股市？」*  
  > 🗣️ *「現在市場波動度高嗎？應該保守防守還是積極進攻？」*
- **詢問個股深度預測與風報比**：
  > 🗣️ *「用 TimesFM 幫我評估台積電 (2330.TW)，目標價跟停損價要設哪裡？」*  
  > 🗣️ *「輝達 NVDA 的風報比怎麼樣？預期漲幅大概多少？」*
- **詢問主力籌碼與神秘分點**：
  > 🗣️ *「台積電今天除了外資投信，有哪些特定的券商分點在重押買進？」*  
  > 🗣️ *「幫我查 3293 鈊象的三大法人跟主力券商分點進出狀況。」*
- **詢問重大財經事件與預測市場**：
  > 🗣️ *「這幾天美股有哪些重要公司要公布財報？」*  
  > 🗣️ *「幫我查 Polymarket 上現在預測聯準會降息的機率是多少？」*
- **詢問時序大模型、共識與量化篩選**：
  > 🗣️ *「用 Timestral 預測台積電 (2330.TW) 的 5 日目標價與 P10/P90 風險區間。」*  
  > 🗣️ *「幫我篩選 TimesFM 與 Timestral 雙模型看漲、本益比小於 25 且法人連買的股票。」*  
  > 🗣️ *「台積電 2330 目前各模型、法人籌碼與情報訊號的一致度如何？」*  
  > 🗣️ *「Clef 決策模型對台積電的勝率評分與動作建議是什麼？」*
- **詢問法說會、企業統編圖譜與開盤狀態**：
  > 🗣️ *「近期有哪些重要台股或美股法說會要開？有沒有簡報可以下載？」*  
  > 🗣️ *「查詢台積電的統一編號、資本額與董監事是誰？」*  
  > 🗣️ *「現在台股、美股或日股開盤了嗎？距離開收盤還有多久？」*

---

## 🏗️ 系統架構

詳細架構設計與 16 位 Persona 規範請參閱 [AGENTS.md](AGENTS.md)。

- **核心框架**：Python 3.12+ / 3.13, `python-telegram-bot` (啟用 `concurrent_updates=True` 全面非阻塞並發、`InlineKeyboardMarkup` 動態主動續問按鈕)
- **Telegram 訊息排版與三軌渲染防禦 (`tools/telegram_formatter.py`)**：導入「清洗 Markdown ➔ HTML 自動轉換 ➔ 純文字語法標籤過濾」三階梯容錯架構，自動消除清單星號未閉合 (`* **`)、下劃線轉義 (`\_`) 與空白異常，徹底杜絕 Telegram 實體解析崩潰與整篇降級為生硬純文字問題。
- **文件識別與解析**：`Google Magika` (原生 1MB ONNX 本地 CPU 推論、Docker 內建模型、安全防護), `pypdf`, `openpyxl`, `xlrd`
- **Agent 與工具鏈**：`LangGraph` (具備 `synthesizer_node` 兩階段收斂架構、3 天 72h Session TTL 記憶管理), `LangChain`
- **市場數據與自動追版**：`yfinance` (自動 GitHub Actions 每日追版 CI/CD), TWSE `STOCK_DAY` / TPEx `tradingStock` 即時行情備援（搭配 `voidful/tw_stocker` 歷史封存備援）, `matplotlib`, `prophet`, `pandas`, `ta`
- **時區與午夜邊界防禦 (Midnight Boundary Defense)**：全面導入 IANA 標準時區（`Asia/Taipei` 與 `America/New_York`）與 `tzdata`，修復 `yf.download` 跨日 exclusive 截斷、台股 15:30 盤前籌碼時間閘門與美股盤後財報 UTC 錯位，確保跨日臨界點零數據遺失與零無效請求。
- **台股官方籌碼**：台灣證交所 (**TWSE T86 / MI_QFIIS**)、櫃買中心 (**TPEX 3itrade**)、`data/cache/institutional/` 磁碟快取
- **量化與因子模型**：`voidful/us_fddk` (Fama-French 多因子模型、v25 Live Paper 資產配置基準)
- **888 Stock Quant 核心運算引擎與 Stale 容災降級**：`https://stockdata.david888.com` (Google TimesFM 3.0 基礎模型推論、四維共振飆股篩選、宏觀體制部位指引、玄鐵重劍均線回測、ADMM 權重最佳化、三大法人時序與分點明細、結構化財經日曆)，全面配置 `SingleFlight` 併發收斂與 `get_stale()` 容災平滑降級，上游中斷時自動回傳最後已知有效數據。
- **全架構離線生存與多級快取體系 (Data Resilience & Offline Fallbacks)**：
  1. **全球七大主流市場官方清冊全量整合 (`tools/stock.py`)（總量突破 32,050 檔）**：
     - **🇹🇼 台股清冊 (`data/tw_stock_registry.json`)**：內建 2,234 檔 TWSE/TPEx 官方股票清冊與中英文全名。
     - **🇺🇸 美股全市場 (`data/us_stock_registry.json`)**：內建 10,407 檔 SEC EDGAR 官方全市場（NASDAQ、NYSE、AMEX、ARCA、BATS、IEX）上市公司、ETF 與 ADR，附帶 80+ 檔高頻中文別名庫（蘋果、微軟、輝達、特斯拉、波克夏、SpaceX 等）。
     - **🇭🇰 港股清冊 (`data/hk_stock_registry.json`)**：內建 3,237 檔 HKEX 官方主板/GEM 股本證券、ETF 與 REITs 清冊，含原生繁體中文名稱、每手股數與 ISIN 碼。
     - **🇯🇵 日股清冊 (`data/jpx_stock_registry.json`)**：內建 4,003 檔 JPX 東證 Prime/Standard/Growth/ETF 標的，含日文名、33 業種與別名庫（豐田、索尼、任天堂、軟銀等）。
     - **🇨🇳 陸股 A 股 (`data/cn_stock_registry.json`)**：內建 2,009 檔上交所 (SSE) 與深交所 (SZSE) 主板與科創板標的（貴州茅台、寧德時代、比亞迪A股等）。
     - **🇬🇧 英股清冊 (`data/lse_stock_registry.json`)**：內建 6,319 檔 LSE 倫敦證券交易所官方週度公開名冊（SETS、SETSqx CCP/Non-CCP、EQS），含 Mnemonic、ISIN 與熱門藍籌別名（匯豐控股、殼牌、阿斯利康、英國石油、聯合利華、勞斯萊斯等）。
     - **🇪🇺 泛歐清冊 (`data/euronext_stock_registry.json`)**：內建 3,841 檔 Euronext 官方全市場產品目錄股票（涵蓋巴黎、阿姆斯特丹、布魯塞爾、里斯本、都柏林、米蘭、奧斯陸 7 大交易所），含歐洲藍籌別名（LVMH、愛馬仕、歐萊雅、道達爾、空中巴士、艾司摩爾歐股等）。
     - **台北跨日首查觸發更新 (Lazy On-Demand Refresh with Daily Gate)**：以每日 `00:00 (Asia/Taipei)` 為日界線，跨日後當天第一次有人查詢時才發動更新；當天後續查詢全域共用同一份 24h 快取；並發請求透過 `SingleFlight` 合併；若上游異常自動返回上一份資料並標註 `stale: true`。
  2. **三大法人籌碼 (`tools/tw_institutional.py`)**：日度持久化 JSON 落地至 `data/cache/institutional/`，同日請求零網路調用，網路中斷仍可讀取磁碟快取。
  3. **行情數據雙軌容錯 (`tools/tw_stocker.py`)**：TWSE `STOCK_DAY` / TPEx `tradingStock` 即時官方日 K 優先備援，並保留 `voidful/tw_stocker` 歷史封存備援，遇 Yahoo Finance 連線受阻或限流時秒級切換。
  4. **新聞與情報 (`tools/news.py`)**：三節點容錯集群 (`2md.aiurl.tw` ➔ `2md.glsoft.ai` ➔ `create360.ai`) + Stale-While-Revalidate + Investing.com RSS / Yahoo Finance 備援。
  5. **預測市場機率 (`tools/polymarket.py`)**：2MD 代理集群穿透台灣 ISP DNS 阻斷 + `SingleFlight` + 5 分鐘 TTLCache 本機快取。
  6. **主力籌碼與市場情緒 (`tools/market_intel.py`)**：13F (2h)、Form 4 (30m)、空頭擠壓 (20m) 分級快取 + `SingleFlight` 併發合併。
  7. **檔案解析引擎 (`tools/file_intel.py`)**：100% 本地 CPU 推論（Google Magika ONNX 模型、PyPDF、openpyxl、xlrd），零外部網路相依。
  8. **政府標案與採購法合規 (`tools/tw_tenders.py`)**：ToBid 公開 MCP 整合，`SingleFlight` 併發合併 + 1 小時 (標案戰報) / 2 小時 (停權合規) 分級快取，毫秒級防驚群保護。
- **金融邏輯與傳導鏈**：DeepEar Lite API、NewsNow API (財聯社/華爾街見聞/雪球)、Investing.com 官方無反爬 RSS (繁中焦點/商品/美債利率)
- **ToBid 台灣政府標案 MCP 引擎**：`https://api.tobid.tw/mcp` (標準 JSON-RPC 2.0，工程會標案/決標/採購法 101 條停權紀錄)
- **2MD 財經即時搜尋 (Web Reader & SERP) 與防驚群快取**：
  - **SingleFlight 併發合併與多層級 TTLCache**：內建 `tools/cache_util.py`，阻絕驚群效應 (Thundering Herd)，命中時延遲 0.0001s，具備 Stale-While-Revalidate 容災降級保護。
  - 主力端點：`https://2md.aiurl.tw/` (Timeout 8.5s/12.0s)
  - 備援 1：`https://2md.glsoft.ai/`
  - 備援 2：`https://create360.ai/`
- **David888 Wiki 發布引擎**：`https://wiki.david888.com` (支援 `claude-canvas` 主題、`[TOC]`、雙架構分享)
- **AI 對沖基金後端**：`https://hedgeapi.afpicapital.com` (API v2，支援 RFC 8259 嚴格 JSON 規範、16 位 Persona、point-in-time 與可續接回測)

---

## 🚀 部署教學 (Deployment)

### 方式 A：使用 Docker 執行 (推薦)

1. **建立 `.env` 檔案**：
```bash
cp .env.example .env
```
編輯 `.env` 填入您的金鑰：
```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token

# AI Hedge Fund API v2 (選填，預設為 https://hedgeapi.afpicapital.com)
AI2_BASE_URL=https://hedgeapi.afpicapital.com
AI2_MODEL_NAME=openai/gpt-oss-20b
AI2_MODEL_PROVIDER=Groq
AI2_TIMEOUT=180

# 2MD 搜尋引擎端點 (選填，具備三組自動切換備援)
TWOMD_PRIMARY_URL=https://2md.aiurl.tw
TWOMD_BACKUP1_URL=https://2md.glsoft.ai
TWOMD_BACKUP2_URL=https://create360.ai

# David888 Wiki 發布端點 (選填，預設為 https://wiki.david888.com)
WIKI_BASE_URL=https://wiki.david888.com

# 888 Stock Quant 量化平台端點 (選填，預設為 https://stockdata.david888.com)
STOCKDATA_BASE_URL=https://stockdata.david888.com
# STOCKDATA_API_KEY=your_stockdata_api_key

# ToBid 台灣政府標案 MCP 端點 (選填，自 2026-10-29 起需設 TOBID_API_TOKEN)
TOBID_MCP_URL=https://api.tobid.tw/mcp
# TOBID_API_TOKEN=your_tobid_bearer_token

# 主對話助理 (第一順位: Gemini Flash 3.8，備援 Fallback: Groq)
LLM_API_KEY=sk-magpie-key-7cdba5f5ff990d6b59ccd29f6b5d5523d8e54f63a35f9864
LLM_BASE_URL=https://llm.aiurl.tw/v1
LLM_MODEL=gemini-3.8-flash

# 備援模型 (選填，支援 Groq / FALLBACK_LLM_API_KEY 或 GROQ_API_KEY)
FALLBACK_LLM_API_KEY=your_groq_api_key
FALLBACK_LLM_BASE_URL=https://api.groq.com/openai/v1
FALLBACK_LLM_MODEL=openai/gpt-oss-20b
```

2. **使用部署腳本一鍵啟動**：
```bash
bash docker-run.sh
```

或手動執行 Docker：
```bash
docker build -t telegram-bot-stock2 .
docker run -d --name telegram-bot-stock2 --restart unless-stopped --env-file .env telegram-bot-stock2
```

---

## 🔄 yfinance 自動檢查更新與 Docker 自動重建 (Auto-Update & CI/CD)

Yahoo Finance 經常調整後端 API，導致舊版 `yfinance` 出現報價抓取失敗。本專案內建專屬的 **PyPI 即時檢查與自動化重建腳本 (`check_and_update_yfinance.sh`)**，實現自動升級與熱更新閉環。

GitHub Actions `Check yfinance Version (Commit Only on Change)` 排程設定為每日台灣時間 08:30（GitHub 排程可能延遲）。只有 PyPI 穩定版高於 `requirements.txt`，且 `requirements.txt` 產生實際 diff 時，才會 commit/push；版本相同或較舊時結束檢查。實際比較採數值順序，避免 `1.10.0` 與 `1.9.0` 比較錯誤。未知版本格式會中止。

升版提交成功後，同一 workflow 明確呼叫 `docker-publish.yml` 的 reusable job，checkout 剛產生的 commit SHA，再建置及推送映像。這能避開 `GITHUB_TOKEN` push 不會觸發另一個 push workflow 的限制。映像的 SHA tag 與 `org.opencontainers.image.revision` label 均對應實際建置的 commit。每次檢查結果會寫入 GitHub Step Summary，版本相同或較舊時顯示 `No update; no commit or push`，Docker job 會 skipped。

Docker Hub 發布成功只代表映像已上傳；正式 Bot 是否更新，仍需核對部署主機的容器映像與 Watchtower 日誌。`/help` 顯示 14 位分析師代表載入 API v2 改版前的程式。

正式主機 `git.glsoft.ai` 的部署檢查發現既有 Watchtower 僅監控 `url2md` scope，股票 Bot 因此仍運行 9/10 舊映像。股票 Bot 使用獨立 `watchtower-stockbot`，明確以容器名稱 `telegram-bot-stock2` 限定監控範圍；`start-watchtower.sh` 與 Docker Compose 均保留此設定。

多個 Watchtower 必須明確設定 scope，否則未設定 scope 的實例會清理其他 Watchtower。股票 Bot 的監控使用專屬 `--scope stockbot`，且 Watchtower 自身標記 `com.centurylinklabs.watchtower.scope=stockbot`，徹底隔離不同微服務的自動更新範圍。

啟動測試 `tests/test_bot_startup.py` 會實際註冊全部 Telegram handlers，再攔截 polling；可在發布前檢出無效指令名稱。回測查詢指令使用 `/backtest_status`。

`auto_update_yfinance.sh` 保留為舊 cron 入口，現在代理至 `check_and_update_yfinance.sh`，兩個入口共用同一套比對、diff、commit、push 與部署邏輯。

正式主機原本每 4 小時執行的 yfinance cron 已註解保留；自動升版統一由 GitHub Actions 執行，Watchtower 負責部署。下列 shell/cron 範例用於另選主機端管理的部署，與 GitHub 自動升版擇一啟用。

### 📊 自動更新與 Watchtower 聯動流程圖

```mermaid
graph TD
    A["⏰ Crontab 定時排程 (每 4 小時)"] --> B["🔍 check_and_update_yfinance.sh"]
    B --> C{"PyPI 上有新版 yfinance？"}
    C -- "否 (已是最新)" --> D["✅ 結束檢查，無須動作"]
    C -- "是 (發現新版本)" --> E["📝 自動更新 requirements.txt (yfinance==新版本)"]
    E --> F["📤 自動 Git Commit & Push 到遠端倉庫"]
    F --> G["🔨 自動執行 docker build --no-cache 重建映像檔"]
    G --> H["🚢 推送至 Docker Hub (tbdavid2019/telegram-bot-stock2:latest)"]
    H --> I["🔭 Watchtower 自動偵測到新鏡像"]
    I --> J["🚀 自動重啟生產容器，無人值守零停機發布！"]
```

### 🛠️ 常用操作指令

#### 1. 執行完整自動升級流程（檢查 + 更新 requirements.txt + Push + Docker 重建與推送）：
```bash
bash check_and_update_yfinance.sh
```

#### 2. 僅檢查 PyPI 版本（不進行 Docker 建置與推送）：
```bash
SKIP_DOCKER_BUILD=1 SKIP_GIT_PUSH=1 bash check_and_update_yfinance.sh
```

#### 3. 設定 Linux / macOS Crontab 排程（每 4 小時自動執行）：
```bash
crontab -e
```
填入以下設定：
```cron
# 每 4 小時自動檢查 PyPI yfinance，若有新版自動升級、重建並發布 Docker
0 */4 * * * cd /home/bitnami/telegram-bot-stock2 && /bin/bash check_and_update_yfinance.sh >> /home/bitnami/telegram-bot-stock2/update_log.txt 2>&1
```

#### 4. 查看自動更新執行日誌：
```bash
tail -f update_log.txt
```

---

## 🔭 Watchtower 自動化運維 (無人值守自動發布)

本專案支援 **[Watchtower](https://containrrr.dev/watchtower/)** 自動化容器更新，當 Docker Hub 發布新映像檔時自動無縫重啟：

### 方式 1：使用 Docker Compose 一鍵啟動 (推薦)
```bash
docker compose up -d
```

### 方式 2：單獨啟動 Watchtower 監控容器
```bash
bash start-watchtower.sh
```

### 查看 Watchtower 監控日誌：
```bash
docker logs -f watchtower-stockbot
```

---

### 方式 C：本機 Python 執行

1. **安裝依賴套件**：
```bash
pip install -r requirements.txt
```

2. **啟動機器人**：
```bash
python main.py
```

---

## 📚 相關文件
- 架構與代理人規範：[AGENTS.md](AGENTS.md)
- 版本變更紀錄：[CHANGELOG.md](CHANGELOG.md)

---

## 📄 License
本專案採用 GPL-3.0 License 授權。
