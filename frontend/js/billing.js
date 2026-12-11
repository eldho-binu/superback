App.pages.billing = {
  allProducts: [],
  customers: [],
  cart: [],
  paymentMode: "cash",
  clientRequestId: null,
  submitting: false,

  async init() {
    this.cart = [];
    this.paymentMode = "cash";
    this.clientRequestId = this.newRequestId();
    this.submitting = false;

    await Promise.all([this.loadProducts(), this.loadCustomers()]);
    this.setupTaxField();
    this.bindEvents();
    this.renderSearchResults("");
    this.renderCart();
    this.renderPaymentFields();
    this.recalculate();
  },

  newRequestId() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return `req-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  },

  async loadProducts() {
    const res = await API.get("/api/products");
    this.allProducts = res.products || [];
  },

  async loadCustomers() {
    const res = await API.get("/api/customers");
    this.customers = res.customers || [];
    const sel = document.getElementById("bill-customer-select");
    const prev = sel.value;
    sel.innerHTML = `<option value="">Walk-in Customer</option>` +
      this.customers
        .map(
          (c) =>
            `<option value="${c.id}">${App.escapeHtml(c.name)} (${App.escapeHtml(c.phone)})${c.credit_balance > 0 ? ` — Credit: ${App.formatMoney(c.credit_balance)}` : ""}</option>`
        )
        .join("");
    sel.value = prev;
  },

  setupTaxField() {
    const taxEnabled = String(App.settings.tax_enabled || "false").toLowerCase() === "true";
    const defaultTax = Number(App.settings.default_tax_percent || 0);
    const taxInput = document.getElementById("bill-tax-percent");
    const taxGroup = document.getElementById("bill-tax-group");
    const taxRow = document.getElementById("bill-tax-row");

    if (taxEnabled) {
      taxInput.value = defaultTax;
      taxGroup.style.display = "flex";
      taxRow.style.display = "flex";
    } else {
      taxInput.value = 0;
      taxGroup.style.display = "none";
      taxRow.style.display = "none";
    }
  },

  bindEvents() {
    const searchInput = document.getElementById("bill-product-search");
    searchInput.oninput = () => this.renderSearchResults(searchInput.value);
    searchInput.onkeydown = (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        const q = searchInput.value.trim().toLowerCase();
        if (!q) return;
        const exact = this.allProducts.find(
          (p) => p.barcode.toLowerCase() === q || p.product_code.toLowerCase() === q
        );
        const matches = this.filterProducts(q);
        const target = exact || (matches.length === 1 ? matches[0] : null);
        if (target) {
          this.addToCart(target.id);
          searchInput.value = "";
          this.renderSearchResults("");
        }
      }
    };

    document.getElementById("bill-clear-search-btn").onclick = () => {
      searchInput.value = "";
      this.renderSearchResults("");
      searchInput.focus();
    };

    document.getElementById("bill-clear-cart-btn").onclick = async () => {
      if (!this.cart.length) return;
      const ok = await App.confirm({
        title: "Clear Billing Cart",
        message: "Remove all items from the current bill?",
        confirmText: "Yes, Clear Cart",
        danger: true,
      });
      if (ok) {
        this.cart = [];
        this.renderCart();
        this.recalculate();
      }
    };

    document.getElementById("bill-customer-select").onchange = () => {
      this.updateCustomerInfo();
      this.recalculate();
    };

    document.getElementById("bill-quick-customer-btn").onclick = () => this.openQuickCustomerModal();
    document.getElementById("bill-discount").oninput = () => this.recalculate();
    document.getElementById("bill-tax-percent").oninput = () => this.recalculate();

    document.querySelectorAll("#bill-payment-modes .payment-mode-btn").forEach((btn) => {
      btn.onclick = () => {
        this.paymentMode = btn.dataset.mode;
        document.querySelectorAll("#bill-payment-modes .payment-mode-btn").forEach((b) =>
          b.classList.toggle("active", b === btn)
        );
        this.renderPaymentFields();
        this.recalculate();
      };
    });

    document.getElementById("bill-submit-btn").onclick = () => this.submitSale();
  },

  filterProducts(query) {
    const q = (query || "").trim().toLowerCase();
    if (!q) return this.allProducts.slice(0, 12);
    return this.allProducts.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        p.product_code.toLowerCase().includes(q) ||
        (p.barcode && p.barcode.toLowerCase().includes(q))
    );
  },

  renderSearchResults(query) {
    const box = document.getElementById("bill-search-results");
    const matches = this.filterProducts(query).slice(0, 15);
    if (!matches.length) {
      box.innerHTML = `<div class="empty-state" style="padding:18px;">No matching products found.</div>`;
      return;
    }

    box.innerHTML = matches
      .map((p) => {
        const out = p.stock_quantity <= 0;
        return `
          <div class="search-result-row ${out ? "disabled" : ""}" onclick="${out ? "" : `App.pages.billing.addToCart(${p.id})`}">
            <div>
              <div class="fw-bold">${App.escapeHtml(p.name)}</div>
              <div class="text-muted">${App.escapeHtml(p.product_code)} | Stock: ${p.stock_quantity} ${App.escapeHtml(p.unit)}</div>
            </div>
            <div style="text-align:right;">
              <div class="fw-bold">${App.formatMoney(p.selling_price)}</div>
              <div>${out ? `<span class="badge badge-error">Out of Stock</span>` : `<span class="badge badge-success">+ Add</span>`}</div>
            </div>
          </div>`;
      })
      .join("");
  },

  addToCart(productId) {
    const product = this.allProducts.find((p) => p.id === productId);
    if (!product) return;
    if (product.stock_quantity <= 0) {
      App.toast(`'${product.name}' is out of stock.`, "error");
      return;
    }

    const existing = this.cart.find((c) => c.product_id === productId);
    if (existing) {
      if (existing.quantity + 1 > product.stock_quantity) {
        App.toast(`Only ${product.stock_quantity} ${product.unit} available for '${product.name}'.`, "warning");
        return;
      }
      existing.quantity = Number((existing.quantity + 1).toFixed(3));
    } else {
      this.cart.push({
        product_id: product.id,
        name: product.name,
        unit: product.unit,
        unit_price: product.selling_price,
        max_stock: product.stock_quantity,
        quantity: 1,
      });
    }
    this.renderCart();
    this.recalculate();
  },

  updateQty(productId, newQty) {
    const item = this.cart.find((c) => c.product_id === productId);
    if (!item) return;
    const qty = Number(newQty);
    if (Number.isNaN(qty) || qty <= 0) {
      this.removeFromCart(productId);
      return;
    }
    if (qty > item.max_stock) {
      App.toast(`Only ${item.max_stock} ${item.unit} available for '${item.name}'.`, "warning");
      item.quantity = item.max_stock;
    } else {
      item.quantity = Number(qty.toFixed(3));
    }
    this.renderCart();
    this.recalculate();
  },

  removeFromCart(productId) {
    this.cart = this.cart.filter((c) => c.product_id !== productId);
    this.renderCart();
    this.recalculate();
  },

  renderCart() {
    document.getElementById("bill-item-count").textContent = this.cart.length;
    const tbody = document.getElementById("bill-cart-body");
    if (!this.cart.length) {
      tbody.innerHTML = `<tr><td colspan="5" class="empty-state">Cart is empty. Select products above to start billing.</td></tr>`;
      return;
    }

    tbody.innerHTML = this.cart
      .map((item) => {
        const lineTotal = item.quantity * item.unit_price;
        return `
          <tr>
            <td>
              <div class="fw-bold">${App.escapeHtml(item.name)}</div>
              <div class="text-muted">Available: ${item.max_stock} ${App.escapeHtml(item.unit)}</div>
            </td>
            <td class="text-right">${App.formatMoney(item.unit_price)}</td>
            <td>
              <div style="display:flex; align-items:center; gap:6px;">
                <button type="button" class="btn btn-secondary btn-sm" style="min-width:34px; padding:4px 8px;" onclick="App.pages.billing.updateQty(${item.product_id}, ${Math.max(0, item.quantity - 1)})">-</button>
                <input type="number" class="form-control" style="min-height:38px; min-width:58px; padding:4px 8px; text-align:center;" min="0.001" step="any" value="${item.quantity}" onchange="App.pages.billing.updateQty(${item.product_id}, this.value)" />
                <button type="button" class="btn btn-secondary btn-sm" style="min-width:34px; padding:4px 8px;" onclick="App.pages.billing.updateQty(${item.product_id}, ${item.quantity + 1})">+</button>
              </div>
            </td>
            <td class="text-right fw-bold">${App.formatMoney(lineTotal)}</td>
            <td class="text-right">
              <button type="button" class="btn btn-danger btn-sm" onclick="App.pages.billing.removeFromCart(${item.product_id})">Remove</button>
            </td>
          </tr>`;
      })
      .join("");
  },

  updateCustomerInfo() {
    const cid = document.getElementById("bill-customer-select").value;
    const info = document.getElementById("bill-customer-credit-info");
    if (!cid) {
      info.textContent = "Walk-in Customer (Full payment required)";
      return;
    }
    const cust = this.customers.find((c) => String(c.id) === String(cid));
    if (cust) {
      info.textContent = `Current Credit Balance: ${App.formatMoney(cust.credit_balance)}`;
    }
  },

  getTotals() {
    const subtotal = this.cart.reduce((acc, item) => acc + item.quantity * item.unit_price, 0);
    const discount = Math.max(0, Number(document.getElementById("bill-discount").value || 0));
    const taxable = Math.max(0, subtotal - discount);
    const taxPercent = Math.max(0, Number(document.getElementById("bill-tax-percent").value || 0));
    const taxAmount = Number(((taxable * taxPercent) / 100).toFixed(2));
    const total = Number((taxable + taxAmount).toFixed(2));
    return { subtotal, discount, taxPercent, taxAmount, total };
  },

  renderPaymentFields() {
    const container = document.getElementById("bill-payment-fields");
    const { total } = this.getTotals();

    if (this.paymentMode === "cash") {
      container.innerHTML = `
        <div class="form-group">
          <label class="form-label" for="pay-cash-received">Cash Received (₹)</label>
          <input id="pay-cash-received" class="form-control" type="number" min="0" step="0.01" value="${total.toFixed(2)}" />
          <div class="btn-group" style="margin-top:6px;">
            <button type="button" class="btn btn-outline btn-sm" onclick="App.pages.billing.setCashExact()">Exact</button>
            <button type="button" class="btn btn-outline btn-sm" onclick="App.pages.billing.setCashPreset(100)">₹100</button>
            <button type="button" class="btn btn-outline btn-sm" onclick="App.pages.billing.setCashPreset(500)">₹500</button>
            <button type="button" class="btn btn-outline btn-sm" onclick="App.pages.billing.setCashPreset(2000)">₹2000</button>
          </div>
        </div>
      `;
      document.getElementById("pay-cash-received").oninput = () => this.recalculate(false);
    } else if (this.paymentMode === "debit_card") {
      container.innerHTML = `
        <div class="form-group">
          <label class="form-label" for="pay-card-amount">Debit Card Amount (₹)</label>
          <input id="pay-card-amount" class="form-control" type="number" min="0" step="0.01" value="${total.toFixed(2)}" readonly />
        </div>
        <div class="form-group">
          <label class="form-label" for="pay-card-ref">Transaction Reference Number (Optional)</label>
          <input id="pay-card-ref" class="form-control" type="text" placeholder="e.g., POS-884120 (Do not enter card number)" />
        </div>
      `;
    } else if (this.paymentMode === "credit") {
      container.innerHTML = `
        <div class="alert-banner alert-warning" style="margin-bottom:0;">
          Select a registered customer above. Any unpaid amount will be added to their credit balance.
        </div>
        <div class="form-group">
          <label class="form-label" for="pay-credit-upfront">Upfront Cash Paid Now (₹) — Optional</label>
          <input id="pay-credit-upfront" class="form-control" type="number" min="0" step="0.01" value="0" />
        </div>
      `;
      document.getElementById("pay-credit-upfront").oninput = () => this.recalculate(false);
    } else if (this.paymentMode === "split") {
      container.innerHTML = `
        <div class="form-grid">
          <div class="form-group">
            <label class="form-label" for="pay-split-cash">Cash Amount (₹)</label>
            <input id="pay-split-cash" class="form-control" type="number" min="0" step="0.01" value="${total.toFixed(2)}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="pay-split-card">Debit Card Amount (₹)</label>
            <input id="pay-split-card" class="form-control" type="number" min="0" step="0.01" value="0" />
          </div>
        </div>
        <div class="form-group">
          <label class="form-label" for="pay-card-ref">Card Reference Number (Optional)</label>
          <input id="pay-card-ref" class="form-control" type="text" placeholder="e.g., POS-884120" />
        </div>
      `;
      document.getElementById("pay-split-cash").oninput = () => this.recalculate(false);
      document.getElementById("pay-split-card").oninput = () => this.recalculate(false);
    }
  },

  setCashExact() {
    const el = document.getElementById("pay-cash-received");
    if (el) {
      el.value = this.getTotals().total.toFixed(2);
      this.recalculate(false);
    }
  },

  setCashPreset(amount) {
    const el = document.getElementById("pay-cash-received");
    if (el) {
      el.value = amount.toFixed(2);
      this.recalculate(false);
    }
  },

  recalculate(syncDefaultAmounts = true) {
    const { subtotal, discount, taxAmount, total } = this.getTotals();
    document.getElementById("bill-subtotal").textContent = App.formatMoney(subtotal);
    document.getElementById("bill-discount-display").textContent = App.formatMoney(discount);
    document.getElementById("bill-tax-display").textContent = App.formatMoney(taxAmount);
    document.getElementById("bill-total").textContent = App.formatMoney(total);

    if (syncDefaultAmounts) {
      const cashEl = document.getElementById("pay-cash-received");
      if (cashEl && this.paymentMode === "cash") cashEl.value = total.toFixed(2);
      const cardEl = document.getElementById("pay-card-amount");
      if (cardEl && this.paymentMode === "debit_card") cardEl.value = total.toFixed(2);
      const splitCash = document.getElementById("pay-split-cash");
      const splitCard = document.getElementById("pay-split-card");
      if (splitCash && splitCard && this.paymentMode === "split") {
        const cardVal = Number(splitCard.value || 0);
        splitCash.value = Math.max(0, total - cardVal).toFixed(2);
      }
    }

    let paid = 0;
    let change = 0;
    let balance = 0;

    if (this.paymentMode === "cash") {
      const cash = Number((document.getElementById("pay-cash-received") || {}).value || 0);
      paid = Math.min(total, cash);
      change = Math.max(0, cash - total);
      balance = Math.max(0, total - cash);
    } else if (this.paymentMode === "debit_card") {
      paid = total;
    } else if (this.paymentMode === "credit") {
      const upfront = Math.max(0, Number((document.getElementById("pay-credit-upfront") || {}).value || 0));
      paid = Math.min(total, upfront);
      change = Math.max(0, upfront - total);
      balance = Math.max(0, total - paid);
    } else if (this.paymentMode === "split") {
      const cash = Math.max(0, Number((document.getElementById("pay-split-cash") || {}).value || 0));
      const card = Math.max(0, Number((document.getElementById("pay-split-card") || {}).value || 0));
      const combined = cash + card;
      paid = Math.min(total, combined);
      change = Math.max(0, combined - total);
      balance = Math.max(0, total - paid);
    }

    document.getElementById("bill-paid-display").textContent = App.formatMoney(paid);

    const changeRow = document.getElementById("bill-change-row");
    changeRow.style.display = change > 0 ? "flex" : "none";
    document.getElementById("bill-change-display").textContent = App.formatMoney(change);

    const balanceRow = document.getElementById("bill-balance-row");
    balanceRow.style.display = balance > 0 ? "flex" : "none";
    document.getElementById("bill-balance-display").textContent = App.formatMoney(balance);
  },

  openQuickCustomerModal() {
    App.openModal({
      title: "Add New Customer",
      size: "modal-sm",
      bodyHtml: `
        <div class="stack" style="gap:12px;">
          <div class="form-group">
            <label class="form-label" for="qc-name">Customer Name *</label>
            <input id="qc-name" class="form-control" type="text" placeholder="Full name" />
          </div>
          <div class="form-group">
            <label class="form-label" for="qc-phone">Phone Number *</label>
            <input id="qc-phone" class="form-control" type="text" placeholder="10-digit mobile number" />
          </div>
          <div class="form-group">
            <label class="form-label" for="qc-address">Address (Optional)</label>
            <input id="qc-address" class="form-control" type="text" placeholder="Area / street" />
          </div>
        </div>
      `,
      footerHtml: `
        <button class="btn btn-secondary" onclick="App.closeModal()">Cancel</button>
        <button class="btn btn-primary" onclick="App.pages.billing.saveQuickCustomer()">Add &amp; Select</button>
      `,
    });
  },

  async saveQuickCustomer() {
    const name = document.getElementById("qc-name").value.trim();
    const phone = document.getElementById("qc-phone").value.trim();
    const address = document.getElementById("qc-address").value.trim();
    if (!name || !phone) {
      App.toast("Customer name and phone number are required.", "error");
      return;
    }
    try {
      const res = await API.post("/api/customers", { name, phone, address });
      App.toast(res.message);
      App.closeModal();
      await this.loadCustomers();
      document.getElementById("bill-customer-select").value = res.customer.id;
      this.updateCustomerInfo();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  async submitSale() {
    if (this.submitting) return;
    if (!this.cart.length) {
      App.toast("Please add at least one product to the cart.", "error");
      return;
    }

    const customerId = document.getElementById("bill-customer-select").value || null;
    if (this.paymentMode === "credit" && !customerId) {
      App.toast("Please select a registered customer for a credit sale.", "error");
      return;
    }

    const { discount, taxPercent, total } = this.getTotals();
    const payload = {
      client_request_id: this.clientRequestId,
      customer_id: customerId ? Number(customerId) : null,
      items: this.cart.map((c) => ({ product_id: c.product_id, quantity: c.quantity })),
      discount_amount: discount,
      tax_percent: taxPercent,
      payment_method: this.paymentMode,
      notes: document.getElementById("bill-notes").value.trim(),
      cashier_name: App.activeUser.full_name || "Cashier",
    };

    if (this.paymentMode === "cash") {
      payload.cash_received = Number((document.getElementById("pay-cash-received") || {}).value || 0);
      if (payload.cash_received < total) {
        App.toast("Cash received cannot be less than the payable amount.", "error");
        return;
      }
    } else if (this.paymentMode === "debit_card") {
      payload.card_amount = total;
      payload.reference_number = ((document.getElementById("pay-card-ref") || {}).value || "").trim();
    } else if (this.paymentMode === "credit") {
      payload.cash_received = Number((document.getElementById("pay-credit-upfront") || {}).value || 0);
    } else if (this.paymentMode === "split") {
      payload.cash_received = Number((document.getElementById("pay-split-cash") || {}).value || 0);
      payload.card_amount = Number((document.getElementById("pay-split-card") || {}).value || 0);
      payload.reference_number = ((document.getElementById("pay-card-ref") || {}).value || "").trim();
    }

    const confirmed = await App.confirm({
      title: "Confirm Bill",
      message: `Create bill for ${App.formatMoney(total)} via ${App.paymentMethodLabel(this.paymentMode)}?`,
      confirmText: "Yes, Create Bill",
    });
    if (!confirmed) return;

    this.submitting = true;
    const btn = document.getElementById("bill-submit-btn");
    btn.disabled = true;
    btn.textContent = "Creating Bill...";

    try {
      const res = await API.post("/api/sales", payload);
      App.toast(res.message);
      const createdSaleId = res.sale.id;

      // Reset cart for next customer
      this.cart = [];
      this.clientRequestId = this.newRequestId();
      document.getElementById("bill-discount").value = "0";
      document.getElementById("bill-notes").value = "";
      document.getElementById("bill-customer-select").value = "";
      this.updateCustomerInfo();
      await Promise.all([this.loadProducts(), this.loadCustomers()]);
      this.renderSearchResults(document.getElementById("bill-product-search").value);
      this.renderCart();
      this.renderPaymentFields();
      this.recalculate();

      await App.openInvoiceModal(createdSaleId);
    } catch (err) {
      App.toast(err.message, "error");
    } finally {
      this.submitting = false;
      btn.disabled = false;
      btn.textContent = "Create Bill & Generate Invoice";
    }
  },
};
