import { useState } from 'react'
import { AxiosError } from 'axios'
import dayjs, { type Dayjs } from 'dayjs'
import Box from '@mui/material/Box'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { DatePicker } from '@mui/x-date-pickers/DatePicker'

import { serverMessage } from '@/api/errors'
import { useSetRefundPaid, type LoanClosureResponse } from '@/api/queries/loans'
import { Btn, ErrorBanner, FieldLabel } from '@/components/primitives'
import { onlyValidDate } from '@/lib/dateRange'
import { fmtDate, fmtINR } from '@/lib/format'

function mapRefundError(error: unknown): string {
  if (error instanceof AxiosError) {
    if (error.code === 'ERR_NETWORK') return 'Cannot reach server. Check your connection.'
    return serverMessage(error) ?? 'Could not save the refund. Please try again.'
  }
  return 'Something went wrong. Please try again.'
}

/**
 * The refund promised when a finance was closed. Until its payment is recorded
 * it is only owed; recording it takes the money out of the cash book.
 */
export function RefundAction({ closure }: { closure: LoanClosureResponse }) {
  const setPaid = useSetRefundPaid(closure.loan_id)
  const [open, setOpen] = useState(false)
  const [paidOn, setPaidOn] = useState<Dayjs>(() => dayjs())
  const amount = fmtINR(Number(closure.refund_due_to_customer))
  const isPaid = closure.refund_paid_on !== null

  const openDialog = () => {
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur()
    setPaid.reset()
    setPaidOn(dayjs())
    setOpen(true)
  }
  const closeDialog = () => setOpen(false)
  const submit = () =>
    setPaid.mutate(isPaid ? null : paidOn.format('YYYY-MM-DD'), { onSuccess: closeDialog })

  return (
    <Box>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
        {isPaid
          ? `Refund of ${amount} paid to the customer on ${fmtDate(closure.refund_paid_on)}.`
          : `Refund of ${amount} is still owed to the customer. Record it once you have paid it.`}
      </Typography>
      <Btn variant={isPaid ? 'ghost' : 'primary'} onClick={openDialog}>
        {isPaid ? 'Mark refund as not paid' : 'Record refund payment'}
      </Btn>

      <Dialog open={open} onClose={closeDialog} maxWidth="xs" fullWidth>
        <DialogTitle>{isPaid ? 'Mark Refund as Not Paid' : 'Record Refund Payment'}</DialogTitle>
        <DialogContent>
          <Stack spacing={2.5}>
            <Typography variant="body2" color="text.secondary">
              {isPaid
                ? `${amount} goes back into the cash book and shows as owed to the customer again.`
                : `${amount} leaves the cash book on this date.`}
            </Typography>
            {!isPaid && (
              <Box>
                <FieldLabel htmlFor="refund_paid_on">Paid on</FieldLabel>
                <DatePicker
                  value={paidOn}
                  onChange={onlyValidDate(setPaidOn)}
                  format="DD MMM YYYY"
                  minDate={dayjs(closure.closure_date)}
                  maxDate={dayjs()}
                  slotProps={{
                    textField: { id: 'refund_paid_on', size: 'small', fullWidth: true },
                  }}
                />
              </Box>
            )}
            {setPaid.isError && <ErrorBanner message={mapRefundError(setPaid.error)} />}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Btn variant="ghost" onClick={closeDialog} disabled={setPaid.isPending}>
            Cancel
          </Btn>
          <Btn variant="primary" onClick={submit} loading={setPaid.isPending}>
            {isPaid ? 'Mark as not paid' : 'Record payment'}
          </Btn>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
