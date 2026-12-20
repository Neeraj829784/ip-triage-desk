const form = document.querySelector("form[data-submit-message]");
const submitButton = form.querySelector('button[type="submit"]');
const priorOutput = document.querySelectorAll("[data-prior-output]");
const progress = document.querySelector("#lookup-progress");
const input = form.querySelector("#ip");
let submitting = false;

form.addEventListener("submit", (event) => {
  if (submitting || submitButton.disabled) {
    event.preventDefault();
    return;
  }

  submitting = true;
  for (const output of priorOutput) output.hidden = true;
  input.readOnly = true;
  submitButton.disabled = true;
  progress.textContent = form.dataset.submitMessage;
});

window.addEventListener("pageshow", (event) => {
  if (!event.persisted || !submitting) return;
  submitting = false;
  for (const output of priorOutput) output.hidden = false;
  input.readOnly = false;
  submitButton.disabled = false;
  progress.textContent = "";
});

const focusTarget = document.querySelector('[aria-invalid="true"], [data-result-focus]');
if (focusTarget) focusTarget.focus();

const guide = document.querySelector("#guide");
const guideButton = document.querySelector(".guide-button");
if (guide.showModal) {
  guideButton.hidden = false;
  guideButton.addEventListener("click", () => guide.showModal());
  guide.querySelector("button").addEventListener("click", () => guide.close());
}

const shortcut = form.querySelector("kbd");
if (shortcut) {
  shortcut.hidden = false;
  input.setAttribute("aria-keyshortcuts", "/");
  document.addEventListener("keydown", (event) => {
    if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey ||
        event.target === input || guide.open) return;
    event.preventDefault();
    input.focus();
  });
}

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    form.requestSubmit();
  }
});

for (const copyButton of document.querySelectorAll(".copy")) {
  if (!navigator.clipboard) break;
  const message = copyButton.parentElement.querySelector(".copy-status");
  const address = copyButton.parentElement.querySelector("code").textContent;
  let clearMessage;
  copyButton.hidden = false;
  copyButton.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(address);
      message.textContent = "Copied";
    } catch {
      message.textContent = "Copy unavailable";
    }
    clearTimeout(clearMessage);
    clearMessage = setTimeout(() => { message.textContent = ""; }, 2500);
  });
}
