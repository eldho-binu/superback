/**
 * REST API Client for communicating with the Flask backend using JSON,
 * supporting both same-origin cookies and cross-origin Bearer tokens (for separate Vercel hosting).
 */
const API = {
  TOKEN_KEY: "supermarket_auth_token",

  getBaseUrl() {
    const raw = (window.APP_CONFIG && window.APP_CONFIG.API_BASE_URL) || "";
    return raw.trim().replace(/\/+$/, "");
  },

  buildUrl(path) {
    if (/^https?:\/\//i.test(path)) return path;
    return `${this.getBaseUrl()}${path}`;
  },

  getToken() {
    try {
      return localStorage.getItem(this.TOKEN_KEY) || "";
    } catch {
      return "";
    }
  },

  setToken(token) {
    try {
      if (token) {
        localStorage.setItem(this.TOKEN_KEY, token);
      } else {
        localStorage.removeItem(this.TOKEN_KEY);
      }
    } catch {
      // Ignore storage failures
    }
  },

  async request(path, options = {}) {
    const isCrossOrigin = Boolean(this.getBaseUrl());
    const config = {
      credentials: isCrossOrigin ? "omit" : "same-origin",
      headers: {},
      ...options,
    };

    const token = this.getToken();
    if (token) {
      config.headers["Authorization"] = `Bearer ${token}`;
    }

    if (config.body && !(config.body instanceof FormData)) {
      config.headers["Content-Type"] = "application/json";
      config.body = JSON.stringify(config.body);
    }

    const response = await fetch(this.buildUrl(path), config);
    const contentType = response.headers.get("content-type") || "";
    let data = null;

    if (contentType.includes("application/json")) {
      data = await response.json();
    } else {
      data = await response.text();
    }

    if (response.status === 401 && !path.startsWith("/api/auth/")) {
      this.setToken("");
      if (typeof App !== "undefined" && App.handleUnauthorized) {
        App.handleUnauthorized();
      }
      throw new Error((data && data.error) || "Please log in to continue.");
    }

    if (!response.ok) {
      const msg = (data && data.error) ? data.error : `Request failed (${response.status})`;
      throw new Error(msg);
    }
    return data;
  },

  async download(path, fallbackFilename = "download") {
    const headers = {};
    const token = this.getToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    const isCrossOrigin = Boolean(this.getBaseUrl());
    const response = await fetch(this.buildUrl(path), {
      method: "GET",
      credentials: isCrossOrigin ? "omit" : "same-origin",
      headers,
    });

    if (response.status === 401) {
      this.setToken("");
      if (typeof App !== "undefined" && App.handleUnauthorized) {
        App.handleUnauthorized();
      }
      throw new Error("Please log in to download this file.");
    }

    if (!response.ok) {
      let msg = `Download failed (${response.status})`;
      try {
        const errJson = await response.json();
        if (errJson && errJson.error) msg = errJson.error;
      } catch {
        // Ignore parse error
      }
      throw new Error(msg);
    }

    const disposition = response.headers.get("content-disposition") || "";
    const match = disposition.match(/filename=([^;]+)/i);
    const filename = match ? match[1].replace(/["']/g, "").trim() : fallbackFilename;

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },

  get(path) {
    return this.request(path, { method: "GET" });
  },

  post(path, body) {
    return this.request(path, { method: "POST", body });
  },

  put(path, body) {
    return this.request(path, { method: "PUT", body });
  },

  delete(path) {
    return this.request(path, { method: "DELETE" });
  },

  upload(path, formData) {
    return this.request(path, { method: "POST", body: formData });
  },
};
