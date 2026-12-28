import { useState, useEffect, useRef } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Search,
  Bookmark,
  Pin,
  History,
  LayoutDashboard,
  Database,
  DatabaseZap,
  ShieldCheck,
  LockKeyhole,
  ChevronDown,
  ChevronRight,
  ArrowUpRight,
  BookOpen,
  PanelLeft,
  Menu,
  X,
  ArrowRight,
  RotateCcw,
  Trash2,
  LoaderCircle,
  CodeXml,
  UserRound,
  Check,
  Copy,
  FlaskConical,
  Plus,
  Pill,
  Layers,
  Stethoscope,
} from 'lucide-react'
import mark from './mark.svg'
import {
  type Dashboard,
  type Catalog,
  type Query,
  type Entry,
  type Result,
  valid,
  format,
  presets,
  queryTitle,
  loadEntries,
  runQuery,
} from './data'
import { Explorer } from './Explorer'
import { Operator, opNames } from './Operations'
import './styles.css'

const names: Record<string, string> = {
  research: 'Research Explorer',
  saved: 'Saved queries',
  history: 'Query history',
  ...opNames,
}
const workspace = [
  ['research', Search],
  ['saved', Bookmark],
  ['history', History],
] as const
const reports = [
  ['overview', LayoutDashboard],
  ['quality', DatabaseZap],
  ['safety', ShieldCheck],
] as const
const getPage = () => location.pathname.slice(1) || 'research'
const date = (time: number) =>
  new Date(time).toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
const sampleIcons = [Layers, Stethoscope, FlaskConical, Pill]

function App() {
  const [page, setPage] = useState(getPage)
  const [catalog, setCatalog] = useState<Catalog>()
  const [offline, setOffline] = useState(false)
  const [data, setData] = useState<Dashboard>()
  const [q, setQ] = useState<Query>({})
  const [result, setResult] = useState<Entry>()
  const [busy, setBusy] = useState(false)
  const [collapsed, setCollapsed] = useState(false),
    [mobile, setMobile] = useState(false)
  const [modal, setModal] = useState(''),
    [dropdown, setDropdown] = useState(false)
  const [name, setName] = useState(''),
    [toast, setToast] = useState('')
  const [saved, setSaved] = useState<Entry[]>(() => loadEntries('localStorage', 'cohort-saved'))
  const [recent, setRecent] = useState<Entry[]>(() => loadEntries('sessionStorage', 'cohort-recent'))
  const request = useRef(0),
    dialog = useRef<HTMLDialogElement>(null)
  const operatorPage = page in opNames
  function navigate(dest: string) {
    if (page !== dest) window.history.pushState({}, '', '/' + dest)
    setPage(dest)
    setMobile(false)
    setDropdown(false)
    setModal('')
    window.scrollTo(0, 0)
  }
  function change(next: Query) {
    request.current++
    setBusy(false)
    setQ(next)
    setResult(undefined)
  }
  async function run(query: Query, showResult = true) {
    if (!valid(query)) return
    const id = ++request.current
    setBusy(true)
    setResult(undefined)
    setDropdown(false)
    const start = performance.now()
    let answer: Result
    try {
      answer = await runQuery(query)
    } catch {
      answer = { status: 'unavailable' }
    }
    if (id !== request.current) return
    const entry = {
      time: Date.now(),
      query,
      name: queryTitle(query),
      result: answer,
      ms: Math.round(performance.now() - start),
    }
    setResult(entry)
    setBusy(false)
    if (showResult && matchMedia('(max-width: 820px)').matches) {
      requestAnimationFrame(() =>
        document.querySelector('.result')?.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }),
      )
    }
    if (['ok', 'suppressed'].includes(answer.status)) {
      setRecent((items) => [entry, ...items].slice(0, 25))
    }
  }
  function apply(query: Query) {
    change(query)
    navigate('research')
    run(query)
  }
  useEffect(() => {
    fetch('/api/catalog')
      .then((r) => {
        if (!r.ok) throw Error()
        return r.json()
      })
      .then((c: Catalog) => {
        setCatalog(c)
        setQ(c.preset)
        if (getPage() === 'research') run(c.preset, false)
      })
      .catch(() => setOffline(true))
    const pop = () => {
      setPage(getPage())
      setMobile(false)
      setModal('')
      setDropdown(false)
    }
    window.addEventListener('popstate', pop)
    return () => window.removeEventListener('popstate', pop)
  }, [])
  useEffect(() => {
    document.title = names[page] + ' | Damaru Lab'
  }, [page])
  useEffect(() => {
    try {
      localStorage.setItem('cohort-saved', JSON.stringify(saved))
    } catch {
      setToast('Browser storage unavailable')
    }
  }, [saved])
  useEffect(() => {
    try {
      sessionStorage.setItem('cohort-recent', JSON.stringify(recent))
    } catch {}
  }, [recent])
  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(''), 2600)
    return () => clearTimeout(t)
  }, [toast])
  useEffect(() => {
    if (modal) dialog.current?.showModal()
    else dialog.current?.close()
  }, [modal])
  useEffect(() => {
    function keys(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        setMobile(false)
        setDropdown(false)
      }
      if (page === 'research' && !modal && !mobile && !busy && (e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault()
        run(q)
      }
    }
    window.addEventListener('keydown', keys)
    return () => window.removeEventListener('keydown', keys)
  })
  function save() {
    if (!name.trim()) return
    setSaved([{ name: name.trim(), time: Date.now(), query: q }, ...saved])
    setModal('')
    setToast('Query saved on this device')
  }
  // Keep the reference query in sync with the server, outside browser storage.
  const pinned = catalog && {
    name: queryTitle(catalog.preset),
    query: catalog.preset,
    time: undefined,
    result: undefined,
  }
  const savedQueries = pinned ? [pinned, ...saved] : saved
  const list = page === 'saved' ? savedQueries : recent
  const presetMenu = catalog && presets(catalog)
  const connected = catalog && result?.result?.status !== 'unavailable'
  return (
    <div className={'shell' + (collapsed ? ' collapsed' : '') + (mobile ? ' mobile-open' : '')}>
      {mobile && (
        <button className="backdrop" onClick={() => setMobile(false)} aria-label="Close navigation" />
      )}
      <aside>
        <button className="brand" aria-label="Damaru Lab home" onClick={() => navigate('research')}>
          <img alt="" src={mark} />
          <span>
            Damaru <span>Lab</span>
          </span>
        </button>
        <nav aria-label="Workspace">
          <div className="eyebrow">Workspace</div>
          {workspace.map(([id, Icon]) => (
            <button
              key={id}
              title={names[id]}
              className={page === id ? 'current' : ''}
              aria-current={page === id ? 'page' : undefined}
              onClick={() => navigate(id)}
            >
              <Icon size={19} />
              <span>{names[id]}</span>
              {id === 'saved' && savedQueries.length > 0 && <small>{savedQueries.length}</small>}
            </button>
          ))}
        </nav>
        {operatorPage && data ? (
          <nav aria-label="Operator reports">
            <div className="eyebrow">Operator Console</div>
            {reports.map(([id, Icon]) => (
              <button
                key={id}
                title={names[id]}
                onClick={() => navigate(id)}
                className={page === id ? 'current' : ''}
                aria-current={page === id ? 'page' : undefined}
              >
                <Icon size={19} />
                <span>{names[id]}</span>
              </button>
            ))}
          </nav>
        ) : (
          <nav className="shortcuts" aria-label="Quick presets">
            <div className="eyebrow">Quick presets</div>
            {presetMenu?.map((preset, i) => {
              const Icon = sampleIcons[i]
              return (
                <button key={preset.name} title={preset.detail} onClick={() => apply(preset.query)}>
                  <Icon size={17} />
                  <span>{preset.name}</span>
                </button>
              )
            })}
          </nav>
        )}
        <div className="sidebar-bottom">
          <button
            className={'console-link' + (operatorPage ? ' active' : '')}
            title="Operator Console"
            onClick={() => navigate('overview')}
          >
            {data ? <ShieldCheck size={17} /> : <LockKeyhole size={17} />}
            <span>Operator Console</span>
            <ChevronRight className="ml-auto" size={15} />
          </button>
          <button className="dataset" onClick={() => setModal('dataset')} title="Dataset information">
            <div className="tile mint">
              <Database />
            </div>
            <div>
              <strong>Coherent</strong>
              <small>Synthetic dataset</small>
            </div>
            <ChevronRight className="ml-auto" size={15} />
          </button>
          <a href="/docs" target="_blank" rel="noreferrer" title="API documentation">
            <CodeXml size={18} />
            <span>API documentation</span>
            <ArrowUpRight className="ml-auto" size={15} />
          </a>
        </div>
      </aside>
      <div className="workspace">
        <header>
          <button
            aria-label="Toggle sidebar"
            className="icon desktop"
            aria-expanded={!collapsed}
            onClick={() => {
              setDropdown(false)
              setCollapsed(!collapsed)
            }}
          >
            <PanelLeft size={18} />
          </button>
          <button aria-label="Open navigation" className="icon phone" onClick={() => setMobile(true)}>
            <Menu size={21} />
          </button>
          <button className="mobile-brand" onClick={() => navigate('research')}>
            <img src={mark} alt="" /> Damaru <span>Lab</span>
          </button>
          <div className="crumb">
            <span>{operatorPage ? 'Operator Console' : 'Workspace'}</span>
            <ChevronRight size={14} />
            {names[page]}
          </div>
          <div className="header-tools">
            <span className={'online ' + (connected ? '' : 'off')}>
              <i />
              {connected ? 'API connected' : offline || catalog ? 'Unavailable' : 'Connecting'}
            </span>
            <span className="vline" />
            <button className="help" aria-label="Research guide" onClick={() => setModal('guide')}>
              <BookOpen size={17} />
              <span>Guide</span>
            </button>
            <button
              className="avatar"
              aria-label="Workspace access"
              title={data ? 'Operator' : 'Researcher'}
              onClick={() => setModal('access')}
            >
              <UserRound size={19} />
            </button>
          </div>
        </header>
        <main>
          {offline ? (
            <div className="panel empty">
              <h2>Unable to connect to FastAPI</h2>
              <p>Check the server and reload the workspace.</p>
              <button className="primary" onClick={() => location.reload()}>
                Retry
              </button>
            </div>
          ) : !catalog ? (
            <div className="loading">
              <LoaderCircle className="animate-spin" />
              Loading workspace…
            </div>
          ) : operatorPage ? (
            <Operator page={page} data={data} setData={setData} go={navigate} />
          ) : page === 'research' ? (
            <>
              <div className="pagehead">
                <div>
                  <h1>Research Explorer</h1>
                  <p>Count patients by diagnosis, medication and lab results.</p>
                </div>
                <div className="actions">
                  <div className="relative preset-control">
                    <button
                      className="secondary"
                      onClick={() => setDropdown(!dropdown)}
                      aria-expanded={dropdown}
                    >
                      <Layers size={16} />
                      Load preset
                      <ChevronDown size={14} />
                    </button>
                    {dropdown && (
                      <>
                        <button
                          className="dismiss"
                          aria-label="Close presets"
                          onClick={() => setDropdown(false)}
                        />
                        <div className="popover presets">
                          {presetMenu?.map((p, i) => {
                            const Icon = sampleIcons[i]
                            return (
                              <button key={p.name} onClick={() => apply(p.query)}>
                                <Icon size={18} />
                                <div>
                                  {p.name}
                                  <small>{p.detail}</small>
                                </div>
                              </button>
                            )
                          })}
                        </div>
                      </>
                    )}
                  </div>
                  <button className="secondary json-action" onClick={() => setModal('json')}>
                    <CodeXml size={17} />
                    View JSON
                  </button>
                  <button
                    className="secondary"
                    disabled={!valid(q)}
                    onClick={() => {
                      setName(queryTitle(q))
                      setModal('save')
                    }}
                  >
                    <Bookmark size={16} />
                    Save query
                  </button>
                </div>
              </div>
              <Explorer
                q={q}
                catalog={catalog}
                result={result}
                busy={busy}
                change={change}
                run={() => run(q)}
                reset={() => change({})}
                onJson={() => setModal('json')}
              />
            </>
          ) : (
            <div className="pagehead">
              <div>
                <h1>{names[page]}</h1>
                <p>
                  {page === 'saved'
                    ? 'Run the research question or reuse filters saved in this browser.'
                    : 'Your last 25 completed or suppressed queries in this tab.'}
                </p>
              </div>
              <button
                className="primary"
                onClick={() => {
                  change({})
                  navigate('research')
                }}
              >
                <Plus size={17} />
                New query
              </button>
            </div>
          )}
          {!operatorPage && catalog && (
            <section className="panel history">
              <div className="panel-head">
                {page === 'saved' ? <Bookmark size={18} /> : <History size={19} />}
                <h2>
                  {page === 'research'
                    ? 'Recent queries'
                    : page === 'saved'
                      ? 'Query library'
                      : 'Session history'}
                </h2>
                {page === 'research' ? (
                  <button className="textbtn ml-auto" onClick={() => navigate('history')}>
                    View all <ArrowRight size={15} />
                  </button>
                ) : (
                  page === 'history' &&
                  recent.length > 0 && (
                    <button className="textbtn ml-auto" onClick={() => setRecent([])}>
                      Clear history
                    </button>
                  )
                )}
              </div>
              {list.length === 0 ? (
                <div className="empty">
                  <p>Your queries will appear here.</p>
                </div>
              ) : (
                (page === 'research' ? list.slice(0, 3) : list).map((item) => (
                  <div className="history-row" key={item.time ?? 'reference-query'}>
                    <div className="min-w-0">
                      {item === pinned && (
                        <span className="pinned-label"><Pin size={13} /> Problem statement</span>
                      )}
                      <h3 className={item === pinned ? '' : 'truncate'}>{item.name}</h3>
                      <p>
                        {[
                          item.query.min_age_at_first_use !== undefined &&
                            'Age ≥ ' + item.query.min_age_at_first_use,
                          item.query.lab_code &&
                            'Above ' + item.query.lab_above + ' ' + catalog.units[item.query.lab_code],
                          item.query.lab_after_first_use && 'After first use',
                        ]
                          .filter(Boolean)
                          .join('  ·  ') || queryTitle(item.query)}
                      </p>
                    </div>
                    {item.time !== undefined && <span className="time">{date(item.time)}</span>}
                    {item.result && (
                      <strong className={item.result.status === 'suppressed' ? 'withheld' : undefined}>
                        {item.result.count !== undefined
                          ? format(item.result.count) + ' patients'
                          : 'Suppressed'}
                      </strong>
                    )}
                    <button className="secondary compact" onClick={() => apply(item.query)}>
                      <RotateCcw size={14} />
                      {page === 'saved' ? 'Run' : 'Rerun'}
                    </button>
                    {page === 'saved' && item !== pinned && (
                      <button
                        className="icon"
                        title="Remove saved query"
                        onClick={() => setSaved(saved.filter((s) => s.time !== item.time))}
                      >
                        <Trash2 size={16} />
                      </button>
                    )}
                  </div>
                ))
              )}
            </section>
          )}
        </main>
      </div>
      <dialog
        ref={dialog}
        onCancel={() => setModal('')}
        onClick={(e) => {
          if (e.target === dialog.current) setModal('')
        }}
      >
        <div className="dialog-body">
          <button className="icon close" onClick={() => setModal('')} aria-label="Close">
            <X size={20} />
          </button>
          {modal === 'json' && (
            <>
              <h2>Query JSON</h2>
              <p>Request body for POST /api/count</p>
              <pre>{JSON.stringify(q, null, 2)}</pre>
              <button
                className="primary"
                onClick={async () => {
                  try {
                    await navigator.clipboard.writeText(JSON.stringify(q, null, 2))
                    setModal('')
                    setToast('Query copied')
                  } catch {
                    window.getSelection()?.selectAllChildren(document.querySelector('pre')!)
                  }
                }}
              >
                <Copy size={16} />
                Copy JSON
              </button>
            </>
          )}
          {modal === 'save' && (
            <form
              onSubmit={(e) => {
                e.preventDefault()
                save()
              }}
            >
              <h2>Save query</h2>
              <p>Save these filters on this browser. Results are recalculated when you rerun a query.</p>
              <label className="field-title" htmlFor="name">
                Query name
              </label>
              <input
                className="field"
                id="name"
                maxLength={120}
                autoFocus
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
              <button disabled={!name.trim()} className="primary">
                <Bookmark size={16} />
                Save query
              </button>
            </form>
          )}
          {modal === 'guide' && (
            <>
              <h2>Research guide</h2>
              <h3>1. Define the cohort</h3>
              <p>
                Start with the diabetes preset or reset to choose a diagnosis, ingredient or numeric lab.
                Search diagnoses by name or SNOMED code.
              </p>
              <h3>2. Set timing and thresholds</h3>
              <p>
                Age is evaluated on the first medication date. “Above” excludes equal values. The timing
                checkbox excludes tests taken on the same day.
              </p>
              <h3>3. Run and save</h3>
              <p>
                Each person counts once. Groups below {catalog?.threshold} are withheld. Save filters to
                reuse them or copy their JSON for the API.
              </p>
            </>
          )}
          {modal === 'dataset' && (
            <>
              <h2>Coherent dataset</h2>
              <p>
                Synthetic clinical data from MITRE, licensed under CC BY 4.0. Damaru Lab links patients,
                conditions, medications and observations using pseudonyms.
              </p>
              <p>
                Only aggregate counts are available in the explorer. Open the operator overview to
                inspect record totals.
              </p>
              <button className="primary" onClick={() => navigate('overview')}>
                View overview
              </button>
            </>
          )}
          {modal === 'access' && (
            <>
              <h2>{data ? 'Operator' : 'Researcher'} access</h2>
              <p>
                {data
                  ? 'Reports are unlocked for this session. Lock them before leaving the workspace.'
                  : 'You can explore aggregate counts. The Operator Console requires a server access token.'}
              </p>
              <button
                className="primary"
                onClick={() => {
                  if (data) {
                    setData(undefined)
                    navigate('research')
                  } else navigate('overview')
                }}
              >
                {data ? 'Lock reports' : 'Operator Console'}
              </button>
            </>
          )}
        </div>
      </dialog>
      {toast && (
        <div role="status" className="toast">
          <Check size={16} />
          {toast}
        </div>
      )}
    </div>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
