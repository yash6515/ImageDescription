# Image AI Analysis Project

This project is a **full‑stack web application** that lets you:

- Upload **multiple images** at once
- Send them to an **AI image understanding backend**
- Get back **detected objects**, **natural‑language descriptions**, and **confidence scores**
- Export the full dataset to **Excel (`image_analysis_results.xlsx`)**

The app is designed to look and feel like a production‑style **AI → Excel pipeline**, suitable for a **final‑year project** or portfolio demo.

---

## Project structure

```text
image-ai-project
│
├── backend
│   ├── app.py              # FastAPI server: endpoints for analysis + Excel download
│   ├── ai_model.py         # AI logic (Hugging Face Inference API + fallback)
│   ├── excel_export.py     # Pandas + openpyxl Excel export
│   ├── requirements.txt    # Python dependencies
│
├── frontend
│   ├── index.html          # Upload UI, preview gallery, results table
│   ├── style.css           # Modern, responsive styling
│   ├── script.js           # Drag‑and‑drop, API calls, Excel download
│
├── uploads                 # Temporary storage for uploaded images
│
└── README.md               # This documentation
```

---

## 1. Backend (FastAPI + AI + Excel)

### 1.1. Install Python dependencies

From inside the `image-ai-project` folder:

```bash
cd image-ai-project
python -m pip install -r backend/requirements.txt
```

> Use your system Python (`python` / `py`) depending on how Python is installed on Windows.

### 1.2. Configure Hugging Face token (for real AI)

The backend uses **Hugging Face Inference API** by default with:

- `Salesforce/blip-image-captioning-base` for image **captions**
- `google/vit-base-patch16-224` for **object labels**

Create (or update) an environment variable with your token:

```bash
set HF_TOKEN=hf_your_token_here
```

On PowerShell:

```powershell
$env:HF_TOKEN = "hf_your_token_here"
```

If no token is provided or the API fails, the backend automatically falls back to a **local heuristic** based on the filename, so the app still works for demos, just with less accurate descriptions.

### 1.3. Run the backend

```bash
cd image-ai-project
python backend/app.py
```

By default, FastAPI will start on `http://localhost:8000`.

Endpoints:

- `GET /` – health check
- `POST /analyze` – accepts multiple image files and returns AI results + writes Excel
- `GET /download-excel` – returns the latest Excel file

---

## 2. Frontend (HTML + CSS + JavaScript)

The frontend is **pure HTML/CSS/JS**, no build step required.

### 2.1. Run a simple static server

From the `frontend` folder:

```bash
cd image-ai-project/frontend
python -m http.server 5173
```

Then open:

- `http://localhost:5173` in your browser.

> Any static server works (VS Code Live Server, `npx serve`, etc.).

### 2.2. Frontend–backend connection

The frontend JavaScript expects the backend at:

```js
const API_BASE_URL = "http://localhost:8000";
```

This is set at the top of `frontend/script.js`. If your backend runs on another host/port, update that constant.

---

## 3. How the workflow behaves

1. **Upload multiple images**
   - Use the **Browse images** button or **drag‑and‑drop** onto the drop zone.
   - Previews appear on the right with filenames and status badges (`ready`, `analyzing`, `done`).

2. **Run AI analysis**
   - Click **Analyze images**.
   - The frontend sends all images as `multipart/form-data` to `POST /analyze`.
   - The backend:
     - Reads each image
     - Calls Hugging Face models (if token is set) to get **objects + description + confidence**
     - Falls back to a simple heuristic if the API is unavailable
     - Writes an `image_analysis_results.xlsx` file using **pandas + openpyxl**
     - Returns JSON:

       ```json
       {
         "results": [
           {
             "image_name": "beach.jpg",
             "uploaded_time": "2026-03-10 14:32:01",
             "objects": ["person", "ocean", "sand", "umbrella"],
             "description": "A person sitting on a sandy beach near the ocean under a colorful umbrella.",
             "confidence": 95.3
           }
         ],
         "excel_filename": "image_analysis_results.xlsx",
         "excel_path": "backend/image_analysis_results.xlsx"
       }
       ```

   - The frontend:
     - Shows **tags** for detected objects
     - Displays the **description** under each preview
     - Shows **confidence scores**
     - Populates the **results table** with one row per image

3. **Download Excel**
   - Click **Download Excel**.
   - The frontend calls `GET /download-excel`, receives the `.xlsx` binary, and triggers a browser download named:

   ```text
   image_analysis_results.xlsx
   ```

4. **Clear all**
   - The **Clear all** button resets previews, state, and the results table (the existing Excel file on disk is left untouched).

---

## 4. Example API requests (manual testing)

You can test the backend directly with `curl` or a tool like Postman.

### 4.1. Analyze images

```bash
curl -X POST "http://localhost:8000/analyze" ^
  -F "files=@path/to/image1.jpg" ^
  -F "files=@path/to/image2.png"
```

### 4.2. Download Excel

```bash
curl -X GET "http://localhost:8000/download-excel" -o image_analysis_results.xlsx
```

---

## 5. Excel output format

The Excel file contains the following columns:

| Column                   | Description                                  |
| ------------------------ | -------------------------------------------- |
| Image Name               | Original filename                            |
| Uploaded Time            | Time when the backend processed the image   |
| Detected Objects         | Comma‑separated list of tags                |
| AI Generated Description | Natural‑language summary of the scene       |
| Confidence Score         | Confidence percentage (0–100)               |

Example row:

| Image Name | Uploaded Time       | Detected Objects         | AI Generated Description                                                  | Confidence Score |
| ---------- | ------------------- | ------------------------ | ------------------------------------------------------------------------ | ---------------- |
| beach.jpg  | 2026-03-10 14:32:01 | person, ocean, sand      | A person sitting on a sandy beach near the ocean under a colorful umbrella. | 95.3             |

---

## 6. Notes and extensions

- If you want **even more advanced behaviour** (OpenAI Vision, CLIP/YOLOv8 integration, CSV export, Docker deployment), you can extend:
  - `backend/ai_model.py` to call different models
  - `backend/excel_export.py` to emit both `.xlsx` and `.csv`
  - `frontend/script.js` to add progress bars per image
- The current implementation favours **clarity and robustness**:
  - Clean separation between **AI logic**, **Excel export**, and **HTTP API**
  - Graceful fallback when remote AI is unavailable
  - Frontend gives informative status and error messages

This should be a strong base for a **final‑year level** AI + web + data‑export project.

