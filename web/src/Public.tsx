import { createRoot } from "react-dom/client";
import { useState, useEffect, useRef } from "react";
import {
  ArrowUpRight,
  MessagesSquare,
  Store,
  ChartSpline,
  RotateCcw,
  Maximize,
  Send,
  CheckCircle2,
  ArrowRight,
  Monitor,
} from "lucide-react";
import {
  brl,
  call,
  cents,
  short,
  time,
  pct,
  State,
  Simulation,
  Booking,
} from "./api";
import "@fontsource-variable/manrope";
import "./public.css";

const pitch =
  location.pathname === "/" &&
  new URLSearchParams(location.search).has("telao");
const titles = ["Início", "Atendimento", "Empresa", "Capital"];
const actions = [
  "Experimente o atendimento inteligente",
  "Gerencie uma empresa",
  "Simule o acesso a crédito",
];
const icons = [MessagesSquare, Store, ChartSpline];
const example = "Limpeza de pele amanhã às 14h";
const defaults = { months: 12, stress: 1000, amount: 1000000 };
const delta = (v: number) => (v > 0 ? "+" : "") + brl(v);

function Chart({ sim }: { sim: Simulation }) {
  const rows = sim.projection.slice(0, 12);
  const series = ["optimistic", "base", "stress"] as const;
  const labels = ["Otimista", "Base", "Adverso"];
  const values = rows.flatMap((r) => series.map((k) => r[k]));
  const min = Math.min(0, ...values),
    max = Math.max(1, ...values);
  const y = (v: number) => 118 - (103 * (v - min)) / (max - min);
  const [i, select] = useState(0);
  return (
    <section className="box">
      <h3>Caixa projetado · 12 meses</h3>
      <div className="plot">
        <svg
          viewBox="0 0 480 130"
          aria-label="Caixa disponível antes das parcelas"
        >
          {[0, 1, 2, 3].map((n) => (
            <path
              key={n}
              stroke="#e6e9df"
              d={"M10 " + (15 + n * 34) + "h460"}
            />
          ))}
          {series.map((k, j) => (
            <g key={k} stroke={["#79ad88", "#193f35", "#aa602d"][j]}>
              <polyline
                strokeWidth="3"
                fill="none"
                points={rows
                  .map((r, n) => 10 + 41.8 * n + "," + y(r[k]))
                  .join(" ")}
              />
              <circle
                cx={10 + 41.8 * i}
                cy={y(rows[i][k])}
                r="4"
                fill="white"
                strokeWidth="3"
              />
            </g>
          ))}
        </svg>
      </div>
      <div className="months">
        {rows.map((r, n) => (
          <button
            key={n}
            aria-label={r.month}
            className={i === n ? "active" : ""}
            onClick={() => select(n)}
          >
            {r.month.slice(5, 7)}
          </button>
        ))}
      </div>
      <div className="row">
        <small>Antes das dívidas</small>
        <b>
          {rows[i].month.slice(5, 7)}/{rows[i].month.slice(0, 4)}
        </b>
      </div>
      {series.map((k, j) => (
        <div className="row" key={k}>
          <span style={{ color: ["#43754d", "#193f35", "#aa602d"][j] }}>
            ● {labels[j]}
          </span>
          <strong>{brl(rows[i][k])}</strong>
        </div>
      ))}
    </section>
  );
}

function Demo() {
  const [page, go] = useState(pitch ? 1 : 0);
  const [s, state] = useState<State>();
  const [sim, update] = useState<Simulation>();
  const [prev, before] = useState<Simulation>();
  const [terms, setTerms] = useState(defaults);
  const [msg, write] = useState("");
  const [busy, wait] = useState(false);
  const [issue, error] = useState("");
  const [impact, show] = useState<Booking>();
  const [notice, setNotice] = useState("");
  const [sku, choose] = useState("PELE");
  const [cost, setCost] = useState("");
  const [bill, setBill] = useState("350");
  const [title, setTitle] = useState("Manutenção");
  const log = useRef<HTMLDivElement>(null);
  const service = s?.services.find((p) => p.sku === sku);
  async function run(path = "", body = {}, next = terms, label = "") {
    if (busy) return;
    wait(true);
    error("");
    try {
      const res = path
        ? await call(path, body, path.startsWith("services/") ? "PUT" : "POST")
        : null;
      const r = await fetch("/api/state");
      if (!r.ok) throw Error((await r.json()).detail);
      const fresh: State = await r.json();
      state(fresh);
      if (
        path.endsWith("/cancel") &&
        impact &&
        path === "bookings/" + impact.id + "/cancel"
      )
        show(undefined);
      if (path === "chat") {
        write("");
        show(fresh.bookings.find((b) => b.id === res.order));
      }
      if (path === "reset") {
        show(undefined);
        write("");
        choose("PELE");
        setBill("350");
        setTitle("Manutenção");
        go(pitch ? 1 : 0);
      }
      setCost("");
      const result: Simulation = await call("credit", {
        ...next,
        debt: fresh.monthlyDebt,
        rate: 180,
      });
      if (result.insufficient) throw Error(result.gaps.join(" "));
      before(path === "reset" ? undefined : sim);
      update(result);
      setTerms(next);
      setNotice(label);
      if (page === 3 && label && window.innerWidth < 761)
        window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      error(e instanceof Error ? e.message : "Conexão indisponível");
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    run();
  }, []);
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [s, page]);
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [page]);
  const chat = (text: string) =>
    run("chat", { key: crypto.randomUUID(), text }, terms, "Atendimento");
  const offer = s?.offers[0];
  const scheduled =
    s?.bookings
      .filter((b) => b.status === "Agendado")
      .sort((a, b) => a.day.localeCompare(b.day) || a.start - b.start) || [];
  const target = scheduled.find((b) => b.peer === "web") || scheduled[0];
  const hints = offer
    ? [
        "Você consegue melhorar esse preço?",
        "Quero confirmar meu agendamento.",
        "Quais horários estão disponíveis?",
      ]
    : [
        example,
        "Quero agendar um procedimento.",
        "Quais horários estão disponíveis?",
        ...(s?.turns.length
          ? [
              "Massagem relaxante amanhã às 15h",
              "Design de sobrancelhas amanhã às 11h",
            ]
          : []),
      ];
  const edits = service && (
    <section className="box edits">
      <h3>{page === 3 ? "O que muda se…" : "Atualizar a operação"}</h3>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          run(
            "expenses",
            { title, amount: cents(bill), key: crypto.randomUUID() },
            terms,
            "Despesa a pagar",
          );
        }}
      >
        <label>
          Despesa
          <input
            aria-label="Descrição"
            maxLength={65}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
          />
        </label>
        <label>
          R$
          <input
            aria-label="Despesa em reais"
            inputMode="decimal"
            value={bill}
            onChange={(e) => setBill(e.target.value)}
            required
          />
        </label>
        <button>Registrar despesa</button>
      </form>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const { sku, floor, ...data } = service;
          run(
            "services/" + sku,
            { ...data, cost: cents(cost) },
            terms,
            "Custo atualizado",
          );
        }}
      >
        <label>
          Serviço
          <select
            value={sku}
            onChange={(e) => {
              choose(e.target.value);
              setCost("");
            }}
          >
            {s?.services.map((p) => (
              <option value={p.sku} key={p.sku}>
                {p.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Custo R$
          <input
            aria-label="Novo custo"
            inputMode="decimal"
            placeholder={String(service.cost / 100)}
            required
            value={cost}
            onChange={(e) => setCost(e.target.value)}
          />
        </label>
        <button>Alterar custo</button>
      </form>
      {page === 3 && (
        <>
          <button
            onClick={() =>
              run(
                "",
                {},
                { ...terms, stress: terms.stress === 1000 ? 1500 : 1000 },
                "Cenário adverso",
              )
            }
          >
            {terms.stress === 1000
              ? "Simular queda de 15% no faturamento"
              : "Voltar à queda de 10%"}
          </button>
          {target && (
            <button
              onClick={() =>
                run(
                  "bookings/" + target.id + "/cancel",
                  {},
                  terms,
                  "Reserva cancelada",
                )
              }
            >
              Cancelar agendamento · {short(target.day)} às {time(target.start)}
            </button>
          )}
        </>
      )}
    </section>
  );
  return (
    <main className={pitch ? "pitch" : ""}>
      <header>
        <button className="logo" onClick={() => go(0)}>
          ópria.
        </button>
        {page > 0 && (
          <nav>
            {titles.map(
              (t, i) =>
                i > 0 && (
                  <button
                    key={i}
                    className={i === page ? "active" : ""}
                    onClick={() => go(i)}
                  >
                    {t}
                  </button>
                ),
            )}
          </nav>
        )}
        <div className="tools">
          {pitch ? (
            <button
              aria-label="Tela cheia"
              onClick={() =>
                document.fullscreenElement
                  ? document.exitFullscreen()
                  : document.documentElement.requestFullscreen()
              }
            >
              <Maximize />
            </button>
          ) : (
            <a href="/?telao" aria-label="Modo telão">
              <Monitor /> Telão
            </a>
          )}
          <button onClick={() => run("reset", {}, defaults)} disabled={busy}>
            <RotateCcw /> Reiniciar
          </button>
        </div>
      </header>
      {issue && (
        <aside role="alert">
          {issue} <button onClick={() => location.reload()}>Recarregar</button>
        </aside>
      )}
      {!page ? (
        <article className="home">
          <div className="hero">
            <div>
              <small>PIB PROGRAM　 /　 DEMONSTRAÇÃO</small>
              <h1>
                Experimente a<br /> inteligência da <em>Ópria.</em>
              </h1>
              <p>Explore a Clínica Orla como cliente ou empresário.</p>
            </div>
            <svg
              className="bloom"
              viewBox="-180 -180 360 360"
              aria-hidden="true"
            >
              {Array.from({ length: 48 }, (_, n) => (
                <ellipse
                  key={n}
                  rx="66"
                  ry="109"
                  cy="-54"
                  fill="none"
                  stroke="currentColor"
                  transform={
                    "rotate(" + 7.5 * n + ") rotate(" + n * 1.1 + " 0 -54)"
                  }
                />
              ))}
            </svg>
          </div>
          <div className="cards">
            {actions.map((a, i) => {
              const Icon = icons[i];
              return (
                <button key={a} onClick={() => go(i + 1)}>
                  <Icon />
                  <span>{a}</span>
                  <ArrowUpRight />
                </button>
              );
            })}
          </div>
        </article>
      ) : !s ? (
        <p>Preparando sua clínica…</p>
      ) : (
        <fieldset disabled={busy}>
          {page === 1 && (
            <article className="grid chat">
              <section>
                <small>CLÍNICA ORLA　 /　 CLIENTE</small>
                <h2>Converse com a Lia.</h2>
                <div className="box">
                  <div className="row">
                    <strong>Atendimento</strong>
                    <small>Modo de regras · sem IA externa</small>
                  </div>
                  <div className="log" ref={log} aria-live="polite">
                    <p>
                      Olá! Vamos agendar um procedimento? Escolha uma sugestão
                      ou escreva sua mensagem.
                    </p>
                    {s.turns.map((t) => (
                      <div key={t.id}>
                        <p className="me">{t.body}</p>
                        <p>{t.reply}</p>
                      </div>
                    ))}
                  </div>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      if (msg.trim()) chat(msg);
                    }}
                  >
                    <input
                      placeholder="Escreva aqui, sem dados pessoais"
                      maxLength={700}
                      value={msg}
                      onChange={(e) => write(e.target.value)}
                    />
                    <button aria-label="Enviar">
                      <Send />
                    </button>
                  </form>
                </div>
              </section>
              <section className="choices">
                {impact ? (
                  <div className="box dark pop">
                    <CheckCircle2 />
                    <h2>Reserva confirmada</h2>
                    <p>
                      {impact.name} · {short(impact.day)} às{" "}
                      {time(impact.start)}
                    </p>
                    <small>A receber</small>
                    <h2>+ {brl(impact.price)}</h2>
                    <p>
                      Contribuição prevista de {brl(impact.gain)}. O caixa ainda
                      não mudou.
                    </p>
                    <button onClick={() => go(2)}>
                      Ver agenda e financeiro <ArrowRight />
                    </button>
                    <button onClick={() => go(3)}>Abrir Ópria Capital</button>
                  </div>
                ) : (
                  <>
                    <h3>Sugestões para a conversa</h3>
                    {hints.map((h) => (
                      <button key={h} onClick={() => chat(h)}>
                        {h}
                        <ArrowUpRight />
                      </button>
                    ))}
                  </>
                )}
              </section>
            </article>
          )}
          {page === 2 && (
            <article className="business">
              <small>CLÍNICA ORLA　 /　 MÊS ATUAL</small>
              <h2>Minha empresa</h2>
              {notice && (
                <p role="status" className="feedback">
                  {notice} ·{" "}
                  {prev && sim && (
                    <>
                      Variação do limite estimado{" "}
                      {delta(sim.stress.value - prev.stress.value)}
                    </>
                  )}
                </p>
              )}
              <div className="metrics">
                {Object.entries({
                  Faturamento: s.money.revenue,
                  Despesas: s.money.overhead,
                  "Custos variáveis": s.money.costs,
                  Resultado: s.money.result,
                  "A receber": s.money.due,
                  "Movimentação líquida": s.money.net,
                }).map(([k, v]) => (
                  <div key={k}>
                    {k}
                    <b>{brl(v)}</b>
                  </div>
                ))}
              </div>
              <div className="grid">
                <div>
                  <section className="box">
                    <h3>Agenda · {scheduled.length} reservas</h3>
                    {!scheduled.length && <p>Sem reservas abertas.</p>}
                    {scheduled.map((b) => (
                      <div
                        className={b.peer === "web" ? "row highlight" : "row"}
                        key={b.id}
                      >
                        <span>
                          {short(b.day)} · {time(b.start)}
                          <br />
                          {b.name} · {b.staff}
                        </span>
                        <b>{brl(b.price)}</b>
                      </div>
                    ))}
                  </section>
                  <details>
                    <summary>Vendas realizadas</summary>
                    {s.bookings
                      .filter((b) => b.status === "Realizado")
                      .map((b) => (
                        <div className="row" key={b.id}>
                          {short(b.day)} · {b.name}
                          <b>{brl(b.price)}</b>
                        </div>
                      ))}
                  </details>
                  <details>
                    <summary>Despesas lançadas</summary>
                    {s.expenses.map((e) => (
                      <div className="row" key={e.id}>
                        {e.title} · {e.paid ? "Paga" : "A pagar"}
                        <b>{brl(e.amount)}</b>
                      </div>
                    ))}
                  </details>
                </div>
                <div>
                  {edits}
                  <section className="box">
                    <h3>Margem por nova venda</h3>
                    {s.services.map((p) => {
                      const gain =
                        p.price - p.cost - Math.ceil((p.price * p.fee) / 10000);
                      return (
                        <div className="row" key={p.sku}>
                          {p.name}
                          <b>
                            {brl(gain)} · {pct((gain * 100) / p.price)}
                          </b>
                        </div>
                      );
                    })}
                    <p>Novos custos preservam vendas anteriores.</p>
                  </section>
                  <button className="primary" onClick={() => go(3)}>
                    Abrir Ópria Capital <ArrowRight />
                  </button>
                </div>
              </div>
            </article>
          )}
          {page === 3 && sim && (
            <article>
              <small>ÓPRIA CAPITAL　 /　 CLÍNICA ORLA</small>
              <div className="grid capital">
                <div>
                  <section className="box dark">
                    <span>Limite de crédito estimado</span>
                    <h2 className="pop" key={sim.digest}>
                      {brl(sim.stress.value)}
                    </h2>
                    <strong>
                      Parcela sustentável de {brl(sim.stress.payment)}/mês
                    </strong>
                    {prev && (
                      <div
                        className="change pop"
                        role="status"
                        key={sim.calculated}
                      >
                        {notice} · {delta(sim.stress.value - prev.stress.value)}
                        <br />
                        Antes {brl(prev.stress.value)} ·{" "}
                        {brl(prev.stress.payment)}/mês
                      </div>
                    )}
                    <p>
                      Simulação com dados demonstrativos. Não há oferta ou
                      concessão de crédito.
                    </p>
                  </section>
                  {edits}
                </div>
                <div>
                  <section className="box">
                    <h3>Simule as parcelas</h3>
                    <form
                      key={terms.amount}
                      onSubmit={(e) => {
                        e.preventDefault();
                        const d = new FormData(e.currentTarget);
                        run(
                          "",
                          {},
                          {
                            ...terms,
                            months: Number(d.get("months")),
                            amount: cents(String(d.get("amount"))),
                          },
                          "Simulação",
                        );
                      }}
                    >
                      <label>
                        Valor R$
                        <input
                          inputMode="decimal"
                          name="amount"
                          required
                          defaultValue={terms.amount / 100}
                        />
                      </label>
                      <label>
                        Prazo
                        <select name="months" defaultValue={terms.months}>
                          {[6, 12, 18, 24, 36].map((n) => (
                            <option value={n} key={n}>
                              {n} meses
                            </option>
                          ))}
                        </select>
                      </label>
                      <button>Simular</button>
                    </form>
                    <p>
                      {brl(sim.quote.amount)} em {terms.months} ×{" "}
                      {brl(sim.quote.installment)} · 1,8% a.m.
                      <br />
                      Total de {brl(sim.quote.total)} · valor limitado à
                      capacidade.
                    </p>
                  </section>
                  <Chart sim={sim} />
                </div>
              </div>
              <details>
                <summary>Como a operação influencia o limite?</summary>
                <p>
                  Usamos seis meses completos e o caixa atual. A agenda entra
                  com peso de {pct(sim.factors.weight / 100)} conforme
                  realização e recebimentos. O primeiro mês absorve{" "}
                  {brl(sim.factors.bills)} em contas a pagar. Cada mudança de
                  custo considera 40 novos serviços por mês, além das reservas
                  já confirmadas.
                </p>
                <p>
                  No mês mais apertado ({short(sim.factors.weakest).slice(3)}/
                  {sim.factors.weakest.slice(0, 4)}), dividimos o caixa adverso
                  por 1,5 e descontamos {brl(s.monthlyDebt || 0)} de dívida
                  mensal. Simulamos queda de {terms.stress / 100}% nas entradas
                  e pressão de 3% nos custos. O cenário otimista eleva em 5% as
                  entradas fora da agenda.
                </p>
              </details>
            </article>
          )}
        </fieldset>
      )}
      <footer>
        Dados fictícios · Sessão individual · Use apenas exemplos fictícios
      </footer>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<Demo />);
