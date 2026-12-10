/**
 * REST API Client for communicating with the Flask backend using JSON and session cookies.
 */
const API = {
  async request(path, options = {}) {
    const config = {
      credentials: "same-origin",
      headers: {},
      ...options,
    };

    if (config.body && !(config.body instanceof FormData)) {
      config.headers["Content-Type"] = "application/json";
      config.body = JSON.stringify(config.body);
    }

    const response = await fetch(path, config);
    const contentType = response.headers.get("content-type") || "";
    let data = null;

    if (contentType.includes("application/json")) {
      data = await response.json();
    } else {
      data = await response.text();
    }

    if (response.status === 401 && !path.startsWith("/api/auth/")) {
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
