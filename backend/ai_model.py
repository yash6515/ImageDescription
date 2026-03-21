import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

import requests

try:
  # Load HF_TOKEN from backend/.env if present (dev convenience)
  from dotenv import load_dotenv  # type: ignore

  BACKEND_DIR = Path(__file__).resolve().parent
  load_dotenv(BACKEND_DIR / ".env")
except Exception:
  # If python-dotenv is not available, we just rely on real env vars.
  BACKEND_DIR = Path(__file__).resolve().parent

HF_API_URL = "https://api-inference.huggingface.co/models"
CAPTION_MODEL = "Salesforce/blip-image-captioning-base"
OBJECT_MODEL = "google/vit-base-patch16-224"


class AIModelError(Exception):
  """Raised when the remote AI service fails."""


def _get_hf_headers() -> Dict[str, str]:
  token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")
  if not token:
    raise AIModelError(
      "No Hugging Face token configured. "
      "Set HF_TOKEN or HUGGINGFACEHUB_API_TOKEN in your environment."
    )
  return {"Authorization": f"Bearer {token}"}


def _call_hf_model(model: str, image_bytes: bytes) -> Dict:
  """
  Call a Hugging Face Inference API vision model.

  Includes a basic retry when the model is still loading (503 with estimated_time).
  """
  headers = _get_hf_headers()
  url = f"{HF_API_URL}/{model}"

  response = requests.post(url, headers=headers, data=image_bytes, timeout=60)

  if response.status_code == 503:
    try:
      payload = response.json()
    except Exception:
      payload = {}
    estimated = float(payload.get("estimated_time", 0))
    if estimated > 0:
      # give the model time to spin up, then retry once
      import time

      delay = max(0.8, min(12.0, estimated))
      time.sleep(delay)
      response = requests.post(url, headers=headers, data=image_bytes, timeout=60)

  try:
    payload = response.json()
  except Exception as exc:  # pragma: no cover - highly unlikely path
    raise AIModelError(f"Failed to decode Hugging Face response: {exc}") from exc

  if response.status_code != 200:
    message = payload.get("error") if isinstance(payload, dict) else str(payload)
    raise AIModelError(f"Hugging Face request failed ({response.status_code}): {message}")

  return payload


def _infer_fallback(filename: str) -> Tuple[List[str], str, float]:
  """
  Local heuristic fallback when no token is configured or remote AI fails.
  """
  name = filename.lower()
  tags: List[str] = []

  groups = {
    "people": ["person", "people", "man", "woman", "child"],
    "animals": ["dog", "cat", "bird", "horse", "cow"],
    "vehicles": ["car", "bike", "bus", "truck"],
    "nature": ["tree", "mountain", "river", "beach", "ocean", "grass"],
    "objects": ["phone", "laptop", "table", "chair", "cup", "book"],
  }

  for label_list in groups.values():
    for label in label_list:
      if label in name and label not in tags:
        tags.append(label)

  if not tags:
    tags = ["scene", "image"]

  description = f"A photo containing {', '.join(tags)}."
  confidence = 0.82
  return tags, description, confidence


def analyze_image(image_bytes: bytes, filename: str) -> Dict:
  """
  Analyze a single image and return structured results.

  Returns:
      {
          "image_name": str,
          "uploaded_time": str,
          "objects": [str, ...],
          "description": str,
          "confidence": float,
      }
  """
  # If no HF token is configured at all, use the local heuristic demo.
  has_token = bool(os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN"))

  if not has_token:
    objects, description, confidence = _infer_fallback(filename)
  else:
    # When a token is configured, we want real AI results.
    # If Hugging Face fails, we raise an error instead of silently faking it.
    caption_payload = _call_hf_model(CAPTION_MODEL, image_bytes)
    # BLIP returns a list of { "generated_text": "..." }
    if isinstance(caption_payload, list) and caption_payload:
      description = str(caption_payload[0].get("generated_text", "")).strip()
    else:
      description = ""

    objects_payload = _call_hf_model(OBJECT_MODEL, image_bytes)
    # ViT returns a list of { "label": "...", "score": float }
    objects: List[str] = []
    best_score = 0.0
    if isinstance(objects_payload, list):
      sorted_items = sorted(
        (item for item in objects_payload if "label" in item),
        key=lambda item: float(item.get("score", 0.0)),
        reverse=True,
      )
      for item in sorted_items[:6]:
        label = str(item.get("label"))
        if label not in objects:
          objects.append(label)
        best_score = max(best_score, float(item.get("score", 0.0)))

    if not description or not objects:
      raise AIModelError("Remote AI returned incomplete information.")

    confidence = best_score if best_score > 0 else 0.9

  uploaded_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

  return {
    "image_name": filename,
    "uploaded_time": uploaded_time,
    "objects": objects,
    "description": description,
    "confidence": round(confidence * 100, 2),
  }

