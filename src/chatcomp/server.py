"""Optional FastAPI server stubs, parked here out of the core library (SPEC-02 FR-4).

Not imported by the core package. Install with `pip install -e ".[server]"`.
These stubs become FastAPI mode in M5. Run with: uvicorn chatcomp.server:app
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, FastAPI, File, UploadFile
from starlette.responses import JSONResponse

from .errors import fail_open


async def ExceptionHandler(request: Any, exc: Exception) -> JSONResponse:
    """FastAPI/Starlette exception handler that logs via fail_open and returns a 500 JSON response."""
    fail_open(exc, context=f"HTTP {getattr(request, 'url', '')}")
    return JSONResponse(status_code=500, content={"detail": str(exc)})


app = FastAPI()
app.add_exception_handler(Exception, ExceptionHandler)


@app.get("/")
def read_root():
    return {"Hello": "World"}


router = APIRouter()


@router.post("/files/", summary="Upload a file")
async def create_upload_file(
    file: Annotated[UploadFile, File(description="A file read as UploadFile")],
):
    """Handles file uploads and returns file metadata."""
    # For larger files, consider streaming the contents to disk.
    # contents = await file.read()
    return {"filename": file.filename, "content_type": file.content_type}
