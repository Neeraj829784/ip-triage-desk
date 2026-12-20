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

const batch = document.querySelector("#batch-state");
if (batch && batch.dataset.finished === "no") {
  const status = batch.querySelector('[role="status"]');
  let failures = 0;
  let lastProgress = status.textContent;
  async function updateBatch() {
    try {
      const response = await fetch(batch.dataset.progressUrl, { cache: "no-store" });
      if (response.status === 204) {
        failures = 0;
        delete batch.dataset.paused;
        if (status.textContent !== lastProgress) status.textContent = lastProgress;
        setTimeout(updateBatch, 1000);
        return;
      }
      if (response.status === 410) {
        batch.dataset.paused = "";
        status.textContent = "Batch interrupted or expired. Submit again to restart. Earlier results are shown below.";
        batch.querySelector("a").hidden = true;
        for (const item of document.querySelectorAll('[data-outcome="PENDING"], [data-outcome="WAITING"]')) {
          item.textContent = item.textContent.replace(/· .+/, "· Interrupted");
        }
        for (const panel of document.querySelectorAll("[data-pending]")) {
          panel.querySelector(".lookup-status strong").textContent = "Interrupted";
          panel.querySelector(".provider-detail").textContent = "No final response received.";
        }
        return;
      }
      if (!response.ok) throw new Error("Progress unavailable");
      const page = new DOMParser().parseFromString(await response.text(), "text/html");
      const next = page.querySelector("#batch-state");
      // Only update unfinished panels. Keep the form, keyboard focus and copy controls intact.
      for (const panel of document.querySelectorAll("[data-pending]")) {
        const replacement = page.getElementById(panel.id);
        if (replacement && !replacement.isEqualNode(panel)) panel.replaceWith(replacement);
      }
      const coverage = document.querySelector("#batch-coverage");
      const nextCoverage = page.querySelector("#batch-coverage");
      if (!coverage.isEqualNode(nextCoverage)) coverage.replaceWith(nextCoverage);
      batch.querySelector("progress").value = next.querySelector("progress").value;
      batch.dataset.progressUrl = next.dataset.progressUrl;
      lastProgress = next.querySelector('[role="status"]').textContent;
      if (status.textContent !== lastProgress) status.textContent = lastProgress;
      batch.dataset.finished = next.dataset.finished;
      delete batch.dataset.paused;
      failures = 0;
      if (batch.dataset.finished === "yes") return;
    } catch {
      batch.dataset.paused = "";
      failures++;
      if (failures >= 5) {
        status.textContent = "Updates paused. Refresh progress to reconnect.";
        return;
      }
      status.textContent = "Connection interrupted. Reconnecting…";
    }
    setTimeout(updateBatch, 1000 * 2 ** failures);
  }
  setTimeout(updateBatch, 800);
}
