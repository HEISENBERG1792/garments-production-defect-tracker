(() => {
  /* ---------- Mobile sidebar ---------- */
  const sidebar = document.querySelector(".sidebar");
  const menuBtn = document.querySelector(".menu-btn");
  const overlay = document.querySelector(".overlay");

  if (menuBtn && sidebar) {
    menuBtn.addEventListener("click", () => sidebar.classList.toggle("open"));
  }
  if (overlay && sidebar) {
    overlay.addEventListener("click", () => sidebar.classList.remove("open"));
  }

  /* ---------- Role placeholder & optional client-side role scoping ---------- */
  const roleMap = {
    admin: { label: "Admin", initials: "AD" },
    manager: { label: "Production Manager", initials: "PM" },
    supervisor: { label: "Line Supervisor", initials: "LS" },
    qc: { label: "QC Inspector", initials: "QC" },
  };

  const activeRole = sessionStorage.getItem("userRole");
  if (activeRole && roleMap[activeRole]) {
    document.body.dataset.userRole = activeRole;
    const roleEl = document.getElementById("userRole");
    const avatarEl = document.getElementById("userAvatar");
    if (roleEl) roleEl.textContent = roleMap[activeRole].label;
    if (avatarEl) avatarEl.textContent = roleMap[activeRole].initials;

    document.querySelectorAll("[data-role]").forEach((el) => {
      const allowed = el.dataset.role.split(/\s+/).filter(Boolean);
      if (!allowed.includes(activeRole)) {
        el.hidden = true;
      }
    });
  }

  /* ---------- Dialogs ---------- */
  document.querySelectorAll("[data-open]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const dlg = document.getElementById(btn.dataset.open);
      if (dlg && typeof dlg.showModal === "function") dlg.showModal();
    });
  });

  document.querySelectorAll("[data-close]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const dlg = btn.closest("dialog");
      if (dlg) dlg.close();
    });
  });

  document.querySelectorAll("dialog").forEach((dlg) => {
    dlg.addEventListener("click", (e) => {
      if (e.target === dlg) dlg.close();
    });
  });

  /* ---------- Table search & filters ---------- */
  function updateEmptyRow(table) {
    const tbody = table.querySelector("tbody");
    if (!tbody) return;
    let emptyRow = tbody.querySelector("tr.empty");
    const visibleRows = Array.from(tbody.querySelectorAll("tr:not(.empty)")).filter(
      (tr) => !tr.hidden
    );
    if (visibleRows.length === 0) {
      if (!emptyRow) {
        const cols = table.querySelectorAll("thead th").length || 1;
        emptyRow = document.createElement("tr");
        emptyRow.className = "empty";
        emptyRow.innerHTML = `<td colspan="${cols}">No matching records found.</td>`;
        tbody.appendChild(emptyRow);
      }
      emptyRow.hidden = false;
    } else if (emptyRow) {
      emptyRow.hidden = true;
    }
  }

  function applyTableFilters(table) {
    const searchInput = document.querySelector(`[data-filter="#${table.id}"]`);
    const query = searchInput ? searchInput.value.trim().toLowerCase() : "";
    const statusFilter = document.getElementById("statusFilter");
    const statusVal =
      table.id === "ord" && statusFilter ? statusFilter.value.trim() : "";

    const rosterDate = document.getElementById("rosterDate");
    const rosterShift = document.getElementById("rosterShift");
    const dateVal = table.id === "rst" && rosterDate ? rosterDate.value : "";
    const shiftVal = table.id === "rst" && rosterShift ? rosterShift.value : "";

    table.querySelectorAll("tbody tr:not(.empty)").forEach((row) => {
      const text = row.textContent.toLowerCase();
      let match = !query || text.includes(query);

      if (match && statusVal) {
        match = row.textContent.includes(statusVal);
      }
      if (match && dateVal) {
        const dateCell = row.cells[3];
        match = dateCell ? dateCell.textContent.trim() === dateVal : true;
      }
      if (match && shiftVal) {
        const shiftCell = row.cells[1];
        match = shiftCell ? shiftCell.textContent.trim() === shiftVal : true;
      }

      row.hidden = !match;
    });

    updateEmptyRow(table);
  }

  document.querySelectorAll("[data-filter]").forEach((input) => {
    const target = document.querySelector(input.dataset.filter);
    if (!target) return;
    input.addEventListener("input", () => applyTableFilters(target));
  });

  const statusFilter = document.getElementById("statusFilter");
  const ordTable = document.getElementById("ord");
  if (statusFilter && ordTable) {
    statusFilter.addEventListener("change", () => applyTableFilters(ordTable));
  }

  const rosterDate = document.getElementById("rosterDate");
  const rosterShift = document.getElementById("rosterShift");
  const rstTable = document.getElementById("rst");
  if (rstTable) {
    if (rosterDate) {
      rosterDate.addEventListener("change", () => applyTableFilters(rstTable));
    }
    if (rosterShift) {
      rosterShift.addEventListener("change", () => applyTableFilters(rstTable));
    }
  }

  /* ---------- Dynamic item rows (Orders & Shipments) ---------- */
  function setupItemRepeater({ containerId, addBtnId, qtySelector, totalId }) {
    const container = document.getElementById(containerId);
    const addBtn = document.getElementById(addBtnId);
    const totalInput = document.getElementById(totalId);
    if (!container || !addBtn || !totalInput) return;

    const recalc = () => {
      let sum = 0;
      container.querySelectorAll(qtySelector).forEach((inp) => {
        const val = parseInt(inp.value, 10);
        if (!Number.isNaN(val) && val > 0) sum += val;
      });
      totalInput.value = sum;
    };

    container.addEventListener("input", (e) => {
      if (e.target.matches(qtySelector)) recalc();
    });

    container.addEventListener("click", (e) => {
      const btn = e.target.closest(".remove-item");
      if (!btn) return;
      const rows = container.querySelectorAll(".item-row");
      if (rows.length <= 1) return;
      btn.closest(".item-row").remove();
      recalc();
    });

    addBtn.addEventListener("click", () => {
      const firstRow = container.querySelector(".item-row");
      if (!firstRow) return;
      const clone = firstRow.cloneNode(true);
      clone.querySelectorAll("input").forEach((inp) => {
        inp.value = "";
      });
      clone.querySelectorAll("select").forEach((sel) => {
        sel.selectedIndex = 0;
      });
      container.appendChild(clone);
    });

    recalc();
  }

  setupItemRepeater({
    containerId: "orderItems",
    addBtnId: "addItemBtn",
    qtySelector: 'input[name="item_qty[]"]',
    totalId: "total_qty",
  });

  setupItemRepeater({
    containerId: "shipmentItems",
    addBtnId: "addShipItemBtn",
    qtySelector: 'input[name="shipped_qty[]"]',
    totalId: "total_shipped_qty",
  });

  /* ---------- Daily output: filter line & item options by selected order ---------- */
  const orderSelect = document.getElementById("order_id");
  const assignmentSelect = document.getElementById("assignment_id");
  const itemSelect = document.getElementById("order_item_id");

  function filterOptionsByOrder(selectEl, orderVal) {
    if (!selectEl) return;
    Array.from(selectEl.options).forEach((opt) => {
      if (!opt.value) return;
      const match = !orderVal || opt.dataset.order === orderVal;
      opt.hidden = !match;
      opt.disabled = !match;
    });
    if (selectEl.selectedOptions[0] && selectEl.selectedOptions[0].hidden) {
      selectEl.value = "";
    }
  }

  if (orderSelect && (assignmentSelect || itemSelect)) {
    orderSelect.addEventListener("change", () => {
      filterOptionsByOrder(assignmentSelect, orderSelect.value);
      filterOptionsByOrder(itemSelect, orderSelect.value);
    });
  }

  /* ---------- Cross-field validation helpers ---------- */
  function bindMaxCompare({ formId, smallerId, biggerId, errorId, message }) {
    const form = document.getElementById(formId);
    const smaller = document.getElementById(smallerId);
    const bigger = document.getElementById(biggerId);
    const errorEl = document.getElementById(errorId);
    if (!form || !smaller || !bigger || !errorEl) return;

    const validate = () => {
      const sVal = Number(smaller.value);
      const bVal = Number(bigger.value);
      const invalid =
        smaller.value !== "" && bigger.value !== "" && sVal > bVal;
      smaller.classList.toggle("invalid", invalid);
      errorEl.textContent = invalid ? message : "";
      return !invalid;
    };

    smaller.addEventListener("input", validate);
    bigger.addEventListener("input", validate);
    form.addEventListener("reset", () => {
      smaller.classList.remove("invalid");
      errorEl.textContent = "";
    });
    form.addEventListener("submit", (e) => {
      if (!validate()) e.preventDefault();
    });
  }

  bindMaxCompare({
    formId: "outputForm",
    smallerId: "inspected_qty",
    biggerId: "output_qty",
    errorId: "inspectedError",
    message: "Inspected quantity cannot exceed output quantity.",
  });

  bindMaxCompare({
    formId: "defectForm",
    smallerId: "defective_pieces",
    biggerId: "defect_qty",
    errorId: "piecesError",
    message: "Defective garments cannot exceed defects found.",
  });

  bindMaxCompare({
    formId: "qcForm",
    smallerId: "sample_size",
    biggerId: "lot_size",
    errorId: "sampleError",
    message: "Sample size cannot exceed lot size.",
  });
})();
