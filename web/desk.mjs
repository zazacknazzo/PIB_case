// Start python -m tests.desk first. This port has no real WAHA transport.
import { chromium } from "playwright";
import assert from "node:assert/strict";
import fs from "node:fs";
const out = process.env.SCREEN_DIR || "../runtime/browser";
fs.mkdirSync(out, { recursive: true });
const url = "http://127.0.0.1:8793/";
const b = await chromium.launch({ channel: "chrome" });
try {
  const p = await b.newPage({ viewport: { width: 1280, height: 900 } });
  const m = await b.newPage({
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true,
  });
  const errors = [];
  const button = (page, name) =>
    page.getByRole("button", { name, exact: true });
  const state = async () => (await p.request.get(url + "api/state")).json();
  const inbound = async (body) => {
    const r = await p.request.post(url + "api/waha", {
      headers: { "X-Pib-Secret": "q".repeat(64) },
      data: {
        session: "default",
        event: "message",
        me: { id: "5511000000000@c.us" },
        payload: {
          from: "5511000000001@c.us",
          fromMe: false,
          id: crypto.randomUUID(),
          timestamp: Date.now() / 1000,
          body,
        },
      },
    });
    assert(r.ok());
  };
  for (const t of [p, m]) {
    t.setDefaultTimeout(5000);
    t.on("pageerror", (e) => errors.push(e.message));
    await t.goto(url);
    await button(t, "Conversas").click();
  }
  const say = async (t, input, btn, text) => {
    await t.getByLabel(input, { exact: true }).fill(text);
    await button(t, btn).click();
  };
  await say(m, "Mensagem", "Enviar", "Oi");
  await p.locator("option[value=team]").waitFor({ state: "attached" });
  await p.getByLabel("Conversa", { exact: true }).selectOption("team");
  await button(p, "Assumir conversa").click();
  await m.getByText(/equipe está atendendo/).waitFor();
  await say(m, "Mensagem", "Enviar", "Pode me ajudar com um presente?");
  await p.getByText(/ajudar com um presente/).waitFor();
  await say(
    p,
    "Resposta da equipe",
    "Enviar resposta",
    "Claro! Qual serviço você tinha em mente?",
  );
  await m.getByText(/Qual serviço/).waitFor();
  assert.equal((await state()).turns.length, 3);
  await button(p, "Devolver à Lia").click();
  await button(p, "Assumir conversa").waitFor();
  await inbound("Olá!");
  for (const t of [p, m]) {
    await t.locator("option[value^=wa-]").waitFor({ state: "attached" });
    await t.getByLabel("Conversa", { exact: true }).selectOption({ index: 2 });
  }
  await button(p, "Assumir conversa").click();
  await button(m, "Devolver à Lia").waitFor();
  await inbound("Queria ver um horário com a Clara");
  await m.getByText(/horário com a Clara/).waitFor();
  await say(
    m,
    "Resposta da equipe",
    "Enviar pelo WhatsApp",
    "Claro! Você prefere de manhã ou à tarde?",
  );
  await p.getByText(/Você prefere/).waitFor();
  assert.equal((await state()).turns.at(-1).delivery, "Aceito pelo WAHA");
  await inbound("À tarde, depois das três");
  await p.getByText(/À tarde/).waitFor();
  await m
    .getByLabel("Resposta da equipe")
    .fill("Vou conferir pra você!");
  for (const t of [p, m]) {
    await t.getByText(/À tarde/).waitFor();
    assert(
      await t
        .locator("dialog")
        .evaluate(
          (d) =>
            d.scrollWidth <= d.clientWidth &&
            d.scrollHeight <= d.clientHeight + 1,
        ),
    );
    await t.screenshot({
      path:
        out +
        (t === p ? "/atendimento-desktop.png" : "/atendimento-celular.png"),
    });
  }
  await m.getByLabel("Conversa", { exact: true }).selectOption("web");
  assert.equal(
    await m.getByLabel("Mensagem", { exact: true }).inputValue(),
    "",
  );
  await button(p, "Devolver à Lia").click();
  await button(p, "Assumir conversa").waitFor();
  await inbound("Obrigada!");
  const last = (await state()).turns.at(-1);
  assert(last.reply && last.engine === "Regras");
  assert.deepEqual(errors, []);
  console.log(
    "OK · chat web em duas janelas, equipe, WhatsApp simulado, troca de conversa e retomada automática",
  );
} finally {
  await b.close();
}
