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

const resultControls = document.querySelector("#result-controls");
const table = document.querySelector("#address-table");

function updateTable() {
  const search = document.querySelector("#result-search").value.trim().replaceAll("[.]", ".");
  const sort = document.querySelector("#result-sort").value;
  const filters = resultControls.querySelectorAll("[data-filter]");
  const rows = [...table.tBodies];
  const visible = rows.filter((row) => {
    row.hidden = !row.dataset.address.includes(search) || [...filters].some((filter) =>
      filter.value && row.querySelector(`[data-source="${filter.dataset.filter}"]`).dataset.status !== filter.value);
    return !row.hidden;
  });
  const value = (row) => sort ? row.querySelector(`[data-${sort}]`)?.dataset[sort] : undefined;
  rows.sort((left, right) => {
    const a = value(left);
    const b = value(right);
    if (a !== undefined && b !== undefined && a !== b) return BigInt(a) > BigInt(b) ? -1 : 1;
    if ((a === undefined) !== (b === undefined)) return a === undefined ? 1 : -1;
    return Number(left.dataset.order) - Number(right.dataset.order);
  });
  const focused = document.activeElement;
  rows.forEach((row, index) => {
    if (row !== table.tBodies[index]) table.insertBefore(row, table.tBodies[index]);
  });
  if (focused !== document.activeElement && table.contains(focused) && !focused.closest("[hidden]")) {
    focused.focus({ preventScroll: true });
  }
  const count = document.querySelector("#address-count");
  const message = `${visible.length} of ${rows.length} addresses shown`;
  if (count.textContent !== message) count.textContent = message;
}

if (resultControls) {
  resultControls.hidden = false;
  resultControls.addEventListener("input", updateTable);
}

const batch = document.querySelector("#batch-state");
if (batch && batch.dataset.finished === "no") {
  const status = batch.querySelector('[role="status"]');
  const download = document.querySelector("#download-csv");
  const gapCount = document.querySelector("#gap-count");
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
        batch.querySelector(".refresh-batch").hidden = true;
        download.hidden = true;
        for (const item of document.querySelectorAll('[data-outcome="PENDING"], [data-outcome="WAITING"]')) {
          item.textContent = item.textContent.replace(/· .+/, "· Interrupted");
        }
        for (const cell of table.querySelectorAll('[data-status="PENDING"], [data-status="WAITING"]')) {
          cell.dataset.status = "INTERRUPTED";
          cell.querySelector("span").textContent = "Interrupted";
        }
        updateTable();
        for (const panel of document.querySelectorAll("[data-pending]")) {
          panel.querySelector(".lookup-status strong").textContent = "Interrupted";
          panel.querySelector(".provider-detail").textContent = "No final response received.";
        }
        for (const finding of table.querySelectorAll("[data-drop-pending]")) {
          finding.querySelector(".drop-status").textContent = "Interrupted";
          const detail = finding.querySelector(".drop-detail");
          if (detail) detail.textContent = "The feed check did not finish.";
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
      for (const cell of table.querySelectorAll('[data-status="PENDING"], [data-status="WAITING"]')) {
        const replacement = page.getElementById(cell.id);
        if (!cell.isEqualNode(replacement)) cell.replaceWith(replacement);
      }
      for (const assessment of table.querySelectorAll(".evidence-quality, .row-quality")) {
        const replacement = page.getElementById(assessment.id);
        if (!assessment.isEqualNode(replacement)) assessment.replaceWith(replacement);
      }
      for (const finding of table.querySelectorAll("[data-drop-pending]")) {
        const replacement = page.getElementById(finding.id);
        if (!finding.isEqualNode(replacement)) finding.replaceWith(replacement);
      }
      updateTable();
      const coverage = document.querySelector("#coverage-breakdown");
      const nextCoverage = page.querySelector("#coverage-breakdown");
      if (!coverage.isEqualNode(nextCoverage)) coverage.replaceWith(nextCoverage);
      batch.querySelector("progress").value = next.querySelector("progress").value;
      batch.dataset.progressUrl = next.dataset.progressUrl;
      download.href = page.querySelector("#download-csv").href;
      gapCount.textContent = page.querySelector("#gap-count").textContent;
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
