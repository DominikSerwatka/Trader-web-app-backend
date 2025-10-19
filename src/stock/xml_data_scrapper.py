import re, time, requests, json
from urllib.parse import urljoin

UA = {"User-Agent": "twoj-email@domena.com AlignmentTool/0.1"}

def get_cik_for_ticker(ticker: str) -> str:
    j = requests.get("https://www.sec.gov/files/company_tickers.json", headers=UA, timeout=30).json()
    ticker = ticker.upper()
    for _, row in j.items():
        if row["ticker"] == ticker:
            return str(row["cik_str"]).zfill(10)
    raise ValueError("Ticker nie znaleziony")

def _dir_index_json_url(cik10: str, accession_no_nodash: str) -> str:
    # /Archives/edgar/data/{CIK}/{ACCESSION}/index.json
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik10):d}/{accession_no_nodash}/index.json"

def _pick_best_xml_file(items: list[dict]) -> str | None:
    # heurystyka – najpierw pliki typowe dla Form 4 XML
    preferred = []
    fallback = []
    for it in items:
        name = it.get("name", "").lower()
        if not name.endswith(".xml"):
            continue
        if any(k in name for k in ("doc4", "form4", "ownership", "f345", "primary_doc")):
            preferred.append(it["name"])
        else:
            fallback.append(it["name"])
    if preferred:
        # weź najkrótszą / najprostszą nazwę
        return sorted(preferred, key=len)[0]
    return sorted(fallback, key=len)[0] if fallback else None

def _try_extract_xml_from_bytes(b: bytes) -> bytes | None:
    # gdy dostaliśmy .htm/.txt – wytnij blok XML
    text = b.decode("utf-8", errors="ignore")
    m = re.search(r'(<ownershipDocument[\\s\\S]*?</ownershipDocument>)', text, flags=re.IGNORECASE)
    if m:
        return m.group(1).encode("utf-8")
    m2 = re.search(r'<XML>([\\s\\S]*?)</XML>', text, flags=re.IGNORECASE)
    if m2 and "<ownershipDocument" in m2.group(1):
        return m2.group(1).encode("utf-8")
    return None

def _looks_like_xml(b: bytes) -> bool:
    sniff = b.strip()[:200].lower()
    return sniff.startswith(b"<?xml") or b"<ownershipdocument" in sniff

def resolve_form4_to_xml_url(doc_url: str, cik10: str, accession_no_nodash: str) -> str | bytes:
    """
    Zwraca URL do czystego XML **albo** już gotowe bajty XML,
    jeśli trzeba było wyciąć je z HTML/TXT.
    """
    # 1) spróbuj pobrać doc_url – czasem to już XML
    r = requests.get(doc_url, headers=UA, timeout=30)
    r.raise_for_status()
    if _looks_like_xml(r.content):
        return doc_url  # to jest już XML

    # 2) spróbuj wyciągnąć XML z treści (htm/txt)
    extracted = _try_extract_xml_from_bytes(r.content)
    if extracted:
        return extracted  # zwracamy bajty XML

    # 3) użyj index.json do znalezienia właściwego pliku *.xml
    idx_url = _dir_index_json_url(cik10, accession_no_nodash)
    time.sleep(0.2)
    idx = requests.get(idx_url, headers=UA, timeout=30)
    idx.raise_for_status()
    items = idx.json().get("directory", {}).get("item", []) or []
    best = _pick_best_xml_file(items)
    if not best:
        raise RuntimeError("Brak pliku XML w katalogu akcesji")
    xml_url = urljoin(idx_url, best)
    xr = requests.get(xml_url, headers=UA, timeout=30)
    xr.raise_for_status()
    if _looks_like_xml(xr.content):
        return xml_url
    # ostateczna próba wycięcia z pobranego xml_url (gdyby był txt/html)
    extracted2 = _try_extract_xml_from_bytes(xr.content)
    if extracted2:
        return extracted2
    raise RuntimeError("Nie udało się uzyskać czystego ownership XML")

def get_recent_forms_4(cik10: str, limit=5):
    sub = requests.get(f"https://data.sec.gov/submissions/CIK{cik10}.json", headers=UA, timeout=30).json()
    out = []
    recent = sub["filings"]["recent"]
    for i, form in enumerate(recent["form"]):
        if form not in ("4", "4/A", "3", "5", "5/A"):
            continue
        acc = recent["accessionNumber"][i].replace("-", "")
        prim = recent["primaryDocument"][i]
        doc_url = f"https://www.sec.gov/Archives/edgar/data/{int(sub['cik']):d}/{acc}/{prim}"
        out.append({
            "form": form,
            "filed": recent["filingDate"][i],
            "doc_url": doc_url,
            "accession": acc,
        })
        if len(out) >= limit:
            break
    return out


def get_info_from_ticker(ticker, limit):
    cik = get_cik_for_ticker(ticker)
    forms = get_recent_forms_4(cik, limit=limit)

    resolved = []
    for f in forms:
        try:
            xml_target = resolve_form4_to_xml_url(f["doc_url"], cik, f["accession"])
            # xml_target może być URL-em (str) albo gotowymi bajtami XML (bytes)
            if isinstance(xml_target, str):
                resolved.append({**f, "xml_url": xml_target})
            else:
                # zapisz bajty do pliku albo przekaż dalej do parsera
                resolved.append({**f, "xml_inline": True})
        except Exception as e:
            resolved.append({**f, "error": str(e)})

    return resolved
    # print(json.dumps(resolved, indent=2))

# get_info_from_ticker("AAPL", 1)

