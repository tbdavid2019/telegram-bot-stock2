"""Regression tests for v2.26.0 modularization, tool routing, and minified registries."""

import contextlib
import glob
import json
import sys
import unittest
from unittest.mock import MagicMock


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


class RefactorV226Tests(unittest.TestCase):
    def test_stockdata_reexports_formatters_and_tools(self):
        from tools import stockdata_formatters, stockdata_quant, stockdata_tools

        self.assertIs(stockdata_quant.format_macro_regime_markdown, stockdata_formatters.format_macro_regime_markdown)
        self.assertIs(stockdata_quant.format_resonance_markdown, stockdata_formatters.format_resonance_markdown)
        self.assertIs(stockdata_quant.get_macro_regime_analysis, stockdata_tools.get_macro_regime_analysis)
        self.assertIs(stockdata_quant.manage_watchlist_tool, stockdata_tools.manage_watchlist_tool)

    def test_tool_router_selects_focused_packs(self):
        from tools import tool_router

        fake_names = [n for names in tool_router.TOOL_PACKS.values() for n in names]
        fake_tools = [type("T", (), {"name": n})() for n in fake_names]

        selected_simple, packs_simple = tool_router.select_tools_for_query(fake_tools, "分析 TSLA 基本面")
        self.assertEqual(packs_simple, ("core",))
        self.assertEqual(len(selected_simple), len(tool_router.TOOL_PACKS["core"]))

        _, packs_tender = tool_router.select_tools_for_query(fake_tools, "漢翔標案主要對手是誰？")
        self.assertIn("tobid", packs_tender)

        _, packs_pm = tool_router.select_tools_for_query(fake_tools, "Polymarket 聯準會降息機率")
        self.assertIn("polymarket", packs_pm)

        _, packs_multi = tool_router.select_tools_for_query(fake_tools, "整理巴菲特 13F 並發布到 wiki")
        self.assertIn("smart_money", packs_multi)
        self.assertIn("wiki", packs_multi)

    def test_all_58_agent_tools_are_categorized(self):
        from tools.tool_router import verify_all_tools_categorized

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

            uncategorized = verify_all_tools_categorized(ai_core.main_agent_tools)
            self.assertEqual(uncategorized, [], f"Uncategorized tools found: {uncategorized}")

    def test_stock_registries_are_minified_valid_json(self):
        files = sorted(glob.glob("data/*_registry.json"))
        self.assertEqual(len(files), 7)
        for path in files:
            with open(path, "r", encoding="utf-8") as f:
                raw = f.read()
            self.assertNotIn("\n", raw, f"{path} should be minified single-line JSON")
            parsed = json.loads(raw)
            self.assertIsInstance(parsed, dict)


if __name__ == "__main__":
    unittest.main()
