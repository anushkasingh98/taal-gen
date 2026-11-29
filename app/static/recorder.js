"use strict";

const buttons = document.querySelectorAll("[data-provider][data-endpoint]");
const draft = document.querySelector("#phrase");
const statusLine = document.querySelector("#status");
const retry = document.querySelector("#retry");
let recording = null;
let lastClip = null;
const calibration = draft.hasAttribute("data-calibration");

async function transcribeLastClip() {
  if (calibration) draft.form.querySelector("[type=submit]").disabled = true;
  buttons.forEach(button => { button.disabled = true; });
  retry.hidden = true;
  statusLine.textContent = `Transcribing in Hindi with ${lastClip.provider}…`;
  try {
    await insertTranscript(lastClip);
    statusLine.textContent = `${lastClip.provider} text added. Review your phrase.`;
    lastClip = null;
  } catch (error) {
    retry.hidden = false;
    statusLine.textContent = error.message || "Transcription failed. Retry the recording.";
  } finally {
    resetButtons();
  }
}

retry.addEventListener("click", transcribeLastClip);

// Wispr inserts text through the focused field. Wait for IME composition
// to finish so Hindi vowel signs and an in-progress composition stay intact.
function cleanDraft() {
  const text = draft.value;
  const runs = Array.from(text.matchAll(/\p{P}+/gu));
  for (const match of runs.reverse()) {
    const start = match.index;
    const end = start + match[0].length;
    const betweenWords = start > 0 && end < text.length &&
      !/\s/u.test(text[start - 1]) && !/\s/u.test(text[end]);
    draft.setRangeText(betweenWords ? " " : "", start, end, "preserve");
  }
}

draft.addEventListener("input", event => {
  if (!calibration && !event.isComposing) cleanDraft();
});
if (!calibration) draft.addEventListener("compositionend", cleanDraft);

async function insertTranscript({ blob, endpoint }) {
  const form = new FormData();
  form.append("audio", blob, "phrase");
  const sent = performance.now();
  const response = await fetch(endpoint, { method: "POST", body: form });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Could not transcribe the recording.");
  const separator = draft.value && !/\s$/u.test(draft.value) ? " " : "";
  if (calibration) {
    draft.value = result.text;
    document.querySelector("#delay").value = ((performance.now() - sent) / 1000).toFixed(2);
  } else {
    draft.value += separator + result.text;
  }
  draft.focus();
}

function resetButtons() {
  recording = null;
  buttons.forEach(button => {
    button.disabled = false;
    button.textContent = `Record with ${button.dataset.provider}`;
  });
  if (calibration) draft.form.querySelector("[type=submit]").disabled = false;
}

async function record(event) {
  const button = event.currentTarget;
  if (recording) {
    button.disabled = true;
    recording.stop();
    return;
  }

  buttons.forEach(choice => { choice.disabled = true; });
  if (calibration) draft.form.querySelector("[type=submit]").disabled = true;
  statusLine.textContent = "Waiting for microphone access…";
  retry.hidden = true;
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const recorder = new MediaRecorder(stream);
    const chunks = [];
    let failed = false;
    recorder.ondataavailable = event => {
      if (event.data.size) chunks.push(event.data);
    };
    recorder.onerror = () => { failed = true; };
    const started = performance.now();
    recorder.onstop = async () => {
      if (calibration) document.querySelector("#duration").value = ((performance.now() - started) / 1000).toFixed(2);
      clearTimeout(timer);
      stream.getTracks().forEach(track => track.stop());
      if (failed || !chunks.length) {
        statusLine.textContent = "Recording interrupted. Try again.";
        retry.hidden = !lastClip;
        resetButtons();
        return;
      }
      lastClip = {
        blob: new Blob(chunks, { type: recorder.mimeType }),
        endpoint: button.dataset.endpoint,
        provider: button.dataset.provider,
      };
      await transcribeLastClip();
    };
    recorder.start();
    if (calibration) {
      lastClip = null;
      draft.value = "";
      document.querySelector("#delay").value = "";
      document.querySelector("#duration").value = "";
    }
    recording = recorder;
    const timer = setTimeout(() => {
      if (recorder.state === "recording") recorder.stop();
    }, 89000);
    button.textContent = "Stop recording";
    button.disabled = false;
    statusLine.textContent = "Recording. Stop when you finish the phrase.";
  } catch (error) {
    retry.hidden = !lastClip;
    stream?.getTracks().forEach(track => track.stop());
    statusLine.textContent = error.name === "NotAllowedError"
      ? "Microphone access was denied. Allow access or use your Wispr shortcut."
      : "Could not start the microphone. Check your input device or use Wispr.";
    resetButtons();
  }
}

if (navigator.mediaDevices?.getUserMedia && window.MediaRecorder) {
  buttons.forEach(button => {
    button.hidden = false;
    button.addEventListener("click", record);
  });
} else {
  statusLine.textContent = "The backup recorder needs a supported browser on localhost or HTTPS.";
}
