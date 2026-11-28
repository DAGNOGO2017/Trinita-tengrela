(() => {
  const searchInput = document.getElementById("product-search");
  const searchBox = document.getElementById("search-results");
  const searchBody = document.getElementById("search-tbody");
  const ticketBody = document.getElementById("ticket-body");
  const ticketEmpty = document.getElementById("ticket-empty");
  const amountEl = document.getElementById("ticket-amount");
  const payStatus = document.getElementById("pay-status");
  if (!searchInput || !ticketBody) return;

  /** @type {Map<number, {id:number,label:string,unit_price_fcfa:number,quantity:number,fefo_label:string,line_total_fcfa:number}>} */
  const ticket = new Map();
  let timer = null;
  let seq = 0;
  /** @type {Map<number, any>} */
  const lastSearch = new Map();

  const payInputs = {
    especes: document.getElementById("pay-cash"),
    orange_money: document.getElementById("pay-om"),
    mtn_momo: document.getElementById("pay-mtn"),
    moov_money: document.getElementById("pay-moov"),
    wave: document.getElementById("pay-wave"),
  };

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function linesPayload() {
    return Array.from(ticket.values()).map((l) => ({
      product_id: l.id,
      quantity: l.quantity,
    }));
  }

  function total() {
    let t = 0;
    ticket.forEach((l) => {
      t += l.line_total_fcfa;
    });
    return t;
  }

  function paySum() {
    let s = 0;
    Object.values(payInputs).forEach((el) => {
      s += parseInt(el.value || "0", 10) || 0;
    });
    return s;
  }

  function updatePayStatus() {
    const t = total();
    const p = paySum();
    amountEl.innerHTML = t + " <small>FCFA</small>";
    if (t === 0) {
      payStatus.textContent = "";
      return;
    }
    if (p === t) payStatus.textContent = "Paiement couvert.";
    else if (p < t)
      payStatus.textContent = "Reste à couvrir : " + (t - p) + " FCFA.";
    else
      payStatus.textContent =
        "Trop payé : " + (p - t) + " FCFA (doit être exact).";
  }

  function renderTicket() {
    if (ticket.size === 0) {
      ticketBody.innerHTML =
        '<tr id="ticket-empty"><td colspan="5">Aucune ligne. Recherchez un produit.</td></tr>';
      updatePayStatus();
      return;
    }
    ticketBody.innerHTML = Array.from(ticket.values())
      .map((l) => {
        return (
          '<tr data-id="' +
          l.id +
          '"><td>' +
          escapeHtml(l.label) +
          (l.fefo_label
            ? '<div class="lot-preview">' + escapeHtml(l.fefo_label) + "</div>"
            : '<div class="lot-preview hint">Calcul FEFO…</div>') +
          '</td><td class="num"><input type="number" min="1" step="1" value="' +
          l.quantity +
          '" data-qty="' +
          l.id +
          '" style="width:4.5rem;min-height:2.5rem;text-align:right;font:inherit;border:1px solid var(--color-border);border-radius:6px;padding:0.25rem"></td><td class="num">' +
          l.unit_price_fcfa +
          " FCFA" +
          '</td><td class="num">' +
          l.line_total_fcfa +
          " FCFA" +
          '</td><td class="actions"><button type="button" class="btn btn-ghost btn-sm" data-remove="' +
          l.id +
          '">Retirer</button></td></tr>'
        );
      })
      .join("");
    updatePayStatus();
  }

  async function refreshFefo() {
    if (ticket.size === 0) {
      renderTicket();
      return;
    }
    const resp = await fetch("/api/vente/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ lines: linesPayload() }),
    });
    const data = await resp.json();
    if (!data.ok) {
      payStatus.textContent = data.error || "Erreur FEFO";
      return;
    }
    data.lines.forEach((line) => {
      const cur = ticket.get(line.product_id);
      if (!cur) return;
      cur.label = line.label;
      cur.unit_price_fcfa = line.unit_price_fcfa;
      cur.quantity = line.quantity;
      cur.line_total_fcfa = line.line_total_fcfa;
      cur.fefo_label = line.fefo_label;
      ticket.set(line.product_id, cur);
    });
    renderTicket();
  }

  function addProduct(p) {
    const existing = ticket.get(p.id);
    if (existing) {
      existing.quantity += 1;
      ticket.set(p.id, existing);
    } else {
      ticket.set(p.id, {
        id: p.id,
        label: p.label,
        unit_price_fcfa: p.sale_price_fcfa,
        quantity: 1,
        line_total_fcfa: p.sale_price_fcfa,
        fefo_label: "",
      });
    }
    searchInput.value = "";
    searchBox.hidden = true;
    refreshFefo();
  }

  async function runSearch() {
    const q = searchInput.value.trim();
    const my = ++seq;
    if (!q) {
      searchBox.hidden = true;
      searchBody.innerHTML = "";
      return;
    }
    const resp = await fetch(
      "/api/produits/recherche?q=" +
        encodeURIComponent(q) +
        "&actifs=1&limit=30",
      { headers: { Accept: "application/json" } }
    );
    if (!resp.ok || my !== seq) return;
    const data = await resp.json();
    if (my !== seq) return;
    const rows = (data.results || []).filter((p) => p.is_active && p.sale_price_fcfa > 0);
    if (!rows.length) {
      searchBody.innerHTML =
        '<tr><td>Aucun produit pour « ' + escapeHtml(q) + " ».</td></tr>";
      searchBox.hidden = false;
      return;
    }
    lastSearch.clear();
    searchBody.innerHTML = rows
      .map((p) => {
        lastSearch.set(p.id, p);
        return (
          '<tr><td><button type="button" class="btn btn-ghost btn-block" style="justify-content:space-between" data-add-id="' +
          p.id +
          '"><span>' +
          escapeHtml(p.label) +
          '</span><span class="meta">' +
          p.sale_price_fcfa +
          " FCFA · stock " +
          p.stock_sellable +
          "</span></button></td></tr>"
        );
      })
      .join("");
    searchBox.hidden = false;
  }

  searchInput.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(runSearch, 120);
  });

  searchBody.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-add-id]");
    if (!btn) return;
    const p = lastSearch.get(parseInt(btn.getAttribute("data-add-id"), 10));
    if (p) addProduct(p);
  });

  ticketBody.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-remove]");
    if (!btn) return;
    ticket.delete(parseInt(btn.getAttribute("data-remove"), 10));
    refreshFefo();
  });

  ticketBody.addEventListener("change", (e) => {
    const input = e.target.closest("input[data-qty]");
    if (!input) return;
    const id = parseInt(input.getAttribute("data-qty"), 10);
    const qty = parseInt(input.value, 10);
    const line = ticket.get(id);
    if (!line) return;
    if (!qty || qty < 1) {
      ticket.delete(id);
    } else {
      line.quantity = qty;
      ticket.set(id, line);
    }
    refreshFefo();
  });

  Object.values(payInputs).forEach((el) => el.addEventListener("input", updatePayStatus));

  document.getElementById("btn-clear-ticket").addEventListener("click", () => {
    ticket.clear();
    Object.values(payInputs).forEach((el) => {
      el.value = "0";
    });
    document.getElementById("client-name").value = "";
    document.getElementById("pay-ref").value = "";
    renderTicket();
  });

  document.getElementById("btn-validate-sale").addEventListener("click", async () => {
    if (ticket.size === 0) {
      payStatus.textContent = "Le ticket est vide.";
      return;
    }
    const payload = {
      lines: linesPayload(),
      especes: parseInt(payInputs.especes.value || "0", 10) || 0,
      orange_money: parseInt(payInputs.orange_money.value || "0", 10) || 0,
      mtn_momo: parseInt(payInputs.mtn_momo.value || "0", 10) || 0,
      moov_money: parseInt(payInputs.moov_money.value || "0", 10) || 0,
      wave: parseInt(payInputs.wave.value || "0", 10) || 0,
      client_name: document.getElementById("client-name").value,
      momo_ref: document.getElementById("pay-ref").value,
    };
    const resp = await fetch("/vente/valider", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!data.ok) {
      payStatus.textContent = data.error || "Vente refusée";
      return;
    }
    window.location.href = data.receipt_url;
  });
})();
