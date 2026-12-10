App.pages.credit = {
  customers: [],

  async init(pendingAction) {
    document.getElementById("credit-receive-btn").onclick = () => this.openPaymentModal();
    document.getElementById("credit-search").oninput = () => this.loadSummary();

    await this.loadSummary();

    if (pendingAction && pendingAction.customerId) {
      this.openPaymentModal(pendingAction.customerId);
    } else if (pendingAction && pendingAction.openPaymentModal) {
      this.openPaymentModal();
    }
  },

  async loadSummary() {
    try {
      const search = document.getElementById("credit-search").value.trim();
      const params = new URLSearchParams();
      if (search) params.set("search", search);

      const res = await API.get(`/api/credit/summary?${params.toString()}`);
      this.customers = res.customers || [];

      document.getElementById("credit-total-amount").textContent = App.formatMoney(res.total_credit);
      document.getElementById("credit-customer-count").textContent = res.customers_count ?? 0;

      const custBody = document.getElementById("credit-customers-body");
      if (!this.customers.length) {
        custBody.innerHTML = `<tr><td colspan="6" class="empty-state">No customers currently owe credit.</td></tr>`;
      } else {
        custBody.innerHTML = this.customers
          .map(
            (c) => `
            <tr>
              <td class="fw-bold">${App.escapeHtml(c.customer_code)}</td>
              <td class="fw-bold">${App.escapeHtml(c.name)}</td>
              <td>${App.escapeHtml(c.phone)}</td>
              <td class="text-right">${App.formatMoney(c.total_purchases)}</td>
              <td class="text-right fw-bold" style="color:var(--error-text);">${App.formatMoney(c.credit_balance)}</td>
              <td class="text-right">
                <button class="btn btn-primary btn-sm" onclick="App.pages.credit.openPaymentModal(${c.id})">Receive Payment</button>
              </td>
            </tr>`
          )
          .join("");
      }

      const payBody = document.getElementById("credit-payments-body");
      if (!res.recent_payments.length) {
        payBody.innerHTML = `<tr><td colspan="5" class="empty-state">No credit payments recorded yet.</td></tr>`;
      } else {
        payBody.innerHTML = res.recent_payments
          .map(
            (p) => `
            <tr>
              <td class="fw-bold">${App.escapeHtml(p.transaction_code)}</td>
              <td>${App.escapeHtml(p.party_name)}</td>
              <td>${App.escapeHtml(App.formatDate(p.payment_date))}</td>
              <td>${App.escapeHtml(App.paymentMethodLabel(p.payment_method))}</td>
              <td class="text-right fw-bold" style="color:var(--success-text);">${App.formatMoney(p.amount)}</td>
            </tr>`
          )
          .join("");
      }

      const openSalesBody = document.getElementById("credit-open-sales-body");
      if (!res.open_credit_sales.length) {
        openSalesBody.innerHTML = `<tr><td colspan="5" class="empty-state">No unpaid credit invoices.</td></tr>`;
      } else {
        openSalesBody.innerHTML = res.open_credit_sales
          .map(
            (s) => `
            <tr>
              <td class="fw-bold">${App.escapeHtml(s.invoice_number)}</td>
              <td>${App.escapeHtml(s.customer_name)}</td>
              <td class="text-right">${App.formatMoney(s.total_amount)}</td>
              <td class="text-right fw-bold" style="color:var(--error-text);">${App.formatMoney(s.balance_due)}</td>
              <td class="text-right">
                <button class="btn btn-outline btn-sm" onclick="App.openInvoiceModal(${s.id})">Invoice</button>
              </td>
            </tr>`
          )
          .join("");
      }
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  async openPaymentModal(customerId = null) {
    // Load all customers in case payment is advance or selected freshly
    const allRes = await API.get("/api/customers");
    const allCustomers = allRes.customers || [];
    const options = allCustomers
      .map(
        (c) =>
          `<option value="${c.id}" data-balance="${c.credit_balance}" ${Number(customerId) === c.id ? "selected" : ""}>${App.escapeHtml(c.name)} — Due: ${App.formatMoney(c.credit_balance)}</option>`
      )
      .join("");

    App.openModal({
      title: "Receive Customer Credit Payment",
      size: "modal-sm",
      bodyHtml: `
        <div class="stack" style="gap:14px;">
          <div class="form-group">
            <label class="form-label" for="cp-customer">Select Customer *</label>
            <select id="cp-customer" class="form-select">${options}</select>
            <div id="cp-balance-note" class="help-text"></div>
          </div>
          <div class="form-group">
            <label class="form-label" for="cp-amount">Amount Received (₹) *</label>
            <input id="cp-amount" class="form-control" type="number" min="0.01" step="0.01" placeholder="Enter full or partial amount" />
          </div>
          <div class="form-group">
            <label class="form-label" for="cp-method">Payment Method</label>
            <select id="cp-method" class="form-select">
              <option value="cash">Cash</option>
              <option value="debit_card">Debit Card</option>
              <option value="upi">UPI</option>
              <option value="bank_transfer">Bank Transfer</option>
            </select>
          </div>
          <div class="form-group">
            <label class="form-label" for="cp-ref">Reference Number (Optional)</label>
            <input id="cp-ref" class="form-control" type="text" placeholder="POS / UPI / Bank ref" />
          </div>
          <label style="display:flex; align-items:center; gap:8px; cursor:pointer; font-size:15px;">
            <input id="cp-advance" type="checkbox" style="width:18px; height:18px;" />
            <span>Allow excess amount as customer advance</span>
          </label>
          <div class="form-group">
            <label class="form-label" for="cp-notes">Notes (Optional)</label>
            <input id="cp-notes" class="form-control" type="text" placeholder="Payment remark" />
          </div>
        </div>
      `,
      footerHtml: `
        <button class="btn btn-secondary" onclick="App.closeModal()">Cancel</button>
        <button class="btn btn-primary" onclick="App.pages.credit.submitPayment()">Record Payment</button>
      `,
    });

    const custSel = document.getElementById("cp-customer");
    const syncBalance = () => {
      const opt = custSel.options[custSel.selectedIndex];
      const bal = opt ? Number(opt.dataset.balance || 0) : 0;
      document.getElementById("cp-balance-note").textContent = `Current Outstanding Credit: ${App.formatMoney(bal)}`;
      if (bal > 0) document.getElementById("cp-amount").value = bal.toFixed(2);
    };
    custSel.onchange = syncBalance;
    syncBalance();
  },

  async submitPayment() {
    const payload = {
      customer_id: Number(document.getElementById("cp-customer").value),
      amount: document.getElementById("cp-amount").value,
      payment_method: document.getElementById("cp-method").value,
      reference_number: document.getElementById("cp-ref").value.trim(),
      allow_advance: document.getElementById("cp-advance").checked,
      notes: document.getElementById("cp-notes").value.trim(),
      recorded_by: App.activeUser.full_name || "Cashier",
    };

    if (!payload.customer_id || Number(payload.amount) <= 0) {
      App.toast("Please select a customer and enter a valid payment amount.", "error");
      return;
    }

    try {
      const res = await API.post("/api/credit/pay", payload);
      App.toast(res.message);
      App.closeModal();
      await this.loadSummary();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },
};
