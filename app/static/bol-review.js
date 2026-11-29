"use strict";

const reviewPanel = document.querySelector("#receipt");

function correctOccurrence(item, replacement, confirmation) {
  const transcript = reviewPanel.querySelector(".transcript");
  const field = document.querySelector("#phrase");
  const status = document.querySelector("#status");
  const snapshot = transcript.textContent;
  const index = Number(item.dataset.index);
  const token = Array.from(snapshot.matchAll(/\S+/gu))[index];
  const label = item.querySelector("strong");
  // An appended recording can stay in the draft. Earlier edits may have
  // shifted repeated syllables, so avoid applying an outdated position.
  const suffix = field.value.slice(snapshot.length);
  if (!field.value.startsWith(snapshot) || (suffix && !/^\s/u.test(suffix)) ||
      !token || token[0].normalize("NFC") !== label.textContent.normalize("NFC")) {
    status.textContent = "Your draft has changed. Submit it to refresh the suggestions.";
    return;
  }

  const start = token.index;
  const end = start + token[0].length;
  field.setRangeText(replacement, start, end, "preserve");
  transcript.textContent = snapshot.slice(0, start) + replacement + snapshot.slice(end);
  const notatedWord = reviewPanel.querySelector(`[data-notated-word="${index}"]`);
  if (notatedWord) notatedWord.textContent = replacement;
  item.classList.remove("uncertain");
  label.textContent = replacement;
  item.querySelector("span").textContent = "Confirmed · " + confirmation;
  item.querySelector(".bol-options").remove();
  item.tabIndex = -1;
  item.focus();
  status.textContent = "Bol " + (index + 1) + " corrected to " + replacement + ".";
}

// HTMX replaces the list on each phrase submission.
reviewPanel.addEventListener("click", event => {
  const choice = event.target.closest("button[data-canonical]");
  if (!choice) return;
  const item = choice.closest(".bol");
  const hindi = /\p{Script=Devanagari}/u.test(item.querySelector("strong").textContent);
  correctOccurrence(item, hindi ? choice.dataset.hindi : choice.dataset.canonical, choice.dataset.canonical);
});

reviewPanel.addEventListener("submit", event => {
  if (!event.target.matches(".alternative-word")) return;
  event.preventDefault();
  const input = event.target.querySelector("input");
  const word = input.value.trim();
  if (!/^[\p{Script=Latin}][\p{Script=Latin}\p{M}]*$/u.test(word)) {
    input.setCustomValidity("Enter one word in Latin letters.");
    input.reportValidity();
    input.setCustomValidity("");
    return;
  }
  correctOccurrence(event.target.closest(".bol"), word, word);
});
