import Box from '@mui/material/Box'
import FormControlLabel from '@mui/material/FormControlLabel'
import Switch from '@mui/material/Switch'
import Typography from '@mui/material/Typography'

/** Who gets the TA. On by default: it joins the books only when switched off. */
export function TaOwnerSwitch({
  id,
  taken,
  onChange,
}: {
  id: string
  taken: boolean
  onChange: (taken: boolean) => void
}) {
  return (
    <Box>
      <FormControlLabel
        control={<Switch id={id} checked={taken} onChange={(e) => onChange(e.target.checked)} />}
        label="Taken by employee"
      />
      <Typography variant="body2" color="text.secondary">
        {taken
          ? 'Not counted in business cash or income.'
          : 'Business money: counted as cash received and as income.'}
      </Typography>
    </Box>
  )
}
