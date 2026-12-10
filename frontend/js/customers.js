App.pages.customers = {
  customers: [],

  async init() {
    document.getElementById("btn-add-customer").onclick = () => this.openCustomerModal();
    document.getElementById("cust-search").oninput = () => this.loadCustomers();
    document.getElementById("cust-credit-filter").onchange = () => this.loadCustomers();
    await this.loadCustomers();
  },

  async loadCustomers() {
    try {
      const search = document.getElementById("cust-search").value.trim();
      const hasCredit = document.getElementById("cust-credit-filter").value;
      const params = new URLSearchParams();
      if (search) params.set("search", search);
      if (hasCredit === "true") params.set("has_credit", "true");

      const res = await API.get(`/api/customers?${params.toString()}`);
      this.customers = res.customers || [];
      this.renderTable();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  renderTable() {
    const tbody = document.getElementById("customers-table-body");
    if (!this.customers.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="empty-state">No customers found.</td></tr>`;
      return;
    }

    tbody.innerHTML = this.customers
      .map(
        (c) => `
        <tr>
          <td class="fw-bold">${App.escapeHtml(c.customer_code)}</td>
          <td class="fw-bold">${App.escapeHtml(c.name)}</td>
          <td>${App.escapeHtml(c.phone)}</td>
          <td>${App.escapeHtml(c.address || "-")}</td>
          <td class="text-right">${App.formatMoney(c.total_purchases)}</td>
          <td class="text-right fw-bold" style="color:${c.credit_balance > 0 ? "var(--error-text)" : "var(--success-text)"};">
            ${App.formatMoney(c.credit_balance)}
          </td>
          <td class="text-right">
            <div class="btn-group" style="justify-content:flex-end;">
              <button class="btn btn-outline btn-sm" onclick="App.pages.customers.viewCustomerDetails(${c.id})">Details</button>
              <button class="btn btn-secondary btn-sm" onclick="App.pages.customers.openCustomerModal(${c.id})">Edit</button>
            </div>
          </td>
        </tr>`
      )
      .join("");
  },

  openCustomerModal(customerId = null) {
    const c = customerId ? this.customers.find((item) => item.id === customerId) : null;
    App.openModal({
      title: c ? `Edit Customer (${c.customer_code})` : "Add New Customer",
      size: "modal-sm",
      bodyHtml: `
        <div class="stack" style="gap:14px;">
          <div class="form-group">
            <label class="form-label" for="cf-name">Customer Name *</label>
            <input id="cf-name" class="form-control" type="text" value="${c ? App.escapeHtml(c.name) : ""}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="cf-phone">Phone Number *</label>
            <input id="cf-phone" class="form-control" type="text" value="${c ? App.escapeHtml(c.phone) : ""}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="cf-address">Address (Optional)</label>
            <textarea id="cf-address" class="form-control">${c ? App.escapeHtml(c.address) : ""}</textarea>
          </div>
        </div>
      `,
      footerHtml: `
        <button class="btn btn-secondary" onclick="App.closeModal()">Cancel</button>
        <button class="btn btn-primary" onclick="App.pages.customers.saveCustomer(${c ? c.id : "null"})">${c ? "Save Changes" : "Add Customer"}</button>
      `,
    });
  },

  async saveCustomer(customerId) {
    const payload = {
      name: document.getElementById("cf-name").value.trim(),
      phone: document.getElementById("cf-phone").value.trim(),
      address: document.getElementById("cf-address").value.trim(),
    };
    if (!payload.name || !payload.phone) {
      App.toast("Customer name and phone number are required.", "error");
      return;
    }

    try {
      const res = customerId
        ? await API.put(`/api/customers/${customerId}`, payload)
        : await API.post("/api/customers", payload);
      App.toast(res.message);
      App.closeModal();
      await this.loadCustomers();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  async viewCustomerDetails(customerId) {
    try {
      const res = await API.get(`/api/customers/${customerId}`);
      const c = res.customer;
      const salesRows = (res.sales || []).length
        ? res.sales
            .map(
              (s) => `
              <tr>
                <td class="fw-bold">${App.escapeHtml(s.invoice_number)}</td>
                <td>${App.escapeHtml(App.formatDateTime(s.sale_date))}</td>
                <td class="text-right">${App.formatMoney(s.total_amount)}</td>
                <td class="text-right">${App.formatMoney(s.balance_due)}</td>
                <td>${App.statusBadge(s.payment_status)}</td>
                <td class="text-right"><button class="btn btn-outline btn-sm" onclick="App.openInvoiceModal(${s.id})">View</button></td>
              </tr>`
            )
            .join("")
        : `<tr><td colspan="6" class="empty-state">No purchases yet.</td></tr>`;

      const payRows = (res.payments || []).length
        ? res.payments
            .map(
              (p) => `
              <tr>
                <td class="fw-bold">${App.escapeHtml(p.transaction_code)}</td>
                <td>${App.escapeHtml(App.formatDateTime(p.payment_date))}</td>
                <td>${App.escapeHtml(App.paymentMethodLabel(p.payment_method))}</td>
                <td class="text-right fw-bold">${App.formatMoney(p.amount)}</td>
              </tr>`
            )
            .join("")
        : `<tr><td colspan="4" class="empty-state">No payments recorded yet.</td></tr>`;

      App.openModal({
        title: `${c.name} (${c.customer_code})`,
        size: "modal-lg",
        bodyHtml: `
          <div class="stack" style="gap:18px;">
            <div class="stats-grid" style="margin-bottom:0;">
              <div class="stat-card stat-teal">
                <div class="stat-label">Phone</div>
                <div style="font-size:18px; font-weight:700;">${App.escapeHtml(c.phone)}</div>
              </div>
              <div class="stat-card stat-blue">
                <div class="stat-label">Total Purchases</div>
                <div style="font-size:22px; font-weight:700;">${App.formatMoney(c.total_purchases)}</div>
              </div>
              <div class="stat-card stat-red">
                <div class="stat-label">Outstanding Credit</div>
                <div style="font-size:22px; font-weight:700;">${App.formatMoney(c.credit_balance)}</div>
              </div>
            </div>

            <div>
              <h3 style="margin-bottom:8px;">Purchase History</h3>
              <div class="table-wrap">
                <table class="data-table">
                  <thead><tr><th>Invoice</th><th>Date</th><th class="text-right">Total</th><th class="text-right">Due</th><th>Status</th><th></th></tr></thead>
                  <tbody>${salesRows}</tbody>
                </table>
              </div>
            </div>

            <div>
              <h3 style="margin-bottom:8px;">Payment History</h3>
              <div class="table-wrap">
                <table class="data-table">
                  <thead><tr><th>Transaction ID</th><th>Date</th><th>Method</th><th class="text-right">Amount</th></tr></thead>
                  <tbody>${payRows}</tbody>
                </table>
              </div>
            </div>
          </div>
        `,
        footerHtml: `
          ${c.credit_balance > 0 ? `<button class="btn btn-primary" onclick="App.closeModal(); App.navigate('credit', { customerId: ${c.id} })">Receive Credit Payment</button>` : ""}
          <button class="btn btn-secondary" onclick="App.closeModal()">Close</button>
        `,
      });
    } catch (err) {
      App.toast(err.message, "error");
    }
  },
};
