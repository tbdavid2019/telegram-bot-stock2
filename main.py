#!/usr/bin/env python
import logging
from logging.handlers import RotatingFileHandler
import asyncio
import sys
from concurrent.futures import ThreadPoolExecutor
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, filters
from config import TELEGRAM_BOT_TOKEN
from handlers.general import (
    start,
    help_cmd,
    new_conversation_handler,
    tools_help,
    default_message_handler,
    document_message_handler,
    callback_prompt_handler,
    reset_commands
)
from handlers.stock_cmds import (
    stock_info,
    stock_news,
    taiwan_stock_news,
    prophet_predict,
    sepa_analysis,
    valuation_analysis,
    earnings_briefing,
    correlation_analysis,
    chain_analysis,
    hot_news_query,
    fama_french_analysis,
    institutional_chip_analysis,
    polymarket_query,
    macro_regime_query,
    resonance_picks_query,
    timesfm_predictions_query,
    xuantie_pullback_query,
    broker_trades_query,
    calendar_query,
    industry_chain_query,
    tri_bullish_query,
    discovery_signals_query,
    portfolio_risk_xray_query,
    stock_history_query,
    canary_health_query,
    podcast_intel_query,
    watchlist_query,
    optimize_weights_query,
)
from handlers.ai_cmds import (
    ai_query,
    ai2_analysis,
    ai2_health,
    backtest_grid,
    backtest_status,
    llm_query,
    round_table_analysis,
)

# Configure Logging (force=True overrides import-time basicConfig in config.py)
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(),
        RotatingFileHandler("bot.log", maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"),
    ],
    force=True,
)
# Suppress httpx/httpcore INFO logs so the Telegram Bot Token in request URLs is never logged
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

def main():
    if not TELEGRAM_BOT_TOKEN:
        logger.critical("TELEGRAM_BOT_TOKEN is not set in environment!")
        sys.exit(1)

    # Preload static stock registries before serving updates so the event loop never stalls on first request
    try:
        from tools.stock import _init_registries
        _init_registries()
    except Exception as reg_exc:
        logger.warning("Failed to preload stock registries at startup: %s", reg_exc)

    # Configure ThreadPoolExecutor for background sync I/O tasks (yfinance, Prophet, scraping)
    executor = ThreadPoolExecutor(max_workers=32)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.set_default_executor(executor)

    # Build Application with non-blocking concurrent updates and post_init hook
    app = (
        ApplicationBuilder()
        .token(TELEGRAM_BOT_TOKEN)
        .concurrent_updates(True)
        .post_init(reset_commands)
        .build()
    )
    
    # Register Handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler(["new", "clear"], new_conversation_handler))
    app.add_handler(CommandHandler(["macro", "regime"], macro_regime_query))
    app.add_handler(CommandHandler(["pick", "resonance"], resonance_picks_query))
    app.add_handler(CommandHandler(["tfm", "timesfm"], timesfm_predictions_query))
    app.add_handler(CommandHandler(["xt", "xuantie"], xuantie_pullback_query))
    app.add_handler(CommandHandler("broker", broker_trades_query))
    app.add_handler(CommandHandler(["cal", "calendar"], calendar_query))
    app.add_handler(CommandHandler(["chain", "industry"], industry_chain_query))
    app.add_handler(CommandHandler(["trans", "transmission", "tx"], chain_analysis))
    app.add_handler(CommandHandler(["tribull", "tribullish"], tri_bullish_query))
    app.add_handler(CommandHandler(["discovery", "frontier"], discovery_signals_query))
    app.add_handler(CommandHandler(["xray", "risk"], portfolio_risk_xray_query))
    app.add_handler(CommandHandler(["optimize", "opt"], optimize_weights_query))
    app.add_handler(CommandHandler(["history", "thist"], stock_history_query))
    app.add_handler(CommandHandler("canary", canary_health_query))
    app.add_handler(CommandHandler(["podcast", "pod"], podcast_intel_query))
    app.add_handler(CommandHandler(["watchlist", "wl"], watchlist_query))
    app.add_handler(CommandHandler("s", stock_info))
    app.add_handler(CommandHandler("n", stock_news))
    app.add_handler(CommandHandler("ny", taiwan_stock_news))
    app.add_handler(CommandHandler("hot", hot_news_query))
    app.add_handler(CommandHandler("pm", polymarket_query))
    app.add_handler(CommandHandler("chip", institutional_chip_analysis))
    app.add_handler(CommandHandler("ff", fama_french_analysis))
    app.add_handler(CommandHandler("p", prophet_predict))
    app.add_handler(CommandHandler("sepa", sepa_analysis))
    app.add_handler(CommandHandler("val", valuation_analysis))
    app.add_handler(CommandHandler("earn", earnings_briefing))
    app.add_handler(CommandHandler("corr", correlation_analysis))
    app.add_handler(CommandHandler("ai", ai_query))
    app.add_handler(CommandHandler("ai2", ai2_analysis))
    app.add_handler(CommandHandler(["roundtable", "round_table"], round_table_analysis))
    app.add_handler(CommandHandler("backtest", backtest_grid))
    app.add_handler(CommandHandler("backtest_status", backtest_status))
    app.add_handler(CommandHandler(["ai2health", "hedgehealth"], ai2_health))
    app.add_handler(CommandHandler("llm", llm_query))
    app.add_handler(CommandHandler("h", tools_help))
    app.add_handler(CommandHandler("help", help_cmd))
    
    # Default handler for non-commands (text)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, default_message_handler))
    
    # Document upload handler (Google Magika file detection & financial parsing)
    app.add_handler(MessageHandler(filters.Document.ALL, document_message_handler))

    # Callback query handler for dynamic follow-up prompt buttons
    app.add_handler(CallbackQueryHandler(callback_prompt_handler))

    logger.info("🚀 Bot started successfully with concurrent_updates=True (non-blocking mode)...")
    app.run_polling()

if __name__ == "__main__":
    main()
