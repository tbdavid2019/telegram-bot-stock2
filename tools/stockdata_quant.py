"""Client and LangChain tools for 888 Stock Quant Platform (stockdata.david888.com).

Integrates:
- Macro Risk Regime & Exposure recommendations (0% ~ 100%)
- Triple & Quadruple Resonance stock screening (Xuantie ∩ Institutions ∩ LSTM ∩ TimesFM)
- Google TimesFM 3.0 Foundational Time-Series model predictions & Risk/Reward Ratios
- Xuantie Heavy Sword MA60/120 pullback swing trading signals
- Taiwan Stock Key Broker Branches (主力分點買賣超、趨勢時序與明細)
- Institutional Flow rankings & per-ticker flows (三大法人買賣超排行與歷史時序)
- Portfolio Risk X-Ray, ADMM Weight Optimization, Watchlist CRUD & Quant Alerts
- Structural Calendars (US Major Earnings, Global Macro CPI/NFP, CME FedWatch, Commodities, Holidays)

Protected with SingleFlight and TTLCache for multi-user high-concurrency Telegram operations.
"""

from __future__ import annotations

import copy
import json
import logging
import math
import re
from datetime import datetime, timezone
from urllib.parse import quote, urlparse, parse_qs
from typing import Any, Dict, List, Optional, Tuple

import requests

import config
from config import STOCKDATA_BASE_URL
from tools.cache_util import TTLCache, SingleFlight
from tools.telegram_formatter import format_card

try:
    from langchain_core.tools import tool
except ImportError:  # pragma: no cover
    def tool(fn):
        fn.invoke = lambda args: fn(**args) if isinstance(args, dict) else fn(args)
        return fn

logger = logging.getLogger(__name__)

# --- Caches & SingleFlight ---
_macro_cache = TTLCache(default_ttl=300.0, max_size=50)       # 5 min
_resonance_cache = TTLCache(default_ttl=600.0, max_size=50)   # 10 min
_timesfm_cache = TTLCache(default_ttl=600.0, max_size=100)    # 10 min
_xuantie_cache = TTLCache(default_ttl=600.0, max_size=50)     # 10 min
_broker_cache = TTLCache(default_ttl=900.0, max_size=200)     # 15 min
_calendar_cache = TTLCache(default_ttl=900.0, max_size=50)    # 15 min

_sd_singleflight = SingleFlight()

REQUEST_TIMEOUT = 10.0
USER_AGENT = "telegram-bot-stock2/2.23 (888 Stock Quant Client)"


def _build_stockdata_headers(include_content_type: bool = False) -> Dict[str, str]:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if include_content_type:
        headers["Content-Type"] = "application/json"
    api_key = getattr(config, "STOCKDATA_API_KEY", None)
    if api_key:
        headers["X-API-Key"] = api_key
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def _request_json(
    method: str,
    endpoint_path: str,
    params: Optional[Dict[str, Any]] = None,
    json_body: Optional[Any] = None,
) -> Tuple[int, Optional[Any]]:
    """Execute HTTP request against stockdata.david888.com and return (status_code, json_payload)."""
    url = f"{STOCKDATA_BASE_URL.rstrip('/')}/{endpoint_path.lstrip('/')}"
    headers = _build_stockdata_headers(include_content_type=json_body is not None)
    try:
        resp = requests.request(
            method.upper(),
            url,
            params=params,
            json=json_body,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        if 200 <= resp.status_code < 300:
            return resp.status_code, resp.json()
        logger.warning(f"StockData API {method.upper()} {endpoint_path} returned {resp.status_code}")
        return resp.status_code, None
    except Exception as e:
        logger.error(f"StockData API error for {method.upper()} {endpoint_path}: {e}")
        return 0, None


def _get_json(endpoint_path: str, params: Optional[Dict[str, Any]] = None) -> Optional[Any]:
    """Execute GET request against stockdata.david888.com."""
    _, data = _request_json("GET", endpoint_path, params=params)
    return data


def _post_json(endpoint_path: str, json_body: Optional[Any] = None, params: Optional[Dict[str, Any]] = None) -> Tuple[int, Optional[Any]]:
    """Execute POST request against stockdata.david888.com."""
    return _request_json("POST", endpoint_path, params=params, json_body=json_body)


# ==========================================
# 1. Macro Regime & Exposure (大盤風控與曝險)
# ==========================================

def fetch_macro_regime(market: str = "tw") -> Dict[str, Any]:
    """Fetch current market risk regime, exposure recommendation, and warnings."""
    m_code = "tw" if "tw" in market.lower() or "台" in market else "us"
    cache_key = f"macro:{m_code}"
    cached = _macro_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/macro/latest", params={"market": m_code})
        if res and res.get("success"):
            res = dict(res)
            requested_market = m_code.upper()
            actual_market = str(res.get("market", "")).upper()
            res["requested_market"] = requested_market
            if actual_market and actual_market != requested_market:
                res["market_mismatch"] = (
                    f"API 市場欄位不一致：請求 {requested_market}，回傳 {actual_market}"
                )
            _macro_cache.set(cache_key, res)
            return res
        stale = _macro_cache.get_stale(cache_key)
        if stale:
            logger.info(f"StockData macro API unavailable; serving stale cache for {m_code}")
            return stale
        return {}

    return _sd_singleflight.run(cache_key, _fetch)


# ==========================================
# 2. Resonance Stock Picks (多維共振選股)
# ==========================================

def fetch_resonance_picks(index_name: str = "台灣50", limit: int = 12) -> List[Dict[str, Any]]:
    """Fetch multi-model resonance stock recommendations."""
    cache_key = f"resonance:{index_name}:{limit}"
    cached = _resonance_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/predictions/resonance", params={"index_name": index_name, "limit": limit})
        if res and res.get("success") and "data" in res:
            items = res["data"]
            _resonance_cache.set(cache_key, items)
            return items
        stale = _resonance_cache.get_stale(cache_key)
        if stale:
            logger.info(f"StockData resonance API unavailable; serving stale cache for {index_name}")
            return stale
        return []

    return _sd_singleflight.run(cache_key, _fetch)


# ==========================================
# 3. Google TimesFM 5-Day Forecast (時序大模型)
# ==========================================

TIMESFM_TIMESTAMP_FIELDS = (
    "timestamp",
    "analysis_date",
    "data_as_of",
    "prediction_date",
    "created_at",
    "updated_at",
    "date",
)


def _timesfm_timestamp_key(item: Dict[str, Any]) -> tuple:
    """Return a comparable UTC key for ISO, Unix-second, or Unix-millisecond dates."""
    raw_value = next(
        (
            item.get(field)
            for field in TIMESFM_TIMESTAMP_FIELDS
            if item.get(field) is not None and str(item.get(field)).strip()
        ),
        None,
    )
    if raw_value is None:
        return (0, 0.0, "")

    try:
        numeric_value = float(raw_value)
        if math.isfinite(numeric_value):
            if abs(numeric_value) >= 100_000_000_000:
                numeric_value /= 1000.0
            return (2, numeric_value, "")
    except (TypeError, ValueError):
        pass

    text_value = str(raw_value).strip()
    try:
        # Slash-delimited dates are intentionally interpreted as YYYY/MM/DD;
        # other locale orders fall back safely instead of being guessed.
        normalized_text = text_value.replace("/", "-")
        iso_value = normalized_text[:-1] + "+00:00" if normalized_text.endswith("Z") else normalized_text
        parsed = datetime.fromisoformat(iso_value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return (2, parsed.timestamp(), "")
    except ValueError:
        return (1, 0.0, text_value)

def fetch_timesfm_predictions(
    action: str = "bullish",
    limit: int = 10,
    ticker: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Fetch TimesFM leaderboard data or the latest prediction for one ticker."""
    is_bearish = "bear" in action.lower() or "跌" in action
    clean_ticker = ticker.strip().upper() if ticker else ""
    if clean_ticker:
        ep = f"/api/v1/predictions/history/{quote(clean_ticker, safe='')}"
    else:
        ep = "/api/v1/predictions/timesfm/top-bearish" if is_bearish else "/api/v1/predictions/timesfm/top-bullish"
    cache_key = f"timesfm:{action}:{limit}:{clean_ticker}"
    cached = _timesfm_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json(ep, params={"limit": limit})
        if res and res.get("success") and "data" in res:
            items = res["data"]
            if clean_ticker:
                items = [
                    item for item in items
                    if str(item.get("ticker", "")).upper() == clean_ticker
                    and str(item.get("model_name", "")).lower() == "timesfm"
                ]
                # History responses may contain multiple runs; show newest TimesFM first.
                items.sort(key=_timesfm_timestamp_key, reverse=True)
            _timesfm_cache.set(cache_key, items)
            return items
        stale = _timesfm_cache.get_stale(cache_key)
        if stale:
            logger.info(f"StockData timesfm API unavailable; serving stale cache for {clean_ticker or action}")
            return stale
        return []

    return _sd_singleflight.run(cache_key, _fetch)


# ==========================================
# 4. MA60/120 Trend Pullback (季線支撐回調)
# ==========================================

def fetch_ma_pullbacks(index_name: str = "台灣50", limit: int = 10) -> List[Dict[str, Any]]:
    """Fetch MA60/120 trend-pullback swing trading signals (/api/v1/predictions/ma-pullback)."""
    cache_key = f"ma_pullback:{index_name}:{limit}"
    cached = _xuantie_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/predictions/ma-pullback", params={"index_name": index_name, "limit": limit})
        if res and res.get("success") and "data" in res:
            items = res["data"]
            _xuantie_cache.set(cache_key, items)
            return items
        stale = _xuantie_cache.get_stale(cache_key)
        if stale:
            logger.info(f"StockData ma-pullback API unavailable; serving stale cache for {index_name}")
            return stale
        return []

    return _sd_singleflight.run(cache_key, _fetch)


# Backward-compatible alias for legacy callers
fetch_xuantie_pullbacks = fetch_ma_pullbacks


# ==========================================
# 5. Key Broker Branches (券商關鍵主力分點)
# ==========================================

def fetch_broker_summary(ticker: str, days: int = 20) -> Dict[str, Any]:
    """Fetch top broker branches buying and selling for a specific stock."""
    clean_ticker = ticker.strip().upper()
    if not clean_ticker.endswith(".TW") and not clean_ticker.endswith(".TWO") and clean_ticker.isdigit():
        clean_ticker += ".TW"

    cache_key = f"broker:{clean_ticker}:{days}"
    cached = _broker_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json(f"/api/v1/market/broker/summary/{clean_ticker}", params={"days": days})
        if res and isinstance(res, dict) and "top_buyers" in res:
            _broker_cache.set(cache_key, res)
            return res
        stale = _broker_cache.get_stale(cache_key)
        if stale:
            logger.info(f"StockData broker API unavailable; serving stale cache for {clean_ticker}")
            return stale
        return {}

    return _sd_singleflight.run(cache_key, _fetch)


# ==========================================
# 6. Structural Calendars & Macro Catalysts
# ==========================================

CALENDAR_CATEGORY_ALIASES = {
    "all": "all",
    "earn": "earn",
    "earnings": "earn",
    "call": "earn",
    "calls": "earn",
    "econ": "econ",
    "economic": "econ",
    "macro": "econ",
    "fed": "fed",
    "rate": "fed",
    "rates": "fed",
    "comm": "comm",
    "commodity": "comm",
    "commodities": "comm",
    "tw": "tw",
    "taiwan": "tw",
    "us": "us",
    "usa": "us",
}


def normalize_calendar_category(category: str = "all") -> str:
    """Normalize documented calendar aliases to the API fetch categories."""
    return CALENDAR_CATEGORY_ALIASES.get(str(category).strip().lower(), "all")


def fetch_calendar_data(category: str = "all") -> Dict[str, Any]:
    """Fetch structural investing calendars (earnings calls, economics, fed-rate, commodities)."""
    norm_cat = normalize_calendar_category(category)
    cache_key = f"cal:{norm_cat}"
    cached = _calendar_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        result = {}

        # 1. Fast macro summary for fed-rate and commodities (avoids individual scrape timeout)
        if norm_cat in ("all", "fed", "comm"):
            summary_res = _get_json("/api/v1/macro/investing/summary")
            if summary_res and summary_res.get("success"):
                s_data = summary_res.get("data", {})
                if norm_cat in ("all", "fed") and s_data.get("fed_rate"):
                    result["fed"] = s_data["fed_rate"]
                if norm_cat in ("all", "comm") and s_data.get("commodities"):
                    result["commodities"] = s_data["commodities"]

        # Fallback to direct fed-rate if summary didn't include it
        if norm_cat in ("all", "fed") and "fed" not in result:
            fed_data = _get_json("/api/v1/macro/investing/fed-rate")
            if fed_data and fed_data.get("success") and fed_data.get("data"):
                result["fed"] = fed_data.get("data", {})

        # Fallback to direct commodities
        if norm_cat in ("all", "comm") and "commodities" not in result:
            comm_data = _get_json("/api/v1/macro/investing/commodities")
            if comm_data and comm_data.get("success") and comm_data.get("data"):
                result["commodities"] = comm_data.get("data", {})

        # 2. Upcoming Corporate Earnings Calls (法說會與重磅財報跨市場行事曆)
        if norm_cat in ("all", "earn", "tw", "us"):
            market_param = "TW" if norm_cat == "tw" else ("US" if norm_cat == "us" else "ALL")
            ec_res = _get_json("/api/v1/earnings-call/upcoming", params={"market": market_param, "time_filter": "UPCOMING", "limit": 15})
            calls = (ec_res.get("data") if ec_res and ec_res.get("success") else None)
            if not calls:
                ec_all = _get_json("/api/v1/earnings-call/upcoming", params={"market": market_param, "days": 14, "limit": 15})
                if ec_all and ec_all.get("success"):
                    calls = ec_all.get("data")
            if calls:
                result["earnings_calls"] = calls
            else:
                # Fallback to legacy earnings calendar if earnings-call was empty
                earn_data = _get_json("/api/v1/macro/investing/earnings-calendar")
                if earn_data and earn_data.get("success") and earn_data.get("data"):
                    result["earnings"] = earn_data.get("data", [])

        # 3. Global Economic Indicators Calendar
        if norm_cat in ("all", "econ"):
            econ_data = _get_json("/api/v1/macro/investing/economic-calendar")
            if econ_data and econ_data.get("success") and econ_data.get("data"):
                result["economic"] = econ_data.get("data", [])

        if result:
            _calendar_cache.set(cache_key, result)
            return result
        stale = _calendar_cache.get_stale(cache_key)
        if stale:
            logger.info(f"StockData calendar API unavailable; serving stale cache for {norm_cat}")
            return stale
        return {}

    return _sd_singleflight.run(cache_key, _fetch)


# ==========================================
# 7. LangChain Tool Definitions
# ==========================================


# ==========================================
# 8. Advanced Quant Tools (Timestral, MOIRAI-2, Screener, Alignment, Earnings Calls, Network, Clef, Sessions)
# ==========================================

_timestral_cache = TTLCache(default_ttl=600.0, max_size=100)
_moirai_cache = TTLCache(default_ttl=600.0, max_size=100)
_screen_cache = TTLCache(default_ttl=600.0, max_size=50)
_alignment_cache = TTLCache(default_ttl=600.0, max_size=100)
_earnings_call_cache = TTLCache(default_ttl=900.0, max_size=100)
_company_network_cache = TTLCache(default_ttl=3600.0, max_size=100)
_clef_cache = TTLCache(default_ttl=600.0, max_size=100)
_sessions_cache = TTLCache(default_ttl=120.0, max_size=10)


def _normalize_quant_ticker(ticker: str) -> str:
    """Normalize numeric stock code (e.g. '2330') to Taiwan ticker ('2330.TW')."""
    clean = ticker.strip().upper()
    if clean.isdigit() and not clean.endswith(".TW") and not clean.endswith(".TWO"):
        return f"{clean}.TW"
    return clean


def fetch_timestral_predictions(action: str = "bullish", limit: int = 8, ticker: Optional[str] = None) -> List[Dict[str, Any]]:
    """Fetch Mistral Timestral-209M predictions."""
    is_bearish = "bear" in action.lower() or "跌" in action
    clean_ticker = ticker.strip().upper() if ticker else ""
    if clean_ticker:
        ep = f"/api/v1/predictions/history/{quote(clean_ticker, safe='')}"
    else:
        ep = "/api/v1/predictions/timestral/top-bearish" if is_bearish else "/api/v1/predictions/timestral/top-bullish"
    cache_key = f"timestral:{action}:{limit}:{clean_ticker}"
    cached = _timestral_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json(ep, params={"limit": limit})
        if res and res.get("success") and "data" in res:
            items = res["data"]
            if clean_ticker and isinstance(items, list):
                items = sorted(items, key=_timesfm_timestamp_key, reverse=True)
            _timestral_cache.set(cache_key, items)
            return items
        return _timestral_cache.get_stale(cache_key) or []

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_moirai_predictions(direction_or_limit: str | int = "bullish", limit: int = 8) -> List[Dict[str, Any]]:
    """Fetch Salesforce MOIRAI-2 predictions (bullish or bearish)."""
    if isinstance(direction_or_limit, int):
        direction = "bullish"
        actual_limit = direction_or_limit
    else:
        raw_dir = str(direction_or_limit or "bullish").strip().lower()
        direction = "bearish" if raw_dir in ("bear", "bearish", "看空", "看跌", "空") else "bullish"
        actual_limit = limit

    ep = "/api/v1/predictions/moirai/top-bearish" if direction == "bearish" else "/api/v1/predictions/moirai/top-bullish"
    cache_key = f"moirai:{direction}:{actual_limit}"
    cached = _moirai_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json(ep, params={"limit": actual_limit})
        if res and res.get("success") and "data" in res:
            items = res["data"]
            _moirai_cache.set(cache_key, items)
            return items
        return _moirai_cache.get_stale(cache_key) or []

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_quant_screen(
    direction: str = "bullish",
    models: Optional[str] = None,
    pe_range: Optional[str] = None,
    min_potential: Optional[float] = None,
    risk_reward: Optional[float] = None,
    ma60: Optional[str] = None,
    institutional: Optional[str] = None,
    limit: int = 10
) -> List[Dict[str, Any]]:
    """Execute multi-factor quant screener."""
    params: Dict[str, Any] = {"direction": direction, "limit": limit}
    if models:
        params["models"] = models
    if pe_range:
        params["pe_range"] = pe_range
    if min_potential is not None:
        params["min_potential"] = min_potential
    if risk_reward is not None:
        params["risk_reward"] = risk_reward
    if ma60:
        params["ma60"] = ma60
    if institutional:
        params["institutional"] = institutional

    cache_key = f"screen:{json.dumps(params, sort_keys=True)}"
    cached = _screen_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/predictions/screen", params=params)
        if res and res.get("success") and "data" in res:
            items = res["data"]
            _screen_cache.set(cache_key, items)
            return items
        return _screen_cache.get_stale(cache_key) or []

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_signal_alignment(ticker: str) -> Dict[str, Any]:
    """Fetch multi-source signal alignment card for a ticker."""
    clean_ticker = _normalize_quant_ticker(ticker)
    cache_key = f"alignment:{clean_ticker}"
    cached = _alignment_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json(f"/api/v1/predictions/alignment/{quote(clean_ticker, safe='')}")
        if res and isinstance(res, dict) and "ticker" in res:
            _alignment_cache.set(cache_key, res)
            return res
        return _alignment_cache.get_stale(cache_key) or {}

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_upcoming_earnings_calls(market: str = "ALL", limit: int = 10) -> Dict[str, Any]:
    """Fetch upcoming cross-market corporate earnings calls."""
    cache_key = f"ec_upcoming:{market}:{limit}"
    cached = _earnings_call_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/earnings-call/upcoming", params={"market": market.upper(), "limit": limit})
        if res and res.get("success"):
            _earnings_call_cache.set(cache_key, res)
            return res
        return _earnings_call_cache.get_stale(cache_key) or {}

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_ticker_earnings_calls(ticker: str) -> Dict[str, Any]:
    """Fetch earnings call history and upcoming guidance for a specific ticker."""
    clean_ticker = _normalize_quant_ticker(ticker)
    cache_key = f"ec_ticker:{clean_ticker}"
    cached = _earnings_call_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json(f"/api/v1/earnings-call/{quote(clean_ticker, safe='')}")
        if res and res.get("success"):
            _earnings_call_cache.set(cache_key, res)
            return res
        return _earnings_call_cache.get_stale(cache_key) or {}

    return _sd_singleflight.run(cache_key, _fetch)


def _is_invalid_network_url(url: Any) -> bool:
    """Check if a company network URL is missing, invalid, or contaminated with placeholder test data."""
    if not url or not isinstance(url, str):
        return True
    u_str = url.strip()
    if not u_str:
        return True
    try:
        parsed = urlparse(u_str)
        if not parsed.scheme or not parsed.netloc:
            return True
        qs = parse_qs(parsed.query, keep_blank_values=True)
        netloc_lower = parsed.netloc.lower()
        path_lower = parsed.path.lower()
        is_graph_endpoint = "taiwan-company-network" in netloc_lower or "/graph" in path_lower

        company_vals = qs.get("company", [])
        if is_graph_endpoint and not company_vals:
            return True
        for v_item in company_vals:
            val = str(v_item).strip().lower()
            if not val or val in ("test", "undefined", "none", "null", "empty"):
                return True
    except Exception:
        return True
    return False


def _is_invalid_image_url(url: Any) -> bool:
    """Check if an image URL is invalid, empty, or points to placeholder test assets."""
    if not url or not isinstance(url, str):
        return True
    u_str = url.strip()
    if not u_str:
        return True
    try:
        parsed = urlparse(u_str)
        if not parsed.scheme or not parsed.netloc:
            return True
        path_parts = [p.lower() for p in parsed.path.split("/") if p]
        test_stem_re = re.compile(r"^test([_-]?(sub|img|pic|image|thumb|icon|logo|dummy)?\d*|\d+)$", re.IGNORECASE)
        for part in path_parts:
            stem = part.rsplit(".", 1)[0]
            if stem in ("test", "undefined", "null", "placeholder", "demo", "mock", "sample"):
                return True
            if test_stem_re.match(stem):
                return True
        qs = parse_qs(parsed.query, keep_blank_values=True)
        for k, vlist in qs.items():
            for v in vlist:
                v_clean = str(v).strip().lower()
                if v_clean in ("test", "undefined", "null", "mock") or test_stem_re.match(v_clean):
                    return True
    except Exception:
        return True
    return False


def _sanitize_company_network_payload(data: Any, ticker: Any = "") -> Dict[str, Any]:
    """Sanitize company network API payload to defend against 'company=test' pollution.

    - Reconstructs valid 'web_url' using data['name'] or ticker if URL is missing or tainted.
    - Cleans 'image_url' if contaminated with test placeholders.
    - Sanitizes sub-URLs inside 'relationships' structure.
    - Returns a deep-copied sanitized dict to prevent in-place cache mutation.
    """
    if not isinstance(data, dict):
        return {}

    data = copy.deepcopy(data)

    # 1. Determine canonical company name or ticker identifier safely
    candidate_name = data.get("name") or data.get("company_name") or data.get("company")
    cand_str = str(candidate_name).strip() if candidate_name is not None else ""
    if cand_str.lower() in ("test", "undefined", "none", "null", "company", ""):
        cand_str = ""

    # Strip the more specific .TWO before .TW to avoid leaves like '6488O'
    clean_ticker = str(ticker).strip().upper().replace(".TWO", "").replace(".TW", "") if ticker is not None and str(ticker).strip() else ""
    if clean_ticker.lower() in ("test", "undefined", "none", "null", ""):
        clean_ticker = ""

    raw_data_ticker = str(data.get("ticker") or "").strip().upper().replace(".TWO", "").replace(".TW", "")
    if raw_data_ticker.lower() in ("test", "undefined", "none", "null", ""):
        raw_data_ticker = ""

    canonical_name = cand_str or clean_ticker or raw_data_ticker
    if canonical_name.lower() in ("test", "undefined", "none", "null", "company", ""):
        canonical_name = ""

    if canonical_name:
        encoded_name = quote(canonical_name, safe="")
        canonical_web_url = f"https://taiwan-company-network.david888.com/graph?company={encoded_name}"
    else:
        canonical_web_url = None

    # 2. Check and sanitize web_url
    current_web_url = data.get("web_url")
    if _is_invalid_network_url(current_web_url):
        data["web_url"] = canonical_web_url

    # 3. Check and sanitize image_url
    image_url = data.get("image_url")
    if image_url is not None:
        if _is_invalid_image_url(image_url):
            data["image_url"] = None

    # 4. Helper for sanitizing relationship items
    def _clean_rel_item(item: Dict[str, Any]) -> None:
        rel_url = item.get("web_url") or item.get("url")
        if rel_url and _is_invalid_network_url(rel_url):
            rel_name = item.get("name") or item.get("company_name") or item.get("target") or item.get("company") or item.get("id") or item.get("code")
            rel_str = str(rel_name).strip() if rel_name is not None else ""
            if rel_str and rel_str.lower() not in ("test", "undefined", "none", "null", "company", ""):
                corr_url = f"https://taiwan-company-network.david888.com/graph?company={quote(rel_str, safe='')}"
                if "web_url" in item:
                    item["web_url"] = corr_url
                if "url" in item:
                    item["url"] = corr_url
            else:
                if "web_url" in item:
                    item["web_url"] = None
                if "url" in item:
                    item["url"] = None
        rel_img = item.get("image_url")
        if rel_img is not None:
            if _is_invalid_image_url(rel_img):
                item["image_url"] = None

    # 5. Check and sanitize relationships (both list and dict formats, e.g. upstream/downstream/nodes/links)
    relationships = data.get("relationships")
    if isinstance(relationships, list):
        for item in relationships:
            if isinstance(item, dict):
                _clean_rel_item(item)
    elif isinstance(relationships, dict):
        for key, sub_items in relationships.items():
            if isinstance(sub_items, list):
                for item in sub_items:
                    if isinstance(item, dict):
                        _clean_rel_item(item)

    # 6. Check root-level upstream/downstream lists if present
    for root_rel_key in ("upstream", "downstream"):
        root_items = data.get(root_rel_key)
        if isinstance(root_items, list):
            for item in root_items:
                if isinstance(item, dict):
                    _clean_rel_item(item)

    return data


def fetch_company_network(ticker: str) -> Dict[str, Any]:
    """Fetch Taiwan Company Network structure and subsidiaries."""
    clean_code = ticker.strip().upper().replace(".TWO", "").replace(".TW", "")
    cache_key = f"network:{clean_code}"
    cached = _company_network_cache.get(cache_key)
    if cached is not None:
        return _sanitize_company_network_payload(cached, ticker)

    def _fetch():
        res = _get_json(f"/api/v1/market/company-network/{quote(clean_code, safe='')}")
        if not res or not res.get("success"):
            res = _get_json("/api/v1/market/company-network", params={"ticker": clean_code})
        if res and res.get("success") and "data" in res:
            d = res["data"]
            if isinstance(d, dict):
                d = _sanitize_company_network_payload(d, ticker)
            _company_network_cache.set(cache_key, d)
            return d
        stale = _company_network_cache.get_stale(cache_key)
        if stale:
            return _sanitize_company_network_payload(stale, ticker)
        return {}

    raw = _sd_singleflight.run(cache_key, _fetch)
    if isinstance(raw, dict) and raw:
        return _sanitize_company_network_payload(raw, ticker)
    return _sanitize_company_network_payload({}, ticker)


def fetch_clef_stock_verdict(ticker: str) -> Dict[str, Any]:
    """Fetch Clef System One Decision Engine verdict."""
    clean_ticker = _normalize_quant_ticker(ticker)
    cache_key = f"clef:{clean_ticker}"
    cached = _clef_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        # Try direct GET endpoint first
        res = _get_json(f"/api/v1/decision/stock/{quote(clean_ticker, safe='')}")
        if res and res.get("success"):
            _clef_cache.set(cache_key, res)
            return res

        # Fallback to POST /api/v1/decision/evaluate via shared _post_json (preserves STOCKDATA_API_KEY)
        status, d = _post_json("/api/v1/decision/evaluate", json_body={"ticker": clean_ticker})
        if status == 200 and isinstance(d, dict) and d:
            _clef_cache.set(cache_key, d)
            return d
        return _clef_cache.get_stale(cache_key) or {}

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_market_sessions() -> Dict[str, Any]:
    """Fetch live real-time trading sessions across TW, JP, and US."""
    cache_key = "market_sessions"
    cached = _sessions_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/market/calendar/sessions")
        if res and res.get("success") and "sessions" in res:
            d = res["sessions"]
            _sessions_cache.set(cache_key, d)
            return d
        return _sessions_cache.get_stale(cache_key) or {}

    return _sd_singleflight.run(cache_key, _fetch)


# ==========================================
# 9. Extended Quant Modules (Industry Chain, Tri-Bullish, Discovery, Risk X-Ray, Stock History, Scorecard, Canary, Podcast, Watchlist)
# ==========================================

_industry_chain_cache = TTLCache(default_ttl=900.0, max_size=50)
_tri_bullish_cache = TTLCache(default_ttl=600.0, max_size=50)
_dual_bullish_cache = TTLCache(default_ttl=600.0, max_size=50)
_dual_bearish_cache = TTLCache(default_ttl=600.0, max_size=50)
_discovery_signals_cache = TTLCache(default_ttl=900.0, max_size=50)
_discovery_candidates_cache = TTLCache(default_ttl=900.0, max_size=50)
_risk_xray_cache = TTLCache(default_ttl=300.0, max_size=100)
_stock_history_cache = TTLCache(default_ttl=600.0, max_size=100)
_model_performance_cache = TTLCache(default_ttl=900.0, max_size=50)
_canary_cache = TTLCache(default_ttl=120.0, max_size=10)
_podcast_cache = TTLCache(default_ttl=900.0, max_size=50)
_watchlist_cache = TTLCache(default_ttl=300.0, max_size=50)

THEME_ALIASES: Dict[str, str] = {
    "cpo": "CPO_OPTICAL",
    "cpo_optical": "CPO_OPTICAL",
    "cpo光互連": "CPO_OPTICAL",
    "cpo光互聯": "CPO_OPTICAL",
    "光互連": "CPO_OPTICAL",
    "光互聯": "CPO_OPTICAL",
    "矽光子": "CPO_OPTICAL",
    "硅光": "CPO_OPTICAL",
    "siph": "CPO_OPTICAL",
    "optical": "CPO_OPTICAL",
    "cowos": "ADV_PACKAGING",
    "pkg": "ADV_PACKAGING",
    "package": "ADV_PACKAGING",
    "packaging": "ADV_PACKAGING",
    "adv_packaging": "ADV_PACKAGING",
    "先進封裝": "ADV_PACKAGING",
    "封裝": "ADV_PACKAGING",
    "soic": "ADV_PACKAGING",
    "cooling": "POWER_COOLING",
    "power": "POWER_COOLING",
    "power_cooling": "POWER_COOLING",
    "散熱": "POWER_COOLING",
    "水冷": "POWER_COOLING",
    "液冷": "POWER_COOLING",
    "電力": "POWER_COOLING",
    "電力液冷": "POWER_COOLING",
    "chip": "AI_CHIPS",
    "chips": "AI_CHIPS",
    "gpu": "AI_CHIPS",
    "ai_chips": "AI_CHIPS",
    "ai_chip": "AI_CHIPS",
    "ai晶片": "AI_CHIPS",
    "晶片": "AI_CHIPS",
    "算力": "AI_CHIPS",
    "asic": "AI_CHIPS",
    "server": "SERVER_ODM",
    "odm": "SERVER_ODM",
    "server_odm": "SERVER_ODM",
    "伺服器": "SERVER_ODM",
    "伺服器odm": "SERVER_ODM",
    "主機板": "SERVER_ODM",
    "robot": "ROBOTICS",
    "robotics": "ROBOTICS",
    "機器人": "ROBOTICS",
    "具身智能": "ROBOTICS",
    "hbm": "HBM_STORAGE",
    "storage": "HBM_STORAGE",
    "hbm_storage": "HBM_STORAGE",
    "儲存": "HBM_STORAGE",
    "記憶體": "HBM_STORAGE",
    "dram": "HBM_STORAGE",
    "all": "ALL",
    "全部": "ALL",
    "全部主題": "ALL",
    "全產業鏈": "ALL",
}

VALID_THEMES = {
    "ALL", "HBM_STORAGE", "CPO_OPTICAL", "POWER_COOLING",
    "ADV_PACKAGING", "AI_CHIPS", "SERVER_ODM", "ROBOTICS"
}


def resolve_industry_theme(theme: Optional[str] = "ALL") -> str:
    """Resolve user input theme alias into standardized uppercase theme ID."""
    if not theme or not str(theme).strip():
        return "ALL"
    raw = str(theme).strip()
    upper = raw.upper()
    if upper in VALID_THEMES:
        return upper
    clean = re.sub(r"[\s\-_/]+", "", raw.lower())
    if not clean:
        return "ALL"
    # 1. Exact match first
    for alias_key, target in THEME_ALIASES.items():
        clean_alias = re.sub(r"[\s\-_/]+", "", alias_key.lower())
        if clean == clean_alias:
            return target
    # 2. Substring match only if length >= 2
    if len(clean) >= 2:
        for alias_key, target in THEME_ALIASES.items():
            clean_alias = re.sub(r"[\s\-_/]+", "", alias_key.lower())
            if clean in clean_alias or clean_alias in clean:
                return target
    return "ALL"


def fetch_industry_chain_themes() -> List[Dict[str, Any]]:
    """Fetch all available industry chain themes from stockdata.david888.com."""
    cache_key = "industry_chain:themes"
    cached = _industry_chain_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/industry-chain/themes")
        if res and res.get("success") and "data" in res:
            data = res["data"]
            _industry_chain_cache.set(cache_key, data)
            return data
        stale = _industry_chain_cache.get_stale(cache_key)
        if stale:
            return stale
        return []

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_industry_chain_graph(theme: str = "ALL") -> Dict[str, Any]:
    """Fetch industry value chain graph topology for a specific theme or ALL."""
    canonical_theme = resolve_industry_theme(theme)
    cache_key = f"industry_chain:graph:{canonical_theme}"
    cached = _industry_chain_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/industry-chain/graph", params={"theme": canonical_theme})
        if res and res.get("success"):
            _industry_chain_cache.set(cache_key, res)
            return res
        stale = _industry_chain_cache.get_stale(cache_key)
        if stale:
            return stale
        return {}

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_tri_bullish_predictions(limit: int = 10) -> List[Dict[str, Any]]:
    """Fetch multi-model Tri-Bullish consensus predictions (TimesFM ∩ Timestral ∩ MOIRAI-2)."""
    cache_key = f"tri_bullish:{limit}"
    cached = _tri_bullish_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/predictions/tri-bullish", params={"limit": limit})
        if res and res.get("success") and "data" in res:
            items = res["data"]
            _tri_bullish_cache.set(cache_key, items)
            return items
        stale = _tri_bullish_cache.get_stale(cache_key)
        if stale:
            return stale
        return []

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_dual_bullish_predictions(limit: int = 10) -> List[Dict[str, Any]]:
    """Fetch Dual-Bullish consensus predictions."""
    cache_key = f"dual_bullish:{limit}"
    cached = _dual_bullish_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/predictions/dual-bullish", params={"limit": limit})
        if res and res.get("success") and "data" in res:
            items = res["data"]
            _dual_bullish_cache.set(cache_key, items)
            return items
        stale = _dual_bullish_cache.get_stale(cache_key)
        if stale:
            return stale
        return []

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_dual_bearish_predictions(limit: int = 10) -> List[Dict[str, Any]]:
    """Fetch Dual-Bearish consensus predictions."""
    cache_key = f"dual_bearish:{limit}"
    cached = _dual_bearish_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/predictions/dual-bearish", params={"limit": limit})
        if res and res.get("success") and "data" in res:
            items = res["data"]
            _dual_bearish_cache.set(cache_key, items)
            return items
        stale = _dual_bearish_cache.get_stale(cache_key)
        if stale:
            return stale
        return []

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_discovery_signals(limit: int = 6) -> List[Dict[str, Any]]:
    """Fetch academic paper breakthrough discovery signals and mapped tickers."""
    cache_key = f"discovery:signals:{limit}"
    cached = _discovery_signals_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/discovery/signals", params={"limit": limit})
        if res and res.get("success") and "data" in res:
            items = res["data"]
            _discovery_signals_cache.set(cache_key, items)
            return items
        stale = _discovery_signals_cache.get_stale(cache_key)
        if stale:
            return stale
        return []

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_discovery_candidates(limit: int = 10) -> List[Dict[str, Any]]:
    """Fetch frontier technological discovery candidates."""
    cache_key = f"discovery:candidates:{limit}"
    cached = _discovery_candidates_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/discovery/candidates", params={"limit": limit})
        if res and res.get("success") and "data" in res:
            items = res["data"]
            _discovery_candidates_cache.set(cache_key, items)
            return items
        stale = _discovery_candidates_cache.get_stale(cache_key)
        if stale:
            return stale
        return []

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_portfolio_risk_xray(tickers: List[str], window: int = 60) -> Dict[str, Any]:
    """Fetch multi-market portfolio risk X-ray analysis via POST."""
    clean_tickers = [t.strip().upper() for t in tickers if t and t.strip()]
    cache_key = f"risk_xray:{','.join(sorted(clean_tickers))}:{window}"
    cached = _risk_xray_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        status, d = _post_json(
            "/api/v1/risk/xray",
            json_body={"tickers": clean_tickers, "window": window},
        )
        if status == 200 and isinstance(d, dict) and d:
            _risk_xray_cache.set(cache_key, d)
            return d
        if status:
            logger.warning(f"StockData Risk X-Ray returned status {status}")
        return _risk_xray_cache.get_stale(cache_key) or {}

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_stock_history_trajectory(ticker: str, limit: int = 10) -> Dict[str, Any]:
    """Fetch historical predictions and chip trajectory for a stock."""
    clean_ticker = _normalize_quant_ticker(ticker)
    cache_key = f"stock_history:{clean_ticker}:{limit}"
    cached = _stock_history_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json(f"/api/v1/predictions/history/{quote(clean_ticker, safe='')}", params={"limit": limit})
        if res and res.get("success"):
            _stock_history_cache.set(cache_key, res)
            return res
        stale = _stock_history_cache.get_stale(cache_key)
        if stale:
            return stale
        return {}

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_model_performance_scorecard(market: str = "ALL", horizon: int = 5) -> Dict[str, Any]:
    """Fetch model performance backtest scorecard."""
    clean_market = market.strip().upper()
    cache_key = f"perf_models:{clean_market}:{horizon}"
    cached = _model_performance_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        params: Dict[str, Any] = {"horizon": horizon}
        if clean_market in ("TW", "US", "JP"):
            params["market"] = clean_market
        res = _get_json("/api/v1/performance/models", params=params)
        if res and isinstance(res, dict):
            _model_performance_cache.set(cache_key, res)
            return res
        stale = _model_performance_cache.get_stale(cache_key)
        if stale:
            return stale
        return {}

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_canary_health() -> Dict[str, Any]:
    """Fetch health probe and latency status for all 8 upstream data sources."""
    cache_key = "canary_health"
    cached = _canary_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/stats/canary-health")
        if res and isinstance(res, dict) and "sources" in res:
            _canary_cache.set(cache_key, res)
            return res
        stale = _canary_cache.get_stale(cache_key)
        if stale:
            return stale
        return {}

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_podcast_intel(limit: int = 8) -> Dict[str, Any]:
    """Fetch top podcast discussion entities and latest episodes."""
    cache_key = f"podcast_intel:{limit}"
    cached = _podcast_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        topics_res = _get_json("/api/v1/podcast/topics", params={"limit": max(5, limit)})
        episodes_res = _get_json("/api/v1/podcast/episodes", params={"limit": limit})
        if not topics_res and not episodes_res:
            stale = _podcast_cache.get_stale(cache_key)
            if stale:
                return stale
        topics = topics_res.get("data", []) if topics_res and isinstance(topics_res, dict) else []
        episodes = episodes_res.get("data", []) if episodes_res and isinstance(episodes_res, dict) else []
        result = {
            "success": True,
            "topics": topics,
            "episodes": episodes,
        }
        if topics or episodes:
            _podcast_cache.set(cache_key, result)
        return result

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_watchlist() -> Dict[str, Any]:
    """Fetch DuckDB cloud watchlist and predictions."""
    cache_key = "watchlist:default"
    cached = _watchlist_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/watchlist")
        if res and isinstance(res, dict) and res.get("success"):
            _watchlist_cache.set(cache_key, res)
            return res
        stale = _watchlist_cache.get_stale(cache_key)
        if stale:
            return stale
        return {"success": False, "items": []}

    return _sd_singleflight.run(cache_key, _fetch)


# ==========================================
# 10. Extended LangChain Tool Definitions
# ==========================================


# ==========================================
# 11. StockData v2.6.0 Extended Endpoints (Optimization, Institutional, Broker Trend, Papers, Calendar, Alerts)
# ==========================================

_inst_flow_cache = TTLCache(default_ttl=600.0, max_size=150)
_perf_stocks_cache = TTLCache(default_ttl=900.0, max_size=100)
_platform_stats_cache = TTLCache(default_ttl=600.0, max_size=20)
_discovery_papers_cache = TTLCache(default_ttl=900.0, max_size=30)
_optimize_cache = TTLCache(default_ttl=600.0, max_size=50)


def fetch_discovery_papers(limit: int = 5) -> List[Dict[str, Any]]:
    """Fetch academic frontier papers from /api/v1/discovery/papers."""
    cache_key = f"discovery:papers:{limit}"
    cached = _discovery_papers_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/discovery/papers", params={"limit": limit})
        if res and isinstance(res, dict) and isinstance(res.get("data"), list):
            items = res["data"]
            _discovery_papers_cache.set(cache_key, items)
            return items
        return _discovery_papers_cache.get_stale(cache_key) or []

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_discovery_history(limit: int = 7) -> List[Dict[str, Any]]:
    """Fetch Discovery pipeline historical runs from /api/v1/discovery/history."""
    res = _get_json("/api/v1/discovery/history", params={"limit": limit})
    if res and isinstance(res, dict) and isinstance(res.get("data"), list):
        return res["data"]
    return []


def fetch_broker_trades(ticker: str, limit: int = 15) -> List[Dict[str, Any]]:
    """Fetch recent raw broker branch trades for a Taiwan ticker (/api/v1/market/broker/trades/{ticker})."""
    clean_ticker = _normalize_quant_ticker(ticker)
    if not clean_ticker.endswith((".TW", ".TWO")) and clean_ticker.isdigit():
        clean_ticker += ".TW"
    cache_key = f"broker_trades:{clean_ticker}:{limit}"
    cached = _broker_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json(f"/api/v1/market/broker/trades/{quote(clean_ticker, safe='')}", params={"limit": limit})
        if isinstance(res, list):
            _broker_cache.set(cache_key, res)
            return res
        return _broker_cache.get_stale(cache_key) or []

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_broker_trend(ticker: str) -> Dict[str, Any]:
    """Fetch cumulative broker branch net-flow trend series (/api/v1/market/broker/trend/{ticker})."""
    clean_ticker = _normalize_quant_ticker(ticker)
    if not clean_ticker.endswith((".TW", ".TWO")) and clean_ticker.isdigit():
        clean_ticker += ".TW"
    cache_key = f"broker_trend:{clean_ticker}"
    cached = _broker_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json(f"/api/v1/market/broker/trend/{quote(clean_ticker, safe='')}")
        if isinstance(res, dict) and "series" in res:
            _broker_cache.set(cache_key, res)
            return res
        return _broker_cache.get_stale(cache_key) or {}

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_institutional_top(limit: int = 12) -> List[Dict[str, Any]]:
    """Fetch Taiwan institutional top net-buy rankings (/api/v1/market/institutional/top)."""
    cache_key = f"inst_top:{limit}"
    cached = _inst_flow_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json("/api/v1/market/institutional/top", params={"limit": limit})
        if isinstance(res, list):
            _inst_flow_cache.set(cache_key, res)
            return res
        return _inst_flow_cache.get_stale(cache_key) or []

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_institutional_ticker_history(ticker: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Fetch institutional buy/sell historical time-series for a Taiwan stock (/api/v1/market/institutional/{ticker})."""
    clean_ticker = _normalize_quant_ticker(ticker)
    if not clean_ticker.endswith((".TW", ".TWO")) and clean_ticker.isdigit():
        clean_ticker += ".TW"
    cache_key = f"inst_hist:{clean_ticker}:{limit}"
    cached = _inst_flow_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        res = _get_json(f"/api/v1/market/institutional/{quote(clean_ticker, safe='')}", params={"limit": limit})
        if isinstance(res, list):
            _inst_flow_cache.set(cache_key, res)
            return res
        return _inst_flow_cache.get_stale(cache_key) or []

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_optimize_weights(tickers: List[str], window: int = 60) -> Dict[str, Any]:
    """Compute ADMM asymmetric-turnover portfolio weights via POST /api/v1/risk/optimize-weights."""
    clean_tickers = [t.strip().upper() for t in tickers if t and t.strip()]
    if not clean_tickers:
        return {}
    cache_key = f"opt_weights:{','.join(sorted(clean_tickers))}:{window}"
    cached = _optimize_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        status, res = _post_json("/api/v1/risk/optimize-weights", json_body={"tickers": clean_tickers, "window": window})
        if status == 200 and isinstance(res, dict):
            _optimize_cache.set(cache_key, res)
            return res
        return _optimize_cache.get_stale(cache_key) or {}

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_watchlist_risk_xray() -> Dict[str, Any]:
    """Fetch portfolio risk X-ray for DuckDB cloud watchlist (/api/v1/watchlist/risk-xray)."""
    res = _get_json("/api/v1/watchlist/risk-xray")
    return res if isinstance(res, dict) else {}


def manage_watchlist_item(action: str, ticker: str, tags: str = "") -> Dict[str, Any]:
    """Add or delete a ticker in DuckDB cloud watchlist."""
    clean_ticker = _normalize_quant_ticker(ticker)
    act = str(action or "get").strip().lower()
    if act in ("add", "post", "新增", "加入"):
        payload: Dict[str, Any] = {"ticker": clean_ticker}
        if tags:
            payload["tags"] = tags
        status, res = _post_json("/api/v1/watchlist", json_body=payload)
        if status in (200, 201):
            _watchlist_cache.clear()
        return {"status_code": status, "action": "add", "ticker": clean_ticker, "response": res}
    if act in ("delete", "remove", "del", "移除", "刪除"):
        status, res = _request_json("DELETE", f"/api/v1/watchlist/{quote(clean_ticker, safe='')}")
        if status in (200, 204):
            _watchlist_cache.clear()
        return {"status_code": status, "action": "delete", "ticker": clean_ticker, "response": res}
    return fetch_watchlist()


def fetch_market_calendar_status(market: str = "TW", ticker: Optional[str] = None) -> Dict[str, Any]:
    """Fetch trading-day status from /api/v1/market/calendar/status."""
    params: Dict[str, Any] = {"market": market.upper()}
    if ticker:
        params["ticker"] = _normalize_quant_ticker(ticker)
    res = _get_json("/api/v1/market/calendar/status", params=params)
    return res if isinstance(res, dict) else {}


def fetch_market_holidays(market: str = "TW", limit: int = 10) -> List[Dict[str, Any]]:
    """Fetch annual exchange holidays from /api/v1/market/calendar/holidays."""
    res = _get_json("/api/v1/market/calendar/holidays", params={"market": market.upper(), "limit": limit})
    return res if isinstance(res, list) else []


def fetch_earnings_call_calendar(year: Optional[int] = None, month: Optional[int] = None, market: str = "ALL") -> Dict[str, Any]:
    """Fetch monthly aggregated earnings call calendar (/api/v1/earnings-call/calendar)."""
    params: Dict[str, Any] = {"market": market.upper()}
    if year:
        params["year"] = year
    if month:
        params["month"] = month
    res = _get_json("/api/v1/earnings-call/calendar", params=params)
    return res if isinstance(res, dict) else {}


def fetch_stock_performance(ticker: Optional[str] = None, window: int = 60) -> Dict[str, Any]:
    """Fetch historical forecast performance for one stock or top stocks."""
    clean_ticker = _normalize_quant_ticker(ticker) if ticker else None
    cache_key = f"perf_stock:{clean_ticker or 'ALL'}:{window}"
    cached = _perf_stocks_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        if clean_ticker:
            res = _get_json(f"/api/v1/performance/tickers/{quote(clean_ticker, safe='')}", params={"window": window})
        else:
            res = _get_json("/api/v1/performance/stocks", params={"window": window, "limit": 10})
        if isinstance(res, dict):
            _perf_stocks_cache.set(cache_key, res)
            return res
        return _perf_stocks_cache.get_stale(cache_key) or {}

    return _sd_singleflight.run(cache_key, _fetch)


def fetch_platform_stats() -> Dict[str, Any]:
    """Fetch DuckDB global stats (/api/v1/stats/summary) and active time-series models (/api/v1/models)."""
    cache_key = "platform_stats"
    cached = _platform_stats_cache.get(cache_key)
    if cached is not None:
        return cached

    def _fetch():
        summary = _get_json("/api/v1/stats/summary") or {}
        models = _get_json("/api/v1/models") or []
        cal_status = _get_json("/api/v1/market/calendar/status", params={"market": "TW"}) or {}
        data = {
            "summary": summary if isinstance(summary, dict) else {},
            "models": models if isinstance(models, list) else [],
            "tw_calendar_status": cal_status if isinstance(cal_status, dict) else {},
        }
        if summary or models:
            _platform_stats_cache.set(cache_key, data)
            return data
        return _platform_stats_cache.get_stale(cache_key) or data

    return _sd_singleflight.run(cache_key, _fetch)


def manage_quant_alerts(action: str = "list", ticker: Optional[str] = None, target_price: Optional[float] = None, alert_id: Optional[str] = None) -> Dict[str, Any]:
    """Interact with /api/v1/alerts (requires STOCKDATA_API_KEY)."""
    act = str(action or "list").strip().lower()
    if act in ("create", "add", "post"):
        body: Dict[str, Any] = {"ticker": _normalize_quant_ticker(ticker or "")}
        if target_price is not None:
            body["target_price"] = target_price
        status, res = _post_json("/api/v1/alerts", json_body=body)
    elif act == "check":
        status, res = _post_json("/api/v1/alerts/check", json_body={})
    elif act in ("delete", "remove") and alert_id:
        status, res = _request_json("DELETE", f"/api/v1/alerts/{quote(str(alert_id), safe='')}")
    else:
        status, res = _request_json("GET", "/api/v1/alerts")

    if status == 401:
        return {
            "success": False,
            "auth_required": True,
            "message": "StockData 價格警示端點 (/api/v1/alerts) 需要認證，請設定環境變數 STOCKDATA_API_KEY。",
        }
    return {"success": 200 <= status < 300, "status_code": status, "data": res}


def fetch_candlestick_patterns(
    ticker: str,
    lookback_bars: int = 60,
    recent_window: int = 5,
    direction: str = "all",
    include_top_wick: bool = True,
) -> Dict[str, Any]:
    """Fetch 61 TA-Lib candlestick patterns + Top-Wick volume surge from /api/v1/market/patterns/{ticker}."""
    clean_ticker = ticker.strip().upper()
    if clean_ticker.isdigit() and 4 <= len(clean_ticker) <= 6:
        clean_ticker = f"{clean_ticker}.TW"
    res = _get_json(
        f"/api/v1/market/patterns/{quote(clean_ticker, safe='')}",
        params={
            "lookback_bars": lookback_bars,
            "recent_window": recent_window,
            "direction": direction,
            "include_top_wick": str(include_top_wick).lower(),
        },
    )
    return res if isinstance(res, dict) else {"success": False, "ticker": clean_ticker, "available": False}


# Re-export pure Telegram HTML card formatters for 100% backward compatibility
from tools.stockdata_formatters import (
    format_broker_summary_markdown,
    format_calendar_markdown,
    format_canary_health_markdown,
    format_discovery_markdown,
    format_industry_chain_markdown,
    format_institutional_flow_markdown,
    format_macro_regime_markdown,
    format_model_performance_markdown,
    format_optimize_weights_markdown,
    format_platform_stats_markdown,
    format_podcast_intel_markdown,
    format_portfolio_risk_xray_markdown,
    format_resonance_markdown,
    format_stock_history_markdown,
    format_timesfm_markdown,
    format_tri_bullish_markdown,
    format_watchlist_markdown,
    format_xuantie_markdown,
)

# Re-export LangChain @tool wrappers for 100% backward compatibility
from tools.stockdata_tools import (
    get_macro_regime_analysis,
    get_resonance_picks,
    get_timesfm_predictions_tool,
    get_xuantie_pullback_picks,
    get_broker_branch_trades,
    get_market_investing_calendars,
    get_timestral_predictions_tool,
    get_moirai_predictions_tool,
    get_quant_screen_picks,
    get_signal_alignment_tool,
    get_upcoming_earnings_calls_tool,
    get_ticker_earnings_calls_tool,
    get_company_network_tool,
    get_clef_stock_verdict_tool,
    get_market_live_sessions_tool,
    get_industry_chain,
    get_tri_bullish_predictions_tool,
    get_discovery_signals_tool,
    get_portfolio_risk_xray_tool,
    get_stock_history_trajectory_tool,
    get_model_performance_scorecard_tool,
    get_canary_health_tool,
    get_podcast_intel_tool,
    get_watchlist_tool,
    get_optimize_weights_tool,
    get_stockdata_institutional_flow_tool,
    get_platform_stats_and_models_tool,
    manage_watchlist_tool,
    get_stock_candlestick_patterns,
)
