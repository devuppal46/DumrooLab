import { useState, useEffect, useRef } from 'react'
import {
  ChevronDown,
  Check,
  Search,
  Activity,
  Pill,
  FlaskConical,
  RotateCcw,
  Play,
  SlidersHorizontal,
  Users,
  Clock3,
  ShieldCheck,
  FileText,
  Copy,
  CheckCheck,
  CodeXml,
  LockKeyhole,
  LoaderCircle,
  Info,
  TriangleAlert,
} from 'lucide-react'
import {
  type Query,
  type Entry,
  type Catalog,
  diagnoses,
  labNames,
  condition,
  lab,
  title,
  valid,
  format,
} from './data'
import { Helix } from './Helix'

type Option = { value: string; label: string; detail?: string }
function Picker({
  label,
  value,
  empty,
  options,
  choose,
  custom = false,
}: {
  label: string
  value?: string
  empty: string
  options: Option[]
  choose: (v?: string) => void
  custom?: boolean
}) {
  const [open, setOpen] = useState(false),
    [text, setText] = useState(''),
    [focus, setFocus] = useState(0)
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (open) ref.current?.querySelector('.choices')?.scrollIntoView({ block: 'nearest' })
  }, [open])
  const active = options.find((o) => o.value === value)
  const filtered = options.filter((o) =>
    (o.label + ' ' + o.value).toLowerCase().includes(text.toLowerCase()),
  )
  if (custom && /^\d{6,18}$/.test(text) && !options.some((o) => o.value === text))
    filtered.unshift({ value: text, label: condition(text) })
  const list = [...(!text ? [{ label: empty, value: '', detail: '' }] : []), ...filtered]
  useEffect(() => {
    const close = (e: Event) => {
      if (!ref.current?.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('pointerdown', close)
    return () => document.removeEventListener('pointerdown', close)
  }, [])
  function select(v: string) {
    choose(v || undefined)
    setOpen(false)
    ref.current?.querySelector('button')?.focus()
  }
  return (
    <div
      className="picker"
      ref={ref}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false)
      }}
      onKeyDown={(e) => {
        if (e.key === 'Escape' && open) {
          setOpen(false)
          ref.current?.querySelector('button')?.focus()
          return
        }
        if (!open) return
        if (e.key === 'Enter' && e.target instanceof HTMLInputElement) {
          e.preventDefault()
          if (list[focus]) select(list[focus].value)
        }
        if (['ArrowDown', 'ArrowUp'].includes(e.key)) {
          e.preventDefault()
          const i = Math.max(0, Math.min(list.length - 1, focus + (e.key === 'ArrowDown' ? 1 : -1)))
          setFocus(i)
          ref.current?.querySelectorAll('[role=option]')[i]?.scrollIntoView({ block: 'nearest' })
        }
      }}
    >
      <button
        type="button"
        className={'field ' + (!value ? 'muted' : '')}
        aria-label={label}
        aria-expanded={open}
        onClick={() => {
          setText('')
          setFocus(0)
          setOpen(!open)
        }}
      >
        <span className="truncate">{active?.label || (value ? condition(value) : empty)}</span>
        <ChevronDown size={16} />
      </button>
      {open && (
        <div className="popover choices">
          <div className="search">
            <Search size={16} />
            <input
              autoFocus
              placeholder={'Search ' + label.toLowerCase()}
              value={text}
              onChange={(e) => {
                setText(e.target.value)
                setFocus(0)
              }}
              aria-label={'Search ' + label}
            />
          </div>
          <div role="listbox" aria-label={label}>
            {list.map((o, i) => (
              <button
                type="button"
                role="option"
                aria-selected={o.value === (value || '')}
                key={o.value}
                className={i === focus ? 'focused' : ''}
                onMouseEnter={() => setFocus(i)}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => select(o.value)}
              >
                <span>{o.label}</span>
                <small>{o.detail}</small>
                {o.value === (value || '') && <Check size={15} />}
              </button>
            ))}
            {!list.length && <p>{custom ? 'Try a SNOMED code.' : 'No matching options.'}</p>}
          </div>
        </div>
      )}
    </div>
  )
}

function Summary({ q, catalog, onJson }: { q: Query; catalog: Catalog; onJson: () => void }) {
  const ref = useRef<HTMLParagraphElement>(null)
  const [copied, setCopied] = useState(false)
  async function copy() {
    try {
      await navigator.clipboard.writeText(ref.current?.innerText || '')
      setCopied(true)
      setTimeout(() => setCopied(false), 1700)
    } catch {
      onJson()
    }
  }
  const u = catalog.units[q.lab_code || ''] || ''
  return (
    <div className="panel summary">
      <div className="flex items-center gap-2.5">
        <FileText size={18} />
        <h2>Query summary</h2>
        <button className="icon ml-auto" onClick={copy} aria-label="Copy summary" title="Copy summary">
          {copied ? <CheckCheck size={17} /> : <Copy size={16} />}
        </button>
      </div>
      <p ref={ref}>
        {!valid(q) ? (
          'Choose a diagnosis, medication or lab threshold to define a cohort.'
        ) : (
          <>
            Patients
            {q.diagnosis && (
              <>
                {' '}
                with <b className="diagnosis-term">{condition(q.diagnosis)}</b>
              </>
            )}
            {q.ingredient && (
              <>
                {' '}
                who started <b className="drug-term">{q.ingredient}</b>
                {q.min_age_at_first_use !== undefined && (
                  <>
                    {' '}
                    at age <b className="drug-term">{q.min_age_at_first_use} or older</b>
                  </>
                )}
              </>
            )}
            {q.lab_code && (
              <>
                {q.ingredient ? ' and had' : ' who had'} at least one <b className="lab-term">{lab(q.lab_code)}</b> result
                above{' '}
                <b className="lab-term">
                  {q.lab_above}
                  {u === '%' ? '' : ' '}
                  {u}
                </b>
                {q.lab_after_first_use ? ' on a later day than their first prescription' : ''}
              </>
            )}
            .
          </>
        )}
      </p>
      <button className="textbtn summary-json" onClick={onJson}>
        <CodeXml size={16} />
        View query JSON
      </button>
    </div>
  )
}

type Props = {
  catalog: Catalog
  q: Query
  change: (q: Query) => void
  run: () => void
  reset: () => void
  busy: boolean
  result?: Entry
  onJson: () => void
}
export function Explorer({ catalog, q, change, run, reset, busy, result, onJson }: Props) {
  const state = busy ? 'loading' : result?.result?.status || 'pending'
  const age = q.min_age_at_first_use
  const labOptions = Object.entries(catalog.units)
    .map(([code, unit]) => ({ value: code, label: lab(code), detail: labNames[code] ? code : unit }))
    .sort(
      (a, b) =>
        Number(!!labNames[b.value]) - Number(!!labNames[a.value]) || a.label.localeCompare(b.label),
    )
  const update = (patch: Query) => change({ ...q, ...patch })
  return (
    <div className="explorer">
      <form
        className="panel builder"
        onSubmit={(e) => {
          e.preventDefault()
          if (valid(q) && !busy) run()
        }}
      >
        <div className="panel-head">
          <SlidersHorizontal size={19} className="teal" />
          <h2>Query builder</h2>
          <button className="textbtn ml-auto reset" type="button" onClick={reset}>
            <RotateCcw size={14} />
            Reset
          </button>
        </div>
        <div className="criteria">
          <div className="criterion">
            <div className="tile mint">
              <Activity />
            </div>
            <div className="min-w-0">
              <div className="field-title">
                Diagnosis{' '}
                <span className="code">{q.diagnosis ? 'SNOMED ' + q.diagnosis : 'SNOMED'}</span>
              </div>
              <Picker
                label="Diagnosis"
                value={q.diagnosis}
                empty="Any diagnosis"
                custom
                options={Object.entries(diagnoses)
                  .map(([value, label]) => ({ value, label, detail: value }))
                  .sort((a, b) => a.label.localeCompare(b.label))}
                choose={(diagnosis) => update({ diagnosis })}
              />
            </div>
          </div>
          <div className="criterion">
            <div className="tile blue">
              <Pill />
            </div>
            <div className="med-row">
              <div className="min-w-0">
                <div className="field-title">Medication</div>
                <Picker
                  label="Medication"
                  value={q.ingredient}
                  empty="Any medication"
                  options={catalog.ingredients.map((v) => ({ value: v, label: title(v) }))}
                  choose={(ingredient) =>
                    update(
                      ingredient
                        ? { ingredient }
                        : {
                            ingredient,
                            min_age_at_first_use: undefined,
                            lab_after_first_use: undefined,
                          },
                    )
                  }
                />
              </div>
              <div>
                <label className="field-title" htmlFor="age">
                  Age at first use
                </label>
                <div className="field numeric">
                  <span>≥</span>
                  <input
                    aria-label="Minimum age"
                    id="age"
                    type="number"
                    placeholder="Any"
                    min={0}
                    max={150}
                    disabled={!q.ingredient}
                    value={age ?? ''}
                    onChange={(e) =>
                      update({
                        min_age_at_first_use: e.target.value === '' ? undefined : e.target.valueAsNumber,
                      })
                    }
                  />
                  <small>years</small>
                </div>
              </div>
            </div>
          </div>
          <div className="criterion">
            <div className="tile violet">
              <FlaskConical />
            </div>
            <div className="min-w-0">
              <div className="med-row">
                <div className="min-w-0">
                  <div className="field-title">Lab test</div>
                  <Picker
                    label="Lab test"
                    value={q.lab_code}
                    empty="Any lab test"
                    options={labOptions}
                    choose={(lab_code) => {
                      if (lab_code !== q.lab_code)
                        update({
                          lab_code,
                          lab_above: undefined,
                          lab_after_first_use: lab_code ? q.lab_after_first_use : undefined,
                        })
                    }}
                  />
                </div>
                <div>
                  <label className="field-title" htmlFor="threshold">
                    Above{' '}
                    <span className="hint" title="Strictly greater than this value">
                      <Info size={14} />
                    </span>
                  </label>
                  <div className="field numeric">
                    <span>&gt;</span>
                    <input
                      id="threshold"
                      type="number"
                      step="any"
                      disabled={!q.lab_code}
                      required={!!q.lab_code}
                      placeholder="Value"
                      value={q.lab_above ?? ''}
                      onChange={(e) =>
                        update({ lab_above: e.target.value === '' ? undefined : e.target.valueAsNumber })
                      }
                    />
                    <small>{q.lab_code ? catalog.units[q.lab_code] : ''}</small>
                  </div>
                </div>
              </div>
              <label className="timing">
                <input
                  type="checkbox"
                  disabled={!q.ingredient || !q.lab_code}
                  checked={!!q.lab_after_first_use}
                  onChange={(e) => update({ lab_after_first_use: e.target.checked })}
                />
                <span>Only count tests on a later day than the first prescription</span>
              </label>
            </div>
          </div>
        </div>
        <div className="runbar">
          <button disabled={!valid(q) || busy} className="primary run" type="submit">
            {busy ? (
              <LoaderCircle size={17} className="animate-spin" />
            ) : (
              <Play size={15} fill="currentColor" />
            )}
            {busy ? 'Running query…' : 'Run query'}
            <kbd>Ctrl ↵</kbd>
          </button>
        </div>
      </form>
      <div className="side-results">
        <section className="result" aria-live="polite" aria-atomic="true" data-state={state}>
          <Helix />
          <div className="relative flex items-center gap-2">
            <Users size={19} />
            Query result
            {state === 'ok' && (
              <span className="success">
                <Check size={13} />
                Completed
              </span>
            )}
          </div>
          <div className="result-main" key={state}>
            {state === 'ok' ? (
              <>
                <strong>{format(result!.result!.count!)}</strong>
                <span>matching patients</span>
              </>
            ) : state === 'loading' ? (
              <>
                <LoaderCircle className="animate-spin" />
                Running query…
              </>
            ) : state === 'suppressed' ? (
              <>
                <LockKeyhole />
                Count withheld
              </>
            ) : state === 'pending' ? (
              <>
                <Play size={20} />
                Ready to run
              </>
            ) : (
              <>
                <TriangleAlert />
                Query unavailable
              </>
            )}
          </div>
          <div className="result-bottom">
            {state === 'ok' ? (
              <>
                <Clock3 size={14} />
                {result?.ms} ms
                <span className="divider" />
                <ShieldCheck size={15} />
                Aggregate only
              </>
            ) : state === 'suppressed' ? (
              'Fewer than ' + catalog.threshold + ' people match. Try broader criteria.'
            ) : state === 'pending' ? (
              'Run your query to see the count.'
            ) : state === 'unavailable' ? (
              'Check the database and try again.'
            ) : state === 'invalid_request' ? (
              'Review your filters and try again.'
            ) : (
              'Checking eligibility…'
            )}
          </div>
        </section>
        <Summary q={q} catalog={catalog} onJson={onJson} />
        <div className="privacy-note">
          <ShieldCheck size={21} />
          <div>
            <h3>Patient privacy</h3>
            <p>Counts below {catalog.threshold} are withheld. Individual records stay private.</p>
          </div>
        </div>
      </div>
    </div>
  )
}
