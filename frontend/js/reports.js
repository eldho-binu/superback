App.pages.reports = {
  currentPeriod: "today",
  salesChart: null,
  paymentChart: null,

  async init() {
    this.currentPeriod = "today";
    const todayStr = new Date().toISOString().slice(0, 10);
    document.getElementById("rep-start-date").value = todayStr;
    document.getElementById("rep-end-date").value = todayStr;

    document.querySelectorAll("#rep-period-tabs .tab-btn").forEach((btn) => {
      btn.onclick = () => {
        this.currentPeriod = btn.dataset.period;
        document.querySelectorAll("#rep-period-tabs .tab-btn").forEach((b) =>
          b.classList.toggle("active", b === btn)
        );
        const customBox = document.getElementById("rep-custom-range");
        customBox.style.display = this.currentPeriod === "custom" ? "flex" : "none";
        if (this.currentPeriod !== "custom") {
          this.loadReport();
        }
      };
    });

    document.getElementById("rep-apply-custom-btn").onclick = () => this.loadReport();
    document.getElementById("rep-export-btn").onclick = () => this.exportCsv();
    document.getElementById("rep-print-btn").onclick = () => window.print();

    await this.loadReport();
  },

  buildQueryString() {
    const params = new URLSearchParams();
    params.set("period", this.currentPeriod);
    if (this.currentPeriod === "custom") {
      params.set("start_date", document.getElementById("rep-start-date").value);
      params.set("end_date", document.getElementById("rep-end-date").value);
    }
    return params.toString();
  },

  async exportCsv() {
    try {
      await API.download(`/api/reports/sales/export?${this.buildQueryString()}`, "sales_report.csv");
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  async loadReport() {
    try {
      const data = await API.get(`/api/reports/sales?${this.buildQueryString()}`);
      const s = data.summary || {};

      document.getElementById("rep-date-range-label").textContent =
        `Showing transactions from ${App.formatDate(data.start_date)} to ${App.formatDate(data.end_date)}`;

      document.getElementById("rep-total-sales").textContent = App.formatMoney(s.total_sales_amount);
      document.getElementById("rep-total-bills").textContent = s.total_bills ?? 0;
      document.getElementById("rep-cash").textContent = App.formatMoney(s.cash_collections);
      document.getElementById("rep-card").textContent = App.formatMoney(s.debit_card_collections);
      document.getElementById("rep-credit-sales").textContent = App.formatMoney(s.credit_sales_amount);
      document.getElementById("rep-outstanding-credit").textContent = App.formatMoney(s.outstanding_customer_credit);

      this.renderCharts(data);
      this.renderBestSelling(data.best_selling_products || []);
      this.renderBills(data.sales || []);
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  renderCharts(data) {
    if (typeof Chart === "undefined") return;

    const daily = data.daily_breakdown || [];
    const salesCanvas = document.getElementById("rep-sales-chart");
    if (this.salesChart) this.salesChart.destroy();
    this.salesChart = new Chart(salesCanvas, {
      type: "bar",
      data: {
        labels: daily.map((d) => d.label),
        datasets: [
          {
            label: "Sales (₹)",
            data: daily.map((d) => d.sales_amount),
            backgroundColor: "#16B8A6",
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true } },
      },
    });

    const s = data.summary || {};
    const payCanvas = document.getElementById("rep-payment-chart");
    if (this.paymentChart) this.paymentChart.destroy();
    this.paymentChart = new Chart(payCanvas, {
      type: "doughnut",
      data: {
        labels: ["Cash Collected", "Debit Card Collected", "Credit Pending"],
        datasets: [
          {
            data: [s.cash_collections || 0, s.debit_card_collections || 0, s.credit_sales_amount || 0],
            backgroundColor: ["#16B8A6", "#2563EB", "#E58500"],
            borderWidth: 1,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
      },
    });
  },

  renderBestSelling(items) {
    const tbody = document.getElementById("rep-best-selling-body");
    if (!items.length) {
      tbody.innerHTML = `<tr><td colspan="3" class="empty-state">No product sales in this period.</td></tr>`;
      return;
    }
    tbody.innerHTML = items
      .map(
        (item) => `
        <tr>
          <td class="fw-bold">${App.escapeHtml(item.product_name)}</td>
          <td class="text-right">${item.total_quantity} ${App.escapeHtml(item.unit)}</td>
          <td class="text-right fw-bold">${App.formatMoney(item.total_revenue)}</td>
        </tr>`
      )
      .join("");
  },

  renderBills(sales) {
    const tbody = document.getElementById("rep-bills-body");
    if (!sales.length) {
      tbody.innerHTML = `<tr><td colspan="5" class="empty-state">No bills found in this period.</td></tr>`;
      return;
    }
    tbody.innerHTML = sales
      .map(
        (s) => `
        <tr>
          <td class="fw-bold">${App.escapeHtml(s.invoice_number)}</td>
          <td>${App.escapeHtml(s.customer_name)}</td>
          <td class="text-right fw-bold">${App.formatMoney(s.total_amount)}</td>
          <td>${App.statusBadge(s.payment_status)}</td>
          <td class="text-right"><button class="btn btn-outline btn-sm" onclick="App.openInvoiceModal(${s.id})">Invoice</button></td>
        </tr>`
      )
      .join("");
  },
};
