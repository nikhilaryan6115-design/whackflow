const fs = require("fs");
const path = require("path");

const srcDir = path.resolve(__dirname, "..", "public");
const distDir = path.resolve(__dirname, "..", "dist");

function copyRecursive(src, dst) {
  if (!fs.existsSync(dst)) {
    fs.mkdirSync(dst, { recursive: true });
  }
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    const s = path.join(src, entry.name);
    const d = path.join(dst, entry.name);
    if (entry.isDirectory()) {
      copyRecursive(s, d);
    } else {
      fs.copyFileSync(s, d);
    }
  }
}

copyRecursive(srcDir, distDir);
console.log("Copied Chrome extension assets into dist/");
