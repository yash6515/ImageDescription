from pathlib import Path
from typing import List

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from ai_model import analyze_image
from excel_export import save_results_to_excel

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
UPLOAD_DIR = BASE_DIR / "uploads"
EXCEL_PATH = BACKEND_DIR / "image_analysis_results.xlsx"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Image AI Analysis API")

app.add_middleware(
  CORSMiddleware,
  allow_origins=["*"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)


@app.post("/analyze")
async def analyze_images(files: List[UploadFile] = File(...)):
  """
  Accept multiple image uploads, run AI analysis, and generate an Excel summary.
  """
  if not files:
    raise HTTPException(status_code=400, detail="No files uploaded.")

  results = []

  for file in files:
    if not file.content_type or not file.content_type.startswith("image/"):
      continue

    contents = await file.read()
    if not contents:
      continue

    safe_name = Path(file.filename).name if file.filename else "upload"

    # Persist a copy in the uploads folder (optional but useful for inspection)
    target_path = UPLOAD_DIR / safe_name
    target_path.write_bytes(contents)

    try:
      analysis = analyze_image(contents, safe_name)
      results.append(analysis)
    except Exception as exc:
      results.append({
        "image_name": safe_name,
        "uploaded_time": "",
        "objects": [],
        "description": f"Analysis failed: {exc}",
        "confidence": 0,
      })

  if not results:
    raise HTTPException(status_code=400, detail="No valid image files were uploaded.")

  save_results_to_excel(results, EXCEL_PATH)

  return JSONResponse(
    {
      "results": results,
      "excel_filename": EXCEL_PATH.name,
      "excel_path": str(EXCEL_PATH),
    }
  )


@app.get("/download-excel")
def download_excel():
  """
  Send the latest Excel file to the client.
  """
  if not EXCEL_PATH.exists():
    raise HTTPException(status_code=404, detail="Excel file not found. Run analysis first.")

  return FileResponse(
    EXCEL_PATH,
    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    filename=EXCEL_PATH.name,
  )


@app.get("/")
def health_check():
  return {"status": "ok", "message": "Image AI backend is running."}


if __name__ == "__main__":
  import uvicorn

  uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)

