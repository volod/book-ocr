"use strict";

const get = (id) => document.getElementById(id);
const actions = {
  "accept-raw": "Accepted raw",
  "accept-candidate": "Accepted candidate",
  "enter-text": "Replacement saved",
  "mark-illegible": "Marked illegible",
  "accept-mapping": "Accepted mapping",
  "reject-mapping": "Rejected mapping",
  "confirm-flag": "Confirmed error",
  "reject-flag": "Rejected flag",
  confirmed: "Confirmed error",
  accepted: "Accepted mapping",
  rejected: "Rejected mapping",
};
const form = get("decision");
const replacement = get("replacement");
const crop = get("crop");
let state;
let busy = false;

async function request(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function message(text, error = false) {
  const status = get("message");
  status.textContent = text;
  status.classList.toggle("error", error);
}

function controls() {
  const position = state?.position;
  const unavailable = busy || state?.rebuild_required;
  get("previous").disabled = unavailable || position == null || position === 0;
  get("next").disabled = unavailable || position == null || position === state.total - 1;
  get("pending").disabled = unavailable || state?.next_pending == null;
  const entry = state?.entry;
  get("actions").disabled = unavailable || !entry || entry.block_present === false || Boolean(entry.verdict);
}

function readings(entry) {
  const isMapping = Boolean(entry.mapping);
  const isFlag = Boolean(entry.recognition);
  get("raw-label").textContent = isMapping ? "Book concept" : isFlag ? "Observed" : "Raw reading";
  get("candidate-label").textContent = isMapping
    ? "Reference concept"
    : isFlag ? "Expected" : "Candidate reading";
  get("reading-actions").hidden = isMapping || isFlag;
  get("mapping-actions").hidden = !isMapping;
  get("recognition-actions").hidden = !isFlag;
  get("source-evidence").hidden = !isMapping && !isFlag;
  if (isMapping || isFlag) {
    get("priors").hidden = true;
    if (isMapping) {
      mappingReadings(entry);
      sourceLinks(entry, entry.mapping.evidence);
    } else {
      get("raw").textContent = entry.recognition.observed;
      get("candidate").textContent = entry.recognition.expected;
      sourceLinks(entry, entry.recognition.evidence);
    }
    return;
  }
  get("raw").textContent = entry.raw_text || "(empty)";
  get("candidate").textContent = entry.candidate === null
    ? "(unavailable)"
    : entry.candidate || "(empty)";
  form.querySelector('[value="accept-candidate"]').disabled = entry.candidate === null;
  const priors = entry.priors.map((prior) => {
    const row = document.createElement("li");
    row.textContent = `${prior.reason.replaceAll("_", " ")}: ${prior.replacement}`;
    return row;
  });
  get("prior-decisions").replaceChildren(...priors);
  get("priors").hidden = priors.length === 0;
  get("priors").open = priors.length > 0;
}

function mappingReadings(entry) {
  const {mapping, scheme} = entry;
  get("raw").textContent = [
    mapping.book_label,
    mapping.book_match !== mapping.book_label ? `Matched text: ${mapping.book_match}` : "",
    mapping.book_context ? `Context: ${mapping.book_context}` : "",
  ].filter(Boolean).join("\n");
  get("candidate").textContent = [
    mapping.reference_label,
    mapping.reference_match !== mapping.reference_label ? `Matched label: ${mapping.reference_match}` : "",
    mapping.reference_context ? `Broader label: ${mapping.reference_context}` : "",
    mapping.reference_id,
    `${scheme.publisher} / ${scheme.edition} / ${scheme.verification}`,
  ].filter(Boolean).join("\n");
}

function sourceLinks(entry, evidence) {
  const seen = new Set();
  const rows = [];
  evidence.forEach((span, index) => {
    const label = `${span.role} / PDF page ${span.pdf_page}`;
    if (seen.has(label)) return;
    seen.add(label);
    rows.push(sourceLink(label, `${entry.page_url}?evidence=${index}`));
  });
  if (entry.target_url) {
    rows.push(sourceLink(`Cited PDF page ${entry.recognition.target_page}`, entry.target_url));
  }
  get("source-spans").replaceChildren(...rows);
}

function sourceLink(label, href) {
  const row = document.createElement("li");
  const link = document.createElement("a");
  link.href = href;
  link.target = "_blank";
  link.rel = "noopener";
  link.textContent = label;
  row.append(link);
  return row;
}

function display(data, notice = "") {
  state = data;
  const entry = state.entry;
  get("workspace").hidden = !entry;
  const counts = `${state.total - state.pending} of ${state.total} decided`;
  get("progress").textContent = entry ? `Entry ${state.position + 1} of ${state.total} | ${counts}` : "";
  message(state.rebuild_required
    ? "Mapping saved. Rebuild the review queue to refresh recognition flags."
    : notice || (entry ? "" : "The queue has no entries."));
  if (!entry) return;
  get("entry-title").textContent = `PDF page ${entry.pdf_page}`;
  get("entry-detail").textContent = entry.mapping
    ? `${entry.mapping.kind} / ${entry.mapping.method} / score ${entry.mapping.score.toFixed(2)}`
    : entry.recognition
      ? [entry.recognition.reason.replaceAll("-", " "), entry.recognition.confusion]
          .filter(Boolean).join(" / ")
      : [entry.reason, ...entry.classes].join(" / ").replaceAll("-", " ");
  get("page-link").href = entry.page_url;
  const cropLink = get("crop-link");
  cropLink.hidden = !entry.crop_url;
  if (entry.crop_url) cropLink.href = entry.crop_url;
  crop.hidden = !entry.crop_url;
  get("no-crop").hidden = !crop.hidden;
  if (entry.crop_url) crop.src = entry.crop_url;
  else crop.removeAttribute("src");
  readings(entry);
  const status = get("entry-status");
  status.textContent = entry.verdict
    ? entry.recognition && entry.verdict === "rejected" ? "Rejected flag" : actions[entry.verdict]
    : entry.block_present === false ? "This entry has no ledger block. Resume recovery to address it." : "";
  status.hidden = !status.textContent;
  replacement.value = "";
}

async function update(url, options, notice) {
  if (busy) return;
  busy = true;
  controls();
  try {
    display(await request(url, options), notice);
  } catch (error) {
    message(error.message, true);
  } finally {
    busy = false;
    controls();
  }
}

function move(position) {
  return update(`/api/queue?position=${position}`);
}

get("previous").addEventListener("click", () => move(state.position - 1));
get("next").addEventListener("click", () => move(state.position + 1));
get("pending").addEventListener("click", () => move(state.next_pending));
crop.addEventListener("error", () => {
  crop.hidden = true;
  get("crop-link").hidden = true;
  get("no-crop").hidden = false;
});
replacement.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.isComposing) {
    event.preventDefault();
    form.requestSubmit(form.querySelector('[value="enter-text"]'));
  }
});
form.addEventListener("submit", (event) => {
  event.preventDefault();
  const action = event.submitter?.value;
  if (!action || get("actions").disabled) return;
  if (action === "enter-text" && !replacement.value.trim()) {
    message("Enter a single line of replacement text.", true);
    replacement.focus();
    return;
  }
  update("/api/decision", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      action,
      text: action === "enter-text" ? replacement.value : "",
      entry_id: state.entry.entry_id,
      revision: state.revision,
    }),
  }, `${actions[action]}.`);
});

update("/api/queue");
