import base64
import io
import json
import logging
import os
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

try:
  from dotenv import load_dotenv  # type: ignore
  BACKEND_DIR = Path(__file__).resolve().parent
  load_dotenv(BACKEND_DIR / ".env")
except Exception:
  BACKEND_DIR = Path(__file__).resolve().parent

HF_API_URL    = "https://router.huggingface.co/hf-inference/models"
CAPTION_MODEL = "Salesforce/blip-image-captioning-base"
OBJECT_MODEL  = "google/vit-base-patch16-224"


class AIModelError(Exception):
  """Raised when the remote AI service fails."""


def _preprocess_image(image_bytes: bytes, max_side: int = 384) -> bytes:
  """Resize and convert to JPEG for a small, consistent payload."""
  img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
  if max(img.size) > max_side:
    img.thumbnail((max_side, max_side), Image.LANCZOS)
  buf = io.BytesIO()
  img.save(buf, format="JPEG", quality=85, optimize=True)
  return buf.getvalue()


def _infer_fallback(filename: str) -> Tuple[List[str], str, float]:
  """Local heuristic used when no HF token is configured."""
  name = filename.lower()
  tags: List[str] = []
  groups = {
    "people":   ["person", "people", "man", "woman", "child"],
    "animals":  ["dog", "cat", "bird", "horse", "cow"],
    "vehicles": ["car", "bike", "bus", "truck"],
    "nature":   ["tree", "mountain", "river", "beach", "ocean", "grass"],
    "objects":  ["phone", "laptop", "table", "chair", "cup", "book"],
  }
  for label_list in groups.values():
    for label in label_list:
      if label in name and label not in tags:
        tags.append(label)
  if not tags:
    tags = ["scene", "image"]
  return tags, f"A photo containing {', '.join(tags)}.", 0.82


def _hf_post(endpoint: str, image_bytes: bytes, token: str) -> dict:
  """
  POST image to the HF Inference API using urllib (avoids requests chunked issues).
  Sends image as base64 JSON payload.
  """
  url = f"{HF_API_URL}/{endpoint}"

  # Encode image as base64 JSON payload
  b64_data = base64.b64encode(image_bytes).decode("utf-8")
  body = json.dumps({"inputs": b64_data}).encode("utf-8")

  for attempt in range(3):
    req = urllib.request.Request(
      url, data=body, method="POST",
      headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
      },
    )
    try:
      with urllib.request.urlopen(req, timeout=120) as resp:
        raw_body = resp.read()
        return json.loads(raw_body)
    except urllib.error.HTTPError as exc:
      resp_body = exc.read().decode(errors="replace")
      if exc.code == 503:
        try:
          wait = float(json.loads(resp_body).get("estimated_time", 20))
        except Exception:
          wait = 20
        logger.info("Model loading, waiting %.0fs…", wait)
        time.sleep(min(wait, 30))
        continue
      raise AIModelError(f"HF API returned {exc.code}: {resp_body[:200]}") from exc
    except Exception as exc:
      logger.warning("Attempt %d failed: %s: %s", attempt + 1, type(exc).__name__, exc)
      if attempt < 2:
        time.sleep(2)
        continue
      raise AIModelError(f"Network error after 3 attempts: {type(exc).__name__}: {exc}") from exc

  raise AIModelError("HF API failed after 3 attempts (503 / model loading).")


def analyze_image(image_bytes: bytes, filename: str) -> Dict:
  """Analyze one image; falls back to heuristic if AI is unavailable."""
  token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")

  if not token:
    objects, description, confidence = _infer_fallback(filename)
  else:
    payload = _preprocess_image(image_bytes)

    # ── Caption ────────────────────────────────────────────────
    try:
      cap_data = _hf_post(CAPTION_MODEL, payload, token)
      logger.info("Caption API response: %s", cap_data)
      if isinstance(cap_data, list) and cap_data:
        description = str(cap_data[0].get("generated_text", "")).strip()
      else:
        description = ""
    except AIModelError as exc:
      logger.error("Caption API failed: %s", exc)
      description = ""

    # ── Classification ─────────────────────────────────────────
    try:
      cls_data = _hf_post(OBJECT_MODEL, payload, token)
      logger.info("Classification API response: %s", cls_data)
      objects: List[str] = []
      best_score = 0.0
      if isinstance(cls_data, list):
        for item in sorted(cls_data, key=lambda x: float(x.get("score", 0)), reverse=True)[:6]:
          label = str(item.get("label", ""))
          if label and label not in objects:
            objects.append(label)
          best_score = max(best_score, float(item.get("score", 0)))
    except AIModelError as exc:
      logger.error("Classification API failed: %s", exc)
      objects = []
      best_score = 0.0

    # If both AI calls failed entirely, use the local heuristic
    if not description and not objects:
      objects, description, confidence = _infer_fallback(filename)
    else:
      if not objects:
        objects = ["scene", "image"]
      if not description:
        description = f"A photo containing {', '.join(objects)}."
      confidence = best_score if best_score > 0 else 0.9

  return {
    "image_name":    filename,
    "uploaded_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "objects":       objects,
    "description":   description,
    "confidence":    round(confidence * 100, 2),
  }
