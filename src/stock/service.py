from typing import Dict, Any, List

from sqlalchemy.orm import Session
from src.auth.model import TokenData
from src.stock.model import TickerInfo, AlignmentRatioInfo, CLevelExecutiveInfo, ReturnInfo
import yfinance as yf
from src.stock.data_getter import get_data

DEMO_DATA: Dict[str, Dict[str, Any]] = {
    "AAPL": {
        "company_name": "Apple Inc.",
        "executives": [
            {"first_name": "Tim", "last_name": "Cook", "shares": 3200000, "annual_pay_usd": 9900000.0},
            # dodaj kolejnych: CFO, COO, itd.
        ]
    },
    "MSFT": {
        "company_name": "Microsoft Corporation",
        "executives": [
            {"first_name": "Satya", "last_name": "Nadella", "shares": 830000, "annual_pay_usd": 15000000.0},
        ]
    }
}

def _last_price(ticker: str) -> float:
    t = yf.Ticker(ticker)
    price = t.fast_info.get("last_price")
    if price is None:
        hist = t.history(period="1d")
        if hist.empty:
            raise ValueError(f"Brak ceny dla {ticker}")
        price = float(hist["Close"].iloc[-1])
    print(price)
    return float(price)



def get_alignment_ratio_service(ticker: str, number: int) -> ReturnInfo:
    key = ticker.upper()
    print(key)
    data = get_data(ticker=key, limit=number)
    return data
