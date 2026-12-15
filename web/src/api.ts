export type Product = {
  sku: string;
  name: string;
  cost: number;
  price: number;
  stock: number;
  minimum: number;
  fee: number;
  floor: number;
};
export type EventRow = {
  id: number;
  peer: string;
  sku: string;
  at: number;
  kind: string;
  title: string;
  detail: string;
  metrics: {
    price?: number;
    cost: number;
    floor: number;
    minimum: number;
    fee: number;
    gain: number;
  };
};
export type Order = {
  id: number;
  sku: string;
  at: number;
  peer: string;
  total: number;
  gain: number;
  qty: number;
  price: number;
  payment: string;
  erp: string;
  charge: string | null;
};
export type Turn = {
  id: number;
  peer: string;
  body: string;
  reply: string;
  at: number;
  delivery: string;
  engine: string;
  sku: string;
};
export type State = {
  products: Product[];
  events: EventRow[];
  orders: Order[];
  turns: Turn[];
  talks: {
    peer: string;
    sku: string;
    offer: number;
    expires: number;
    paused: number;
  }[];
  wa: string;
  ai: string;
  erp: string;
  pay: string;
};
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
