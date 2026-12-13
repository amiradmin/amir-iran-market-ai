export function entryIndicator(row) {
  if (row.status === 'BUY' && row.readiness === 'READY') return ['ready', 'آمادهٔ ورود'];
  if (row.status === 'AVOID') return ['blocked', 'ورود نامناسب'];
  if (row.status === 'INSUFFICIENT_DATA') return ['unknown', 'دادهٔ کافی نیست'];
  if (row.status === 'SELL' || row.status === 'HOLD') return ['unknown', 'مدیریت موقعیت'];
  return ['pending', 'هنوز آمادهٔ ورود نیست'];
}

export function evidenceIndicator(features) {
  const { relative_volume: volume, momentum } = features;
  if (volume == null) return ['unknown', 'حجم نسبی نامشخص'];
  if (volume <= 1) return ['unknown', 'حجم بالاتر از میانگین نیست'];
  if (momentum == null) return ['partial', 'حجم بالا · تغییر پایانی نامشخص'];
  if (momentum <= 0) return ['partial', 'حجم بالا · بدون رشد پایانی'];
  return ['aligned', 'حجم بالا و رشد پایانی'];
}
