import { webkit, chromium, devices } from "playwright";
import assert from "node:assert/strict";
const url = process.argv[2] || "http://localhost:8798";
const dir = process.argv[3] || ".";
for (const [name, engine, options] of [
  ["iphone", webkit, devices["iPhone 15"]],
  ["android", chromium, devices["Pixel 7"]],
  ["desktop", chromium, { viewport: { width: 1440, height: 900 } }],
  ["telao", chromium, { viewport: { width: 1920, height: 1080 } }],
]) {
  const browser = await engine.launch(
    engine === chromium ? { channel: "chrome" } : {},
  );
  try {
    const p = await browser.newPage({ ...options, locale: "pt-BR" });
    p.setDefaultTimeout(12000);
    p.on("pageerror", console.error);
    p.on("response", (r) => {
      if (r.status() >= 400) console.log(r.url(), r.status());
    });
    const click = (t) =>
      p.getByRole("button", { name: t, exact: true }).click();
    const ready = async () => {
      await p.waitForSelector("fieldset:not([disabled])");
      assert.equal(await p.locator("aside").count(), 0);
    };
    const snap = async (n) => {
      await ready();
      await p.waitForTimeout(440);
      assert(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
      await p.screenshot({
        path: dir + "/" + name + "-" + n + ".png",
        fullPage: true,
      });
    };
    await p.goto(url + (name === "telao" ? "/?telao" : "/"));
    if (name !== "telao") {
      await p.waitForTimeout(800);
      await p.screenshot({
        path: dir + "/" + name + "-inicio.png",
        fullPage: true,
      });
      await click("Experimente o atendimento inteligente");
    }
    await ready();
    const snapshot = () =>
      p.evaluate(() => fetch("/api/state").then((r) => r.json()));
    const initial = await snapshot();
    await click("Limpeza de pele amanhã às 14h");
    await click("Você consegue melhorar esse preço?");
    await snap("chat");
    await click("Quero confirmar meu agendamento.");
    await p.getByText("Reserva confirmada", { exact: true }).waitFor();
    await snap("reserva");
    const after = await snapshot();
    assert.equal(after.money.due - initial.money.due, 17100);
    assert.equal(after.money.net, initial.money.net);
    await click("Ver agenda e financeiro");
    await snap("empresa");
    await click("Abrir Ópria Capital");
    await snap("capital");
    const limit = () => p.locator(".dark h2").innerText();
    let last = await limit();
    async function changed(label) {
      await click(label);
      await ready();
      let next = await limit();
      console.log(name, label, last, next);
      assert.notEqual(next, last);
      last = next;
    }
    await changed("Registrar despesa");
    await snap("impacto");
    await p.getByLabel("Novo custo").fill("50");
    await changed("Alterar custo");
    await changed(await p.getByText("Cancelar agendamento").innerText());
    await changed("Simular queda de 15% no faturamento");
    await p.locator("[name=months]").selectOption("24");
    await changed("Simular");
    await click("Reiniciar");
    await p.waitForTimeout(300);
    if (name !== "telao") await click("Gerencie uma empresa");
    await ready();
    assert.deepEqual((await snapshot()).money, initial.money);
    await click("Atendimento");
    await p.getByPlaceholder(/Escreva/).fill("Oi");
    await click("Enviar");
    await ready();
    assert.equal((await snapshot()).turns.length, 1);
  } finally {
    await browser.close();
  }
}
