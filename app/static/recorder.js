"use strict";

const buttons = document.querySelectorAll("[data-provider][data-endpoint]");
const draft = document.querySelector("#phrase");
const statusLine = document.querySelector("#status");
const retry = document.querySelector("#retry");
let recording = null;
let lastClip = null;
const calibration = document.querySelector("[data-calibration]");
const pairedResults = Array.from(document.querySelectorAll("[data-result-endpoint]"));
const trialForm = calibration?.closest("form");
const saveTrial = trialForm?.querySelector("[type=submit]");
const duration = trialForm?.querySelector("#duration");

async function transcribeLastClip() {
  if (saveTrial) saveTrial.disabled = true;
  buttons.forEach(button => { button.disabled = true; });
  retry.hidden = true;
  statusLine.textContent = `Transcribing in Hindi with ${lastClip.provider}…`;
  try {
    if (pairedResults.length) {
      await transcribePair(lastClip.blob);
      return;
    }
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

draft?.addEventListener("input", event => {
  if (!calibration && !event.isComposing) cleanDraft();
});
if (!calibration) draft.addEventListener("compositionend", cleanDraft);

async function requestTranscript(blob, endpoint) {
  const form = new FormData();
  form.append("audio", blob, "phrase");
  const sent = performance.now();
  const response = await fetch(endpoint, { method: "POST", body: form });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Could not transcribe the recording.");
  return { text: result.text, delay: ((performance.now() - sent) / 1000).toFixed(2) };
}

async function transcribePair(blob) {
  await Promise.all(pairedResults.filter(panel => panel.dataset.finished !== "true").map(async panel => {
    const status = panel.querySelector("[data-result-status]");
    status.textContent = "Transcribing…";
    try {
      const { text, delay } = await requestTranscript(blob, panel.dataset.resultEndpoint);
      panel.querySelector("[name$=_raw]").value = text;
      panel.querySelector("[name$=_delay]").value = text ? delay : "";
      panel.dataset.finished = "true";
      status.textContent = text ? "Transcript received." : "No text returned.";
    } catch (error) {
      status.textContent = error.message;
    }
  }));
  const finished = pairedResults.every(panel => panel.dataset.finished === "true");
  statusLine.textContent = finished ? "Review both results, then save." : "Retry any failed transcription or save the results as shown.";
  retry.hidden = finished;
  if (finished) lastClip = null;
}

async function insertTranscript({ blob, endpoint }) {
  const { text, delay } = await requestTranscript(blob, endpoint);
  const separator = draft.value && !/\s$/u.test(draft.value) ? " " : "";
  if (calibration) {
    draft.value = text;
    document.querySelector("#delay").value = text ? delay : "";
  } else {
    draft.value += separator + text;
  }
  draft.focus();
}

function resetButtons() {
  recording = null;
  buttons.forEach(button => {
    button.disabled = false;
    button.textContent = button.hasAttribute("data-paired") ? "Record once" : `Record with ${button.dataset.provider}`;
  });
  if (saveTrial) saveTrial.disabled = pairedResults.length > 0 && !duration.value;
}

async function record(event) {
  const button = event.currentTarget;
  if (recording) {
    button.disabled = true;
    recording.stop();
    return;
  }

  buttons.forEach(choice => { choice.disabled = true; });
  if (saveTrial) saveTrial.disabled = true;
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
      if (duration && !failed && chunks.length) duration.value = ((performance.now() - started) / 1000).toFixed(2);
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
      duration.value = "";
      for (const panel of pairedResults) {
        delete panel.dataset.finished;
        panel.querySelector("[data-result-status]").textContent = "";
        panel.querySelectorAll("textarea, input").forEach(field => { field.value = ""; });
      }
      if (draft) {
        draft.value = "";
        document.querySelector("#delay").value = "";
      }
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
