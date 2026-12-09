"""
kuresel_veri.py — BIST ile dis piyasalar calismasi icin kuresel seriler (Yahoo, yfinance).

Gunluk (1990->): S&P 500, Nasdaq Bileşik, VIX, dolar endeksi, EEM, ABD 10 yil faizi, Brent, altin.
Saatlik (60 dk, Yahoo'nun verdigi son ~730 gun): S&P 500, Nasdaq, VIX, dolar endeksi,
S&P ve Nasdaq vadelileri (ES=F, NQ=F; neredeyse 24 saat islem gorur), Brent.

Yalnizca kuresel seriler yazilir; BIST verisi bu repoya girmez (BIST tarafi ozel arsivde, analiz orada yapilir).
Cikti: sonuclar/kuresel/gunluk_<ad>.csv, saatlik_<ad>.csv (zaman UTC), ozet.json
Calistirma: GitHub Actions (.github/workflows/kuresel.yml) — kuresel/ altinda push ya da elle.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

KLASOR = Path(__file__).resolve().parent.parent
CIKTI = KLASOR / "sonuclar" / "kuresel"

GUNLUK = {"sp500": "^GSPC", "nasdaq": "^IXIC", "vix": "^VIX", "dxy": "DX-Y.NYB", "eem": "EEM",
          "abd10y": "^TNX", "brent": "BZ=F", "altin": "GC=F"}
SAATLIK = {"sp500": "^GSPC", "nasdaq": "^IXIC", "vix": "^VIX", "dxy": "DX-Y.NYB",
           "es_vadeli": "ES=F", "nq_vadeli": "NQ=F", "brent": "BZ=F"}


def duzle(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower)[[c for c in ("open", "high", "low", "close", "volume") if c in df.rename(columns=str.lower).columns]]
    return df[~df.index.duplicated(keep="last")].sort_index()


def indir(tk: str, **kw) -> pd.DataFrame:
    import yfinance as yf
    df = yf.download(tk, auto_adjust=True, progress=False, threads=False, **kw)
    if df is None or len(df) == 0:
        raise RuntimeError("bos cevap")
    return duzle(df)


def kos() -> int:
    CIKTI.mkdir(parents=True, exist_ok=True)
    ozet = {"uretim_zamani_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "gunluk": {}, "saatlik": {}, "hatali": {}}
    for ad, tk in GUNLUK.items():
        try:
            df = indir(tk, start="1990-01-01", interval="1d")
            df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
            df.index.name = "tarih"
            df.round(6).to_csv(CIKTI / f"gunluk_{ad}.csv")
            ozet["gunluk"][ad] = {"ticker": tk, "satir": len(df), "ilk": str(df.index[0].date()), "son": str(df.index[-1].date())}
            print(f"[gunluk] {ad:10s} {tk:9s} {len(df):6d} satir {df.index[0].date()} -> {df.index[-1].date()}")
        except Exception as e:
            ozet["hatali"][f"gunluk_{ad}"] = f"{tk}: {type(e).__name__}: {e}"
            print(f"[gunluk] {ad} {tk} HATA {type(e).__name__}: {e}")
    for ad, tk in SAATLIK.items():
        try:
            df = indir(tk, period="729d", interval="60m")
            idx = pd.to_datetime(df.index)
            idx = idx.tz_convert("UTC") if idx.tz is not None else idx.tz_localize("UTC")
            df.index = idx.tz_localize(None)
            df.index.name = "zaman_utc"
            df.round(6).to_csv(CIKTI / f"saatlik_{ad}.csv")
            ozet["saatlik"][ad] = {"ticker": tk, "satir": len(df), "ilk": str(df.index[0]), "son": str(df.index[-1])}
            print(f"[saatlik] {ad:10s} {tk:9s} {len(df):6d} satir {df.index[0]} -> {df.index[-1]}")
        except Exception as e:
            ozet["hatali"][f"saatlik_{ad}"] = f"{tk}: {type(e).__name__}: {e}"
            print(f"[saatlik] {ad} {tk} HATA {type(e).__name__}: {e}")
    (CIKTI / "ozet.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1), encoding="utf-8")
    basarili = len(ozet["gunluk"]) + len(ozet["saatlik"])
    print(f"bitti: {basarili} seri, {len(ozet['hatali'])} hata")
    return 0 if basarili else 1


if __name__ == "__main__":
    sys.exit(kos())
