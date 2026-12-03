// Live Node.js Polyglot Probe executed inside public_html/demo-live-suite
const crypto = require("crypto");

const sampleInput = process.env.QUERY_STRING || "public_html-live-proof";
const digest = crypto.createHash("sha256").update(sampleInput).digest("hex").slice(0, 16);

process.stdout.write("Content-Type: application/json; charset=utf-8\r\n\r\n");
process.stdout.write(
  JSON.stringify(
    {
      ok: true,
      runtime: "Node.js Subprocess",
      node_version: process.version,
      platform: process.platform + "/" + process.arch,
      pid: process.pid,
      method: process.env.REQUEST_METHOD || "GET",
      sha256_sample: digest,
      server_time: new Date().toISOString(),
    },
    null,
    2
  )
);
