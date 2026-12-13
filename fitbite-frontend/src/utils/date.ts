const WIB_TIME_ZONE = "Asia/Jakarta";

export const getWibTodayKey = (): string => {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: WIB_TIME_ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  const values = Object.fromEntries(parts.map(({ type, value }) => [type, value]));
  return `${values.year}-${values.month}-${values.day}`;
};

export const shiftDateKey = (dateKey: string, days: number): string => {
  const date = new Date(`${dateKey}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
};

export const formatWibDate = (
  dateKey: string,
  options: Intl.DateTimeFormatOptions,
): string =>
  new Intl.DateTimeFormat("id-ID", {
    ...options,
    timeZone: WIB_TIME_ZONE,
  }).format(new Date(`${dateKey}T00:00:00+07:00`));

export const isValidDateKey = (dateKey: string): boolean => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(dateKey)) return false;
  const date = new Date(`${dateKey}T00:00:00Z`);
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === dateKey;
};
