const express = require("express");
const fs = require("fs");
const path = require("path");

const app = express();
const PORT = 3000;

// ---------------- Serve Frontend ----------------
app.use(express.static(path.join(__dirname, "public")));

// ---------------- Telemetry API ----------------
app.get("/api/telemetry", (req, res) => {
  fs.readFile("telemetry.json", "utf8", (err, data) => {
    if (err) {
      return res.status(503).json({
        error: "Telemetry not available yet",
      });
    }

    try {
      const parsed = JSON.parse(data);
      res.json(parsed);
    } catch (e) {
      res.status(500).json({
        error: "Telemetry corrupted",
      });
    }
  });
});

// ---------------- Health Check ----------------
app.get("/health", (req, res) => {
  res.json({ status: "ok" });
});

// ---------------- Start Server ----------------
app.listen(PORT, () => {
  console.log(`GreenStack backend running at http://localhost:${PORT}`);
});
