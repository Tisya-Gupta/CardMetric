/**
 * Money and quantities arrive as decimal strings and are formatted as strings.
 * The web app never does arithmetic on them: every figure on screen comes from the API.
 */
export function groupIndian(digits: string): string {
  if (digits.length <= 3) return digits;
  const tail = digits.slice(-3);
  const head = digits.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ",");
  return `${head},${tail}`;
}

function split(value: string): { sign: string; whole: string; fraction: string } {
  const negative = value.startsWith("-");
  const [whole, fraction = ""] = value.replace(/^[-+]/, "").split(".");
  return { sign: negative ? "−" : "", whole: whole.replace(/^0+(?=\d)/, ""), fraction };
}

export function formatINR(value: string): string {
  const { sign, whole, fraction } = split(value);
  const paise = fraction.padEnd(2, "0").slice(0, 2);
  return `${sign}₹${groupIndian(whole)}${paise === "00" ? "" : `.${paise}`}`;
}

export function formatQuantity(value: string): string {
  const { sign, whole, fraction } = split(value);
  const trimmed = fraction.replace(/0+$/, "");
  return `${sign}${groupIndian(whole)}${trimmed ? `.${trimmed}` : ""}`;
}

/** A value per point keeps at least two decimals: "0.5" becomes "₹0.50". */
export function formatRate(value: string): string {
  const { sign, whole, fraction } = split(value);
  return `${sign}₹${groupIndian(whole)}.${fraction.replace(/0+$/, "").padEnd(2, "0")}`;
}

export function isZero(value: string | null | undefined): boolean {
  return !value || /^-?0*(\.0*)?$/.test(value);
}

export function isNegative(value: string): boolean {
  return value.startsWith("-") && !isZero(value);
}

const dateFormat = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" });

/** Business dates are Indian calendar dates (YYYY-MM-DD) and must not shift with the browser time zone. */
export function formatDate(value: string): string {
  const [year, month, day] = value.slice(0, 10).split("-").map(Number);
  return dateFormat.format(new Date(year, month - 1, day));
}

export function formatInstant(value: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
  }).format(new Date(value));
}

/** Today's date in India as YYYY-MM-DD. */
export function todayIST(now: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(now);
}

export function addDays(date: string, days: number): string {
  const [year, month, day] = date.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day + days)).toISOString().slice(0, 10);
}

export function plural(count: number, one: string, many = `${one}s`): string {
  return `${count} ${count === 1 ? one : many}`;
}
