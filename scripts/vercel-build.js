const fs = require("fs");
const path = require("path");

const api = String(process.env.API_URL || process.env.VITE_API_URL || "").trim().replace(/\/$/, "");
if (!api.startsWith("https://")) {
  console.error("API_URL must be the public HTTPS address of the Railway backend.");
  process.exit(1);
}
const target = path.join(__dirname, "..", "public", "config.js");
fs.writeFileSync(target, "window.CAFE_API = " + JSON.stringify(api) + ";\n");
console.log("Wrote frontend API address.");
