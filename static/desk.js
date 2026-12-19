const forms = document.querySelectorAll("form[data-submit-message]");
const submitButtons = document.querySelectorAll('button[type="submit"]');
const priorOutput = document.querySelectorAll("[data-prior-output]");
const progress = document.querySelector("#lookup-progress");
let submitting = false;

for (const form of forms) {
  form.addEventListener("submit", (event) => {
    if (submitting) {
      event.preventDefault();
      return;
    }

    submitting = true;
    for (const output of priorOutput) output.hidden = true;
    for (const button of submitButtons) button.disabled = true;
    progress.textContent = form.dataset.submitMessage;
  });
}

window.addEventListener("pageshow", (event) => {
  if (!event.persisted) return;
  submitting = false;
  for (const output of priorOutput) output.hidden = false;
  for (const button of submitButtons) button.disabled = false;
  progress.textContent = "";
});

const focusTarget = document.querySelector('[aria-invalid="true"], [data-result-focus]');
if (focusTarget) focusTarget.focus();
