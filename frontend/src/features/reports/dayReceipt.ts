import type { DayReportReceipt } from '@/api/queries/reports'
import { fmtINR } from '@/lib/format'

// GPAY → GPay etc. — mirror the transaction tables' labels without importing
// the loans feature.
const MODE_LABELS: Record<string, string> = {
  CASH: 'Cash',
  GPAY: 'GPay',
  PHONEPE: 'PhonePe',
  BANK_TRANSFER: 'Bank transfer',
  OTHER: 'Other',
}

function receiptKind(r: DayReportReceipt): string {
  if (r.transaction_type === 'DOWN_PAYMENT') return 'Down payment'
  if (r.transaction_type === 'CLOSING_CHARGES') return 'Closing charges'
  return r.cycle_number != null ? `EMI · cycle #${r.cycle_number}` : 'EMI'
}

export function receiptDesc(r: DayReportReceipt): string {
  const ta = Number(r.ta_amount)
  const taNote =
    ta > 0
      ? r.ta_kept_by_collector
        ? ` · TA ${fmtINR(ta)} taken by employee`
        : ` · incl. TA ${fmtINR(ta)}`
      : ''
  return `${receiptKind(r)} · ${MODE_LABELS[r.payment_mode] ?? r.payment_mode}${taNote}`
}

/** Money the business received: TA counts only when marked as business money. */
export function receiptTotal(r: DayReportReceipt): number {
  return Number(r.amount) + (r.ta_kept_by_collector ? 0 : Number(r.ta_amount))
}
