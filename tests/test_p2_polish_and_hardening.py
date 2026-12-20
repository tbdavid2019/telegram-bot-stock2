"""Regression tests for v2.25.0 UX polish, OHLC charts, cache/file hardening, and cleanup."""

import asyncio
import contextlib
import io
import sys
import unittest
import zipfile
from unittest.mock import MagicMock, patch


@contextlib.contextmanager
def _temp_missing_mocks(names):
    """Temporarily inject MagicMocks only for missing modules without rolling back real C-extensions."""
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


class P2PolishAndHardeningTests(unittest.TestCase):
    def test_sanitize_markdown_preserves_url_underscores(self):
        from tools.telegram_formatter import sanitize_telegram_markdown

        src = "查看 [報告](https://example.com/my_report_2026) 與 2330_TW 數據"
        out = sanitize_telegram_markdown(src)
        self.assertIn("https://example.com/my_report_2026", out)
        self.assertIn(r"2330\_TW", out)

    def test_ttl_cache_max_stale_seconds(self):
        import time
        from tools.cache_util import TTLCache

        cache = TTLCache(default_ttl=0.01, max_size=2)
        cache.set("a", 1)
        cache.set("b", 2)
        cache.set("a", 3)  # updating existing key should not evict "b"
        self.assertEqual(cache.get_stale("b"), 2)
        time.sleep(0.05)
        self.assertIsNone(cache.get_stale("a", max_stale_seconds=0.01))
        self.assertEqual(cache.get_stale("a", max_stale_seconds=10.0), 3)

    def test_file_intel_blocks_xlsm_and_oversized_zip(self):
        with _temp_missing_mocks(("pypdf", "xlrd", "magika")):
            sys.modules.pop("tools.file_intel", None)
            from tools import file_intel

            ok, reason = file_intel.check_file_safety(
                {"label": "xlsx", "group": "document", "mime_type": "", "score": 0.9},
                "macro.xlsm",
            )
            self.assertFalse(ok)
            self.assertTrue(reason)

            # Build zip with > _MAX_XLSX_ENTRIES entries
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                for i in range(file_intel._MAX_XLSX_ENTRIES + 5):
                    zf.writestr(f"e{i}.xml", b"x")
            res = file_intel.extract_excel_content(buf.getvalue())
            self.assertFalse(res["success"])

    def test_tw_tenders_format_currency_distinguishes_none_and_zero(self):
        from tools import tw_tenders

        self.assertEqual(tw_tenders._format_currency(None), "未公開")
        self.assertEqual(tw_tenders._format_currency(0), "0 元")
        self.assertIn("億元", tw_tenders._format_currency(250_000_000))

    def test_generate_stock_charts_renders_ohlc_pngs(self):
        import numpy as np
        import pandas as pd

        with _temp_missing_mocks(("telegram", "telegram.ext", "yfinance", "bs4")):
            sys.modules.pop("handlers.stock_cmds", None)
            from handlers import stock_cmds

            idx = pd.date_range("2026-07-01", periods=60, freq="B")
            base = np.linspace(100, 130, len(idx))
            df = pd.DataFrame(
                {
                    "Open": base - 1.0,
                    "High": base + 2.5,
                    "Low": base - 2.0,
                    "Close": base + 0.5,
                    "Volume": np.full(len(idx), 10000),
                },
                index=idx,
            )
            charts = stock_cmds.generate_stock_charts("2330.TW", df)
            self.assertEqual([lbl for lbl, _ in charts], ["日K線", "週K線", "月K線"])
            for _, png_bytes in charts:
                self.assertTrue(png_bytes.startswith(b"\x89PNG"))

    def test_clear_context_removes_session_timestamp(self):
        with _temp_missing_mocks((
            "langgraph",
            "langgraph.graph",
            "langgraph.graph.message",
            "langgraph.prebuilt",
            "langgraph.checkpoint",
            "langgraph.checkpoint.memory",
            "langchain_core",
            "langchain_core.messages",
            "langchain_core.tools",
            "langchain_openai",
            "pypdf",
            "xlrd",
            "magika",
        )):
            sys.modules.pop("ai_core", None)
            import ai_core

            ai_core.session_last_active["t1"] = 123
            fake_mem = MagicMock()
            fake_mem.delete_thread = MagicMock()
            with patch.object(ai_core, "valid_memory", fake_mem):
                asyncio.run(ai_core.clear_context("t1"))
            fake_mem.delete_thread.assert_called_once_with("t1")
            self.assertNotIn("t1", ai_core.session_last_active)

    def test_polymarket_tool_accepts_topic_keyword_query_aliases(self):
        from tools import polymarket

        seen = []

        def fake_fetch(keyword="", limit=5):
            seen.append(keyword)
            return []

        with patch.object(polymarket, "fetch_polymarket_markets", side_effect=fake_fetch):
            for kw_arg in (
                {"keyword_or_topic": "fed"},
                {"topic": "recession"},
                {"keyword": "tariffs"},
                {"query": "inflation"},
            ):
                res = polymarket.get_polymarket_predictions.invoke(kw_arg)
                self.assertEqual(res["keyword"], next(iter(kw_arg.values())))
        self.assertEqual(seen, ["fed", "recession", "tariffs", "inflation"])


if __name__ == "__main__":
    unittest.main()
