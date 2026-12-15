import { chromium } from "playwright";
import assert from "node:assert/strict";
import fs from "node:fs";
const out = process.env.SCREEN_DIR || "../runtime/browser";
fs.mkdirSync(out, { recursive: true });
const b = await chromium.launch({ channel: "chrome" });
try {
  const p = await b.newPage({ viewport: { width: 1440, height: 960 } }),
    q = await b.newPage({ viewport: { width: 390, height: 844 } });
  const errors = [];
  for (const tab of [p, q]) {
    tab.on("pageerror", (e) => errors.push(e.message));
    await tab.goto("http://127.0.0.1:8792/");
    await tab.waitForSelector(".decision");
    await tab.evaluate(() => document.fonts.ready);
  }
  const say = async (text, n) => {
    await p.getByLabel("Mensagem").fill(text);
    await p.getByLabel("Enviar").click();
    await q
      .locator(".turn")
      .nth(n - 1)
      .waitFor({ timeout: 24000 });
    await p.waitForSelector(".compose input");
    await p.waitForFunction(
      () => !document.querySelector(".quick button").disabled,
    );
  };
  const snap = async (name, tab = p) => {
    await tab.screenshot({ path: out + "/" + name + ".png", fullPage: true });
  };
  const state = async () =>
    await (await p.request.get("http://127.0.0.1:8792/api/state")).json();
  await say("Consegue o fone por 450?", 1);
  assert.equal((await state()).talks[0].offer, 45000);
  console.log(
    "Motor usado na primeira oferta:",
    (await state()).turns[0].engine,
  );
  await snap("01-oferta");
  await p.getByText("Alterar custo e limites").click();
  await p.getByLabel("Custo unitário").fill("360");
  await p.getByText("Salvar alterações").click();
  await q.getByText("Limite recalculado").waitFor();
  await say("CONFIRMO", 2);
  assert.equal((await state()).orders.length, 0);
  assert.match(await q.locator(".agent .bubble").last().innerText(), /480,00/);
  await snap("02-recusada");
  await say("Fechamos a 480?", 3);
  await say("CONFIRMO", 4);
  const s = await state();
  assert.deepEqual(
    [s.orders.length, s.orders[0].total, s.orders[0].gain, s.products[0].stock],
    [1, 48000, 9600, 23],
  );
  await snap("03-pedido");
  await snap("04-mobile", q);
  await p.getByRole("button", { name: "Pedidos", exact: true }).click();
  await p.getByText("Simular baixa").click();
  await p.getByText("Simulado", { exact: true }).waitFor();
  await snap("05-baixa");
  for (const tab of [p, q])
    assert.equal(
      await tab.evaluate(() => document.body.scrollWidth <= innerWidth),
      true,
    );
  assert.deepEqual(errors, []);
  console.log(
    "PASS · Chrome 1440 + 390 · WebSocket / edição / recusa / confirmação / estoque / baixa local",
  );
} finally {
  await b.close();
}
