const config = window.GESTURE_CONFIG;

const elements = {
  cameraStream: document.getElementById("cameraStream"),
  cameraPlaceholder: document.getElementById("cameraPlaceholder"),
  gestureOutput: document.getElementById("gestureOutput"),
  openPalmConfidence: document.getElementById("openPalmConfidence"),
  closedFistConfidence: document.getElementById("closedFistConfidence"),
  noGestureConfidence: document.getElementById("noGestureConfidence"),
  modelStatus: document.getElementById("modelStatus"),
  cameraStatus: document.getElementById("cameraStatus"),
  scannerMessage: document.getElementById("scannerMessage"),
  scannerState: document.getElementById("scannerState"),
  scannerDot: document.getElementById("scannerDot"),
  scanLine: document.getElementById("scanLine"),
  consecutiveOutput: document.getElementById("consecutiveOutput"),
  thresholdOutput: document.getElementById("thresholdOutput"),
  navigationEligibility: document.getElementById("navigationEligibility"),
  poseWarning: document.getElementById("poseWarning")
};

let navigationInProgress = false;
let statusPollingTimer = null;

function setScannerState(message, state) {
  elements.scannerMessage.textContent = message;
  elements.scannerState.textContent = state.toUpperCase();
  elements.scannerDot.className = `status-dot ${state}`;
}

function resetScannerDisplay() {
  elements.gestureOutput.textContent = "Waiting for gesture";
  elements.openPalmConfidence.textContent = "--%";
  elements.closedFistConfidence.textContent = "--%";
  elements.noGestureConfidence.textContent = "--%";
  elements.modelStatus.textContent = "Initialising";
  elements.cameraStatus.textContent = "Initialising";
  elements.consecutiveOutput.textContent = "0 / 10";
  elements.navigationEligibility.textContent = "Not eligible";
  elements.poseWarning.textContent = "Waiting for hand landmarks.";
  elements.cameraPlaceholder.hidden = false;
  elements.cameraPlaceholder.querySelector("strong").textContent = "Initialising camera...";
  elements.cameraPlaceholder.querySelector("span").textContent =
    "Allow camera access when prompted";
  elements.scanLine.classList.remove("active");
}

function updateStatus(status) {
  if (navigationInProgress) return;

  elements.modelStatus.textContent = status.model_status;
  elements.cameraStatus.textContent = status.camera_status;
  elements.gestureOutput.textContent = status.gesture;
  elements.openPalmConfidence.textContent = `${Math.round(status.scores.Open_Palm * 100)}%`;
  elements.closedFistConfidence.textContent = `${Math.round(status.scores.Closed_Fist * 100)}%`;
  elements.noGestureConfidence.textContent = `${Math.round(status.scores.No_Gesture * 100)}%`;
  elements.consecutiveOutput.textContent =
    `${status.consecutive_count} / ${status.required_frames}`;
  elements.thresholdOutput.textContent = `${Math.round(status.confidence_threshold * 100)}%`;
  elements.navigationEligibility.textContent = status.navigation_eligible
    ? "Yes"
    : status.consecutive_count > 0 ? "No — confirming frames" : "Not eligible";
  elements.poseWarning.textContent = status.landmark_status;

  const state = status.navigate_to
    ? "success"
    : status.camera_status === "Unavailable"
      ? "error"
      : status.scanner_status.startsWith("Uncertain") ||
        status.scanner_status.startsWith("No gesture") ||
        status.scanner_status.startsWith("Navigation cooldown")
        ? "warning"
        : status.camera_status === "Ready" ? "scanning" : "loading";
  setScannerState(status.scanner_status, state);
  elements.scanLine.classList.toggle("active", status.camera_status === "Ready");

  if (status.navigate_to) {
    navigateTo(status.navigate_to);
  } else if (status.camera_status === "Unavailable") {
    elements.cameraPlaceholder.hidden = false;
    elements.cameraPlaceholder.querySelector("strong").textContent = status.scanner_status;
    elements.cameraPlaceholder.querySelector("span").textContent =
      "Check the camera connection and permissions, then refresh to retry.";
  } else if (status.camera_status === "Ready") {
    elements.cameraPlaceholder.hidden = true;
  }
}

async function pollStatus() {
  try {
    const response = await fetch(config.statusURL, { cache: "no-store" });
    if (!response.ok) {
      throw new Error(`Scanner status request failed (HTTP ${response.status}).`);
    }
    updateStatus(await response.json());
  } catch (error) {
    console.error("Could not read GestureGate scanner status:", error);
    if (!navigationInProgress) {
      setScannerState(
        "Scanner status unavailable. Check that the Flask server is running.",
        "error"
      );
    }
  }
}

async function startScanner() {
  navigationInProgress = false;
  resetScannerDisplay();
  setScannerState("Initialising camera...", "loading");

  try {
    const response = await fetch(config.startURL, { method: "POST" });
    const result = await response.json();
    if (!response.ok) {
      throw new Error(result.error || `Camera start failed (HTTP ${response.status}).`);
    }

    elements.cameraStream.src =
      `${config.streamURL}?session=${encodeURIComponent(result.session)}`;
    await pollStatus();
    if (statusPollingTimer === null) {
      statusPollingTimer = window.setInterval(pollStatus, config.pollIntervalMs);
    }
  } catch (error) {
    console.error("Could not start the GestureGate camera:", error);
    elements.cameraStatus.textContent = "Unavailable";
    elements.cameraPlaceholder.hidden = false;
    elements.cameraPlaceholder.querySelector("strong").textContent = error.message;
    elements.cameraPlaceholder.querySelector("span").textContent =
      "Check camera permissions and close other apps using the camera, then refresh.";
    setScannerState(error.message, "error");
  }
}

async function navigateTo(destination) {
  if (navigationInProgress) return;
  navigationInProgress = true;
  elements.cameraStream.removeAttribute("src");

  try {
    const response = await fetch(config.stopURL, { method: "POST" });
    if (!response.ok) {
      const result = await response.json();
      throw new Error(result.message || `Camera stop failed (HTTP ${response.status}).`);
    }
    window.location.assign(destination);
  } catch (error) {
    console.error("Could not stop the GestureGate camera before navigation:", error);
    navigationInProgress = false;
    await startScanner();
    setScannerState(`Could not stop camera: ${error.message}`, "error");
  }
}

document.querySelectorAll('a[href="/learning"], a[href="/chatbot"]').forEach((link) => {
  link.addEventListener("click", (event) => {
    event.preventDefault();
    navigateTo(new URL(link.href, window.location.href).pathname);
  });
});

window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    startScanner();
  }
});

setScannerState("Initialising camera...", "loading");
elements.thresholdOutput.textContent = "65%";
startScanner();
