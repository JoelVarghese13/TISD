const express = require("express");
const fs      = require("fs");
const path    = require("path");

const app  = express();
const PORT = 3000;

app.use(express.static(path.join(__dirname, "public")));

// Serve latest telemetry snapshot written by sensor.py
app.get("/api/telemetry", (req, res) => {
  fs.readFile("telemetry.json", "utf8", (err, data) => {
    if (err) return res.status(503).json({ error: "Telemetry not ready" });
    try {
      res.json(JSON.parse(data));
    } catch {
      res.status(500).json({ error: "Corrupt data" });
    }
  });
});

// Creates reset.flag on disk — sensor.py zeroes counters when it detects this file
app.post("/api/reset", (req, res) => {
  fs.writeFile("reset.flag", "1", () => {
    res.json({ status: "reset triggered" });
  });
});

app.listen(PORT, () => {
  console.log(`GreenStack server running at http://localhost:${PORT}`);
  console.log(`CPU: Intel Core i3-1115G4 | TDP: 15W | Carbon intensity: 716 g/kWh`);
});