from __future__ import annotations

import asyncio
import html
import io
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
import yfinance as yf
import matplotlib as mpl
import matplotlib.font_manager as fm
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
import requests
from telegram import Update
from telegram.ext import ContextTypes
from bs4 import BeautifulSoup
from tools.telegram_formatter import safe_reply_formatted, format_card, build_inline_keyboard, get_target_message

try:
    from handlers.general import cache_prompt
except Exception:
    def cache_prompt(prompt_text: str) -> str:
        import hashlib
        return f"p:{hashlib.md5(prompt_text.encode('utf-8')).hexdigest()[:12]}"

# Setup CJK-capable font for charts (matches Dockerfile fonts-noto-cjk + macOS fallbacks)
try:
    _preferred_fonts = (
        "Noto Sans CJK TC",
        "Noto Sans CJK SC",
        "Noto Sans CJK JP",
        "WenQuanYi Zen Hei",
        "PingFang TC",
        "Heiti TC",
        "Microsoft JhengHei",
    )
    _available = {f.name for f in fm.fontManager.ttflist}
    _chosen = [name for name in _preferred_fonts if name in _available]
    mpl.rc("font", family=_chosen + ["sans-serif"] if _chosen else ["sans-serif"])
    mpl.rcParams["axes.unicode_minus"] = False
except Exception:
    pass

logger = logging.getLogger(__name__)

async def _resolve_ticker_async(raw_symbol: str) -> str:
    """Resolve a ticker off the asyncio event loop to avoid blocking concurrent updates."""
    from tools.stock import resolve_ticker
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, resolve_ticker, raw_symbol)


def generate_stock_charts(stock_code: str, hist) -> list:
    """Generate real OHLC candlestick + MA5/MA20 + volume charts via thread-safe Figure API."""
    import numpy as np
    import pandas as pd

    charts = []
    if hist is None or hist.empty:
        return charts

    work = hist.copy()
    if isinstance(work.columns, pd.MultiIndex):
        work.columns = work.columns.get_level_values(0)
    for col in ("Open", "High", "Low", "Close", "Volume"):
        if col in work.columns:
            work[col] = pd.to_numeric(work[col], errors="coerce")
    work = work.dropna(subset=["Open", "High", "Low", "Close"])
    if work.empty:
        return charts

    agg_spec = {"Open": "first", "High": "max", "Low": "min", "Close": "last"}
    if "Volume" in work.columns:
        agg_spec["Volume"] = "sum"

    for label, resample_rule, max_bars in [("日K線", None, 90), ("週K線", "W", 60), ("月K線", "ME", 36)]:
        try:
            if resample_rule is None:
                ohlc = work
            else:
                try:
                    ohlc = work.resample(resample_rule).agg(agg_spec)
                except ValueError:
                    # Compatibility with pandas < 2.2 where month-end alias is "M"
                    fallback_rule = "M" if resample_rule == "ME" else resample_rule
                    ohlc = work.resample(fallback_rule).agg(agg_spec)
                ohlc = ohlc.dropna(subset=["Open", "High", "Low", "Close"])
            ohlc = ohlc.tail(max_bars)
            if ohlc.empty:
                continue

            xs = np.arange(len(ohlc))
            opens = ohlc["Open"].to_numpy(dtype=float)
            highs = ohlc["High"].to_numpy(dtype=float)
            lows = ohlc["Low"].to_numpy(dtype=float)
            closes = ohlc["Close"].to_numpy(dtype=float)
            has_vol = "Volume" in ohlc.columns

            fig = Figure(figsize=(10, 6))
            FigureCanvasAgg(fig)
            if has_vol:
                gs = fig.add_gridspec(2, 1, height_ratios=[3, 1], hspace=0.08)
                ax = fig.add_subplot(gs[0])
                ax_vol = fig.add_subplot(gs[1], sharex=ax)
            else:
                ax = fig.add_subplot(111)
                ax_vol = None

            # Taiwan market convention: red = up/flat, green = down
            up = closes >= opens
            colors = np.where(up, "#dc2626", "#16a34a")
            ax.vlines(xs, lows, highs, color=colors, linewidth=1.0, zorder=2)
            body_bottom = np.minimum(opens, closes)
            body_height = np.maximum(np.abs(closes - opens), np.maximum((highs - lows) * 0.02, 1e-4))
            ax.bar(xs, body_height, bottom=body_bottom, width=0.62, color=colors, edgecolor=colors, linewidth=0.6, zorder=3)

            if len(ohlc) >= 5:
                ma5 = ohlc["Close"].rolling(5).mean().to_numpy(dtype=float)
                ax.plot(xs, ma5, color="#f59e0b", linewidth=1.2, label="MA5", zorder=4)
            if len(ohlc) >= 20:
                ma20 = ohlc["Close"].rolling(20).mean().to_numpy(dtype=float)
                ax.plot(xs, ma20, color="#2563eb", linewidth=1.2, label="MA20", zorder=4)

            ax.set_title(f"{stock_code} {label}（紅漲綠跌｜最新 {closes[-1]:,.2f}）")
            ax.set_ylabel("價格")
            ax.grid(True, linestyle="--", alpha=0.4)
            if ax.get_legend_handles_labels()[0]:
                ax.legend(loc="upper left", fontsize=8)

            date_labels = [d.strftime("%m/%d") if resample_rule != "ME" else d.strftime("%y/%m") for d in ohlc.index]
            step = max(1, len(xs) // 7)
            tick_pos = xs[::step]
            tick_labels = [date_labels[i] for i in tick_pos]

            if ax_vol is not None:
                vols = ohlc["Volume"].fillna(0).to_numpy(dtype=float)
                ax_vol.bar(xs, vols, width=0.62, color=colors, alpha=0.65)
                ax_vol.set_ylabel("成交量")
                ax_vol.grid(True, linestyle="--", alpha=0.3)
                ax_vol.set_xticks(tick_pos)
                ax_vol.set_xticklabels(tick_labels, rotation=0, fontsize=8)
                ax.tick_params(axis="x", labelbottom=False)
            else:
                ax.set_xticks(tick_pos)
                ax.set_xticklabels(tick_labels, rotation=0, fontsize=8)

            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
            fig.clear()
            buf.seek(0)
            charts.append((label, buf.getvalue()))
        except Exception as e:
            logger.error(f"Error generating chart for {label}: {e}")
    return charts

async def stock_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in stock_info")
        return

    if len(context.args) == 0:
        await msg.reply_text("❌ 請提供股票代碼，例如：/s 2330.TW 或 /s TSLA")
        return

    stock_code = await _resolve_ticker_async(context.args[0])
    processing_msg = await msg.reply_text(f"⏳ 正在載入【{stock_code}】即時行情與 K 線圖...")
    try:
        # Offload blocking yfinance call to thread
        loop = asyncio.get_running_loop()
        
        def fetch_data():
            t = yf.Ticker(stock_code)
            h = t.history(period="6mo")
            if h.empty:
                if ".TW" in stock_code.upper() or ".TWO" in stock_code.upper() or any(c.isdigit() for c in stock_code):
                    from tools.tw_stocker import fetch_tw_stocker_df
                    tw_df = fetch_tw_stocker_df(stock_code)
                    if tw_df is not None and not tw_df.empty:
                        h = tw_df.tail(130).copy()
            i = t.info if not h.empty else {}
            return t, h, i
            
        stock, hist, info = await loop.run_in_executor(None, fetch_data)
        try:
            await processing_msg.delete()
        except Exception:
            pass

        if hist.empty:
            await msg.reply_text(f"⚠️ 無法找到 {stock_code} 的股價數據，請確認股票代碼是否正確。")
            return

        raw_price = info.get("currentPrice")
        current_price = float(raw_price) if raw_price is not None else float(hist["Close"].iloc[-1])
        open_price = float(hist["Open"].iloc[-1])
        close_price = float(hist["Close"].iloc[-1])
        high_price = float(hist["High"].iloc[-1])
        low_price = float(hist["Low"].iloc[-1])
        volume = int(float(hist["Volume"].iloc[-1]))

        card_content = (
            f"現價/收盤: {current_price:>12,.2f}\n"
            f"開盤價:    {open_price:>12,.2f}\n"
            f"最高價:    {high_price:>12,.2f}\n"
            f"最低價:    {low_price:>12,.2f}\n"
            f"成交量:    {volume:>12,}"
        )
        message = format_card(
            title=f"{stock_code} 即時行情",
            pre_content=card_content,
            emoji="📊",
            footer="點擊卡片可複製數值；下方快捷鍵深入分析"
        )

        if is_taiwan_stock(stock_code, context.args[0]):
            row1 = [
                {"text": "📊 SEPA 趨勢分析", "callback_data": cache_prompt(f"/sepa {stock_code}")},
                {"text": "🏢 三大法人籌碼", "callback_data": cache_prompt(f"/chip {stock_code}")},
            ]
            row2 = [
                {"text": "💰 DCF 折現估值", "callback_data": cache_prompt(f"/val {stock_code}")},
                {"text": "🏛️ 券商主力分點", "callback_data": cache_prompt(f"/broker {stock_code}")},
            ]
        else:
            row1 = [
                {"text": "📊 SEPA 趨勢分析", "callback_data": cache_prompt(f"/sepa {stock_code}")},
                {"text": "🗓️ 財報預期簡報", "callback_data": cache_prompt(f"/earn {stock_code}")},
            ]
            row2 = [
                {"text": "💰 DCF 折現估值", "callback_data": cache_prompt(f"/val {stock_code}")},
                {"text": "📈 多因子 Alpha", "callback_data": cache_prompt(f"/ff {stock_code}")},
            ]

        buttons = [
            row1,
            row2,
            [
                {"text": "🧠 TimesFM 5日預測", "callback_data": cache_prompt(f"/tfm {stock_code}")},
                {"text": "🛡️ 大盤風控", "callback_data": cache_prompt("/macro")},
            ],
        ]
        reply_markup = build_inline_keyboard(buttons)
        await safe_reply_formatted(msg, message, reply_markup=reply_markup)

        # Generate Charts in worker thread (non-blocking)
        charts = await loop.run_in_executor(None, generate_stock_charts, stock_code, hist)
        for label, chart_bytes in charts:
            if hasattr(msg, "reply_photo"):
                await msg.reply_photo(photo=chart_bytes, caption=f"📊 {stock_code} {label}")

    except Exception as e:
        logger.error(f"Stock info error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢股價時發生錯誤：{str(e)}")

async def safe_reply_news(update: Any, text: str):
    """Safely reply with 3-tier Markdown/HTML/Plain delivery."""
    msg = _get_target_message(update) or update
    await safe_reply_formatted(msg, text, disable_web_page_preview=True)


def _split_telegram_text(text: str, limit: int = 3900) -> list[str]:
    """Split long tool output without exceeding Telegram's 4096-char limit."""
    if len(text) <= limit:
        return [text]
    chunks = []
    remaining = text
    while len(remaining) > limit:
        split_at = remaining.rfind("\n\n", 0, limit)
        if split_at < limit // 2:
            split_at = remaining.rfind("\n", 0, limit)
        if split_at < limit // 2:
            split_at = limit
        chunks.append(remaining[:split_at].rstrip())
        remaining = remaining[split_at:].lstrip()
    if remaining:
        chunks.append(remaining)
    return chunks


async def safe_reply_analysis(update: Any, text: str):
    """Send analysis in bounded chunks using 3-tier delivery."""
    msg = _get_target_message(update) or update
    await safe_reply_formatted(msg, text, disable_web_page_preview=True)


_get_target_message = get_target_message


def format_sepa_card(res: dict) -> str:
    if not res or not isinstance(res, dict):
        return format_card("SEPA 動能策略分析", "無分析資料", emoji="📈")

    stock_name = res.get("stock", "")
    if "error" in res and not res.get("rules"):
        err = res.get("error", "")
        return f"❌ <b>{html.escape(str(stock_name))} SEPA 分析失敗</b>\n{html.escape(str(err))}"

    stage = res.get("stage") or "未確認"
    template_score = res.get("template_score") or "0/8"
    metrics = res.get("metrics") or {}
    price = metrics.get("price") or 0.0
    ma50 = metrics.get("ma50") or 0.0
    ma150 = metrics.get("ma150") or 0.0
    ma200 = metrics.get("ma200") or 0.0
    low52 = metrics.get("52_week_low") or metrics.get("low52") or 0.0
    high52 = metrics.get("52_week_high") or metrics.get("high52") or 0.0
    atr14 = metrics.get("atr14") or 0.0
    rs_rating = metrics.get("rs_rating") or 0.0
    rel3m = metrics.get("relative_3m_return")
    spy3m = metrics.get("spy_3m_return")

    rules = res.get("rules") or []
    stops = res.get("risk_stops") or {}
    pivot = res.get("pivot_entry") or metrics.get("pivot") or 0.0
    stop7 = stops.get("7_percent_stop") or 0.0
    stop_atr = stops.get("2_atr_stop") or 0.0
    vcp = res.get("vcp") or {}

    card_lines = [
        f"趨勢階段: {stage} (符合度: {template_score})",
        f"最新股價: ${price:,.2f}",
        f"均線系統: MA50 ${ma50:,.2f} | MA150 ${ma150:,.2f} | MA200 ${ma200:,.2f}",
        f"52週區間: 最低 ${low52:,.2f} ~ 最高 ${high52:,.2f}",
    ]
    if rel3m is not None:
        card_lines.append(f"3月報酬 vs SPY: {rel3m}% (SPY: {spy3m}%)")

    card_lines.append("")
    card_lines.append("[關鍵進出場與風險控管]")
    card_lines.append(f"• 突破買點 (Pivot): ${pivot:,.2f}")
    card_lines.append(f"• 7% 硬停損價位:    ${stop7:,.2f}")
    card_lines.append(f"• 2 ATR 停損價位:   ${stop_atr:,.2f}")

    vcp_desc = "符合收縮" if vcp.get("detected") else "未明顯收縮"
    v_ratio = vcp.get("volume_10d_vs_50d")
    v_ratio_str = f" (量比 {v_ratio})" if v_ratio is not None else ""
    card_lines.append(f"• VCP 波動診斷:     {vcp_desc}{v_ratio_str}")

    if rules:
        card_lines.append("")
        card_lines.append("[SEPA 8項檢驗清單]")
        for r in rules:
            status_mark = "[V]" if r.get("passed") else "[X]"
            rule_num = r.get("rule")
            crit = r.get("criterion")
            card_lines.append(f"{status_mark} R{rule_num}: {crit}")

    footer = "Mark Minervini SEPA 成長股動能篩選系統"
    return format_card(
        title=f"{stock_name} SEPA 趨勢與 VCP 分析",
        pre_content="\n".join(card_lines),
        emoji="📊",
        footer=footer
    )


def format_dcf_card(res: dict) -> str:
    if not res or not isinstance(res, dict):
        return format_card("DCF 現金流折現估值", "無估值資料", emoji="💰")

    stock_name = res.get("stock", "")
    if "error" in res and res.get("method") != "relative_revenue_fallback":
        err = res.get("error", "")
        return f"❌ <b>{html.escape(str(stock_name))} DCF 估值失敗</b>\n{html.escape(str(err))}"

    price = res.get("current_price") or 0.0
    if res.get("method") == "relative_revenue_fallback":
        rev = res.get("revenue") or 0.0
        ps = res.get("price_to_sales") or 0.0
        card_lines = [
            f"最新市價: ${price:,.2f}",
            f"年度營收: ${rev/1e9:,.2f}B USD",
            f"市銷率:   {ps:,.2f}x",
        ]
        lim = res.get("limitation") or res.get("error", "")
        return format_card(
            title=f"{stock_name} 估值分析 (相對營收倍數法)",
            pre_content="\n".join(card_lines),
            emoji="💰",
            footer=f"限制說明：{lim}" if lim else ""
        )

    scenarios = res.get("projected_fair_value_per_share") or {}
    mos = res.get("margin_of_safety_at_base")
    mos_text = f"{mos:+,.1f}%" if mos is not None else "N/A"
    wacc = res.get("wacc") or 0.0
    rf = res.get("risk_free_rate") or 0.0
    beta = res.get("beta") or 0.0
    bear = scenarios.get("bear") or 0.0
    base = scenarios.get("base") or 0.0
    bull = scenarios.get("bull") or 0.0

    card_lines = [
        f"當前市價: ${price:,.2f}",
        f"折現率:   WACC {wacc}% (無風險 {rf}%, Beta {beta})",
        "",
        "[情境公允價值預估 (Fair Value)]",
        f"• 保守悲觀 (Bear): ${bear:,.2f}",
        f"• 基準中性 (Base): ${base:,.2f}",
        f"• 樂觀進取 (Bull): ${bull:,.2f}",
        "",
        f"基準安全邊際 (MoS): {mos_text}",
    ]
    footer = "安全邊際為正代表市價低於基準內在價值，具安全保護空間。"
    return format_card(
        title=f"{stock_name} 5年 FCFF 折現估值模型 (DCF)",
        pre_content="\n".join(card_lines),
        emoji="💰",
        footer=footer
    )


def format_earn_card(res: dict) -> str:
    if not res or not isinstance(res, dict):
        return format_card("財報預期與盈餘簡報", "無財報資料", emoji="🗓️")

    stock_name = res.get("stock", "")
    if "error" in res:
        err = res.get("error", "")
        return f"❌ <b>{html.escape(str(stock_name))} 財報簡報失敗</b>\n{html.escape(str(err))}"

    con = res.get("consensus") or {}
    hist = res.get("last_four_quarters") or []
    beat_rate = res.get("beat_rate_last_four")
    next_date = res.get("upcoming_earnings_date") or "即將公布"

    card_lines = [
        f"下次財報預計發布日: {next_date}",
    ]
    if con.get("eps") is not None:
        eps_val = con["eps"]
        card_lines.append(f"市場共識 EPS 預估:  ${eps_val:,.2f}")
    if con.get("revenue") is not None:
        rev = con["revenue"]
        rev_b = rev / 1e9 if rev > 1e6 else rev
        card_lines.append(f"市場共識營收預估:  ${rev_b:,.2f}B")
    if con.get("analyst_target_mean") is not None:
        mean_p = con["analyst_target_mean"]
        low_p = con.get("analyst_target_low", 0)
        high_p = con.get("analyst_target_high", 0)
        card_lines.append(f"分析師目標價均值:  ${mean_p:,.2f} (${low_p:,.2f} ~ ${high_p:,.2f})")
    if beat_rate is not None:
        card_lines.append(f"近四季擊敗預期率:  {beat_rate}%")

    if hist:
        card_lines.append("")
        card_lines.append("[最近季度財報驚喜紀錄]")
        for q in hist:
            d = q.get("date") or "N/A"
            rep_eps = q.get("reported_eps")
            est_eps = q.get("eps_estimate")
            surp = q.get("surprise_percent")
            surp_text = f"{surp:+.1f}%" if surp is not None else "N/A"
            card_lines.append(f"• {d}: EPS ${rep_eps} (預估 ${est_eps}) | 驚喜度 {surp_text}")

    footer = "數據來源：分析師共識預測與歷史財報紀錄"
    return format_card(
        title=f"{stock_name} 財報預期與盈餘驚喜簡報",
        pre_content="\n".join(card_lines),
        emoji="🗓️",
        footer=footer
    )


def format_corr_card(res: dict) -> str:
    if not res or not isinstance(res, dict):
        return format_card("多股相關性分析", "無相關性資料", emoji="🔗")

    if "error" in res:
        err = res.get("error", "")
        return f"❌ <b>多股相關性分析失敗</b>\n{html.escape(str(err))}"

    tickers = res.get("tickers") or []
    obs = res.get("observations") or 0
    matrix = res.get("correlation_matrix") or {}
    betas = res.get("spy_beta") or {}

    card_lines = [
        f"樣本期間: 最近 {obs} 個交易日",
        "",
        "[相關係數矩陣 (Correlation Matrix)]"
    ]
    col_width = 8
    header_str = "標的".ljust(6) + "".join(t.rjust(col_width) for t in tickers)
    card_lines.append(header_str)
    for t1 in tickers:
        row_str = t1.ljust(6) + "".join(
            f"{matrix.get(t1, {}).get(t2, 0):.2f}".rjust(col_width) for t2 in tickers
        )
        card_lines.append(row_str)

    if betas:
        card_lines.append("")
        card_lines.append("[相對於 S&P 500 (SPY) 的市場 Beta]")
        for t, b in betas.items():
            desc = "波動大於大盤" if (b or 0) > 1 else "波動小於大盤"
            card_lines.append(f"• {t}: {b} ({desc})")

    footer = "係數 > 0.7 為高度正相關（同向波動）；< 0.3 具備良好資產分散效益。"
    return format_card(
        title="多股 90 日日報酬相關性與 SPY Beta",
        pre_content="\n".join(card_lines),
        emoji="🔗",
        footer=footer
    )


async def sepa_analysis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in sepa_analysis")
        return

    if not context.args:
        await msg.reply_text("❌ 請提供股票代碼，例如：/sepa TSLA 或 /sepa 1476")
        return
    ticker = await _resolve_ticker_async(context.args[0].strip().split()[0])
    processing_msg = await msg.reply_text(f"⏳ 正在分析 {ticker} 之 SEPA 趨勢與 VCP 型態，請稍候...")
    from tools.stock_analysis import get_sepa_analysis
    loop = asyncio.get_running_loop()
    try:
        res = await loop.run_in_executor(None, get_sepa_analysis.invoke, {"ticker": ticker})
        try:
            await processing_msg.delete()
        except Exception:
            pass
        buttons = [
            [
                {"text": "🏢 三大法人籌碼", "callback_data": cache_prompt(f"/chip {ticker}")},
                {"text": "💰 DCF 估值", "callback_data": cache_prompt(f"/val {ticker}")}
            ],
            [
                {"text": "👑 多模型共振選股", "callback_data": cache_prompt("/pick")},
                {"text": "🛡️ 大盤風控", "callback_data": cache_prompt("/macro")}
            ]
        ]
        await safe_reply_formatted(
            msg,
            format_sepa_card(res),
            reply_markup=build_inline_keyboard(buttons)
        )
    except Exception as exc:
        logger.error("SEPA command error: %s", exc)
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ SEPA 分析失敗：{exc}")


async def valuation_analysis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in valuation_analysis")
        return

    if not context.args:
        await msg.reply_text("❌ 請提供股票代碼，例如：/val AAPL 或 /val 1476")
        return
    ticker = await _resolve_ticker_async(context.args[0].strip().split()[0])
    processing_msg = await msg.reply_text(f"⏳ 正在計算 {ticker} 之 DCF 折現估值模型，請稍候...")
    from tools.stock_analysis import get_dcf_valuation
    loop = asyncio.get_running_loop()
    try:
        res = await loop.run_in_executor(None, get_dcf_valuation.invoke, {"ticker": ticker})
        try:
            await processing_msg.delete()
        except Exception:
            pass
        buttons = [
            [
                {"text": "📊 SEPA 趨勢分析", "callback_data": cache_prompt(f"/sepa {ticker}")},
                {"text": "🏢 券商主力分點", "callback_data": cache_prompt(f"/broker {ticker}")}
            ],
            [
                {"text": "📅 財報簡報", "callback_data": cache_prompt(f"/earn {ticker}")},
                {"text": "🛡️ 大盤風控", "callback_data": cache_prompt("/macro")}
            ]
        ]
        await safe_reply_formatted(
            msg,
            format_dcf_card(res),
            reply_markup=build_inline_keyboard(buttons)
        )
    except Exception as exc:
        logger.error("DCF command error: %s", exc)
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ DCF 估值失敗：{exc}")


async def earnings_briefing(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in earnings_briefing")
        return

    if not context.args:
        await msg.reply_text("❌ 請提供股票代碼，例如：/earn NVDA 或 /earn 1476")
        return
    ticker = await _resolve_ticker_async(context.args[0].strip().split()[0])
    processing_msg = await msg.reply_text(f"⏳ 正在整理 {ticker} 之財報預期與盈餘簡報，請稍候...")
    from tools.stock_analysis import get_earnings_briefing
    loop = asyncio.get_running_loop()
    try:
        res = await loop.run_in_executor(None, get_earnings_briefing.invoke, {"ticker": ticker})
        try:
            await processing_msg.delete()
        except Exception:
            pass
        buttons = [
            [
                {"text": "📊 SEPA 趨勢分析", "callback_data": cache_prompt(f"/sepa {ticker}")},
                {"text": "💰 DCF 估值", "callback_data": cache_prompt(f"/val {ticker}")}
            ],
            [
                {"text": "🏢 三大法人籌碼", "callback_data": cache_prompt(f"/chip {ticker}")},
                {"text": "🛡️ 大盤風控", "callback_data": cache_prompt("/macro")}
            ]
        ]
        await safe_reply_formatted(
            msg,
            format_earn_card(res),
            reply_markup=build_inline_keyboard(buttons)
        )
    except Exception as exc:
        logger.error("Earn command error: %s", exc)
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 財報簡報失敗：{exc}")


async def correlation_analysis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in correlation_analysis")
        return

    if len(context.args) < 2 and "," not in "".join(context.args):
        await msg.reply_text("❌ 請提供 2 至 5 個代碼，例如：/corr TSLA,NVDA,AAPL")
        return
    raw_symbols = ",".join(context.args)
    resolved_symbols = await asyncio.gather(
        *[_resolve_ticker_async(s.strip()) for s in raw_symbols.split(",") if s.strip()]
    )
    symbols = ",".join(resolved_symbols)
    processing_msg = await msg.reply_text("⏳ 正在計算多股相關係數與 SPY Beta，請稍候...")
    from tools.stock_analysis import get_correlation_analysis
    loop = asyncio.get_running_loop()
    try:
        res = await loop.run_in_executor(None, get_correlation_analysis.invoke, {"tickers": symbols})
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await safe_reply_formatted(msg, format_corr_card(res))
    except Exception as exc:
        logger.error("Corr command error: %s", exc)
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 相關性分析失敗：{exc}")

def is_taiwan_stock(symbol: str, query: str = "") -> bool:
    s = symbol.upper()
    if s.endswith(".TW") or s.endswith(".TWO"):
        return True
    if re.fullmatch(r"\d{4,6}", s):
        return True
    if any("\u4e00" <= c <= "\u9fff" for c in query):
        tw_keywords = ["台積電", "聯發科", "鴻海", "長榮", "廣達", "富邦金", "國泰金", "台股", "鈊象", "元太", "大立光", "欣興", "技嘉"]
        if any(k in query for k in tw_keywords):
            return True
    return False


async def stock_news(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Unified smart stock news handler (/n).
    Automatically routes Taiwan (2330, 台積電, 2330.TW) vs US/Global (TSLA, 特斯拉, IBM, NVDA).
    """
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in stock_news")
        return

    if not context.args:
        await msg.reply_text("💡 請提供股票代碼或公司名稱，例如：`/n 2330`、`/n 台積電`、`/n TSLA` 或 `/n 特斯拉`", parse_mode="Markdown")
        return

    raw_query = " ".join(context.args).strip()
    processing_msg = await msg.reply_text(f"🔍 正在為您智慧檢索 【{raw_query}】 即時財經新聞...")

    from tools.stock import resolve_ticker
    from tools.news import fetch_2md_news, get_financial_news

    loop = asyncio.get_running_loop()

    def fetch_news():
        resolved = resolve_ticker(raw_query)
        is_tw = is_taiwan_stock(resolved, raw_query)
        
        # 1. 2MD Fast Multi-Endpoint Search
        if is_tw:
            search_query = f"{raw_query} {resolved} 台灣 股票 新聞 財經"
        else:
            search_query = f"{resolved} {raw_query} stock news 財經 新聞"

        items = fetch_2md_news(search_query, limit=5)
        if items:
            return resolved, is_tw, items[:5]

        # 2. Fallbacks
        if is_tw:
            url = f"https://tw.news.yahoo.com/search?p={raw_query}"
            try:
                r = requests.get(url, timeout=6)
                soup = BeautifulSoup(r.text, "html.parser")
                news_links = []
                seen_urls = set()
                for item in soup.find_all("a", href=True):
                    href = item["href"]
                    if href.startswith("/"):
                        full_url = f"https://tw.news.yahoo.com{href}"
                        title = item.get_text(strip=True)
                        if title and full_url not in seen_urls:
                            seen_urls.add(full_url)
                            news_links.append({"title": title, "link": full_url})
                tw_news = [it for it in news_links if "news" in it["link"]][:5]
                if tw_news:
                    return resolved, is_tw, tw_news
            except Exception:
                pass

        # US / General fallback
        tool_res = get_financial_news.invoke({"ticker": resolved})
        return resolved, is_tw, tool_res.get("news", [])[:5]

    try:
        resolved_ticker, is_tw, news_list = await loop.run_in_executor(None, fetch_news)
        try:
            await processing_msg.delete()
        except Exception:
            pass

        if not news_list:
            await msg.reply_text(f"⚠️ 找不到 【{raw_query}】 的相關新聞。")
            return

        market_label = "台股" if is_tw else "美股/全球"
        display_name = f"{raw_query} ({resolved_ticker})" if raw_query.upper() != resolved_ticker.upper() else resolved_ticker
        reply_text = f"📰 **【{display_name}】{market_label}即時財經新聞**：\n━━━━━━━━━━━━━━━━━━━━\n"
        
        for idx, item in enumerate(news_list[:5]):
            title = item.get("title", "新聞連結").replace("[", "(").replace("]", ")")
            link = item.get("link") or item.get("url") or "#"
            desc = item.get("description", "").strip()

            reply_text += f"{idx+1}. [{title}]({link})\n"
            if desc and len(desc) > 10:
                short_desc = desc[:120] + "..." if len(desc) > 120 else desc
                reply_text += f"   _{short_desc}_\n\n"
            else:
                reply_text += "\n"

        await safe_reply_news(update, reply_text)

    except Exception as e:
        logger.error(f"Unified stock news error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢新聞時發生錯誤：{str(e)}")


async def taiwan_stock_news(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Legacy alias: forward /ny to unified smart news /n."""
    await stock_news(update, context)

# Prophet prediction (Simplified - imports inside to avoid overhead if not used)
async def prophet_predict(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in prophet_predict")
        return
    if len(context.args) == 0:
        await msg.reply_text("❌ 請提供股票代碼，例如：/p META 或 /p 2330 或 /p 1476")
        return
    stock_code = await _resolve_ticker_async(context.args[0])
    processing_msg = await msg.reply_text(f"🔮 正在對【{stock_code}】進行 5 日時間序列預測，請稍候...")
    
    loop = asyncio.get_running_loop()
    
    def run_prophet():
        try:
            import pandas as pd
            df = yf.download(stock_code, period="1y", progress=False)
            if df.empty:
                if ".TW" in stock_code.upper() or ".TWO" in stock_code.upper() or any(c.isdigit() for c in stock_code):
                    from tools.tw_stocker import fetch_tw_stocker_df
                    tw_df = fetch_tw_stocker_df(stock_code)
                    if tw_df is not None and not tw_df.empty:
                        df = tw_df.tail(260).copy()
            if df is None or df.empty:
                return None, None
            
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            elif len(df.columns) > 0 and isinstance(df.columns[0], tuple):
                df.columns = [i[0] for i in df.columns]
                
            reset_df = df.reset_index()
            date_col = 'Date' if 'Date' in reset_df.columns else ('Datetime' if 'Datetime' in reset_df.columns else reset_df.columns[0])
            data = reset_df[[date_col, 'Close']].copy()
            data.columns = ['ds', 'y']
            data['ds'] = pd.to_datetime(data['ds'])
            if data['ds'].dt.tz is not None:
                data['ds'] = data['ds'].dt.tz_localize(None)
            data['y'] = pd.to_numeric(data['y'], errors='coerce')
            data = data.dropna(subset=['ds', 'y'])
            if len(data) < 30:
                return None, None
            
            latest_price = float(data['y'].iloc[-1])
            
            from prophet import Prophet
            model = Prophet(daily_seasonality=True)
            model.fit(data)
            future = model.make_future_dataframe(periods=5)
            forecast = model.predict(future)
            
            fig = Figure(figsize=(10, 6))
            FigureCanvasAgg(fig)
            ax = fig.add_subplot(111)
            ax.plot(data['ds'], data['y'], label='實際歷史股價 (Actual)', color='#1f77b4')
            ax.plot(forecast['ds'], forecast['yhat'], label='Prophet 預測 (Predicted)', color='#ff7f0e', linestyle='--')
            ax.fill_between(forecast['ds'], forecast['yhat_lower'], forecast['yhat_upper'], color='#ff7f0e', alpha=0.2, label='信賴區間 (Confidence Interval)')
            ax.set_title(f'{stock_code} 5-Day Price Prediction (Prophet)')
            ax.legend()
            ax.grid(True, linestyle="--", alpha=0.7)

            buf = io.BytesIO()
            fig.savefig(buf, format="png", bbox_inches="tight")
            fig.clear()
            buf.seek(0)
            
            # Format clean table
            last_5 = forecast.tail(5)
            table_lines = [
                f"基準最新價格: ${latest_price:,.2f}",
                "",
                "預測日期      預測價格    樂觀上限    保守下限   預期幅度",
                "------------------------------------------------"
            ]
            for _, row in last_5.iterrows():
                dt_str = row['ds'].strftime('%Y-%m-%d')
                yhat = row['yhat']
                y_lower = row['yhat_lower']
                y_upper = row['yhat_upper']
                pct_change = ((yhat - latest_price) / latest_price) * 100
                sign = "+" if pct_change > 0 else ""
                table_lines.append(
                    f"{dt_str}  ${yhat:>8,.2f}  ${y_upper:>8,.2f}  ${y_lower:>8,.2f}  {sign}{pct_change:>5.2f}%"
                )
            footer = "Prophet 時序預測基於歷史週期性與趨勢外推，不代表實際交易保證。"
            forecast_html = format_card(
                title=f"{stock_code} Facebook Prophet 5 日價格預測",
                pre_content="\n".join(table_lines),
                emoji="🔮",
                footer=footer
            )
            return forecast_html, buf.getvalue()
        except Exception as e:
            logger.error(f"Prophet error: {e}")
            return None, None

    try:
        forecast_text, chart_bytes = await loop.run_in_executor(None, run_prophet)
        try:
            await processing_msg.delete()
        except Exception:
            pass
        
        if chart_bytes and forecast_text:
            await msg.reply_photo(photo=chart_bytes, caption=f"📊 {stock_code} 5 Day Forecast")
            await safe_reply_formatted(msg, forecast_text)
        else:
             await msg.reply_text(f"❌ 無法取得【{stock_code}】足夠的歷史價格數據以進行 Prophet 預測。")
             
    except Exception as e:
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 預測時發生錯誤：{str(e)}")

# Financial Transmission Chain Analysis (/chain, /trans, /tx)
async def chain_analysis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Analyze financial logic transmission chain for macro/industry events."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in chain_analysis")
        return

    if not context.args or len(context.args) == 0:
        await msg.reply_text("❌ 請提供要分析的事件或主題，例如：/trans 聯準會降息 或 /chain 中東局勢升溫")
        return

    topic = " ".join(context.args)
    if update.effective_chat:
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    processing_msg = await msg.reply_text(f"⛓️ 正在解析【{topic}】的三級金融邏輯傳導鏈與受惠/受害標的，請稍候...")

    from ai_core import process_chat_message
    prompt = (
        f"請針對【{topic}】進行深入的「三級金融邏輯傳導鏈 (Transmission Chain Analysis)」與因果推導分析：\n"
        f"1. 一級直接影響 (利率/匯率/原物料/供需)\n"
        f"2. 二級產業鏈傳導 (成本、毛利、庫存週期)\n"
        f"3. 三級受惠與受害台美股標的 (列出具體代碼如 2330.TW, NVDA 等)\n"
        f"4. 邏輯證偽條件 (什麼情況下此邏輯失效)\n"
        f"5. 繪製標準 Mermaid 流程圖 (使用 ```mermaid\\nflowchart LR\\n``` 且節點文字加雙引號)"
    )

    try:
        thread_id = str(update.effective_chat.id) if update.effective_chat else "default"
        response = await process_chat_message(prompt, thread_id=thread_id)
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await safe_reply_formatted(msg, response)
    except Exception as e:
        logger.error(f"Chain analysis error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 分析傳導鏈時發生錯誤：{str(e)}")

# Real-time Breaking Financial News (/hot)
async def hot_news_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Fetch top breaking news from 財聯社 (cls), 華爾街見聞 (wallstreetcn), 雪球 (xueqiu), or Investing.com."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in hot_news_query")
        return
    raw_source = context.args[0].lower() if context.args else "cls"
    # Friendly alias mapping
    source_map = {
        "cls": "cls",
        "wallstreetcn": "wallstreetcn",
        "wcn": "wallstreetcn",
        "xueqiu": "xueqiu",
        "xq": "xueqiu",
        "investing": "investing",
        "inv": "investing",
        "investing_hk": "investing_hk",
        "inv_hk": "investing_hk",
        "hk": "investing_hk",
        "commodities": "investing_commodities",
        "oil": "investing_commodities",
        "gold": "investing_commodities",
        "investing_commodities": "investing_commodities",
        "bonds": "investing_bonds",
        "bond": "investing_bonds",
        "rates": "investing_bonds",
        "rate": "investing_bonds",
        "investing_bonds": "investing_bonds",
        "forex": "investing_forex",
        "fx": "investing_forex"
    }
    source_id = source_map.get(raw_source, "cls")

    from tools.news import get_hot_financial_news, NEWSNOW_SOURCES
    source_name = NEWSNOW_SOURCES.get(source_id, source_id)
    
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    loop = asyncio.get_running_loop()
    items = await loop.run_in_executor(None, lambda: get_hot_financial_news(source_id=source_id, count=8))
    
    if not items:
        await msg.reply_text(f"⚠️ 目前暫時無法獲取 {source_name} 的即時快訊，請稍後重試。")
        return

    reply_text = f"🔥 **即時重大財經快訊 - {source_name}**\n━━━━━━━━━━━━━━━━━━━━\n"
    for item in items:
        rank = item.get("rank", "")
        title = item.get("title", "")
        url = item.get("url") or item.get("link", "")
        if url:
            reply_text += f"{rank}. [{title}]({url})\n\n"
        else:
            reply_text += f"{rank}. {title}\n\n"
            
    reply_text += "💡 *來源切換：`/hot cls`、`/hot wallstreetcn`、`/hot investing_hk` (繁中焦點)、`/hot commodities` (大宗商品)、`/hot bonds` (美債利率)*"
    
    await safe_reply_formatted(msg, reply_text, disable_web_page_preview=True)

# Fama-French Multi-Factor Analysis (/ff)
async def fama_french_analysis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Run Fama-French multi-factor risk attribution for a ticker."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in fama_french_analysis")
        return

    if len(context.args) == 0:
        await msg.reply_text("❌ 請提供股票代碼，例如：/ff NVDA 或 /ff TSLA")
        return

    ticker = context.args[0].upper().strip()
    if hasattr(update, "effective_chat") and update.effective_chat:
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    processing_msg = await msg.reply_text(f"📐 正在計算【{ticker}】的 Fama-French 多因子模型與超額報酬 Alpha 歸因，請稍候...")

    loop = asyncio.get_running_loop()
    from tools.us_fddk import compute_fama_french_factors
    
    def run_ff():
        return compute_fama_french_factors(ticker)

    try:
        res = await loop.run_in_executor(None, run_ff)
        try:
            await processing_msg.delete()
        except Exception:
            pass

        if "error" in res:
            await msg.reply_text(f"❌ {res['error']}")
            return

        alpha_sign = "+" if res.get("annualized_alpha_pct", 0) > 0 else ""
        card_lines = [
            f"年化超額 (Alpha): {alpha_sign}{res.get('annualized_alpha_pct', 0)}%",
            f"市場因子曝險 (Beta):  {res.get('beta_market', 0)}",
            f"市值因子曝險 (SMB):   {res.get('beta_size_smb', 0)} ({res.get('style_profile', {}).get('size', 'N/A')})",
            f"估值因子曝險 (HML):   {res.get('beta_value_hml', 0)} ({res.get('style_profile', {}).get('value_growth', 'N/A')})",
            f"動能因子曝險 (UMD):   {res.get('beta_momentum_umd', 0)} ({res.get('style_profile', {}).get('momentum', 'N/A')})",
            f"模型解釋力 (Adj R²):  {(res.get('adj_r_squared') or 0) * 100:.1f}% (樣本: {res.get('sample_days', 0)}日)",
        ]
        footer = "Alpha > 0 具超額選股能力；HML < 0 偏成長股；SMB < 0 偏權值股"
        reply_text = format_card(
            title=f"{ticker} Fama-French 多因子風險歸因模型",
            pre_content="\n".join(card_lines),
            emoji="📊",
            footer=footer
        )
        buttons = [
            [
                {"text": f"🏢 {ticker} 三大法人籌碼", "callback_data": cache_prompt(f"/chip {ticker}")},
                {"text": f"📊 {ticker} 即時行情", "callback_data": cache_prompt(f"/s {ticker}")}
            ],
            [
                {"text": "👑 多模型共振選股", "callback_data": cache_prompt("/pick")},
                {"text": "🛡️ 大盤風控", "callback_data": cache_prompt("/macro")}
            ]
        ]
        reply_markup = build_inline_keyboard(buttons)
        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Fama-French handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 計算因子模型時發生錯誤：{str(e)}")


from tools.tw_institutional import get_tw_institutional_analysis

async def institutional_chip_analysis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handler for /chip command.
    Fetches TWSE/TPEX institutional investor breakdown (Foreign, Trust, Dealer),
    streaks (連買/連賣天數), and 5d accumulation.
    """
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in institutional_chip_analysis")
        return

    if not context.args:
        await msg.reply_text("💡 請提供台股代碼，例如：`/chip 2330.TW` 或 `/chip 3293.TWO` 或 `/chip 2603`", parse_mode="Markdown")
        return

    raw_ticker = context.args[0].strip().upper()
    processing_msg = await msg.reply_text(f"⏳ 正在向證交所/櫃買中心取得 {raw_ticker} 三大法人籌碼資料，請稍候...")

    loop = asyncio.get_running_loop()

    def run_chip():
        return get_tw_institutional_analysis.invoke({"ticker": raw_ticker})

    try:
        res = await loop.run_in_executor(None, run_chip)
        try:
            await processing_msg.delete()
        except Exception:
            pass

        if "error" in res:
            await msg.reply_text(f"❌ {res['error']}")
            return

        ld = res.get("latest_day", {})
        f_lots = ld.get("foreign_lots", 0)
        t_lots = ld.get("trust_lots", 0)
        d_lots = ld.get("dealer_lots", 0)
        d_self = ld.get("dealer_self_lots", 0)
        d_hedge = ld.get("dealer_hedge_lots", 0)
        total_lots = ld.get("total_lots", 0)
        f_ratio = ld.get("foreign_ratio")

        streaks = res.get("streaks", {})
        acc5 = res.get("accumulated_5d", {})

        def fmt_lot(val):
            if val is None:
                return "0.0 張"
            sign = "+" if val > 0 else ""
            return f"{sign}{val:,.1f} 張"

        card_lines = [
            f"交易日期: {res['latest_date']} ({res['market']})",
            f"外資法人: {fmt_lot(f_lots)} ({streaks.get('foreign', '持平')})",
            f"投信基金: {fmt_lot(t_lots)} ({streaks.get('trust', '持平')})",
            f"自營總計: {fmt_lot(d_lots)} (自行: {fmt_lot(d_self)} | 避險: {fmt_lot(d_hedge)})",
            f"三大合計: {fmt_lot(total_lots)}",
        ]
        if f_ratio is not None:
            card_lines.append(f"外資持股: {f_ratio:.2f}%")

        card_lines.append("")
        card_lines.append("[近 5 日累計買賣超]")
        card_lines.append(f"• 外資: {fmt_lot(acc5.get('foreign_lots', 0))}")
        card_lines.append(f"• 投信: {fmt_lot(acc5.get('trust_lots', 0))}")
        card_lines.append(f"• 合計: {fmt_lot(acc5.get('total_lots', 0))}")

        card_lines.append("")
        card_lines.append(f"籌碼評估: {res.get('sentiment_evaluation', '中性觀望')}")

        try:
            from tools.stockdata_quant import fetch_broker_summary
            brk = await loop.run_in_executor(None, fetch_broker_summary, res['stock'], 20)
            if brk and (brk.get("top_buyers") or brk.get("top_sellers")):
                card_lines.append("")
                card_lines.append("[近 20 日主力分點 Top 3]")
            if brk and brk.get("top_buyers"):
                b_strs = [f"{b.get('broker_name')} (+{int(round(b.get('total_net') or 0)):,}張)" for b in brk["top_buyers"][:3]]
                card_lines.append(f"買超: {' | '.join(b_strs)}")
            if brk and brk.get("top_sellers"):
                s_strs = [f"{s.get('broker_name')} ({int(round(s.get('total_net') or 0)):,}張)" for s in brk["top_sellers"][:3]]
                card_lines.append(f"賣超: {' | '.join(s_strs)}")
        except Exception:
            pass

        sym = res['stock']
        footer = "資料來源：TWSE/TPEX 每日三大法人買賣超統計"
        card_text = format_card(
            title=f"{sym} 三大法人籌碼日報",
            pre_content="\n".join(card_lines),
            emoji="🏢",
            footer=footer
        )

        buttons = [
            [
                {"text": f"🏢 {sym} 券商主力分點", "callback_data": cache_prompt(f"/broker {sym}")},
                {"text": f"📊 {sym} 即時行情", "callback_data": cache_prompt(f"/s {sym}")}
            ],
            [
                {"text": "👑 多模型共振選股", "callback_data": cache_prompt("/pick")},
                {"text": "🛡️ 大盤風控", "callback_data": cache_prompt("/macro")}
            ]
        ]
        reply_markup = build_inline_keyboard(buttons)
        await safe_reply_formatted(msg, card_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Institutional chip handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢籌碼資料時發生錯誤：{str(e)}")


async def polymarket_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /pm [keyword] command: Polymarket prediction market odds."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in polymarket_query")
        return

    keyword = " ".join(context.args).strip() if context.args else ""
    target_desc = f"（搜尋：`{keyword}`）" if keyword else "（熱門總經合約）"
    processing_msg = await msg.reply_text(
        f"🔮 正在透過 2MD 專屬代理連接 Polymarket 預測市場{target_desc}..."
    )

    try:
        loop = asyncio.get_running_loop()
        from tools.polymarket import fetch_polymarket_markets, format_polymarket_markdown

        markets = await loop.run_in_executor(None, fetch_polymarket_markets, keyword, 5)
        title = f"🔮 **Polymarket 預測市場：{keyword if keyword else '全球總經與利率前瞻'}**"
        reply_text = format_polymarket_markdown(markets, title=title)

        buttons = [
            [
                {"text": "🔮 聯準會利率路徑", "callback_data": cache_prompt("/pm fed")},
                {"text": "🔮 2026 經濟衰退", "callback_data": cache_prompt("/pm recession")}
            ],
            [
                {"text": "🔮 AI 與科技催化劑", "callback_data": cache_prompt("/pm ai")},
                {"text": "⛓️ 利率傳導鏈分析", "callback_data": cache_prompt("/chain 聯準會降息")}
            ]
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(
            msg,
            reply_text,
            reply_markup=reply_markup,
            disable_web_page_preview=True
        )

    except Exception as e:
        logger.error(f"Polymarket handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢 Polymarket 預測市場時發生錯誤：{str(e)}")


async def macro_regime_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /macro or /regime: Market risk regime and portfolio exposure recommendations."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in macro_regime_query")
        return

    market_arg = context.args[0].lower() if context.args else "tw"
    m_display = "台股" if "tw" in market_arg else "美股"
    processing_msg = await msg.reply_text(f"🛡️ 正在運算 {m_display} 宏觀風控制度、均線連動與建議部位曝險...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import fetch_macro_regime, format_macro_regime_markdown

        data = await loop.run_in_executor(None, fetch_macro_regime, market_arg)
        reply_text = format_macro_regime_markdown(data)

        buttons = [
            [
                {"text": "👑 多模型共振選股", "callback_data": cache_prompt("/pick")},
                {"text": "🧠 TimesFM 5日看漲榜", "callback_data": cache_prompt("/tfm top")}
            ],
            [
                {"text": "🗡️ 玄鐵重劍拉回買點", "callback_data": cache_prompt("/xt")},
                {"text": "📅 全球總經與財報日曆", "callback_data": cache_prompt("/cal")}
            ]
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Macro regime handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢大盤風控資料時發生錯誤：{str(e)}")


async def resonance_picks_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /pick or /resonance: Multi-model resonance stock screening."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in resonance_picks_query")
        return

    idx = context.args[0] if context.args else "台灣50"
    processing_msg = await msg.reply_text(f"👑 正在掃描【{idx}】多模型共振焦點（玄鐵 ∩ 籌碼 ∩ LSTM ∩ TimesFM）...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import fetch_resonance_picks, format_resonance_markdown

        picks = await loop.run_in_executor(None, fetch_resonance_picks, idx, 12)
        reply_text = format_resonance_markdown(picks, title=f"👑 **【{idx} 多模型交集共振選股推薦】**")

        buttons = [
            [
                {"text": "🛡️ 大盤風控與部位曝險", "callback_data": cache_prompt("/macro")},
                {"text": "🧠 TimesFM 5日看漲榜", "callback_data": cache_prompt("/tfm top")}
            ],
            [
                {"text": "🗡️ 玄鐵重劍拉回買點", "callback_data": cache_prompt("/xt")},
                {"text": "🔮 Polymarket 全球總經", "callback_data": cache_prompt("/pm top")}
            ]
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Resonance picks handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢共振選股時發生錯誤：{str(e)}")


async def timesfm_predictions_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /tfm or /timesfm: Google TimesFM 3.0 forecasts & Risk/Reward Ratios."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in timesfm_predictions_query")
        return

    raw_action = context.args[0].strip() if context.args else "bullish"
    action = raw_action.lower()
    is_bear = "bear" in action or "跌" in action
    is_mode = action in {"", "bullish", "bearish", "top", "看漲", "看跌", "避險"}
    if (is_mode or is_bear) and len(context.args) >= 2:
        ticker = await _resolve_ticker_async(context.args[1].strip())
    elif is_mode or is_bear:
        ticker = None
    else:
        ticker = await _resolve_ticker_async(raw_action)
    title_act = "看跌避險榜" if is_bear else "5日看漲榜"
    processing_msg = await msg.reply_text(f"🧠 正在載入 Google TimesFM 3.0 時序大模型【{title_act}】...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import fetch_timesfm_predictions, format_timesfm_markdown

        items = await loop.run_in_executor(
            None, fetch_timesfm_predictions, "bearish" if is_bear else "bullish", 10, ticker
        )
        reply_text = format_timesfm_markdown(items, is_bearish=is_bear)

        toggle_btn = (
            {"text": "🧠 切換看跌避險榜", "callback_data": cache_prompt("/tfm bear")}
            if not is_bear
            else {"text": "🧠 切換看漲潛力榜", "callback_data": cache_prompt("/tfm top")}
        )
        buttons = [
            [
                toggle_btn,
                {"text": "👑 多模型共振選股", "callback_data": cache_prompt("/pick")}
            ],
            [
                {"text": "🛡️ 大盤風控與部位曝險", "callback_data": cache_prompt("/macro")},
                {"text": "🗡️ 玄鐵重劍波段買點", "callback_data": cache_prompt("/xt")}
            ]
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"TimesFM handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢 TimesFM 預測時發生錯誤：{str(e)}")


async def xuantie_pullback_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /xt or /xuantie: Xuantie Heavy Sword MA60/120 pullback swing signals."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in xuantie_pullback_query")
        return

    idx = context.args[0] if context.args else "台灣50"
    processing_msg = await msg.reply_text(f"🗡️ 正在掃描【{idx}】玄鐵重劍 MA60/120 均線波段回踩買點...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import fetch_xuantie_pullbacks, format_xuantie_markdown

        items = await loop.run_in_executor(None, fetch_xuantie_pullbacks, idx, 10)
        reply_text = format_xuantie_markdown(items)

        buttons = [
            [
                {"text": "👑 多模型共振選股", "callback_data": cache_prompt("/pick")},
                {"text": "🧠 TimesFM 5日看漲榜", "callback_data": cache_prompt("/tfm top")}
            ],
            [
                {"text": "🛡️ 大盤風控與部位曝險", "callback_data": cache_prompt("/macro")},
                {"text": "📐 SEPA 突破分析 (TSLA)", "callback_data": cache_prompt("/sepa TSLA")}
            ]
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Xuantie handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢玄鐵重劍買點時發生錯誤：{str(e)}")


async def broker_trades_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /broker <ticker>: Top 10 buyer and seller broker branches."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in broker_trades_query")
        return

    if not context.args:
        await msg.reply_text("❌ 請提供股票代碼，例如：`/broker 2330.TW` 或 `/broker 2454`", parse_mode="Markdown")
        return

    ticker = await _resolve_ticker_async(context.args[0].strip())
    processing_msg = await msg.reply_text(f"🏢 正在查詢【{ticker}】近 20 日券商主力關鍵分點進出明細...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import fetch_broker_summary, format_broker_summary_markdown

        data = await loop.run_in_executor(None, fetch_broker_summary, ticker, 20)
        reply_text = format_broker_summary_markdown(data)

        buttons = [
            [
                {"text": f"🏢 {ticker} 三大法人籌碼", "callback_data": cache_prompt(f"/chip {ticker}")},
                {"text": f"📊 {ticker} 即時行情", "callback_data": cache_prompt(f"/s {ticker}")}
            ],
            [
                {"text": "👑 多模型共振選股", "callback_data": cache_prompt("/pick")},
                {"text": "🛡️ 大盤風控", "callback_data": cache_prompt("/macro")}
            ]
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Broker trades handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢券商分點時發生錯誤：{str(e)}")


async def calendar_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /cal [all|earn|econ|fed|comm]: Investing structural calendars."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in calendar_query")
        return

    cat = context.args[0].lower() if context.args else "all"
    processing_msg = await msg.reply_text(f"📅 正在同步全球總經指標、美股重磅財報與 CME 利率日曆...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import fetch_calendar_data, format_calendar_markdown

        data = await loop.run_in_executor(None, fetch_calendar_data, cat)
        reply_text = format_calendar_markdown(data, cat=cat)

        buttons = [
            [
                {"text": "💼 法說會暨財報行事曆", "callback_data": cache_prompt("/cal earn")},
                {"text": "🌐 全球總經行事曆", "callback_data": cache_prompt("/cal econ")}
            ],
            [
                {"text": "🏦 CME 官方利率期貨", "callback_data": cache_prompt("/cal fed")},
                {"text": "🪙 大宗商品週期行情", "callback_data": cache_prompt("/cal comm")}
            ],
            [
                {"text": "🛡️ 大盤風控與部位曝險", "callback_data": cache_prompt("/macro")},
                {"text": "👑 多模型共振選股", "callback_data": cache_prompt("/pick")}
            ]
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Calendar handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢行事曆資料時發生錯誤：{str(e)}")


async def industry_chain_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /chain or /industry [theme]: AI Industry Value Chain graph topology."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in industry_chain_query")
        return

    raw_theme = " ".join(context.args).strip() if context.args else "ALL"

    # Check if this is a macro transmission chain topic (e.g. "降息", "地緣政治", "關稅")
    macro_transmission_keywords = ["降息", "升息", "地緣", "關稅", "戰爭", "通膨", "非農", "衰退"]
    if any(k in raw_theme for k in macro_transmission_keywords):
        return await chain_analysis(update, context)

    from tools.stockdata_quant import (
        resolve_industry_theme,
        fetch_industry_chain_graph,
        format_industry_chain_markdown,
    )

    canonical_theme = resolve_industry_theme(raw_theme)
    processing_msg = await msg.reply_text(f"⛓️ 正在解析【{canonical_theme}】AI 產業價值鏈拓撲圖譜與上下游核心標的...")

    try:
        loop = asyncio.get_running_loop()
        data = await loop.run_in_executor(None, fetch_industry_chain_graph, canonical_theme)
        reply_text = format_industry_chain_markdown(data)

        buttons = [
            [
                {"text": "⚡ CPO光互連", "callback_data": cache_prompt("/chain cpo")},
                {"text": "📦 CoWoS封裝", "callback_data": cache_prompt("/chain cowos")},
            ],
            [
                {"text": "❄️ 散熱液冷", "callback_data": cache_prompt("/chain cooling")},
                {"text": "💻 AI晶片算力", "callback_data": cache_prompt("/chain chip")},
            ],
            [
                {"text": "🖥️ 伺服器ODM", "callback_data": cache_prompt("/chain server")},
                {"text": "🤖 機器人", "callback_data": cache_prompt("/chain robot")},
            ],
            [
                {"text": "💾 HBM存儲", "callback_data": cache_prompt("/chain hbm")},
                {"text": "🌐 全部主題總覽", "callback_data": cache_prompt("/chain all")},
            ],
            [
                {"text": "👑 多模型共振", "callback_data": cache_prompt("/pick")},
                {"text": "🏆 三模型看漲", "callback_data": cache_prompt("/tribull")},
            ],
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Industry chain handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢產業鏈圖譜時發生錯誤：{str(e)}")


async def tri_bullish_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /tribull or /tribullish: 3 Foundation Models (TimesFM ∩ Timestral ∩ MOIRAI-2) consensus."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in tri_bullish_query")
        return

    limit = 10
    if context.args:
        try:
            limit = int(context.args[0])
        except ValueError:
            pass

    processing_msg = await msg.reply_text("🏆 正在掃描三大時序模型（TimesFM ∩ Timestral ∩ MOIRAI-2）同步看漲焦點名單...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import (
            fetch_tri_bullish_predictions,
            format_tri_bullish_markdown,
        )

        items = await loop.run_in_executor(None, fetch_tri_bullish_predictions, limit)
        reply_text = format_tri_bullish_markdown(items)

        buttons = [
            [
                {"text": "👑 四重共振選股", "callback_data": cache_prompt("/pick")},
                {"text": "🧠 TimesFM 5日看漲榜", "callback_data": cache_prompt("/tfm top")},
            ],
            [
                {"text": "🛡️ 大盤風控與曝險", "callback_data": cache_prompt("/macro")},
                {"text": "⛓️ AI 產業鏈圖譜", "callback_data": cache_prompt("/chain")},
            ],
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Tri-bullish query handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢三模型看漲名單時發生錯誤：{str(e)}")


async def discovery_signals_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /discovery or /frontier: Academic breakthrough discovery radar signals & candidates."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in discovery_signals_query")
        return

    processing_msg = await msg.reply_text("🛰️ 正在檢索前沿學術論文瓶頸突破與台美股映射受惠標的...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import (
            fetch_discovery_signals,
            fetch_discovery_candidates,
            format_discovery_markdown,
        )

        def _fetch():
            sig = fetch_discovery_signals(6)
            cand = fetch_discovery_candidates(8)
            return {"signals": sig, "candidates": cand}

        data = await loop.run_in_executor(None, _fetch)
        reply_text = format_discovery_markdown(data)

        buttons = [
            [
                {"text": "⛓️ AI 產業鏈圖譜", "callback_data": cache_prompt("/chain")},
                {"text": "🔥 重大即時快訊", "callback_data": cache_prompt("/hot")},
            ],
            [
                {"text": "👑 多模型共振選股", "callback_data": cache_prompt("/pick")},
                {"text": "🏆 三模型看漲焦點", "callback_data": cache_prompt("/tribull")},
            ],
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Discovery signals handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢前沿技術雷達時發生錯誤：{str(e)}")


async def portfolio_risk_xray_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /xray or /risk [ticker1,ticker2,...]: Multi-market portfolio risk X-ray analysis."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in portfolio_risk_xray_query")
        return

    raw_input = " ".join(context.args).strip() if context.args else ""
    if not raw_input:
        tickers = ["2330.TW", "NVDA", "2317.TW"]
        notice_prefix = "💡 <i>(未指定標的，預設執行範例組合：<code>2330.TW, NVDA, 2317.TW</code>)</i>\n\n"
    else:
        split_raw = re.split(r"[,;\s]+", raw_input)
        tickers = [t.strip().upper() for t in split_raw if t.strip()]
        notice_prefix = ""

    processing_msg = await msg.reply_text(f"🩻 正在運算投資組合【{', '.join(tickers)}】風險 X 光片與歐拉風險貢獻 (Euler PCV%)...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import (
            fetch_portfolio_risk_xray,
            format_portfolio_risk_xray_markdown,
        )

        data = await loop.run_in_executor(None, fetch_portfolio_risk_xray, tickers, 60)
        card_text = format_portfolio_risk_xray_markdown(data)
        reply_text = f"{notice_prefix}{card_text}" if notice_prefix else card_text

        buttons = [
            [
                {"text": "⚖️ ADMM 權重最佳化", "callback_data": cache_prompt(f"/optimize {','.join(tickers[:5])}")},
                {"text": "📊 多股相關係數", "callback_data": cache_prompt(f"/corr {','.join(tickers[:3])}")},
            ],
            [
                {"text": "🛡️ 大盤風控與曝險", "callback_data": cache_prompt("/macro")},
                {"text": "👑 多模型共振選股", "callback_data": cache_prompt("/pick")},
            ],
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Portfolio risk xray handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 計算投資組合風險 X 光片時發生錯誤：{str(e)}")


async def stock_history_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /history or /thist [ticker]: Stock historical predictions & institutional chip trajectory."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in stock_history_query")
        return

    raw_ticker = context.args[0].strip().upper() if context.args else "2330.TW"
    ticker = await _resolve_ticker_async(raw_ticker)

    processing_msg = await msg.reply_text(f"📈 正在載入【{ticker}】歷史量化預測軌跡與法人買賣超...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import (
            fetch_stock_history_trajectory,
            format_stock_history_markdown,
        )

        data = await loop.run_in_executor(None, fetch_stock_history_trajectory, ticker, 10)
        reply_text = format_stock_history_markdown(data)

        buttons = [
            [
                {"text": f"📊 即時行情與K線", "callback_data": cache_prompt(f"/s {ticker}")},
                {"text": f"🧠 TimesFM預測", "callback_data": cache_prompt(f"/tfm {ticker}")},
            ],
            [
                {"text": f"🏛️ 主力分點籌碼", "callback_data": cache_prompt(f"/broker {ticker}")},
                {"text": f"🚢 三大法人連買", "callback_data": cache_prompt(f"/chip {ticker}")},
            ],
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Stock history query handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢個股歷史預測軌跡時發生錯誤：{str(e)}")


async def canary_health_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /canary: Upstream data sources latency & probe health status."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in canary_health_query")
        return

    processing_msg = await msg.reply_text("🐤 正在巡檢 8 大上游核心資料源探針狀態與延遲...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import (
            fetch_canary_health,
            format_canary_health_markdown,
        )

        data = await loop.run_in_executor(None, fetch_canary_health)
        reply_text = format_canary_health_markdown(data)

        buttons = [
            [
                {"text": "🛡️ 大盤風控與曝險", "callback_data": cache_prompt("/macro")},
                {"text": "📅 全球總經行事曆", "callback_data": cache_prompt("/cal")},
            ],
            [
                {"text": "👑 多模型共振選股", "callback_data": cache_prompt("/pick")},
                {"text": "🔥 重大財經快訊", "callback_data": cache_prompt("/hot")},
            ],
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Canary health query handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢資料源健康度時發生錯誤：{str(e)}")


async def podcast_intel_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /podcast or /pod: Top finance & tech podcast intel and takeaways."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in podcast_intel_query")
        return

    processing_msg = await msg.reply_text("🎙️ 正在同步頂級科技與財經 Podcast 話題熱榜與最新單集...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import (
            fetch_podcast_intel,
            format_podcast_intel_markdown,
        )

        data = await loop.run_in_executor(None, fetch_podcast_intel, 8)
        reply_text = format_podcast_intel_markdown(data)

        buttons = [
            [
                {"text": "🔥 即時重大快訊", "callback_data": cache_prompt("/hot")},
                {"text": "🛰️ 前沿技術雷達", "callback_data": cache_prompt("/discovery")},
            ],
            [
                {"text": "⛓️ AI 產業鏈圖譜", "callback_data": cache_prompt("/chain")},
                {"text": "👑 多模型共振選股", "callback_data": cache_prompt("/pick")},
            ],
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Podcast intel query handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢 Podcast 情報時發生錯誤：{str(e)}")


async def watchlist_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /watchlist or /wl: DuckDB cloud watchlist and cross-model predictions."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in watchlist_query")
        return

    processing_msg = await msg.reply_text("⭐ 正在讀取 DuckDB 雲端自選股清單與跨模型潛力...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import (
            fetch_watchlist,
            format_watchlist_markdown,
        )

        data = await loop.run_in_executor(None, fetch_watchlist)
        reply_text = format_watchlist_markdown(data)

        buttons = [
            [
                {"text": "👑 多模型共振選股", "callback_data": cache_prompt("/pick")},
                {"text": "🏆 三模型看漲焦點", "callback_data": cache_prompt("/tribull")},
            ],
            [
                {"text": "🛡️ 大盤風控與曝險", "callback_data": cache_prompt("/macro")},
                {"text": "🧠 TimesFM 5日看漲榜", "callback_data": cache_prompt("/tfm top")},
            ],
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Watchlist query handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 查詢自選股清單時發生錯誤：{str(e)}")


async def optimize_weights_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /optimize or /opt [ticker1,ticker2,...]: ADMM portfolio weight optimization."""
    msg = _get_target_message(update)
    if not msg:
        logger.warning("No message target in optimize_weights_query")
        return

    raw_input = " ".join(context.args).strip() if context.args else ""
    if not raw_input:
        tickers = ["2330.TW", "NVDA", "2317.TW"]
        notice_prefix = "💡 <i>(未指定標的，預設運算範例組合：<code>2330.TW, NVDA, 2317.TW</code>)</i>\n\n"
    else:
        split_raw = re.split(r"[,;\s]+", raw_input)
        tickers = [t.strip().upper() for t in split_raw if t.strip()]
        notice_prefix = ""

    processing_msg = await msg.reply_text(f"⚖️ 正在計算【{', '.join(tickers)}】ADMM 非對稱換手率最佳化權重...")

    try:
        loop = asyncio.get_running_loop()
        from tools.stockdata_quant import (
            fetch_optimize_weights,
            format_optimize_weights_markdown,
        )

        data = await loop.run_in_executor(None, fetch_optimize_weights, tickers, 60)
        card_text = format_optimize_weights_markdown(data)
        reply_text = f"{notice_prefix}{card_text}" if notice_prefix else card_text

        buttons = [
            [
                {"text": "🩻 組合風險 X 光片", "callback_data": cache_prompt(f"/xray {','.join(tickers[:5])}")},
                {"text": "📊 多股相關係數", "callback_data": cache_prompt(f"/corr {','.join(tickers[:3])}")},
            ],
            [
                {"text": "🛡️ 大盤風控與曝險", "callback_data": cache_prompt("/macro")},
                {"text": "⭐ 雲端自選股", "callback_data": cache_prompt("/watchlist")},
            ],
        ]
        reply_markup = build_inline_keyboard(buttons)

        try:
            await processing_msg.delete()
        except Exception:
            pass

        await safe_reply_formatted(msg, reply_text, reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Optimize weights handler error: {e}")
        try:
            await processing_msg.delete()
        except Exception:
            pass
        await msg.reply_text(f"❌ 計算 ADMM 權重最佳化時發生錯誤：{str(e)}")



