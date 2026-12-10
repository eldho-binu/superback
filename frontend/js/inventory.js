App.pages.inventory = {
  items: [],

  async init() {
    const canManageStock = App.hasRole("Owner", "Staff");
    document.getElementById("btn-adjust-stock").style.display = canManageStock ? "inline-flex" : "none";

    document.getElementById("inv-search").oninput = () => this.loadInventory();
    document.getElementById("inv-status-filter").onchange = () => this.loadInventory();
    document.getElementById("btn-adjust-stock").onclick = () => this.openAdjustModal();

    document.querySelectorAll(".tabs .tab-btn").forEach((btn) => {
      btn.onclick = () => {
        document.querySelectorAll(".tabs .tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
        const isStock = btn.dataset.tab === "stock";
        document.getElementById("inv-stock-panel").style.display = isStock ? "block" : "none";
        document.getElementById("inv-movements-panel").style.display = isStock ? "none" : "block";
        if (!isStock) this.loadMovements();
      };
    });

    await this.loadInventory();
  },

  async loadInventory() {
    try {
      const search = document.getElementById("inv-search").value.trim();
      const status = document.getElementById("inv-status-filter").value;
      const params = new URLSearchParams();
      if (search) params.set("search", search);
      if (status) params.set("status", status);

      const res = await API.get(`/api/inventory?${params.toString()}`);
      const s = res.summary || {};
      this.items = res.items || [];

      document.getElementById("inv-total").textContent = s.total_products ?? 0;
      document.getElementById("inv-in-stock").textContent = s.in_stock_count ?? 0;
      document.getElementById("inv-low-stock").textContent = s.low_stock_count ?? 0;
      document.getElementById("inv-out-stock").textContent = s.out_of_stock_count ?? 0;
      document.getElementById("inv-stock-value").textContent = App.formatMoney(s.total_stock_value);

      const tbody = document.getElementById("inventory-table-body");
      if (!this.items.length) {
        tbody.innerHTML = `<tr><td colspan="8" class="empty-state">No inventory items match your filter.</td></tr>`;
        return;
      }

      tbody.innerHTML = this.items
        .map(
          (item) => `
          <tr>
            <td>
              <div class="fw-bold">${App.escapeHtml(item.name)}</div>
              <div class="text-muted">${App.escapeHtml(item.product_code)}</div>
            </td>
            <td>${App.escapeHtml(item.category_name)}</td>
            <td class="text-right fw-bold">${item.stock_quantity} ${App.escapeHtml(item.unit)}</td>
            <td class="text-right">${item.min_stock_level} ${App.escapeHtml(item.unit)}</td>
            <td class="text-right">${App.formatMoney(item.purchase_price)}</td>
            <td class="text-right">${App.formatMoney(item.selling_price)}</td>
            <td>${App.statusBadge(item.stock_status)}</td>
            <td class="text-right">
              <div class="btn-group" style="justify-content:flex-end;">
                ${App.hasRole("Owner", "Staff") ? `<button class="btn btn-outline btn-sm" onclick="App.pages.inventory.openAdjustModal(${item.id})">Adjust</button>` : ""}
                ${App.hasRole("Owner", "Staff") && item.stock_status !== "In Stock" ? `<button class="btn btn-primary btn-sm" onclick="App.navigate('purchases', { restockProductId: ${item.id} })">Order Stock</button>` : ""}
              </div>
            </td>
          </tr>`
        )
        .join("");
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  async loadMovements() {
    try {
      const res = await API.get("/api/inventory/movements?limit=150");
      const movements = res.movements || [];
      const tbody = document.getElementById("movements-table-body");
      if (!movements.length) {
        tbody.innerHTML = `<tr><td colspan="8" class="empty-state">No stock movements recorded yet.</td></tr>`;
        return;
      }

      tbody.innerHTML = movements
        .map((m) => {
          const isPositive = m.quantity_change > 0;
          return `
            <tr>
              <td>${App.escapeHtml(App.formatDateTime(m.created_at))}</td>
              <td class="fw-bold">${App.escapeHtml(m.product_name)}</td>
              <td><span class="badge badge-neutral">${App.escapeHtml(m.movement_type.replace(/_/g, " "))}</span></td>
              <td class="text-right fw-bold" style="color:${isPositive ? "var(--success-text)" : "var(--error-text)"};">
                ${isPositive ? "+" : ""}${m.quantity_change} ${App.escapeHtml(m.unit)}
              </td>
              <td class="text-right">${m.previous_stock}</td>
              <td class="text-right fw-bold">${m.new_stock}</td>
              <td>${App.escapeHtml(m.reason || m.reference_code || "-")}</td>
              <td>${App.escapeHtml(m.created_by)}</td>
            </tr>`;
        })
        .join("");
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  async openAdjustModal(productId = null) {
    const res = await API.get("/api/products");
    const products = res.products || [];
    const options = products
      .map(
        (p) =>
          `<option value="${p.id}" ${Number(productId) === p.id ? "selected" : ""}>${App.escapeHtml(p.name)} (Current: ${p.stock_quantity} ${App.escapeHtml(p.unit)})</option>`
      )
      .join("");

    App.openModal({
      title: "Authorized Stock Adjustment",
      size: "modal-sm",
      bodyHtml: `
        <div class="stack" style="gap:14px;">
          <div class="form-group">
            <label class="form-label" for="adj-product">Product *</label>
            <select id="adj-product" class="form-select">${options}</select>
          </div>
          <div class="form-group">
            <label class="form-label" for="adj-type">Adjustment Type *</label>
            <select id="adj-type" class="form-select">
              <option value="add">Add Stock (+)</option>
              <option value="remove">Remove Stock (- Damage / Expiry / Correction)</option>
            </select>
          </div>
          <div class="form-group">
            <label class="form-label" for="adj-qty">Quantity *</label>
            <input id="adj-qty" class="form-control" type="number" min="0.001" step="any" placeholder="Enter quantity" />
          </div>
          <div class="form-group">
            <label class="form-label" for="adj-reason">Reason for Adjustment *</label>
            <input id="adj-reason" class="form-control" type="text" placeholder="e.g., Damaged packet, physical count correction" />
          </div>
        </div>
      `,
      footerHtml: `
        <button class="btn btn-secondary" onclick="App.closeModal()">Cancel</button>
        <button class="btn btn-primary" onclick="App.pages.inventory.submitAdjustment()">Save Adjustment</button>
      `,
    });
  },

  async submitAdjustment() {
    const payload = {
      product_id: Number(document.getElementById("adj-product").value),
      adjustment_type: document.getElementById("adj-type").value,
      quantity: document.getElementById("adj-qty").value,
      reason: document.getElementById("adj-reason").value.trim(),
      created_by: App.activeUser.full_name || "Owner",
    };
    if (!payload.quantity || Number(payload.quantity) <= 0 || !payload.reason) {
      App.toast("Please enter a valid quantity and reason.", "error");
      return;
    }

    try {
      const res = await API.post("/api/inventory/adjust", payload);
      App.toast(res.message);
      App.closeModal();
      await this.loadInventory();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },
};
