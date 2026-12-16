const http = require("http");
const fs = require("fs");
const path = require("path");

const FRONTEND_DIR = path.resolve(__dirname);
const HOST = process.env.FRONTEND_HOST || "127.0.0.1";
const PORT = Number(process.env.FRONTEND_PORT || 3000);
const BACKEND_HOST = process.env.BACKEND_HOST || "127.0.0.1";
const BACKEND_PORT = Number(process.env.BACKEND_PORT || 8000);

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".svg": "image/svg+xml",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".ico": "image/x-icon",
};

function proxyToBackend(req, res) {
  const headers = { ...req.headers, host: `${BACKEND_HOST}:${BACKEND_PORT}` };
  const proxyReq = http.request(
    {
      hostname: BACKEND_HOST,
      port: BACKEND_PORT,
      path: req.url,
      method: req.method,
      headers,
    },
    (proxyRes) => {
      res.writeHead(proxyRes.statusCode || 502, proxyRes.headers);
      proxyRes.pipe(res, { end: true });
    }
  );
  proxyReq.on("error", (err) => {
    if (!res.headersSent) {
      res.writeHead(502, { "Content-Type": "application/json; charset=utf-8" });
    }
    res.end(
      JSON.stringify({
        detail: `Backend unreachable at http://${BACKEND_HOST}:${BACKEND_PORT} (${err.message})`,
      })
    );
  });
  req.pipe(proxyReq, { end: true });
}

function serveStatic(req, res) {
  const reqUrl = (req.url || "/").split("?")[0];
  let relPath = reqUrl;
  if (relPath === "/" || relPath === "") {
    relPath = "index.html";
  } else if (relPath === "/favicon.ico") {
    relPath = "favicon.svg";
  } else if (relPath.startsWith("/static/")) {
    relPath = relPath.slice("/static/".length);
  } else {
    relPath = relPath.replace(/^\/+/, "");
  }

  const targetPath = path.resolve(FRONTEND_DIR, relPath);
  if (!targetPath.startsWith(FRONTEND_DIR + path.sep) && targetPath !== path.join(FRONTEND_DIR, "index.html")) {
    res.writeHead(403);
    res.end("Forbidden");
    return;
  }

  fs.stat(targetPath, (err, stat) => {
    if (err || !stat.isFile()) {
      // SPA fallback to index.html for unknown non-API routes
      const fallback = path.join(FRONTEND_DIR, "index.html");
      fs.readFile(fallback, (fbErr, data) => {
        if (fbErr) {
          res.writeHead(404);
          res.end("Not found");
          return;
        }
        res.writeHead(200, { "Content-Type": MIME_TYPES[".html"] });
        res.end(data);
      });
      return;
    }
    const ext = path.extname(targetPath).toLowerCase();
    res.writeHead(200, { "Content-Type": MIME_TYPES[ext] || "application/octet-stream" });
    fs.createReadStream(targetPath).pipe(res);
  });
}

const server = http.createServer((req, res) => {
  const urlPath = (req.url || "/").split("?")[0];
  if (
    urlPath.startsWith("/api/") ||
    urlPath === "/health" ||
    urlPath === "/docs" ||
    urlPath === "/redoc" ||
    urlPath === "/openapi.json"
  ) {
    proxyToBackend(req, res);
    return;
  }
  serveStatic(req, res);
});

server.listen(PORT, HOST, () => {
  console.log(
    `ProofOps AI Frontend running at http://${HOST}:${PORT} (proxying API to http://${BACKEND_HOST}:${BACKEND_PORT})`
  );
});
