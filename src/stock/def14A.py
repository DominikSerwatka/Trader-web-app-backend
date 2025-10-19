# src/sec/def14a.py
import re, time, requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

UA = {"User-Agent": "twoj-email@domena.com AlignmentTool/1.0"}

def get_cik10_for_ticker(ticker: str) -> str:
    j = requests.get("https://www.sec.gov/files/company_tickers.json", headers=UA, timeout=30).json()
    t = ticker.upper()
    for _, row in j.items():
        if row["ticker"] == t:
            return str(row["cik_str"]).zfill(10)
    raise ValueError("Ticker not found")

def get_latest_def14a_doc(cik10: str) -> dict:
    sub = requests.get(f"https://data.sec.gov/submissions/CIK{cik10}.json", headers=UA, timeout=30).json()
    r = sub["filings"]["recent"]
    for i, form in enumerate(r["form"]):
        if form.upper() == "DEF 14A":
            acc = r["accessionNumber"][i].replace("-", "")
            prim = r["primaryDocument"][i]
            base = f"https://www.sec.gov/Archives/edgar/data/{int(sub['cik']):d}/{acc}/"
            # spróbuj index.json żeby znaleźć właściwy html
            idx = requests.get(base + "index.json", headers=UA, timeout=30).json()
            items = [it["name"] for it in idx.get("directory", {}).get("item", [])]
            # heurystyka wyboru pliku
            htmls = [n for n in items if n.lower().endswith((".htm",".html")) and "def14a" in n.lower()]
            if not htmls:
                htmls = [n for n in items if n.lower().endswith((".htm",".html"))]
            if not htmls:
                raise RuntimeError("No DEF14A HTML in index")
            return {"filed": r["filingDate"][i], "doc_url": base + htmls[0]}
    raise RuntimeError("No DEF 14A found in recent filings")

# src/sec/def14a.py (cd.)
def _text(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)) if el else ""

def parse_summary_comp_table(html_bytes: bytes) -> list[dict]:
    soup = BeautifulSoup(html_bytes, "html.parser")
    tables = soup.find_all("table")
    results = []

    # szukaj tabeli z kolumnami Name ... Total
    def looks_like_sct(tbl):
        head_txt = _text(tbl)
        return ("Summary Compensation" in head_txt or "Name and Principal Position" in head_txt) and "Total" in head_txt

    candidates = [t for t in tables if looks_like_sct(t)]
    if not candidates and tables:
        # fallback: pierwsza tabela zawierająca "Total" i "Name"
        candidates = [t for t in tables if "Total" in _text(t) and "Name" in _text(t)]

    if not candidates:
        return results

    for tbl in candidates:
        rows = tbl.find_all("tr")
        # znajdź indeks kolumn
        header_cells = [c for c in rows[0].find_all(["th","td"])]
        headers = [_text(c).lower() for c in header_cells]
        def find_col(keywords):  # np. ["name","principal position"]
            for i, h in enumerate(headers):
                if all(k in h for k in keywords):
                    return i
            return None
        idx_name = find_col(["name"])
        idx_total = find_col(["total"])

        # jeśli brak headerów w pierwszym wierszu, spróbuj skleić kilka pierwszych tr
        if idx_name is None or idx_total is None:
            # spróbuj zebrać nagłówki z pierwszych 2–3 wierszy
            merged = " ".join(_text(r) for r in rows[:3]).lower()
            # nieidealne, ale na MVP wystarczy
            idx_name = idx_name or 0

        for r in rows[1:]:
            cells = r.find_all(["td","th"])
            if len(cells) < 2:
                continue
            name = _text(cells[idx_name]) if idx_name is not None and idx_name < len(cells) else _text(cells[0])
            total_txt = _text(cells[idx_total]) if idx_total is not None and idx_total < len(cells) else ""
            # wyciągnij liczbę
            m = re.search(r"[\$]?\s*([0-9][0-9,\.]*)", total_txt.replace(",", ""))
            total = None
            if m:
                try:
                    total = float(m.group(1))
                except:
                    pass
            if name and total:
                results.append({"name": name, "total_comp_usd": total})
    return results

def get_def14a_compensation_for_ticker(ticker: str) -> dict:
    cik10 = get_cik10_for_ticker(ticker)
    doc = get_latest_def14a_doc(cik10)
    r = requests.get(doc["doc_url"], headers=UA, timeout=30)
    r.raise_for_status()
    comp = parse_summary_comp_table(r.content)
    return_data = {"filed": doc["filed"], "doc_url": doc["doc_url"], "compensation": comp}
    print(return_data)
    return return_data

# get_def14a_compensation_for_ticker(ticker="TSLA")

# 'https://www.sec.gov/Archives/edgar/data/320193/000130817925000008/aapl4359751-def14a.htm'
# 'https://www.sec.gov/Archives/edgar/data/1318605/000110465925090866/tm252289-12_def14a.htm'