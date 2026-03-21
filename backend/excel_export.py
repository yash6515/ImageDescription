from pathlib import Path
from typing import Iterable, List, Mapping

import pandas as pd


def save_results_to_excel(results: Iterable[Mapping], output_path: Path) -> Path:
  """
  Save analysis results to an Excel file using pandas + openpyxl.

  Columns:
      - Image Name
      - Uploaded Time
      - Detected Objects
      - AI Generated Description
      - Confidence Score
  """
  output_path.parent.mkdir(parents=True, exist_ok=True)

  normalized: List[Mapping] = []
  for item in results:
    normalized.append(
      {
        "Image Name": item.get("image_name", ""),
        "Uploaded Time": item.get("uploaded_time", ""),
        "Detected Objects": ", ".join(item.get("objects", [])),
        "AI Generated Description": item.get("description", ""),
        "Confidence Score": item.get("confidence", 0),
      }
    )

  df = pd.DataFrame(normalized)
  df.to_excel(output_path, index=False, engine="openpyxl")
  return output_path

