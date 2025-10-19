import os
from pathlib import Path

from fastapi import APIRouter, UploadFile, File
from starlette.responses import JSONResponse

from src.auth.service import CurrentUser
from src.stock.model import ReturnInfo
from src.stock.service import get_alignment_ratio_service

router = APIRouter(prefix="/alignment_ratio", tags=["AlignmentRatio"])

UPLOAD_DIR = "/Users/dominikserwatka/Documents/CodeMacAir/furniture-shop-backend/furniture-shop-backend/upload_dir"

@router.get("/{ticker}/{number}", response_model=ReturnInfo)
def get_alignment_ratio(ticker: str, number: int, current_user: CurrentUser):
    return get_alignment_ratio_service(ticker, number)

@router.post("/upload-excel")
async def upload_excel(current_user: CurrentUser, file: UploadFile = File(...)):
    print("test")
    print()
    dest_path = Path(UPLOAD_DIR) / file.filename
    with open(dest_path, "wb") as f:
        while chunk := await file.read(1 << 20):  # 1 MB chunks
            f.write(chunk)

    return JSONResponse({
        "ok": True,
        "stored_as": True,
        "original_name": file.filename,
        "size_bytes": os.path.getsize(dest_path),
    })