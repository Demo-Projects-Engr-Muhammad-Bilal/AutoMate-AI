const puppeteer = require("puppeteer-core");
const OUT = "E:/Wajid Internship/wajid-entrepreneurship/docs/sprint-4/qa/drawer/";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const results = [];
const check = (name, ok, extra = "") => { results.push({ name, ok: !!ok, extra }); console.log(ok ? "PASS" : "FAIL", name, extra); };

async function run(vp, theme, full) {
  const b = await puppeteer.launch({ executablePath: "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", headless: true });
  const p = await b.newPage();
  await p.setViewport(vp.size);
  await p.evaluateOnNewDocument((t) => { try { localStorage.setItem("automate-ai.theme", t); } catch {} }, theme);
  const tag = `${vp.name}-${theme}`;
  await p.goto("http://localhost:3100/", { waitUntil: "networkidle2", timeout: 60000 });
  await sleep(1500);
  const popup = '[aria-label="AutoMate AI assistant"]';
  const isOpen = () => p.evaluate((sel) => { const e = document.querySelector(sel); if (!e) return false; const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return cs.display !== "none" && cs.visibility !== "hidden" && r.width > 0 && r.right > 0 && r.left < innerWidth; }, popup);
  const waitOpen = async (want) => { for (let i = 0; i < 30; i++) { if ((await isOpen()) === want) return true; await sleep(100); } return false; };
  const clickText = (text, sel = "button") => p.evaluate((text, sel) => { const e = [...document.querySelectorAll(sel)].find((x) => x.textContent.includes(text) && x.offsetParent !== null); if (!e) return false; e.focus(); e.click(); return true; }, text, sel);

  check(`[${tag}] drawer closed on load`, !(await isOpen()));
  await p.screenshot({ path: `${OUT}${tag}-1-closed.png` });

  // hero CTA
  await clickText("Talk to AutoMate AI");
  check(`[${tag}] hero CTA opens drawer`, await waitOpen(true));
  await sleep(500);
  await p.screenshot({ path: `${OUT}${tag}-2-open.png` });
  check(`[${tag}] body scroll locked`, await p.evaluate(() => getComputedStyle(document.body).overflow === "hidden" || getComputedStyle(document.documentElement).overflow === "hidden"));
  check(`[${tag}] exactly one chat composer`, (await p.$$("#chat-input")).length === 1);
  const w = await p.evaluate((sel) => document.querySelector(sel).getBoundingClientRect().width, popup);
  check(`[${tag}] drawer width`, vp.name === "mobile" ? w >= vp.size.width - 1 : w >= 400 && w <= 540, `${Math.round(w)}px`);

  // focus trap
  for (let i = 0; i < 14; i++) await p.keyboard.press("Tab");
  check(`[${tag}] focus stays inside drawer after 14 Tabs`, await p.evaluate((sel) => document.querySelector(sel).contains(document.activeElement), popup));

  // Escape closes and focus returns to CTA
  await p.keyboard.press("Escape");
  check(`[${tag}] Escape closes`, await waitOpen(false));
  await sleep(300);
  const focused = await p.evaluate(() => document.activeElement?.textContent?.slice(0, 40));
  check(`[${tag}] focus returns to the CTA`, /Talk to AutoMate AI/.test(focused || ""), JSON.stringify(focused));

  // navbar Assistant
  await clickText("Assistant", "nav button");
  check(`[${tag}] navbar Assistant opens same drawer`, await waitOpen(true) && (await p.$$("#chat-input")).length === 1);
  await clickText("Close assistant", "button").catch(() => {});
  await p.evaluate(() => document.querySelector('[aria-label="Close assistant"]')?.click());
  check(`[${tag}] close button closes`, await waitOpen(false));

  if (!full) { await b.close(); return; }

  // send messages
  await clickText("Talk to AutoMate AI");
  await waitOpen(true); await sleep(400);
  const send = async (text) => {
    await p.type("#chat-input", text);
    await p.keyboard.press("Enter");
    for (let i = 0; i < 60; i++) { const sending = await p.$('[aria-label="Assistant is typing"]'); if (!sending && i > 2) break; await sleep(250); }
  };
  await send("Hello, do you have a Corolla?");
  const count1 = await p.evaluate(() => document.querySelectorAll('[data-role]').length);
  check(`[${tag}] message sent and reply received`, count1 >= 2, `${count1} bubbles`);
  await p.screenshot({ path: `${OUT}${tag}-3-conversation.png` });

  // close / reopen keeps conversation
  await p.keyboard.press("Escape"); await waitOpen(false);
  await clickText("Talk to AutoMate AI"); await waitOpen(true); await sleep(300);
  check(`[${tag}] reopen keeps conversation`, (await p.evaluate(() => document.querySelectorAll('[data-role]').length)) === count1);

  // long conversation
  for (let i = 0; i < 7; i++) await send(`Tell me more about option ${i + 1} please, with the price and mileage details`);
  await sleep(1800);
  const m = await p.evaluate((sel) => {
    const log = document.querySelector('[role="log"]'); const pop = document.querySelector(sel);
    const form = document.querySelector("#chat-input").closest("form").getBoundingClientRect();
    const cs = getComputedStyle(log);
    return { logScrolls: log.scrollHeight > log.clientHeight + 5, atBottom: log.scrollHeight - log.scrollTop - log.clientHeight < 8, dist: log.scrollHeight - log.scrollTop - log.clientHeight, hOverflow: log.scrollWidth > log.clientWidth, popScrolls: pop.scrollHeight > pop.clientHeight + 1, formBottom: form.bottom, vh: innerHeight, sbw: cs.scrollbarWidth, sbc: cs.scrollbarColor, overflowY: cs.overflowY };
  }, popup);
  check(`[${tag}] long conversation scrolls inside the log only`, m.logScrolls && !m.popScrolls, JSON.stringify(m));
  check(`[${tag}] latest message in view`, m.atBottom);
  check(`[${tag}] no horizontal overflow`, !m.hOverflow);
  check(`[${tag}] composer visible at bottom`, m.formBottom <= m.vh + 1 && m.formBottom > m.vh - 140, `${m.formBottom}/${m.vh}`);
  check(`[${tag}] thin transparent-track scrollbar`, m.sbw === "thin" && /rgba?\(0, 0, 0, 0\)|transparent/.test(m.sbc), m.sbc);
  await p.screenshot({ path: `${OUT}${tag}-4-long.png` });

  // reading older messages is not interrupted by a re-render
  await p.evaluate(() => { document.querySelector('[role="log"]').scrollTop = 0; });
  await sleep(400);
  const top = await p.evaluate(() => document.querySelector('[role="log"]').scrollTop);
  check(`[${tag}] can scroll up to older messages`, top < 5, `${top}`);

  // new chat
  await clickText("New chat");
  await sleep(500);
  check(`[${tag}] New chat clears the conversation`, (await p.evaluate(() => document.querySelectorAll('[data-role]').length)) === 0);
  await p.screenshot({ path: `${OUT}${tag}-5-newchat.png` });
  await p.keyboard.press("Escape"); await waitOpen(false);

  // ask about this car
  await p.evaluate(() => document.querySelector('[aria-label^="View details for"]')?.scrollIntoView());
  await clickText("", '[aria-label^="View details for"]');
  await sleep(600);
  await p.evaluate(() => [...document.querySelectorAll("button")].find((x) => x.textContent.includes("Ask about this car"))?.click());
  check(`[${tag}] "Ask about this car" opens drawer with the question`, (await waitOpen(true)) && (await p.evaluate(() => document.querySelector("#chat-input").value)).startsWith("Tell me more about the"));
  await p.keyboard.press("Escape"); await waitOpen(false);

  // reduced motion
  await p.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "reduce" }]);
  const anim = await p.evaluate(() => getComputedStyle([...document.querySelectorAll("button")].find((x) => x.textContent.includes("Talk to AutoMate AI"))).animationName);
  check(`[${tag}] reduced motion disables the breathing animation`, anim === "none", anim);
  await p.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "no-preference" }]);
  const anim2 = await p.evaluate(() => getComputedStyle([...document.querySelectorAll("button")].find((x) => x.textContent.includes("Talk to AutoMate AI"))).animationName);
  check(`[${tag}] breathing animation runs normally`, anim2 === "cta-breathe", anim2);
  await b.close();
}

(async () => {
  const D = { name: "desktop", size: { width: 1440, height: 900 } };
  const M = { name: "mobile", size: { width: 390, height: 844, isMobile: true, hasTouch: true } };
  await run(D, "light", true);
  await run(D, "dark", true);
  await run(M, "light", true);
  await run(M, "dark", false);
  const bad = results.filter((r) => !r.ok);
  console.log(`\n${results.length - bad.length}/${results.length} passed`);
  require("fs").writeFileSync("e2e-results.json", JSON.stringify(results, null, 1));
})();
