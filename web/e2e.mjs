import { chromium } from "playwright";
import assert from "node:assert/strict";
import fs from "node:fs";
const out = process.env.SCREEN_DIR || "../runtime/browser";
fs.mkdirSync(out, { recursive: true });
const base = "http://127.0.0.1:8792/";
const b = await chromium.launch({ channel: "chrome" });
try {
  const p = await b.newPage({ viewport: { width: 1440, height: 960 } }),
    q = await b.newPage({
      viewport: { width: 390, height: 844 },
      isMobile: true,
      hasTouch: true,
    });
  let sockets = 0,
    interrupt;
  await q.routeWebSocket("**/ws", (client) => {
    const server = client.connectToServer();
    sockets++;
    interrupt = async () => {
      await client.close({ code: 1012 });
      await server.close();
    };
  });
  const errors = [];
  const btn = (p, name) => p.getByRole("button", { name, exact: true });
  const click = (p, name) => btn(p, name).click();
  const state = async () =>
    await (await p.request.get(base + "api/state")).json();
  const snap = async (tab, name) => {
    assert(
      await tab.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      name,
    );
    await tab.screenshot({
      path: out + "/" + name + ".png",
      fullPage: tab === p,
    });
  };
  for (const t of [p, q]) {
    t.on("pageerror", (e) => errors.push(e.message));
    t.setDefaultTimeout(6000);
    await t.goto(base);
    await t.waitForSelector("h1");
    await t.evaluate(() => document.fonts.ready);
  }
  const simulate = async (months = 24) =>
    (
      await p.request.post(base + "api/credit", {
        data: { months, rate: 200, debt: 50000, stress: 1000 },
      })
    ).json();
  const currency = (v) =>
    (v / 100).toLocaleString("pt-BR", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  const trace = {};
  const record = async (step) => {
    const r = await simulate();
    trace[step] = {
      cash: r.factors.currentNet,
      forecast: r.stress.cash,
      capacity: r.stress.payment,
      limit: r.stress.value,
      digest: r.digest,
    };
  };
  await record("initial");
  const before = await state();
  const n = before.bookings.length;
  await snap(p, "01-inicio");
  await snap(q, "02-celular");
  await click(q, "Conversas");
  const say = async (text, i) => {
    await q.getByLabel("Mensagem").fill(text);
    await click(q, "Enviar");
    await q
      .locator(".turn")
      .nth(i - 1)
      .waitFor();
    await q.waitForFunction(
      () => document.querySelector(".compose input").value === "",
    );
  };
  await say("Limpeza de pele amanhã às 14h por R$ 150", 1);
  await q.getByText(/Para agendar/).waitFor();
  await click(p, "Configurações");
  await p.locator(".visit").filter({ hasText: "Mínimo" }).first().click();
  await p.getByLabel("Insumos (R$)").fill("90");
  await snap(p, "03-custo");
  await click(p, "Salvar serviço");
  await p.locator("dialog").waitFor({ state: "hidden" });
  await say("CONFIRMO", 2);
  await q.getByText(/O valor mudou/).waitFor();
  await snap(q, "04-recusada");
  assert.equal((await state()).bookings.length, n);
  await say("Por R$ 180", 3);
  await say("CONFIRMO", 4);
  await q.getByText(/confirmada!/).waitFor();
  await snap(q, "05-confirmada");
  let a = await state();
  await record("booked");
  assert.equal(a.bookings.length, n + 1);
  const id = a.bookings[0].id;
  assert.equal(a.money.net, before.money.net);
  assert.equal(a.money.result, before.money.result);
  assert.equal(a.money.due, before.money.due + 18000);
  await click(p, "Agenda");
  await click(p, "Próximo");
  const visit = p.locator(".visit").filter({ hasText: "A" + id });
  await visit.waitFor();
  await snap(p, "06-agenda");
  await visit.click();
  await click(p, "Simular recebimento");
  await p.locator("dialog").waitFor({ state: "hidden" });
  const paid = await state();
  await record("paid");
  assert.equal(paid.money.net, before.money.net + 18000);
  assert.equal(paid.money.result, before.money.result);
  await visit.click();
  await click(p, "Simular realização");
  await p.locator("dialog").waitFor({ state: "hidden" });
  await click(p, "Dinheiro");
  await snap(p, "07-dinheiro");
  const done = await state();
  await record("done");
  assert.equal(done.money.result, before.money.result + 4500);
  assert.equal(done.money.bills, before.money.bills + 13500);
  await click(p, "Nova despesa");
  await p.getByLabel("Descrição").fill("Lavanderia");
  await p.getByLabel("Valor (R$)").fill("50");
  await click(p, "Registrar despesa");
  await p.locator(".bill").filter({ hasText: "Lavanderia" }).waitFor();
  await record("planned");
  await p
    .locator(".bill")
    .filter({ hasText: "Lavanderia" })
    .getByRole("button")
    .click();
  await p
    .locator(".bill")
    .filter({ hasText: "Lavanderia" })
    .waitFor({ state: "hidden" });
  assert.equal((await state()).money.net, paid.money.net - 5000);
  await record("settled");
  await click(q, "Fechar");
  await interrupt();
  await q.getByRole("alert").waitFor();
  await q.getByText(/Atualização ao vivo/).waitFor();
  assert(sockets >= 2);
  console.log("WebSocket reconnected without reload", sockets);
  assert.equal(trace.planned.cash, trace.done.cash);
  assert.equal(trace.settled.cash, trace.planned.cash - 5000);
  assert.notEqual(trace.settled.limit, trace.done.limit);
  const full = await simulate(),
    short = await simulate(6);
  for (const t of [p, q]) {
    await click(t, "Crédito");
    await t
      .locator(".limit strong")
      .filter({ hasText: currency(full.stress.value) })
      .waitFor();
    const amount = t.getByRole("slider", { name: "Valor a simular" });
    const result = async (n) =>
      t.locator(".repayment").filter({ hasText: n }).waitFor();
    await result("793,07");
    const widths = await t
      .locator(".scenario-bar i i")
      .evaluateAll((nodes) =>
        nodes.map((n) => n.getBoundingClientRect().width),
      );
    assert(widths[0] > 10 && widths[0] < widths[1] && widths[1] < widths[2]);
    await snap(t, t === p ? "08-credito" : "09-credito-celular");
    await amount.press("End");
    await result(currency(full.stress.payment));
    await t
      .locator(".principal")
      .filter({ hasText: currency(full.stress.value) })
      .waitFor();
    await amount.press("Home");
    await result("0,00");
    await t.getByRole("button", { name: /Editar valor/ }).click();
    await t
      .getByLabel("Valor a simular (R$)", { exact: true })
      .fill("99.999,99");
    await click(t, "Aplicar");
    await t.getByRole("alert").waitFor();
    await t
      .getByLabel("Valor a simular (R$)", { exact: true })
      .fill("15.000,00");
    await click(t, "Aplicar");
    await result("793,07");
    await click(t, "6x");
    await t
      .locator(".principal")
      .filter({ hasText: currency(short.stress.value) })
      .waitFor();
    await click(t, "Outro prazo");
    await t.getByLabel("Prazo (meses)").fill("121");
    await click(t, "Aplicar");
    await t.getByRole("alert").waitFor();
    await t.getByLabel("Prazo (meses)").fill("30");
    await click(t, "Aplicar");
    await result("30x");
    await click(t, "Ajustar");
    await t.getByLabel("Juros mensais (%)").fill("0");
    await click(t, "Aplicar");
    await result("500,00");
    await t.locator(".full-cost").filter({ hasText: "15.000,00" }).waitFor();
    await click(t, "Ajustar");
    await t.getByLabel("Queda nas entradas (%)").fill("100");
    await click(t, "Aplicar");
    await t.getByText(/não há espaço/).waitFor();
    assert(await amount.isDisabled());
    await click(t, "Restaurar simulação");
    await result("793,07");
    await t.getByText("Como calculamos a estimativa").click();
    await t.getByText("Histórico de 6 meses").click();
    await t.getByText("Parcela máxima").waitFor();
    assert(
      await t.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    console.log("Simulador OK", t.viewportSize());
    await click(t, "Agenda");
    await click(t, "7 dias");
    await snap(t, t === q ? "10-agenda-celular" : "11-semana");
    await click(t, "Dinheiro");
    await snap(t, t === q ? "12-dinheiro-celular" : "13-despesa");
  }
  await click(q, "Crédito");
  await q
    .locator(".limit strong")
    .filter({ hasText: currency(full.stress.value) })
    .waitFor();
  const expense = await p.request.post(base + "api/expenses", {
    data: { title: "Manutenção", amount: 20000, key: "live" },
  });
  assert(expense.ok());
  const revised = await simulate();
  assert(revised.stress.value < full.stress.value);
  await q
    .locator(".limit strong")
    .filter({ hasText: currency(revised.stress.value) })
    .waitFor();
  await record("live");
  await p.route("**/api/credit", (route) =>
    route.fulfill({ status: 500, json: {} }),
  );
  await click(p, "Crédito");
  await p.getByText(/Não foi possível atualizar/).waitFor();
  await p.unroute("**/api/credit");
  await p.route("**/api/credit", (route) =>
    route.fulfill({
      json: { insufficient: true, gaps: ["Fechamento pendente."] },
    }),
  );
  await click(p, "Tentar novamente");
  await p.getByText(/Ainda faltam dados/).waitFor();
  await p.unroute("**/api/credit");
  assert.deepEqual(errors, []);
  const facts = {
    trace,
    before: before.money,
    booked: a.money,
    paid: paid.money,
    done: done.money,
    errors,
  };
  fs.writeFileSync(out + "/financeiro.json", JSON.stringify(facts, null, 2));
  console.log("Chrome OK", facts);
} finally {
  await b.close();
}
