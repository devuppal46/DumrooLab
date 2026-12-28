import { useState } from 'react'
import {
  LockKeyhole,
  Database,
  ClipboardList,
  CheckCircle2,
  ShieldCheck,
  AlertCircle,
  LogOut,
  ChevronDown,
  ArrowRight,
} from 'lucide-react'
import { type Dashboard, format, title } from './data'

export const opNames: Record<string, string> = {
  overview: 'Overview',
  quality: 'Data quality',
  safety: 'Privacy & safety',
}
export function Operator({
  page,
  data,
  setData,
  go,
}: {
  page: string
  data?: Dashboard
  setData: (d?: Dashboard) => void
  go: (page: string) => void
}) {
  const [message, setMessage] = useState(''),
    [token, setToken] = useState(''),
    [pending, setPending] = useState(false)
  async function login() {
    if (!token.trim() || pending) return
    setPending(true)
    setMessage('')
    try {
      const response = await fetch('/api/operator', {
        headers: { Authorization: 'Bearer ' + token.trim() },
      })
      if (response.ok) {
        setData(await response.json())
      } else
        setMessage(
          response.status === 401
            ? 'Invalid token or operator access is disabled.'
            : 'Reports unavailable. Check the pipeline.',
        )
    } catch {
      setMessage('Unable to reach the server.')
    } finally {
      setToken('')
      setPending(false)
    }
  }
  if (!data)
    return (
      <div className="panel gate">
        <div className="tile mint">
          <LockKeyhole />
        </div>
        <h1>Operator Console</h1>
        <p>
          Enter your operator token to view dataset totals, data quality and privacy checks.
        </p>
        <form
          onSubmit={(e) => {
            e.preventDefault()
            login()
          }}
        >
          <label className="field-title" htmlFor="operator-token">Operator token</label>
          <input
            id="operator-token"
            aria-label="Operator token"
            type="password"
            className="field"
            placeholder="Enter access token"
            autoComplete="off"
            value={token}
            onChange={(e) => setToken(e.target.value)}
          />
          {message && (
            <p className="error" role="alert">
              {message}
            </p>
          )}
          <button disabled={!token.trim() || pending} className="primary">
            {pending ? 'Checking…' : 'Unlock reports'}
          </button>
        </form>
        <button className="textbtn" onClick={() => go('research')}>
          Return to Research Explorer
        </button>
      </div>
    )
  const { tables, rules, report } = data
  const total = tables.reduce((v, t) => v + t.total, 0)
  const retained = tables.reduce((v, t) => v + t.retained, 0)
  const duplicates = tables.reduce((v, t) => v + t.duplicates, 0)
  const corrected = tables.reduce((v, t) => v + t.corrected, 0)
  return (
    <>
      <div className="pagehead">
        <div>
          <h1>{opNames[page]}</h1>
          <p>
            {page === 'safety'
              ? 'Review the last saved safety run and privacy controls.'
              : page === 'quality'
                ? 'Inspect the rules applied to the synthetic records.'
                : 'A summary of the normalized Coherent dataset.'}
          </p>
        </div>
        <button className="secondary" onClick={() => setData(undefined)}>
          <LogOut size={16} />
          Lock reports
        </button>
      </div>
      <div className="mobile-reports" role="group" aria-label="Operator pages">
        {Object.entries(opNames).map(([id, label]) => (
          <button key={id} aria-current={page === id ? 'page' : undefined} onClick={() => go(id)}>
            {label}
          </button>
        ))}
      </div>
      {page === 'safety' ? (
        <>
          <div className="panel safety-intro">
            <div className="tile mint">
              <ShieldCheck />
            </div>
            <div>
              <h2>
                {report
                  ? report.passed + ' of ' + report.total + ' safety checks passed'
                  : 'No report available'}
              </h2>
              <p>
                {report
                  ? 'Saved test results include controlled synthetic groups. Expand a row to compare outcomes.'
                  : 'Run the safety test suite to generate the report.'}
              </p>
            </div>
          </div>
          <div className="panel checks">
            {report?.checks.map((c) => (
              <details key={c.test}>
                <summary>
                  {c.passed ? (
                    <CheckCircle2 size={19} className="teal" />
                  ) : (
                    <AlertCircle size={19} className="error" />
                  )}
                  {c.test}
                  <span className={c.passed ? 'good' : 'error'}>{c.passed ? 'Passed' : 'Failed'}</span>
                  <ChevronDown size={16} />
                </summary>
                <p>Expected · {c.expected}</p>
                <p>Observed · {c.observed}</p>
              </details>
            ))}
          </div>
          <p className="fineprint">
            The minimum count applies to each query. Cross-query inference protection is a proposed
            safeguard.
          </p>
        </>
      ) : (
        <>
          <div className="stats">
            {(page === 'overview'
              ? tables
                  .slice()
                  .sort((a, b) => a.retained - b.retained)
                  .map((t) => [title(t.file.split('.')[0]), t.retained] as const)
              : ([
                  ['Rows received', total],
                  ['Duplicates', duplicates],
                  ['Rejected', total - retained - duplicates],
                  ['Corrected', corrected],
                ] as const)
            ).map(([name, n]) => (
              <div className="panel" key={name}>
                <div className="muted">{name}</div>
                <strong>{format(n)}</strong>
              </div>
            ))}
          </div>
          <div className="panel tablepanel">
            <div className="panel-head">
              <Database className="teal" size={19} />
              <h2>Record flow</h2>
            </div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    {['Source file', 'Received', 'Duplicates', 'Rejected', 'Retained', 'Retention'].map(
                      (s) => (
                        <th key={s}>{s}</th>
                      ),
                    )}
                  </tr>
                </thead>
                <tbody>
                  {tables.map((t) => (
                    <tr key={t.file}>
                      <td>{t.file}</td>
                      <td>{format(t.total)}</td>
                      <td>{format(t.duplicates)}</td>
                      <td>{format(t.rejected + t.excluded)}</td>
                      <td>{format(t.retained)}</td>
                      <td>
                        <div className="bar">
                          <span style={{ width: (100 * t.retained) / (t.total || 1) + '%' }} />
                        </div>
                        {((100 * t.retained) / (t.total || 1)).toFixed(1)}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          {page === 'quality' ? (
            <div className="panel tablepanel">
              <div className="panel-head">
                <ClipboardList className="teal" size={19} />
                <h2>Normalization rules</h2>
              </div>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Source file</th>
                      <th>Rule</th>
                      <th>Affected rows</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rules.map(([file, rule, n]) => (
                      <tr key={file + rule}>
                        <td>{file}</td>
                        <td>{title(rule.replaceAll('_', ' '))}</td>
                        <td>{format(n)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : (
            <div className="panel safety-intro">
              <div className="tile mint">
                <ShieldCheck />
              </div>
              <div>
                <h2>Pipeline safety</h2>
                <p>
                  {report
                    ? report.passed + ' of ' + report.total + ' checks passed in the last saved run.'
                    : 'Safety report unavailable.'}
                </p>
              </div>
              <button className="textbtn ml-auto" onClick={() => go('safety')}>
                View checks
                <ArrowRight size={15} />
              </button>
            </div>
          )}
        </>
      )}
    </>
  )
}
