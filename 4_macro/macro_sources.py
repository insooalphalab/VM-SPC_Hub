"""매크로 수집 함수 — KIS_auto 월간_매크로섹터분석.py에서 허브가 쓰는 세 묶음(지표 L1 · L2 · 메모리 L3)만 남긴 것(2026-12-24).

부르는 곳: export_exchange.py(collect_l1_data · collect_l2_data · collect_l3_dram), collect_ext.py(FRED 접속).
엑셀 만들기 · 관세청 · 네이버 뉴스 · 섹터 시트는 허브가 쓰지 않아 뺐다. 원본은 KIS_auto 저장소에 그대로 있다.
"""
import sys, time, io
import requests
from datetime import datetime, timedelta

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

try:
    import pandas as pd
except ImportError as e:
    print(f"❌ 필수 패키지 없음: {e}\npip install pandas 실행 후 재시도")
    sys.exit(1)

try:
    import yfinance as yf
except ImportError:
    print("❌ yfinance 없음: pip install yfinance")
    sys.exit(1)

try:
    from fredapi import Fred
    FRED_AVAILABLE = True
except ImportError:
    print("⚠️  fredapi 없음. L1 FRED 데이터 건너뜀. (pip install fredapi)")
    FRED_AVAILABLE = False

try:
    from bs4 import BeautifulSoup
    BS4_AVAILABLE = True
except ImportError:
    print("⚠️  beautifulsoup4 없음. L3 DRAM 스크래핑 건너뜀. (pip install beautifulsoup4 lxml)")
    BS4_AVAILABLE = False
from kis_config import require   # .env에서 읽음

FRED_API_KEY   = require("FRED_API_KEY")


# ============================================================
# ========== LEVEL 1: 위험 관리 (Risk-Off 판독기) =============
# ============================================================

def collect_l1_data(freq="W-FRI"):
    """
    L1 수집: HY스프레드(FRED), 미국/일본 장기금리(yfinance+FRED), VIX(yfinance)
    반환: dict with keys 'rates', 'credit'
    freq=None 이면 리샘플 없이 일별 시리즈(키 이름 "weekly"는 기존 엑셀 코드 호환용으로 유지)
    """
    print("\n" + "=" * 60)
    print("  [L1] 위험 관리 데이터 수집")
    print("=" * 60)

    end   = datetime.today()
    start = end - timedelta(days=365 * 2)
    s_str = start.strftime("%Y-%m-%d")

    # ── yfinance: 미국 금리, VIX ────────────────────────────────
    yf_tickers = {
        "^TNX":   ("미국10Y금리(%)",  "US_10Y"),
        "^TYX":   ("미국30Y금리(%)",  "US_30Y"),
        "^VIX":   ("VIX공포지수",     "VIX"),
        "KRW=X":  ("원/달러환율",     "USDKRW"),
    }
    rates = {}
    for ticker, (kor, key) in yf_tickers.items():
        try:
            df = yf.download(ticker, start=s_str, end=end.strftime("%Y-%m-%d"),
                             progress=False, auto_adjust=True)
            if df.empty:
                continue
            if isinstance(df.columns, pd.MultiIndex):
                col = [c for c in df.columns if c[0] == 'Close']
                series = df[col[0]] if col else None
            else:
                series = df['Close']
            if series is None:
                continue
            series.index = pd.to_datetime(series.index)
            # 주간(W-FRI) 마지막값
            weekly = series.resample(freq).last().dropna() if freq else series.dropna()
            rates[key] = {"kor": kor, "weekly": weekly}
            print(f"  ✅ {ticker} ({kor}): {len(weekly)}주")
        except Exception as e:
            print(f"  ❌ {ticker}: {e}")
        time.sleep(0.3)

    # ── FRED: 일본 10Y, HY스프레드, 금리역전 ────────────────────
    credit = {}
    if FRED_AVAILABLE:
        fred_series = {
            "IRLTLT01JPM156N": ("일본10Y금리(%)",    "JP_10Y"),
            "BAMLH0A0HYM2":    ("HY스프레드(%)",     "HY"),
            "DGS2":            ("미국2Y금리(%)",     "US_2Y"),
            "T10Y2Y":          ("10Y-2Y역전(%)",     "INVERT_10Y2Y"),
            "T10Y3M":          ("10Y-3M역전(%)",     "INVERT_10Y3M"),
            "BAMLC0A4CBBB":    ("BBB스프레드(%)",    "BBB"),
        }
        try:
            fred = Fred(api_key=FRED_API_KEY)
            for sid, (kor, key) in fred_series.items():
                try:
                    s = fred.get_series(sid, observation_start=s_str)
                    s.index = pd.to_datetime(s.index)
                    weekly = s.resample(freq).last().dropna() if freq else s.dropna()
                    credit[key] = {"kor": kor, "weekly": weekly}
                    print(f"  ✅ FRED {sid} ({kor}): {len(weekly)}주")
                    time.sleep(0.4)
                except Exception as e:
                    print(f"  ❌ FRED {sid}: {e}")
        except Exception as e:
            print(f"  ❌ FRED 전체 오류: {e}")

    return {"rates": rates, "credit": credit}


# ============================================================
# ========== LEVEL 2 데이터 수집 ==============================
# ============================================================

def collect_l2_data(freq="W-FRI", skip=()):
    """L2 수집: 구리/WTI/금/DXY/환율/KOSPI/S&P500 (yfinance 주간)
    freq=None 이면 일별, skip 에 든 key(예: KOSPI · SPX)는 받지 않는다."""
    print("\n" + "=" * 60)
    print("  [L2] 경기 방향성 데이터 수집")
    print("=" * 60)

    end   = datetime.today()
    start = end - timedelta(days=365 * 2)
    s_str = start.strftime("%Y-%m-%d")

    yf_tickers = {
        "HG=F":     ("구리($/파운드)",   "COPPER"),
        "CL=F":     ("WTI원유($/배럴)",  "WTI"),
        "GC=F":     ("금($/온스)",       "GOLD"),
        "DX-Y.NYB": ("달러인덱스(DXY)", "DXY"),
        "KRW=X":    ("원/달러환율",      "USDKRW"),
        "^KS11":    ("KOSPI",            "KOSPI"),
        "SPY":      ("S&P500",           "SPX"),
    }

    results = {}
    for ticker, (kor, key) in yf_tickers.items():
        if key in skip:
            continue
        try:
            df = yf.download(ticker, start=s_str, end=end.strftime("%Y-%m-%d"),
                             progress=False, auto_adjust=True)
            if df.empty:
                continue
            if isinstance(df.columns, pd.MultiIndex):
                col = [c for c in df.columns if c[0] == 'Close']
                series = df[col[0]] if col else None
            else:
                series = df['Close']
            if series is None:
                continue
            series.index = pd.to_datetime(series.index)
            weekly = series.resample(freq).last().dropna() if freq else series.dropna()
            results[key] = {"kor": kor, "weekly": weekly}
            print(f"  ✅ {ticker} ({kor}): {len(weekly)}주")
        except Exception as e:
            print(f"  ❌ {ticker}: {e}")
        time.sleep(0.3)

    return results


def collect_l3_dram():
    """DRAMeXchange 스크래핑: DRAM/NAND/GDDR 현물가"""
    if not BS4_AVAILABLE:
        print("  ⚠️  bs4 없음 → DRAM 스크래핑 건너뜀")
        return {}

    print("\n  [L3] DRAMeXchange 현물가 스크래핑...")
    url = "https://www.dramexchange.com/"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
    }
    try:
        res  = requests.get(url, headers=headers, timeout=15)
        res.raise_for_status()
        soup = BeautifulSoup(res.text, 'lxml')
    except Exception as e:
        print(f"  ❌ DRAMeXchange 접속 실패: {e}")
        return {}

    sections = soup.find_all('div', class_='left_tab')
    result   = {}
    for sec in sections:
        title_node = sec.find(class_='title_left')
        if not title_node:
            continue
        title    = title_node.get_text(strip=True)
        time_node= sec.find(class_='tab_time')
        last_upd = ""
        if time_node:
            last_upd = time_node.get_text(strip=True).replace('Price Notice', '').strip()
        target_tbl = None
        for tbl in sec.find_all('table'):
            text = tbl.get_text(separator=' ')
            if "Item" in text and ("High" in text or "Average" in text):
                target_tbl = tbl
                break
        if not target_tbl:
            continue
        try:
            df = pd.read_html(io.StringIO(str(target_tbl)))[0]
            if df.iloc[0].astype(str).str.contains("Item", case=False).any():
                df.columns = df.iloc[0]
                df = df[1:].reset_index(drop=True)
            df.dropna(how='all', inplace=True)
            df = df.loc[:, df.notna().any()]
            if 'History' in df.columns:
                df.drop(columns=['History'], inplace=True)
            if df.empty or 'Item' not in df.columns:
                continue
            result[title] = {"last_update": last_upd, "df": df}
            print(f"  ✅ {title}: {len(df)}개 품목")
        except Exception as e:
            print(f"  ❌ {title} 파싱 오류: {e}")

    return result
