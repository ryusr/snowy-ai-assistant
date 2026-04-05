const STORAGE_KEY = "snowy.ai.settings";
const CORE_BRIDGE_ORIGIN =
  (window.SNOWY_AI_CONFIG && typeof window.SNOWY_AI_CONFIG.coreOrigin === "string"
    ? window.SNOWY_AI_CONFIG.coreOrigin.trim()
    : "") || "http://127.0.0.1:8765";
const DEFAULT_CHAT_ENDPOINT = `${CORE_BRIDGE_ORIGIN}/api/chat`;
const DEFAULT_STT_ENDPOINT = `${CORE_BRIDGE_ORIGIN}/api/stt`;
const DEFAULT_CALENDAR_ENDPOINT = `${CORE_BRIDGE_ORIGIN}/api/calendar-notes`;
const BUBBLE_AUTO_HIDE_MS = 5000;
const CALENDAR_MAX_YEARS = 50;
const DEFAULT_CALENDAR_COLOR = "#60a5fa";
const DEFAULT_CALENDAR_CATEGORY = "meeting";
const DEFAULT_CALENDAR_START_TIME = "09:00";
const DEFAULT_CALENDAR_END_TIME = "10:00";

const DEFAULT_CONFIG = {
  assistantName: "Snowy.ai",
  endpoint: DEFAULT_CHAT_ENDPOINT,
  method: "POST",
  headers: {
    "Content-Type": "application/json"
  },
  requestTimeoutMs: 45000,
  enableVoice: true,
  voiceLang: "en-US",
  voiceRate: 1,
  voicePitch: 1,
  voiceVolume: 1,
  fallbackDelayMs: 900,
  defaultSearch: false,
  inputPlaceholder: "Type a message...",
  enableIdleMotion: true,
  idleDelayMs: 10000,
  blinkMinMs: 2000,
  blinkMaxMs: 6000,
  eyeFollowStrength: 12,
  idleLookRange: 20
};

const BASE_CONFIG = sanitizeConfig({
  ...DEFAULT_CONFIG,
  ...(window.SNOWY_AI_CONFIG || {})
});

let config = mergeConfig(BASE_CONFIG, loadStoredConfig());

const IDLE_ACTIONS = [
  { name: "looking", duration: 3200 },
  { name: "scratching", duration: 2200 },
  { name: "swaying", duration: 3600 },
  { name: "curious", duration: 2800 },
  { name: "sleepy", duration: 3200 },
  { name: "bouncing", duration: 2400 }
];

const VOICE_START_THRESHOLD = 0.055;
const VOICE_CONTINUE_THRESHOLD = 0.03;
const VOICE_ACTIVITY_FRAMES = 4;
const VOICE_MIN_RECORDING_MS = 450;
const VOICE_END_SILENCE_MS = 950;
const SUPPORTED_RECORDER_TYPES = [
  "audio/webm;codecs=opus",
  "audio/webm",
  "audio/ogg;codecs=opus",
  "audio/mp4"
];
const EXPAND_PANEL_ICON =
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><path d="M8 3H3v5"></path><path d="M16 3h5v5"></path><path d="M21 16v5h-5"></path><path d="M3 16v5h5"></path><path d="M8 8 3 3"></path><path d="m16 8 5-5"></path><path d="m8 16-5 5"></path><path d="m16 16 5 5"></path></svg>';
const MINIMIZE_PANEL_ICON =
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><path d="M9 3H4v5"></path><path d="m4 4 6 6"></path><path d="M15 3h5v5"></path><path d="m20 4-6 6"></path><path d="M9 21H4v-5"></path><path d="m4 20 6-6"></path><path d="M15 21h5v-5"></path><path d="m20 20-6-6"></path></svg>';

const PANEL_IDS = ["search", "chat", "calendar"];
const DEFAULT_PANEL_LAYOUTS = {
  search: { open: true, side: "left", anchorTop: 104 },
  chat: { open: true, side: "right", anchorTop: 104 },
  calendar: { open: false, side: "right", anchorTop: 564 }
};

const state = {
  messages: [],
  searchSessions: [],
  calendarNotes: [],
  calendarSelectedDate: getTodayIso(),
  calendarMonthValue: getMonthValue(new Date()),
  calendarDraft: createDefaultCalendarDraft(),
  calendarSelectionActivated: false,
  calendarLoading: false,
  calendarSaving: false,
  calendarStatus: "",
  calendarStatusType: "",
  useSearch: config.defaultSearch,
  isLoading: false,
  isSpeaking: false,
  isBlinking: false,
  voiceModeEnabled: false,
  voiceSupported: false,
  isListening: false,
  idleAction: "none",
  lastIdleAction: "none",
  lastActivity: Date.now(),
  lookTimeoutId: 0,
  blinkTimeoutId: 0,
  idleActionTimeoutId: 0,
  idleWatcherId: 0,
  voiceStatusTimeoutId: 0,
  calendarStatusTimeoutId: 0,
  bubbleTimeoutId: 0,
  bubbleMessageId: "",
  pointerDeltaX: 0,
  pointerDeltaY: 0,
  activeAudio: null,
  mediaStream: null,
  mediaRecorder: null,
  audioContext: null,
  analyser: null,
  sourceNode: null,
  micChunks: [],
  monitorFrameId: 0,
  voiceActivityFrames: 0,
  recordingStartedAt: 0,
  lastVoiceDetectedAt: 0,
  voiceStatusMessage: "",
  settingsOpen: false,
  panelLayouts: clonePanelLayouts(),
  expandedPanelId: "",
  panelRestoreOpen: createClosedPanelRestoreState(),
  activePanelDrag: "",
  panelDragX: 0,
  panelDragY: 0,
  panelDragSide: "left",
  panelDragOffsetX: 0,
  panelDragOffsetY: 0
};

const elements = {
  appShell: document.querySelector(".app-shell"),
  brandTitle: document.querySelector(".brand h1"),
  searchPanel: document.querySelector("#search-panel"),
  searchPanelHandle: document.querySelector("#search-panel-handle"),
  searchPanelExpand: document.querySelector("#search-panel-expand"),
  searchPanelToggle: document.querySelector("#search-panel-toggle"),
  searchPanelList: document.querySelector("#search-panel-list"),
  searchPanelEmpty: document.querySelector("#search-panel-empty"),
  chatPanel: document.querySelector("#chat-panel"),
  chatPanelHandle: document.querySelector("#chat-panel-handle"),
  chatPanelExpand: document.querySelector("#chat-panel-expand"),
  chatPanelToggle: document.querySelector("#chat-panel-toggle"),
  chatPanelList: document.querySelector("#chat-panel-list"),
  chatPanelEmpty: document.querySelector("#chat-panel-empty"),
  calendarPanel: document.querySelector("#calendar-panel"),
  calendarPanelHandle: document.querySelector("#calendar-panel-handle"),
  calendarPanelExpand: document.querySelector("#calendar-panel-expand"),
  calendarPanelToggle: document.querySelector("#calendar-panel-toggle"),
  calendarGrid: document.querySelector("#calendar-grid"),
  calendarSelectedDate: document.querySelector("#calendar-selected-date"),
  calendarStatus: document.querySelector("#calendar-status"),
  calendarNoteList: document.querySelector("#calendar-note-list"),
  calendarNoteEmpty: document.querySelector("#calendar-note-empty"),
  calendarNoteCount: document.querySelector("#calendar-note-count"),
  calendarEditorHint: document.querySelector("#calendar-editor-hint"),
  calendarEditorSection: document.querySelector("#calendar-editor-section"),
  calendarForm: document.querySelector("#calendar-form"),
  calendarPrev: document.querySelector("#calendar-prev"),
  calendarNext: document.querySelector("#calendar-next"),
  calendarToday: document.querySelector("#calendar-today"),
  calendarMonthPicker: document.querySelector("#calendar-month-picker"),
  calendarTitle: document.querySelector("#calendar-title"),
  calendarCategory: document.querySelector("#calendar-category"),
  calendarColor: document.querySelector("#calendar-color"),
  calendarStartTime: document.querySelector("#calendar-start-time"),
  calendarEndTime: document.querySelector("#calendar-end-time"),
  calendarDetails: document.querySelector("#calendar-details"),
  calendarSaveButton: document.querySelector("#calendar-save-button"),
  calendarColorPresets: document.querySelector("#calendar-color-presets"),
  composer: document.querySelector("#composer"),
  chatInput: document.querySelector("#chat-input"),
  sendButton: document.querySelector("#send-button"),
  searchToggle: document.querySelector("#search-toggle"),
  robot: document.querySelector("#robot"),
  messageBubble: document.querySelector("#message-bubble"),
  messageContent: document.querySelector("#message-content"),
  loadingDots: document.querySelector("#loading-dots"),
  messageSources: document.querySelector("#message-sources"),
  voiceToggle: document.querySelector("#voice-toggle"),
  voiceStatus: document.querySelector("#voice-status"),
  settingsButton: document.querySelector("#settings-button"),
  settingsShell: document.querySelector("#settings-shell"),
  settingsBackdrop: document.querySelector("#settings-backdrop"),
  settingsForm: document.querySelector("#settings-form"),
  settingsClose: document.querySelector("#settings-close"),
  settingsCancel: document.querySelector("#settings-cancel"),
  settingsReset: document.querySelector("#settings-reset"),
  settingsStatus: document.querySelector("#settings-status"),
  rangeValues: {
    voiceRate: document.querySelector("#setting-voice-rate-value"),
    voicePitch: document.querySelector("#setting-voice-pitch-value"),
    voiceVolume: document.querySelector("#setting-voice-volume-value"),
    eyeFollowStrength: document.querySelector("#setting-eye-follow-strength-value"),
    idleLookRange: document.querySelector("#setting-idle-look-range-value")
  }
};

initialize();

function initialize() {
  initializeVoiceRecognition();
  applyConfigToUi();
  populateSettingsForm();
  bindEvents();
  scheduleBlink();
  startIdleWatcher();
  syncCalendarFormFields();
  render();
  void hydrateCalendarNotes();
}

function bindEvents() {
  elements.composer.addEventListener("submit", handleSubmit);
  elements.chatInput.addEventListener("input", renderComposerState);
  elements.searchToggle.addEventListener("click", handleSearchToggle);
  elements.searchPanelToggle.addEventListener("click", handleSearchPanelToggle);
  elements.chatPanelToggle.addEventListener("click", handleChatPanelToggle);
  elements.calendarPanelToggle.addEventListener("click", handleCalendarPanelToggle);
  elements.searchPanelHandle.addEventListener("pointerdown", (event) => handlePanelDragStart("search", event));
  elements.chatPanelHandle.addEventListener("pointerdown", (event) => handlePanelDragStart("chat", event));
  elements.calendarPanelHandle.addEventListener("pointerdown", (event) => handlePanelDragStart("calendar", event));
  elements.searchPanelExpand.addEventListener("click", () => handlePanelExpandToggle("search"));
  elements.chatPanelExpand.addEventListener("click", () => handlePanelExpandToggle("chat"));
  elements.calendarPanelExpand.addEventListener("click", () => handlePanelExpandToggle("calendar"));
  elements.calendarPrev.addEventListener("click", handleCalendarPrevMonth);
  elements.calendarNext.addEventListener("click", handleCalendarNextMonth);
  elements.calendarToday.addEventListener("click", handleCalendarJumpToday);
  elements.calendarMonthPicker.addEventListener("change", handleCalendarMonthChange);
  elements.calendarGrid.addEventListener("click", handleCalendarGridClick);
  elements.calendarForm.addEventListener("input", handleCalendarFormInput);
  elements.calendarForm.addEventListener("submit", handleCalendarFormSubmit);
  elements.calendarColorPresets.addEventListener("click", handleCalendarColorPresetClick);
  elements.voiceToggle.addEventListener("click", handleVoiceToggle);
  elements.settingsButton.addEventListener("click", toggleSettings);
  elements.settingsBackdrop.addEventListener("click", closeSettings);
  elements.settingsClose.addEventListener("click", closeSettings);
  elements.settingsCancel.addEventListener("click", closeSettings);
  elements.settingsReset.addEventListener("click", handleSettingsReset);
  elements.settingsForm.addEventListener("submit", handleSettingsSubmit);
  elements.settingsForm.addEventListener("input", handleSettingsInput);

  window.addEventListener("mousemove", handleMouseMove);
  window.addEventListener("pointermove", handlePanelDragMove);
  window.addEventListener("pointerup", handlePanelDragEnd);
  window.addEventListener("pointercancel", handlePanelDragEnd);
  window.addEventListener("keydown", handleWindowKeydown);
  window.addEventListener("resize", handleWindowResize);
  window.addEventListener("beforeunload", cleanupSpeech);
  window.addEventListener("beforeunload", cleanupVoiceMode);
}

function initializeVoiceRecognition() {
  state.voiceSupported = Boolean(
    window.MediaRecorder &&
      navigator.mediaDevices &&
      typeof navigator.mediaDevices.getUserMedia === "function" &&
      (window.AudioContext || window.webkitAudioContext)
  );
}

function applyConfigToUi() {
  document.title = config.assistantName;
  elements.chatInput.placeholder = config.inputPlaceholder;
  elements.chatInput.setAttribute("aria-label", config.inputPlaceholder);
  elements.robot.setAttribute("aria-label", config.assistantName);
  state.useSearch = config.defaultSearch;

  if (elements.brandTitle) {
    elements.brandTitle.innerHTML = renderBrandMarkup(config.assistantName);
  }

  if (!config.enableVoice) {
    cleanupSpeech();
    if (state.voiceModeEnabled) {
      cleanupVoiceMode();
    }
  }

  if (!config.enableIdleMotion) {
    stopIdleAnimation();
  }

  updateEyePosition(state.pointerDeltaX, state.pointerDeltaY);
}

function renderBrandMarkup(name) {
  const safeName = String(name || DEFAULT_CONFIG.assistantName).trim();

  if (safeName.toLowerCase().endsWith(".ai")) {
    const label = safeName.slice(0, -3);
    return `${escapeHtml(label)}<span>.ai</span>`;
  }

  return escapeHtml(safeName);
}

function handleWindowKeydown(event) {
  registerActivity();

  if (event.key === "Escape" && state.settingsOpen) {
    closeSettings();
  }
}

function toggleSettings() {
  if (state.settingsOpen) {
    closeSettings();
    return;
  }

  openSettings();
}

function openSettings() {
  state.settingsOpen = true;
  registerActivity();
  if (state.voiceModeEnabled && state.isListening) {
    stopVoiceRecognition();
  }
  populateSettingsForm();
  setSettingsStatus("");
  elements.settingsShell.hidden = false;
  elements.settingsButton.setAttribute("aria-expanded", "true");

  window.setTimeout(() => {
    const firstField = elements.settingsForm.elements.namedItem("inputPlaceholder");
    if (firstField && typeof firstField.focus === "function") {
      firstField.focus();
    }
  }, 0);
}

function closeSettings() {
  state.settingsOpen = false;
  elements.settingsShell.hidden = true;
  elements.settingsButton.setAttribute("aria-expanded", "false");
  elements.settingsButton.focus();
  resumeVoiceModeIfNeeded();
}

function handleSettingsInput(event) {
  const target = event.target;
  if (!(target instanceof HTMLInputElement) || target.type !== "range") {
    return;
  }

  updateRangeValueLabel(target.name, target.value);
}

function handleSettingsReset() {
  try {
    config = mergeConfig(BASE_CONFIG, {});
    persistSettings(config);
    applyConfigToUi();
    populateSettingsForm();
    scheduleBlink();
    setSettingsStatus("Settings were reset to the default Snowy.ai configuration.", "success");
    render();
  } catch (error) {
    setSettingsStatus(error.message || "Could not reset settings.", "error");
  }
}

function handleSettingsSubmit(event) {
  event.preventDefault();

  try {
    const fields = elements.settingsForm.elements;
    const nextConfig = mergeConfig(BASE_CONFIG, {
      endpoint: fields.namedItem("endpoint").value,
      method: fields.namedItem("method").value,
      headers: parseHeadersInput(fields.namedItem("headers").value),
      requestTimeoutMs: fields.namedItem("requestTimeoutMs").value,
      fallbackDelayMs: fields.namedItem("fallbackDelayMs").value,
      defaultSearch: fields.namedItem("defaultSearch").checked,
      inputPlaceholder: fields.namedItem("inputPlaceholder").value,
      enableVoice: fields.namedItem("enableVoice").checked,
      voiceLang: fields.namedItem("voiceLang").value,
      voiceRate: fields.namedItem("voiceRate").value,
      voicePitch: fields.namedItem("voicePitch").value,
      voiceVolume: fields.namedItem("voiceVolume").value,
      enableIdleMotion: fields.namedItem("enableIdleMotion").checked,
      idleDelayMs: fields.namedItem("idleDelayMs").value,
      blinkMinMs: fields.namedItem("blinkMinMs").value,
      blinkMaxMs: fields.namedItem("blinkMaxMs").value,
      eyeFollowStrength: fields.namedItem("eyeFollowStrength").value,
      idleLookRange: fields.namedItem("idleLookRange").value
    });

    config = nextConfig;
    persistSettings(config);
    applyConfigToUi();
    populateSettingsForm();
    scheduleBlink();
    setSettingsStatus("Settings saved. Snowy.ai is now using the new configuration.", "success");
    render();
  } catch (error) {
    setSettingsStatus(error.message || "Could not save settings.", "error");
  }
}

function populateSettingsForm() {
  const fields = elements.settingsForm.elements;

  fields.namedItem("inputPlaceholder").value = config.inputPlaceholder;
  fields.namedItem("defaultSearch").checked = config.defaultSearch;
  fields.namedItem("endpoint").value = config.endpoint;
  fields.namedItem("method").value = config.method;
  fields.namedItem("requestTimeoutMs").value = String(config.requestTimeoutMs);
  fields.namedItem("fallbackDelayMs").value = String(config.fallbackDelayMs);
  fields.namedItem("headers").value = JSON.stringify(config.headers, null, 2);
  fields.namedItem("enableVoice").checked = config.enableVoice;
  fields.namedItem("voiceLang").value = config.voiceLang;
  fields.namedItem("voiceRate").value = String(config.voiceRate);
  fields.namedItem("voicePitch").value = String(config.voicePitch);
  fields.namedItem("voiceVolume").value = String(config.voiceVolume);
  fields.namedItem("enableIdleMotion").checked = config.enableIdleMotion;
  fields.namedItem("idleDelayMs").value = String(config.idleDelayMs);
  fields.namedItem("blinkMinMs").value = String(config.blinkMinMs);
  fields.namedItem("blinkMaxMs").value = String(config.blinkMaxMs);
  fields.namedItem("eyeFollowStrength").value = String(config.eyeFollowStrength);
  fields.namedItem("idleLookRange").value = String(config.idleLookRange);

  updateRangeValueLabel("voiceRate", config.voiceRate);
  updateRangeValueLabel("voicePitch", config.voicePitch);
  updateRangeValueLabel("voiceVolume", config.voiceVolume);
  updateRangeValueLabel("eyeFollowStrength", config.eyeFollowStrength);
  updateRangeValueLabel("idleLookRange", config.idleLookRange);
}

function updateRangeValueLabel(name, value) {
  const target = elements.rangeValues[name];
  if (!target) {
    return;
  }

  const numericValue = Number(value);

  switch (name) {
    case "voiceRate":
    case "voicePitch":
    case "voiceVolume":
      target.textContent = numericValue.toFixed(2);
      break;
    case "eyeFollowStrength":
    case "idleLookRange":
      target.textContent = `${Math.round(numericValue)} px`;
      break;
    default:
      target.textContent = String(value);
  }
}

function setSettingsStatus(message, type = "") {
  elements.settingsStatus.textContent = message;
  elements.settingsStatus.classList.remove("is-success", "is-error");

  if (type === "success") {
    elements.settingsStatus.classList.add("is-success");
  }

  if (type === "error") {
    elements.settingsStatus.classList.add("is-error");
  }
}

function renderVoiceState() {
  elements.voiceToggle.classList.toggle("is-active", state.voiceModeEnabled);
  elements.voiceToggle.classList.toggle("is-listening", state.isListening);
  elements.voiceToggle.disabled = !state.voiceSupported;
  elements.voiceToggle.setAttribute("aria-pressed", String(state.voiceModeEnabled));
  elements.voiceToggle.setAttribute(
    "title",
    state.voiceModeEnabled ? "Turn off voice mode" : "Turn on voice mode"
  );
  elements.voiceToggle.textContent = getVoiceToggleLabel();

  if (state.voiceStatusMessage) {
    elements.voiceStatus.hidden = false;
    elements.voiceStatus.textContent = state.voiceStatusMessage;
  } else {
    elements.voiceStatus.hidden = true;
    elements.voiceStatus.textContent = "";
  }
}

function getVoiceToggleLabel() {
  if (!config.enableVoice) {
    return "Voice mode is disabled in settings";
  }

  if (!state.voiceSupported) {
    return "Voice mode is not supported in this browser";
  }

  if (state.voiceModeEnabled) {
    return "Click to stop voice mode";
  }

  return "Click to start voice mode";
}

function setVoiceStatus(message, autoClearMs = 0) {
  clearTimeout(state.voiceStatusTimeoutId);
  state.voiceStatusMessage = message;
  renderVoiceState();

  if (autoClearMs > 0) {
    state.voiceStatusTimeoutId = window.setTimeout(() => {
      state.voiceStatusMessage = "";
      renderVoiceState();
    }, autoClearMs);
  }
}

function handleVoiceToggle() {
  registerActivity();

  if (!config.enableVoice) {
    setVoiceStatus("Voice mode is disabled in settings.");
    return;
  }

  if (!state.voiceSupported) {
    setVoiceStatus("Voice mode is not supported in this browser.");
    return;
  }

  if (state.voiceModeEnabled) {
    state.voiceModeEnabled = false;
    stopVoiceRecognition();
    setVoiceStatus("", 0);
    return;
  }

  state.voiceModeEnabled = true;
  setVoiceStatus("Voice mode is starting...");
  startVoiceRecognition();
}

function startVoiceRecognition() {
  if (!state.voiceModeEnabled || state.settingsOpen) {
    renderVoiceState();
    return;
  }

  ensureVoicePipeline()
    .then(() => {
      if (!state.voiceModeEnabled) {
        return;
      }

      state.isListening = true;
      state.voiceActivityFrames = 0;
      setVoiceStatus("Voice mode is on. Speak when ready.");
      startVoiceMonitor();
      renderVoiceState();
    })
    .catch((error) => {
      console.error(error);
      state.voiceModeEnabled = false;
      state.isListening = false;
      setVoiceStatus("Could not start microphone mode. Check browser permission and try again.");
      renderVoiceState();
    });
}

function stopVoiceRecognition() {
  stopVoiceMonitor();
  stopActiveRecording();

  if (state.sourceNode) {
    try {
      state.sourceNode.disconnect();
    } catch (error) {
      console.debug(error);
    }
    state.sourceNode = null;
  }

  if (state.analyser) {
    state.analyser.disconnect();
    state.analyser = null;
  }

  if (state.mediaStream) {
    state.mediaStream.getTracks().forEach((track) => track.stop());
    state.mediaStream = null;
  }

  if (state.audioContext) {
    state.audioContext.close().catch(() => {});
    state.audioContext = null;
  }

  state.mediaRecorder = null;
  state.micChunks = [];
  state.isListening = false;
  renderVoiceState();
}

function resumeVoiceModeIfNeeded() {
  if (!state.voiceModeEnabled || state.isSpeaking || state.settingsOpen) {
    renderVoiceState();
    return;
  }

  window.setTimeout(() => {
    if (state.voiceModeEnabled && !state.isListening && !state.isSpeaking) {
      startVoiceRecognition();
    }
  }, 220);
}

function cleanupVoiceMode() {
  clearTimeout(state.voiceStatusTimeoutId);
  state.voiceModeEnabled = false;
  stopVoiceRecognition();
}

async function ensureVoicePipeline() {
  if (state.mediaStream && state.audioContext && state.analyser) {
    return;
  }

  const stream = await navigator.mediaDevices.getUserMedia({
    audio: {
      channelCount: 1,
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true
    }
  });

  const AudioContextClass = window.AudioContext || window.webkitAudioContext;
  const audioContext = new AudioContextClass();
  const sourceNode = audioContext.createMediaStreamSource(stream);
  const analyser = audioContext.createAnalyser();
  analyser.fftSize = 1024;
  analyser.smoothingTimeConstant = 0.82;
  sourceNode.connect(analyser);

  state.mediaStream = stream;
  state.audioContext = audioContext;
  state.sourceNode = sourceNode;
  state.analyser = analyser;
}

function startVoiceMonitor() {
  stopVoiceMonitor();
  state.monitorFrameId = window.requestAnimationFrame(monitorVoiceInput);
}

function stopVoiceMonitor() {
  if (state.monitorFrameId) {
    window.cancelAnimationFrame(state.monitorFrameId);
    state.monitorFrameId = 0;
  }
}

function monitorVoiceInput() {
  if (!state.voiceModeEnabled || !state.analyser) {
    state.monitorFrameId = 0;
    return;
  }

  if (state.isSpeaking || state.isLoading || state.settingsOpen) {
    state.monitorFrameId = window.requestAnimationFrame(monitorVoiceInput);
    return;
  }

  const level = readMicrophoneLevel(state.analyser);
  const now = performance.now();

  if (state.mediaRecorder && state.mediaRecorder.state === "recording") {
    if (level >= VOICE_CONTINUE_THRESHOLD) {
      state.lastVoiceDetectedAt = now;
    }

    if (
      now - state.recordingStartedAt >= VOICE_MIN_RECORDING_MS &&
      now - state.lastVoiceDetectedAt >= VOICE_END_SILENCE_MS
    ) {
      stopActiveRecording();
    }
  } else {
    if (level >= VOICE_START_THRESHOLD) {
      state.voiceActivityFrames += 1;
    } else {
      state.voiceActivityFrames = 0;
    }

    if (state.voiceActivityFrames >= VOICE_ACTIVITY_FRAMES) {
      beginVoiceRecording();
    }
  }

  state.monitorFrameId = window.requestAnimationFrame(monitorVoiceInput);
}

function beginVoiceRecording() {
  if (!state.mediaStream || state.isSpeaking || state.isLoading) {
    return;
  }

  const mimeType = getRecorderMimeType();
  const recorder = mimeType ? new MediaRecorder(state.mediaStream, { mimeType }) : new MediaRecorder(state.mediaStream);

  state.mediaRecorder = recorder;
  state.micChunks = [];
  state.voiceActivityFrames = 0;
  state.recordingStartedAt = performance.now();
  state.lastVoiceDetectedAt = state.recordingStartedAt;
  setVoiceStatus("Listening...");

  recorder.ondataavailable = (event) => {
    if (event.data && event.data.size > 0) {
      state.micChunks.push(event.data);
    }
  };

  recorder.onerror = () => {
    setVoiceStatus("Microphone recording hit an issue. Trying again...", 1800);
  };

  recorder.onstop = async () => {
    const mime = recorder.mimeType || mimeType || "audio/webm";
    const blob = new Blob(state.micChunks, { type: mime });
    state.mediaRecorder = null;
    state.micChunks = [];

    if (!blob.size) {
      setVoiceStatus("I did not catch that. Try speaking a little closer to the mic.", 1800);
      resumeVoiceModeIfNeeded();
      return;
    }

    setVoiceStatus("Transcribing...");

    try {
      const transcript = await transcribeVoiceBlob(blob);
      if (!transcript) {
        setVoiceStatus("I did not catch that. Try again when you are ready.", 1800);
        resumeVoiceModeIfNeeded();
        return;
      }

      setVoiceStatus(`Heard: ${transcript}`, 1200);
      await submitRecognizedText(transcript);
    } catch (error) {
      console.error(error);
      setVoiceStatus("Voice transcription failed. Check CORE/STT and try again.", 2200);
      resumeVoiceModeIfNeeded();
    }
  };

  recorder.start();
}

function stopActiveRecording() {
  if (state.mediaRecorder && state.mediaRecorder.state === "recording") {
    state.mediaRecorder.stop();
  }
}

function readMicrophoneLevel(analyser) {
  const buffer = new Uint8Array(analyser.fftSize);
  analyser.getByteTimeDomainData(buffer);

  let sum = 0;
  for (let index = 0; index < buffer.length; index += 1) {
    const normalized = (buffer[index] - 128) / 128;
    sum += normalized * normalized;
  }

  return Math.sqrt(sum / buffer.length);
}

function getRecorderMimeType() {
  if (typeof MediaRecorder === "undefined" || typeof MediaRecorder.isTypeSupported !== "function") {
    return "";
  }

  for (const mimeType of SUPPORTED_RECORDER_TYPES) {
    if (MediaRecorder.isTypeSupported(mimeType)) {
      return mimeType;
    }
  }

  return "";
}

async function transcribeVoiceBlob(blob) {
  const endpoints = getSttEndpointCandidates();
  let lastError = null;

  for (const endpoint of endpoints) {
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), getEffectiveRequestTimeoutMs("stt"));

    try {
      const response = await fetch(endpoint, {
        method: "POST",
        headers: {
          "Content-Type": blob.type || "application/octet-stream"
        },
        body: blob,
        signal: controller.signal
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data = await response.json();
      const transcript = normalizeReply(data).trim();
      if (transcript) {
        return transcript;
      }
      lastError = new Error("Empty transcript from CORE/STT");
    } catch (error) {
      lastError = error;
    } finally {
      window.clearTimeout(timeoutId);
    }
  }

  throw lastError || new Error("CORE/STT is unavailable");
}

function handleSearchToggle() {
  state.useSearch = !state.useSearch;
  registerActivity();
  renderComposerState();
}

function handleSearchPanelToggle() {
  togglePanelWindow("search");
}

function handleChatPanelToggle() {
  togglePanelWindow("chat");
}

function handleCalendarPanelToggle() {
  togglePanelWindow("calendar");
}

function togglePanelWindow(panelId) {
  const layout = state.panelLayouts[panelId];
  if (!layout) {
    return;
  }

  if (state.expandedPanelId && state.expandedPanelId !== panelId) {
    const expandedPanelId = state.expandedPanelId;
    state.expandedPanelId = "";
    restorePanelsAfterExpansion(expandedPanelId);
    layout.open = true;
    registerActivity();
    renderPanels();
    return;
  }

  layout.open = !layout.open;
  if (!layout.open && state.expandedPanelId === panelId) {
    state.expandedPanelId = "";
    restorePanelsAfterExpansion(panelId);
  }
  if (state.activePanelDrag === panelId) {
    state.activePanelDrag = "";
  }
  registerActivity();
  renderPanels();
}

function handlePanelExpandToggle(panelId) {
  const layout = state.panelLayouts[panelId];
  if (!layout) {
    return;
  }

  if (state.expandedPanelId === panelId) {
    state.expandedPanelId = "";
    restorePanelsAfterExpansion(panelId);
    renderPanels();
    return;
  }

  state.panelRestoreOpen = PANEL_IDS.reduce((snapshot, currentPanelId) => {
    snapshot[currentPanelId] = Boolean(state.panelLayouts[currentPanelId]?.open);
    return snapshot;
  }, {});

  state.expandedPanelId = panelId;
  layout.open = true;
  PANEL_IDS.forEach((currentPanelId) => {
    if (currentPanelId !== panelId && state.panelLayouts[currentPanelId]) {
      state.panelLayouts[currentPanelId].open = false;
    }
  });

  if (state.activePanelDrag && state.activePanelDrag !== panelId) {
    state.activePanelDrag = "";
  }

  registerActivity();
  renderPanels();
}

function restorePanelsAfterExpansion(expandedPanelId) {
  PANEL_IDS.forEach((panelId) => {
    if (panelId === expandedPanelId) {
      return;
    }

    if (state.panelRestoreOpen[panelId] && state.panelLayouts[panelId]) {
      state.panelLayouts[panelId].open = true;
    }
  });

  state.panelRestoreOpen = createClosedPanelRestoreState();
}

function handlePanelDragStart(panelId, event) {
  if (!(event.target instanceof Element) || event.target.closest("button, a, input, textarea, select")) {
    return;
  }

  if (state.expandedPanelId === panelId) {
    return;
  }

  if (event.button !== 0) {
    return;
  }

  const panelElement = getPanelElement(panelId);
  if (!panelElement) {
    return;
  }

  const rect = panelElement.getBoundingClientRect();
  const dimensions = getPanelDimensions(panelId, getPanelMetrics());
  state.activePanelDrag = panelId;
  state.panelDragX = rect.left;
  state.panelDragY = rect.top;
  state.panelDragSide = state.panelLayouts[panelId]?.side || "left";
  state.panelDragOffsetX = event.clientX - rect.left;
  state.panelDragOffsetY = event.clientY - rect.top;
  const maxTop = Math.max(getPanelMetrics().minTop, window.innerHeight - 148 - dimensions.height);
  state.panelDragX = clamp(state.panelDragX, 8, window.innerWidth - dimensions.width - 8);
  state.panelDragY = clamp(state.panelDragY, getPanelMetrics().minTop, maxTop);

  document.body.classList.add("is-panel-dragging");
  registerActivity();
  renderPanels();
}

function handlePanelDragMove(event) {
  if (!state.activePanelDrag) {
    return;
  }

  const metrics = getPanelMetrics();
  const dimensions = getPanelDimensions(state.activePanelDrag, metrics);
  const maxTop = Math.max(metrics.minTop, window.innerHeight - 148 - dimensions.height);
  state.panelDragX = clamp(event.clientX - state.panelDragOffsetX, 8, window.innerWidth - dimensions.width - 8);
  state.panelDragY = clamp(event.clientY - state.panelDragOffsetY, metrics.minTop, maxTop);
  state.panelDragSide = state.panelDragX + dimensions.width / 2 < window.innerWidth / 2 ? "left" : "right";
  renderPanels();
}

function handlePanelDragEnd() {
  if (!state.activePanelDrag) {
    return;
  }

  const panelId = state.activePanelDrag;
  const layout = state.panelLayouts[panelId];
  const metrics = getPanelMetrics();
  const dimensions = getPanelDimensions(panelId, metrics);
  const maxTop = Math.max(metrics.minTop, window.innerHeight - 148 - dimensions.height);

  if (layout) {
    layout.side = state.panelDragSide;
    layout.anchorTop = clamp(state.panelDragY, metrics.minTop, maxTop);
  }

  state.activePanelDrag = "";
  document.body.classList.remove("is-panel-dragging");
  renderPanels();
}

function handleWindowResize() {
  const metrics = getPanelMetrics();
  PANEL_IDS.forEach((panelId) => {
    const layout = state.panelLayouts[panelId];
    if (!layout) {
      return;
    }

    const dimensions = getPanelDimensions(panelId, metrics);
    const maxTop = Math.max(metrics.minTop, window.innerHeight - 148 - dimensions.height);
    layout.anchorTop = clamp(layout.anchorTop, metrics.minTop, maxTop);
  });

  renderPanels();
}

async function handleSubmit(event) {
  event.preventDefault();

  const text = elements.chatInput.value.trim();
  if (!text || state.isLoading) {
    return;
  }

  elements.chatInput.value = "";
  renderComposerState();
  await submitMessage(text);
}

async function submitRecognizedText(transcript) {
  const text = transcript.trim();
  if (!text) {
    return;
  }

  if (state.isLoading) {
    elements.chatInput.value = text;
    renderComposerState();
    setVoiceStatus("Snowy.ai is still replying. Your transcript is waiting in the input box.", 2000);
    return;
  }

  elements.chatInput.value = "";
  renderComposerState();
  await submitMessage(text);
}

async function submitMessage(text) {
  const normalizedText = text.trim();
  if (!normalizedText || state.isLoading) {
    return false;
  }

  registerActivity();

  const userMessage = {
    id: createId(),
    role: "user",
    content: normalizedText,
    timestamp: Date.now()
  };

  state.messages.push(userMessage);
  state.isLoading = true;
  clearTimeout(state.bubbleTimeoutId);
  state.bubbleMessageId = "";
  render();

  try {
    const response = await requestAssistantReply(normalizedText);
    const assistantMessage = {
      id: createId(),
      role: "assistant",
      content: response.reply,
      timestamp: Date.now(),
      sources: response.sources,
      search: response.search,
      audioBase64: response.audioBase64 || "",
      audioMime: response.audioMime || ""
    };

    if (response.search && response.search.used) {
      state.searchSessions.unshift({
        id: createId(),
        query: response.search.query,
        results: response.search.results,
        provider: response.search.provider || "",
        providers: response.search.providers || [],
        images: response.search.images || [],
        overviewMarkdown: response.search.overviewMarkdown || "",
        prompt: normalizedText,
        timestamp: assistantMessage.timestamp
      });
    }

    state.messages.push(assistantMessage);
    state.isLoading = false;
    showBubbleForMessage(assistantMessage.id);
    render();
    await waitForNextPaint();

    if (config.enableVoice && assistantMessage.audioBase64) {
      await speak(assistantMessage.audioBase64, assistantMessage.audioMime);
    }
  } catch (error) {
    console.error(error);
    const isTimeout = error && error.name === "AbortError";
    state.messages.push({
      id: createId(),
      role: "assistant",
      content: isTimeout
        ? "Snowy.ai ใช้เวลาค้นหาหรือสังเคราะห์เสียงนานกว่าปกติค่ะ ลองรอสักครู่แล้วส่งใหม่อีกครั้งได้เลย"
        : "ยังเชื่อมต่อกับ CORE ไม่สำเร็จค่ะ ลองรัน `python script.py` แล้วตรวจ endpoint ใน Settings ให้ชี้ไปที่ CORE bridge อีกครั้ง",
      timestamp: Date.now(),
      sources: [],
      search: { used: false, query: "", results: [] }
    });
    showBubbleForMessage(state.messages[state.messages.length - 1].id);
    state.isLoading = false;
    render();
  } finally {
    state.isLoading = false;
    render();
    resumeVoiceModeIfNeeded();
  }

  return true;
}

function render() {
  renderRobotState();
  renderBubble();
  renderPanels();
  renderComposerState();
  renderVoiceState();
}

function renderRobotState() {
  elements.robot.classList.toggle("is-speaking", state.isSpeaking);
  elements.robot.classList.toggle("is-blinking", state.isBlinking);
  elements.robot.classList.toggle("is-looking", state.idleAction === "looking");
  elements.robot.classList.toggle("is-scratching", state.idleAction === "scratching");
  elements.robot.classList.toggle("is-swaying", state.idleAction === "swaying");
  elements.robot.classList.toggle("is-curious", state.idleAction === "curious");
  elements.robot.classList.toggle("is-sleepy", state.idleAction === "sleepy");
  elements.robot.classList.toggle("is-bouncing", state.idleAction === "bouncing");
}

function renderBubble() {
  const bubbleMessage = getMessageById(state.bubbleMessageId);
  const shouldShowBubble = state.isLoading || Boolean(bubbleMessage);

  elements.messageBubble.hidden = !shouldShowBubble;
  if (!shouldShowBubble) {
    elements.messageContent.textContent = "";
    elements.messageContent.hidden = false;
    elements.messageSources.innerHTML = "";
    elements.loadingDots.hidden = true;
    return;
  }

  if (state.isLoading) {
    elements.messageContent.textContent = "";
    elements.messageContent.hidden = true;
    elements.messageSources.innerHTML = "";
    elements.loadingDots.hidden = false;
    return;
  }

  elements.loadingDots.hidden = true;
  elements.messageContent.hidden = false;
  elements.messageContent.textContent = bubbleMessage.content;
  renderSources(bubbleMessage.sources || []);
}

function renderSources(sources) {
  elements.messageSources.innerHTML = "";

  sources.forEach((source) => {
    if (!source || !source.uri) {
      return;
    }

    const link = document.createElement("a");
    link.href = source.uri;
    link.target = "_blank";
    link.rel = "noreferrer";
    link.textContent = source.title || source.uri;
    elements.messageSources.appendChild(link);
  });
}

function renderPanels() {
  const metrics = getPanelMetrics();
  const dockedTops = getDockedPanelTops(metrics);

  PANEL_IDS.forEach((panelId) => {
    const panelElement = getPanelElement(panelId);
    const toggleElement = getPanelToggleElement(panelId);
    const expandElement = getPanelExpandElement(panelId);
    const layout = state.panelLayouts[panelId];
    if (!panelElement || !toggleElement || !expandElement || !layout) {
      return;
    }

    const side = state.activePanelDrag === panelId ? state.panelDragSide : layout.side;
    const dimensions = getPanelDimensions(panelId, metrics);
    const maxTop = Math.max(metrics.minTop, window.innerHeight - 148 - dimensions.height);
    const isExpanded = state.expandedPanelId === panelId;
    const top = isExpanded
      ? metrics.expandedTop
      : clamp(
          state.activePanelDrag === panelId ? state.panelDragY : dockedTops[panelId] ?? layout.anchorTop,
          metrics.minTop,
          maxTop
        );
    const expandedLeft = Math.max(8, Math.round((window.innerWidth - dimensions.width) / 2));

    panelElement.classList.toggle("is-open", layout.open);
    panelElement.classList.toggle("is-dragging", state.activePanelDrag === panelId);
    panelElement.classList.toggle("is-expanded", isExpanded);
    panelElement.classList.toggle("side-panel-left", side === "left");
    panelElement.classList.toggle("side-panel-right", side === "right");
    toggleElement.classList.toggle("side-panel-toggle-left", side === "left");
    toggleElement.classList.toggle("side-panel-toggle-right", side === "right");
    toggleElement.setAttribute("aria-expanded", String(layout.open));
    expandElement.classList.toggle("is-active", isExpanded);
    expandElement.setAttribute("aria-pressed", String(isExpanded));
    expandElement.setAttribute("aria-label", isExpanded ? "Restore panel size" : "Expand panel");
    expandElement.setAttribute("title", isExpanded ? "Restore panel size" : "Expand panel");
    expandElement.innerHTML = isExpanded ? MINIMIZE_PANEL_ICON : EXPAND_PANEL_ICON;

    panelElement.style.width = `${dimensions.width}px`;
    panelElement.style.height = `${dimensions.height}px`;
    panelElement.style.top = `${top}px`;

    if (isExpanded) {
      panelElement.style.left = `${expandedLeft}px`;
      panelElement.style.right = "auto";
    } else if (state.activePanelDrag === panelId) {
      panelElement.style.left = `${state.panelDragX}px`;
      panelElement.style.right = "auto";
    } else if (side === "left") {
      panelElement.style.left = `${metrics.edgeMargin}px`;
      panelElement.style.right = "auto";
    } else {
      panelElement.style.right = `${metrics.edgeMargin}px`;
      panelElement.style.left = "auto";
    }
  });

  renderSearchPanel();
  renderChatPanel();
  renderCalendarPanel();
}

function clonePanelLayouts() {
  return JSON.parse(JSON.stringify(DEFAULT_PANEL_LAYOUTS));
}

function createClosedPanelRestoreState() {
  return PANEL_IDS.reduce((snapshot, panelId) => {
    snapshot[panelId] = false;
    return snapshot;
  }, {});
}

function getPanelElement(panelId) {
  if (panelId === "search") {
    return elements.searchPanel;
  }

  if (panelId === "chat") {
    return elements.chatPanel;
  }

  if (panelId === "calendar") {
    return elements.calendarPanel;
  }

  return null;
}

function getPanelToggleElement(panelId) {
  if (panelId === "search") {
    return elements.searchPanelToggle;
  }

  if (panelId === "chat") {
    return elements.chatPanelToggle;
  }

  if (panelId === "calendar") {
    return elements.calendarPanelToggle;
  }

  return null;
}

function getPanelExpandElement(panelId) {
  if (panelId === "search") {
    return elements.searchPanelExpand;
  }

  if (panelId === "chat") {
    return elements.chatPanelExpand;
  }

  if (panelId === "calendar") {
    return elements.calendarPanelExpand;
  }

  return null;
}

function getPanelMetrics() {
  const small = window.innerWidth <= 640;
  const medium = window.innerWidth <= 900;
  const width = small
    ? Math.min(280, Math.max(236, window.innerWidth - 76))
    : medium
      ? Math.min(300, Math.max(250, window.innerWidth - 94))
      : Math.min(320, Math.max(280, Math.round(window.innerWidth * 0.24)));
  const calendarWidth = small
    ? Math.min(324, Math.max(280, window.innerWidth - 56))
    : medium
      ? Math.min(380, Math.max(320, window.innerWidth - 88))
      : Math.min(440, Math.max(360, Math.round(window.innerWidth * 0.31)));
  const height = small
    ? Math.min(360, Math.max(260, window.innerHeight - 284))
    : Math.min(430, Math.max(300, window.innerHeight - 252));
  const calendarHeight = small
    ? Math.min(510, Math.max(420, window.innerHeight - 208))
    : medium
      ? Math.min(620, Math.max(470, window.innerHeight - 188))
      : Math.min(720, Math.max(560, window.innerHeight - 176));
  const expandedInsetX = small ? 16 : medium ? 42 : 68;
  const expandedInsetY = small ? 154 : medium ? 184 : 220;
  const expandedSize = Math.max(
    340,
    Math.min(
      small ? 540 : medium ? 620 : 720,
      window.innerWidth - expandedInsetX * 2,
      window.innerHeight - expandedInsetY
    )
  );
  const expandedTop = Math.max(74, Math.round((window.innerHeight - expandedSize) / 2));
  const expandedWidth = expandedSize;
  const expandedHeight = expandedSize;
  const minTop = small ? 76 : medium ? 80 : 84;
  const edgeMargin = small ? 16 : 24;

  return {
    width,
    calendarWidth,
    height,
    calendarHeight,
    expandedWidth,
    expandedHeight,
    expandedTop,
    minTop,
    edgeMargin,
    stackGap: 18
  };
}

function getPanelDimensions(panelId, metrics) {
  const isExpanded = state.expandedPanelId === panelId;
  const collapsedWidth = panelId === "calendar" ? metrics.calendarWidth : metrics.width;
  const collapsedHeight = panelId === "calendar" ? metrics.calendarHeight : metrics.height;
  return {
    width: isExpanded ? metrics.expandedWidth : collapsedWidth,
    height: isExpanded ? metrics.expandedHeight : collapsedHeight
  };
}

function getDockedPanelTops(metrics) {
  const assignments = {};

  ["left", "right"].forEach((side) => {
    const groupedPanels = PANEL_IDS
      .filter((panelId) => panelId !== state.activePanelDrag)
      .map((panelId) => ({ panelId, layout: state.panelLayouts[panelId] }))
      .filter(({ layout }) => layout && layout.side === side)
      .sort((a, b) => a.layout.anchorTop - b.layout.anchorTop);

    let nextTop = metrics.minTop;

    groupedPanels.forEach(({ panelId, layout }, index) => {
      const dimensions = getPanelDimensions(panelId, metrics);
      const remaining = groupedPanels.length - index - 1;
      const maxTopForPanel = Math.max(
        metrics.minTop,
        window.innerHeight - 148 - dimensions.height - remaining * (dimensions.height + metrics.stackGap)
      );
      const desiredTop = clamp(layout.anchorTop, metrics.minTop, maxTopForPanel);
      const top = clamp(Math.max(desiredTop, nextTop), metrics.minTop, maxTopForPanel);
      assignments[panelId] = top;
      nextTop = top + dimensions.height + metrics.stackGap;
    });
  });

  return assignments;
}

function renderSearchPanel() {
  elements.searchPanelList.innerHTML = "";
  const hasSessions = state.searchSessions.length > 0;
  elements.searchPanelEmpty.hidden = hasSessions;
  elements.searchPanelList.hidden = !hasSessions;

  state.searchSessions.forEach((session) => {
    const sessionCard = document.createElement("article");
    sessionCard.className = "search-session";

    const header = document.createElement("div");
    header.className = "search-session-header";

    const label = document.createElement("span");
    label.className = "search-session-label";
    label.textContent = getSearchSessionLabel(session);

    const time = document.createElement("span");
    time.className = "search-session-time";
    time.textContent = formatTimestamp(session.timestamp);

    header.append(label, time);
    sessionCard.appendChild(header);

    if ((session.images || []).length > 0) {
      const imageStrip = document.createElement("div");
      imageStrip.className = "search-image-strip";

      session.images.slice(0, 3).forEach((image) => {
        if (!image || !image.src) {
          return;
        }

        const imageLink = document.createElement("a");
        imageLink.className = "search-image-card";
        imageLink.href = image.href || image.src;
        imageLink.target = "_blank";
        imageLink.rel = "noreferrer";

        const imageElement = document.createElement("img");
        imageElement.className = "search-image";
        imageElement.src = image.src;
        imageElement.alt = image.alt || session.query || "Related image";
        imageElement.loading = "lazy";
        imageElement.referrerPolicy = "no-referrer";

        imageLink.appendChild(imageElement);
        imageStrip.appendChild(imageLink);
      });

      if (imageStrip.childElementCount > 0) {
        sessionCard.appendChild(imageStrip);
      }
    }

    if (session.overviewMarkdown) {
      const overviewCard = document.createElement("section");
      overviewCard.className = "search-overview";

      const overviewHeader = document.createElement("div");
      overviewHeader.className = "search-overview-header";

      const overviewLabel = document.createElement("span");
      overviewLabel.className = "search-overview-label";
      overviewLabel.textContent = "Overview";

      const copyButton = document.createElement("button");
      copyButton.className = "search-overview-copy";
      copyButton.type = "button";
      copyButton.textContent = "Copy";
      copyButton.addEventListener("click", () => copySearchOverview(session.overviewMarkdown, copyButton));

      overviewHeader.append(overviewLabel, copyButton);

      const overviewText = document.createElement("div");
      overviewText.className = "search-overview-markdown";
      renderMarkdownBlock(overviewText, session.overviewMarkdown);

      overviewCard.append(overviewHeader, overviewText);
      sessionCard.appendChild(overviewCard);
    }

    const resultsWrap = document.createElement("div");
    resultsWrap.className = "search-results";

    if ((session.results || []).length === 0) {
      const empty = document.createElement("div");
      empty.className = "search-results-empty";
      empty.textContent = session.provider
        ? `ค้นหาผ่าน ${session.provider} แล้ว แต่ยังไม่พบผลลัพธ์ที่ชัดเจนสำหรับคำค้นนี้`
        : "ระบบลองค้นหาแล้ว แต่ยังไม่พบผลลัพธ์ที่ชัดเจนสำหรับคำค้นนี้";
      resultsWrap.appendChild(empty);
    } else {
      (session.results || []).forEach((result) => {
        const link = document.createElement("a");
        link.className = "search-result-card";
        link.href = result.uri;
        link.target = "_blank";
        link.rel = "noreferrer";

        const title = document.createElement("div");
        title.className = "search-result-title";
        title.textContent = result.title || "Source";

        const source = document.createElement("div");
        source.className = "search-result-source";
        source.textContent = getSearchProviderLabel(result.source);

        const url = document.createElement("div");
        url.className = "search-result-url";
        url.textContent = result.uri;

        link.append(source, title, url);

        if (result.snippet) {
          const snippet = document.createElement("div");
          snippet.className = "search-result-snippet";
          snippet.textContent = result.snippet;
          link.appendChild(snippet);
        }

        resultsWrap.appendChild(link);
      });
    }

    sessionCard.appendChild(resultsWrap);
    elements.searchPanelList.appendChild(sessionCard);
  });
}

function renderChatPanel() {
  elements.chatPanelList.innerHTML = "";
  const turns = buildChatTurns();
  const hasTurns = turns.length > 0;
  elements.chatPanelEmpty.hidden = hasTurns;
  elements.chatPanelList.hidden = !hasTurns;

  [...turns]
    .reverse()
    .forEach((turn) => {
      const item = document.createElement("article");
      item.className = "history-item history-turn";

      if (turn.user) {
        item.appendChild(createHistoryMessageBlock("user", turn.user));
      }

      if (turn.assistant) {
        item.appendChild(createHistoryMessageBlock("assistant", turn.assistant));
      } else if (turn.pending) {
        item.appendChild(createHistoryPendingBlock());
      }

      const assistantMeta = turn.assistant?.search?.used || (turn.assistant?.sources || []).length;
      if (assistantMeta) {
        const meta = document.createElement("div");
        meta.className = "history-meta";
        meta.textContent = turn.assistant?.search?.query ? `Search: ${turn.assistant.search.query}` : "Search used";
        item.appendChild(meta);
      }

      elements.chatPanelList.appendChild(item);
    });
}

function renderCalendarPanel() {
  if (!elements.calendarGrid) {
    return;
  }

  const range = getCalendarRange();
  const selectedDate = clampDateToCalendarRange(parseIsoDate(state.calendarSelectedDate) || new Date());
  state.calendarSelectedDate = formatDateIso(selectedDate);
  state.calendarMonthValue = clampMonthValue(state.calendarMonthValue || getMonthValue(selectedDate));

  syncCalendarFormFields();
  renderCalendarStatus();
  renderCalendarGrid(selectedDate, range);
  renderCalendarNoteList();

  const shouldShowEditor = state.calendarSelectionActivated;
  elements.calendarEditorSection.hidden = !shouldShowEditor;
  elements.calendarEditorHint.hidden = shouldShowEditor;

  elements.calendarSaveButton.disabled = state.calendarSaving;
  elements.calendarSaveButton.textContent = state.calendarSaving ? "Saving..." : "Save Note";
}

function renderCalendarStatus() {
  const message =
    state.calendarStatus || (state.calendarLoading ? "Loading calendar notes..." : "");

  elements.calendarStatus.textContent = message;
  elements.calendarStatus.classList.remove("is-success", "is-error", "is-muted");

  if (!message) {
    return;
  }

  if (state.calendarStatusType === "success") {
    elements.calendarStatus.classList.add("is-success");
    return;
  }

  if (state.calendarStatusType === "error") {
    elements.calendarStatus.classList.add("is-error");
    return;
  }

  elements.calendarStatus.classList.add("is-muted");
}

function renderCalendarGrid(selectedDate, range) {
  elements.calendarGrid.innerHTML = "";
  elements.calendarSelectedDate.textContent = formatCalendarHeading(selectedDate);

  const monthDate = parseMonthValue(state.calendarMonthValue) || startOfMonth(selectedDate);
  const firstOfMonth = startOfMonth(monthDate);
  const firstWeekday = (firstOfMonth.getDay() + 6) % 7;
  const daysInMonth = getDaysInMonth(firstOfMonth);
  const currentIso = getTodayIso();
  const monthNotes = groupCalendarNotesByDate(state.calendarNotes);

  elements.calendarPrev.disabled = getMonthValue(firstOfMonth) <= range.minMonth;
  elements.calendarNext.disabled = getMonthValue(firstOfMonth) >= range.maxMonth;

  for (let index = 0; index < firstWeekday; index += 1) {
    const filler = document.createElement("div");
    filler.className = "calendar-day-spacer";
    elements.calendarGrid.appendChild(filler);
  }

  for (let day = 1; day <= daysInMonth; day += 1) {
    const dateObj = new Date(firstOfMonth.getFullYear(), firstOfMonth.getMonth(), day);
    const isoDate = formatDateIso(dateObj);
    const notes = monthNotes.get(isoDate) || [];
    const isOutOfRange = isoDate < range.minIso || isoDate > range.maxIso;

    const dayButton = document.createElement("button");
    dayButton.className = "calendar-day";
    dayButton.type = "button";
    dayButton.dataset.date = isoDate;
    dayButton.classList.toggle("is-selected", isoDate === state.calendarSelectedDate);
    dayButton.classList.toggle("is-today", isoDate === getTodayIso());
    dayButton.classList.toggle("is-disabled", isOutOfRange);
    dayButton.disabled = isOutOfRange;

    const dayNumber = document.createElement("span");
    dayNumber.className = "calendar-day-number";
    dayNumber.textContent = String(day);
    dayButton.appendChild(dayNumber);

    const dotRow = document.createElement("span");
    dotRow.className = "calendar-day-dots";

    notes.slice(0, 3).forEach((note) => {
      const dot = document.createElement("span");
      dot.className = "calendar-day-dot";
      dot.style.setProperty("--calendar-dot", note.color || DEFAULT_CALENDAR_COLOR);
      dotRow.appendChild(dot);
    });

    if (notes.length > 0) {
      dayButton.appendChild(dotRow);
    }

    if (isoDate === currentIso) {
      const badge = document.createElement("span");
      badge.className = "calendar-day-badge";
      badge.textContent = "Today";
      dayButton.appendChild(badge);
    }

    elements.calendarGrid.appendChild(dayButton);
  }
}

function renderCalendarNoteList() {
  const selectedNotes = getNotesForDate(state.calendarSelectedDate);
  const hasNotes = selectedNotes.length > 0;

  elements.calendarNoteCount.textContent = String(selectedNotes.length);
  elements.calendarNoteEmpty.hidden = hasNotes;
  elements.calendarNoteList.hidden = !hasNotes;
  elements.calendarNoteList.innerHTML = "";

  selectedNotes.forEach((note) => {
    const item = document.createElement("article");
    item.className = "calendar-note-card";

    const header = document.createElement("div");
    header.className = "calendar-note-header";

    const chip = document.createElement("span");
    chip.className = "calendar-note-chip";
    chip.style.setProperty("--calendar-note-color", note.color || DEFAULT_CALENDAR_COLOR);
    chip.textContent = formatCalendarCategory(note.category);

    const time = document.createElement("span");
    time.className = "calendar-note-time";
    time.textContent = `${note.startTime} - ${note.endTime}`;

    header.append(chip, time);

    const title = document.createElement("h4");
    title.className = "calendar-note-title";
    title.textContent = note.title;

    const details = document.createElement("p");
    details.className = "calendar-note-details";
    details.textContent = note.details || "No extra details.";

    item.append(header, title, details);
    elements.calendarNoteList.appendChild(item);
  });
}

function syncCalendarFormFields() {
  const range = getCalendarRange();
  elements.calendarMonthPicker.min = range.minMonth;
  elements.calendarMonthPicker.max = range.maxMonth;
  elements.calendarMonthPicker.value = clampMonthValue(state.calendarMonthValue);
  elements.calendarTitle.value = state.calendarDraft.title;
  elements.calendarCategory.value = state.calendarDraft.category;
  elements.calendarColor.value = state.calendarDraft.color;
  elements.calendarStartTime.value = state.calendarDraft.startTime;
  elements.calendarEndTime.value = state.calendarDraft.endTime;
  elements.calendarDetails.value = state.calendarDraft.details;

  [...elements.calendarColorPresets.querySelectorAll("[data-color]")].forEach((button) => {
    button.classList.toggle("is-selected", button.dataset.color === state.calendarDraft.color);
  });
}

function handleCalendarPrevMonth() {
  registerActivity();
  shiftCalendarMonth(-1);
}

function handleCalendarNextMonth() {
  registerActivity();
  shiftCalendarMonth(1);
}

function handleCalendarJumpToday() {
  registerActivity();
  const today = startOfLocalDay(new Date());
  state.calendarSelectedDate = formatDateIso(today);
  state.calendarMonthValue = getMonthValue(today);
  state.calendarSelectionActivated = false;
  renderCalendarPanel();
}

function handleCalendarMonthChange(event) {
  registerActivity();
  const nextMonth = clampMonthValue(event.target.value);
  state.calendarMonthValue = nextMonth;
  const nextMonthDate = parseMonthValue(nextMonth);
  if (!nextMonthDate) {
    return;
  }

  const selectedDate = parseIsoDate(state.calendarSelectedDate) || nextMonthDate;
  const nextSelectedDate = new Date(
    nextMonthDate.getFullYear(),
    nextMonthDate.getMonth(),
    Math.min(selectedDate.getDate(), getDaysInMonth(nextMonthDate))
  );
  state.calendarSelectedDate = formatDateIso(clampDateToCalendarRange(nextSelectedDate));
  state.calendarSelectionActivated = false;
  renderCalendarPanel();
}

function handleCalendarGridClick(event) {
  const target = event.target instanceof Element ? event.target.closest("[data-date]") : null;
  if (!target) {
    return;
  }

  registerActivity();
  state.calendarSelectedDate = String(target.dataset.date || state.calendarSelectedDate);
  state.calendarMonthValue = getMonthValue(parseIsoDate(state.calendarSelectedDate) || new Date());
  state.calendarSelectionActivated = true;
  renderCalendarPanel();
}

function handleCalendarFormInput(event) {
  const field = event.target;
  if (!(field instanceof HTMLInputElement || field instanceof HTMLSelectElement || field instanceof HTMLTextAreaElement)) {
    return;
  }

  const { name, value } = field;
  if (!name) {
    return;
  }

  state.calendarDraft = {
    ...state.calendarDraft,
    [name]: value
  };

  if (name === "color") {
    syncCalendarFormFields();
  }
}

async function handleCalendarFormSubmit(event) {
  event.preventDefault();
  registerActivity();

  const draft = {
    ...state.calendarDraft,
    title: state.calendarDraft.title.trim(),
    details: state.calendarDraft.details.trim()
  };

  if (!draft.title) {
    setCalendarStatus("Please enter a title before saving the note.", "error");
    renderCalendarPanel();
    return;
  }

  if (draft.endTime < draft.startTime) {
    setCalendarStatus("The end time must be later than the start time.", "error");
    renderCalendarPanel();
    return;
  }

  state.calendarSaving = true;
  setCalendarStatus("Saving note to CORE...", "muted");
  renderCalendarPanel();

  try {
    const savedNote = await saveCalendarNote({
      date: state.calendarSelectedDate,
      title: draft.title,
      details: draft.details,
      category: draft.category,
      color: draft.color,
      startTime: draft.startTime,
      endTime: draft.endTime
    });

    state.calendarNotes = [...state.calendarNotes.filter((note) => note.id !== savedNote.id), savedNote].sort(
      compareCalendarNotes
    );
    state.calendarDraft = createDefaultCalendarDraft({
      category: draft.category,
      color: draft.color
    });
    setCalendarStatus("Calendar note saved.", "success");
    queueCalendarStatusClear();
  } catch (error) {
    setCalendarStatus(error.message || "Could not save the calendar note.", "error");
  } finally {
    state.calendarSaving = false;
    renderCalendarPanel();
  }
}

function handleCalendarColorPresetClick(event) {
  const button = event.target instanceof Element ? event.target.closest("[data-color]") : null;
  if (!button) {
    return;
  }

  registerActivity();
  const color = String(button.dataset.color || DEFAULT_CALENDAR_COLOR);
  state.calendarDraft = {
    ...state.calendarDraft,
    color
  };
  syncCalendarFormFields();
}

async function hydrateCalendarNotes() {
  state.calendarLoading = true;
  setCalendarStatus("Loading calendar notes...", "muted");
  renderCalendarPanel();

  try {
    state.calendarNotes = await fetchCalendarNotes();
    setCalendarStatus("", "");
  } catch (error) {
    setCalendarStatus(error.message || "Could not load calendar notes from CORE.", "error");
  } finally {
    state.calendarLoading = false;
    renderCalendarPanel();
  }
}

function setCalendarStatus(message, type = "") {
  clearTimeout(state.calendarStatusTimeoutId);
  state.calendarStatus = message;
  state.calendarStatusType = type;
}

function queueCalendarStatusClear(delayMs = 2600) {
  clearTimeout(state.calendarStatusTimeoutId);
  state.calendarStatusTimeoutId = window.setTimeout(() => {
    state.calendarStatus = "";
    state.calendarStatusType = "";
    renderCalendarPanel();
  }, delayMs);
}

function shiftCalendarMonth(delta) {
  const currentMonth = parseMonthValue(state.calendarMonthValue) || startOfMonth(new Date());
  const nextMonth = new Date(currentMonth.getFullYear(), currentMonth.getMonth() + delta, 1);
  const clampedMonthValue = clampMonthValue(getMonthValue(nextMonth));
  const clampedMonth = parseMonthValue(clampedMonthValue) || currentMonth;
  const selectedDate = parseIsoDate(state.calendarSelectedDate) || currentMonth;
  const day = Math.min(selectedDate.getDate(), getDaysInMonth(clampedMonth));

  state.calendarMonthValue = clampedMonthValue;
  state.calendarSelectedDate = formatDateIso(
    clampDateToCalendarRange(new Date(clampedMonth.getFullYear(), clampedMonth.getMonth(), day))
  );
  state.calendarSelectionActivated = false;
  renderCalendarPanel();
}

function getNotesForDate(dateIso) {
  return [...state.calendarNotes]
    .filter((note) => note.date === dateIso)
    .sort(compareCalendarNotes);
}

function groupCalendarNotesByDate(notes) {
  const grouped = new Map();

  notes.forEach((note) => {
    if (!grouped.has(note.date)) {
      grouped.set(note.date, []);
    }
    grouped.get(note.date).push(note);
  });

  grouped.forEach((items) => items.sort(compareCalendarNotes));
  return grouped;
}

function formatCalendarHeading(dateObj) {
  try {
    return new Intl.DateTimeFormat("en-US", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric"
    }).format(dateObj);
  } catch (error) {
    return formatDateIso(dateObj);
  }
}

function formatCalendarCategory(category) {
  const label = String(category || "general").trim();
  if (!label) {
    return "General";
  }

  return label.charAt(0).toUpperCase() + label.slice(1);
}

function compareCalendarNotes(left, right) {
  return (
    String(left.date || "").localeCompare(String(right.date || "")) ||
    String(left.startTime || "").localeCompare(String(right.startTime || "")) ||
    String(left.endTime || "").localeCompare(String(right.endTime || "")) ||
    String(left.title || "").localeCompare(String(right.title || ""))
  );
}

function createDefaultCalendarDraft(overrides = {}) {
  return {
    title: "",
    category: DEFAULT_CALENDAR_CATEGORY,
    color: DEFAULT_CALENDAR_COLOR,
    startTime: DEFAULT_CALENDAR_START_TIME,
    endTime: DEFAULT_CALENDAR_END_TIME,
    details: "",
    ...overrides
  };
}

function getCalendarRange() {
  const minDate = startOfLocalDay(new Date());
  const maxDate = new Date(minDate.getFullYear() + CALENDAR_MAX_YEARS, minDate.getMonth(), minDate.getDate());

  return {
    minDate,
    maxDate,
    minIso: formatDateIso(minDate),
    maxIso: formatDateIso(maxDate),
    minMonth: getMonthValue(minDate),
    maxMonth: getMonthValue(maxDate)
  };
}

function getTodayIso() {
  return formatDateIso(startOfLocalDay(new Date()));
}

function startOfLocalDay(dateValue) {
  return new Date(dateValue.getFullYear(), dateValue.getMonth(), dateValue.getDate());
}

function startOfMonth(dateValue) {
  return new Date(dateValue.getFullYear(), dateValue.getMonth(), 1);
}

function getDaysInMonth(dateValue) {
  return new Date(dateValue.getFullYear(), dateValue.getMonth() + 1, 0).getDate();
}

function getMonthValue(dateValue) {
  return `${dateValue.getFullYear()}-${String(dateValue.getMonth() + 1).padStart(2, "0")}`;
}

function parseMonthValue(value) {
  const match = String(value || "").match(/^(\d{4})-(\d{2})$/);
  if (!match) {
    return null;
  }

  const month = Number(match[2]);
  if (month < 1 || month > 12) {
    return null;
  }

  return new Date(Number(match[1]), month - 1, 1);
}

function parseIsoDate(value) {
  const match = String(value || "").match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!match) {
    return null;
  }

  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const dateValue = new Date(year, month - 1, day);

  if (
    dateValue.getFullYear() !== year ||
    dateValue.getMonth() !== month - 1 ||
    dateValue.getDate() !== day
  ) {
    return null;
  }

  return startOfLocalDay(dateValue);
}

function clampDateToCalendarRange(dateValue) {
  const range = getCalendarRange();
  if (dateValue < range.minDate) {
    return range.minDate;
  }
  if (dateValue > range.maxDate) {
    return range.maxDate;
  }
  return startOfLocalDay(dateValue);
}

function clampMonthValue(monthValue) {
  const range = getCalendarRange();
  const monthDate = parseMonthValue(monthValue) || range.minDate;
  const clampedMonth = monthDate < range.minDate ? range.minDate : monthDate > range.maxDate ? range.maxDate : monthDate;
  return getMonthValue(clampedMonth);
}

function formatDateIso(dateValue) {
  return `${dateValue.getFullYear()}-${String(dateValue.getMonth() + 1).padStart(2, "0")}-${String(
    dateValue.getDate()
  ).padStart(2, "0")}`;
}

function renderComposerState() {
  const hasText = elements.chatInput.value.trim().length > 0;
  elements.sendButton.disabled = !hasText || state.isLoading;
  elements.searchToggle.classList.toggle("is-active", state.useSearch);
}

function handleMouseMove(event) {
  registerActivity();
  updatePointerFromViewport(event.clientX, event.clientY);
}

function updateEyePosition(x, y) {
  elements.robot.style.setProperty("--eye-x", `${x}px`);
  elements.robot.style.setProperty("--eye-y", `${y}px`);
}

function registerActivity() {
  state.lastActivity = Date.now();
  if (state.idleAction !== "none") {
    stopIdleAnimation();
  }
}

function scheduleBlink() {
  clearTimeout(state.blinkTimeoutId);

  const min = config.blinkMinMs;
  const max = Math.max(config.blinkMaxMs, min + 150);
  const nextBlinkIn = Math.random() * (max - min) + min;

  state.blinkTimeoutId = window.setTimeout(() => {
    state.isBlinking = true;
    renderRobotState();

    window.setTimeout(() => {
      state.isBlinking = false;
      renderRobotState();
      scheduleBlink();
    }, 150);
  }, nextBlinkIn);
}

function startIdleWatcher() {
  clearInterval(state.idleWatcherId);
  state.idleWatcherId = window.setInterval(() => {
    const idleDuration = Date.now() - state.lastActivity;
    if (
      !config.enableIdleMotion ||
      idleDuration <= config.idleDelayMs ||
      state.idleAction !== "none" ||
      state.isLoading ||
      state.isSpeaking ||
      state.settingsOpen
    ) {
      return;
    }

    const nextAction = pickRandomAction(
      IDLE_ACTIONS.map((action) => action.name),
      state.lastIdleAction
    );

    startIdleAction(nextAction);
  }, 1600);
}

function runLookAround() {
  if (state.idleAction !== "looking") {
    return;
  }

  const range = config.idleLookRange;
  updateEyePosition((Math.random() - 0.5) * range, (Math.random() - 0.5) * range);
  const nextLookIn = Math.random() * 1500 + 500;
  clearTimeout(state.lookTimeoutId);
  state.lookTimeoutId = window.setTimeout(runLookAround, nextLookIn);
}

function startIdleAction(actionName) {
  const action = IDLE_ACTIONS.find((entry) => entry.name === actionName);
  if (!action) {
    return;
  }

  stopIdleAnimation();
  state.idleAction = action.name;
  state.lastIdleAction = action.name;
  renderRobotState();

  if (action.name === "looking" || action.name === "curious") {
    runLookAround();
  }

  clearTimeout(state.idleActionTimeoutId);
  state.idleActionTimeoutId = window.setTimeout(() => {
    if (state.idleAction === action.name) {
      clearIdleAction();
    }
  }, action.duration);
}

function stopIdleAnimation() {
  clearTimeout(state.lookTimeoutId);
  clearTimeout(state.idleActionTimeoutId);
  clearIdleAction();
}

function clearIdleAction() {
  state.idleAction = "none";
  updateEyePosition(state.pointerDeltaX, state.pointerDeltaY);
  renderRobotState();
}

function getLastAssistantMessage() {
  for (let index = state.messages.length - 1; index >= 0; index -= 1) {
    if (state.messages[index].role === "assistant") {
      return state.messages[index];
    }
  }

  return null;
}

function getMessageById(messageId) {
  if (!messageId) {
    return null;
  }

  return state.messages.find((message) => message.id === messageId) || null;
}

function showBubbleForMessage(messageId) {
  clearTimeout(state.bubbleTimeoutId);
  state.bubbleMessageId = messageId || "";

  if (!state.bubbleMessageId) {
    return;
  }

  state.bubbleTimeoutId = window.setTimeout(() => {
    if (state.bubbleMessageId === messageId && !state.isLoading) {
      state.bubbleMessageId = "";
      renderBubble();
    }
  }, BUBBLE_AUTO_HIDE_MS);
}

function buildChatTurns() {
  const turns = [];

  state.messages.forEach((message) => {
    if (message.role === "user") {
      turns.push({
        id: message.id,
        user: message,
        assistant: null,
        pending: false
      });
      return;
    }

    const currentTurn = turns[turns.length - 1];
    if (message.role === "assistant" && currentTurn && !currentTurn.assistant) {
      currentTurn.assistant = message;
      currentTurn.pending = false;
      return;
    }

    turns.push({
      id: message.id,
      user: null,
      assistant: message.role === "assistant" ? message : null,
      pending: false
    });
  });

  const lastTurn = turns[turns.length - 1];
  if (state.isLoading && lastTurn && lastTurn.user && !lastTurn.assistant) {
    lastTurn.pending = true;
  }

  return turns.filter((turn) => turn.user || turn.assistant);
}

function createHistoryMessageBlock(role, message) {
  const block = document.createElement("section");
  block.className = `history-block is-${role}`;

  const header = document.createElement("div");
  header.className = "history-item-header";

  const roleLabel = document.createElement("span");
  roleLabel.className = `history-role ${role === "user" ? "is-user" : "is-assistant"}`;
  roleLabel.textContent = role === "user" ? "You" : config.assistantName;

  const time = document.createElement("span");
  time.className = "history-time";
  time.textContent = formatTimestamp(message.timestamp);

  header.append(roleLabel, time);

  const text = document.createElement("p");
  text.className = "history-text";
  text.textContent = message.content;

  block.append(header, text);
  return block;
}

function createHistoryPendingBlock() {
  const block = document.createElement("section");
  block.className = "history-block is-assistant is-pending";

  const header = document.createElement("div");
  header.className = "history-item-header";

  const roleLabel = document.createElement("span");
  roleLabel.className = "history-role is-assistant";
  roleLabel.textContent = config.assistantName;

  const time = document.createElement("span");
  time.className = "history-time";
  time.textContent = "Now";

  header.append(roleLabel, time);

  const text = document.createElement("p");
  text.className = "history-text";
  text.textContent = "Thinking...";

  block.append(header, text);
  return block;
}

async function fetchCalendarNotes() {
  const endpoints = getCalendarEndpointCandidates();
  const timeoutMs = Math.max(15000, Number(config.requestTimeoutMs) || DEFAULT_CONFIG.requestTimeoutMs);
  let lastError = null;

  for (const endpoint of endpoints) {
    let timeoutId = 0;

    try {
      const controller = new AbortController();
      timeoutId = window.setTimeout(() => controller.abort(), timeoutMs);
      const response = await fetch(endpoint, {
        method: "GET",
        signal: controller.signal
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data = await response.json();
      return normalizeCalendarNotes(data);
    } catch (error) {
      lastError = error;
    } finally {
      window.clearTimeout(timeoutId);
    }
  }

  throw lastError || new Error("Calendar endpoint is unavailable.");
}

async function saveCalendarNote(payload) {
  const endpoints = getCalendarEndpointCandidates();
  const timeoutMs = Math.max(15000, Number(config.requestTimeoutMs) || DEFAULT_CONFIG.requestTimeoutMs);
  let lastError = null;

  for (const endpoint of endpoints) {
    let timeoutId = 0;

    try {
      const controller = new AbortController();
      timeoutId = window.setTimeout(() => controller.abort(), timeoutMs);
      const response = await fetch(endpoint, {
        method: "POST",
        headers: {
          ...config.headers,
          "Content-Type": "application/json"
        },
        body: JSON.stringify(payload),
        signal: controller.signal
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(typeof data?.error === "string" ? data.error : `HTTP ${response.status}`);
      }

      const note = normalizeCalendarNote(data?.note);
      if (!note) {
        throw new Error("CORE returned an invalid calendar note.");
      }

      return note;
    } catch (error) {
      lastError = error;
    } finally {
      window.clearTimeout(timeoutId);
    }
  }

  throw lastError || new Error("Calendar endpoint is unavailable.");
}

async function requestAssistantReply(prompt) {
  const history = state.messages.map(({ role, content }) => ({ role, content }));
  const endpoints = getChatEndpointCandidates();
  let lastError = null;
  const timeoutMs = getEffectiveRequestTimeoutMs("chat");

  for (const endpoint of endpoints) {
    let timeoutId = 0;

    try {
      const controller = new AbortController();
      timeoutId = window.setTimeout(() => controller.abort(), timeoutMs);
      const response = await fetch(endpoint, {
        method: config.method,
        headers: config.headers,
        body: JSON.stringify({
          message: prompt,
          history,
          includeAudio: Boolean(config.enableVoice),
          options: {
            useSearch: state.useSearch
          }
        }),
        signal: controller.signal
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data = await response.json();
      const reply = normalizeReply(data).trim();
      if (reply) {
        return {
          reply,
          sources: normalizeSources(data),
          search: normalizeSearch(data),
          audioBase64: normalizeAudioBase64(data),
          audioMime: normalizeAudioMime(data)
        };
      }

      lastError = new Error("CORE returned an empty reply");
    } catch (error) {
      lastError = error;
    } finally {
      window.clearTimeout(timeoutId);
    }
  }

  throw lastError || new Error("CORE bridge is unavailable");
}

function getEffectiveRequestTimeoutMs(mode = "chat") {
  const configured = Number(config.requestTimeoutMs) || DEFAULT_CONFIG.requestTimeoutMs;

  if (mode === "stt") {
    return Math.max(configured, 30000);
  }

  if (config.enableVoice) {
    return Math.max(configured, 60000);
  }

  return Math.max(configured, 45000);
}

function normalizeReply(data) {
  if (!data) {
    return "";
  }

  if (typeof data === "string") {
    return data;
  }

  if (typeof data.assistant_text === "string") {
    return data.assistant_text;
  }

  if (typeof data.reply === "string") {
    return data.reply;
  }

  if (typeof data.text === "string") {
    return data.text;
  }

  if (typeof data.content === "string") {
    return data.content;
  }

  if (typeof data.choices?.[0]?.message?.content === "string") {
    return data.choices[0].message.content;
  }

  return "";
}

function normalizeSources(data) {
  const sources = Array.isArray(data?.sources) ? data.sources : [];
  return sources
    .filter((source) => source && (source.uri || source.url))
    .map((source) => ({
      title: source.title || source.name || "Source",
      uri: source.uri || source.url,
      snippet: source.snippet || source.description || ""
    }));
}

function normalizeSearch(data) {
  const search = data?.search && typeof data.search === "object" ? data.search : {};
  const results = Array.isArray(search.results) ? search.results : normalizeSources(data);
  const providers = Array.isArray(search.providers) ? search.providers : [];
  const images = Array.isArray(search.images) ? search.images : [];

  return {
    used: Boolean(search.used || results.length),
    status: typeof search.status === "string" ? search.status : "",
    query: typeof search.query === "string" ? search.query : "",
    provider: typeof search.provider === "string" ? search.provider : "",
    providers: providers
      .map((provider) => String(provider || "").trim().toLowerCase())
      .filter(Boolean),
    results: results
      .filter((result) => result && (result.uri || result.url))
      .map((result) => ({
        title: result.title || result.name || "Source",
        uri: result.uri || result.url,
        snippet: result.snippet || result.description || "",
        source: result.source || result.provider || ""
      })),
    images: images
      .filter((image) => image && image.src)
      .map((image) => ({
        src: image.src,
        href: image.href || image.src,
        alt: image.alt || "",
        provider: image.provider || ""
      })),
    overviewMarkdown:
      typeof search.overview_markdown === "string"
        ? search.overview_markdown
        : typeof search.overviewMarkdown === "string"
          ? search.overviewMarkdown
          : ""
  };
}

function getSearchProviderLabel(provider) {
  switch (String(provider || "").toLowerCase()) {
    case "searxng":
      return "Web Search";
    case "mediawiki":
      return "Wikipedia";
    default:
      return "Search";
  }
}

function getSearchSessionLabel(session) {
  const providers = Array.isArray(session?.providers) ? session.providers : [];
  const normalized = providers
    .map((provider) => String(provider || "").trim().toLowerCase())
    .filter(Boolean);

  if (normalized.includes("searxng") && normalized.includes("mediawiki")) {
    return "Web Search + Wikipedia";
  }

  if (normalized[0]) {
    return getSearchProviderLabel(normalized[0]);
  }

  return getSearchProviderLabel(session?.provider);
}

function renderMarkdownBlock(container, markdownText) {
  container.innerHTML = "";
  const lines = String(markdownText || "")
    .replace(/\r\n/g, "\n")
    .split("\n");

  let currentList = null;
  let currentListType = "";

  const closeList = () => {
    currentList = null;
    currentListType = "";
  };

  lines.forEach((rawLine) => {
    const line = rawLine.trim();
    if (!line) {
      closeList();
      return;
    }

    const headingMatch = line.match(/^(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      closeList();
      const level = Math.min(4, headingMatch[1].length + 1);
      const heading = document.createElement(`h${level}`);
      appendInlineMarkdown(heading, headingMatch[2]);
      container.appendChild(heading);
      return;
    }

    const unorderedMatch = line.match(/^[-*]\s+(.+)$/);
    if (unorderedMatch) {
      if (currentListType !== "ul") {
        closeList();
        currentList = document.createElement("ul");
        currentListType = "ul";
        container.appendChild(currentList);
      }
      const item = document.createElement("li");
      appendInlineMarkdown(item, unorderedMatch[1]);
      currentList.appendChild(item);
      return;
    }

    const orderedMatch = line.match(/^\d+\.\s+(.+)$/);
    if (orderedMatch) {
      if (currentListType !== "ol") {
        closeList();
        currentList = document.createElement("ol");
        currentListType = "ol";
        container.appendChild(currentList);
      }
      const item = document.createElement("li");
      appendInlineMarkdown(item, orderedMatch[1]);
      currentList.appendChild(item);
      return;
    }

    closeList();
    const paragraph = document.createElement("p");
    appendInlineMarkdown(paragraph, line);
    container.appendChild(paragraph);
  });
}

function appendInlineMarkdown(target, text) {
  const source = String(text || "");
  const pattern = /(\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)|`([^`]+)`|\*\*([^*]+)\*\*)/g;
  let lastIndex = 0;
  let match;

  while ((match = pattern.exec(source)) !== null) {
    if (match.index > lastIndex) {
      target.appendChild(document.createTextNode(source.slice(lastIndex, match.index)));
    }

    if (match[2] && match[3]) {
      const link = document.createElement("a");
      link.href = match[3];
      link.target = "_blank";
      link.rel = "noreferrer";
      link.textContent = match[2];
      target.appendChild(link);
    } else if (match[4]) {
      const code = document.createElement("code");
      code.textContent = match[4];
      target.appendChild(code);
    } else if (match[5]) {
      const strong = document.createElement("strong");
      strong.textContent = match[5];
      target.appendChild(strong);
    }

    lastIndex = pattern.lastIndex;
  }

  if (lastIndex < source.length) {
    target.appendChild(document.createTextNode(source.slice(lastIndex)));
  }
}

async function copySearchOverview(text, button) {
  if (!text) {
    return;
  }

  const fallbackCopy = () => {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "true");
    area.style.position = "absolute";
    area.style.left = "-9999px";
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    document.body.removeChild(area);
  };

  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      await navigator.clipboard.writeText(text);
    } else {
      fallbackCopy();
    }

    if (button) {
      const originalLabel = button.dataset.originalLabel || button.textContent || "Copy";
      button.dataset.originalLabel = originalLabel;
      button.textContent = "Copied";
      window.setTimeout(() => {
        button.textContent = originalLabel;
      }, 1400);
    }
  } catch (error) {
    try {
      fallbackCopy();
      if (button) {
        const originalLabel = button.dataset.originalLabel || button.textContent || "Copy";
        button.dataset.originalLabel = originalLabel;
        button.textContent = "Copied";
        window.setTimeout(() => {
          button.textContent = originalLabel;
        }, 1400);
      }
    } catch (fallbackError) {
      console.error(fallbackError || error);
    }
  }
}

function normalizeAudioBase64(data) {
  if (typeof data?.audio_base64 === "string") {
    return data.audio_base64;
  }

  if (typeof data?.audioBase64 === "string") {
    return data.audioBase64;
  }

  return "";
}

function normalizeAudioMime(data) {
  if (typeof data?.audio_mime === "string") {
    return data.audio_mime;
  }

  if (typeof data?.audioMime === "string") {
    return data.audioMime;
  }

  return "audio/wav";
}

function getChatEndpointCandidates() {
  const configured = normalizeEndpoint(config.endpoint);
  const fallback = DEFAULT_CHAT_ENDPOINT;
  return uniqueStrings([configured, fallback]);
}

function getSttEndpointCandidates() {
  const chatEndpoints = getChatEndpointCandidates();
  const derived = chatEndpoints.map((endpoint) => buildSiblingApiEndpoint(endpoint, "/api/stt"));
  return uniqueStrings([...derived, DEFAULT_STT_ENDPOINT]);
}

function getCalendarEndpointCandidates() {
  const chatEndpoints = getChatEndpointCandidates();
  const derived = chatEndpoints.map((endpoint) => buildSiblingApiEndpoint(endpoint, "/api/calendar-notes"));
  return uniqueStrings([...derived, DEFAULT_CALENDAR_ENDPOINT]);
}

function buildSiblingApiEndpoint(endpoint, apiPath) {
  const normalized = normalizeEndpoint(endpoint);
  if (!normalized) {
    return normalizeEndpoint(apiPath);
  }

  try {
    const url = new URL(normalized, window.location.origin);
    url.pathname = apiPath;
    url.search = "";
    url.hash = "";
    return url.toString();
  } catch (error) {
    return normalizeEndpoint(apiPath);
  }
}

function normalizeEndpoint(value) {
  const raw = typeof value === "string" ? value.trim() : "";
  if (!raw) {
    return DEFAULT_CHAT_ENDPOINT;
  }

  if (/^https?:\/\//i.test(raw)) {
    return raw;
  }

  if (raw.startsWith("/")) {
    const preferredOrigin = window.location.origin === CORE_BRIDGE_ORIGIN ? window.location.origin : CORE_BRIDGE_ORIGIN;
    return new URL(raw, preferredOrigin).toString();
  }

  try {
    return new URL(raw, window.location.origin).toString();
  } catch (error) {
    return DEFAULT_CHAT_ENDPOINT;
  }
}

function uniqueStrings(values) {
  return [...new Set(values.filter((value) => typeof value === "string" && value.trim()))];
}

function normalizeCalendarNotes(data) {
  const source = Array.isArray(data?.notes) ? data.notes : Array.isArray(data) ? data : [];
  return source
    .map((note) => normalizeCalendarNote(note))
    .filter(Boolean)
    .sort(compareCalendarNotes);
}

function normalizeCalendarNote(note) {
  if (!note || typeof note !== "object") {
    return null;
  }

  const date = typeof note.date === "string" ? note.date.trim() : "";
  const title = typeof note.title === "string" ? note.title.trim() : "";
  const startTime = typeof note.startTime === "string" ? note.startTime.trim() : "";
  const endTime = typeof note.endTime === "string" ? note.endTime.trim() : "";
  if (!date || !title || !startTime || !endTime) {
    return null;
  }

  return {
    id: typeof note.id === "string" ? note.id : createId(),
    date,
    title,
    details: typeof note.details === "string" ? note.details.trim() : "",
    category: typeof note.category === "string" && note.category.trim() ? note.category.trim() : "general",
    color: typeof note.color === "string" && note.color.trim() ? note.color.trim() : DEFAULT_CALENDAR_COLOR,
    startTime,
    endTime,
    createdAt: typeof note.createdAt === "string" ? note.createdAt : "",
    updatedAt: typeof note.updatedAt === "string" ? note.updatedAt : ""
  };
}

function mockReply(prompt, history, useSearch) {
  const message = prompt.toLowerCase();
  const recentHistory = history.slice(-4);

  if (/hello|hi|hey|good morning|good evening/.test(message)) {
    return `${config.assistantName} is here. Move your mouse around and I will follow along.`;
  }

  if (/who are you|what are you/.test(message)) {
    return "I am Snowy.ai, rebuilt as a static Live Server friendly interface with the same on-screen behavior.";
  }

  if (/setting|settings|config/.test(message)) {
    return "Open Settings to configure endpoint, headers, voice, motion timing, and default search. Everything is saved locally in this browser.";
  }

  if (/search|web/.test(message)) {
    return useSearch
      ? "Web search is toggled on. In static mode I am simulating the flow, but the UI is ready for a real endpoint."
      : "Turn on the globe button if you want to simulate a search-aware reply.";
  }

  if (/emotion|robot|animation/.test(message)) {
    return "I follow your cursor, blink, and run gentle idle motions when you leave me alone for a while.";
  }

  if (/core|backend|api|endpoint/.test(message)) {
    return "Point window.SNOWY_AI_CONFIG.endpoint at your backend, or use the Settings panel, and this page will POST the latest message, history, and search toggle state.";
  }

  if (recentHistory.length > 0) {
    const lastUserTurn = recentHistory.filter((entry) => entry.role === "user").slice(-1)[0];
    if (lastUserTurn && lastUserTurn.content !== prompt) {
      return `You just asked: "${prompt}". I am keeping the interface identical, while the logic now runs without the previous provider-specific stack.`;
    }
  }

  return `I received: "${prompt}". The Snowy.ai screen is running as static HTML, CSS, and JavaScript, ready for Live Server.`;
}

function speak(audioBase64, mimeType = "audio/wav") {
  if (!config.enableVoice || !audioBase64) {
    return Promise.resolve();
  }

  cleanupSpeech();

  return new Promise((resolve) => {
    const audio = new Audio(`data:${mimeType};base64,${audioBase64}`);
    state.activeAudio = audio;
    state.isSpeaking = true;
    renderRobotState();
    renderVoiceState();

    audio.onended = () => {
      state.activeAudio = null;
      state.isSpeaking = false;
      renderRobotState();
      renderVoiceState();
      resumeVoiceModeIfNeeded();
      resolve();
    };

    audio.onerror = () => {
      state.activeAudio = null;
      state.isSpeaking = false;
      renderRobotState();
      renderVoiceState();
      resumeVoiceModeIfNeeded();
      resolve();
    };

    const playPromise = audio.play();
    if (playPromise && typeof playPromise.catch === "function") {
      playPromise.catch(() => {
        state.activeAudio = null;
        state.isSpeaking = false;
        renderRobotState();
        renderVoiceState();
        resumeVoiceModeIfNeeded();
        resolve();
      });
    }
  });
}

function cleanupSpeech() {
  if (!state.activeAudio) {
    state.isSpeaking = false;
    renderRobotState();
    renderVoiceState();
    return;
  }

  state.activeAudio.pause();
  state.activeAudio.src = "";
  state.activeAudio = null;
  state.isSpeaking = false;
  renderRobotState();
  renderVoiceState();
}

function updatePointerFromViewport(clientX, clientY) {
  const centerX = window.innerWidth / 2;
  const centerY = window.innerHeight / 2;
  const strength = config.eyeFollowStrength;
  const deltaX = clamp(((clientX - centerX) / (window.innerWidth / 2)) * strength, -strength, strength);
  const deltaY = clamp(((clientY - centerY) / (window.innerHeight / 2)) * strength, -strength, strength);
  state.pointerDeltaX = deltaX;
  state.pointerDeltaY = deltaY;
  updateEyePosition(deltaX, deltaY);
}

function pickRandomAction(actions, previousAction) {
  const candidates = actions.filter((action) => action !== previousAction);
  const pool = candidates.length ? candidates : actions;
  return pool[Math.floor(Math.random() * pool.length)];
}

function wait(duration) {
  return new Promise((resolve) => {
    window.setTimeout(resolve, duration);
  });
}

function waitForNextPaint() {
  return new Promise((resolve) => {
    window.requestAnimationFrame(() => {
      window.requestAnimationFrame(resolve);
    });
  });
}

function formatTimestamp(timestamp) {
  if (!timestamp) {
    return "";
  }

  try {
    return new Date(timestamp).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit"
    });
  } catch (error) {
    return "";
  }
}

function clamp(value, min, max) {
  return Math.min(Math.max(value, min), max);
}

function createId() {
  if (window.crypto && typeof window.crypto.randomUUID === "function") {
    return window.crypto.randomUUID();
  }

  return `msg-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function mergeConfig(...sources) {
  return sanitizeConfig(Object.assign({}, ...sources));
}

function sanitizeConfig(candidate) {
  const input = candidate && typeof candidate === "object" ? candidate : {};
  const blinkMinMs = toNumber(input.blinkMinMs, DEFAULT_CONFIG.blinkMinMs, 800, 12000);
  const blinkMaxMs = toNumber(input.blinkMaxMs, DEFAULT_CONFIG.blinkMaxMs, blinkMinMs + 150, 16000);

  return {
    assistantName: toText(input.assistantName, DEFAULT_CONFIG.assistantName),
    endpoint: normalizeEndpoint(typeof input.endpoint === "string" ? input.endpoint : DEFAULT_CONFIG.endpoint),
    method: normalizeMethod(input.method),
    headers: normalizeHeaders(input.headers),
    requestTimeoutMs: toNumber(input.requestTimeoutMs, DEFAULT_CONFIG.requestTimeoutMs, 1000, 60000),
    enableVoice: typeof input.enableVoice === "boolean" ? input.enableVoice : DEFAULT_CONFIG.enableVoice,
    voiceLang: toText(input.voiceLang, DEFAULT_CONFIG.voiceLang),
    voiceRate: toNumber(input.voiceRate, DEFAULT_CONFIG.voiceRate, 0.6, 1.6),
    voicePitch: toNumber(input.voicePitch, DEFAULT_CONFIG.voicePitch, 0.6, 1.8),
    voiceVolume: toNumber(input.voiceVolume, DEFAULT_CONFIG.voiceVolume, 0, 1),
    fallbackDelayMs: toNumber(input.fallbackDelayMs, DEFAULT_CONFIG.fallbackDelayMs, 0, 10000),
    defaultSearch: typeof input.defaultSearch === "boolean" ? input.defaultSearch : DEFAULT_CONFIG.defaultSearch,
    inputPlaceholder: toText(input.inputPlaceholder, DEFAULT_CONFIG.inputPlaceholder),
    enableIdleMotion:
      typeof input.enableIdleMotion === "boolean" ? input.enableIdleMotion : DEFAULT_CONFIG.enableIdleMotion,
    idleDelayMs: toNumber(input.idleDelayMs, DEFAULT_CONFIG.idleDelayMs, 2000, 60000),
    blinkMinMs,
    blinkMaxMs,
    eyeFollowStrength: toNumber(input.eyeFollowStrength, DEFAULT_CONFIG.eyeFollowStrength, 6, 22),
    idleLookRange: toNumber(input.idleLookRange, DEFAULT_CONFIG.idleLookRange, 8, 30)
  };
}

function toText(value, fallback) {
  if (typeof value !== "string") {
    return fallback;
  }

  const trimmed = value.trim();
  return trimmed || fallback;
}

function normalizeMethod(value) {
  const allowed = ["POST", "PUT", "PATCH"];
  const method = typeof value === "string" ? value.toUpperCase() : DEFAULT_CONFIG.method;
  return allowed.includes(method) ? method : DEFAULT_CONFIG.method;
}

function normalizeHeaders(value) {
  if (typeof value === "string") {
    try {
      return normalizeHeaders(JSON.parse(value));
    } catch (error) {
      return { ...DEFAULT_CONFIG.headers };
    }
  }

  if (!value || typeof value !== "object" || Array.isArray(value)) {
    return { ...DEFAULT_CONFIG.headers };
  }

  const normalized = {};

  Object.entries(value).forEach(([key, headerValue]) => {
    if (typeof headerValue === "undefined" || headerValue === null) {
      return;
    }

    normalized[String(key)] = String(headerValue);
  });

  if (!Object.keys(normalized).length) {
    return { ...DEFAULT_CONFIG.headers };
  }

  return normalized;
}

function parseHeadersInput(rawValue) {
  const text = String(rawValue || "").trim();
  if (!text) {
    return { ...DEFAULT_CONFIG.headers };
  }

  let parsed;

  try {
    parsed = JSON.parse(text);
  } catch (error) {
    throw new Error("Headers JSON is invalid. Please enter a valid JSON object.");
  }

  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new Error("Headers JSON must be an object, for example { \"Authorization\": \"Bearer ...\" }.");
  }

  return normalizeHeaders(parsed);
}

function toNumber(value, fallback, min, max) {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) {
    return fallback;
  }

  return clamp(parsed, min, max);
}

function loadStoredConfig() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return {};
    }

    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch (error) {
    return {};
  }
}

function persistSettings(nextConfig) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(nextConfig));
    window.SNOWY_AI_CONFIG = { ...nextConfig };
  } catch (error) {
    throw new Error("Settings could not be saved in this browser.");
  }
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll("\"", "&quot;")
    .replaceAll("'", "&#39;");
}
