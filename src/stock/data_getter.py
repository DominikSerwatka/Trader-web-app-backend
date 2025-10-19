import requests
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import List, Optional

from src.stock.model import Origins, Owners, Transactions, OneXmlData, ReturnInfo
from src.stock.xml_data_scrapper import get_info_from_ticker

UA = {"User-Agent": "twoj-email@domena.com AlignmentTool/0.1"}

# mapowanie kodów transakcji (niepełne; rozszerzysz wg tabeli SEC)
BUY_CODES = {"P", "M"}        # P=Purchase, M=Option exercise (zwykle zwiększa common shares)
SELL_CODES = {"S"}            # S=Sale
# Flaga A/D (Acquired/Disposed) ma pierwszeństwo; gdy jej brak, użyj transactionCode powyżej.

@dataclass
class OwnerRole:
    name: str
    is_director: bool
    is_officer: bool
    officer_title: Optional[str]
    is_ten_percent: bool

@dataclass
class Transaction:
    owner_name: str
    role: str                     # np. "OFFICER (Chief Financial Officer)" albo "DIRECTOR"
    security_title: str           # np. "Common Stock"
    date: str                     # YYYY-MM-DD
    code: Optional[str]           # np. P / S / M...
    acquired_disposed: Optional[str]  # 'A' lub 'D'
    shares: float                 # ile zmieniło się w transakcji
    price_per_share: Optional[float]
    shares_after: Optional[float] # sharesOwnedFollowingTransaction
    shares_before: Optional[float]
    side: str                     # "BUY" / "SELL" / "UNKNOWN"

def _text(el: Optional[ET.Element]) -> Optional[str]:
    return el.text.strip() if el is not None and el.text is not None else None

def parse_form4_xml(url: str) -> dict:
    """
    Zwraca słownik:
    {
      "owners": [OwnerRole, ...],
      "transactions": [Transaction, ...]
    }
    """
    r = requests.get(url, headers=UA, timeout=30)
    r.raise_for_status()
    root = ET.fromstring(r.content)  # <ownershipDocument>

    # ---- Owners (roles)
    owners: List[OwnerRole] = []
    for ro in root.findall(".//reportingOwner"):
        name = _text(ro.find("./reportingOwnerId/rptOwnerName")) or "UNKNOWN"
        rel = ro.find("./reportingOwnerRelationship")
        is_dir = (_text(rel.find("isDirector")) == "1") if rel is not None else False
        is_off = (_text(rel.find("isOfficer")) == "1") if rel is not None else False
        tenpct = (_text(rel.find("isTenPercentOwner")) == "1") if rel is not None else False
        officer_title = _text(rel.find("officerTitle")) if rel is not None else None
        owners.append(OwnerRole(name, is_dir, is_off, officer_title, tenpct))

    def role_label(o: OwnerRole) -> str:
        parts = []
        if o.is_officer:
            parts.append("OFFICER" + (f" ({o.officer_title})" if o.officer_title else ""))
        if o.is_director:
            parts.append("DIRECTOR")
        if o.is_ten_percent:
            parts.append(">10% OWNER")
        return " | ".join(parts) or "OTHER"

    # ---- Transactions (non-derivative + derivative)
    txs: List[Transaction] = []

    def harvest(table_xpath: str, security_title_xpath: str):
        for tx in root.findall(table_xpath):
            sec_title = _text(tx.find(f"./{security_title_xpath}/value")) or "UNKNOWN"
            date = _text(tx.find("./transactionDate/value"))
            code = _text(tx.find("./transactionCoding/transactionCode"))
            ad = _text(tx.find("./transactionAmounts/transactionAcquiredDisposedCode/value"))
            shares_txt = _text(tx.find("./transactionAmounts/transactionShares/value"))
            price_txt = _text(tx.find("./transactionAmounts/transactionPricePerShare/value"))
            after_txt = _text(tx.find("./postTransactionAmounts/sharesOwnedFollowingTransaction/value"))

            # parsowanie liczb
            def to_float(x):
                try: return float(x.replace(",", "")) if x is not None else None
                except: return None

            shares = to_float(shares_txt) or 0.0
            price = to_float(price_txt)
            shares_after = to_float(after_txt)

            # kierunek
            if ad in ("A", "D"):
                side = "BUY" if ad == "A" else "SELL"
                signed_change = shares if ad == "A" else -shares
            else:
                if code in BUY_CODES:
                    side, signed_change = "BUY", shares
                elif code in SELL_CODES:
                    side, signed_change = "SELL", -shares
                else:
                    side, signed_change = "UNKNOWN", None

            shares_before = None
            if shares_after is not None and signed_change is not None:
                shares_before = shares_after - signed_change

            # W większości przypadków jest jeden owner; jeśli wielu – przypisz wszystkich (lub rozszerz mapowanie owner<->tx)
            owners_for_tx = owners or [OwnerRole("UNKNOWN", False, False, None, False)]
            for o in owners_for_tx:
                txs.append(Transaction(
                    owner_name=o.name,
                    role=role_label(o),
                    security_title=sec_title,
                    date=date or "",
                    code=code,
                    acquired_disposed=ad,
                    shares=shares,
                    price_per_share=price,
                    shares_after=shares_after,
                    shares_before=shares_before,
                    side=side,
                ))

    # non-derivative (np. Common Stock)
    harvest(".//nonDerivativeTable/nonDerivativeTransaction", "securityTitle")
    # derivative (opcjonalnie; np. opcje) – jeśli chcesz też je liczyć:
    harvest(".//derivativeTable/derivativeTransaction", "securityTitle")

    return {
        "owners": [o.__dict__ for o in owners],
        "transactions": [t.__dict__ for t in txs]
    }



def get_data(ticker, limit):
    xml_forms = get_info_from_ticker(ticker=ticker, limit=limit)
    all_data = []
    all_xml_data = []
    for form in xml_forms:
        data = parse_form4_xml(form["xml_url"])
        from pprint import pprint
        # pprint(data["owners"][:2])
        # pprint(data["transactions"][:3])
        data["origins"] = {
            "doc_url": form["doc_url"],
            "xml_url": form["xml_url"]
        }
        all_data.append(data)
        new_origin = Origins(doc_url=data["origins"]["doc_url"], xml_url=data["origins"]["xml_url"])
        owners_list = []
        for owner in data["owners"]:
            if owner_name := owner["name"]:
                if owner_officer_title := owner["officer_title"]:
                    new_owner = Owners(name=owner_name, officer_title=owner_officer_title)
                    owners_list.append(new_owner)

        new_owners = owners_list
        new_transactions = [Transactions(**transaction) for transaction in data["transactions"]]
        new_one_xml_data = OneXmlData(owners=new_owners, transactions=new_transactions, origins=new_origin)
        all_xml_data.append(new_one_xml_data)

    print(ReturnInfo(all_xml=all_xml_data))
    return ReturnInfo(all_xml=all_xml_data)

# get_data("AAPL", 1)

# if __name__ == "__main__":
#     url = "https://www.sec.gov/Archives/edgar/data/320193/000205091225000006/wk-form4_1759271713.xml"
#     data = parse_form4_xml(url)
#     from pprint import pprint
#     pprint(data["owners"][:2])
#     pprint(data["transactions"][:3])