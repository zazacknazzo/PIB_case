export type Service = {
  sku: string;
  name: string;
  staff: string;
  duration: number;
  price: number;
  cost: number;
  fee: number;
  minimum: number;
  floor: number;
};
export type Booking = Service & {
  id: number;
  peer: string;
  day: string;
  start: number;
  status: string;
  payment: string;
  gain: number;
  charge: string | null;
  checkout: string | null;
};
export type State = {
  monthlyDebt: number | null;
  wa: string;
  canPair: boolean;
  ai: string;
  pay: string;
  erp: string;
  today: string;
  minute: number;
  services: Service[];
  offers: (Service & {
    offer: number;
    day: string;
    start: number;
    peer: string;
  })[];
  bookings: Booking[];
  threads: { peer: string; manual: number; paused: number; waiting: number }[];
  turns: {
    id: number;
    peer: string;
    body: string;
    reply: string;
    engine: string;
    delivery: string;
    at: number;
  }[];
  money: {
    income: number;
    out: number;
    net: number;
    due: number;
    bills: number;
    result: number;
    advances: number;
    revenue: number;
    costs: number;
    overhead: number;
    contracted: number;
  };
  ledger: {
    id: number;
    at: string;
    amount: number;
    kind: string;
    title: string;
    source: string;
  }[];
  expenses: { id: number; amount: number; title: string; paid: number }[];
  contributions: {
    name: string;
    count: number;
    gain: number;
    revenue: number;
  }[];
};
export type Estimate = { cash: number; payment: number; value: number };
export type Simulation = {
  digest: string;
  insufficient?: boolean;
  gaps: string[];
  calculated: string;
  blocked: boolean;
  optimistic: Estimate;
  projection: {
    month: string;
    stress: number;
    base: number;
    optimistic: number;
    booked: number;
    capacity: number;
  }[];
  policy: {
    costPressure: number;
    cancellations: number;
    upside: number;
    haircut: number;
  };
  factors: {
    weakest: string;
    weight: number;
    measurable: boolean;
    bills: number;
    trend: number;
    volatility: number | null;
    needs: number;
    reserve: number | null;
    operations: Record<
      | "margin"
      | "concentration"
      | "realization"
      | "collection"
      | "occupancy"
      | "cancellation",
      number | null
    >;
  };
  quote: {
    amount: number;
    installment: number;
    total: number;
    interest: number;
    remaining: number;
  };
  coverage: string;
  history: { month: string; income: number; out: number }[];
  base: Estimate;
  stress: Estimate;
};
export const day = (s: string) => new Date(s.slice(0, 10) + "T12:00:00");
export const shift = (s: string, n: number) => {
  let d = day(s);
  d.setDate(d.getDate() + n);
  return d.toLocaleDateString("sv-SE");
};
export const short = (s: string) =>
  day(s).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" });
export const time = (n: number) =>
  String(Math.floor(n / 60)).padStart(2, "0") +
  ":" +
  String(n % 60).padStart(2, "0");
export const cents = (s: string) =>
  Math.round(Number(s.replace(",", ".")) * 100);
export const brl = (n: number) =>
  (n / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
export const pct = (n: number) => n.toFixed(1).replace(".", ",") + "%";
export const clock = (n: number) =>
  new Date(n * 1000).toLocaleTimeString("pt-BR", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
export async function call(path: string, body: unknown = {}, method = "POST") {
  const res = await fetch("/api/" + path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let msg = (await res.json()).detail;
    throw Error(
      typeof msg === "string" ? msg : "Verifique os dados e tente de novo.",
    );
  }
  return res.json();
}
