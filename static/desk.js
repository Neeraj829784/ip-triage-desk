const form = document.querySelector("form[data-submit-message]");
const submitButton = form.querySelector('button[type="submit"]');
const priorOutput = document.querySelectorAll("[data-prior-output]");
const progress = document.querySelector("#lookup-progress");
let submitting = false;

form.addEventListener("submit", (event) => {
  if (submitting || submitButton.disabled) {
    event.preventDefault();
    return;
  }

  submitting = true;
  for (const output of priorOutput) output.hidden = true;
  submitButton.disabled = true;
  progress.textContent = form.dataset.submitMessage;
});

window.addEventListener("pageshow", (event) => {
  if (!event.persisted || !submitting) return;
  submitting = false;
  for (const output of priorOutput) output.hidden = false;
  submitButton.disabled = false;
  progress.textContent = "";
});

const focusTarget = document.querySelector('[aria-invalid="true"], [data-result-focus]');
if (focusTarget) focusTarget.focus();
