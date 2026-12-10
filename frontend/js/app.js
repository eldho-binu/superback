/**
 * Core frontend application router, authentication session handler,
 * role-based navigation, UI utilities, confirmation dialog, and invoice printing.
 */
const App = {
  currentPage: "dashboard",
  settings: {},
  users: [],
  activeUser: null,
  pages: {},
  pendingAction: null,

  pageTitles: {
    dashboard: "Dashboard",
    products: "Products",
    billing: "Billing / New Sale",
    customers: "Customers",
    credit: "Credit Management",
    purchases: "Purchases",
    inventory: "Inventory / Stock",
    reports: "Sales Reports",
    history: "Transaction History",
    settings: "Settings",
  },

  async init() {
    this.bindShellEvents();
    this.bindLoginEvents();
    this.updateDateLabel();

    const authenticated = await this.checkSession();
    if (authenticated) {
      await this.enterApp();
    } else {
      this.showLoginScreen();
    }
  },

  hasRole(...roles) {
    return Boolean(this.activeUser && roles.includes(this.activeUser.role));
  },

  isPageAllowed(page) {
    if (!this.activeUser || !Array.isArray(this.activeUser.allowed_pages)) return false;
    return this.activeUser.allowed_pages.includes(page);
  },

  async checkSession() {
    try {
      const res = await API.get("/api/auth/me");
      this.activeUser = res.user;
      return true;
    } catch {
      this.activeUser = null;
      return false;
    }
  },

  showLoginScreen() {
    document.getElementById("app-shell").style.display = "none";
    document.getElementById("login-screen").style.display = "flex";
    document.getElementById("login-error-box").style.display = "none";
    document.getElementById("login-username").focus();
  },

  async enterApp() {
    document.getElementById("login-screen").style.display = "none";
    document.getElementById("app-shell").style.display = "flex";
    await this.loadSettings();
    this.applyRoleNavigation();

    const hashPage = window.location.hash.replace("#", "").trim();
    const initialPage = this.isPageAllowed(hashPage)
      ? hashPage
      : (this.activeUser.allowed_pages[0] || "dashboard");
    await this.navigate(initialPage);
  },

  handleUnauthorized() {
    API.setToken("");
    this.activeUser = null;
    this.closeModal();
    this.showLoginScreen();
  },

  fillDemoLogin(username, password) {
    document.getElementById("login-username").value = username;
    document.getElementById("login-password").value = password;
    document.getElementById("login-error-box").style.display = "none";
  },

  bindLoginEvents() {
    const form = document.getElementById("login-form");
    const pwInput = document.getElementById("login-password");
    const toggleBtn = document.getElementById("login-toggle-pw");
    const errBox = document.getElementById("login-error-box");

    toggleBtn.onclick = () => {
      const isPw = pwInput.type === "password";
      pwInput.type = isPw ? "text" : "password";
      toggleBtn.textContent = isPw ? "Hide" : "Show";
    };

    form.onsubmit = async (e) => {
      e.preventDefault();
      errBox.style.display = "none";
      const btn = document.getElementById("login-submit-btn");
      btn.disabled = true;
      btn.textContent = "Logging In...";

      try {
        const res = await API.post("/api/auth/login", {
          username: document.getElementById("login-username").value.trim(),
          password: pwInput.value,
        });
        if (res.token) API.setToken(res.token);
        this.activeUser = res.user;
        pwInput.value = "";
        this.toast(res.message || "Welcome!");
        await this.enterApp();
      } catch (err) {
        errBox.textContent = err.message;
        errBox.style.display = "block";
      } finally {
        btn.disabled = false;
        btn.textContent = "Log In";
      }
    };
  },

  updateDateLabel() {
    const el = document.getElementById("sidebar-date-label");
    if (el) {
      el.textContent = new Date().toLocaleDateString("en-IN", {
        weekday: "short",
        day: "numeric",
        month: "short",
        year: "numeric",
      });
    }
  },

  bindShellEvents() {
    document.querySelectorAll("#sidebar-nav .nav-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        this.navigate(btn.dataset.page);
        this.closeSidebar();
      });
    });

    document.getElementById("topbar-new-sale-btn").addEventListener("click", () => {
      this.navigate("billing");
    });

    document.getElementById("topbar-change-pw-btn").addEventListener("click", () => {
      this.openChangePasswordModal();
    });

    document.getElementById("topbar-logout-btn").addEventListener("click", () => {
      this.logout();
    });

    document.getElementById("menu-toggle").addEventListener("click", () => {
      document.getElementById("sidebar").classList.add("open");
      document.getElementById("sidebar-backdrop").classList.add("open");
    });

    document.getElementById("sidebar-backdrop").addEventListener("click", () => {
      this.closeSidebar();
    });

    document.getElementById("modal-close-btn").addEventListener("click", () => this.closeModal());
    document.getElementById("app-modal").addEventListener("click", (e) => {
      if (e.target.id === "app-modal") this.closeModal();
    });

    window.addEventListener("hashchange", () => {
      if (!this.activeUser) return;
      const page = window.location.hash.replace("#", "").trim();
      if (this.pageTitles[page] && page !== this.currentPage && this.isPageAllowed(page)) {
        this.navigate(page);
      }
    });
  },

  applyRoleNavigation() {
    document.querySelectorAll("#sidebar-nav .nav-item").forEach((btn) => {
      btn.style.display = this.isPageAllowed(btn.dataset.page) ? "flex" : "none";
    });
    const newSaleBtn = document.getElementById("topbar-new-sale-btn");
    newSaleBtn.style.display = this.isPageAllowed("billing") ? "inline-flex" : "none";
  },

  async logout() {
    const ok = await this.confirm({
      title: "Log Out",
      message: "Are you sure you want to log out?",
      confirmText: "Yes, Log Out",
    });
    if (!ok) return;

    try {
      await API.post("/api/auth/logout", {});
    } catch {
      // Ignore network errors on logout
    }
    API.setToken("");
    this.activeUser = null;
    window.location.hash = "";
    this.showLoginScreen();
    this.toast("Logged out successfully.");
  },

  openChangePasswordModal() {
    this.openModal({
      title: "Change My Password",
      size: "modal-sm",
      bodyHtml: `
        <div class="stack" style="gap:14px;">
          <div class="form-group">
            <label class="form-label" for="cpw-current">Current Password *</label>
            <input id="cpw-current" class="form-control" type="password" />
          </div>
          <div class="form-group">
            <label class="form-label" for="cpw-new">New Password (min 6 chars) *</label>
            <input id="cpw-new" class="form-control" type="password" />
          </div>
          <div class="form-group">
            <label class="form-label" for="cpw-confirm">Confirm New Password *</label>
            <input id="cpw-confirm" class="form-control" type="password" />
          </div>
        </div>
      `,
      footerHtml: `
        <button class="btn btn-secondary" onclick="App.closeModal()">Cancel</button>
        <button class="btn btn-primary" onclick="App.submitChangePassword()">Update Password</button>
      `,
    });
  },

  async submitChangePassword() {
    const current_password = document.getElementById("cpw-current").value;
    const new_password = document.getElementById("cpw-new").value;
    const confirm_pw = document.getElementById("cpw-confirm").value;

    if (!current_password || !new_password) {
      this.toast("Please fill in all password fields.", "error");
      return;
    }
    if (new_password !== confirm_pw) {
      this.toast("New password and confirmation do not match.", "error");
      return;
    }
    try {
      const res = await API.post("/api/auth/change-password", { current_password, new_password });
      this.toast(res.message);
      this.closeModal();
    } catch (err) {
      this.toast(err.message, "error");
    }
  },

  closeSidebar() {
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebar-backdrop").classList.remove("open");
  },

  async loadSettings() {
    try {
      const res = await API.get("/api/settings");
      this.settings = res.settings || {};
      this.users = res.users || [];
      if (this.settings.active_user) {
        this.activeUser = this.settings.active_user;
      }
      this.applySettingsToHeader();
    } catch (err) {
      console.error("Failed to load settings", err);
    }
  },

  applySettingsToHeader() {
    const storeName = this.settings.supermarket_name || "Annapurna Fresh Mart";
    document.getElementById("sidebar-store-name").textContent = storeName;
    document.getElementById("topbar-store-name").textContent = storeName;
    document.title = `${storeName} - Billing & Inventory`;

    if (this.activeUser) {
      const name = this.activeUser.full_name || "Staff";
      const role = this.activeUser.role || "Cashier";
      document.getElementById("user-display-name").textContent = name;
      document.getElementById("user-display-role").textContent = role;
      document.getElementById("user-avatar").textContent = name.charAt(0).toUpperCase();
    }
  },

  async navigate(page, pendingAction = null) {
    if (!this.isPageAllowed(page)) {
      page = (this.activeUser && this.activeUser.allowed_pages[0]) || "dashboard";
    }
    this.currentPage = page;
    this.pendingAction = pendingAction;
    window.location.hash = page;

    document.getElementById("page-title").textContent = this.pageTitles[page];
    document.querySelectorAll("#sidebar-nav .nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.page === page);
    });

    const container = document.getElementById("page-container");
    container.innerHTML = `<div class="card"><div class="empty-state">Loading ${this.escapeHtml(this.pageTitles[page])}...</div></div>`;

    try {
      const response = await fetch(`/pages/${page}.html`);
      if (!response.ok) throw new Error("Unable to load page template.");
      container.innerHTML = await response.text();

      const controller = this.pages[page];
      if (controller && typeof controller.init === "function") {
        await controller.init(pendingAction);
      }
    } catch (err) {
      container.innerHTML = `<div class="card"><div class="alert-banner alert-warning">${this.escapeHtml(err.message)}</div></div>`;
    }
  },

  formatMoney(amount) {
    const num = Number(amount || 0);
    const symbol = this.settings.currency_symbol || "₹";
    return `${symbol}${num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  },

  formatDateTime(iso) {
    if (!iso) return "-";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  },

  formatDate(iso) {
    if (!iso) return "-";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  },

  escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  },

  paymentMethodLabel(method) {
    const map = {
      cash: "Cash",
      debit_card: "Debit Card",
      credit: "Credit",
      split: "Split (Cash + Card)",
      upi: "UPI",
      bank_transfer: "Bank Transfer",
    };
    return map[method] || method || "-";
  },

  statusBadge(status) {
    const s = String(status || "").toLowerCase();
    if (s === "paid" || s === "in stock" || s === "received" || s === "active") {
      return `<span class="badge badge-success">${this.escapeHtml(status)}</span>`;
    }
    if (s === "partial" || s === "low stock" || s === "ordered") {
      return `<span class="badge badge-warning">${this.escapeHtml(status)}</span>`;
    }
    if (s === "unpaid" || s === "out of stock" || s === "inactive") {
      return `<span class="badge badge-error">${this.escapeHtml(status)}</span>`;
    }
    return `<span class="badge badge-neutral">${this.escapeHtml(status)}</span>`;
  },

  toast(message, type = "success") {
    const container = document.getElementById("toast-container");
    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    toast.innerHTML = `<span>${this.escapeHtml(message)}</span>`;
    container.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 4500);
  },

  openModal({ title, bodyHtml, footerHtml = "", size = "" }) {
    const modal = document.getElementById("app-modal");
    const box = document.getElementById("modal-box");
    box.className = `modal-box ${size}`;
    document.getElementById("modal-title").textContent = title;
    document.getElementById("modal-body").innerHTML = bodyHtml;
    const footer = document.getElementById("modal-footer");
    footer.innerHTML = footerHtml;
    footer.style.display = footerHtml ? "flex" : "none";
    modal.classList.add("open");
  },

  closeModal() {
    document.getElementById("app-modal").classList.remove("open");
  },

  confirm({ title = "Please Confirm", message, confirmText = "Confirm", danger = false }) {
    return new Promise((resolve) => {
      const modal = document.getElementById("confirm-modal");
      document.getElementById("confirm-title").textContent = title;
      document.getElementById("confirm-message").innerHTML = `<p style="font-size:17px;">${this.escapeHtml(message)}</p>`;

      const okBtn = document.getElementById("confirm-ok-btn");
      const cancelBtn = document.getElementById("confirm-cancel-btn");
      const closeBtn = document.getElementById("confirm-close-btn");

      okBtn.textContent = confirmText;
      okBtn.className = danger ? "btn btn-danger" : "btn btn-primary";

      const cleanup = (result) => {
        modal.classList.remove("open");
        okBtn.onclick = null;
        cancelBtn.onclick = null;
        closeBtn.onclick = null;
        resolve(result);
      };

      okBtn.onclick = () => cleanup(true);
      cancelBtn.onclick = () => cleanup(false);
      closeBtn.onclick = () => cleanup(false);
      modal.classList.add("open");
    });
  },

  async openInvoiceModal(saleId) {
    try {
      const res = await API.get(`/api/sales/${saleId}`);
      const sale = res.sale;
      const store = res.store || this.settings;

      const itemsRows = (sale.items || [])
        .map(
          (item, idx) => `
          <tr>
            <td>${idx + 1}</td>
            <td>${this.escapeHtml(item.product_name)}</td>
            <td class="text-right">${item.quantity} ${this.escapeHtml(item.unit)}</td>
            <td class="text-right">${this.formatMoney(item.unit_price)}</td>
            <td class="text-right fw-bold">${this.formatMoney(item.total_price)}</td>
          </tr>`
        )
        .join("");

      const bodyHtml = `
        <div class="invoice-sheet" id="printable-invoice">
          <div class="invoice-store-header">
            <div class="invoice-store-name">${this.escapeHtml(store.supermarket_name || "Annapurna Fresh Mart")}</div>
            <div>${this.escapeHtml(store.supermarket_address || "")}</div>
            <div>Phone: ${this.escapeHtml(store.supermarket_phone || "")} ${store.supermarket_gst ? `| GSTIN: ${this.escapeHtml(store.supermarket_gst)}` : ""}</div>
            <div style="margin-top:6px; font-weight:700; font-size:17px;">TAX INVOICE / CASH MEMO</div>
          </div>

          <div class="invoice-meta">
            <div><strong>Invoice No:</strong> ${this.escapeHtml(sale.invoice_number)}</div>
            <div class="text-right"><strong>Date:</strong> ${this.escapeHtml(this.formatDateTime(sale.sale_date))}</div>
            <div><strong>Customer:</strong> ${this.escapeHtml(sale.customer_name)} ${sale.customer_phone ? `(${this.escapeHtml(sale.customer_phone)})` : ""}</div>
            <div class="text-right"><strong>Cashier:</strong> ${this.escapeHtml(sale.cashier_name)}</div>
            <div><strong>Payment Mode:</strong> ${this.escapeHtml(this.paymentMethodLabel(sale.payment_method))}</div>
            <div class="text-right"><strong>Status:</strong> ${this.escapeHtml(sale.payment_status.toUpperCase())}</div>
          </div>

          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Item Description</th>
                  <th class="text-right">Qty</th>
                  <th class="text-right">Rate</th>
                  <th class="text-right">Amount</th>
                </tr>
              </thead>
              <tbody>${itemsRows}</tbody>
            </table>
          </div>

          <div style="max-width:340px; margin-left:auto; margin-top:16px;">
            <div class="summary-row"><span>Subtotal</span><span>${this.formatMoney(sale.subtotal)}</span></div>
            ${sale.discount_amount > 0 ? `<div class="summary-row"><span>Discount</span><span>- ${this.formatMoney(sale.discount_amount)}</span></div>` : ""}
            ${sale.tax_amount > 0 ? `<div class="summary-row"><span>Tax (${sale.tax_percent}%)</span><span>${this.formatMoney(sale.tax_amount)}</span></div>` : ""}
            <div class="summary-row summary-total"><span>Total Payable</span><span>${this.formatMoney(sale.total_amount)}</span></div>
            <div class="summary-row"><span>Amount Paid</span><span>${this.formatMoney(sale.amount_paid)}</span></div>
            ${sale.change_returned > 0 ? `<div class="summary-row"><span>Change Returned</span><span>${this.formatMoney(sale.change_returned)}</span></div>` : ""}
            ${sale.balance_due > 0 ? `<div class="summary-row" style="color:var(--error-text); font-weight:700;"><span>Remaining Credit</span><span>${this.formatMoney(sale.balance_due)}</span></div>` : ""}
          </div>

          <div style="text-align:center; margin-top:22px; padding-top:12px; border-top:1px dashed #CBD5E1; font-size:14px;">
            ${this.escapeHtml(store.receipt_footer || "Thank you for shopping with us!")}
          </div>
        </div>
      `;

      const footerHtml = `
        <button class="btn btn-secondary" onclick="App.closeModal()">Close</button>
        <button class="btn btn-primary" onclick="window.print()">Print Invoice / Receipt</button>
      `;

      this.openModal({
        title: `Invoice ${sale.invoice_number}`,
        bodyHtml,
        footerHtml,
        size: "modal-lg",
      });
    } catch (err) {
      this.toast(err.message, "error");
    }
  },
};

document.addEventListener("DOMContentLoaded", () => {
  App.init();
});
