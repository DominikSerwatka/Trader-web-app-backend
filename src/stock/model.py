from typing import List

from pydantic import BaseModel


class TickerInfo(BaseModel):
    ticker: str

class CLevelExecutiveInfo(BaseModel):
    first_name: str
    last_name: str
    shares: int
    annual_pay_usd: float
    equity_value_usd: float
    alignment_ratio: float

class AlignmentRatioInfo(BaseModel):
    ticker: str
    company_name: str
    c_level_executives: List[CLevelExecutiveInfo]

class Owners(BaseModel):
    name: str
    officer_title: str

class Origins(BaseModel):
    doc_url: str
    xml_url: str

class Transactions(BaseModel):
    owner_name: str
    role: str
    security_title: str
    date: str
    code: str | None
    acquired_disposed: str | None
    shares: float | None
    price_per_share: float | None
    shares_after: float | None
    shares_before: float | None
    side: str | None

class OneXmlData(BaseModel):
    owners: List[Owners]
    transactions: List[Transactions]
    origins: Origins

class ReturnInfo(BaseModel):
    all_xml: List[OneXmlData]
