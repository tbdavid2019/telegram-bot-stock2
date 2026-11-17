import io
import re
import time
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import pandas as pd
import requests

from tools.cache_util import SingleFlight

try:
    from zoneinfo import ZoneInfo
    TAIPEI_TZ = ZoneInfo("Asia/Taipei")
except Exception:  # pragma: no cover
    from datetime import timezone
    TAIPEI_TZ = timezone(timedelta(hours=8))

logger = logging.getLogger(__name__)

TW_STOCKER_BASE_URL = "https://raw.githubusercontent.com/voidful/tw_stocker/main/data"
TWSE_STOCK_DAY_URL = "https://www.twse.com.tw/exchangeReport/STOCK_DAY"
TPEX_TRADING_STOCK_URL = "https://www.tpex.org.tw/www/zh-tw/afterTrading/tradingStock"

_tw_cache: Dict[str, Dict[str, Any]] = {}
_tw_singleflight = SingleFlight()

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}


def clean_tw_ticker(ticker: str) -> str:
    """Extract pure stock code from ticker (e.g. 2330.TW -> 2330)."""
    match = re.search(r"(\d{4,6})", str(ticker))
    if match:
        return match.group(1)
    return str(ticker).replace(".TW", "").replace(".TWO", "").strip()


def _parse_roc_date(raw_date: Any) -> Optional[pd.Timestamp]:
    """Convert ROC date string like '115/11/16' or '115/11/16*' to Asia/Taipei Timestamp."""
    text = str(raw_date or "").strip().rstrip("*").strip()
    parts = text.split("/")
    if len(parts) != 3:
        return None
    try:
        year = int(parts[0])
        if year < 1911:
            year += 1911
        month = int(parts[1])
        day = int(parts[2])
        return pd.Timestamp(year=year, month=month, day=day, tz=TAIPEI_TZ)
    except Exception:
        return None


def _parse_tw_float(raw_val: Any) -> Optional[float]:
    """Parse comma-formatted Taiwan price/volume string to float."""
    if raw_val is None:
        return None
    text = str(raw_val).replace(",", "").strip()
    if not text or text in ("--", "-", "X", "除權息"):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _recent_month_starts(months: int = 3) -> List[datetime]:
    """Return the first-of-month datetimes for the last N months in Asia/Taipei."""
    now = datetime.now(TAIPEI_TZ)
    y, m = now.year, now.month
    result: List[datetime] = []
    for _ in range(max(1, months)):
        result.append(datetime(y, m, 1, tzinfo=TAIPEI_TZ))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    result.reverse()
    return result


def _rows_to_ohlcv_df(rows: List[Dict[str, Any]]) -> Optional[pd.DataFrame]:
    """Normalize parsed OHLCV dict rows into a clean Asia/Taipei DatetimeIndex DataFrame."""
    if not rows:
        return None
    df = pd.DataFrame(rows)
    df = df.dropna(subset=["Date", "Close"]).drop_duplicates(subset=["Date"]).sort_values("Date")
    if df.empty:
        return None
    df = df.set_index("Date")
    for col in ("Open", "High", "Low", "Close", "Volume"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["Close"])
    if df.empty:
        return None
    df["Adj Close"] = df["Close"]
    return df[["Open", "High", "Low", "Close", "Adj Close", "Volume"]]


def _fetch_twse_ohlcv(code: str, months: int = 3) -> Optional[pd.DataFrame]:
    """Fetch live daily OHLCV from TWSE official STOCK_DAY endpoint."""
    rows: List[Dict[str, Any]] = []
    for dt_month in _recent_month_starts(months):
        params = {
            "response": "json",
            "date": dt_month.strftime("%Y%m01"),
            "stockNo": code,
        }
        try:
            resp = requests.get(TWSE_STOCK_DAY_URL, params=params, headers=BROWSER_HEADERS, timeout=6.0)
            if resp.status_code != 200:
                continue
            payload = resp.json()
            if payload.get("stat") != "OK":
                continue
            for row in payload.get("data") or []:
                if not isinstance(row, list) or len(row) < 7:
                    continue
                ts = _parse_roc_date(row[0])
                vol = _parse_tw_float(row[1])
                op = _parse_tw_float(row[3])
                hi = _parse_tw_float(row[4])
                lo = _parse_tw_float(row[5])
                cl = _parse_tw_float(row[6])
                if ts is not None and cl is not None:
                    rows.append({
                        "Date": ts,
                        "Open": op if op is not None else cl,
                        "High": hi if hi is not None else cl,
                        "Low": lo if lo is not None else cl,
                        "Close": cl,
                        "Volume": vol if vol is not None else 0.0,
                    })
        except Exception as e:
            logger.debug(f"TWSE STOCK_DAY failed for {code} ({dt_month:%Y%m}): {e}")
    return _rows_to_ohlcv_df(rows)


def _fetch_tpex_ohlcv(code: str, months: int = 3) -> Optional[pd.DataFrame]:
    """Fetch live daily OHLCV from TPEx official tradingStock JSON endpoint."""
    rows: List[Dict[str, Any]] = []
    for dt_month in _recent_month_starts(months):
        params = {
            "code": code,
            "date": dt_month.strftime("%Y/%m/01"),
            "response": "json",
        }
        try:
            resp = requests.get(TPEX_TRADING_STOCK_URL, params=params, headers=BROWSER_HEADERS, timeout=6.0)
            if resp.status_code != 200:
                continue
            payload = resp.json()
            tables = payload.get("tables") or []
            if not tables or not isinstance(tables[0], dict):
                continue
            for row in tables[0].get("data") or []:
                if not isinstance(row, list) or len(row) < 7:
                    continue
                ts = _parse_roc_date(row[0])
                lots = _parse_tw_float(row[1])  # 成交張數 (1 lot = 1000 shares)
                op = _parse_tw_float(row[3])
                hi = _parse_tw_float(row[4])
                lo = _parse_tw_float(row[5])
                cl = _parse_tw_float(row[6])
                if ts is not None and cl is not None:
                    rows.append({
                        "Date": ts,
                        "Open": op if op is not None else cl,
                        "High": hi if hi is not None else cl,
                        "Low": lo if lo is not None else cl,
                        "Close": cl,
                        "Volume": (lots * 1000.0) if lots is not None else 0.0,
                    })
        except Exception as e:
            logger.debug(f"TPEx tradingStock failed for {code} ({dt_month:%Y/%m}): {e}")
    return _rows_to_ohlcv_df(rows)


def _fetch_tw_stocker_archive_df(code: str) -> Optional[pd.DataFrame]:
    """Legacy fallback: fetch historical CSV from voidful/tw_stocker (archived 2026-07)."""
    url = f"{TW_STOCKER_BASE_URL}/{code}.csv"
    try:
        headers = {"User-Agent": "telegram-bot-stock2/tw_stocker"}
        resp = requests.get(url, headers=headers, timeout=6.0)
        if resp.status_code != 200:
            logger.warning(f"tw_stocker: {code}.csv not found (status {resp.status_code})")
            return None

        df = pd.read_csv(io.StringIO(resp.text))
        if df.empty:
            return None

        date_col = None
        for col in ["Date", "Datetime", "date", "datetime"]:
            if col in df.columns:
                date_col = col
                break

        if not date_col:
            logger.warning(f"tw_stocker: No date column in {code}.csv")
            return None

        df[date_col] = pd.to_datetime(df[date_col], errors="coerce", utc=True)
        try:
            df[date_col] = df[date_col].dt.tz_convert("Asia/Taipei")
        except Exception:
            pass
        df = df.dropna(subset=[date_col]).sort_values(by=date_col)

        if "Datetime" in df.columns or "datetime" in df.columns or len(df) > 1000:
            df = df.set_index(date_col)
            for col in ["Open", "High", "Low", "Close", "Volume"]:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce")

            daily_df = df.resample("1D").agg({
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
                "Volume": "sum",
            }).dropna(subset=["Close"])

            if "Adj Close" not in daily_df.columns:
                daily_df["Adj Close"] = daily_df["Close"]
            df_final = daily_df
        else:
            df = df.set_index(date_col)
            for col in ["Open", "High", "Low", "Close", "Adj Close", "Volume"]:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
            if "Adj Close" not in df.columns and "Close" in df.columns:
                df["Adj Close"] = df["Close"]
            df_final = df

        if not df_final.empty:
            logger.info(f"Loaded {len(df_final)} archive rows for {code} from voidful/tw_stocker.")
            return df_final.copy()
    except Exception as e:
        logger.warning(f"Error fetching from tw_stocker archive for {code}: {e}")
    return None


def fetch_tw_stocker_df(ticker: str, months: int = 3) -> Optional[pd.DataFrame]:
    """
    Fetch Taiwan OHLCV dataframe fallback with 5-minute in-memory cache.

    Priority:
    1. Live TWSE official STOCK_DAY / TPEx tradingStock JSON (up-to-date daily bars)
    2. Legacy voidful/tw_stocker GitHub CSV archive (archived 2026-07)
    """
    ticker_upper = str(ticker or "").upper()
    code = clean_tw_ticker(ticker_upper)
    if not code:
        return None

    is_otc = ".TWO" in ticker_upper
    cache_key = f"tw_ohlcv:{code}:{months}:{'TWO' if is_otc else 'TW'}"
    now = time.time()
    cached = _tw_cache.get(cache_key)
    if cached and (now - cached["time"] < 300):
        return cached["df"].copy()

    def _load() -> Optional[pd.DataFrame]:
        df_live = None
        if is_otc:
            df_live = _fetch_tpex_ohlcv(code, months=months)
            if df_live is None or df_live.empty:
                df_live = _fetch_twse_ohlcv(code, months=months)
        else:
            df_live = _fetch_twse_ohlcv(code, months=months)
            if df_live is None or df_live.empty:
                df_live = _fetch_tpex_ohlcv(code, months=months)

        if df_live is not None and not df_live.empty:
            _tw_cache[cache_key] = {"time": time.time(), "df": df_live}
            logger.info(f"Successfully loaded {len(df_live)} live TWSE/TPEx daily rows for {code}.")
            return df_live.copy()

        df_archive = _fetch_tw_stocker_archive_df(code)
        if df_archive is not None and not df_archive.empty:
            _tw_cache[cache_key] = {"time": time.time(), "df": df_archive}
            return df_archive.copy()

        return None

    return _tw_singleflight.run(cache_key, _load)
