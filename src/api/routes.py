import tempfile
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from src.ingestion.service import ingest_document
from starlette.concurrency import run_in_threadpool


router = APIRouter()

MAX_FILE_SIZE = 25 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


@router.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "message": "IDP API is running"
    }


@router.post("/documents/upload", tags=["Documents"])
async def upload_document(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is required"
        )

    # Remove any client-supplied directory components.
    filename = file.filename.replace("\\", "/").split("/")[-1]

    if filename in {"", ".", ".."} or "\x00" in filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename"
        )

    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir) / filename
            total_size = 0

            with temp_path.open("wb") as destination:
                while True:
                    chunk = await file.read(CHUNK_SIZE)

                    if not chunk:
                        break

                    total_size += len(chunk)

                    if total_size > MAX_FILE_SIZE:
                        raise HTTPException(
                            status_code=413,
                            detail="File exceeds the 25 MB upload limit"
                        )

                    destination.write(chunk)

            if total_size == 0:
                raise HTTPException(
                    status_code=400,
                    detail="Empty file"
                )

            result = await run_in_threadpool(ingest_document,str(temp_path))

            if result["status"] == "failed":
                raise HTTPException(
                    status_code=400,
                    detail=result["reason"]
                )

            if result["status"] == "duplicate":
                return {
                    "status": "duplicate",
                    "filename": filename,
                    "document_id": result["existing_document_id"],
                    "message": result["reason"]
                }

            return {
                "status": "success",
                "filename": filename,
                "document_id": result["document_id"],
                "message": result["reason"]
            }

    finally:
        await file.close()
