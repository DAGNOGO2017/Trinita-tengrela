(() => {
  const form = document.getElementById("form-reception");
  const container = document.getElementById("reception-lines");
  const tpl = document.getElementById("tpl-reception-line");
  const addBtn = document.getElementById("add-reception-line");
  if (!form || !container || !tpl || !addBtn) return;

  function addLine() {
    const node = tpl.content.cloneNode(true);
    container.appendChild(node);
    syncRemoveButtons();
  }

  function syncRemoveButtons() {
    const lines = container.querySelectorAll(".reception-line");
    lines.forEach((line) => {
      const btn = line.querySelector(".remove-line");
      if (!btn) return;
      btn.onclick = () => {
        if (container.querySelectorAll(".reception-line").length <= 1) return;
        line.remove();
        syncRemoveButtons();
      };
      btn.disabled = lines.length <= 1;
    });
  }

  addBtn.addEventListener("click", addLine);
  addLine();
})();
