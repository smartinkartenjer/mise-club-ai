// Every time in the app is Sydney time.
const SYD = "Australia/Sydney";

function partsOf(date: Date, timeZone: string) {
  const parts = new Intl.DateTimeFormat("en-AU", {
    timeZone,
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).formatToParts(date);
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? "";
  return {
    weekday: get("weekday"),
    day: get("day"),
    month: get("month"),
    year: get("year"),
    hour: get("hour"),
    minute: get("minute"),
    period: get("dayPeriod").toLowerCase().replace(/\./g, ""),
  };
}

// A delivery date like "2027-01-07" has no time. Read it as a calendar date, not a moment.
function dayParts(isoDate: string) {
  return partsOf(new Date(`${isoDate}T12:00:00Z`), "UTC");
}

/** "Thu 7 Jan" */
export function shortDate(isoDate: string) {
  const p = dayParts(isoDate);
  return `${p.weekday.slice(0, 3)} ${p.day} ${p.month.slice(0, 3)}`;
}

/** "Thursday 7 January" */
export function longDate(isoDate: string) {
  const p = dayParts(isoDate);
  return `${p.weekday} ${p.day} ${p.month}`;
}

/** "7 January" */
export function dayMonth(isoDate: string) {
  const p = dayParts(isoDate);
  return `${p.day} ${p.month}`;
}

function clock(p: ReturnType<typeof partsOf>) {
  return `${p.hour}${p.minute === "00" ? "" : `:${p.minute}`}${p.period}`;
}

/** A moment such as a cut-off: "Mon 4 Jan, 11:59pm" */
export function timeLabel(isoDateTime: string) {
  const p = partsOf(new Date(isoDateTime), SYD);
  return `${p.weekday.slice(0, 3)} ${p.day} ${p.month.slice(0, 3)}, ${clock(p)}`;
}

/** The demo clock: "Mon 4 Jan 2027, 10am" */
export function clockLabel(isoDateTime: string) {
  const p = partsOf(new Date(isoDateTime), SYD);
  return `${p.weekday.slice(0, 3)} ${p.day} ${p.month.slice(0, 3)} ${p.year}, ${clock(p)}`;
}

/** "2027-01-04T10:00" in Sydney time, the format of the demo clock presets */
export function clockValue(isoDateTime: string) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: SYD,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date(isoDateTime));
  const g = (t: string) => parts.find((p) => p.type === t)?.value ?? "";
  return `${g("year")}-${g("month")}-${g("day")}T${g("hour")}:${g("minute")}`;
}

/** The Sydney calendar date of a moment: "2027-01-07" */
export function sydneyDate(isoDateTime: string) {
  return clockValue(isoDateTime).slice(0, 10);
}

/** 10800 -> "$108.00", 121800 -> "$1,218.00" */
export function money(cents: number) {
  return `$${(cents / 100).toLocaleString("en-AU", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}
