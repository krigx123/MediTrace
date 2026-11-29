// Renders every captured Component 4 execution (query + real output) as a terminal-style PNG.
// usage: node render_query_outputs.js ../../queries/component4/output/results.json ../figures/component4
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");
const [, , resultsPath, outDir] = process.argv;
const { results, generated_at } = JSON.parse(fs.readFileSync(resultsPath, "utf8"));
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1100, height: 400 }, deviceScaleFactor: 2 });
  for (const r of results) {
    const sql = r.lang === "sql";
    const prompt = sql ? "mysql&gt;" : "meditrace&gt;";
    const title = sql ? "MySQL 8.0 — meditrace (mysql client)" : "MongoDB 7 — mongosh meditrace";
    const q = esc(r.query).split("\n").map((l, i) => `<span class="p">${i === 0 ? prompt : " ".repeat(sql ? 5 : 9) + "-&gt;"}</span> ${l}`).join("\n");
    const isErr = /^ERROR \d+/m.test(r.output);
    const html = `<html><body style="margin:0;background:#fff"><div id="t" style="display:inline-block;min-width:900px;max-width:1080px;font-family:'DejaVu Sans Mono',Menlo,monospace;font-size:12.5px;border-radius:8px;overflow:hidden;border:1px solid #1f2937">
      <div style="background:#1f2937;color:#e5e7eb;padding:6px 10px;font-family:Helvetica,Arial;font-size:12px">
        <span style="color:#f87171">●</span> <span style="color:#fbbf24">●</span> <span style="color:#34d399">●</span>&nbsp;&nbsp;${title} · ${r.id} · executed ${generated_at.replace("T", " ")}</div>
      <pre style="margin:0;padding:12px 14px;background:#0b1220;color:#cbd5e1;white-space:pre-wrap;word-break:break-word">${q.replace(/<span class="p">/g, '<span style="color:#38bdf8">')}</pre>
      <pre style="margin:0;padding:10px 14px 14px;background:#0b1220;color:${isErr ? "#fca5a5" : "#a7f3d0"};white-space:pre;border-top:1px dashed #334155">${esc(r.output)}</pre></div></body></html>`;
    await page.setContent(html);
    const el = await page.$("#t");
    await el.screenshot({ path: path.join(outDir, `${r.id}.png`) });
  }
  await browser.close();
  console.log("rendered", results.length);
})();
