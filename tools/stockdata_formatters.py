"""Telegram HTML card formatters for 888 Stock Quant Platform payloads.

Pure presentation layer extracted from tools/stockdata_quant.py so transport,
caching, domain fetchers, and LangChain tool wrappers remain decoupled.
"""

from __future__ import annotations

import html
import logging
import re
from typing import Any, Dict, List, Optional

from tools.telegram_formatter import format_card

logger = logging.getLogger(__name__)


def format_macro_regime_markdown(data: Dict[str, Any]) -> str:
    """Format macro regime into clean Telegram HTML card with pre code block."""
    if not data or not isinstance(data, dict) or not data.get("success"):
        return format_card("大盤風控制度與部位曝險指南", "無大盤風控資料", emoji="🛡️")

    market_code = str(data.get("requested_market") or data.get("market") or "US").upper()
    m_name = "台股市場" if market_code == "TW" else "美股市場"
    regime = data.get("regime_name") or "評估中"
    raw_exposure = data.get("macro_exposure_limit")
    if raw_exposure is None:
        raw_exposure = data.get("exposure")
    exposure = float(raw_exposure) if raw_exposure is not None else 0.0
    exp_pct = int(round(exposure * 100))
    vix = data.get("vix") or 0.0

    # Status badges
    spy_status = "季線上" if data.get("spy_above_ma60") else "跌破季線"
    twii_status = "季線上" if data.get("twii_above_ma60") else "跌破季線"
    sox_status = "季線上" if data.get("sox_above_ma60") else "跌破季線"

    # Exposure bar (prevent negative or overflow)
    filled = max(0, min(10, exp_pct // 10))
    bar = "█" * filled + "░" * (10 - filled)

    card_lines = [
        f"監控市場: {m_name} ({market_code})",
        f"市場狀態: {regime}",
        f"建議曝險: [{bar}] {exp_pct}%",
        "",
        "[核心指數均線狀態]",
        f"台股加權 (^TWII): {twii_status}",
        f"美股標普 (SPY):   {spy_status}",
        f"費城半導 (^SOX): {sox_status}",
        f"VIX 恐慌指數:    {vix:.2f}",
    ]

    if data.get("market_mismatch"):
        card_lines.insert(3, f"市場偏離: {data['market_mismatch']}")

    warnings = data.get("warnings", [])
    if warnings:
        card_lines.append("")
        card_lines.append("[關鍵風控警語]")
        for w in warnings[:3]:
            card_lines.append(f"• {w}")

    footer = "量化建議：請依建議曝險動態調節持股水位，防守優先。"
    return format_card(
        title=f"大盤風控制度與部位曝險指南 ({m_name})",
        pre_content="\n".join(card_lines),
        emoji="🛡️",
        footer=footer,
    )



def format_resonance_markdown(picks: List[Dict[str, Any]], title: str = "") -> str:
    """Format resonance picks into clean Telegram HTML card with pre code block."""
    if not picks:
        return format_card("多模型交集共振焦點選股推薦", "目前市場暫無觸發共振門檻之焦點標的，建議觀望或查看大盤風控。", emoji="👑")

    clean_title = re.sub(r"[\*【】]", "", title).strip() if title else "多模型交集共振選股推薦"
    clean_title = re.sub(r"^[👑\s]+", "", clean_title)

    blocks = []
    for i, p in enumerate(picks[:10], 1):
        if not isinstance(p, dict):
            continue
        ticker = p.get("ticker") or "未知"
        name = p.get("name") or ""
        t_display = f"{ticker} {name}".strip()
        price = p.get("current_price") or 0.0
        target = p.get("predicted_price") or 0.0
        potential = p.get("potential") or 0.0
        model = p.get("model_name") or "Quant"
        strategy = p.get("strategy_type") or ""
        pe = p.get("pe")
        t_net = p.get("trust_net_5d") or 0
        f_net = p.get("foreign_net_5d") or 0

        badges = []
        if "玄鐵" in strategy:
            badges.append("玄鐵")
        if "TimesFM" in model:
            badges.append("TimesFM")
        elif "LSTM" in model:
            badges.append("LSTM")
        if t_net and t_net > 0:
            badges.append(f"投信+{t_net}")
        if f_net and f_net > 0:
            badges.append(f"外資+{f_net}")

        badge_str = f" [{'|'.join(badges)}]" if badges else ""
        sign = "+" if potential >= 0 else ""

        entry_lines = [
            f"[{i}] {t_display}{badge_str}",
            f"現價: {price:,.1f} ➔ 預期: {target:,.1f} ({sign}{potential:.1f}%)"
        ]
        extra = []
        if pe is not None:
            extra.append(f"PE: {float(pe):.1f}x")
        if p.get("risk_reward_ratio") is not None:
            extra.append(f"盈虧比: {float(p['risk_reward_ratio']):.2f}")
        if extra:
            entry_lines.append(" | ".join(extra))
        blocks.append("\n".join(entry_lines))

    pre_content = "\n\n".join(blocks) if blocks else "無有效共振標的資料"
    footer = "多重模型交集訊號；進場前請先以 /macro 確認整體部位曝險。"
    return format_card(
        title=clean_title,
        pre_content=pre_content,
        emoji="👑",
        footer=footer,
    )



def format_timesfm_markdown(items: List[Dict[str, Any]], is_bearish: bool = False) -> str:
    """Format TimesFM predictions into clean Telegram HTML card with pre code block."""
    title = "Google TimesFM 5日看跌避險榜" if is_bearish else "Google TimesFM 5日時序大模型看漲榜"
    if not items:
        return format_card(title, "查無相關預測數據。", emoji="🧠")

    blocks = []
    for i, p in enumerate(items[:10], 1):
        if not isinstance(p, dict):
            continue
        ticker = p.get("ticker") or "未知"
        name = p.get("name") or ""
        t_display = f"{ticker} {name}".strip()
        price = p.get("current_price") or 0.0
        target = p.get("predicted_price") or 0.0
        potential = p.get("potential") or 0.0
        rr = p.get("risk_reward_ratio")

        sign = "+" if potential >= 0 else ""
        entry_lines = [
            f"[{i}] {t_display}",
            f"現價: {price:,.1f} ➔ 5日目標: {target:,.1f} ({sign}{potential:.1f}%)"
        ]
        info = []
        if rr is not None:
            info.append(f"盈虧比: {float(rr):.2f}")
        if p.get("pe") is not None:
            info.append(f"PE: {float(p['pe']):.1f}x")
        if info:
            entry_lines.append(" | ".join(info))
        blocks.append("\n".join(entry_lines))

    pre_content = "\n\n".join(blocks) if blocks else "查無有效預測數據。"
    footer = "Google Research 500M 基礎模型；盈虧比 RR >= 1.5 具統計顯著性。"
    return format_card(
        title=title,
        pre_content=pre_content,
        emoji="🧠",
        footer=footer,
    )



def format_xuantie_markdown(items: List[Dict[str, Any]]) -> str:
    """Format Xuantie pullbacks into clean Telegram HTML card with pre code block."""
    if not items:
        return format_card("玄鐵重劍：MA60/120 均線波段回踩買點", "目前市場無回踩季線/半年線支撐之標的。", emoji="🗡️")

    blocks = []
    for i, p in enumerate(items[:10], 1):
        if not isinstance(p, dict):
            continue
        ticker = p.get("ticker") or "未知"
        name = p.get("name") or ""
        t_display = f"{ticker} {name}".strip()
        price = p.get("current_price") or 0.0
        target = p.get("predicted_price") or 0.0
        potential = p.get("potential") or 0.0
        pullback_type = p.get("pullback_type") or "季線/半年線支撐"
        ma60 = p.get("ma60")
        ma120 = p.get("ma120")

        sign = "+" if potential >= 0 else ""
        entry_lines = [
            f"[{i}] {t_display} ({pullback_type})",
            f"現價: {price:,.1f} ➔ 預期: {target:,.1f} ({sign}{potential:.1f}%)"
        ]
        ma_info = []
        if ma60 is not None:
            ma_info.append(f"MA60: {float(ma60):.1f}")
        if ma120 is not None:
            ma_info.append(f"MA120: {float(ma120):.1f}")
        if ma_info:
            entry_lines.append(" | ".join(ma_info))
        blocks.append("\n".join(entry_lines))

    pre_content = "\n\n".join(blocks) if blocks else "目前無有效回踩標的。"
    footer = "重劍無鋒，大巧不工。順大勢逆小勢，專注強支撐低吸。"
    return format_card(
        title="玄鐵重劍：MA60/120 均線波段回踩買點",
        pre_content=pre_content,
        emoji="🗡️",
        footer=footer,
    )



def format_broker_summary_markdown(data: Dict[str, Any]) -> str:
    """Format broker summary into clean Telegram HTML card with pre code block."""
    if not data or "top_buyers" not in data:
        return "🏢 <b>券商關鍵主力分點進出</b>\n\n查無該標的近期的券商分點買賣資料（僅支援台股上市公司，如 2330.TW）。"

    ticker = data.get("ticker", "")
    days = data.get("days", 20)
    start_d = data.get("start_date", "")
    end_d = data.get("end_date", "")

    buyers = data.get("top_buyers", [])
    sellers = data.get("top_sellers", [])

    card_lines = [
        f"統計區間: {start_d} ~ {end_d}",
        "",
        "[主力買超分點 Top 5]"
    ]
    for i, b in enumerate(buyers[:5], 1):
        b_name = b.get("broker_name", "未知分點")
        net = int(round(b.get("total_net") or 0))
        buy = int(round(b.get("total_buy") or 0))
        sell = int(round(b.get("total_sell") or 0))
        sign = "+" if net > 0 else ""
        card_lines.append(f"{i}. {b_name} {sign}{net:,}張 (買{buy:,}|賣{sell:,})")

    card_lines.append("")
    card_lines.append("[主力賣超分點 Top 5]")
    for i, s in enumerate(sellers[:5], 1):
        s_name = s.get("broker_name", "未知分點")
        net = int(round(s.get("total_net") or 0))
        buy = int(round(s.get("total_buy") or 0))
        sell = int(round(s.get("total_sell") or 0))
        card_lines.append(f"{i}. {s_name} {net:,}張 (買{buy:,}|賣{sell:,})")

    footer = "外資多經外資券商下單；本土主力常盤踞於地緣或特選券商分點。"
    return format_card(
        title=f"{ticker} 近 {days} 日券商主力關鍵分點排行",
        pre_content="\n".join(card_lines),
        emoji="🏢",
        footer=footer,
    )



def format_calendar_markdown(data: Dict[str, Any], cat: str = "all") -> str:
    """Format calendar and catalyst data into clean Telegram HTML card with pre code block."""
    if not data or not isinstance(data, dict):
        return format_card("全球市場總經與美股日曆", "無行事曆資料", emoji="📅")

    card_lines = []

    # 1. 法人說明會與重磅財報 (優先展示跨市場法說會：台股/美股/日股/韓股)
    calls = data.get("earnings_calls")
    earns = data.get("earnings")

    if calls and isinstance(calls, list) and len(calls) > 0:
        card_lines.append("[全球跨市場法說會暨財報日程]")
        for c in calls[:6]:
            if isinstance(c, dict):
                mkt = c.get("market", "")
                ticker = c.get("ticker", "")
                name = c.get("name", "")
                dt = c.get("call_date", "")
                dt_short = "/".join(dt.split("-")[1:]) if "-" in dt else dt
                t_str = c.get("call_time", "")
                cd = c.get("countdown_days")
                status = c.get("status", "")
                tag = " (今日)" if cd == 0 or status == "today" else (" (明日)" if cd == 1 else (f" (倒數{cd}天)" if cd and cd > 1 else ""))
                card_lines.append(f"• [{mkt}] {ticker} {name}: {dt_short} {t_str}{tag}")
        card_lines.append("")

    if earns and isinstance(earns, list) and len(earns) > 0:
        card_lines.append("[美股重磅企業財報]")
        for e in earns[:5]:
            if isinstance(e, dict):
                t = e.get("ticker", "")
                name = e.get("name", "")
                d = e.get("date", "")
                eps = e.get("eps_forecast", "N/A")
                card_lines.append(f"• {t} {name}: {d} (預估EPS: {eps})")
        card_lines.append("")

    # 2. 全球重大總經指標
    econs = data.get("economic")
    if econs and isinstance(econs, list) and len(econs) > 0:
        card_lines.append("[全球重要總經指標公布]")
        for ec in econs[:5]:
            if isinstance(ec, dict):
                country = ec.get("country", "")
                time_str = ec.get("time", "")
                ev = ec.get("event", "")
                card_lines.append(f"• [{country}] {time_str} {ev}")
        card_lines.append("")

    # 3. CME 聯準會利率路徑
    fed = data.get("fed")
    if isinstance(fed, dict) and fed:
        probs = fed.get("probabilities") or fed.get("target_rates") or []
        if isinstance(probs, list) and len(probs) > 0:
            card_lines.append("[CME 聯準會利率路徑]")
            meeting = fed.get("meeting_date", "近期")
            upd = fed.get("updated_at", "")
            card_lines.append(f"下次會議: {meeting}" + (f" (更新: {upd})" if upd else ""))
            for p in probs[:3]:
                if isinstance(p, dict):
                    rate = p.get("rate_range", "")
                    prob = p.get("probability") or p.get("current_probability") or p.get("probability_value", "")
                    card_lines.append(f"• 區間 {rate}: {prob}")
            card_lines.append("")

    # 4. 大宗商品週期行情 (防禦 +, - 與 % 重複符號)
    comm = data.get("commodities")
    if isinstance(comm, dict) and comm:
        card_lines.append("[大宗商品週期行情]")
        for k, v in comm.items():
            if isinstance(v, dict):
                c_name = v.get("name", k)
                d_chg = str(v.get("daily_change", "0")).strip().rstrip("%")
                if not d_chg.startswith(("+", "-")):
                    d_chg = f"+{d_chg}"
                ind = f" ({v.get('indicator', '')})" if v.get("indicator") else ""
                card_lines.append(f"• {c_name}: 日漲跌 {d_chg}%{ind}")
        card_lines.append("")

    if not card_lines:
        card_lines.append("暫無近期行事曆或總經催化劑資料。")

    footer = "前瞻日曆由 stockdata.david888.com 實時自動同步。"
    return format_card(
        title="全球總經與美股重磅行事曆",
        pre_content="\n".join(card_lines).strip(),
        emoji="📅",
        footer=footer,
    )



def format_industry_chain_markdown(data: Dict[str, Any]) -> str:
    """Format industry value chain graph into clean Telegram HTML card with pre code block."""
    if not data or not isinstance(data, dict) or not data.get("success"):
        return format_card("AI 產業價值鏈拓撲圖譜", "無產業鏈圖譜資料", emoji="⛓️")

    theme_id = data.get("theme", "ALL")
    theme_names = {
        "ALL": "全產業鏈整合圖譜",
        "CPO_OPTICAL": "CPO 光互連與矽光子",
        "ADV_PACKAGING": "先進封裝 (CoWoS/SoIC)",
        "POWER_COOLING": "電力與散熱液冷",
        "AI_CHIPS": "AI 晶片與核心算力",
        "SERVER_ODM": "伺服器與系統 ODM",
        "ROBOTICS": "機器人與具身智能",
        "HBM_STORAGE": "HBM 與高頻寬記憶體",
    }
    theme_title = theme_names.get(theme_id, theme_id)
    total_nodes = data.get("total_nodes", 0)
    summary = data.get("summary") or ""

    lines = [
        f"主題圖譜: {theme_title} ({theme_id})",
        f"節點總數: {total_nodes} 檔核心標的",
    ]
    if summary:
        lines.append(f"概要: {summary}")
    lines.append("")

    def _format_nodes(title_str: str, nodes: List[Dict[str, Any]], max_n: int = 5):
        if not nodes:
            return
        lines.append(f"[{title_str}]")
        for n in nodes[:max_n]:
            if not isinstance(n, dict):
                continue
            ticker = n.get("ticker", "")
            company = n.get("company", "")
            price = n.get("current_price")
            chg = n.get("change_pct")
            role = n.get("role") or n.get("key_focus") or ""
            streak = n.get("institutional_streak")
            dual = n.get("dual_model_consensus")

            badges = []
            if dual:
                badges.append("雙模型共振")
            if streak:
                badges.append(str(streak))

            badge_str = f" [{'|'.join(badges)}]" if badges else ""
            price_str = f"現價: {price:,.1f}" if price is not None else ""
            chg_str = f" ({chg:+.2f}%)" if chg is not None else ""
            lines.append(f"• {ticker} {company} {price_str}{chg_str}{badge_str}".strip())
            if role:
                lines.append(f"  ↳ {role[:45]}")
        lines.append("")

    _format_nodes("上游核心標的 (Upstream)", data.get("upstream_nodes", []))
    _format_nodes("中游關鍵模組/製造 (Midstream)", data.get("midstream_nodes", []))
    _format_nodes("下游系統整合/終端 (Downstream)", data.get("downstream_nodes", []))

    edges = data.get("edges", [])
    if edges:
        lines.append("[關鍵依賴與傳導關係 (Key Relations)]")
        for e in edges[:6]:
            if not isinstance(e, dict):
                continue
            src = e.get("source", "")
            tgt = e.get("target", "")
            rel = e.get("relation_type", "依賴")
            desc = e.get("desc", "")
            w = e.get("weight")
            w_str = f" (權重:{w})" if w is not None else ""
            lines.append(f"• {src} ➔ {tgt} [{rel}]{w_str}")
            if desc:
                lines.append(f"  ↳ {desc[:45]}")

    pre_content = "\n".join(lines).strip()
    footer = "產業價值鏈拓撲圖譜；點選下方按鈕切換不同 AI 核心主題。"
    return format_card(
        title=f"AI 產業價值鏈拓撲圖譜 ({theme_title})",
        pre_content=pre_content,
        emoji="⛓️",
        footer=footer,
    )



def format_tri_bullish_markdown(items: List[Dict[str, Any]]) -> str:
    """Format Tri-Bullish consensus picks into clean Telegram HTML card."""
    if not items or not isinstance(items, list):
        return format_card("三模型同步看漲共識焦點榜", "目前市場暫無三大時序模型（TimesFM ∩ Timestral ∩ MOIRAI-2）同步看多標的。", emoji="🏆")

    blocks = []
    for i, p in enumerate(items[:10], 1):
        if not isinstance(p, dict):
            continue
        ticker = p.get("ticker", "")
        name = p.get("name", "")
        price = float(p.get("current_price") or 0.0)
        target = float(p.get("predicted_price") or 0.0)
        potential = float(p.get("potential") or 0.0)
        sign = "+" if potential >= 0 else ""

        entry_lines = [
            f"[{i}] {ticker} {name} [三大模型同步看多]",
            f"現價: {price:,.1f} ➔ 綜合預期: {target:,.1f} ({sign}{potential:.1f}%)",
        ]

        # Model potentials breakdown
        tfm_p = p.get("timesfm_potential")
        tms_p = p.get("timestral_potential")
        moi_p = p.get("moirai_potential")
        model_sub = []
        if tfm_p is not None:
            try:
                model_sub.append(f"TimesFM: {float(tfm_p):+.1f}%")
            except (ValueError, TypeError):
                pass
        if tms_p is not None:
            try:
                model_sub.append(f"Timestral: {float(tms_p):+.1f}%")
            except (ValueError, TypeError):
                pass
        if moi_p is not None:
            try:
                model_sub.append(f"MOIRAI: {float(moi_p):+.1f}%")
            except (ValueError, TypeError):
                pass
        if model_sub:
            entry_lines.append(f"模型明細: {' | '.join(model_sub)}")

        # Chips / Fundamentals
        t_net = p.get("trust_net_5d")
        f_net = p.get("foreign_net_5d")
        pe = p.get("pe")
        extra = []
        if t_net is not None:
            try:
                extra.append(f"投信{int(float(t_net)):+d}")
            except (ValueError, TypeError):
                pass
        if f_net is not None:
            try:
                extra.append(f"外資{int(float(f_net)):+d}")
            except (ValueError, TypeError):
                pass
        if pe is not None:
            try:
                extra.append(f"PE:{float(pe):.1f}x")
            except (ValueError, TypeError):
                pass
        if extra:
            entry_lines.append(f"籌碼評價: {' | '.join(extra)}")

        blocks.append("\n".join(entry_lines))

    pre_content = "\n\n".join(blocks) if blocks else "無有效三模型共識資料"
    footer = "TimesFM ∩ Timestral ∩ MOIRAI-2 三大 AI 時序大模型共識推薦。"
    return format_card(
        title="三模型同步看漲共識焦點榜",
        pre_content=pre_content,
        emoji="🏆",
        footer=footer,
    )



def format_discovery_markdown(data: Any) -> str:
    """Format discovery signals, candidates, and academic papers into Telegram HTML card."""
    signals: List[Dict[str, Any]] = []
    candidates: List[Dict[str, Any]] = []
    papers: List[Dict[str, Any]] = []

    if isinstance(data, list):
        signals = data
    elif isinstance(data, dict):
        signals = data.get("signals") or []
        candidates = data.get("candidates") or []
        papers = data.get("papers") or []
        if not signals and not candidates and not papers and "data" in data and isinstance(data["data"], list):
            sample = data["data"][:1]
            if sample and isinstance(sample[0], dict):
                if "signal_id" in sample[0] or "detected_at" in sample[0]:
                    signals = data["data"]
                else:
                    candidates = data["data"]

    if not signals and not candidates and not papers:
        return format_card("產業前沿雷達與學術瓶頸突破", "目前暫無前沿技術突破訊號或候選標的資料。", emoji="🛰️")

    lines = []
    if signals:
        lines.append("[前沿論文技術突破與映射標的]")
        for s in signals[:5]:
            if not isinstance(s, dict):
                continue
            theme = s.get("theme_id", "")
            ticker = s.get("ticker", "")
            title = s.get("title", "")
            content = s.get("content", "")
            score = s.get("sentiment_score")
            dt = str(s.get("detected_at", ""))[:10]
            lines.append(f"• 【{theme}】{ticker} (情感分: {score})")
            if title:
                lines.append(f"  標題: {title[:50]}")
            if content:
                lines.append(f"  內容: {content[:60]}")
            if dt:
                lines.append(f"  時間: {dt}")
        lines.append("")

    if candidates:
        lines.append("[前沿突破潛力候選池]")
        for c in candidates[:5]:
            if not isinstance(c, dict):
                continue
            ticker = c.get("ticker", "")
            name = c.get("name", "")
            mkt = c.get("market", "")
            theme_name = c.get("theme_name", "")
            score = c.get("total_score")
            catalyst = c.get("catalyst_summary", "")
            anchor = c.get("us_anchor", "")
            score_str = f" - 總分: {score:.1f}" if score is not None else ""
            lines.append(f"• {ticker} {name} ({mkt}){score_str}")
            if theme_name:
                lines.append(f"  主題: {theme_name}")
            if catalyst:
                lines.append(f"  催化: {catalyst[:50]}")
            if anchor:
                lines.append(f"  美股錨點: {anchor}")

    if papers:
        lines.append("")
        lines.append("[arXiv 最新收錄前沿論文]")
        for p in papers[:3]:
            if not isinstance(p, dict):
                continue
            pid = p.get("paper_id", "")
            ptitle = str(p.get("title") or "")
            if ptitle:
                lines.append(f"• [{pid}] {ptitle[:65]}")

    pre_content = "\n".join(lines).strip()
    footer = "前沿學術論文與技術瓶頸映射；結合產業鏈 /chain 與即時快訊 /hot 交叉驗證。"
    return format_card(
        title="產業前沿雷達與技術論文瓶頸突破",
        pre_content=pre_content,
        emoji="🛰️",
        footer=footer,
    )



def format_portfolio_risk_xray_markdown(data: Dict[str, Any]) -> str:
    """Format Portfolio Risk X-Ray analysis into clean Telegram HTML card."""
    if not data or not isinstance(data, dict) or data.get("status") not in ("ok", "success"):
        return format_card("多市場投資組合風險 X 光片", "無法取得投資組合風險評估資料，請確認標的代碼是否正確。", emoji="🩻")

    vol_total = float(data.get("annualized_volatility_total") or 0.0)
    vol_sleeve = float(data.get("annualized_volatility_risk_sleeve") or 0.0)
    eff_n = float(data.get("effective_n_risk_sleeve") or 0.0)
    available = data.get("available_tickers") or []

    lines = [
        f"監控標的: {', '.join(available) if isinstance(available, list) else str(available)}",
        f"組合年化波動率: {vol_total:.2%}",
        f"風險資產年化波動: {vol_sleeve:.2%}",
        f"有效資產數 (Effective N): {eff_n:.1f}",
        "",
        "[資產配置權重與歐拉波動貢獻 (PCV%)]",
    ]

    contributions = data.get("euler_contributions", [])
    for c in contributions:
        if not isinstance(c, dict):
            continue
        ticker = c.get("ticker", "")
        weight = float(c.get("weight") or 0.0)
        ann_vol = float(c.get("annualized_volatility") or 0.0)
        pcv = float(c.get("percentage_contribution") or 0.0)
        lines.append(f"• {ticker}: 權重 {weight:.1%} | 年化波動 {ann_vol:.1%} | 波動貢獻 PCV: {pcv:.1%}")

    suspects = data.get("corporate_action_suspects", [])
    if suspects:
        lines.append("")
        lines.append("[異常跳空/除權息事件警示]")
        for s in suspects[:3]:
            if not isinstance(s, dict):
                continue
            ticker = s.get("ticker", "")
            dt = s.get("date", "")
            ret_pct = s.get("return_pct", "")
            thresh = float(s.get("threshold") or 0.25)
            lines.append(f"• {ticker} ({dt}): 跳空幅度 {ret_pct} (門檻 {thresh:.0%})")

    pairs = data.get("high_correlation_pairs", [])
    if pairs:
        lines.append("")
        lines.append("[高相關性風險對]")
        for p in pairs[:3]:
            if not isinstance(p, dict):
                continue
            t1 = p.get("ticker1", "")
            t2 = p.get("ticker2", "")
            corr = float(p.get("correlation") or 0.0)
            lines.append(f"• {t1} & {t2}: 相關係數 {corr:.2f}")

    warnings = []
    if data.get("fx_unhedged_warning"):
        warnings.append(data["fx_unhedged_warning"])
    if data.get("calendar_mismatch_warning"):
        warnings.append(data["calendar_mismatch_warning"])
    if warnings:
        lines.append("")
        lines.append("[跨市場風險提示]")
        for w in warnings:
            lines.append(f"• {w}")

    pre_content = "\n".join(lines).strip()
    footer = "歐拉波動分解 (Euler PCV%) 評估各標的對整體組合波動之邊際風險貢獻。"
    return format_card(
        title="多市場投資組合風險 X 光片 (Portfolio Risk X-Ray)",
        pre_content=pre_content,
        emoji="🩻",
        footer=footer,
    )



def format_stock_history_markdown(data: Dict[str, Any]) -> str:
    """Format stock history predictions trajectory into clean Telegram HTML card."""
    if not data or not isinstance(data, dict):
        return format_card("個股歷史量化預測軌跡", "查無該標的之歷史量化預測軌跡資料。", emoji="📈")

    records = data.get("data")
    if not isinstance(records, list) or not records:
        return format_card("個股歷史量化預測軌跡", "查無該標的之歷史量化預測軌跡資料。", emoji="📈")

    first = records[0] if isinstance(records[0], dict) else {}
    ticker = first.get("ticker") or "未知"
    name = first.get("name") or ""

    lines = [
        f"標的代碼: {ticker} {name}".strip(),
        f"歷史預測紀錄數: {len(records)} 筆",
        "",
    ]

    for r in records[:8]:
        if not isinstance(r, dict):
            continue
        ts = r.get("timestamp") or r.get("created_at") or "歷史時序"
        ts_display = str(ts)[:10]
        model = r.get("model_name") or "時序模型"
        cur = float(r.get("current_price") or 0.0)
        pred = float(r.get("predicted_price") or 0.0)
        pot = float(r.get("potential") or 0.0)
        sign = "+" if pot >= 0 else ""
        t_net = r.get("trust_net_5d")
        f_net = r.get("foreign_net_5d")

        chips = []
        if t_net is not None:
            try:
                chips.append(f"投信{int(float(t_net)):+d}")
            except (ValueError, TypeError):
                pass
        if f_net is not None:
            try:
                chips.append(f"外資{int(float(f_net)):+d}")
            except (ValueError, TypeError):
                pass
        chip_str = f" [{'|'.join(chips)}]" if chips else ""

        lines.append(f"• [{ts_display}] {model}: 現價 {cur:,.1f} ➔ 預測 {pred:,.1f} ({sign}{pot:.1f}%){chip_str}")

    pre_content = "\n".join(lines).strip()
    footer = "歷史時序預測軌跡；可搭配 /chip 籌碼與 /s K線圖綜合研判。"
    return format_card(
        title=f"個股歷史量化預測軌跡 ({ticker})",
        pre_content=pre_content,
        emoji="📈",
        footer=footer,
    )



def format_model_performance_markdown(data: Dict[str, Any]) -> str:
    """Format model performance backtest scorecard into clean Telegram HTML card."""
    if not data or not isinstance(data, dict):
        return format_card("時序模型回測計分卡", "無回測計分卡資料", emoji="📊")

    status = data.get("status") or "normal"
    excluded = int(data.get("excluded_count") or 0)
    score_ver = data.get("score_version") or "forecast-score-v1"
    records = data.get("data", [])

    lines = [
        f"評估狀態: {status}",
        f"計分版本: {score_ver}",
        f"已排除樣本數: {excluded:,} 筆",
        "",
    ]

    if records:
        lines.append("[模型歷史預測準確率與回測表現]")
        for r in records[:5]:
            if not isinstance(r, dict):
                continue
            name = r.get("model_name", "Model")
            acc = r.get("directional_accuracy")
            mae = r.get("mae")
            acc_str = f"方向勝率: {float(acc):.1%}" if acc is not None else ""
            mae_str = f"MAE: {float(mae):.2f}" if mae is not None else ""
            lines.append(f"• {name}: {acc_str} | {mae_str}".strip(" |"))
    else:
        lines.append("目前回測樣本累積中 (insufficient_data)，大模型樣本達標後將自動公布完整計分卡。")

    pre_content = "\n".join(lines).strip()
    footer = "時序大模型歷史樣本預測準確度回測評估計分卡。"
    return format_card(
        title="時序模型回測計分卡 (Model Performance Scorecard)",
        pre_content=pre_content,
        emoji="📊",
        footer=footer,
    )



def format_canary_health_markdown(data: Dict[str, Any]) -> str:
    """Format canary health status into clean Telegram HTML card."""
    if not data or not isinstance(data, dict):
        return format_card("上游資料源金絲雀健康度", "無法取得資料源健康狀態資料。", emoji="🐤")

    status = data.get("status", "unknown")
    checked_at = str(data.get("checked_at", "未知時間"))[:19].replace("T", " ")
    sources = data.get("sources", {})

    status_icon = "🟢" if status == "healthy" else ("🟡" if status == "degraded" else "🔴")
    lines = [
        f"系統整體狀態: {status_icon} {status.upper()}",
        f"最近檢測時間: {checked_at} (UTC)",
        f"監控資料源數: {len(sources)} 個",
        "",
        "[各核心資料源即時連線與延遲指標]",
    ]

    for name, info in sources.items():
        if not isinstance(info, dict):
            continue
        s_stat = info.get("status", "unknown")
        lat = info.get("latency_ms")
        lat_str = f" ({float(lat):,.0f}ms)" if lat is not None else " (N/A)"
        badge = "🟢 正常" if s_stat == "healthy" else ("🟡 延遲/降級" if "degraded" in s_stat else "🔴 異常")
        lines.append(f"• {name.upper()}: {badge}{lat_str}")
        reason = info.get("sanitized_reason")
        if reason:
            lines.append(f"  ↳ 原因: {str(reason)[:60]}")

    pre_content = "\n".join(lines).strip()
    footer = "金絲雀健康探針每 2 分鐘定期巡檢各核心資料源可用性。"
    return format_card(
        title="上游資料源金絲雀健康度 (Canary Health)",
        pre_content=pre_content,
        emoji="🐤",
        footer=footer,
    )



def format_podcast_intel_markdown(data: Dict[str, Any]) -> str:
    """Format podcast intelligence into clean Telegram HTML card."""
    if not data or not isinstance(data, dict):
        return format_card("頂級財經與科技 Podcast 話題熱榜", "暫無 Podcast 話題與單集情報。", emoji="🎙️")

    topics = data.get("topics", [])
    episodes = data.get("episodes", [])
    if not topics and not episodes:
        return format_card("頂級財經與科技 Podcast 話題熱榜", "暫無 Podcast 話題與單集情報。", emoji="🎙️")

    lines = []
    if topics:
        lines.append("[熱門討論實體排行 (Top Entities)]")
        topic_strs = []
        for i, t in enumerate(topics[:8], 1):
            if isinstance(t, dict):
                top_name = t.get("topic", "")
                cnt = t.get("count", 0)
                topic_strs.append(f"[{i}] {top_name} ({cnt}次)")
        lines.append("  ".join(topic_strs[:4]))
        if len(topic_strs) > 4:
            lines.append("  ".join(topic_strs[4:8]))
        lines.append("")

    if episodes:
        lines.append("[最新科技財經單集精選]")
        for ep in episodes[:4]:
            if not isinstance(ep, dict):
                continue
            title = str(ep.get("title") or "單集分享")
            channel = str(ep.get("channel_title") or ep.get("channel_name") or "Podcast")
            dur = str(ep.get("duration_formatted") or "")
            dur_str = f", {dur}" if dur else ""
            tldr = str(ep.get("tldr_zh_tw") or ep.get("ai_takeaways") or ep.get("summary") or "")
            tickers = ep.get("tickers") or ep.get("mentioned_tickers") or []
            lines.append(f"• {title[:40]} ({channel}{dur_str})")
            if tldr:
                lines.append(f"  核心摘要: {tldr[:70]}...")
            if tickers:
                lines.append(f"  提及標的: {', '.join(tickers)}")

    pre_content = "\n".join(lines).strip()
    footer = "精選頂級科技與財經 Podcast 原生內容與 AI 實體提取。"
    return format_card(
        title="頂級財經與科技 Podcast 話題熱榜",
        pre_content=pre_content,
        emoji="🎙️",
        footer=footer,
    )



def format_watchlist_markdown(data: Dict[str, Any]) -> str:
    """Format DuckDB watchlist into clean Telegram HTML card."""
    if not data or not isinstance(data, dict) or not data.get("success"):
        return format_card("DuckDB 雲端自選股監控清單", "無法取得雲端自選股清單資料。", emoji="⭐")

    items = data.get("items", [])
    if not items:
        return format_card(
            "DuckDB 雲端自選股監控清單",
            "目前自選股監控清單為空。\n\n💡 可透過 StockData Web 端或 API 新增關注標的，系統將自動啟動跨模型每日預測追蹤。",
            emoji="⭐"
        )

    lines = [
        f"自選股總數: {len(items)} 檔",
        "",
    ]

    for i, it in enumerate(items[:10], 1):
        if not isinstance(it, dict):
            continue
        ticker = it.get("ticker", "")
        name = it.get("name", "")
        cur = float(it.get("current_price") or 0.0)
        pred = float(it.get("predicted_price") or 0.0)
        pot = float(it.get("potential") or 0.0)
        tags = it.get("tags") or ""
        lines.append(f"[{i}] {ticker} {name}: 現價 {cur:,.1f} ➔ 預測 {pred:,.1f} ({pot:+.1f}%)")
        if tags:
            lines.append(f"  標籤: {tags[:45]}")

    pre_content = "\n".join(lines).strip()
    footer = "DuckDB 雲端自選股跨模型同步追蹤清單。"
    return format_card(
        title="DuckDB 雲端自選股監控清單",
        pre_content=pre_content,
        emoji="⭐",
        footer=footer,
    )



def format_institutional_flow_markdown(items: List[Dict[str, Any]], ticker: Optional[str] = None) -> str:
    """Format institutional rankings or ticker history into Telegram HTML card."""
    title = f"{ticker} 三大法人歷史買賣超軌跡" if ticker else "台股三大法人買超排行榜 (StockData)"
    if not items:
        return format_card(title, "查無三大法人籌碼資料。", emoji="🏦")

    lines: List[str] = []
    if ticker:
        for row in items[:10]:
            if not isinstance(row, dict):
                continue
            dt = str(row.get("date") or "")[:10]
            f_net = int(round((row.get("foreign_net") or 0) / 1000.0))
            t_net = int(round((row.get("trust_net") or 0) / 1000.0))
            d_net = int(round((row.get("dealer_net") or 0) / 1000.0))
            tot = int(round((row.get("total_net") or 0) / 1000.0))
            lines.append(f"{dt} | 合計 {tot:+,}張 (外{f_net:+,} 投{t_net:+,} 自{d_net:+,})")
    else:
        date_str = str(items[0].get("date") or "")[:10] if isinstance(items[0], dict) else ""
        if date_str:
            lines.append(f"交易日期: {date_str}")
            lines.append("")
        for i, row in enumerate(items[:10], 1):
            if not isinstance(row, dict):
                continue
            tk = str(row.get("ticker") or row.get("raw_code") or "")
            name = str(row.get("name") or "")
            tot = int(round((row.get("total_net") or 0) / 1000.0))
            f_net = int(round((row.get("foreign_net") or 0) / 1000.0))
            t_net = int(round((row.get("trust_net") or 0) / 1000.0))
            lines.append(f"[{i}] {tk} {name}: {tot:+,}張 (外資{f_net:+,} | 投信{t_net:+,})")

    return format_card(
        title=title,
        pre_content="\n".join(lines).strip(),
        emoji="🏦",
        footer="單位：張（已由股數換算為千股張數）；資料來源 888 Stock Quant DuckDB。",
    )



def format_optimize_weights_markdown(data: Dict[str, Any]) -> str:
    """Format ADMM portfolio weight optimization response into clean Telegram HTML card."""
    if not data or not isinstance(data, dict) or data.get("status") not in ("ok", "success"):
        return format_card("ADMM 投資組合權重最佳化", "無法取得權重最佳化結果，請確認標的代碼或稍後再試。", emoji="⚖️")

    weights = data.get("optimal_weights") or data.get("weights") or {}
    solver = data.get("solver_status") or "converged"
    cash_w = float(data.get("cash_weight") or 0.0)
    turnover = float(data.get("one_way_turnover") or data.get("turnover") or 0.0)
    iters = data.get("iterations")

    lines = [
        f"求解狀態: {solver}" + (f" ({iters} 次疊代)" if iters is not None else ""),
        f"建議現金保留水位: {cash_w:.1%}",
        f"單邊預估換手率: {turnover:.2%}",
        "",
        "[建議資產目標權重]",
    ]
    if isinstance(weights, dict):
        for tk, w in sorted(weights.items(), key=lambda kv: float(kv[1] or 0.0), reverse=True):
            lines.append(f"• {tk}: {float(w or 0.0):.2%}")

    return format_card(
        title="ADMM 非對稱換手率權重最佳化",
        pre_content="\n".join(lines),
        emoji="⚖️",
        footer="純 NumPy ADMM 凸優化模型；建議搭配 /xray 檢查歐拉波動風險貢獻。",
    )



def format_platform_stats_markdown(data: Dict[str, Any]) -> str:
    """Format StockData DuckDB statistics and active model registry versions."""
    summary = data.get("summary") or {}
    models = data.get("models") or []
    cal = data.get("tw_calendar_status") or {}
    if not summary and not models:
        return format_card("888 Stock Quant 平台與模型版本總覽", "暫無法取得平台統計資料。", emoji="📊")

    lines = [
        f"DuckDB 歷史預測總筆數: {int(summary.get('total_records') or 0):,}",
        f"追蹤全球證券檔數: {int(summary.get('distinct_tickers') or 0):,}",
        f"最新批次時間: {str(summary.get('latest_timestamp') or 'N/A')[:19]}",
    ]
    if cal:
        lines.append(f"台股交易日狀態 ({cal.get('date', '')}): {cal.get('reason', '')}")
    if models:
        lines.append("")
        lines.append("[註冊啟用時序基礎大模型]")
        for m in models:
            if not isinstance(m, dict):
                continue
            dname = m.get("display_name") or m.get("id")
            ver = m.get("version") or ""
            lines.append(f"• {dname} (v{ver})")

    return format_card(
        title="888 Stock Quant 平台統計與活躍模型清單",
        pre_content="\n".join(lines),
        emoji="📊",
        footer="即時串接 stockdata.david888.com /api/v1/models 與 /api/v1/stats/summary。",
    )

