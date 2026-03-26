// Basic configuration for local development
const API_BASE_URL = "http://localhost:8000";

const state = {
  files: [], // { id, file, previewUrl, status, analysis? }
  results: [], // backend analysis results
};

const fileInput = document.getElementById("fileInput");
const dropZone = document.getElementById("dropZone");
const browseBtn = document.getElementById("browseBtn");
const analyzeBtn = document.getElementById("analyzeBtn");
const analyzeSpinner = document.getElementById("analyzeSpinner");
const analyzeLabel = document.getElementById("analyzeLabel");
const downloadExcelBtn = document.getElementById("downloadExcelBtn");
const clearBtn = document.getElementById("clearBtn");
const previewGrid = document.getElementById("previewGrid");
const previewTemplate = document.getElementById("previewTemplate");
const previewCount = document.getElementById("previewCount");
const resultsBody = document.getElementById("resultsBody");
const resultCount = document.getElementById("resultCount");
const statusMessage = document.getElementById("statusMessage");

function setStatus(message, options = {}) {
  statusMessage.textContent = message || "";
  statusMessage.classList.toggle("error", !!options.error);
}

function refreshButtons() {
  const hasFiles = state.files.length > 0;
  const hasResults = state.results.length > 0;

  analyzeBtn.disabled = !hasFiles;
  clearBtn.disabled = !hasFiles;
  downloadExcelBtn.disabled = !hasResults;
}

function addFiles(fileList) {
  const files = Array.from(fileList || []).filter((file) => file.type.startsWith("image/"));
  if (!files.length) {
    setStatus("Only image files are supported (JPEG, PNG, WEBP, GIF).", { error: true });
    return;
  }

  const newItems = files.map((file) => ({
    id: `${file.name}-${file.lastModified}-${Math.random().toString(36).slice(2, 8)}`,
    file,
    previewUrl: URL.createObjectURL(file),
    status: "ready",
    analysis: null,
  }));

  state.files.push(...newItems);
  setStatus("");
  renderPreviews();
  refreshButtons();
}

function removeFile(id) {
  const index = state.files.findIndex((item) => item.id === id);
  if (index === -1) return;
  const [removed] = state.files.splice(index, 1);
  if (removed.previewUrl) {
    URL.revokeObjectURL(removed.previewUrl);
  }
  renderPreviews();
  previewCount.textContent = String(state.files.length);
  if (!state.files.length) {
    state.results = [];
    renderResultsTable();
  }
  refreshButtons();
}

function clearAll() {
  state.files.forEach((item) => {
    if (item.previewUrl) {
      URL.revokeObjectURL(item.previewUrl);
    }
  });
  state.files = [];
  state.results = [];
  renderPreviews();
  renderResultsTable();
  setStatus("");
  refreshButtons();
}

function renderPreviews() {
  previewGrid.innerHTML = "";
  previewCount.textContent = String(state.files.length);

  state.files.forEach((item) => {
    const node = previewTemplate.content.firstElementChild.cloneNode(true);
    const imgEl = node.querySelector(".preview-image");
    const nameEl = node.querySelector(".preview-name");
    const badgeEl = node.querySelector(".preview-badge");
    const tagList = node.querySelector(".tag-list");
    const descEl = node.querySelector(".preview-description");
    const confEl = node.querySelector(".preview-confidence");
    const removeBtn = node.querySelector(".preview-remove");

    imgEl.src = item.previewUrl;
    imgEl.alt = item.file.name;
    nameEl.textContent = item.file.name;
    const isError = item.analysis && item.analysis.confidence === 0 && item.analysis.description.startsWith("Analysis failed");
    badgeEl.textContent = isError ? "failed" : item.status;
    badgeEl.className = `preview-badge ${isError ? "error" : item.status}`;

    tagList.innerHTML = "";
    descEl.textContent = "";
    confEl.textContent = "";

    if (item.analysis) {
      const { objects, description, confidence } = item.analysis;
      objects.forEach((tag) => {
        const span = document.createElement("span");
        span.textContent = tag;
        tagList.appendChild(span);
      });

      descEl.textContent = description;
      confEl.textContent = `Confidence ${confidence}%`;
    } else if (item.status === "analyzing") {
      descEl.textContent = "AI is analyzing this image...";
    } else {
      descEl.textContent = "Ready for analysis.";
    }

    removeBtn.addEventListener("click", () => removeFile(item.id));
    previewGrid.appendChild(node);
  });
}

function renderResultsTable() {
  resultsBody.innerHTML = "";

  if (!state.results.length) {
    const row = document.createElement("tr");
    row.className = "placeholder-row";
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.textContent = "Upload images and run analysis to see results here.";
    row.appendChild(cell);
    resultsBody.appendChild(row);
    resultCount.textContent = "0";
    return;
  }

  state.results.forEach((result) => {
    const isFailed = result.confidence === 0 && (result.description || "").startsWith("Analysis failed");
    const row = document.createElement("tr");
    if (isFailed) row.className = "error-row";

    const nameCell = document.createElement("td");
    nameCell.textContent = result.image_name;

    const objectsCell = document.createElement("td");
    objectsCell.textContent = (result.objects || []).join(", ");

    const descCell = document.createElement("td");
    if (isFailed) {
      // Strip the "Analysis failed: " prefix and Python exception wrapping
      let msg = (result.description || "").replace(/^Analysis failed:\s*/i, "");
      // Remove tuple/repr wrapping like ('msg', ExcType(...))
      msg = msg.replace(/^\('([^']+)'.*\)$/, "$1").replace(/^'([^']+)'$/, "$1");
      descCell.textContent = msg;
    } else {
      descCell.textContent = result.description || "";
    }

    const confCell = document.createElement("td");
    const pill = document.createElement("span");
    const conf = result.confidence;
    pill.className = isFailed
      ? "confidence-pill error"
      : conf < 50
        ? "confidence-pill low"
        : "confidence-pill";
    pill.textContent = isFailed ? "Failed" : `${conf}%`;
    confCell.appendChild(pill);

    const timeCell = document.createElement("td");
    timeCell.textContent = result.uploaded_time || "";

    row.appendChild(nameCell);
    row.appendChild(objectsCell);
    row.appendChild(descCell);
    row.appendChild(confCell);
    row.appendChild(timeCell);
    resultsBody.appendChild(row);
  });

  resultCount.textContent = String(state.results.length);
}

async function analyzeImages() {
  if (!state.files.length) return;

  analyzeBtn.disabled = true;
  downloadExcelBtn.disabled = true;
  analyzeSpinner.classList.add("visible");
  analyzeLabel.textContent = "Analyzing…";
  setStatus("Sending images to the AI backend…");

  state.files.forEach((item) => {
    item.status = "analyzing";
  });
  renderPreviews();

  const formData = new FormData();
  state.files.forEach((item) => {
    formData.append("files", item.file, item.file.name);
  });

  try {
    const response = await fetch(`${API_BASE_URL}/analyze`, {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      const problem = await response.json().catch(() => ({}));
      const detail = problem.detail || problem.error || response.statusText;
      throw new Error(`Backend error: ${detail}`);
    }

    const payload = await response.json();
    const results = payload.results || [];
    state.results = results;

    // Match per-file analyses back to previews by filename
    const byName = new Map();
    for (const result of results) {
      byName.set(result.image_name, result);
    }

    state.files.forEach((item) => {
      const analysis = byName.get(item.file.name);
      if (analysis) {
        item.status = "done";
        item.analysis = analysis;
      } else {
        item.status = "done";
      }
    });

    setStatus(`Analysis complete for ${results.length} image(s). Excel file is ready to download.`);
    downloadExcelBtn.disabled = !results.length;
    renderPreviews();
    renderResultsTable();
  } catch (error) {
    console.error(error);
    setStatus(
      "AI analysis failed. Check that the backend is running and HF_TOKEN is configured.",
      { error: true },
    );
    state.files.forEach((item) => {
      if (item.status === "analyzing") {
        item.status = "ready";
      }
    });
    renderPreviews();
  } finally {
    analyzeSpinner.classList.remove("visible");
    analyzeLabel.textContent = "Analyze images";
    analyzeBtn.disabled = !state.files.length;
  }
}

async function downloadExcel() {
  try {
    const response = await fetch(`${API_BASE_URL}/download-excel`);
    if (!response.ok) {
      throw new Error("Excel file not available yet. Run analysis first.");
    }

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "image_analysis_results.xlsx";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  } catch (error) {
    console.error(error);
    setStatus(error.message || "Failed to download Excel file.", { error: true });
  }
}

// Wire up basic events

browseBtn.addEventListener("click", () => fileInput.click());

fileInput.addEventListener("change", (event) => {
  addFiles(event.target.files);
  fileInput.value = "";
});

dropZone.addEventListener("dragover", (event) => {
  event.preventDefault();
  dropZone.classList.add("dragging");
});

dropZone.addEventListener("dragleave", () => {
  dropZone.classList.remove("dragging");
});

dropZone.addEventListener("drop", (event) => {
  event.preventDefault();
  dropZone.classList.remove("dragging");
  addFiles(event.dataTransfer.files);
});

dropZone.addEventListener("click", () => fileInput.click());

analyzeBtn.addEventListener("click", () => {
  analyzeImages();
});

downloadExcelBtn.addEventListener("click", () => {
  downloadExcel();
});

clearBtn.addEventListener("click", () => {
  clearAll();
});

// Initial render
renderPreviews();
renderResultsTable();
refreshButtons();

