export type BadgeTone = 'accent' | 'success' | 'warning' | 'danger' | 'neutral'

export function toneForStatus(label: string): BadgeTone {
  const value = label.toLowerCase()
  if (/(complete|on track|resolved|accepted)/.test(value)) return 'success'
  if (/(critical|fail|error)/.test(value)) return 'danger'
  if (/(delay|attention|block|hold|high|medium)/.test(value)) return 'warning'
  if (/(progress|active|acknowledged|planning|plan ready|submitted)/.test(value)) return 'accent'
  return 'neutral'
}
