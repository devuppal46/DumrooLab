export type Query = {
  diagnosis?: string
  ingredient?: string
  min_age_at_first_use?: number
  lab_code?: string
  lab_above?: number
  lab_after_first_use?: boolean
}
export type Catalog = {
  ingredients: string[]
  units: Record<string, string>
  threshold: number
  preset: Query
}
export type Result = { status: 'ok' | 'suppressed' | 'invalid_request' | 'unavailable'; count?: number }
export type Entry = { time: number; query: Query; name: string; result?: Result; ms?: number }
type Table = {
  file: string
  total: number
  duplicates: number
  rejected: number
  excluded: number
  corrected: number
  retained: number
}
type Check = { test: string; expected: string; observed: string; passed: boolean }
export type Dashboard = {
  tables: Table[]
  rules: [string, string, number][]
  report: { passed: number; total: number; checks: Check[] } | null
}

export const diagnoses: Record<string, string> = {
  '44054006': 'Type 2 diabetes',
  '15777000': 'Prediabetes',
  '59621000': 'Hypertension',
  '195967001': 'Asthma',
  '55822004': 'Hyperlipidemia',
  '271737000': 'Anemia',
  '444814009': 'Viral sinusitis',
  '40055000': 'Chronic sinusitis',
  '49436004': 'Atrial fibrillation',
  '88805009': 'Chronic congestive heart failure',
  '53741008': 'Coronary heart disease',
  '185086009': 'Chronic obstructive bronchitis',
  '230690007': 'Stroke',
  '64859006': 'Osteoporosis',
  '237602007': 'Metabolic syndrome X',
  '10509002': 'Acute bronchitis',
  '162864005': 'Obesity',
}
export const labNames: Record<string, string> = {
  '4548-4': 'HbA1c',
  '2345-7': 'Glucose',
  '2339-0': 'Blood glucose',
  '2093-3': 'Total cholesterol',
  '18262-6': 'LDL cholesterol',
  '2085-9': 'HDL cholesterol',
  '2571-8': 'Triglycerides',
  '39156-5': 'Body mass index',
  '29463-7': 'Body weight',
  '8302-2': 'Height',
  '8480-6': 'Systolic blood pressure',
  '8462-4': 'Diastolic blood pressure',
  '8867-4': 'Heart rate',
  '9279-1': 'Respiratory rate',
  '2708-6': 'Oxygen saturation',
  '718-7': 'Hemoglobin',
  '2160-0': 'Creatinine',
  '33914-3': 'eGFR',
  '10834-0': 'Globulin',
  '1751-7': 'Albumin',
  '6690-2': 'White blood cell count',
  '777-3': 'Platelet count',
  '1742-6': 'ALT',
  '1920-8': 'AST',
  '6768-6': 'Alkaline phosphatase',
}
export const title = (name: string) => name.charAt(0).toUpperCase() + name.slice(1)
export const condition = (code: string) => diagnoses[code] || 'SNOMED ' + code
export const lab = (code: string) => labNames[code] || code
export const format = (n: number) => n.toLocaleString('en-US')
export const queryTitle = (q: Query) =>
  [
    q.diagnosis && condition(q.diagnosis),
    q.ingredient && title(q.ingredient),
    q.lab_code && lab(q.lab_code),
  ]
    .filter(Boolean)
    .join(' · ')
export const valid = (q: Query) =>
  Boolean(
    (q.diagnosis || q.ingredient || q.lab_code) &&
    (!q.lab_code || Number.isFinite(q.lab_above)) &&
    (q.min_age_at_first_use === undefined ||
      (Number.isInteger(q.min_age_at_first_use) &&
        q.min_age_at_first_use >= 0 &&
        q.min_age_at_first_use <= 150)),
  )
export const presets = (catalog: Catalog) => [
  { name: 'Diabetes & metformin', detail: 'Hackathon research question', query: catalog.preset },
  { name: 'Type 2 diabetes', detail: 'Diagnosis at any time', query: { diagnosis: '44054006' } },
  {
    name: 'Elevated HbA1c',
    detail: 'Above 5.7% at any time',
    query: { lab_code: '4548-4', lab_above: 5.7 },
  },
  { name: 'Metformin use', detail: 'Any age at first use', query: { ingredient: 'metformin' } },
]
export async function runQuery(query: Query): Promise<Result> {
  const response = await fetch('/api/count', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(query),
  })
  const data = await response.json()
  if (response.ok && data.status === 'ok' && Number.isInteger(data.count))
    return { status: 'ok', count: data.count }
  if (response.status === 403) return { status: 'suppressed' }
  return { status: response.status === 422 ? 'invalid_request' : 'unavailable' }
}
export function loadEntries(store: 'localStorage' | 'sessionStorage', key: string): Entry[] {
  try {
    const entries = JSON.parse(window[store].getItem(key) || '[]')
    return Array.isArray(entries) ? entries : []
  } catch {
    return []
  }
}
