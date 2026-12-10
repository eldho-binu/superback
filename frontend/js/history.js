App.pages.history = {
  activeTab: "sales",

  async init() {
    this.activeTab = "sales";
    document.querySelectorAll("#history-tabs .tab-btn").forEach((btn) => {
      btn.onclick = () => {
        this.activeTab = btn.dataset.tab;
        document.querySelectorAll("#history-tabs .tab-btn").forEach((b) =>
          b.classList.toggle("active", b === btn)
        );
        this.loadTab();
      };
    });

    document.getElementById("hist-search").oninput = () => this.loadTab();
    document.getElementById("hist-start").onchange = () => this.loadTab();
    document.getElementById("hist-end").onchange = () => this.loadTab();
    document.getElementById("hist-clear-btn").onclick = () => {
      document.getElementById("hist-search").value = "";
      document.getElementById("hist-start").value = "";
      document.getElementById("hist-end").value = "";
      this.loadTab();
    };

    await this.loadTab();
  },

  async loadTab() {
    const search = document.getElementById("hist-search").value.trim();
    const start = document.getElementById("hist-start").value;
    const end = document.getElementById("hist-end").value;

    const params = new URLSearchParams();
    if (search) params.set("search", search);
    if (start) params.set("start_date", start);
    if (end) params.set("end_date", end);

    const container = document.getElementById("hist-table-container");
    try {
      if (this.activeTab === "sales") {
        const res = await API.get(`/api/sales?${params.toString()}`);
        const rows = res.sales || [];
        container.innerHTML = `
          <table class="data-table">
            <thead>
              <tr>
                <th>Invoice No.</th>
                <th>Customer</th>
                <th>Date &amp; Time</th>
                <th class="text-right">Total Bill</th>
                <th class="text-right">Paid</th>
                <th>Payment Method</th>
                <th>Status</th>
                <th class="text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              ${rows.length
                ? rows
                    .map(
                      (s) => `
                    <tr>
                      <td class="fw-bold">${App.escapeHtml(s.invoice_number)}</td>
                      <td>${App.escapeHtml(s.customer_name)}</td>
                      <td>${App.escapeHtml(App.formatDateTime(s.sale_date))}</td>
                      <td class="text-right fw-bold">${App.formatMoney(s.total_amount)}</td>
                      <td class="text-right">${App.formatMoney(s.amount_paid)}</td>
                      <td>${App.escapeHtml(App.paymentMethodLabel(s.payment_method))}</td>
                      <td>${App.statusBadge(s.payment_status)}</td>
                      <td class="text-right"><button class="btn btn-primary btn-sm" onclick="App.openInvoiceModal(${s.id})">Open / Print</button></td>
                    </tr>`
                    )
                    .join("")
                : `<tr><td colspan="8" class="empty-state">No sales history found.</td></tr>`}
            </tbody>
          </table>`;
      } else if (this.activeTab === "purchases") {
        const res = await API.get(`/api/purchases?${params.toString()}`);
        const rows = res.purchases || [];
        container.innerHTML = `
          <table class="data-table">
            <thead>
              <tr>
                <th>PO Number</th>
                <th>Supplier</th>
                <th>Date</th>
                <th class="text-right">Total Amount</th>
                <th class="text-right">Paid</th>
                <th>Goods Status</th>
                <th>Payment Status</th>
              </tr>
            </thead>
            <tbody>
              ${rows.length
                ? rows
                    .map(
                      (p) => `
                    <tr>
                      <td class="fw-bold">${App.escapeHtml(p.purchase_number)}</td>
                      <td>${App.escapeHtml(p.supplier_name)}</td>
                      <td>${App.escapeHtml(App.formatDate(p.purchase_date))}</td>
                      <td class="text-right fw-bold">${App.formatMoney(p.total_amount)}</td>
                      <td class="text-right">${App.formatMoney(p.amount_paid)}</td>
                      <td>${App.statusBadge(p.status)}</td>
                      <td>${App.statusBadge(p.payment_status)}</td>
                    </tr>`
                    )
                    .join("")
                : `<tr><td colspan="7" class="empty-state">No purchase history found.</td></tr>`}
            </tbody>
          </table>`;
      } else {
        const res = await API.get(`/api/payments?${params.toString()}`);
        const rows = res.payments || [];
        container.innerHTML = `
          <table class="data-table">
            <thead>
              <tr>
                <th>Transaction ID</th>
                <th>Party (Customer / Supplier)</th>
                <th>Type</th>
                <th>Date &amp; Time</th>
                <th>Method</th>
                <th>Reference</th>
                <th class="text-right">Amount</th>
                <th class="text-right">Receipt</th>
              </tr>
            </thead>
            <tbody>
              ${rows.length
                ? rows
                    .map(
                      (p) => `
                    <tr>
                      <td class="fw-bold">${App.escapeHtml(p.transaction_code)}</td>
                      <td>${App.escapeHtml(p.party_name || "-")}</td>
                      <td><span class="badge ${p.payment_direction === "incoming" ? "badge-success" : "badge-warning"}">${App.escapeHtml(p.payment_type.replace(/_/g, " "))}</span></td>
                      <td>${App.escapeHtml(App.formatDateTime(p.payment_date))}</td>
                      <td>${App.escapeHtml(App.paymentMethodLabel(p.payment_method))}</td>
                      <td>${App.escapeHtml(p.reference_number || "-")}</td>
                      <td class="text-right fw-bold">${App.formatMoney(p.amount)}</td>
                      <td class="text-right">
                        ${p.sale_id ? `<button class="btn btn-outline btn-sm" onclick="App.openInvoiceModal(${p.sale_id})">Invoice</button>` : "-"}
                      </td>
                    </tr>`
                    )
                    .join("")
                : `<tr><td colspan="8" class="empty-state">No payment history found.</td></tr>`}
            </tbody>
          </table>`;
      }
    } catch (err) {
      App.toast(err.message, "error");
    }
  },
};
