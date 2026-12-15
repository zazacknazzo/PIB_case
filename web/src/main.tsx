import { createRoot } from "react-dom/client";
import { useState, useRef, useEffect } from "react";
import {
  Activity,
  ArrowUpRight,
  ArrowDownRight,
  ArrowUp,
  Boxes,
  ChartNoAxesCombined,
  CheckCheck,
  ChevronDown,
  CircleCheck,
  CircleX,
  Globe,
  Headphones,
  Keyboard,
  LayoutGrid,
  MessagesSquare,
  Mouse,
  Package,
  Pencil,
  Plug,
  Radio,
  ReceiptText,
  ShieldCheck,
  ShoppingBag,
  SlidersHorizontal,
  Speaker,
  Wallet,
  X,
} from "lucide-react";
import "@fontsource-variable/manrope";
import "@fontsource-variable/jetbrains-mono";
import {
  brl,
  pct,
  clock,
  call,
  type State,
  type Product,
  type Order,
  type EventRow,
} from "./api";
import "./theme.css";

function Logo() {
  return (
    <svg width="31" height="31" viewBox="0 0 32 32" fill="none" aria-hidden>
      <path
        d="M3 27V9l7-5 13 17v-14l6-4v20l-7 5L9 11v13z"
        fill="currentColor"
      />
    </svg>
  );
}
const pages = ["Operação", "Catálogo", "Pedidos", "Integrações"];
const icons = [LayoutGrid, Boxes, ReceiptText, Plug];
const glyph: Record<string, typeof Mouse> = {
  AURA: Headphones,
  ORBIT: Mouse,
  WAVE: Speaker,
  PULSE: Keyboard,
};
function Item({ p }: { p: Product }) {
  const Icon = glyph[p.sku];
  return (
    <div className="flex">
      <span className="box">
        <Icon size={21} />
      </span>
      <div>
        <strong>{p.name}</strong>
        <small>{p.stock} un. em estoque</small>
      </div>
    </div>
  );
}
function Stats({ d }: { d: State }) {
  const sum = (a: Order[], k: "total" | "gain") =>
    a.reduce((v, x) => v + x[k], 0);
  const total = sum(d.orders, "total"),
    profit = sum(d.orders, "gain"),
    paid = sum(
      d.orders.filter((o) => ["Recebido", "Simulado"].includes(o.payment)),
      "total",
    );
  const metrics = [
    {
      label: "Vendas confirmadas",
      value: brl(total),
      icon: ShoppingBag,
      hint: d.orders.length + (d.orders.length === 1 ? " pedido" : " pedidos"),
      color: "purple",
    },
    {
      label: "Margem de contribuição",
      value: total ? pct((profit * 100) / total) : "—",
      icon: ChartNoAxesCombined,
      hint: brl(profit),
      color: "green",
    },
    {
      label: "A receber",
      value: brl(total - paid),
      icon: Wallet,
      hint: brl(paid) + " baixados",
      color: "gold",
    },
    {
      label: "Estoque disponível",
      value: d.products.reduce((v, p) => v + p.stock, 0) + " un.",
      icon: Package,
      hint: d.products.length + " produtos",
      color: "blue",
    },
  ];
  return (
    <div className="metrics">
      {metrics.map((m) => (
        <section key={m.label}>
          <div className="flex muted">
            <m.icon className={m.color} size={17} />
            {m.label}
          </div>
          <div className="value">{m.value}</div>
          <small>{m.hint}</small>
        </section>
      ))}
    </div>
  );
}
function Gauge({
  value,
  min,
  pass,
}: {
  value: number;
  min: number;
  pass: boolean;
}) {
  const max = Math.max(50, Math.ceil(Math.max(min + 5, value) / 10) * 10);
  const coords = (n: number, r: number) => {
    let a = ((150 + n * 240) * Math.PI) / 180;
    return [124 + r * Math.cos(a), 116 + r * Math.sin(a)];
  };
  const frac = Math.max(0, Math.min(1, value / max)),
    cut = min / max;
  const [x, y] = coords(frac, 98);
  return (
    <svg
      className="gauge"
      viewBox="0 0 248 205"
      role="img"
      aria-label={"Margem " + pct(value)}
      style={{ color: pass ? "var(--mint)" : "var(--red)" }}
    >
      {Array.from({ length: 81 }, (_, i) => {
        const [a, b] = coords(i / 80, 83),
          [c, d] = coords(i / 80, 99);
        return (
          <line
            key={i}
            x1={a}
            y1={b}
            x2={c}
            y2={d}
            strokeWidth="3"
            strokeLinecap="round"
            stroke={i / 80 <= frac ? "currentColor" : "#30333f"}
            opacity={i / 80 <= frac ? 0.45 + (0.55 * i) / (frac * 80 || 1) : 1}
          />
        );
      })}
      {(() => {
        const [a, b] = coords(cut, 76),
          [c, d] = coords(cut, 109);
        return (
          <line x1={a} y1={b} x2={c} y2={d} stroke="#fff" strokeWidth="2" />
        );
      })()}
      <circle
        cx={x}
        cy={y}
        r="6"
        fill="currentColor"
        stroke="#101219"
        strokeWidth="2"
      />
      <g textAnchor="middle">
        <text x="124" y="95" fill="#aaacbd" fontSize="11">
          Margem atual
        </text>
        <text
          x="124"
          y="131"
          fontWeight="750"
          fontSize={value < -99 ? 21 : 32}
          letterSpacing="-1.6"
          fill="currentColor"
        >
          {pct(value)}
        </text>
        <text x="124" y="160" fill="#b9bbcc" fontSize="11.5">
          Mínimo {pct(min)}
        </text>
        <text x="35" y="185" fill="#999baa" fontSize="10">
          0%
        </text>
        <text x="211" y="185" fill="#999baa" fontSize="10">
          {max}%
        </text>
      </g>
    </svg>
  );
}
type Edit = (p: Product) => void;
function Decision({
  p,
  last,
  edit,
  choose,
  d,
}: {
  p: Product;
  last?: EventRow;
  edit: Edit;
  choose: (s: string) => void;
  d: State;
}) {
  const offer = last?.metrics.price ?? p.price,
    gain = offer - p.cost - (offer * p.fee) / 10000,
    mc = (100 * gain) / offer,
    diff = offer - p.floor;
  const pass = diff >= 0 && p.stock > 0 && p.price >= p.floor;
  const changed =
    last && (last.metrics.cost !== p.cost || last.metrics.floor !== p.floor);
  const label = !p.stock
    ? "Sem estoque"
    : p.price < p.floor
      ? "Venda bloqueada"
      : pass
        ? "Dentro da margem"
        : "Abaixo da margem";
  return (
    <article className="decision">
      <header>
        <h2>
          <SlidersHorizontal />
          Decisão comercial
        </h2>
        <span className={"tag " + (pass ? "green" : "red")}>
          {pass ? <CircleCheck /> : <CircleX />}
          {label}
        </span>
      </header>
      <div className="prod row">
        <Item p={p} />
        <div className="picker">
          Trocar produto <ChevronDown size={14} />
          <select
            aria-label="Selecionar produto"
            value={p.sku}
            onChange={(e) => choose(e.target.value)}
          >
            {d.products.map((v) => (
              <option key={v.sku} value={v.sku}>
                {v.name}
              </option>
            ))}
          </select>
        </div>
      </div>
      <div className="analysis">
        <Gauge value={mc} min={p.minimum / 100} pass={pass} />
        <div className="calc">
          <div className="row">
            <span>{last ? "Última oferta" : "Preço de tabela"}</span>
            <b>{brl(offer)}</b>
          </div>
          <div className="row">
            <span>Custo unitário</span>
            <button className="money" onClick={() => edit(p)}>
              {brl(p.cost)} <Pencil size={13} />
            </button>
          </div>
          <div className="row">
            <span>Taxas ({p.fee / 100}%)</span>
            <b>{brl((offer * p.fee) / 10000)}</b>
          </div>
          <div className="row floor">
            <span>Preço mínimo</span>
            <b>{brl(p.floor)}</b>
          </div>
        </div>
      </div>
      <div className={"reason " + (pass ? "green" : "red")}>
        <ShieldCheck size={21} />
        <div>
          <strong>
            {changed
              ? "Limite recalculado"
              : !p.stock
                ? "Produto esgotado"
                : pass
                  ? "Margem protegida"
                  : "Negociação bloqueada"}
          </strong>
          <p>
            {!p.stock
              ? "Reponha o estoque para liberar a venda."
              : p.price < p.floor
                ? "O piso supera o preço de tabela. Revise o catálogo."
                : (diff === 0
                    ? "Valor no limite autorizado."
                    : brl(Math.abs(diff)) +
                      (pass ? " acima" : " abaixo") +
                      " do piso por unidade.") +
                  " Contribuição de " +
                  brl(gain) +
                  " por unidade."}
          </p>
        </div>
      </div>
      <button className="outline wide" onClick={() => edit(p)}>
        <Pencil size={15} />
        Alterar custo e limites
      </button>
    </article>
  );
}
type Run = (f: () => Promise<unknown>) => void;
function Chat({
  d,
  peer,
  setPeer,
  run,
  busy,
}: {
  d: State;
  peer: string;
  setPeer: (s: string) => void;
  run: Run;
  busy: boolean;
}) {
  const [text, set] = useState("");
  const turns = d.turns.filter((x) => x.peer === peer);
  const wa = peer !== "web";
  const talk = d.talks.find((t) => t.peer === peer);
  const stream = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (stream.current) stream.current.scrollTop = stream.current.scrollHeight;
  }, [peer, turns.length, busy]);
  function send(s: string) {
    if (!s.trim() || busy || wa) return;
    run(async () => {
      await call("chat", { key: crypto.randomUUID(), text: s });
      set("");
    });
  }
  const last = d.turns.filter((x) => x.peer !== "web").at(-1);
  const current = d.products.find((p) => p.sku === talk?.sku);
  const suggestions = talk?.paused
    ? ["VOLTAR"]
    : talk?.offer && talk.expires > Date.now() / 1000
      ? ["CONFIRMO", "Tem desconto?", "Cancelar"]
      : [
          "Fone por 450?",
          current
            ? "Por " + brl(current.floor) + "?"
            : "Qual o melhor preço do fone?",
          "Catálogo",
        ];
  return (
    <article className="chat">
      <header>
        <h2>
          <MessagesSquare />
          Atendimento
        </h2>
        <div className="tabs">
          <button
            className={wa ? "active" : ""}
            onClick={() => setPeer(last?.peer || "wa")}
          >
            <MessagesSquare size={15} />
            WhatsApp
          </button>
          <button
            className={!wa ? "active" : ""}
            onClick={() => setPeer("web")}
          >
            <Globe size={14} />
            Chat web
          </button>
        </div>
      </header>
      <div ref={stream} className="stream" aria-live="polite">
        {!turns.length && (
          <div className="empty">
            <Logo />
            <h3>{wa ? "Aguardando mensagem" : "Inicie uma negociação"}</h3>
            <p>
              {wa
                ? "A conversa do participante autorizado aparecerá aqui."
                : "Faça uma oferta pelo Fone Aura ou consulte o catálogo."}
            </p>
          </div>
        )}
        {turns.map((t) => (
          <div key={t.id} className="turn">
            <div className="client">
              <small>
                Cliente <time>{clock(t.at)}</time>
              </small>
              <div className="bubble">{t.body}</div>
            </div>
            <div className="agent">
              <span className="avatar">
                <Logo />
              </span>
              <div>
                <small>
                  Nexo <i>{t.engine}</i>
                  <time>{clock(t.at)}</time>
                </small>
                <div className="bubble">{t.reply}</div>
                {wa && (
                  <small className="receipt">
                    <CheckCheck size={13} />
                    {t.delivery}
                  </small>
                )}
              </div>
            </div>
          </div>
        ))}
        {busy && !wa && <small>Processando…</small>}
      </div>
      {wa ? (
        <div className="passive">
          <Radio size={16} />
          {d.wa === "Conectado" ? "WhatsApp conectado · Somente leitura" : d.wa}
          <button onClick={() => setPeer("web")}>
            Testar no chat <ArrowUpRight size={15} />
          </button>
        </div>
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            send(text);
          }}
        >
          <div className="quick">
            {suggestions.map((s) => (
              <button
                key={s}
                disabled={busy}
                type="button"
                onClick={() => send(s)}
              >
                {s}
              </button>
            ))}
          </div>
          <div className="compose">
            <input
              aria-label="Mensagem"
              maxLength={700}
              value={text}
              onChange={(e) => set(e.target.value)}
              placeholder="Escreva como cliente…"
            />
            <button aria-label="Enviar" disabled={busy || !text.trim()}>
              <ArrowUp size={19} />
            </button>
          </div>
        </form>
      )}
    </article>
  );
}
function History({ d }: { d: State }) {
  const [show, set] = useState(false);
  return (
    <article className="history">
      <header>
        <h2>
          <Activity />
          Atividade recente
        </h2>
        {d.events.length > 4 && (
          <button className="link" onClick={() => set(!show)}>
            {show ? "Recolher" : "Ver histórico"}
            <ChevronDown size={14} />
          </button>
        )}
      </header>
      {!d.events.length && (
        <p>As decisões e alterações de estoque serão registradas aqui.</p>
      )}
      {d.events.slice(0, show ? 100 : 4).map((e) => {
        const Icon =
          e.kind === "no"
            ? ArrowDownRight
            : e.kind === "yes"
              ? ArrowUpRight
              : e.kind === "edit"
                ? SlidersHorizontal
                : e.kind === "order"
                  ? ShoppingBag
                  : CheckCheck;
        return (
          <div className="event" key={e.id}>
            <time>{clock(e.at)}</time>
            <span
              className={
                "flex " +
                (e.kind === "no"
                  ? "red"
                  : e.kind === "yes" || e.kind === "order"
                    ? "green"
                    : "purple")
              }
            >
              <Icon size={16} />
              {e.title}
            </span>
            <span>{e.detail}</span>
            <small>
              {e.peer
                ? e.peer === "web"
                  ? "Chat web"
                  : "WhatsApp"
                : "Sistema"}
            </small>
          </div>
        );
      })}
    </article>
  );
}
function Editor({
  p,
  close,
  run,
}: {
  p: Product;
  close: () => void;
  run: Run;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  const fields = [
    ["cost", "Custo unitário (R$)"],
    ["price", "Preço de tabela (R$)"],
    ["stock", "Estoque (un.)"],
    ["minimum", "Margem mínima (%)"],
    ["fee", "Taxas variáveis (%)"],
  ] as const;
  const [v, set] = useState<Record<string, number>>(
    Object.fromEntries(fields.map(([k]) => [k, p[k]])),
  );
  const floor = Math.ceil((v.cost * 10000) / (10000 - v.minimum - v.fee));
  const [err, error] = useState("");
  return (
    <dialog ref={ref} onCancel={close}>
      <header>
        <h2>Editar {p.name}</h2>
        <button onClick={close} aria-label="Fechar">
          <X size={20} />
        </button>
      </header>
      <form
        className="edit"
        onSubmit={(e) => {
          e.preventDefault();
          run(async () => {
            try {
              await call(
                "products/" + p.sku,
                Object.fromEntries(
                  Object.entries(v).filter(
                    ([k, val]) => p[k as keyof Product] !== val,
                  ),
                ),
                "PATCH",
              );
              close();
            } catch (ex) {
              error(String(ex));
            }
          });
        }}
      >
        {fields.map(([k, title]) => {
          const unit = k === "stock" ? 1 : 100;
          return (
            <label key={k}>
              {title}
              <input
                type="number"
                required
                min={["price", "cost"].includes(k) ? 0.01 : 0}
                max={9999999 / unit}
                step={1 / unit}
                defaultValue={p[k] / unit}
                onChange={(e) =>
                  set({ ...v, [k]: Math.round(Number(e.target.value) * unit) })
                }
              />
            </label>
          );
        })}
        <div className="preview">
          Novo preço mínimo{" "}
          <b>{floor > 0 && isFinite(floor) ? brl(floor) : "Inválido"}</b>
        </div>
        <p>
          O novo limite vale imediatamente, inclusive para propostas abertas.
        </p>
        {err && <p className="red">{err}</p>}
        <button className="primary wide">Salvar alterações</button>
      </form>
    </dialog>
  );
}
function Catalog({ d, edit }: { d: State; edit: Edit }) {
  return (
    <article className="table">
      <table>
        <thead>
          <tr>
            {[
              "Produto",
              "Custo",
              "Tabela",
              "Margem mín.",
              "Taxas",
              "Piso",
              "",
            ].map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {d.products.map((p) => (
            <tr key={p.sku}>
              <td>
                <Item p={p} />
              </td>
              <td>{brl(p.cost)}</td>
              <td>{brl(p.price)}</td>
              <td>{pct(p.minimum / 100)}</td>
              <td>{pct(p.fee / 100)}</td>
              <td className="purple">{brl(p.floor)}</td>
              <td>
                <button className="outline" onClick={() => edit(p)}>
                  <Pencil size={14} />
                  Editar
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </article>
  );
}
function Orders({ d, run }: { d: State; run: Run }) {
  return (
    <article className="table">
      {d.orders.length === 0 ? (
        <div className="empty">
          <ShoppingBag />
          <h3>Nenhum pedido confirmado</h3>
          <p>Envie CONFIRMO após receber uma proposta válida.</p>
        </div>
      ) : (
        <table>
          <thead>
            <tr>
              {[
                "Pedido",
                "Itens",
                "Total",
                "Contribuição",
                "ERP",
                "Recebimento",
                "Ações",
              ].map((t) => (
                <th key={t}>{t}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {d.orders.map((o) => (
              <tr key={o.id}>
                <td>
                  #{String(o.id).padStart(4, "0")}
                  <small>
                    {o.peer === "web" ? "Chat web" : "WhatsApp"} · {clock(o.at)}
                  </small>
                </td>
                <td>
                  {o.qty} × {d.products.find((p) => p.sku === o.sku)?.name}
                </td>
                <td>{brl(o.total)}</td>
                <td className="green">{brl(o.gain)}</td>
                <td>{o.erp}</td>
                <td>
                  {o.payment}
                  <small>{o.charge || ""}</small>
                </td>
                <td>
                  {!["Simulado", "Recebido"].includes(o.payment) && (
                    <button
                      className="outline"
                      onClick={() => run(() => call("orders/" + o.id + "/pay"))}
                    >
                      {o.charge
                        ? "Conciliar"
                        : d.pay === "Simulação"
                          ? "Simular baixa"
                          : "Gerar Pix"}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </article>
  );
}
function Connections({ d, run }: { d: State; run: Run }) {
  return (
    <div className="integrations">
      {[
        [
          "WhatsApp",
          d.wa,
          "WAHA · Apenas participantes autorizados. O pareamento abre em uma janela privada.",
          <a href="/parear" target="_blank" rel="noreferrer">
            Parear aparelho ↗
          </a>,
        ],
        [
          "Inteligência",
          d.ai,
          "O modelo interpreta a intenção. O motor financeiro decide o preço e verifica a confirmação. Cada resposta mostra o mecanismo utilizado.",
        ],
        [
          "ERP Omie",
          d.erp,
          "Importação de preços de tabela por SKU e exportação de pedidos confirmados. Exige empresa de teste configurada.",
          d.erp !== "Local" && (
            <button className="outline" onClick={() => run(() => call("omie"))}>
              Atualizar preços
            </button>
          ),
        ],
        [
          "Asaas",
          d.pay,
          "Cobranças Pix e conciliação no sandbox. Na simulação, a baixa é registrada apenas neste computador.",
        ],
      ].map(([title, status, detail, ctrl]) => (
        <article key={String(title)}>
          <header>
            <h2>{title}</h2>
            <span className="tag purple">{status}</span>
          </header>
          <p>{detail}</p>
          {ctrl}
        </article>
      ))}
    </div>
  );
}
function App() {
  const [d, data] = useState<State>(),
    [online, live] = useState(false),
    [page, go] = useState(0),
    [peer, setPeer] = useState(""),
    [sku, choose] = useState("AURA"),
    [product, edit] = useState<Product>(),
    [busy, wait] = useState(false),
    [err, error] = useState("");
  const latest = d?.turns.at(-1);
  useEffect(() => {
    let socket: WebSocket,
      t: number,
      done = false;
    function open() {
      socket = new WebSocket("ws://" + location.host + "/ws");
      socket.onmessage = (m) => {
        data(JSON.parse(m.data));
        live(true);
      };
      socket.onclose = () => {
        live(false);
        if (!done) t = window.setTimeout(open, 1400);
      };
    }
    open();
    return () => {
      done = true;
      clearTimeout(t);
      socket.close();
    };
  }, []);
  useEffect(() => {
    if (latest) {
      setPeer(latest.peer);
      if (latest.sku) choose(latest.sku);
    }
  }, [latest?.id]);
  const active = peer || latest?.peer || "web";
  const run: Run = async (f) => {
    if (busy) return;
    wait(true);
    error("");
    try {
      await f();
    } catch (e) {
      error(e instanceof Error ? e.message : "Falha de conexão");
    } finally {
      wait(false);
    }
  };
  if (!d) return <div className="empty">Conectando à central…</div>;
  const p = d.products.find((x) => x.sku === sku)!;
  const last = d.events.find(
    (e) => e.peer === active && e.sku === sku && e.metrics.price,
  );
  return (
    <>
      <nav>
        <div className="shell row">
          <div className="brand flex">
            <Logo />
            Nexo
          </div>
          <div className="navlinks">
            {pages.map((s, i) => {
              const Icon = icons[i];
              return (
                <button
                  className={i === page ? "selected" : ""}
                  key={s}
                  onClick={() => go(i)}
                >
                  <Icon size={17} />
                  {s}
                </button>
              );
            })}
          </div>
          <div className="workspace flex">
            <span>PIB</span>PIB Program
          </div>
        </div>
      </nav>
      <main className="shell">
        <div className="row title">
          <div className="flex">
            <h1>
              {
                [
                  "Central de vendas",
                  "Catálogo e estoque",
                  "Pedidos e recebimentos",
                  "Integrações",
                ][page]
              }
            </h1>
            <span className={"live " + (online ? "green" : "red")}>
              <u />
              {online ? "Ao vivo" : "Reconectando"}
            </span>
          </div>
          <button className="connection" onClick={() => go(3)}>
            <Radio
              size={16}
              className={d.wa === "Conectado" ? "green" : "gold"}
            />{" "}
            WhatsApp · {d.wa}
            <ChevronDown size={14} />
          </button>
        </div>
        {page !== 3 && <Stats d={d} />}
        {page === 0 ? (
          <div className="grid">
            <Chat {...{ d, run, busy, setPeer }} peer={active} />
            <Decision {...{ d, last, p, edit, choose }} />
          </div>
        ) : page === 1 ? (
          <Catalog {...{ d, edit }} />
        ) : page === 2 ? (
          <Orders {...{ d, run }} />
        ) : (
          <Connections {...{ d, run }} />
        )}
        {page !== 3 && <History d={d} />}
        <footer>
          Nexo · Ambiente de demonstração{" "}
          <span>
            ERP {d.erp} &nbsp; / &nbsp; Pagamentos · {d.pay}
          </span>
        </footer>
      </main>
      {product && (
        <Editor p={product} close={() => edit(undefined)} run={run} />
      )}
      {err && (
        <button className="toast" onClick={() => error("")}>
          {err}
          <X size={18} />
        </button>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
