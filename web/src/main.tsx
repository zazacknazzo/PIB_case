import { createRoot } from "react-dom/client";
import { useEffect, useRef, useState } from "react";
import {
  House,
  Wallet,
  CalendarDays,
  Sprout,
  Settings2,
  MessagesSquare,
  ArrowUpRight,
  ArrowDownLeft,
  ChevronRight,
  ChevronLeft,
  ArrowRight,
  Plus,
  Send,
  Check,
  Lightbulb,
  SlidersHorizontal,
  CalendarCheck2,
  ReceiptText,
} from "lucide-react";
import "@fontsource-variable/manrope";
import {
  call,
  brl,
  short,
  day,
  time,
  shift,
  cents,
  clock,
  type Booking,
  type Service,
  type State,
} from "./api";
import "./theme.css";
import { Sheet } from "./Sheet";
import { Credit } from "./Credit";

const nav = [
  ["Início", House],
  ["Agenda", CalendarDays],
  ["Dinheiro", Wallet],
  ["Crédito", Sprout],
] as const;
type Modal = "chat" | "settings" | "expense" | "service" | number | null;
type Run = (
  path: string,
  body?: unknown,
  method?: string,
  close?: boolean,
) => Promise<boolean>;
const paid = (b: Booking) => ["Simulado", "Recebido"].includes(b.payment);
const channel = (b: Booking) =>
  b.peer === "demo" ? "Exemplo" : b.peer === "web" ? "Chat web" : "WhatsApp";
function Amount({ title, value }: { title: string; value: number }) {
  return (
    <div className="row line">
      <span>{title}</span>
      <strong>{brl(value)}</strong>
    </div>
  );
}
function Hero({ s }: { s: State }) {
  const m = s.money;
  return (
    <section className="hero">
      <svg className="petals" viewBox="0 0 400 320" aria-hidden="true">
        {Array.from({ length: 19 }, (_, i) => (
          <ellipse
            key={i}
            cx="308"
            cy="155"
            rx="84"
            ry="184"
            transform={"rotate(" + (i * 5 - 36) + " 304 300)"}
          />
        ))}
      </svg>
      <div>Movimentação registrada</div>
      <strong className="big">{brl(m.net)}</strong>
      <div className="flow">
        {[
          [ArrowDownLeft, "Entrou", m.income],
          [ArrowUpRight, "Saiu", m.out],
        ].map(([I, label, v]: any) => (
          <div key={label}>
            <span>
              <I size={19} />
              {label}
            </span>
            <b>{brl(v)}</b>
          </div>
        ))}
      </div>
    </section>
  );
}
function List({
  items,
  open,
  today,
}: {
  items: Booking[];
  open: (id: number) => void;
  today: string;
}) {
  return items.length ? (
    <>
      {items.map((b) => (
        <button key={b.id} className="visit" onClick={() => open(b.id)}>
          <time>
            {time(b.start)}
            <small>{b.day === today ? "Hoje" : short(b.day)}</small>
          </time>
          <div
            className={
              "bar " +
              (b.status === "Realizado"
                ? "done"
                : b.status === "Cancelado"
                  ? "cancelled"
                  : "")
            }
          >
            <b>{b.name}</b>
            <small>
              {b.staff} · {b.duration} min · A{b.id}
            </small>
          </div>
          <div className="right">
            <b>{brl(b.price)}</b>
            <small>{b.status}</small>
          </div>
          <ChevronRight />
        </button>
      ))}
    </>
  ) : (
    <p>Sem atendimentos neste período.</p>
  );
}
function Entries({ s, n }: { s: State; n?: number }) {
  return (
    <>
      {s.ledger.slice(0, n).map((e) => (
        <div className="entry" key={e.id}>
          <span className="badge">
            {["Saída", "Despesa", "Custo", "Estorno"].includes(e.kind) ? (
              <ArrowUpRight />
            ) : e.kind === "A receber" ? (
              <CalendarCheck2 />
            ) : (
              <ArrowDownLeft />
            )}
          </span>
          <div>
            <b>{e.title}</b>
            <small>
              {e.kind} · {e.source} · {short(e.at)} às {e.at.slice(11, 16)}
            </small>
          </div>
          <strong>{brl(e.amount)}</strong>
        </div>
      ))}
    </>
  );
}
function Composer({
  path,
  busy,
  run,
  customer,
  real,
}: {
  path: string;
  busy: boolean;
  run: Run;
  customer: boolean;
  real: boolean;
}) {
  const [text, set] = useState("");
  const key = useRef(crypto.randomUUID());
  function edit(value: string) {
    key.current = crypto.randomUUID();
    set(value);
  }
  return (
    <>
      {customer && (
        <div className="buttons">
          {[
            "Oi",
            "Limpeza de pele amanhã às 14h por R$ 150",
            "Por R$ 180",
            "CONFIRMO",
          ].map((t) => (
            <button
              type="button"
              disabled={busy}
              className="soft"
              key={t}
              onClick={() => edit(t)}
            >
              {t}
            </button>
          ))}
        </div>
      )}
      <form
        className="compose"
        onSubmit={async (e) => {
          e.preventDefault();
          if (
            !busy &&
            text.trim() &&
            (await run(path, { key: key.current, text }, "POST", false))
          )
            edit("");
        }}
      >
        <input
          aria-label={customer ? "Mensagem" : "Resposta da equipe"}
          maxLength={700}
          required
          readOnly={busy}
          value={text}
          onChange={(e) => edit(e.target.value)}
          placeholder={
            customer
              ? "Sua mensagem"
              : real
                ? "Responder pelo WhatsApp"
                : "Responder no chat web"
          }
        />
        <button
          aria-label={
            customer
              ? "Enviar"
              : real
                ? "Enviar pelo WhatsApp"
                : "Enviar resposta"
          }
          className="primary"
          disabled={busy || !text.trim()}
        >
          <Send />
        </button>
      </form>
    </>
  );
}

function Chat({ s, run, busy }: { s: State; run: Run; busy: boolean }) {
  const [view, select] = useState(() => {
    const waiting = s.threads.find((t) => t.waiting);
    return waiting?.peer === "web"
      ? "team"
      : waiting?.peer || s.turns.at(-1)?.peer || "web";
  });
  const customer = view === "web",
    peer = view === "team" ? "web" : view,
    real = peer !== "web";
  const thread = s.threads.find((t) => t.peer === peer);
  const manual = !!thread?.manual,
    paused = !!thread?.paused;
  const log = useRef<HTMLDivElement>(null);
  const turns = s.turns.filter((t) => t.peer === peer);
  const lastId = turns.at(-1)?.id;
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [lastId, view, busy, manual]);
  const web = s.threads.find((t) => t.peer === "web");
  const peers = s.threads.filter((t) => t.peer !== "web");
  const path = "conversations/" + peer;
  const offline = real && s.wa !== "Conectado";
  const offer = s.offers.some((o) => o.peer === peer);
  return (
    <>
      <select
        aria-label="Conversa"
        value={view}
        disabled={busy}
        onChange={(e) => select(e.target.value)}
      >
        <option value="web">Chat web · cliente</option>
        {web && (
          <option value="team">
            Chat web · equipe{web.waiting ? " · aguardando" : ""}
          </option>
        )}
        {peers.map((t, i) => (
          <option key={t.peer} value={t.peer}>
            WhatsApp · contato {i + 1}
            {t.waiting ? " · aguardando" : t.manual ? " · equipe" : ""}
          </option>
        ))}
      </select>
      {!customer && (
        <div className="row handoff">
          <small>
            {manual ? "Equipe no atendimento" : "Lia no atendimento"}
          </small>
          <button
            className={manual ? "soft" : "primary"}
            disabled={busy || (!manual && paused)}
            onClick={() =>
              run(path + "/handoff", { manual: !manual }, "PUT", false)
            }
          >
            {manual ? "Devolver à Lia" : "Assumir conversa"}
          </button>
        </div>
      )}
      <div
        className={"log" + (customer ? "" : " operator")}
        ref={log}
        aria-live="polite"
      >
        {!turns.length && (
          <p>
            Teste o atendimento com dados fictícios. Escolha um exemplo abaixo
            ou escreva sua mensagem.
          </p>
        )}
        {turns.map((t) => (
          <div key={t.id} className="turn">
            {t.body && <p>{t.body}</p>}
            {t.reply && <div>{t.reply}</div>}
            <small
              className={
                ["Bloqueado", "Incerto"].includes(t.delivery) ? "danger" : ""
              }
            >
              {clock(t.at)} · {t.engine} ·{" "}
              {t.delivery === "Incerto"
                ? "Envio incerto. Confira o WhatsApp antes de reenviar."
                : t.delivery === "Bloqueado"
                  ? "Envio bloqueado"
                  : t.delivery}
            </small>
          </div>
        ))}
        {busy && <p>{customer ? "Consultando…" : "Aguarde…"}</p>}
      </div>
      {customer ? (
        <>
          {manual && <small>A equipe está atendendo pelo chat web.</small>}
          <Composer
            key="client"
            path="chat"
            customer
            real={false}
            busy={busy}
            run={run}
          />
        </>
      ) : (
        <>
          <small>
            {paused
              ? "O cliente pausou a conversa. Aguarde a mensagem VOLTAR."
              : offline
                ? "WhatsApp desconectado. Aguarde a reconexão."
                : manual
                  ? (real ? "Envio real pelo WhatsApp. " : "Teste local. ") +
                    "A Lia está pausada só nesta conversa."
                  : offer
                    ? "Ao assumir, você encerra a proposta em aberto."
                    : "Assuma para responder pessoalmente. A Lia ficará em pausa."}
          </small>
          {manual && !paused && (
            <Composer
              key={view}
              path={path + "/reply"}
              customer={false}
              real={real}
              busy={busy || offline}
              run={run}
            />
          )}
        </>
      )}
    </>
  );
}
function ServiceForm({
  p,
  run,
  busy,
}: {
  p?: Service;
  run: Run;
  busy: boolean;
}) {
  const [data, update] = useState({
    name: p?.name || "",
    staff: p?.staff || "",
    duration: String(p?.duration || 60),
    price: String((p?.price || 0) / 100),
    cost: String((p?.cost || 0) / 100),
    minimum: String((p?.minimum ?? 2500) / 100),
    fee: String((p?.fee ?? 2500) / 100),
  });
  const denom = 10000 - cents(data.fee) - cents(data.minimum),
    limit = Math.ceil((cents(data.cost) * 10000) / denom);
  const fields = {
    name: "Serviço",
    staff: "Profissional",
    duration: "Duração (min)",
    price: "Tabela (R$)",
    cost: "Insumos (R$)",
    fee: "Taxas e comissão (%)",
    minimum: "Margem mínima (%)",
  };
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        run(
          "services/" + (p?.sku || "new"),
          {
            ...data,
            duration: Number(data.duration),
            price: cents(data.price),
            cost: cents(data.cost),
            fee: cents(data.fee),
            minimum: cents(data.minimum),
          },
          "PUT",
        );
      }}
    >
      <div className="fields">
        {(Object.keys(fields) as (keyof typeof fields)[]).map((k) => (
          <label key={k}>
            {fields[k]}
            <input
              type={k === "name" || k === "staff" ? "text" : "number"}
              required
              min={k === "duration" ? 15 : 0}
              step={k === "duration" ? 1 : 0.01}
              value={data[k]}
              onChange={(e) => update({ ...data, [k]: e.target.value })}
            />
          </label>
        ))}
      </div>
      <p className="note">
        {denom > 0
          ? "Preço mínimo de " +
            brl(limit) +
            (limit > cents(data.price) ? " · indisponível na tabela atual" : "")
          : "Taxas e margem devem somar menos de 100%."}
      </p>
      <button className="primary" disabled={busy || denom <= 0}>
        Salvar serviço
      </button>
    </form>
  );
}
function Agenda({
  s,
  open,
  settings,
}: {
  s: State;
  open: (id: number) => void;
  settings: () => void;
}) {
  const [date, pick] = useState(s.today),
    [staff, filter] = useState(""),
    [sku, service] = useState(s.services[0].sku),
    [week, setWeek] = useState(false);
  const [slots, setSlots] = useState<string[] | null>(null);
  const days = Array.from({ length: 7 }, (_, i) => shift(date, i));
  const visits = s.bookings
    .filter(
      (b) =>
        (week ? days.includes(b.day) : date === b.day) &&
        (!staff || staff === b.staff),
    )
    .reverse();
  useEffect(() => {
    let live = true;
    setSlots(null);
    fetch("/api/slots?sku=" + sku + "&day=" + date)
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((x) => {
        if (live) setSlots(x);
      })
      .catch(() => {
        if (live) setSlots(["Não foi possível consultar."]);
      });
    return () => {
      live = false;
    };
  }, [date, sku, s]);
  return (
    <>
      <div className="row wrap">
        <div className="buttons">
          <button
            aria-label="Anterior"
            onClick={() => pick(shift(date, week ? -7 : -1))}
          >
            <ChevronLeft />
          </button>
          <input
            aria-label="Data"
            type="date"
            value={date}
            onChange={(e) => {
              if (e.target.value) pick(e.target.value);
            }}
          />
          <button
            aria-label="Próximo"
            onClick={() => pick(shift(date, week ? 7 : 1))}
          >
            <ChevronRight />
          </button>
          <button onClick={() => pick(s.today)}>Hoje</button>
        </div>
        <div className="buttons">
          <button
            className={!week ? "soft" : ""}
            onClick={() => setWeek(false)}
          >
            Dia
          </button>
          <button className={week ? "soft" : ""} onClick={() => setWeek(true)}>
            7 dias
          </button>
          <select
            aria-label="Profissional"
            value={staff}
            onChange={(e) => filter(e.target.value)}
          >
            <option value="">Toda a equipe</option>
            {Array.from(
              new Set([...s.services, ...s.bookings].map((p) => p.staff)),
            ).map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
        </div>
      </div>
      <div className="grid">
        <section>
          <h2>Atendimentos · {visits.length}</h2>
          <List items={visits} open={open} today={s.today} />
        </section>
        <section>
          <h2>Horários livres · {short(date)}</h2>
          <select
            aria-label="Ver disponibilidade"
            value={sku}
            onChange={(e) => service(e.target.value)}
          >
            {s.services.map((p) => (
              <option key={p.sku} value={p.sku}>
                {p.name} · {p.staff}
              </option>
            ))}
          </select>
          <div className="buttons slots">
            {slots
              ? slots.length
                ? slots.map((h) => <span key={h}>{h}</span>)
                : "Sem horários disponíveis."
              : "Consultando…"}
          </div>
          <button className="soft" onClick={settings}>
            <SlidersHorizontal /> Serviços e custos
          </button>
        </section>
      </div>
    </>
  );
}
function App() {
  const [s, set] = useState<State>(),
    [online, connect] = useState(false),
    [page, go] = useState(0),
    [modal, open] = useState<Modal>(null),
    [editing, edit] = useState<Service>();
  const [busy, wait] = useState(false),
    [error, fail] = useState("");
  const [billKey, key] = useState(crypto.randomUUID());
  useEffect(() => {
    let closed = false,
      ws: WebSocket,
      timer: number;
    function listen() {
      ws = new WebSocket((location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/ws");
      ws.onmessage = (e) => {
        set(JSON.parse(e.data));
        connect(true);
      };
      ws.onclose = () => {
        connect(false);
        if (!closed) timer = window.setTimeout(listen, 900);
      };
    }
    listen();
    return () => {
      closed = true;
      ws.close();
      clearTimeout(timer);
    };
  }, []);
  useEffect(() => {
    fail("");
  }, [modal, page]);
  function close() {
    open(null);
  }
  const run: Run = async (path, body = {}, method = "POST", hide = true) => {
    if (busy || !online) return false;
    wait(true);
    fail("");
    try {
      await call(path, body, method);
      if (hide) close();
      return true;
    } catch (e) {
      fail(e instanceof Error ? e.message : "Falha ao salvar.");
      return false;
    } finally {
      wait(false);
    }
  };
  if (!s) return <main role="status">Conectando à Ópria…</main>;
  const m = s.money,
    today = s.bookings.filter(
      (b) => b.day === s.today && b.status !== "Cancelado",
    );
  const upcoming = s.bookings
    .filter(
      (b) =>
        b.status === "Agendado" &&
        (b.day > s.today || (b.day === s.today && b.start >= s.minute)),
    )
    .reverse();
  const pending = s.bookings.filter(
      (b) => b.status !== "Cancelado" && !paid(b),
    ),
    bills = s.expenses.filter((e) => !e.paid);
  const current = s.bookings.find((b) => b.id === modal);
  const waiting = s.threads.filter((t) => t.waiting).length;
  const month = day(s.today).toLocaleDateString("pt-BR", {
    month: "long",
    year: "numeric",
  });
  const warning =
    !online || error ? (
      <p className="error" role="alert">
        {online ? error : "Reconectando… aguarde para salvar."}
      </p>
    ) : null;
  const op = (name: string) => run("bookings/" + modal + "/" + name);
  return (
    <>
      <header>
        <div className="shell">
          <button className="brand" onClick={() => go(0)}>
            ópria.
          </button>
          <nav>
            {nav.map(([name, Icon], i) => (
              <button
                key={name}
                aria-current={page === i ? "page" : undefined}
                onClick={() => {
                  go(i);
                  scrollTo(0, 0);
                }}
              >
                <Icon />
                {name}
              </button>
            ))}
          </nav>
          <div className="buttons">
            <span className={"status " + (s.wa === "Conectado" ? "ok" : "")}>
              WhatsApp · {s.wa}
            </span>
            <button aria-label="Configurações" onClick={() => open("settings")}>
              <Settings2 />
            </button>
          </div>
        </div>
      </header>
      <main className="shell">
        <div className="row heading">
          <div>
            <small>Clínica Orla</small>
            <h1>
              {
                ["Visão geral", "Agenda", "Dinheiro", "Crédito para crescer"][
                  page
                ]
              }
            </h1>
          </div>
          <button className="primary" onClick={() => open("chat")}>
            <MessagesSquare />
            Conversas
            {waiting > 0 && <i title={waiting + " aguardando resposta"} />}
          </button>
        </div>
        {!modal && warning}
        {page === 0 && (
          <>
            <div className="grid">
              <Hero s={s} />
              <section className="summary">
                <div className="row">
                  <h2>{month}</h2>
                  <button aria-label="Ver dinheiro" onClick={() => go(2)}>
                    <ArrowUpRight />
                  </button>
                </div>
                <Amount title="Resultado do mês" value={m.result} />
                <Amount title="A receber" value={m.due} />
                <Amount title="A pagar" value={m.bills} />
              </section>
            </div>
            {s.offers?.map((o) => (
              <div key={o.peer} className="note wrap">
                <MessagesSquare />
                <div>
                  <b>
                    {o.peer === "web" ? "Chat web" : "WhatsApp"} · {o.name} ·{" "}
                    {short(o.day)} às {time(o.start)}
                  </b>
                  <br />
                  Proposta de {brl(o.offer)} · Mínimo atual de {brl(o.floor)} ·{" "}
                  {o.offer < o.floor
                    ? "Abaixo da margem mínima"
                    : "Aguardando confirmação"}
                </div>
                <button
                  onClick={() => {
                    edit(o);
                    open("service");
                  }}
                >
                  Revisar custos
                  <ChevronRight />
                </button>
              </div>
            ))}
            <div className="note">
              <Lightbulb />
              {m.advances > 0
                ? brl(m.advances) +
                  " já entraram como adiantamento. A receita só conta ao concluir o serviço."
                : m.due > 0
                  ? "Há " +
                    brl(m.due) +
                    " a receber em " +
                    pending.length +
                    (pending.length === 1
                      ? " atendimento."
                      : " atendimentos.") +
                    " Confira os pagamentos pendentes."
                  : "Os pagamentos estão em dia."}
              <button onClick={() => go(2)} aria-label="Ver pagamentos">
                <ArrowRight />
              </button>
            </div>
            <div className="grid">
              <section>
                <div className="row">
                  <h2>Próximos horários</h2>
                  <button className="link" onClick={() => go(1)}>
                    Ver agenda
                    <ChevronRight />
                  </button>
                </div>
                <small>
                  {short(s.today)} · {today.length} atendimentos hoje ·{" "}
                  {today.filter((b) => b.status === "Realizado").length}{" "}
                  realizados
                </small>
                <List
                  items={upcoming.slice(0, 4)}
                  open={open}
                  today={s.today}
                />
              </section>
              <section>
                <div className="row">
                  <h2>Últimos registros</h2>
                  <ReceiptText />
                </div>
                <Entries s={s} n={4} />
              </section>
            </div>
          </>
        )}
        {page === 1 && (
          <Agenda s={s} open={open} settings={() => open("settings")} />
        )}
        {page === 2 && (
          <>
            <div className="row wrap">
              <h2 className="month">{month}</h2>
              <button
                className="soft"
                onClick={() => {
                  key(crypto.randomUUID());
                  open("expense");
                }}
              >
                <Plus />
                Nova despesa
              </button>
            </div>
            <div className="grid">
              <div>
                <Hero s={s} />
                <section>
                  <h2>Resultado do mês</h2>
                  <Amount title="Serviços realizados" value={m.revenue} />
                  <Amount title="Insumos, taxas e comissões" value={-m.costs} />
                  <Amount title="Despesas incorridas" value={-m.overhead} />
                  <Amount title="Resultado" value={m.result} />
                </section>
                <section>
                  <h2>Quanto sobra de cada venda</h2>
                  <small>
                    Média por atendimento realizado no mês, antes das despesas
                    fixas.
                  </small>
                  {s.contributions.map((r) => (
                    <Amount
                      key={r.name}
                      title={r.name + " · " + r.count}
                      value={Math.round(r.gain / r.count)}
                    />
                  ))}
                  {!s.contributions.length && <p>Nenhum serviço realizado.</p>}
                </section>
              </div>
              <div>
                <section>
                  <h2>Contas em aberto</h2>
                  <Amount title="A receber" value={m.due} />
                  <List items={pending} open={open} today={s.today} />
                  <Amount title="A pagar" value={m.bills} />
                  {bills.map((e) => (
                    <div className="row bill" key={e.id}>
                      <div>
                        {e.title}
                        <small>
                          D{e.id} · {brl(e.amount)}
                        </small>
                      </div>
                      <button
                        disabled={busy}
                        className="soft"
                        onClick={() => run("expenses/" + e.id + "/settle")}
                      >
                        Dar baixa
                      </button>
                    </div>
                  ))}
                  <small>Baixas simuladas, sem transferências reais.</small>
                </section>
                <section>
                  <h2>Agenda em aberto</h2>
                  <Amount title="Valor contratado" value={m.contracted} />
                  <Amount title="Adiantamentos" value={m.advances} />
                  <small>
                    A receita só entra no resultado quando o serviço é
                    realizado.
                  </small>
                </section>
              </div>
            </div>
            <section>
              <details>
                <summary>Todos os registros · {s.ledger.length}</summary>
                <Entries s={s} />
              </details>
            </section>
          </>
        )}
        {page === 3 && <Credit revision={s} key={s.monthlyDebt} />}
        <footer>
          {page !== 3 && "Dados fictícios · "}Horário de Brasília ·{" "}
          {online ? "Atualização ao vivo" : "Reconectando"}
        </footer>
      </main>
      {modal && (
        <Sheet
          title={
            current
              ? "Atendimento A" + current.id
              : modal === "settings"
                ? "Serviços e ajustes"
                : modal === "service"
                  ? editing
                    ? "Editar serviço"
                    : "Novo serviço"
                  : modal === "expense"
                    ? "Nova despesa"
                    : "Conversas"
          }
          close={close}
        >
          {warning}
          {modal === "chat" && <Chat s={s} run={run} busy={busy || !online} />}
          {modal === "settings" && (
            <>
              {s.services.map((p) => (
                <button
                  key={p.sku}
                  className="visit"
                  onClick={() => {
                    edit(p);
                    open("service");
                  }}
                >
                  <div>
                    {p.name}
                    <small>
                      {p.staff} · {p.duration} min · {brl(p.price)}
                    </small>
                    <small>
                      Insumos {brl(p.cost)} · Mínimo {brl(p.floor)}
                    </small>
                  </div>
                  <ChevronRight />
                </button>
              ))}
              <button
                className="soft"
                onClick={() => {
                  edit(undefined);
                  open("service");
                }}
              >
                <Plus />
                Novo serviço
              </button>
              <h3>Integrações</h3>
              {s.canPair && s.wa !== "Conectado" && (
                <button className="primary" onClick={() => window.open("/parear", "_blank", "noopener,noreferrer")}>
                  <MessagesSquare /> Conectar WhatsApp
                </button>
              )}
              <p>
                WhatsApp · {s.wa}
                <br />
                Assistente · {s.ai}
                <br />
                Pagamentos · {s.pay}
                <br />
                Agenda local ·{" "}
                {s.erp === "Local" ? "Omie não configurado" : s.erp}
              </p>
              <small>
                Em Conversas, veja se a IA escreveu ou interpretou cada
                mensagem. Como alternativa, o atendimento usa regras.
              </small>
              <a target="_blank" rel="noreferrer" href="/parear">
                Pareamento privado ↗
              </a>
            </>
          )}
          {modal === "service" && (
            <ServiceForm p={editing} run={run} busy={busy} />
          )}
          {modal === "expense" && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const d = new FormData(e.currentTarget);
                run("expenses", {
                  title: d.get("title"),
                  amount: cents(String(d.get("amount"))),
                  key: billKey,
                });
              }}
            >
              <label>
                Descrição
                <input name="title" required maxLength={80} />
              </label>
              <label>
                Valor (R$)
                <input
                  name="amount"
                  required
                  type="number"
                  min="0.01"
                  step="0.01"
                />
              </label>
              <p>Conta já incorrida. Só sai do caixa ao dar baixa.</p>
              <button disabled={busy} className="primary">
                Registrar despesa
              </button>
            </form>
          )}
          {current && (
            <>
              <h3>{current.name}</h3>
              <p>
                {short(current.day)} às {time(current.start)} · {current.staff}{" "}
                · {current.duration} min
                <br />
                {channel(current)} · {current.status}
              </p>
              <Amount title="Valor combinado" value={current.price} />
              <Amount
                title="Insumos e comissões"
                value={current.price - current.gain}
              />
              <Amount title="Quanto sobra" value={current.gain} />
              <p>
                Pagamento ·{" "}
                {current.status === "Cancelado" &&
                current.payment === "Pendente"
                  ? "Cancelado"
                  : current.payment}
              </p>
              {current.checkout && (
                <details>
                  <summary>Pix de teste · Asaas Sandbox</summary>
                  <p>{current.checkout}</p>
                </details>
              )}
              <div className="buttons">
                {current.status !== "Cancelado" &&
                  current.payment !== "Estornado" &&
                  !paid(current) && (
                    <button
                      className="primary"
                      disabled={busy}
                      onClick={() =>
                        op(s.pay === "Simulação" ? "simulate" : "pix")
                      }
                    >
                      {s.pay === "Simulação"
                        ? "Simular recebimento"
                        : current.charge
                          ? "Consultar Pix"
                          : "Gerar Pix de teste"}
                    </button>
                  )}
                {current.status === "Agendado" && (
                  <>
                    <button
                      className="soft"
                      disabled={busy}
                      hidden={current.payment === "Estornado"}
                      onClick={() => op("done")}
                    >
                      <Check />
                      Simular realização
                    </button>
                    {current.payment === "Simulado" ? (
                      <button onClick={() => op("refund")} disabled={busy}>
                        Estornar simulação
                      </button>
                    ) : (
                      ["Pendente", "Estornado"].includes(current.payment) && (
                        <button
                          className="danger"
                          disabled={busy}
                          onClick={() => {
                            if (confirm("Cancelar este horário?")) op("cancel");
                          }}
                        >
                          Cancelar horário
                        </button>
                      )
                    )}
                  </>
                )}
              </div>
              <small>
                Ambiente de demonstração. A realização simulada conta neste mês,
                mesmo para uma data futura.
              </small>
            </>
          )}
        </Sheet>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
