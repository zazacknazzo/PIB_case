import { useEffect, useState } from "react";
import {
  Pencil,
  ArrowDown,
  ChevronDown,
  SlidersHorizontal,
  History,
  Calculator,
  Percent,
  CalendarDays,
  TrendingDown,
  RotateCcw,
} from "lucide-react";
import { brl, call, cents, day, type Simulation, type State } from "./api";
import { Sheet } from "./Sheet";
import "./credit.css";

const defaults = {
  amount: 1500000,
  months: 24,
  rate: 200,
  stress: 1000,
};
type Terms = typeof defaults & { debt: number };
type Edit = "amount" | "months" | "scenario";
const presets = [6, 12, 18, 24, 36];
const pct = (n: number) => (n / 100).toLocaleString("pt-BR") + "%";

function Editor({
  kind,
  terms,
  limit,
  save,
  close,
}: {
  kind: Edit;
  terms: Terms;
  limit: number;
  save: (v: Terms) => void;
  close: () => void;
}) {
  const [error, fail] = useState("");
  const fields = {
    amount: ["Valor a simular (R$)", limit],
    months: ["Prazo (meses)", 120],
    rate: ["Juros mensais (%)", 10000],
    debt: ["Parcelas atuais (R$/mês)", 99999999],
    stress: ["Queda nas entradas (%)", 10000],
  } as const;
  const keys: (keyof Terms)[] =
    kind === "scenario" ? ["rate", "debt", "stress"] : [kind];
  return (
    <Sheet
      title={
        {
          amount: "Editar valor",
          months: "Outro prazo",
          scenario: "Ajustar cenário",
        }[kind]
      }
      close={close}
    >
      <form
        className="credit-form"
        onSubmit={(e) => {
          e.preventDefault();
          const form = new FormData(e.currentTarget);
          const next = { ...terms };
          for (const key of keys) {
            const raw = String(form.get(key)).trim();
            const money = key === "amount" || key === "debt";
            const str =
              money && /^\d{1,3}(\.\d{3})+(,\d{1,2})?$/.test(raw)
                ? raw.replaceAll(".", "")
                : raw;
            const integer = key === "months";
            const num = integer ? Number(str) : cents(str);
            if (
              !(integer ? /^\d+$/ : /^\d+([.,]\d{1,2})?$/).test(str) ||
              num > fields[key][1] ||
              num < (integer ? 1 : 0)
            ) {
              fail(
                integer
                  ? "Escolha de 1 a 120 meses."
                  : key === "amount"
                    ? "Digite um valor de R$ 0 até " + brl(limit) + "."
                    : key === "debt"
                      ? "Informe de R$ 0 a R$ 999.999,99."
                      : "Informe uma porcentagem de 0 a 100, com até duas casas decimais.",
              );
              return;
            }
            next[key] = num;
          }
          save(next);
        }}
      >
        {keys.map((key, index) => (
          <label key={key}>
            {fields[key][0]}
            <input
              required
              autoFocus={index === 0}
              onFocus={(e) => e.target.select()}
              name={key}
              inputMode={key === "months" ? "numeric" : "decimal"}
              onChange={() => fail("")}
              defaultValue={
                key === "months"
                  ? terms.months
                  : String(
                      (key === "amount"
                        ? Math.min(terms.amount, limit)
                        : terms[key]) / 100,
                    ).replace(".", ",")
              }
            />
          </label>
        ))}
        {kind === "amount" && (
          <small>Máximo estimado de {brl(limit)} para este cenário.</small>
        )}
        {kind === "scenario" && (
          <small>
            Informe o total mensal das outras dívidas. Usamos o mesmo valor em
            todos os meses.
          </small>
        )}
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <button className="primary">Aplicar</button>
      </form>
    </Sheet>
  );
}

const month = (d: string) =>
  day(d).toLocaleDateString("pt-BR", { month: "short", year: "numeric" });
const percentage = (n: number | null) =>
  n === null ? "sem histórico" : pct(n);

function Scenarios({ result }: { result: Simulation }) {
  const values = [result.stress.cash, result.base.cash, result.optimistic.cash];
  const max = Math.max(1, ...values.map(Math.abs));
  return (
    <section className="scenarios" id="cenarios">
      <div>
        <h2>Caixa antes das parcelas</h2>
        <small>Menor valor mensal em cada cenário</small>
      </div>
      <div>
        {values.map((v, i) => (
          <div className="scenario-bar" key={i}>
            <span>{["Adverso", "Base", "Otimista"][i]}</span>
            <i>
              <i
                style={{
                  width: (Math.abs(v) / max) * 100 + "%",
                  background: v < 0 ? "#a04430" : undefined,
                }}
              />
            </i>
            <b>{brl(v)}</b>
          </div>
        ))}
      </div>
    </section>
  );
}

function Explanation({ result, terms }: { result: Simulation; terms: Terms }) {
  return (
    <div className="credit-more">
      <details>
        <summary>
          <Calculator />
          Como calculamos a estimativa
          <ChevronDown />
        </summary>
        <p>
          Partimos de seis meses completos da Clínica Orla e ajustamos a
          projeção com os recebimentos e pagamentos deste mês. A previsão cobre{" "}
          {result.projection.length} meses. No cenário adverso, o mês que limita
          a parcela é {month(result.factors.weakest)}.
        </p>
        <p>
          As entradas comuns caem {pct(terms.stress)} e os custos sobem{" "}
          {pct(result.policy.costPressure)}. Na agenda, aplicamos uma única
          redução de {pct(Math.max(terms.stress, result.policy.cancellations))}{" "}
          por cancelamentos. No cenário otimista, as entradas comuns crescem{" "}
          {pct(result.policy.upside)}.
        </p>
        <p>
          {result.factors.measurable ? (
            <>
              Consideramos {pct(result.factors.weight)} do valor agendado ainda
              a receber. Usamos a realização de{" "}
              {percentage(result.factors.operations.realization)}, o recebimento
              de {percentage(result.factors.operations.collection)} e uma margem
              de segurança de {pct(result.policy.haircut)}.
            </>
          ) : (
            "Ainda não há histórico de realização e recebimento. Desconsideramos as entradas da agenda."
          )}{" "}
          Horários reservados substituem parte da previsão. Adiantamentos já
          recebidos ficam fora das entradas futuras.
        </p>
        <p>
          Reservamos {brl(result.factors.needs)} por mês para impostos, capital
          de giro e retiradas. As contas em aberto de{" "}
          {brl(result.factors.bills)} reduzem o caixa do primeiro mês.{" "}
          {result.factors.reserve === null
            ? "Reserva de caixa não informada."
            : "Reserva informada de " + brl(result.factors.reserve) + "."}
        </p>
        <p>
          Ajuste de tendência de {brl(result.factors.trend)} por mês. Variação
          das entradas de {percentage(result.factors.volatility)}. Ocupação do
          mês de {percentage(result.factors.operations.occupancy)}, margem dos
          serviços realizados de {percentage(result.factors.operations.margin)}{" "}
          e participação do principal serviço de{" "}
          {percentage(result.factors.operations.concentration)}.
        </p>
        <div className="comparison">
          <span></span>
          <b>Base</b>
          <b>Adverso</b>
          {(["cash", "payment", "value"] as const).map((k, i) => (
            <div key={k}>
              <span>
                {["Caixa mensal", "Parcela máxima", "Valor máximo"][i]}
              </span>
              <b>{brl(result.base[k])}</b>
              <b>{brl(result.stress[k])}</b>
            </div>
          ))}
        </div>
        <p>
          Dividimos o caixa mensal por {result.coverage} para deixar uma folga.
          Depois, descontamos as parcelas atuais de {brl(terms.debt)},
          constantes durante o prazo. O que sobra define a maior parcela nova
          nesta simulação.
        </p>
        <p>
          O valor máximo é o valor presente dessas parcelas, com os juros e o
          prazo escolhidos. O total usa as parcelas antes de arredondar, por
          isso pode haver diferença de centavos.
        </p>
        <small>
          Cálculo de {new Date(result.calculated).toLocaleString("pt-BR")}, com
          fechamentos demonstrativos importados e registros da agenda e do
          caixa.
        </small>
      </details>
      <details>
        <summary>
          <CalendarDays />
          Projeção mês a mês
          <ChevronDown />
        </summary>
        <div className="comparison">
          <span>Mês</span>
          <b>Base</b>
          <b>Adverso</b>
          {result.projection.map((r) => (
            <div key={r.month}>
              <span>{month(r.month)}</span>
              <b>{brl(r.base)}</b>
              <b>{brl(r.stress)}</b>
            </div>
          ))}
        </div>
      </details>
      <details>
        <summary>
          <History />
          Histórico de {result.history.length} meses
          <ChevronDown />
        </summary>
        <div className="comparison">
          <span>Mês</span>
          <b>Entrou</b>
          <b>Gastos e reservas</b>
          {result.history.map((h) => (
            <div key={h.month}>
              <span>
                {day(h.month).toLocaleDateString("pt-BR", {
                  month: "short",
                  year: "2-digit",
                })}
              </span>
              <b>{brl(h.income)}</b>
              <b>{brl(h.out)}</b>
            </div>
          ))}
        </div>
      </details>
    </div>
  );
}

export function Credit({ revision }: { revision: State }) {
  const initial = { ...defaults, debt: revision.monthlyDebt ?? 0 };
  const [terms, set] = useState(initial);
  const [edit, open] = useState<Edit>();
  const [snapshot, show] = useState<{ terms: Terms; result: Simulation }>();
  const [failed, fail] = useState(false);
  useEffect(() => {
    let active = true;
    fail(false);
    const timer = setTimeout(
      () =>
        call(
          "credit",
          revision.monthlyDebt === null ? { ...terms, debt: null } : terms,
        )
          .then((result) => {
            if (active) show({ terms, result });
          })
          .catch(() => {
            if (active) fail(true);
          }),
      60,
    );
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [terms, revision]);
  if (failed)
    return (
      <section role="alert">
        Não foi possível atualizar a simulação.{" "}
        <button className="soft" onClick={() => set({ ...terms })}>
          Tentar novamente
        </button>
      </section>
    );
  if (!snapshot) return <p role="status">Calculando a simulação…</p>;
  const { result, terms: applied } = snapshot;
  if (result.insufficient)
    return (
      <section role="status">
        Ainda faltam dados. {result.gaps[0]} A simulação precisa de seis meses
        completos e das parcelas atuais.
      </section>
    );
  const { stress, quote } = result;
  const limit = Math.min(99999999, stress.value);
  const value = Math.min(terms.amount, limit);
  const pending = terms !== applied;
  const unit = limit < 100000 ? 100 : 10000;
  const stop = Math.ceil(limit / unit);
  const maxCash = Math.max(stress.cash, applied.debt + quote.installment, 1);
  const parts = [
    ["Parcelas atuais", applied.debt],
    ["Nova parcela", quote.installment],
    [
      quote.remaining < 0 ? "Faltaria no mês" : "Sobraria no mês",
      quote.remaining,
    ],
  ] as const;
  const adjust = () => open("scenario");
  const close = () => open(undefined);
  return (
    <div className="credit">
      <section className="limit">
        <div>
          <h2>Seu limite estimado</h2>
          <strong>{brl(stress.value)}</strong>
          <small>
            Simulação com dados demonstrativos. Não é oferta de crédito.
          </small>
        </div>
        <div>
          <span>Parcela sustentável</span>
          <b>{brl(stress.payment)} por mês</b>
          <a href="#cenarios">
            Ver detalhes <ArrowDown size={16} />
          </a>
        </div>
      </section>
      <div className="calculator">
        <section className="choose">
          <h2>Quanto você quer simular?</h2>
          <button
            className="principal"
            aria-label={"Editar valor de " + brl(value)}
            disabled={!limit}
            onClick={() => open("amount")}
          >
            {brl(value)}
            <span>
              <Pencil size={17} />
            </span>
          </button>
          <input
            className="loan-range"
            style={{
              backgroundSize:
                (limit ? (value / limit) * 100 : 0) + "% 6px, 100% 6px",
            }}
            type="range"
            aria-label="Valor a simular"
            aria-valuetext={brl(value)}
            min={0}
            max={stop || 1}
            step={1}
            disabled={!limit}
            value={value === limit ? stop : Math.round(value / unit)}
            onChange={(e) =>
              set({
                ...terms,
                amount: Math.min(Number(e.target.value) * unit, limit),
              })
            }
          />
          <div className="row scale">
            <small>R$ 0</small>
            <small>
              Máximo estimado de <b>{brl(limit)}</b>
            </small>
          </div>
          {!limit ? (
            <p className="cap">
              {result.blocked
                ? "A reserva está abaixo do mínimo necessário."
                : "Com essas condições, não há espaço para uma nova parcela."}
            </p>
          ) : applied.amount > limit && !pending ? (
            <small className="cap">
              O valor escolhido de {brl(applied.amount)} supera o máximo deste
              cenário. Simulamos o máximo.
            </small>
          ) : null}
          <h3>Em quantas parcelas?</h3>
          <div className="durations">
            {presets.map((n) => (
              <button
                key={n}
                aria-pressed={terms.months === n}
                onClick={() => set({ ...terms, months: n })}
              >
                {n}x
              </button>
            ))}
            <button
              aria-label="Outro prazo"
              aria-pressed={!presets.includes(terms.months)}
              onClick={() => open("months")}
            >
              {presets.includes(terms.months) ? "Outro" : terms.months + "x"}
            </button>
          </div>
        </section>
        <section
          className="repay"
          aria-live="polite"
          aria-atomic="true"
          aria-busy={pending}
        >
          <svg viewBox="0 0 260 170" aria-hidden="true">
            {Array.from({ length: 17 }, (_, i) => (
              <ellipse
                key={i}
                cx="194"
                cy="-10"
                rx="96"
                ry="156"
                transform={"rotate(" + (i * 4 - 40) + " 227 78)"}
              />
            ))}
          </svg>
          <div>Parcela média estimada</div>
          <strong className="repayment">
            <span>{applied.months}x de </span>
            {brl(quote.installment)}
          </strong>
          <div className="row">
            <span>Valor simulado</span>
            <b>{brl(quote.amount)}</b>
          </div>
          <div className="row">
            <span>Juros de {pct(applied.rate)} ao mês</span>
            <b>{brl(quote.interest)}</b>
          </div>
          <div className="row full-cost">
            <span>Total a pagar</span>
            <b>{brl(quote.total)}</b>
          </div>
        </section>
        <section className="assumptions">
          <div className="row">
            <h2>Cenário da simulação</h2>
            <button className="soft" onClick={adjust}>
              <SlidersHorizontal />
              Ajustar
            </button>
          </div>
          <div className="condition">
            <Percent />
            Taxa hipotética<b>{pct(applied.rate)}</b>
          </div>
          <div className="condition">
            <CalendarDays />
            Parcelas atuais<b>{brl(applied.debt)}/mês</b>
          </div>
          <div className="condition">
            <TrendingDown />
            Queda nas entradas<b>{pct(applied.stress)}</b>
          </div>
        </section>
        <section className="impact">
          <h2>Impacto no caixa</h2>
          <small>
            {applied.stress
              ? "Com queda de " + pct(applied.stress) + " nas entradas"
              : "Sem queda nas entradas"}
            , o caixa antes das parcelas chegaria a <b>{brl(stress.cash)}</b> no
            mês mais apertado.
          </small>
          {quote.remaining >= 0 && stress.cash > 0 && (
            <div className="split" aria-hidden="true">
              {parts.map(([label, v]) => (
                <span
                  key={label}
                  style={{ width: (v / maxCash) * 100 + "%" }}
                />
              ))}
            </div>
          )}
          {parts.map(([label, v]) => (
            <div key={label} className="row portion">
              <span>{label}</span>
              <b className={v < 0 ? "danger" : ""}>{brl(Math.abs(v))}</b>
            </div>
          ))}
        </section>
      </div>
      <Scenarios result={result} />
      <Explanation result={result} terms={applied} />
      <button className="reset" onClick={() => set(initial)}>
        <RotateCcw />
        Restaurar simulação
      </button>
      {edit && (
        <Editor
          kind={edit}
          terms={terms}
          limit={limit}
          close={close}
          save={(next) => {
            set(next);
            close();
          }}
        />
      )}
    </div>
  );
}
