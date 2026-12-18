"use strict";
const $ = id => document.getElementById(id);
const elt = (tag, cls, content) => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (content !== undefined) node.textContent = content;
  return node;
};
const cases = [
  ["alder_operations", "Kite Bearings", "30 days", "good", "Current visible revision"],
  ["alder_finance", "Kite Bearings", "Conflicting: 30 / 45 days", "warn", "Both Finance and Operations evidence"],
  ["birch_operations", "Kite Bearings", "90 days", "good", "Same supplier, separate company"],
  ["alder_operations", "Finch Metals", "Insufficient evidence", "", "Withdrawn document; stale update ignored"],
  ["alder_operations", "Wren Plastics", "Insufficient evidence", "", "Finance-only document not visible"],
  ["alder_finance", "Wren Plastics", "75 days", "good", "Authorized Finance evidence"],
  ["alder_finance", "Cedar Components", "Insufficient evidence", "", "No confirmed payment terms"],
  ["birch_finance", "Wren Plastics", "Insufficient evidence", "", "Other company's document not visible"]
];
const identityLabel = value => value.split("_").map(v => v[0].toUpperCase() + v.slice(1)).join(" · ");
function card(title, subtitle, expected, tone, callback) {
  const b = elt("button", "example");
  b.type = "button";
  const top = elt("span", "example-top");
  top.append(elt("span", "example-title", title), elt("span", "case-arrow", "›"));
  b.append(top, elt("span", "example-meta", subtitle), elt("span", "pill " + tone, expected));
  b.addEventListener("click", callback);
  return b;
}
function clearResult(which) {
  const prefix = which === "answer" ? "answer" : "event";
  $(prefix + "-http").hidden = true;
  $(prefix + "-raw").hidden = true;
  $(prefix + "-raw").open = false;
  $(prefix + "-json").textContent = "";
  const result = $(prefix + "-result");
  result.className = "empty-state";
  result.replaceChildren(elt("span", "empty-icon", "≡"),
    elt("strong", "", which === "answer" ? "No lookup yet" : "No event sent"),
    elt("p", "", which === "answer" ? "Submit a question to see the payment terms and supporting citations here." : "Choose a demo step, then send its event to see the result."));
}
function activateTab(name) {
  for (const tab of ["lookup", "feed"]) {
    const active = tab === name;
    $(tab + "-tab").classList.toggle("active", active);
    $(tab + "-tab").setAttribute("aria-pressed", String(active));
    $(tab + "-panel").hidden = !active;
  }
}
$("lookup-tab").addEventListener("click", () => activateTab("lookup"));
$("feed-tab").addEventListener("click", () => activateTab("feed"));
function setReader(reader) {
  if ($("reader").value !== reader) {
    $("reader-token").value = "";
    clearResult("answer");
  }
  $("reader").value = reader;
  $("reader-label").textContent = "TOKEN_" + reader.toUpperCase();
}
$("reader").addEventListener("change", () => {
  $("reader-token").value = "";
  $("reader-label").textContent = "TOKEN_" + $("reader").value.toUpperCase();
  clearResult("answer");
  document.querySelectorAll("#examples-list .example").forEach(b => b.classList.remove("selected"));
});
$("reader-token").addEventListener("input", () => clearResult("answer"));
$("clear-reader").addEventListener("click", () => {
  $("reader-token").value = "";
  clearResult("answer");
  $("reader-token").focus();
});
function selectCase(item, button) {
  setReader(item[0]); $("supplier").value = item[1];
  clearResult("answer");
  document.querySelectorAll("#examples-list .example").forEach(b => b.classList.toggle("selected", b === button));
  $("reader-token").focus();
}
cases.forEach((item, i) => {
  const button = card(item[1], identityLabel(item[0]) + " · " + item[4], item[2], item[3], () => selectCase(item, button));
  if (i === 0) button.classList.add("selected");
  $("examples-list").append(button);
});
async function request(path, token, body) {
  const signal = AbortSignal.timeout(90000);
  const response = await fetch(path, {
    method: "POST", headers: {"Content-Type": "application/json", "Authorization": "Bearer " + token},
    body: JSON.stringify(body), cache: "no-store", credentials: "omit", redirect: "error", signal
  });
  let payload;
  try { payload = await response.json(); } catch { payload = {detail: "unexpected_response"}; }
  return {code: response.status, ok: response.ok, data: payload};
}
function getToken(id) {
  const token = $(id).value.trim();
  return token && !/\s/.test(token) && !token.includes(",") && !token.toLowerCase().startsWith("bearer,") ? token : null;
}
function busy(kind, isBusy) {
  const isLookup = kind === "lookup";
  const form = $(kind + "-form");
  form.querySelectorAll("input,select,textarea,button").forEach(e => {
    e.disabled = isBusy;
  });
  document.querySelectorAll(isLookup ? "#examples-list button" : "#feed-examples button, #lookup-demo").forEach(b => b.disabled = isBusy);
  $(kind + "-submit").textContent = isBusy ? (isLookup ? "Looking up…" : "Sending…") : (isLookup ? "Find payment terms →" : "Send event →");
  form.setAttribute("aria-busy", String(isBusy));
}
function banner(prefix, tone, label, heading, explanation) {
  const result = $(prefix + "-result");
  result.className = "result-card";
  const content = elt("div", "result-banner " + tone);
  content.append(elt("span", "result-label", label), elt("h3", "", heading), elt("p", "", explanation));
  result.replaceChildren(content);
  return result;
}
function rawResponse(prefix, response) {
  const http = $(prefix + "-http");
  http.textContent = "HTTP " + response.code;
  http.classList.toggle("error", !response.ok);
  http.hidden = false;
  $(prefix + "-json").textContent = JSON.stringify(response.data, null, 2);
  $(prefix + "-raw").hidden = false;
  $(prefix + "-raw").open = false;
}
function errorMessage(code, data) {
  if (code === 401) return "The token was not accepted. Copy only the complete token, with no Bearer prefix, from the correct private credential.";
  if (code === 403) return "This token is valid but cannot use this endpoint. Check that you selected a reader or feed token as appropriate.";
  if (code === 409) return data.detail === "event_id_conflict" ? "This event ID was used with a different payload. The request was rejected." : "The same document revision already has different business fields. The request was rejected.";
  if (code === 422) return "The payload is invalid or the question is unsupported. Check JSON fields and values.";
  if (code === 503) return "The database is unavailable or not ready. Retry after checking service readiness.";
  return "The API returned an unexpected response. Check readiness and the raw response.";
}
function showAnswer(response, supplier) {
  rawResponse("answer", response);
  if (!response.ok) {
    banner("answer", "bad", "Request rejected", "HTTP " + response.code, errorMessage(response.code, response.data));
    return;
  }
  const data = response.data;
  let result;
  if (data.status === "answered" && Number.isInteger(data.net_days)) {
    result = banner("answer", "", "Answered", "Net " + data.net_days + " days", "Current payment terms for " + supplier + ".");
  } else if (data.status === "conflicting_evidence") {
    result = banner("answer", "warn", "Conflicting evidence", "No single answer", "Visible current documents disagree on payment terms for " + supplier + ".");
  } else if (data.status === "insufficient_evidence") {
    result = banner("answer", "neutral", "Insufficient evidence", "No supported answer", "No usable evidence visible to this credential for " + supplier + ".");
  } else {
    banner("answer", "bad", "Unexpected response", "Check the API", "The response did not match the expected answer format.");
    return;
  }
  if (Array.isArray(data.citations) && data.citations.length) {
    result.append(elt("h3", "citation-heading", "Source evidence · " + data.citations.length));
    const list = elt("div", "citation-list");
    data.citations.forEach(citation => {
      const article = elt("article", "citation");
      article.append(elt("p", "citation-meta", "Document " + citation.document_id + "  ·  Revision " + citation.revision), elt("blockquote", "", citation.line));
      list.append(article);
    });
    result.append(list);
  }
}
$("lookup-form").addEventListener("submit", async event => {
  event.preventDefault();
  clearResult("answer");
  const token = getToken("reader-token");
  const supplier = $("supplier").value.trim();
  if (!token || !supplier) {
    banner("answer", "bad", "Input required", "Check your inputs", "Enter a supplier and paste only the complete reader token (no Bearer prefix).");
    return;
  }
  busy("lookup", true);
  banner("answer", "neutral", "Looking up", "Contacting the service…", "An idle hosted service may take a moment to start.");
  try { showAnswer(await request("/answers", token, {supplier, question: "What are the payment terms?"}), supplier); }
  catch { banner("answer", "bad", "Connection error", "Request did not complete", "Check service readiness and retry. No answer was confirmed."); }
  finally { busy("lookup", false); }
});
let demo;
const demoSteps = [
  ["1. Apply revision 3", "Create the current document", "applied", "good", "v3"],
  ["2. Retry the same event", "Same event ID and payload", "retry", "good", "retry"],
  ["3. Duplicate revision", "New event ID, identical business fields", "duplicate_revision", "good", "duplicate"],
  ["4. Older revision 2", "Arrives after revision 3", "stale", "", "stale"],
  ["5. Conflicting revision", "Different payment terms for revision 3", "409 revision_conflict", "warn", "conflict"],
  ["6. Withdraw revision 4", "Mark the document as withdrawn", "applied", "good", "withdraw"],
  ["7. Delayed revision 1", "Cannot resurrect the withdrawn document", "stale", "", "late"]
];
function uniqueId() {
  return Array.from(crypto.getRandomValues(new Uint8Array(12)), x => x.toString(16).padStart(2, "0")).join("");
}
function eventFor(step) {
  const upsert = (suffix, revision, days) => ({
    event_id: demo.id + "-" + suffix,
    document_id: demo.id, revision, operation: "upsert",
    supplier: demo.supplier, visibility: "operations",
    excerpt: "Playground demo.\nPayment terms: net " + days + " days."
  });
  switch (step) {
    case "v3": case "retry": return upsert("v3", 3, 30);
    case "duplicate": return upsert("duplicate", 3, 30);
    case "stale": return upsert("stale", 2, 60);
    case "conflict": return upsert("conflict", 3, 45);
    case "withdraw": return {event_id: demo.id + "-withdraw", document_id: demo.id, revision: 4, operation: "withdraw"};
    case "late": return upsert("late", 1, 90);
  }
}
function loadStep(index) {
  const step = demoSteps[index];
  $("event-body").value = JSON.stringify(eventFor(step[4]), null, 2);
  $("event-hint").textContent = "Expected if run in sequence: " + step[2] + ". Confirm the actual response after sending.";
  document.querySelectorAll("#feed-examples .example").forEach((b, i) => b.classList.toggle("selected", i === index));
}
function newDemo() {
  const id = uniqueId();
  demo = {id: "playground-" + id, supplier: "Playground supplier " + id};
  $("demo-id").textContent = "Demo document: " + demo.id;
  loadStep(0);
}
demoSteps.forEach((item, i) => $("feed-examples").append(card(item[0], item[1], item[2], item[3], () => loadStep(i))));
newDemo();
$("new-demo").addEventListener("click", newDemo);
$("event-body").addEventListener("input", () => {
  $("event-hint").textContent = "Custom payload. Expected status depends on server state.";
  document.querySelectorAll("#feed-examples .example").forEach(b => b.classList.remove("selected"));
});
$("feed-company").addEventListener("change", () => {
  $("feed-token").value = "";
  $("feed-label").textContent = "TOKEN_" + $("feed-company").value.toUpperCase();
  clearResult("event");
  $("history-list").replaceChildren();
  $("event-history").hidden = true;
  newDemo();
});
$("feed-token").addEventListener("input", () => {
  clearResult("event");
  $("history-list").replaceChildren();
  $("event-history").hidden = true;
});
$("clear-feed").addEventListener("click", () => {
  $("feed-token").value = "";
  clearResult("event");
  $("history-list").replaceChildren();
  $("event-history").hidden = true;
  $("feed-token").focus();
});
$("lookup-demo").addEventListener("click", () => {
  setReader($("feed-company").value.replace("_feed", "_operations"));
  $("supplier").value = demo.supplier;
  clearResult("answer");
  document.querySelectorAll("#examples-list .example").forEach(b => b.classList.remove("selected"));
  activateTab("lookup");
  $("reader-token").focus();
});
const ingestionDescriptions = {
  applied: "The event was recorded and the current document state advanced.",
  retry: "The event was already recorded with exactly the same payload. No changes were reapplied.",
  duplicate_revision: "The document revision already has the same business fields. No current state change.",
  stale: "The event was recorded but did not replace the higher current revision."
};
$("feed-form").addEventListener("submit", async event => {
  event.preventDefault();
  clearResult("event");
  const token = getToken("feed-token");
  let body;
  try { body = JSON.parse($("event-body").value); }
  catch { banner("event", "bad", "Invalid JSON", "Check the event", "Use a valid JSON object. No event was sent."); return; }
  if (!token || body === null || typeof body !== "object" || Array.isArray(body)) {
    banner("event", "bad", "Input required", "Check your inputs", "Enter a feed token and a JSON object. No event was sent.");
    return;
  }
  busy("feed", true);
  banner("event", "neutral", "Sending", "Contacting the service…", "Waiting for the event acknowledgement.");
  try {
    const response = await request("/events", token, body);
    rawResponse("event", response);
    const status = response.ok ? response.data.status : response.data.detail;
    const known = Object.hasOwn(ingestionDescriptions, status);
    if (response.ok && known) banner("event", status === "stale" ? "neutral" : "", "Event accepted", status, ingestionDescriptions[status]);
    else if (!response.ok) banner("event", response.code === 409 ? "warn" : "bad", "Event rejected", String(status || "HTTP " + response.code), errorMessage(response.code, response.data));
    else banner("event", "bad", "Unexpected response", "Check the API", "No recognized ingestion status was returned.");
    const item = elt("li");
    item.append(elt("span", "", String(body.operation || "event") + " · rev " + String(body.revision || "?")), elt("span", "pill " + (response.ok && known ? "good" : "warn"), response.code + " " + String(status || "unknown")));
    $("history-list").prepend(item);
    while ($("history-list").children.length > 10) $("history-list").lastChild.remove();
    $("event-history").hidden = false;
  } catch {
    banner("event", "bad", "Connection error", "Outcome unknown", "The acknowledgement was not received. Retry the exact same event ID and payload.");
  } finally { busy("feed", false); }
});
async function checkReady() {
  const status = $("db-status");
  status.className = "connection";
  status.replaceChildren(elt("span", "status-dot"), document.createTextNode("Checking database…"));
  $("refresh-status").disabled = true;
  try {
    const response = await fetch("/ready", {cache: "no-store", credentials: "omit", signal: AbortSignal.timeout(90000)});
    const data = await response.json();
    if (!response.ok || data.status !== "ready") throw new Error();
    status.classList.add("ready");
    status.replaceChildren(elt("span", "status-dot"), document.createTextNode("Database ready"));
  } catch {
    status.classList.add("failed");
    status.replaceChildren(elt("span", "status-dot"), document.createTextNode("Readiness unavailable"));
  } finally { $("refresh-status").disabled = false; }
}
checkReady();
