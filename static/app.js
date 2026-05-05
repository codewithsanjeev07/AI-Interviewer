const root = document.documentElement;
const themeToggle = document.getElementById("themeToggle");
const storedTheme = window.localStorage.getItem("interview-theme");

if (storedTheme) {
  root.dataset.theme = storedTheme;
}

themeToggle?.addEventListener("click", () => {
  root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
  window.localStorage.setItem("interview-theme", root.dataset.theme);
});

const focusModeToggle = document.getElementById("focusModeToggle");
const appShell = document.getElementById("appShell");
focusModeToggle?.addEventListener("click", () => {
  appShell?.classList.toggle("focus-mode");
});

const tabs = document.querySelectorAll("[data-tab-target]");
const panels = document.querySelectorAll(".tab-panel");

function setActiveTab(targetId) {
  tabs.forEach((button) => {
    button.classList.toggle("is-active", button.getAttribute("data-tab-target") === targetId);
  });
  panels.forEach((panel) => {
    panel.classList.toggle("is-active", panel.id === targetId);
  });
}

tabs.forEach((button) => {
  button.addEventListener("click", () => {
    const targetId = button.getAttribute("data-tab-target");
    if (targetId) setActiveTab(targetId);
  });
});

const postSubmitView = document.getElementById("postSubmitView");
if (postSubmitView && !postSubmitView.classList.contains("is-hidden")) {
  setActiveTab("tab-interview");
}

const answerBox = document.getElementById("answer");
const charCount = document.getElementById("charCount");
const liveWpmValue = document.getElementById("liveWpmValue");
const liveFillerValue = document.getElementById("liveFillerValue");
const liveConfidenceValue = document.getElementById("liveConfidenceValue");
const wpmInput = document.querySelector('input[name="wpm"]');
const fillerInput = document.querySelector('input[name="fillers"]');

function updateCharCount() {
  if (answerBox && charCount) {
    charCount.textContent = answerBox.value.length;
  }
}

function updateLiveMetrics() {
  const wpm = Number(wpmInput?.value || 135);
  const fillers = Number(fillerInput?.value || 2);

  if (liveWpmValue) liveWpmValue.textContent = `${wpm} WPM`;
  if (liveFillerValue) liveFillerValue.textContent = `${fillers}`;

  let confidence = "Steady";
  if (wpm < 105 || fillers > 5) confidence = "Needs control";
  else if (wpm > 175 || fillers > 2) confidence = "A bit rushed";
  if (liveConfidenceValue) liveConfidenceValue.textContent = confidence;
}

answerBox?.addEventListener("input", updateCharCount);
wpmInput?.addEventListener("input", updateLiveMetrics);
fillerInput?.addEventListener("input", updateLiveMetrics);
updateCharCount();
updateLiveMetrics();

document.querySelectorAll("[data-fill-target]").forEach((button) => {
  button.addEventListener("click", () => {
    const targetId = button.getAttribute("data-fill-target");
    const value = button.getAttribute("data-fill-value") || "";
    const target = targetId ? document.getElementById(targetId) : null;
    if (target instanceof HTMLTextAreaElement || target instanceof HTMLInputElement) {
      target.value = value;
      target.dispatchEvent(new Event("input", { bubbles: true }));
      target.focus();
      setActiveTab("tab-interview");
    }
  });
});

let speechRecognition = null;
let finalTranscript = answerBox ? answerBox.value.trim() : "";

const startVoiceButton = document.getElementById("startVoice");
const stopVoiceButton = document.getElementById("stopVoice");
const voiceStatus = document.getElementById("voiceStatus");
const voiceRecordingIndicator = document.getElementById("voiceRecordingIndicator");

if (startVoiceButton && ("webkitSpeechRecognition" in window || "SpeechRecognition" in window)) {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  speechRecognition = new SpeechRecognition();
  speechRecognition.continuous = true;
  speechRecognition.interimResults = true;
  speechRecognition.lang = "en-US";

  speechRecognition.onstart = () => {
    if (voiceStatus) voiceStatus.textContent = "Listening...";
    voiceRecordingIndicator?.classList.add("active");
  };

  speechRecognition.onerror = (event) => {
    if (voiceStatus) voiceStatus.textContent = `Transcript capture failed: ${event.error}`;
    voiceRecordingIndicator?.classList.remove("active");
  };

  speechRecognition.onend = () => {
    if (voiceStatus) voiceStatus.textContent = "Transcript capture stopped";
    voiceRecordingIndicator?.classList.remove("active");
  };

  speechRecognition.onresult = (event) => {
    let interimTranscript = "";
    for (let index = event.resultIndex; index < event.results.length; index += 1) {
      const transcript = event.results[index][0].transcript.trim();
      if (event.results[index].isFinal) {
        finalTranscript += ` ${transcript}`;
      } else {
        interimTranscript += ` ${transcript}`;
      }
    }
    if (answerBox) {
      answerBox.value = `${finalTranscript} ${interimTranscript}`.trim();
      answerBox.dispatchEvent(new Event("input", { bubbles: true }));
    }
  };

  startVoiceButton.addEventListener("click", () => {
    finalTranscript = answerBox ? answerBox.value.trim() : "";
    try {
      speechRecognition.start();
    } catch {
      if (voiceStatus) voiceStatus.textContent = "Transcript capture is already running";
    }
  });

  stopVoiceButton?.addEventListener("click", () => {
    speechRecognition.stop();
    finalTranscript = answerBox ? answerBox.value.trim() : "";
  });
} else if (voiceStatus) {
  voiceStatus.textContent = "Speech recognition works best in Chrome or Edge.";
}

const enableCameraButton = document.getElementById("enableCamera");
const startRecordingButton = document.getElementById("startRecording");
const stopRecordingButton = document.getElementById("stopRecording");
const uploadRecordingButton = document.getElementById("uploadRecording");
const cameraPreview = document.getElementById("cameraPreview");
const recordedPreview = document.getElementById("recordedPreview");
const recordedEmpty = document.getElementById("recordedEmpty");
const uploadedVideoUrlInput = document.getElementById("uploadedVideoUrl");
const videoStatus = document.getElementById("videoStatus");
const recordingIndicator = document.getElementById("recordingIndicator");
const recordingTimer = document.getElementById("recordingTimer");
const uploadState = document.getElementById("uploadState");

let mediaStream = null;
let mediaRecorder = null;
let recordedChunks = [];
let recordedBlob = null;
let timerInterval = null;
let elapsedSeconds = 0;

function formatTime(totalSeconds) {
  const minutes = String(Math.floor(totalSeconds / 60)).padStart(2, "0");
  const seconds = String(totalSeconds % 60).padStart(2, "0");
  return `${minutes}:${seconds}`;
}

function startTimer(node) {
  elapsedSeconds = 0;
  if (node) node.textContent = "00:00";
  timerInterval = window.setInterval(() => {
    elapsedSeconds += 1;
    if (node) node.textContent = formatTime(elapsedSeconds);
  }, 1000);
}

function stopTimer() {
  if (timerInterval) {
    window.clearInterval(timerInterval);
    timerInterval = null;
  }
}

async function enableCamera() {
  if (!cameraPreview) return;
  try {
    mediaStream = await navigator.mediaDevices.getUserMedia({
      video: true,
      audio: true,
    });
    cameraPreview.srcObject = mediaStream;
    if (videoStatus) videoStatus.textContent = "Camera ready";
  } catch {
    if (videoStatus) videoStatus.textContent = "Camera access failed";
  }
}

enableCameraButton?.addEventListener("click", enableCamera);

startRecordingButton?.addEventListener("click", async () => {
  if (!mediaStream) {
    await enableCamera();
  }
  if (!mediaStream) return;

  recordedChunks = [];
  recordedBlob = null;

  try {
    mediaRecorder = new MediaRecorder(mediaStream, { mimeType: "video/webm" });
  } catch {
    mediaRecorder = new MediaRecorder(mediaStream);
  }

  mediaRecorder.ondataavailable = (event) => {
    if (event.data && event.data.size > 0) recordedChunks.push(event.data);
  };

  mediaRecorder.onstop = () => {
    recordedBlob = new Blob(recordedChunks, { type: "video/webm" });
    const localUrl = URL.createObjectURL(recordedBlob);
    if (recordedPreview) {
      recordedPreview.src = localUrl;
      recordedPreview.hidden = false;
    }
    recordedEmpty?.setAttribute("hidden", "hidden");
    if (videoStatus) videoStatus.textContent = "Recording complete";
    if (uploadState) uploadState.textContent = "Recorded locally";
    recordingIndicator?.classList.remove("active");
    stopTimer();
  };

  mediaRecorder.start();
  recordingIndicator?.classList.add("active");
  if (videoStatus) videoStatus.textContent = "Recording...";
  if (uploadState) uploadState.textContent = "Awaiting upload";
  startTimer(recordingTimer);
});

stopRecordingButton?.addEventListener("click", () => {
  if (mediaRecorder && mediaRecorder.state !== "inactive") {
    mediaRecorder.stop();
  }
});

uploadRecordingButton?.addEventListener("click", async () => {
  if (!recordedBlob) {
    if (uploadState) uploadState.textContent = "Nothing recorded yet";
    return;
  }

  const formData = new FormData();
  formData.append("video", recordedBlob, "answer.webm");
  if (uploadState) uploadState.textContent = "Uploading...";

  try {
    const response = await fetch(window.UPLOAD_VIDEO_URL, {
      method: "POST",
      body: formData,
    });
    const data = await response.json();
    if (!data.ok) {
      uploadState.textContent = data.error || "Upload failed";
      return;
    }
    if (uploadedVideoUrlInput) uploadedVideoUrlInput.value = data.url;
    if (recordedPreview) {
      recordedPreview.src = data.url;
      recordedPreview.hidden = false;
    }
    recordedEmpty?.setAttribute("hidden", "hidden");
    if (uploadState) uploadState.textContent = "Uploaded";
    if (videoStatus) videoStatus.textContent = "Saved to server";
  } catch {
    if (uploadState) uploadState.textContent = "Upload failed";
  }
});

window.addEventListener("beforeunload", () => {
  stopTimer();
  if (mediaStream) mediaStream.getTracks().forEach((track) => track.stop());
});

const historyDetail = document.getElementById("historyDetail");
document.querySelectorAll("[data-session-id]").forEach((button) => {
  button.addEventListener("click", async () => {
    const sessionId = button.getAttribute("data-session-id");
    if (!sessionId || !historyDetail) return;
    historyDetail.innerHTML = "<p class='muted-copy'>Loading saved answers...</p>";
    try {
      const response = await fetch(`/history/${sessionId}`);
      const payload = await response.json();
      if (!payload.length) {
        historyDetail.innerHTML = "<p class='muted-copy'>No saved answers for this session.</p>";
        return;
      }
      historyDetail.innerHTML = payload
        .map(
          (item) => `
            <article class="history-entry">
              <h4>${item.question}</h4>
              <p class="muted-copy">${item.feedback.evaluation.final_feedback}</p>
              ${item.video_url ? `<a class="history-link" href="${item.video_url}" target="_blank" rel="noreferrer">Open video answer</a>` : ""}
            </article>
          `
        )
        .join("");
      setActiveTab("tab-history");
    } catch {
      historyDetail.innerHTML = "<p class='muted-copy'>Could not load that session right now.</p>";
    }
  });
});

const skillCanvas = document.getElementById("skillChart");
const trendCanvas = document.getElementById("trendChart");

if (skillCanvas && window.DASHBOARD_CHARTS) {
  const charts = window.DASHBOARD_CHARTS;
  new Chart(skillCanvas, {
    type: "radar",
    data: {
      labels: charts.skill_labels,
      datasets: [
        {
          label: "Average Score",
          data: charts.skill_values,
          backgroundColor: "rgba(67, 97, 238, 0.16)",
          borderColor: "#4361ee",
          borderWidth: 2,
          pointBackgroundColor: "#4361ee",
        },
      ],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        r: {
          min: 0,
          max: 10,
          ticks: { stepSize: 2 },
        },
      },
    },
  });
}

if (trendCanvas && window.DASHBOARD_CHARTS) {
  const charts = window.DASHBOARD_CHARTS;
  new Chart(trendCanvas, {
    type: "line",
    data: {
      labels: charts.trend_labels,
      datasets: [
        {
          label: "Overall Score",
          data: charts.trend_values,
          fill: true,
          borderColor: "#4361ee",
          backgroundColor: "rgba(67, 97, 238, 0.14)",
          tension: 0.35,
        },
      ],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        y: {
          beginAtZero: true,
          max: 10,
        },
      },
    },
  });
}

const simulationTimer = document.getElementById("simulationTimer");
if (simulationTimer && window.SIMULATION_MODE) {
  let remaining = 120;
  window.setInterval(() => {
    remaining = Math.max(remaining - 1, 0);
    simulationTimer.textContent = formatTime(remaining);
  }, 1000);
}
