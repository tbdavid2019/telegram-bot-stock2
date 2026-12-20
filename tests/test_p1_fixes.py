"""Regression tests for P1 functional bug fixes, UX safety, and cache invalidation."""

import contextlib
import sys
import unittest
from unittest.mock import MagicMock, patch


@contextlib.contextmanager
def _temp_missing_mocks(names):
    added = []
    for mod_name in names:
        if mod_name not in sys.modules:
            try:
                __import__(mod_name)
            except (ImportError, ModuleNotFoundError):
                sys.modules[mod_name] = MagicMock()
                added.append(mod_name)
    try:
        yield
    finally:
        for mod_name in added:
            sys.modules.pop(mod_name, None)


class P1FixesTests(unittest.TestCase):
    def test_ttl_cache_delete(self):
        from tools.cache_util import TTLCache

        cache = TTLCache(default_ttl=60.0, max_size=10)
        cache.set("k1", {"v": 1})
        self.assertEqual(cache.get("k1"), {"v": 1})
        cache.delete("k1")
        self.assertIsNone(cache.get("k1"))
        cache.delete("missing")  # should not raise

    def test_newsnow_sources_includes_investing_forex(self):
        from tools import news

        self.assertIn("investing_forex", news.NEWSNOW_SOURCES)

    def test_company_network_replaces_two_before_tw(self):
        from tools import stockdata_quant

        captured_paths = []

        def fake_get_json(path, params=None):
            captured_paths.append((path, params))
            return {"success": True, "data": {"ticker": "6488.TWO"}}

        stockdata_quant._company_network_cache.clear()
        with patch.object(stockdata_quant, "_get_json", side_effect=fake_get_json):
            stockdata_quant.fetch_company_network("6488.TWO")

        self.assertTrue(captured_paths)
        self.assertIn("/6488", captured_paths[0][0])
        self.assertNotIn("6488O", captured_paths[0][0])

    def test_macro_formatter_preserves_zero_exposure(self):
        from tools import stockdata_quant

        card = stockdata_quant.format_macro_regime_markdown(
            {"success": True, "requested_market": "US", "macro_exposure_limit": 0.0, "exposure": 0.5}
        )
        self.assertIn("0%", card)

    def test_clef_and_xray_use_shared_post_json(self):
        from tools import stockdata_quant

        stockdata_quant._clef_cache.clear()
        stockdata_quant._risk_xray_cache.clear()
        with patch.object(stockdata_quant, "_get_json", return_value={}), \
             patch.object(stockdata_quant, "_post_json", return_value=(200, {"success": True, "verdict": "HOLD"})) as post_mock:
            res_clef = stockdata_quant.fetch_clef_stock_verdict("NVDA")
            res_xray = stockdata_quant.fetch_portfolio_risk_xray(["NVDA", "2330.TW"])

        self.assertTrue(res_clef.get("success"))
        self.assertTrue(res_xray.get("success"))
        self.assertEqual(post_mock.call_count, 2)

    def test_watchlist_mutation_clears_cache(self):
        from tools import stockdata_quant

        stockdata_quant._watchlist_cache.set("watchlist:all", [{"ticker": "AAPL"}])
        with patch.object(stockdata_quant, "_post_json", return_value=(200, {"ok": True})):
            stockdata_quant.manage_watchlist_item("add", "NVDA")
        self.assertIsNone(stockdata_quant._watchlist_cache.get("watchlist:all"))

    def test_help_cmd_does_not_clear_context(self):
        import asyncio
        from types import SimpleNamespace
        from unittest.mock import AsyncMock

        with _temp_missing_mocks(("telegram", "telegram.ext", "ai_core", "pypdf", "xlrd", "magika")):
            sys.modules.pop("handlers.general", None)
            from handlers import general

            update = SimpleNamespace(
                effective_chat=SimpleNamespace(id=999),
                message=SimpleNamespace(reply_text=AsyncMock()),
            )
            with patch.object(general, "clear_context", AsyncMock()) as clear_mock, \
                 patch.object(general, "ReplyKeyboardMarkup", return_value="KB"), \
                 patch.object(general, "KeyboardButton", side_effect=lambda t: t):
                asyncio.run(general.help_cmd(update, SimpleNamespace()))

            clear_mock.assert_not_called()
            update.message.reply_text.assert_awaited_once()

    def test_safe_reply_formatted_strips_html_in_markdown_fallback(self):
        import asyncio
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        from tools import telegram_formatter

        calls = []

        async def fake_reply_text(text, **kwargs):
            calls.append((text, kwargs.get("parse_mode")))
            if kwargs.get("parse_mode") == "HTML":
                raise RuntimeError("Bad HTML")

        msg = SimpleNamespace(reply_text=AsyncMock(side_effect=fake_reply_text))
        asyncio.run(telegram_formatter.safe_reply_formatted(msg, "<b>Title</b> <pre>123</pre>"))
        self.assertEqual(calls[0][1], "HTML")
        self.assertEqual(calls[1][1], "Markdown")
        self.assertNotIn("<b>", calls[1][0])
        self.assertNotIn("<pre>", calls[1][0])

    def test_watchtower_scope_label_present_in_deploy_scripts(self):
        from pathlib import Path

        root = Path(__file__).parents[1]
        for fname in ("Dockerfile", "deploy.sh", "docker-run.sh", "check_and_update_yfinance.sh"):
            content = (root / fname).read_text(encoding="utf-8")
            self.assertIn("com.centurylinklabs.watchtower.scope", content, msg=f"Missing scope label in {fname}")

    def test_stock_info_switches_buttons_for_tw_vs_us(self):
        import asyncio
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        import numpy as np
        import pandas as pd

        with _temp_missing_mocks(("telegram", "telegram.ext", "yfinance", "bs4")):
            sys.modules.pop("handlers.stock_cmds", None)
            from handlers import stock_cmds

            idx = pd.date_range("2026-10-01", periods=30, freq="B")
            df = pd.DataFrame(
                {
                    "Open": np.full(30, 100.0),
                    "High": np.full(30, 105.0),
                    "Low": np.full(30, 99.0),
                    "Close": np.full(30, 103.0),
                    "Volume": np.full(30, 50000),
                },
                index=idx,
            )

            class _FakeTicker:
                def __init__(self, _sym):
                    self.info = {"currentPrice": 103.0}

                def history(self, period="6mo"):
                    return df

            for raw_arg, resolved, expected_btn, unexpected_btn in (
                ("2330", "2330.TW", "三大法人籌碼", "財報預期簡報"),
                ("NVDA", "NVDA", "財報預期簡報", "三大法人籌碼"),
            ):
                sent_markups = []

                async def _fake_safe_reply(_msg, _text, reply_markup=None, **_kw):
                    sent_markups.append(reply_markup)

                msg = SimpleNamespace(
                    reply_text=AsyncMock(return_value=SimpleNamespace(delete=AsyncMock())),
                    reply_photo=AsyncMock(),
                )
                update = SimpleNamespace(message=msg, effective_message=msg, callback_query=None)
                context = SimpleNamespace(args=[raw_arg])

                with patch.object(stock_cmds, "_resolve_ticker_async", AsyncMock(return_value=resolved)), \
                     patch.object(stock_cmds.yf, "Ticker", _FakeTicker), \
                     patch.object(stock_cmds, "build_inline_keyboard", side_effect=lambda rows: rows), \
                     patch.object(stock_cmds, "safe_reply_formatted", side_effect=_fake_safe_reply), \
                     patch.object(stock_cmds, "generate_stock_charts", return_value=[]):
                    asyncio.run(stock_cmds.stock_info(update, context))

                flat_labels = [btn["text"] for row in sent_markups[0] for btn in row]
                self.assertTrue(any(expected_btn in lbl for lbl in flat_labels), flat_labels)
                self.assertFalse(any(unexpected_btn in lbl for lbl in flat_labels), flat_labels)


if __name__ == "__main__":
    unittest.main()
