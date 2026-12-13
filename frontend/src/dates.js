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
  return persianDate.format(new Date(value));
}

export function formatPersianUtcTimestamp(value) {
  const instant = new Date(value);
  return `${persianDate.format(instant)}، ${utcClock.format(instant)}`;
}
