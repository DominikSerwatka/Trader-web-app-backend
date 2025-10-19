import requests, json

UA = {"User-Agent": "twoj-email@domena.com AlignmentTool/0.1"}

def get_cik_for_ticker(ticker: str) -> str:
    # 1) mapowanie ticker -> CIK
    j = requests.get("https://www.sec.gov/files/company_tickers.json", headers=UA, timeout=30).json()
    # plik ma klucze numeryczne; znajdź wpis z tickerem (uppercase)
    ticker = ticker.upper()
    for _, row in j.items():
        if row["ticker"] == ticker:
            return str(row["cik_str"]).zfill(10)
    raise ValueError("Ticker nie znaleziony")
'0000320193'
def get_recent_forms_4(cik10: str, limit=5):
    # 2) submissions dla spółki
    sub = requests.get(f"https://data.sec.gov/submissions/CIK{cik10}.json", headers=UA, timeout=30).json()
    out = []
    recent = sub["filings"]["recent"]
    for i, form in enumerate(recent["form"]):
        if form in ("4", "4/A", "3", "5", "5/A"):    # jeśli chcesz tylko 4 → usuń inne
            acc = recent["accessionNumber"][i].replace("-", "")
            prim = recent["primaryDocument"][i]
            url = f"https://www.sec.gov/Archives/edgar/data/{int(sub['cik']):d}/{acc}/{prim}"
            out.append({"form": form, "filed": recent["filingDate"][i], "url": url})
        if len(out) >= limit:
            break
    return out

# if __name__ == "__main__":
#     cik = get_cik_for_ticker("AAPL")
#     forms = get_recent_forms_4(cik, limit=15)
#     print(json.dumps(forms, indent=2))
