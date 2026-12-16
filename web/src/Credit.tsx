import { useEffect, useState } from "react";
import {
  Pencil,
  Info,
  ChevronDown,
  SlidersHorizontal,
  History,
  Calculator,
  Percent,
  CalendarDays,
  TrendingDown,
  RotateCcw,
} from "lucide-react";
import { brl, call, cents, day, type Simulation } from "./api";
import { Sheet } from "./Sheet";
import "./credit.css";

const initial = {
  amount: 1500000,
  months: 24,
  rate: 200,
  debt: 50000,
  stress: 1000,
};
type Terms = typeof initial;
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
            Use as parcelas de outras dívidas. A queda reduz apenas as entradas,
            mantendo as despesas.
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
          Usamos a média de entradas menos saídas de seis meses completos. Com a
          queda de {pct(terms.stress)}, as despesas continuam iguais.
          Agendamentos futuros ficam fora da conta.
        </p>
        <div className="comparison">
          <span></span>
          <b>Histórico</b>
          <b>Com queda</b>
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
          Depois, descontamos as parcelas atuais de {brl(terms.debt)}. O que
          sobra define a maior parcela nova nesta simulação.
        </p>
        <p>
          O valor máximo é o valor presente dessas parcelas, com os juros e o
          prazo escolhidos. O total usa as parcelas antes de arredondar, por
          isso pode haver diferença de centavos.
        </p>
        <small>
          Não há contratação. Uma eventual concessão dependeria da análise de
          uma instituição autorizada.
        </small>
      </details>
      <details>
        <summary>
          <History />
          Histórico fictício de 6 meses
          <ChevronDown />
        </summary>
        <div className="comparison">
          <span>Mês</span>
          <b>Entrou</b>
          <b>Saiu</b>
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

export function Credit() {
  const [terms, set] = useState(initial);
  const [edit, open] = useState<Edit>();
  const [snapshot, show] = useState<{ terms: Terms; result: Simulation }>();
  const [failed, fail] = useState(false);
  useEffect(() => {
    let active = true;
    fail(false);
    const timer = setTimeout(
      () =>
        call("credit", terms)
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
  }, [terms]);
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
        Ainda faltam dados. A simulação precisa de seis meses completos de
        entradas e saídas.
      </section>
    );
  const { stress, quote } = result;
  const limit = stress.value;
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
      <small className="disclosure">
        <Info size={16} />
        Simulação com dados fictícios. Não é oferta nem aprovação de crédito.
      </small>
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
              Com essas condições, não há espaço para uma nova parcela.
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
            Juros mensais<b>{pct(applied.rate)}</b>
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
            , o caixa antes das parcelas seria de <b>{brl(stress.cash)}</b> por
            mês.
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
