App.pages.products = {
  products: [],
  categories: [],
  suppliers: [],

  async init(pendingAction) {
    const canEdit = App.hasRole("Owner", "Staff");
    document.getElementById("btn-add-product").style.display = canEdit ? "inline-flex" : "none";
    document.getElementById("btn-add-category").style.display = canEdit ? "inline-flex" : "none";

    document.getElementById("btn-add-product").onclick = () => this.openProductModal();
    document.getElementById("btn-add-category").onclick = () => this.openCategoryModal();

    document.getElementById("prod-search").oninput = () => this.loadProducts();
    document.getElementById("prod-cat-filter").onchange = () => this.loadProducts();
    document.getElementById("prod-stock-filter").onchange = () => this.loadProducts();

    await Promise.all([this.loadCategories(), this.loadSuppliers()]);
    await this.loadProducts();

    if (pendingAction && pendingAction.openAddModal && canEdit) {
      this.openProductModal();
    }
  },

  async loadCategories() {
    const res = await API.get("/api/categories");
    this.categories = res.categories || [];
    const sel = document.getElementById("prod-cat-filter");
    const current = sel.value;
    sel.innerHTML = `<option value="">All Categories</option>` +
      this.categories.map((c) => `<option value="${c.id}">${App.escapeHtml(c.name)}</option>`).join("");
    sel.value = current;
  },

  async loadSuppliers() {
    const res = await API.get("/api/suppliers");
    this.suppliers = res.suppliers || [];
  },

  async loadProducts() {
    try {
      const search = document.getElementById("prod-search").value.trim();
      const catId = document.getElementById("prod-cat-filter").value;
      const stockStatus = document.getElementById("prod-stock-filter").value;

      const params = new URLSearchParams();
      if (search) params.set("search", search);
      if (catId) params.set("category_id", catId);
      if (stockStatus) params.set("stock_status", stockStatus);

      const res = await API.get(`/api/products?${params.toString()}`);
      this.products = res.products || [];
      this.renderTable();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  renderTable() {
    const tbody = document.getElementById("products-table-body");
    if (!this.products.length) {
      tbody.innerHTML = `<tr><td colspan="9" class="empty-state">No products match your search.</td></tr>`;
      return;
    }

    tbody.innerHTML = this.products
      .map(
        (p) => `
        <tr>
          <td class="fw-bold">${App.escapeHtml(p.product_code)}</td>
          <td>
            <div class="fw-bold">${App.escapeHtml(p.name)}</div>
            ${p.barcode ? `<div class="text-muted">Barcode: ${App.escapeHtml(p.barcode)}</div>` : ""}
          </td>
          <td>${App.escapeHtml(p.category_name)}</td>
          <td class="text-right">${App.formatMoney(p.purchase_price)}</td>
          <td class="text-right fw-bold">${App.formatMoney(p.selling_price)}</td>
          <td class="text-right">${p.stock_quantity} ${App.escapeHtml(p.unit)}</td>
          <td>${App.statusBadge(p.stock_status)}</td>
          <td>${App.escapeHtml(p.supplier_name || "-")}</td>
          <td class="text-right">
            <div class="btn-group" style="justify-content:flex-end;">
              ${App.hasRole("Owner", "Staff") ? `<button class="btn btn-outline btn-sm" onclick="App.pages.products.openProductModal(${p.id})">Edit</button>` : ""}
              ${App.hasRole("Owner") ? `<button class="btn btn-danger btn-sm" onclick="App.pages.products.deleteProduct(${p.id})">Delete</button>` : ""}
            </div>
          </td>
        </tr>`
      )
      .join("");
  },

  openCategoryModal() {
    App.openModal({
      title: "Add New Category",
      size: "modal-sm",
      bodyHtml: `
        <form id="cat-form" class="stack" style="gap:14px;">
          <div class="form-group">
            <label class="form-label" for="cat-name">Category Name *</label>
            <input id="cat-name" class="form-control" type="text" required placeholder="e.g., Fruits & Vegetables" />
          </div>
          <div class="form-group">
            <label class="form-label" for="cat-desc">Description</label>
            <input id="cat-desc" class="form-control" type="text" placeholder="Optional description..." />
          </div>
        </form>
      `,
      footerHtml: `
        <button class="btn btn-secondary" onclick="App.closeModal()">Cancel</button>
        <button class="btn btn-primary" onclick="App.pages.products.saveCategory()">Save Category</button>
      `,
    });
  },

  async saveCategory() {
    const name = document.getElementById("cat-name").value.trim();
    const description = document.getElementById("cat-desc").value.trim();
    if (!name) {
      App.toast("Please enter a category name.", "error");
      return;
    }
    try {
      const res = await API.post("/api/categories", { name, description });
      App.toast(res.message);
      App.closeModal();
      await this.loadCategories();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  openProductModal(productId = null) {
    const product = productId ? this.products.find((p) => p.id === productId) : null;
    const units = ["piece", "kg", "litre", "packet", "bottle", "box", "dozen"];

    const catOptions = this.categories
      .map(
        (c) =>
          `<option value="${c.id}" ${product && product.category_id === c.id ? "selected" : ""}>${App.escapeHtml(c.name)}</option>`
      )
      .join("");

    const supOptions =
      `<option value="">-- Optional --</option>` +
      this.suppliers
        .map(
          (s) =>
            `<option value="${s.id}" ${product && product.supplier_id === s.id ? "selected" : ""}>${App.escapeHtml(s.name)}</option>`
        )
        .join("");

    const unitOptions = units
      .map((u) => `<option value="${u}" ${product && product.unit === u ? "selected" : ""}>${u}</option>`)
      .join("");

    App.openModal({
      title: product ? `Edit Product (${product.product_code})` : "Add New Product",
      bodyHtml: `
        <form id="product-form" class="form-grid">
          <div class="form-group full">
            <label class="form-label" for="pf-name">Product Name *</label>
            <input id="pf-name" class="form-control" type="text" required value="${product ? App.escapeHtml(product.name) : ""}" placeholder="e.g., Basmati Rice (1 kg)" />
          </div>
          <div class="form-group">
            <label class="form-label" for="pf-code">Product ID (Auto if blank)</label>
            <input id="pf-code" class="form-control" type="text" ${product ? "readonly" : ""} value="${product ? App.escapeHtml(product.product_code) : ""}" placeholder="e.g., PRD-025" />
          </div>
          <div class="form-group">
            <label class="form-label" for="pf-barcode">Barcode (Optional)</label>
            <input id="pf-barcode" class="form-control" type="text" value="${product ? App.escapeHtml(product.barcode) : ""}" placeholder="Scan or enter barcode" />
          </div>
          <div class="form-group">
            <label class="form-label" for="pf-category">Category *</label>
            <select id="pf-category" class="form-select">${catOptions}</select>
          </div>
          <div class="form-group">
            <label class="form-label" for="pf-supplier">Supplier</label>
            <select id="pf-supplier" class="form-select">${supOptions}</select>
          </div>
          <div class="form-group">
            <label class="form-label" for="pf-purchase-price">Purchase Price (₹) *</label>
            <input id="pf-purchase-price" class="form-control" type="number" min="0" step="0.01" required value="${product ? product.purchase_price : ""}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="pf-selling-price">Selling Price (₹) *</label>
            <input id="pf-selling-price" class="form-control" type="number" min="0.01" step="0.01" required value="${product ? product.selling_price : ""}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="pf-stock">Available Quantity *</label>
            <input id="pf-stock" class="form-control" type="number" min="0" step="0.001" required value="${product ? product.stock_quantity : "0"}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="pf-min-stock">Minimum Stock Level *</label>
            <input id="pf-min-stock" class="form-control" type="number" min="0" step="0.001" required value="${product ? product.min_stock_level : "5"}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="pf-unit">Unit *</label>
            <select id="pf-unit" class="form-select">${unitOptions}</select>
          </div>
        </form>
      `,
      footerHtml: `
        <button class="btn btn-secondary" onclick="App.closeModal()">Cancel</button>
        <button class="btn btn-primary" onclick="App.pages.products.saveProduct(${product ? product.id : "null"})">${product ? "Save Changes" : "Add Product"}</button>
      `,
    });
  },

  async saveProduct(productId) {
    const payload = {
      name: document.getElementById("pf-name").value.trim(),
      product_code: document.getElementById("pf-code").value.trim(),
      barcode: document.getElementById("pf-barcode").value.trim(),
      category_id: document.getElementById("pf-category").value,
      supplier_id: document.getElementById("pf-supplier").value || null,
      purchase_price: document.getElementById("pf-purchase-price").value,
      selling_price: document.getElementById("pf-selling-price").value,
      stock_quantity: document.getElementById("pf-stock").value,
      min_stock_level: document.getElementById("pf-min-stock").value,
      unit: document.getElementById("pf-unit").value,
      created_by: App.activeUser.full_name,
      updated_by: App.activeUser.full_name,
    };

    if (!payload.name) {
      App.toast("Product name is required.", "error");
      return;
    }
    if (Number(payload.purchase_price) < 0 || Number(payload.selling_price) <= 0) {
      App.toast("Please enter valid non-negative purchase price and positive selling price.", "error");
      return;
    }
    if (Number(payload.stock_quantity) < 0 || Number(payload.min_stock_level) < 0) {
      App.toast("Stock quantities cannot be negative.", "error");
      return;
    }

    try {
      const res = productId
        ? await API.put(`/api/products/${productId}`, payload)
        : await API.post("/api/products", payload);
      App.toast(res.message);
      App.closeModal();
      await this.loadProducts();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },

  async deleteProduct(productId) {
    const product = this.products.find((p) => p.id === productId);
    if (!product) return;

    const confirmed = await App.confirm({
      title: "Delete Product",
      message: `Are you sure you want to delete "${product.name}" (${product.product_code})?`,
      confirmText: "Yes, Delete",
      danger: true,
    });
    if (!confirmed) return;

    try {
      const res = await API.delete(`/api/products/${productId}`);
      App.toast(res.message);
      await this.loadProducts();
    } catch (err) {
      App.toast(err.message, "error");
    }
  },
};
