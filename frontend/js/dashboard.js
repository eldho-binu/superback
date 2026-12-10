App.pages.dashboard = {
  async init() {
    const newSaleBtn = document.getElementById("dash-btn-new-sale");
    const addProdBtn = document.getElementById("dash-btn-add-product");
    const recPayBtn = document.getElementById("dash-btn-receive-payment");

    newSaleBtn.style.display = App.isPageAllowed("billing") ? "inline-flex" : "none";
    addProdBtn.style.display = App.hasRole("Owner", "Staff") ? "inline-flex" : "none";
    recPayBtn.style.display = App.isPageAllowed("credit") ? "inline-flex" : "none";

    newSaleBtn.onclick = () => App.navigate("billing");
    addProdBtn.onclick = () => App.navigate("products", { openAddModal: true });
    recPayBtn.onclick = () => App.navigate("credit", { openPaymentModal: true });

    document.getElementById("dash-view-sales-btn").style.display = App.isPageAllowed("history") ? "inline-flex" : "none";
    document.getElementById("dash-view-purchases-btn").style.display = App.isPageAllowed("purchases") ? "inline-flex" : "none";

    document.getElementById("dash-view-sales-btn").onclick = () => App.navigate("history");
    document.getElementById("dash-view-inventory-btn").onclick = () => App.navigate("inventory");
    document.getElementById("dash-view-purchases-btn").onclick = () => App.navigate("purchases");

    await this.load();
  },

  async load() {
    try {
      const data = await API.get("/api/dashboard");
      const s = data.summary || {};

      document.getElementById("dash-today-sales").textContent = App.formatMoney(s.today_total_sales);
      document.getElementById("dash-today-bills").textContent = s.today_bills_count ?? 0;
      document.getElementById("dash-today-cash").textContent = App.formatMoney(s.today_cash_collection);
      document.getElementById("dash-total-products").textContent = s.total_products ?? 0;
      document.getElementById("dash-low-stock").textContent = s.low_stock_count ?? 0;
      document.getElementById("dash-out-stock-note").textContent =
        s.out_of_stock_count > 0
          ? `${s.out_of_stock_count} item(s) completely out of stock`
          : "Items at or below minimum stock";
      document.getElementById("dash-total-credit").textContent = App.formatMoney(s.total_customer_credit);

      const salesBody = document.getElementById("dash-recent-sales-body");
      if (!data.recent_sales.length) {
        salesBody.innerHTML = `<tr><td colspan="5" class="empty-state">No sales recorded yet.</td></tr>`;
      } else {
        salesBody.innerHTML = data.recent_sales
          .map(
            (sale) => `
            <tr>
              <td class="fw-bold">${App.escapeHtml(sale.invoice_number)}</td>
              <td>${App.escapeHtml(sale.customer_name)}</td>
              <td class="text-right fw-bold">${App.formatMoney(sale.total_amount)}</td>
              <td>${App.statusBadge(sale.payment_status)}</td>
              <td class="text-right">
                ${App.hasRole("Owner", "Cashier") ? `<button class="btn btn-outline btn-sm" onclick="App.openInvoiceModal(${sale.id})">Invoice</button>` : ""}
              </td>
            </tr>`
          )
          .join("");
      }

      const lowBody = document.getElementById("dash-low-stock-body");
      if (!data.low_stock_items.length) {
        lowBody.innerHTML = `<tr><td colspan="5" class="empty-state">All products have healthy stock levels.</td></tr>`;
      } else {
        lowBody.innerHTML = data.low_stock_items
          .map(
            (item) => `
            <tr>
              <td class="fw-bold">${App.escapeHtml(item.name)}</td>
              <td class="text-right">${item.stock_quantity} ${App.escapeHtml(item.unit)}</td>
              <td class="text-right">${item.min_stock_level}</td>
              <td>${App.statusBadge(item.stock_status)}</td>
              <td class="text-right">
                ${App.hasRole("Owner", "Staff") ? `<button class="btn btn-primary btn-sm" onclick="App.navigate('purchases', { restockProductId: ${item.id} })">Order</button>` : ""}
              </td>
            </tr>`
          )
          .join("");
      }

      const poBody = document.getElementById("dash-recent-purchases-body");
      if (!data.recent_purchases.length) {
        poBody.innerHTML = `<tr><td colspan="6" class="empty-state">No purchases recorded yet.</td></tr>`;
      } else {
        poBody.innerHTML = data.recent_purchases
          .map(
            (po) => `
            <tr>
              <td class="fw-bold">${App.escapeHtml(po.purchase_number)}</td>
              <td>${App.escapeHtml(po.supplier_name)}</td>
              <td>${App.escapeHtml(App.formatDate(po.purchase_date))}</td>
              <td class="text-right fw-bold">${App.formatMoney(po.total_amount)}</td>
              <td>${App.statusBadge(po.status)}</td>
              <td>${App.statusBadge(po.payment_status)}</td>
            </tr>`
          )
          .join("");
      }
    } catch (err) {
      App.toast(err.message, "error");
    }
  },
};
