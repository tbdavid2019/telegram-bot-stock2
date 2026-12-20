import asyncio
import json
import unittest
from types import SimpleNamespace
from unittest import mock

import pandas as pd

from handlers import general as general_handlers
from handlers import stock_cmds
from tools import ai_hedge_fund, stockdata_quant, tw_stocker, tw_tenders


class TwStockerLiveFallbackTests(unittest.TestCase):
    def setUp(self):
        tw_stocker._tw_cache.clear()

    def test_twse_stock_day_parsed_into_taipei_ohlcv(self):
        twse_payload = {
            "stat": "OK",
            "data": [
                ["115/11/16", "52,604,545", "119,305,254,268", "2,340.00", "2,350.00", "2,215.00", "2,215.00", "-135.00", "408,529", ""],
            ],
        }
        mock_resp = SimpleNamespace(status_code=200, json=lambda: twse_payload)
        with mock.patch("tools.tw_stocker.requests.get", return_value=mock_resp) as m_get:
            df = tw_stocker.fetch_tw_stocker_df("2330.TW", months=1)

        self.assertIsInstance(df, pd.DataFrame)
        self.assertEqual(len(df), 1)
        self.assertEqual(float(df["Close"].iloc[-1]), 2215.0)
        self.assertEqual(float(df["Volume"].iloc[-1]), 52604545.0)
        self.assertEqual(float(df["Adj Close"].iloc[-1]), 2215.0)
        self.assertIn("STOCK_DAY", m_get.call_args.args[0])

    def test_tpex_otc_converts_lots_to_shares(self):
        tpex_payload = {
            "tables": [
                {
                    "data": [
                        ["115/11/16", "3,527", "5,451,197", "1,620.00", "1,620.00", "1,515.00", "1,515.00", "-125.00", "14,643"],
                    ]
                }
            ]
        }
        mock_resp = SimpleNamespace(status_code=200, json=lambda: tpex_payload)
        with mock.patch("tools.tw_stocker.requests.get", return_value=mock_resp) as m_get:
            df = tw_stocker.fetch_tw_stocker_df("8299.TWO", months=1)

        self.assertIsNotNone(df)
        self.assertEqual(float(df["Close"].iloc[-1]), 1515.0)
        self.assertEqual(float(df["Volume"].iloc[-1]), 3527000.0)
        self.assertIn("tradingStock", m_get.call_args.args[0])

    def test_falls_back_to_archive_when_live_apis_empty(self):
        csv_text = "Date,Open,High,Low,Close,Volume\n2026-07-15,100,105,99,104,1000\n"
        empty_resp = SimpleNamespace(status_code=200, json=lambda: {"stat": "NO DATA", "tables": []})
        csv_resp = SimpleNamespace(status_code=200, text=csv_text)

        def fake_get(url, **kwargs):
            if "raw.githubusercontent.com" in url:
                return csv_resp
            return empty_resp

        with mock.patch("tools.tw_stocker.requests.get", side_effect=fake_get):
            df = tw_stocker.fetch_tw_stocker_df("2330.TW", months=1)

        self.assertIsNotNone(df)
        self.assertEqual(float(df["Close"].iloc[-1]), 104.0)


class HedgeFundResolveTests(unittest.IsolatedAsyncioTestCase):
    async def test_resolve_stock_single_and_batch_and_registry_status(self):
        client = ai_hedge_fund.HedgeFundAPIClient(base_url="https://hedgeapi.afpicapital.com")
        with mock.patch.object(client, "_request", new=mock.AsyncMock(return_value={"ticker": "2330.TW"})) as m_req:
            res_single = await client.resolve_stock("2330")
            self.assertEqual(res_single["ticker"], "2330.TW")
            m_req.assert_awaited_with("GET", "https://hedgeapi.afpicapital.com/api/stock/resolve", params={"q": "2330"})

            await client.resolve_stock(["2330", "TSLA"])
            m_req.assert_awaited_with(
                "POST",
                "https://hedgeapi.afpicapital.com/api/stock/resolve",
                payload={"tickers": ["2330", "TSLA"]},
            )

            await client.get_registry_status()
            m_req.assert_awaited_with("GET", "https://hedgeapi.afpicapital.com/api/stock/registry/status")


class StockDataUpgradesTests(unittest.TestCase):
    def setUp(self):
        stockdata_quant._moirai_cache.clear()
        stockdata_quant._optimize_cache.clear()
        stockdata_quant._inst_flow_cache.clear()
        stockdata_quant._platform_stats_cache.clear()

    def test_moirai_supports_bearish_and_int_backcompat(self):
        with mock.patch("tools.stockdata_quant._get_json", return_value={"success": True, "data": [{"ticker": "8272.TWO"}]}) as m_get:
            bear = stockdata_quant.fetch_moirai_predictions("bearish", 3)
            self.assertEqual(len(bear), 1)
            self.assertEqual(m_get.call_args.args[0], "/api/v1/predictions/moirai/top-bearish")

            stockdata_quant.fetch_moirai_predictions(4)
            self.assertEqual(m_get.call_args.args[0], "/api/v1/predictions/moirai/top-bullish")

    def test_optimize_weights_formatter_renders_weights(self):
        payload = {
            "status": "ok",
            "solver_status": "converged",
            "iterations": 6,
            "cash_weight": 0.25,
            "one_way_turnover": 0.12,
            "optimal_weights": {"2330.TW": 0.45, "NVDA": 0.30},
        }
        with mock.patch("tools.stockdata_quant._post_json", return_value=(200, payload)):
            data = stockdata_quant.fetch_optimize_weights(["2330.TW", "NVDA"], window=60)
        card = stockdata_quant.format_optimize_weights_markdown(data)
        self.assertIn("45.00%", card)
        self.assertIn("25.0%", card)
        self.assertIn("ADMM", card)

    def test_institutional_and_platform_stats_formatters(self):
        inst_card = stockdata_quant.format_institutional_flow_markdown(
            [{"date": "2026-11-13", "ticker": "0050.TW", "name": "元大台灣50", "foreign_net": 14476000, "trust_net": 5585000, "total_net": 37030000}]
        )
        self.assertIn("0050.TW", inst_card)
        self.assertIn("+37,030張", inst_card)

        stats_card = stockdata_quant.format_platform_stats_markdown(
            {
                "summary": {"total_records": 227336, "distinct_tickers": 1796, "latest_timestamp": "2026-11-17T09:40:29"},
                "models": [{"id": "timesfm", "display_name": "TimesFM (Google)", "version": "3.0"}],
                "tw_calendar_status": {"date": "2026-11-17", "reason": "開盤交易日"},
            }
        )
        self.assertIn("TimesFM (Google) (v3.0)", stats_card)
        self.assertIn("227,336", stats_card)

    def test_alerts_handles_401_gracefully(self):
        with mock.patch("tools.stockdata_quant._request_json", return_value=(401, None)):
            res = stockdata_quant.manage_quant_alerts("list")
        self.assertFalse(res["success"])
        self.assertTrue(res["auth_required"])
        self.assertIn("STOCKDATA_API_KEY", res["message"])

    def test_discovery_formatter_renders_papers(self):
        card = stockdata_quant.format_discovery_markdown(
            {
                "signals": [{"theme_id": "AI", "ticker": "NVDA", "title": "Signal", "sentiment_score": 0.9}],
                "papers": [{"paper_id": "2611.18553v1", "title": "WeightBench Paper"}],
            }
        )
        self.assertIn("2611.18553v1", card)
        self.assertIn("WeightBench Paper", card)


class ToBidUpgradesTests(unittest.TestCase):
    def setUp(self):
        tw_tenders._tender_cache.clear()
        tw_tenders._unit_cache.clear()

    def test_mcp_parses_sse_and_sends_bearer_token(self):
        sse_body = 'event: message\ndata: {"jsonrpc":"2.0","id":1,"result":{"content":[{"text":"{\\"ok\\": true}"}]}}\n'
        fake_resp = mock.MagicMock()
        fake_resp.read.return_value = sse_body.encode("utf-8")
        fake_cm = mock.MagicMock()
        fake_cm.__enter__.return_value = fake_resp

        with mock.patch("tools.tw_tenders._get_tobid_token", return_value="secret-tok"):
            with mock.patch("tools.tw_tenders.urllib.request.urlopen", return_value=fake_cm) as m_open:
                res = tw_tenders._call_tobid_mcp("hot_opportunities", {})

        self.assertEqual(res, {"ok": True})
        req_obj = m_open.call_args.args[0]
        self.assertEqual(req_obj.headers.get("Authorization"), "Bearer secret-tok")

    def test_mcp_detects_auth_required_message(self):
        auth_json = json.dumps({
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"isError": True, "content": [{"text": "Error: 【需要登入】ToBid MCP 自 2026-10-29 起需要登入"}]},
        })
        fake_resp = mock.MagicMock()
        fake_resp.read.return_value = auth_json.encode("utf-8")
        fake_cm = mock.MagicMock()
        fake_cm.__enter__.return_value = fake_resp

        with mock.patch("tools.tw_tenders.urllib.request.urlopen", return_value=fake_cm):
            res = tw_tenders._call_tobid_mcp("vendor_report", {"name": "漢翔航空工業股份有限公司"})

        self.assertTrue(tw_tenders._is_auth_blocked(res))

        with mock.patch("tools.tw_tenders._fetch_vendor_full_profile", return_value=res):
            msg = tw_tenders.get_company_government_tenders.invoke({"ticker_or_company": "2634"})
        self.assertIn("TOBID_API_TOKEN", msg)

    def test_committee_intel_includes_collegial_disclaimer(self):
        with mock.patch("tools.tw_tenders._call_tobid_mcp", return_value={"vendor": "中華電信股份有限公司", "committees": []}):
            res = tw_tenders.get_procurement_committee_intel.invoke({"mode": "vendor", "query": "2412"})
        self.assertIn("合議制聲明", res)

    def test_tender_detail_and_opportunities_and_winning_awards(self):
        with mock.patch(
            "tools.tw_tenders._call_tobid_mcp",
            side_effect=[
                {"title": "測試標案", "unit_name": "國防部", "budget": 1000000, "award_amount": 900000, "bidders": [{"name": "漢翔", "bid_amount": 900000}]},
                {"tier": "history", "candidates": []},
                {"median_ratio": 0.9},
                {"reserve": {"median": 0.92}},
            ],
        ):
            detail = tw_tenders.get_tender_detail_intel.invoke({"unit_id": "3.1", "job_number": "A001"})
        self.assertIn("測試標案", detail)
        self.assertIn("潛在投標對手推估", detail)

        with mock.patch("tools.tw_tenders._call_tobid_mcp", return_value={"items": [{"title": "流標案A", "unit_name": "台電", "budget": 5000000}]}):
            opp = tw_tenders.get_procurement_opportunities.invoke({"mode": "hot"})
        self.assertIn("流標案A", opp)

        with mock.patch(
            "tools.tw_tenders._call_tobid_mcp",
            return_value={"total": 1, "awards": [{"title": "高教機專案", "unit_name": "空軍", "unit_id": "U1", "job_number": "J1", "budget": 10000000, "award_amount": 9500000, "date": "20261101", "winners": ["漢翔"]}]},
        ):
            wins = tw_tenders.get_company_winning_tenders.invoke({"ticker_or_company": "2634", "limit": 3})
        self.assertIn("高教機專案", wins)


class OptimizeHandlerAndVersionTests(unittest.IsolatedAsyncioTestCase):
    async def test_optimize_weights_handler_sends_card(self):
        msg = mock.MagicMock()
        processing = mock.MagicMock()
        processing.delete = mock.AsyncMock()
        msg.reply_text = mock.AsyncMock(side_effect=[processing, None])
        update = SimpleNamespace(message=msg, callback_query=None)
        context = SimpleNamespace(args=["2330.TW,NVDA"])

        payload = {"status": "ok", "solver_status": "converged", "cash_weight": 0.1, "one_way_turnover": 0.05, "optimal_weights": {"2330.TW": 0.6, "NVDA": 0.3}}
        with mock.patch("tools.stockdata_quant.fetch_optimize_weights", return_value=payload):
            await stock_cmds.optimize_weights_query(update, context)

        self.assertEqual(msg.reply_text.await_count, 2)
        sent_text = msg.reply_text.await_args_list[1].args[0]
        self.assertIn("ADMM", sent_text)
        self.assertIn("60.00%", sent_text)

    def test_bot_version_bumped(self):
        self.assertEqual(general_handlers.BOT_VERSION, "2.25.0")
        self.assertEqual(general_handlers.BOT_RELEASE_DATE, "2026-12-20")


if __name__ == "__main__":
    unittest.main()
