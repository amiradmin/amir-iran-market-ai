const persianDate = new Intl.DateTimeFormat('fa-IR-u-ca-persian-nu-arabext', {
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  timeZone: 'UTC',
});

const utcClock = new Intl.DateTimeFormat('fa-IR-u-nu-arabext', {
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23',
  timeZone: 'UTC',
});

export function formatPersianDate(value) {
  if (!value) return '—';
  const instant = new Date(value);
  return Number.isNaN(instant.getTime()) ? '—' : persianDate.format(instant);
}

export function formatPersianUtcTimestamp(value) {
  if (!value) return '—';
  const instant = new Date(value);
  return Number.isNaN(instant.getTime()) ? '—' : `${persianDate.format(instant)}، ${utcClock.format(instant)}`;
}

const tehranTimestamp = new Intl.DateTimeFormat('fa-IR-u-ca-persian-nu-arabext', {dateStyle:'short',timeStyle:'medium',timeZone:'Asia/Tehran'});
export function formatPersianTehranTimestamp(value) {
  if (!value) return '—';
  const instant = new Date(value);
  return Number.isNaN(instant.getTime()) ? '—' : tehranTimestamp.format(instant);
}
// Provider expiry encoding is not yet verified. Convert only plausible Gregorian YYYYMMDD
// as an explicitly conditional display, retaining raw provenance in tooltip.
export function formatReportedExpiry(value) {
  if (typeof value !== 'string' || !/^20\d{6}$/.test(value)) return 'نامشخص';
  const iso=value.slice(0,4)+'-'+value.slice(4,6)+'-'+value.slice(6);
  const instant=new Date(iso);
  if (!Number.isFinite(instant.getTime()) || instant.toISOString().slice(0,10)!==iso) return 'نامشخص';
  return formatPersianDate(iso);
}
