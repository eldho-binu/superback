App.pages.purchases = {
  purchases: [],
  suppliers: [],
  products: [],
  poItems: [],

  async init(pendingAction) {
    document.getElementById("btn-new-purchase").onclick = () => this.openNewPurchaseModal();
    document.getElementById("btn-add-supplier").onclick = () => this.openSupplierModal();
    document.getElementById("po-search").oninput = () => this.loadPurchases();
    document.getElementById("po-status-filter").onchange = () => this.loadPurchases();
    document.getElementById("po-pay-filter").onchange = () => this.loadPurchases();

    document.querySelectorAll(".tabs .tab-btn").forEach((btn) => {
      btn.onclick = () => {
        document.querySelectorAll(".tabs .tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
        const isOrders = btn.dataset.tab === "orders";
        document.getElementById("purchases-orders-panel").style.display = isOrders ? "block" : "none";
        document.getElementById("purchases-suppliers-panel").style.display = isOrders ? "none" : "block";
      };
    });

    await Promise.all([this.loadSuppliers(), this.loadProducts(), this.loadPurchases()]);

    if (pendingAction && pendingAction.restockProductId) {
      this.openNewPurchaseModal(pendingAction.restockProductId);
    }
  },

  async loadSuppliers() {
    const res = await API.get("/api/suppliers");
    this.suppliers = res.suppliers || [];
    document.getElementById("suppliers-count").textContent = this.suppliers.length;

    const tbody = document.getElementById("suppliers-table-body");
    if (!this.suppliers.length) {
      tbody.innerHTML = `<tr><td colspan="6" class="empty-state">No suppliers added yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = this.suppliers
      .map(
        (s) => `
        <tr>
          <td class="fw-bold">${App.escapeHtml(s.name)}</td>
          <td>${App.escapeHtml(s.contact_person || "-")}</td>
          <td>${App.escapeHtml(s.phone)}</td>
          <td>${App.escapeHtml(s.gst_number || "-")}</td>
          <td>${App.escapeHtml(s.address || "-")}</td>
          <td class="text-right">
            <button class="btn btn-outline btn-sm" onclick="App.pages.purchases.openSupplierModal(${s.id})">Edit</button>
          </td>
        </tr>`
      )
      .join("");
  },

  async loadProducts() {
    const res = await API.get("/api/products");
    this.products = res.products || [];
  },

  async loadPurchases() {
    try {
      const params = new URLSearchParams();
      const search = document.getElementById("po-search").value.trim();
      const status = document.getElementById("po-status-filter").value;
      const payStatus = document.getElementById("po-pay-filter").value;
      if (search) params.set("search", search);
      if (status) params.set("status", status);
      if (payStatus) params.set("payment_status", payStatus);

      const res = await API.get(`/api/purchases?${params.toString()}`);
      this.purchases = res.purchases || [];
      this.renderPurchasesTable();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  renderPurchasesTable() {
    const tbody = document.getElementById("purchases-table-body");
    if (!this.purchases.length) {
      tbody.innerHTML = `<tr><td colspan="10" class="empty-state">No purchase records found.</td></tr>`;
      return;
    }

    tbody.innerHTML = this.purchases
      .map(
        (po) => `
        <tr>
          <td class="fw-bold">${App.escapeHtml(po.purchase_number)}</td>
          <td>${App.escapeHtml(po.supplier_name)}</td>
          <td>${App.escapeHtml(po.supplier_invoice_no || "-")}</td>
          <td>${App.escapeHtml(App.formatDate(po.purchase_date))}</td>
          <td class="text-right fw-bold">${App.formatMoney(po.total_amount)}</td>
          <td class="text-right">${App.formatMoney(po.amount_paid)}</td>
          <td class="text-right fw-bold" style="color:${po.balance_due > 0 ? "var(--error-text)" : "var(--success-text)"};">${App.formatMoney(po.balance_due)}</td>
          <td>${App.statusBadge(po.status)}</td>
          <td>${App.statusBadge(po.payment_status)}</td>
          <td class="text-right">
            <div class="btn-group" style="justify-content:flex-end;">
              <button class="btn btn-outline btn-sm" onclick="App.pages.purchases.viewPurchase(${po.id})">View</button>
              ${po.status === "ordered" ? `<button class="btn btn-primary btn-sm" onclick="App.pages.purchases.receiveOrder(${po.id})">Receive Goods</button>` : ""}
              ${po.balance_due > 0 ? `<button class="btn btn-secondary btn-sm" onclick="App.pages.purchases.openSupplierPaymentModal(${po.id})">Pay</button>` : ""}
            </div>
          </td>
        </tr>`
      )
      .join("");
  },

  openSupplierModal(supplierId = null) {
    const s = supplierId ? this.suppliers.find((item) => item.id === supplierId) : null;
    App.openModal({
      title: s ? `Edit Supplier` : "Add New Supplier",
      bodyHtml: `
        <div class="form-grid">
          <div class="form-group full">
            <label class="form-label" for="sf-name">Supplier Name *</label>
            <input id="sf-name" class="form-control" type="text" value="${s ? App.escapeHtml(s.name) : ""}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="sf-contact">Contact Person</label>
            <input id="sf-contact" class="form-control" type="text" value="${s ? App.escapeHtml(s.contact_person) : ""}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="sf-phone">Phone Number *</label>
            <input id="sf-phone" class="form-control" type="text" value="${s ? App.escapeHtml(s.phone) : ""}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="sf-email">Email</label>
            <input id="sf-email" class="form-control" type="email" value="${s ? App.escapeHtml(s.email) : ""}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="sf-gst">GST Number</label>
            <input id="sf-gst" class="form-control" type="text" value="${s ? App.escapeHtml(s.gst_number) : ""}" />
          </div>
          <div class="form-group full">
            <label class="form-label" for="sf-address">Address</label>
            <textarea id="sf-address" class="form-control">${s ? App.escapeHtml(s.address) : ""}</textarea>
          </div>
        </div>
      `,
      footerHtml: `
        <button class="btn btn-secondary" onclick="App.closeModal()">Cancel</button>
        <button class="btn btn-primary" onclick="App.pages.purchases.saveSupplier(${s ? s.id : "null"})">${s ? "Save Changes" : "Add Supplier"}</button>
      `,
    });
  },

  async saveSupplier(supplierId) {
    const payload = {
      name: document.getElementById("sf-name").value.trim(),
      contact_person: document.getElementById("sf-contact").value.trim(),
      phone: document.getElementById("sf-phone").value.trim(),
      email: document.getElementById("sf-email").value.trim(),
      gst_number: document.getElementById("sf-gst").value.trim(),
      address: document.getElementById("sf-address").value.trim(),
    };
    if (!payload.name || !payload.phone) {
      App.toast("Supplier name and phone number are required.", "error");
      return;
    }
    try {
      const res = supplierId
        ? await API.put(`/api/suppliers/${supplierId}`, payload)
        : await API.post("/api/suppliers", payload);
      App.toast(res.message);
      App.closeModal();
      await this.loadSuppliers();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  openNewPurchaseModal(restockProductId = null) {
    this.poItems = [];
    let preSupplierId = "";
    if (restockProductId) {
      const prod = this.products.find((p) => p.id === Number(restockProductId));
      if (prod) {
        preSupplierId = prod.supplier_id || "";
        const suggestedQty = Math.max(10, Number(prod.min_stock_level || 5) * 2);
        this.poItems.push({
          product_id: prod.id,
          name: prod.name,
          unit: prod.unit,
          quantity: suggestedQty,
          purchase_price: prod.purchase_price,
        });
      }
    }

    const supOptions = this.suppliers
      .map((s) => `<option value="${s.id}" ${String(preSupplierId) === String(s.id) ? "selected" : ""}>${App.escapeHtml(s.name)}</option>`)
      .join("");
    const prodOptions = this.products
      .map((p) => `<option value="${p.id}">${App.escapeHtml(p.name)} (${App.escapeHtml(p.product_code)})</option>`)
      .join("");

    const todayStr = new Date().toISOString().slice(0, 10);

    App.openModal({
      title: "Create Purchase Order",
      size: "modal-lg",
      bodyHtml: `
        <div class="stack" style="gap:16px;">
          <div class="form-grid">
            <div class="form-group">
              <label class="form-label" for="po-supplier">Supplier *</label>
              <select id="po-supplier" class="form-select">${supOptions}</select>
            </div>
            <div class="form-group">
              <label class="form-label" for="po-inv-no">Supplier Invoice No.</label>
              <input id="po-inv-no" class="form-control" type="text" placeholder="Optional supplier bill no." />
            </div>
            <div class="form-group">
              <label class="form-label" for="po-date">Purchase Date</label>
              <input id="po-date" class="form-control" type="date" value="${todayStr}" />
            </div>
            <div class="form-group">
              <label class="form-label" for="po-status">Goods Receipt Status</label>
              <select id="po-status" class="form-select">
                <option value="received">Goods Received Now (Update Stock)</option>
                <option value="ordered">Ordered Only (Receive Stock Later)</option>
              </select>
            </div>
          </div>

          <div style="background:var(--bg-subtle); border:1px solid var(--border-color); border-radius:var(--radius-md); padding:14px;">
            <div class="form-label" style="margin-bottom:8px;">Add Products to Purchase</div>
            <div style="display:flex; gap:10px; flex-wrap:wrap;">
              <select id="po-add-prod" class="form-select" style="flex:2; min-width:220px;">${prodOptions}</select>
              <input id="po-add-qty" class="form-control" style="width:110px;" type="number" min="0.001" step="any" value="10" placeholder="Qty" />
              <input id="po-add-price" class="form-control" style="width:130px;" type="number" min="0" step="0.01" placeholder="Price (₹)" />
              <button type="button" class="btn btn-primary" onclick="App.pages.purchases.addPoItem()">+ Add Item</button>
            </div>
          </div>

          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Product</th>
                  <th style="width:120px;">Qty</th>
                  <th style="width:140px;">Purchase Price</th>
                  <th class="text-right">Total</th>
                  <th></th>
                </tr>
              </thead>
              <tbody id="po-items-body"></tbody>
            </table>
          </div>

          <div class="form-grid">
            <div class="form-group">
              <label class="form-label" for="po-paid-now">Amount Paid Now (₹)</label>
              <input id="po-paid-now" class="form-control" type="number" min="0" step="0.01" value="0" />
            </div>
            <div class="form-group">
              <label class="form-label" for="po-pay-method">Payment Method</label>
              <select id="po-pay-method" class="form-select">
                <option value="cash">Cash</option>
                <option value="bank_transfer">Bank Transfer</option>
                <option value="debit_card">Debit Card</option>
                <option value="upi">UPI</option>
              </select>
            </div>
          </div>

          <div class="summary-row summary-total" style="margin-top:0;">
            <span>Total Purchase Amount</span>
            <span id="po-grand-total">₹0.00</span>
          </div>
        </div>
      `,
      footerHtml: `
        <button class="btn btn-secondary" onclick="App.closeModal()">Cancel</button>
        <button class="btn btn-primary" onclick="App.pages.purchases.savePurchase()">Save Purchase</button>
      `,
    });

    const prodSel = document.getElementById("po-add-prod");
    const syncPrice = () => {
      const p = this.products.find((item) => item.id === Number(prodSel.value));
      if (p) document.getElementById("po-add-price").value = p.purchase_price;
    };
    prodSel.onchange = syncPrice;
    syncPrice();
    this.renderPoItems();
  },

  addPoItem() {
    const pid = Number(document.getElementById("po-add-prod").value);
    const qty = Number(document.getElementById("po-add-qty").value || 0);
    const price = Number(document.getElementById("po-add-price").value || 0);
    const prod = this.products.find((p) => p.id === pid);
    if (!prod || qty <= 0 || price < 0) {
      App.toast("Please enter a valid product, quantity, and purchase price.", "error");
      return;
    }

    const existing = this.poItems.find((i) => i.product_id === pid);
    if (existing) {
      existing.quantity = Number((existing.quantity + qty).toFixed(3));
      existing.purchase_price = price;
    } else {
      this.poItems.push({
        product_id: prod.id,
        name: prod.name,
        unit: prod.unit,
        quantity: qty,
        purchase_price: price,
      });
    }
    this.renderPoItems();
  },

  updatePoItem(index, field, value) {
    const num = Number(value);
    if (Number.isNaN(num) || (field === "quantity" && num <= 0) || num < 0) return;
    this.poItems[index][field] = num;
    this.renderPoItems();
  },

  removePoItem(index) {
    this.poItems.splice(index, 1);
    this.renderPoItems();
  },

  renderPoItems() {
    const tbody = document.getElementById("po-items-body");
    if (!this.poItems.length) {
      tbody.innerHTML = `<tr><td colspan="5" class="empty-state">Add one or more products above.</td></tr>`;
      document.getElementById("po-grand-total").textContent = App.formatMoney(0);
      return;
    }

    let grandTotal = 0;
    tbody.innerHTML = this.poItems
      .map((item, idx) => {
        const total = item.quantity * item.purchase_price;
        grandTotal += total;
        return `
          <tr>
            <td class="fw-bold">${App.escapeHtml(item.name)} <span class="text-muted">(${App.escapeHtml(item.unit)})</span></td>
            <td><input type="number" class="form-control" style="min-height:36px;" min="0.001" step="any" value="${item.quantity}" onchange="App.pages.purchases.updatePoItem(${idx}, 'quantity', this.value)" /></td>
            <td><input type="number" class="form-control" style="min-height:36px;" min="0" step="0.01" value="${item.purchase_price}" onchange="App.pages.purchases.updatePoItem(${idx}, 'purchase_price', this.value)" /></td>
            <td class="text-right fw-bold">${App.formatMoney(total)}</td>
            <td class="text-right"><button type="button" class="btn btn-danger btn-sm" onclick="App.pages.purchases.removePoItem(${idx})">Remove</button></td>
          </tr>`;
      })
      .join("");

    document.getElementById("po-grand-total").textContent = App.formatMoney(grandTotal);
  },

  async savePurchase() {
    if (!this.poItems.length) {
      App.toast("Please add at least one product to the purchase.", "error");
      return;
    }
    const payload = {
      supplier_id: Number(document.getElementById("po-supplier").value),
      supplier_invoice_no: document.getElementById("po-inv-no").value.trim(),
      purchase_date: document.getElementById("po-date").value,
      status: document.getElementById("po-status").value,
      amount_paid: document.getElementById("po-paid-now").value || 0,
      payment_method: document.getElementById("po-pay-method").value,
      items: this.poItems.map((i) => ({
        product_id: i.product_id,
        quantity: i.quantity,
        purchase_price: i.purchase_price,
      })),
      created_by: App.activeUser.full_name || "Staff",
    };

    try {
      const res = await API.post("/api/purchases", payload);
      App.toast(res.message);
      App.closeModal();
      await Promise.all([this.loadPurchases(), this.loadProducts()]);
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  async viewPurchase(purchaseId) {
    try {
      const res = await API.get(`/api/purchases/${purchaseId}`);
      const po = res.purchase;
      const itemRows = (po.items || [])
        .map(
          (i, idx) => `
          <tr>
            <td>${idx + 1}</td>
            <td class="fw-bold">${App.escapeHtml(i.product_name)}</td>
            <td class="text-right">${i.quantity} ${App.escapeHtml(i.unit)}</td>
            <td class="text-right">${App.formatMoney(i.purchase_price)}</td>
            <td class="text-right fw-bold">${App.formatMoney(i.total_price)}</td>
          </tr>`
        )
        .join("");

      App.openModal({
        title: `Purchase Order ${po.purchase_number}`,
        size: "modal-lg",
        bodyHtml: `
          <div class="stack" style="gap:14px;">
            <div class="invoice-meta">
              <div><strong>Supplier:</strong> ${App.escapeHtml(po.supplier_name)}</div>
              <div class="text-right"><strong>Date:</strong> ${App.escapeHtml(App.formatDate(po.purchase_date))}</div>
              <div><strong>Supplier Invoice:</strong> ${App.escapeHtml(po.supplier_invoice_no || "-")}</div>
              <div class="text-right"><strong>Goods Status:</strong> ${po.status.toUpperCase()}</div>
            </div>
            <div class="table-wrap">
              <table class="data-table">
                <thead><tr><th>#</th><th>Product</th><th class="text-right">Qty</th><th class="text-right">Unit Cost</th><th class="text-right">Total</th></tr></thead>
                <tbody>${itemRows}</tbody>
              </table>
            </div>
            <div style="max-width:320px; margin-left:auto;">
              <div class="summary-row"><span>Total Amount</span><span class="fw-bold">${App.formatMoney(po.total_amount)}</span></div>
              <div class="summary-row"><span>Amount Paid</span><span>${App.formatMoney(po.amount_paid)}</span></div>
              <div class="summary-row summary-total"><span>Balance Due</span><span>${App.formatMoney(po.balance_due)}</span></div>
            </div>
          </div>
        `,
        footerHtml: `<button class="btn btn-secondary" onclick="App.closeModal()">Close</button>`,
      });
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  async receiveOrder(purchaseId) {
    const ok = await App.confirm({
      title: "Confirm Goods Receipt",
      message: "Mark this purchase order as received and add all item quantities to store inventory?",
      confirmText: "Yes, Receive Stock",
    });
    if (!ok) return;
    try {
      const res = await API.post(`/api/purchases/${purchaseId}/receive`, {
        created_by: App.activeUser.full_name || "Staff",
      });
      App.toast(res.message);
      await this.loadPurchases();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  openSupplierPaymentModal(purchaseId) {
    const po = this.purchases.find((p) => p.id === purchaseId);
    if (!po) return;
    App.openModal({
      title: `Pay Supplier — ${po.purchase_number}`,
      size: "modal-sm",
      bodyHtml: `
        <div class="stack" style="gap:14px;">
          <div><strong>Supplier:</strong> ${App.escapeHtml(po.supplier_name)}</div>
          <div><strong>Balance Due:</strong> <span style="color:var(--error-text); font-weight:700;">${App.formatMoney(po.balance_due)}</span></div>
          <div class="form-group">
            <label class="form-label" for="sp-amount">Payment Amount (₹) *</label>
            <input id="sp-amount" class="form-control" type="number" min="0.01" max="${po.balance_due}" step="0.01" value="${po.balance_due.toFixed(2)}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="sp-method">Payment Method</label>
            <select id="sp-method" class="form-select">
              <option value="cash">Cash</option>
              <option value="bank_transfer">Bank Transfer</option>
              <option value="debit_card">Debit Card</option>
              <option value="upi">UPI</option>
            </select>
          </div>
          <div class="form-group">
            <label class="form-label" for="sp-ref">Reference Number (Optional)</label>
            <input id="sp-ref" class="form-control" type="text" placeholder="NEFT / UPI / receipt ref" />
          </div>
        </div>
      `,
      footerHtml: `
        <button class="btn btn-secondary" onclick="App.closeModal()">Cancel</button>
        <button class="btn btn-primary" onclick="App.pages.purchases.submitSupplierPayment(${po.id})">Record Payment</button>
      `,
    });
  },

  async submitSupplierPayment(purchaseId) {
    try {
      const res = await API.post(`/api/purchases/${purchaseId}/pay`, {
        amount: document.getElementById("sp-amount").value,
        payment_method: document.getElementById("sp-method").value,
        reference_number: document.getElementById("sp-ref").value.trim(),
        recorded_by: App.activeUser.full_name || "Staff",
      });
      App.toast(res.message);
      App.closeModal();
      await this.loadPurchases();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },
};
