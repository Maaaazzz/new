const API_PREFIX = "/api/v1";

class ProofOpsApi {
  constructor() {
    this.baseUrl = (localStorage.getItem("poa_api_base_url") || "").replace(/\/+$/, "");
    this.accessToken = localStorage.getItem("poa_access_token") || "";
    this.refreshToken = localStorage.getItem("poa_refresh_token") || "";
  }

  setBaseUrl(url) {
    this.baseUrl = (url || "").trim().replace(/\/+$/, "");
    if (this.baseUrl) localStorage.setItem("poa_api_base_url", this.baseUrl);
    else localStorage.removeItem("poa_api_base_url");
  }

  setTokens(access, refresh) {
    this.accessToken = access || "";
    this.refreshToken = refresh || "";
    if (this.accessToken) localStorage.setItem("poa_access_token", this.accessToken);
    else localStorage.removeItem("poa_access_token");
    if (this.refreshToken) localStorage.setItem("poa_refresh_token", this.refreshToken);
    else localStorage.removeItem("poa_refresh_token");
  }

  _buildUrl(path) {
    const rel = path.startsWith("/api/") || path === "/health" ? path : `${API_PREFIX}${path}`;
    return this.baseUrl ? `${this.baseUrl}${rel}` : rel;
  }

  async _tryRefresh() {
    if (!this.refreshToken) return false;
    try {
      const resp = await fetch(this._buildUrl("/auth/refresh"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: this.refreshToken }),
      });
      if (!resp.ok) return false;
      const data = await resp.json();
      this.setTokens(data.access_token, data.refresh_token);
      return true;
    } catch {
      return false;
    }
  }

  async request(path, opts = {}) {
    const headers = { ...(opts.headers || {}) };
    if (!(opts.body instanceof FormData) && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    if (this.accessToken) headers["Authorization"] = `Bearer ${this.accessToken}`;
    const url = this._buildUrl(path);
    let resp = await fetch(url, { ...opts, headers });
    if (resp.status === 401 && await this._tryRefresh()) {
      headers["Authorization"] = `Bearer ${this.accessToken}`;
      resp = await fetch(url, { ...opts, headers });
    }
    if (!resp.ok) {
      let msg = `HTTP ${resp.status}`;
      try {
        const j = await resp.json();
        msg = j.detail || msg;
      } catch {}
      throw new Error(msg);
    }
    const ct = resp.headers.get("content-type") || "";
    if (ct.includes("application/json")) return resp.json();
    return resp;
  }

  get(path) { return this.request(path, { method: "GET" }); }
  post(path, body) {
    return this.request(path, {
      method: "POST",
      body: body instanceof FormData ? body : (body !== undefined ? JSON.stringify(body) : undefined),
    });
  }
  put(path, body) {
    return this.request(path, {
      method: "PUT",
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  }

  async fetchBlobUrl(url) {
    const resp = await this.request(url, { method: "GET", headers: {} });
    const blob = await resp.blob();
    return URL.createObjectURL(blob);
  }
}

window.api = new ProofOpsApi();
