(() => {
  const input = document.getElementById("cat-search");
  const tbody = document.getElementById("cat-tbody");
  const actifs = document.getElementById("cat-actifs");
  const clientPager = document.getElementById("cat-pagination");
  const serverPager = document.querySelector("[data-server-pagination]");
  const metaOnly = document.getElementById("cat-pagination-meta");
  if (!input || !tbody) return;

  const PAGE_SIZE = 10;
  let timer = null;
  let seq = 0;
  let lastResults = [];
  let clientPage = 1;

  function actifsParam() {
    return actifs && actifs.checked ? "1" : "0";
  }

  function catalogueUrl(extra) {
    const params = new URLSearchParams();
    if (actifsParam() === "1") params.set("actifs", "1");
    if (extra) {
      Object.keys(extra).forEach((k) => {
        if (extra[k] != null && extra[k] !== "") params.set(k, String(extra[k]));
      });
    }
    const qs = params.toString();
    return "/catalogue" + (qs ? "?" + qs : "");
  }

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function setServerPagerVisible(show) {
    if (serverPager) serverPager.hidden = !show;
    if (metaOnly) metaOnly.hidden = !show;
  }

  function renderRows(results) {
    if (!results.length) {
      tbody.innerHTML =
        '<tr class="cat-empty"><td colspan="7">Aucun produit pour « ' +
        escapeHtml(input.value.trim()) +
        " ».</td></tr>";
      return;
    }
    tbody.innerHTML = results
      .map((p) => {
        const statut = p.is_active
          ? '<span class="tag tag-ok">Actif</span>'
          : '<span class="tag tag-muted">Retiré comptoir</span>';
        const seuil = p.min_stock == null ? "—" : String(p.min_stock);
        const href = p.url || "#";
        return (
          '<tr data-id="' +
          p.id +
          '">' +
          '<td><a href="' +
          href +
          '">' +
          escapeHtml(p.label) +
          "</a></td>" +
          "<td>" +
          escapeHtml(p.unit) +
          "</td>" +
          '<td class="num">' +
          p.sale_price_fcfa +
          " FCFA</td>" +
          '<td class="num">' +
          p.stock_total +
          "</td>" +
          '<td class="num">' +
          p.stock_sellable +
          "</td>" +
          "<td>" +
          seuil +
          "</td>" +
          "<td>" +
          statut +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
  }

  function renderClientPagination() {
    if (!clientPager) return;
    const total = lastResults.length;
    const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
    if (clientPage > totalPages) clientPage = totalPages;
    if (clientPage < 1) clientPage = 1;

    if (total <= PAGE_SIZE) {
      clientPager.hidden = total === 0;
      clientPager.innerHTML =
        total === 0
          ? ""
          : '<p class="pagination-meta hint">' + total + " produit" + (total > 1 ? "s" : "") + "</p>";
      return;
    }

    const start = (clientPage - 1) * PAGE_SIZE;
    renderRows(lastResults.slice(start, start + PAGE_SIZE));
    clientPager.hidden = false;
    clientPager.innerHTML =
      '<p class="pagination-meta hint">' +
      total +
      " produits — page " +
      clientPage +
      " / " +
      totalPages +
      "</p>" +
      '<div class="pagination-actions">' +
      '<button type="button" class="btn btn-ghost btn-sm" data-page-dir="-1"' +
      (clientPage <= 1 ? " disabled" : "") +
      ">Précédent</button>" +
      '<button type="button" class="btn btn-ghost btn-sm" data-page-dir="1"' +
      (clientPage >= totalPages ? " disabled" : "") +
      ">Suivant</button>" +
      "</div>";
  }

  function showSearchPage() {
    setServerPagerVisible(false);
    const start = (clientPage - 1) * PAGE_SIZE;
    renderRows(lastResults.slice(start, start + PAGE_SIZE));
    renderClientPagination();
  }

  if (clientPager) {
    clientPager.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-page-dir]");
      if (!btn || btn.disabled) return;
      clientPage += Number(btn.getAttribute("data-page-dir"));
      showSearchPage();
    });
  }

  async function runSearch() {
    const q = input.value.trim();
    const my = ++seq;
    if (!q) {
      window.location.href = catalogueUrl();
      return;
    }
    const url =
      "/api/produits/recherche?q=" +
      encodeURIComponent(q) +
      "&actifs=" +
      actifsParam() +
      "&limit=200";
    const resp = await fetch(url, { headers: { Accept: "application/json" } });
    if (!resp.ok || my !== seq) return;
    const data = await resp.json();
    if (my !== seq) return;
    lastResults = data.results || [];
    clientPage = 1;
    showSearchPage();
  }

  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(runSearch, 120);
  });

  if (actifs) {
    actifs.addEventListener("change", () => {
      if (input.value.trim()) runSearch();
      else window.location.href = catalogueUrl();
    });
  }
})();
