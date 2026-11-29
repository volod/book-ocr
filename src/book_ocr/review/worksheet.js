"use strict";

const get = (id) => document.getElementById(id);
const actions = {
  "accept-raw": "Accepted raw",
  "accept-candidate": "Accepted candidate",
  "enter-text": "Replacement saved",
  "mark-illegible": "Marked illegible",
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
  get("previous").disabled = busy || position == null || position === 0;
  get("next").disabled = busy || position == null || position === state.total - 1;
  get("pending").disabled = busy || state?.next_pending == null;
  const entry = state?.entry;
  get("actions").disabled = busy || !entry?.block_present || Boolean(entry.verdict);
}

function readings(entry) {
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

function display(data, notice = "") {
  state = data;
  const entry = state.entry;
  get("workspace").hidden = !entry;
  const counts = `${state.total - state.pending} of ${state.total} decided`;
  get("progress").textContent = entry ? `Entry ${state.position + 1} of ${state.total} | ${counts}` : "";
  message(notice || (entry ? "" : "The queue has no entries."));
  if (!entry) return;
  get("entry-title").textContent = `PDF page ${entry.pdf_page}`;
  get("entry-detail").textContent = [entry.reason, ...entry.classes].join(" / ").replaceAll("-", " ");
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
    ? actions[entry.verdict]
    : entry.block_present ? "" : "This entry has no ledger block. Resume recovery to address it.";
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
