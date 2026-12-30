/* Peržiūra: every call a colleague has to look at — review tickets and calls that were never
   identified — with what they need to phone back. A click opens the call in the archive. */
"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const KIND = { ticket: "tiketas", unidentified: "neatpažintas", call: "be tiketo" };
  const cell = v => `<td>${esc(v || "—")}</td>`;

  async function load() {
    const r = await fetch("/calls?needs_review=1&limit=200").catch(() => null);
    if (!r || !r.ok) {
      $("reviewRows").innerHTML = '<tr><td colspan="8" class="muted">nepavyko įkelti sąrašo</td></tr>';
      return;
    }
    const rows = (await r.json()).calls.map(c => {
      const v = c.review || {};
      const kind = (KIND[v.kind] || "—") + (c.ticket_id ? ` ${c.ticket_id}` : "");
      const words = (v.words || []).map(w => `„${w}“`).join(" / ");
      return `<tr data-sid="${esc(c.session_id)}" title="${esc(words)}">` +
        cell((c.timestamp || "").replace("T", " ").slice(0, 16)) + cell(kind) +
        `<td><span class="pill warn">${esc(v.why || "—")}</span></td>` +
        cell([c.caller_name, v.address].filter(Boolean).join(", ")) +
        cell(v.phone) + cell(v.place) + cell((v.missing || []).join("; ")) + cell(v.ask) + "</tr>";
    }).join("");
    $("reviewRows").innerHTML = rows || '<tr><td colspan="8" class="muted">nėra ko peržiūrėti</td></tr>';
    for (const tr of $("reviewRows").querySelectorAll("tr[data-sid]"))
      tr.onclick = () => { Layout.showTab("arch"); Archive.open(tr.dataset.sid); };
  }

  document.addEventListener("DOMContentLoaded", () => {
    $("reviewRefresh").onclick = load;
    document.addEventListener("tab", ev => { if (ev.detail === "review") load(); });
    if ($("pane-review").classList.contains("active")) load();
  });
})();
