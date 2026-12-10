App.pages.settings = {
  users: [],

  async init() {
    await this.load();

    document.getElementById("settings-form").onsubmit = async (e) => {
      e.preventDefault();
      await this.saveSettings();
    };
    document.getElementById("btn-add-staff").onclick = () => this.openAddStaffModal();
    document.getElementById("btn-download-backup").onclick = () => this.downloadBackup();
    document.getElementById("btn-restore-db").onclick = () => this.restoreDatabase();
  },

  async load() {
    try {
      const res = await API.get("/api/settings");
      const s = res.settings || {};
      this.users = res.users || [];

      App.settings = s;
      App.users = this.users;
      if (s.active_user) App.activeUser = s.active_user;
      App.applySettingsToHeader();

      document.getElementById("set-store-name").value = s.supermarket_name || "";
      document.getElementById("set-store-phone").value = s.supermarket_phone || "";
      document.getElementById("set-store-address").value = s.supermarket_address || "";
      document.getElementById("set-store-gst").value = s.supermarket_gst || "";
      document.getElementById("set-currency").value = s.currency_symbol || "₹";
      document.getElementById("set-tax-enabled").value = String(s.tax_enabled || "false");
      document.getElementById("set-tax-percent").value = s.default_tax_percent || "0";
      document.getElementById("set-receipt-footer").value = s.receipt_footer || "";

      document.getElementById("staff-table-body").innerHTML = this.users
        .map(
          (u) => `
          <tr>
            <td class="fw-bold">${App.escapeHtml(u.full_name)}</td>
            <td>${App.escapeHtml(u.username)}</td>
            <td><span class="badge badge-info">${App.escapeHtml(u.role)}</span></td>
            <td>${App.statusBadge(u.is_active ? "Active" : "Inactive")}</td>
            <td class="text-right">
              <div class="btn-group" style="justify-content:flex-end;">
                <button class="btn btn-outline btn-sm" onclick="App.pages.settings.openEditUserModal(${u.id})">Edit</button>
                <button class="btn btn-secondary btn-sm" onclick="App.pages.settings.openResetPasswordModal(${u.id})">Reset PW</button>
              </div>
            </td>
          </tr>`
        )
        .join("");
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  async saveSettings() {
    const payload = {
      supermarket_name: document.getElementById("set-store-name").value.trim(),
      supermarket_phone: document.getElementById("set-store-phone").value.trim(),
      supermarket_address: document.getElementById("set-store-address").value.trim(),
      supermarket_gst: document.getElementById("set-store-gst").value.trim(),
      currency_symbol: document.getElementById("set-currency").value.trim() || "₹",
      tax_enabled: document.getElementById("set-tax-enabled").value,
      default_tax_percent: document.getElementById("set-tax-percent").value || "0",
      receipt_footer: document.getElementById("set-receipt-footer").value.trim(),
    };
    try {
      const res = await API.put("/api/settings", payload);
      App.toast(res.message);
      await this.load();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  openAddStaffModal() {
    App.openModal({
      title: "Add Staff Login Account",
      size: "modal-sm",
      bodyHtml: `
        <div class="stack" style="gap:14px;">
          <div class="form-group">
            <label class="form-label" for="st-name">Full Name *</label>
            <input id="st-name" class="form-control" type="text" placeholder="e.g., Anita Verma" />
          </div>
          <div class="form-group">
            <label class="form-label" for="st-username">Username *</label>
            <input id="st-username" class="form-control" type="text" placeholder="e.g., anita" />
          </div>
          <div class="form-group">
            <label class="form-label" for="st-password">Password (min 6 chars) *</label>
            <input id="st-password" class="form-control" type="password" placeholder="Enter initial password" />
          </div>
          <div class="form-group">
            <label class="form-label" for="st-role">Role</label>
            <select id="st-role" class="form-select">
              <option value="Cashier">Cashier (Billing, Customers, Credit, History)</option>
              <option value="Staff">Staff (Products, Purchases, Inventory)</option>
              <option value="Owner">Owner (Full Access)</option>
            </select>
          </div>
        </div>
      `,
      footerHtml: `
        <button class="btn btn-secondary" onclick="App.closeModal()">Cancel</button>
        <button class="btn btn-primary" onclick="App.pages.settings.saveStaff()">Create Account</button>
      `,
    });
  },

  async saveStaff() {
    const full_name = document.getElementById("st-name").value.trim();
    const username = document.getElementById("st-username").value.trim();
    const password = document.getElementById("st-password").value;
    const role = document.getElementById("st-role").value;

    if (!full_name || !username || !password) {
      App.toast("Name, username, and password are required.", "error");
      return;
    }
    try {
      const res = await API.post("/api/users", { full_name, username, password, role });
      App.toast(res.message);
      App.closeModal();
      await this.load();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  openEditUserModal(userId) {
    const u = this.users.find((item) => item.id === userId);
    if (!u) return;

    App.openModal({
      title: `Edit Staff (${u.username})`,
      size: "modal-sm",
      bodyHtml: `
        <div class="stack" style="gap:14px;">
          <div class="form-group">
            <label class="form-label" for="eu-name">Full Name *</label>
            <input id="eu-name" class="form-control" type="text" value="${App.escapeHtml(u.full_name)}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="eu-role">Role</label>
            <select id="eu-role" class="form-select">
              <option value="Owner" ${u.role === "Owner" ? "selected" : ""}>Owner</option>
              <option value="Cashier" ${u.role === "Cashier" ? "selected" : ""}>Cashier</option>
              <option value="Staff" ${u.role === "Staff" ? "selected" : ""}>Staff</option>
            </select>
          </div>
          <div class="form-group">
            <label class="form-label" for="eu-active">Account Status</label>
            <select id="eu-active" class="form-select">
              <option value="true" ${u.is_active ? "selected" : ""}>Active</option>
              <option value="false" ${!u.is_active ? "selected" : ""}>Inactive (Disabled)</option>
            </select>
          </div>
        </div>
      `,
      footerHtml: `
        <button class="btn btn-secondary" onclick="App.closeModal()">Cancel</button>
        <button class="btn btn-primary" onclick="App.pages.settings.saveEditUser(${u.id})">Save Changes</button>
      `,
    });
  },

  async saveEditUser(userId) {
    try {
      const res = await API.put(`/api/users/${userId}`, {
        full_name: document.getElementById("eu-name").value.trim(),
        role: document.getElementById("eu-role").value,
        is_active: document.getElementById("eu-active").value === "true",
      });
      App.toast(res.message);
      App.closeModal();
      await this.load();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  openResetPasswordModal(userId) {
    const u = this.users.find((item) => item.id === userId);
    if (!u) return;

    App.openModal({
      title: `Reset Password — ${u.full_name}`,
      size: "modal-sm",
      bodyHtml: `
        <div class="form-group">
          <label class="form-label" for="rpw-new">New Password (min 6 chars) *</label>
          <input id="rpw-new" class="form-control" type="password" placeholder="Enter new password" />
        </div>
      `,
      footerHtml: `
        <button class="btn btn-secondary" onclick="App.closeModal()">Cancel</button>
        <button class="btn btn-primary" onclick="App.pages.settings.submitResetPassword(${u.id})">Reset Password</button>
      `,
    });
  },

  async submitResetPassword(userId) {
    const new_password = document.getElementById("rpw-new").value;
    if (new_password.length < 6) {
      App.toast("Password must be at least 6 characters long.", "error");
      return;
    }
    try {
      const res = await API.post(`/api/users/${userId}/reset-password`, { new_password });
      App.toast(res.message);
      App.closeModal();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  async downloadBackup() {
    try {
      await API.download("/api/backup", "supermarket_mongo_backup.json");
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  async restoreDatabase() {
    const input = document.getElementById("restore-file-input");
    if (!input.files || !input.files.length) {
      App.toast("Please choose a .json backup file first.", "error");
      return;
    }
    const confirmed = await App.confirm({
      title: "Restore MongoDB Backup",
      message: "Restoring a backup will replace all current store collections with the backup file. Continue?",
      confirmText: "Yes, Restore Backup",
      danger: true,
    });
    if (!confirmed) return;

    const formData = new FormData();
    formData.append("file", input.files[0]);
    try {
      const res = await API.upload("/api/restore", formData);
      App.toast(res.message);
      input.value = "";
      await this.load();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },
};
