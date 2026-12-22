import React, { useCallback, useEffect, useRef, useState } from 'react'
import { AlertTriangle, Keyboard, RotateCcw, ShieldCheck, X } from 'lucide-react'
import { api, AppState, ClientId, ReplyVersion, SourceRef } from './api/client'
import { I18N, UiLang } from './i18n'
import { DocumentsTab } from './components/DocumentsTab'
import { SearchTab } from './components/SearchTab'
import { ReviewTab } from './components/ReviewTab'
import { MinutesTab } from './components/MinutesTab'
import { SystemTab } from './components/SystemTab'
import { SourceInspector } from './components/SourceInspector'
import { AuditDrawer } from './components/AuditDrawer'
import { ReplyDiffModal } from './components/ReplyDiffModal'
import { exportCaseBriefMarkdown, printCaseBrief } from './utils/exportBrief'

type TabId = 'documents' | 'search' | 'review' | 'minutes' | 'system'

const VaidhCrest: React.FC = () => (
  <svg viewBox="0 0 40 40" className="h-9 w-9 shrink-0 text-vaidh-crest" fill="none" aria-hidden="true">
    <circle cx="20" cy="20" r="18" stroke="currentColor" strokeWidth="1.25" />
    <circle cx="20" cy="20" r="14.5" stroke="currentColor" strokeWidth="0.7" strokeDasharray="1.8 1.8" />
    <path d="M20 9v21M13 15h14M13 15l-2.6 6.2a2.9 2.9 0 0 0 5.2 0L13 15ZM27 15l-2.6 6.2a2.9 2.9 0 0 0 5.2 0L27 15ZM15.5 30h9" stroke="currentColor" strokeWidth="1.25" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)

export default function App() {
  const [state, setState] = useState<AppState>({
    active_client: 'matter-a',
    active_reply_version: 'v1',
    simulate_model_failure: false,
    cache_entries: 0,
  })
  const [tab, setTab] = useState<TabId>('documents')
  const [lang, setLang] = useState<UiLang>('EN')
  const [sourceRef, setSourceRef] = useState<SourceRef | null>(null)
  const [inspectorEntities, setInspectorEntities] = useState<any[]>([])
  const [error, setError] = useState<string | null>(null)
  const [matterOpen, setMatterOpen] = useState(false)
  const [auditOpen, setAuditOpen] = useState(false)
  const [auditTick, setAuditTick] = useState(0)
  const [diffOpen, setDiffOpen] = useState(false)
  const [shortcutsOpen, setShortcutsOpen] = useState(false)
  const [lastSearch, setLastSearch] = useState<any>(null)
  const searchInputRef = useRef<HTMLTextAreaElement>(null)

  const t = I18N[lang]
  const [stateLoaded, setStateLoaded] = useState(false)

  useEffect(() => {
    api
      .getState()
      .then((s) => {
        setState(s)
        setStateLoaded(true)
      })
      .catch((e) => setError(`Backend unavailable: ${e.message}`))
  }, [])

  // Keyboard shortcuts: /, 1-5, A (audit), ? (help), Esc (close)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null
      const tag = target?.tagName?.toLowerCase()
      const typing = tag === 'input' || tag === 'textarea' || tag === 'select' || target?.isContentEditable

      if (e.key === 'Escape') {
        setMatterOpen(false)
        setDiffOpen(false)
        setAuditOpen(false)
        setShortcutsOpen(false)
        return
      }
      if (typing || e.ctrlKey || e.metaKey || e.altKey) return

      if (e.key === '/') {
        e.preventDefault()
        setTab('search')
        setTimeout(() => searchInputRef.current?.focus(), 60)
      } else if (e.key === '?') {
        e.preventDefault()
        setShortcutsOpen((o) => !o)
      } else if (e.key.toLowerCase() === 'a') {
        e.preventDefault()
        setAuditTick((n) => n + 1)
        setAuditOpen((o) => !o)
      } else if (['1', '2', '3', '4', '5'].includes(e.key)) {
        const order: TabId[] = ['documents', 'search', 'review', 'minutes', 'system']
        setTab(order[Number(e.key) - 1])
        window.scrollTo({ top: 0, behavior: 'instant' as ScrollBehavior })
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  // Default Inspector highlight dynamically resolved from backend extraction
  useEffect(() => {
    if (!stateLoaded) return
    const targetDoc = state.active_client === 'matter-a' ? 'matter-a-response' : 'matter-b-note'
    const targetVer = state.active_client === 'matter-a' ? state.active_reply_version : 'v1'
    if (!sourceRef) {
      Promise.all([
        fetch(`/api/documents/extract?document_id=${targetDoc}&version_id=${targetVer}&include_image=false`).then((r) =>
          r.ok ? r.json() : null
        ),
        state.active_client === 'matter-a' ? api.comparePayments().catch(() => null) : Promise.resolve(null),
      ])
        .then(([docData, compData]) => {
          const ev = compData?.rows?.find((r: any) => r.field === 'payment_date')?.reply?.evidence
          setSourceRef({
            kind: 'pdf',
            document_id: targetDoc,
            version_id: targetVer,
            page: ev?.page || docData?.page || 1,
            offset_start: ev?.offset_start,
            offset_end: ev?.offset_end,
          })
          if (docData?.entities) setInspectorEntities(docData.entities)
          setAuditTick((n) => n + 1)
        })
        .catch(() => {})
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stateLoaded, state.active_client, state.active_reply_version])

  const updateState = async (
    patch: Partial<Pick<AppState, 'active_client' | 'active_reply_version' | 'simulate_model_failure'>>
  ) => {
    try {
      setError(null)
      const next = await api.updateState(patch)
      setState(next)
      setAuditTick((n) => n + 1)
      if (patch.active_client && patch.active_client !== state.active_client) {
        setSourceRef(null)
        setInspectorEntities([])
        setLastSearch(null)
      }
    } catch (e: any) {
      setError(e.message)
    }
  }

  const handleReset = async () => {
    const next = await api.resetDemo()
    setState(next)
    setSourceRef(null)
    setInspectorEntities([])
    setLastSearch(null)
    setTab('documents')
    setMatterOpen(false)
    setAuditTick((n) => n + 1)
  }

  const buildBriefPayload = useCallback(async () => {
    if (state.active_client !== 'matter-a') {
      return {
        activeClient: state.active_client,
        activeReplyVersion: state.active_reply_version,
        lastSearch,
      }
    }
    const [comparison, claims, minutes] = await Promise.all([
      api.comparePayments().catch(() => null),
      api.checkClaims().catch(() => null),
      api.getMinutes().catch(() => null),
    ])
    return {
      activeClient: state.active_client,
      activeReplyVersion: state.active_reply_version,
      comparison,
      claims,
      minutes,
      lastSearch,
    }
  }, [state.active_client, state.active_reply_version, lastSearch])

  const handleExportBriefMd = async () => {
    const payload = await buildBriefPayload()
    exportCaseBriefMarkdown(payload)
  }

  const handlePrintBrief = async () => {
    const payload = await buildBriefPayload()
    printCaseBrief(payload)
  }

  const handleOpenVersion = (ver: ReplyVersion) => {
    fetch(`/api/documents/extract?document_id=matter-a-response&version_id=${ver}&include_image=false`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d?.entities) setInspectorEntities(d.entities)
        const dateEnt = (d?.entities || []).find((e: any) => e.label === 'DATE')
        setSourceRef({
          kind: 'pdf',
          document_id: 'matter-a-response',
          version_id: ver,
          page: d?.page || 1,
          offset_start: dateEnt?.offset_start,
          offset_end: dateEnt?.offset_end,
        })
      })
      .catch(() => {})
  }

  const handleSelectEntity = (ent: any) => {
    setSourceRef({
      kind: 'pdf',
      document_id: ent.document_id,
      version_id: ent.version_id || 'v1',
      page: ent.page || 1,
      offset_start: ent.offset_start,
      offset_end: ent.offset_end,
    })
  }

  const tabs: { id: TabId; label: string }[] = [
    { id: 'documents', label: t.nav.documents },
    { id: 'search', label: t.nav.search },
    { id: 'review', label: t.nav.review },
    { id: 'minutes', label: t.nav.minutes },
    { id: 'system', label: t.nav.system },
  ]

  return (
    <div className="min-h-screen bg-[#FAF9F6] text-ink">
      {/* Editorial Top Header */}
      <header className="sticky top-0 z-30 border-b border-vaidh-border bg-[#FAF9F6]/95 backdrop-blur">
        <div className="mx-auto flex max-w-[1380px] flex-wrap items-center justify-between gap-4 px-6 py-3.5">
          <button onClick={() => setTab('documents')} className="flex items-center gap-3 text-left">
            <VaidhCrest />
            <div>
              <div className="font-serif text-[17px] font-medium leading-none tracking-[0.08em] text-vaidh-crest">
                VAIDH
              </div>
              <div className="mt-1 text-[10.5px] tracking-wide text-ink-subtle">{t.brandSub}</div>
            </div>
          </button>

          <nav className="flex flex-wrap items-center gap-6">
            {tabs.map((item) => {
              const active = tab === item.id
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    setTab(item.id)
                    window.scrollTo({ top: 0, behavior: 'instant' as ScrollBehavior })
                  }}
                  className={`relative py-2 text-[13px] transition ${
                    active ? 'font-semibold text-ink' : 'font-normal text-ink-muted hover:text-ink'
                  }`}
                >
                  {item.label}
                  {active && <span className="absolute inset-x-0 -bottom-[14px] h-[2px] bg-vaidh-crest" />}
                </button>
              )
            })}
          </nav>

          <div className="flex items-center gap-2.5">
            <div className="hidden items-center gap-1.5 text-[12px] sm:flex">
              {(['EN', 'HI', 'MR'] as UiLang[]).map((code, idx) => (
                <React.Fragment key={code}>
                  {idx > 0 && <span className="text-slate-300">|</span>}
                  <button
                    onClick={() => setLang(code)}
                    className={`transition ${
                      lang === code ? 'font-semibold text-ink' : 'text-ink-subtle hover:text-ink'
                    }`}
                  >
                    {code}
                  </button>
                </React.Fragment>
              ))}
            </div>

            {/* Subtle utility icon buttons: Audit Log & Shortcuts */}
            <button
              onClick={() => {
                setAuditTick((n) => n + 1)
                setAuditOpen(true)
              }}
              title={t.audit.btnTitle}
              className="flex h-8 w-8 items-center justify-center rounded-lg border border-vaidh-border bg-white text-emerald-800 shadow-sm transition hover:border-emerald-400 hover:bg-emerald-50"
            >
              <ShieldCheck className="h-4 w-4" />
            </button>
            <button
              onClick={() => setShortcutsOpen(true)}
              title={t.shortcuts.btnTitle}
              className="hidden h-8 w-8 items-center justify-center rounded-lg border border-vaidh-border bg-white text-ink-muted shadow-sm transition hover:border-slate-300 hover:text-ink sm:flex"
            >
              <Keyboard className="h-4 w-4" />
            </button>

            {/* Matter Switcher Pill */}
            <div className="relative">
              <button
                onClick={() => setMatterOpen((o) => !o)}
                className="rounded-lg border border-vaidh-cardBorder bg-white px-3.5 py-1.5 text-right shadow-card transition hover:border-slate-300"
              >
                <div className="text-[11.5px] font-semibold leading-tight text-ink">
                  {state.active_client === 'matter-a' ? t.matterA : t.matterB}
                </div>
                <div className="mt-0.5 text-[10px] leading-tight text-ink-subtle">
                  {state.active_client === 'matter-a'
                    ? `${t.privateA} • ${state.active_reply_version === 'v2' ? t.replyV2Short : t.replyV1Short}`
                    : t.privateB}
                </div>
              </button>

              {matterOpen && (
                <div className="absolute right-0 z-40 mt-2 w-64 rounded-xl border border-vaidh-cardBorder bg-white p-3 shadow-lg">
                  <div className="mb-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-ink-subtle">
                    {t.popover.activeClient}
                  </div>
                  <div className="space-y-1">
                    {(['matter-a', 'matter-b'] as ClientId[]).map((cid) => (
                      <button
                        key={cid}
                        onClick={() => {
                          updateState({ active_client: cid })
                          setMatterOpen(false)
                        }}
                        className={`flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs transition ${
                          state.active_client === cid ? 'bg-vaidh-navy text-white' : 'text-ink hover:bg-slate-100'
                        }`}
                      >
                        <span className="font-medium">
                          {cid === 'matter-a' ? t.popover.clientAOption : t.popover.clientBOption}
                        </span>
                      </button>
                    ))}
                  </div>

                  {state.active_client === 'matter-a' && (
                    <div className="mt-3 border-t border-slate-100 pt-2.5">
                      <div className="mb-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-ink-subtle">
                        {t.popover.replyVersion}
                      </div>
                      <div className="grid grid-cols-2 gap-1.5">
                        {(['v1', 'v2'] as ReplyVersion[]).map((ver) => (
                          <button
                            key={ver}
                            onClick={() => {
                              updateState({ active_reply_version: ver })
                              setMatterOpen(false)
                            }}
                            className={`rounded-md border px-2 py-1 text-xs font-medium transition ${
                              state.active_reply_version === ver
                                ? 'border-vaidh-navy bg-indigo-50 text-vaidh-navy'
                                : 'border-slate-200 text-ink-muted hover:bg-slate-50'
                            }`}
                          >
                            {ver === 'v1' ? t.popover.v1 : t.popover.v2}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5 text-xs">
                    <button
                      onClick={() => updateState({ simulate_model_failure: !state.simulate_model_failure })}
                      className={`inline-flex items-center gap-1 rounded px-2 py-1 font-medium ${
                        state.simulate_model_failure
                          ? 'bg-red-100 text-red-800'
                          : 'bg-slate-100 text-ink-muted hover:bg-red-50 hover:text-red-700'
                      }`}
                    >
                      <AlertTriangle className="h-3 w-3" />
                      {state.simulate_model_failure ? t.popover.simFailureOn : t.popover.simFailureOff}
                    </button>
                    <button onClick={handleReset} className="inline-flex items-center gap-1 text-ink-subtle hover:text-ink">
                      <RotateCcw className="h-3 w-3" />
                      {t.popover.reset}
                    </button>
                  </div>
                </div>
              )}
            </div>

            <button
              onClick={handleReset}
              title={t.popover.resetTitle}
              className={`flex h-9 w-9 items-center justify-center rounded-lg shadow-card transition ${
                state.simulate_model_failure
                  ? 'bg-red-700 text-white hover:bg-red-800'
                  : 'bg-vaidh-crest text-white hover:bg-slate-800'
              }`}
            >
              {state.simulate_model_failure ? (
                <AlertTriangle className="h-4 w-4" />
              ) : (
                <RotateCcw className="h-3.5 w-3.5 opacity-90" />
              )}
            </button>
          </div>
        </div>
      </header>

      {error && (
        <div className="mx-auto max-w-[1380px] px-6 pt-3">
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-xs text-red-800">{error}</div>
        </div>
      )}

      <main className="mx-auto grid max-w-[1380px] grid-cols-1 gap-8 px-6 py-8 lg:grid-cols-[minmax(0,1fr)_400px] lg:items-start">
        <div className="min-w-0">
          {tab === 'documents' && (
            <DocumentsTab
              lang={lang}
              activeClient={state.active_client}
              activeReplyVersion={state.active_reply_version}
              onSelectSource={(ref, ents) => {
                setSourceRef(ref)
                if (ents) setInspectorEntities(ents)
                setAuditTick((n) => n + 1)
              }}
              onSwitchReplyVersion={(ver) => updateState({ active_reply_version: ver })}
              onGoMetrics={() => setTab('system')}
              onOpenDiff={() => setDiffOpen(true)}
            />
          )}
          {tab === 'search' && (
            <SearchTab
              lang={lang}
              activeClient={state.active_client}
              activeReplyVersion={state.active_reply_version}
              simulateFailure={state.simulate_model_failure}
              onSelectSource={(ref) => {
                setSourceRef(ref)
                setInspectorEntities([])
              }}
              onSearchCompleted={(res) => {
                setLastSearch(res)
                setAuditTick((n) => n + 1)
              }}
              searchInputRef={searchInputRef}
            />
          )}
          {tab === 'review' && (
            <ReviewTab
              lang={lang}
              activeClient={state.active_client}
              activeReplyVersion={state.active_reply_version}
              onSelectSource={(ref) => {
                setSourceRef(ref)
                setInspectorEntities([])
              }}
              onSwitchReplyVersion={(ver) => updateState({ active_reply_version: ver })}
              onOpenDiff={() => setDiffOpen(true)}
              onExportBriefMd={handleExportBriefMd}
              onPrintBrief={handlePrintBrief}
            />
          )}
          {tab === 'minutes' && (
            <MinutesTab
              lang={lang}
              activeClient={state.active_client}
              onSelectSource={(ref) => {
                setSourceRef(ref)
                setInspectorEntities([])
              }}
            />
          )}
          {tab === 'system' && (
            <SystemTab
              lang={lang}
              activeClient={state.active_client}
              activeReplyVersion={state.active_reply_version}
              simulateFailure={state.simulate_model_failure}
              onToggleFailure={() => updateState({ simulate_model_failure: !state.simulate_model_failure })}
            />
          )}
        </div>

        <div className="lg:sticky lg:top-[88px]">
          <SourceInspector
            lang={lang}
            title={t.inspector.title}
            activeClient={state.active_client}
            activeReplyVersion={state.active_reply_version}
            sourceRef={sourceRef}
            entities={inspectorEntities}
            onSelectEntity={handleSelectEntity}
            onClose={() => {
              setSourceRef(null)
              setInspectorEntities([])
            }}
            onOpenVersion={handleOpenVersion}
          />
        </div>
      </main>

      {/* Slide-over Audit & Isolation Proof Drawer */}
      <AuditDrawer open={auditOpen} lang={lang} onClose={() => setAuditOpen(false)} refreshTrigger={auditTick} />

      {/* Side-by-Side v1 vs v2 Reply Diff Modal */}
      <ReplyDiffModal
        open={diffOpen}
        lang={lang}
        onClose={() => setDiffOpen(false)}
        onOpenSource={(ref) => {
          setSourceRef(ref)
          setInspectorEntities([])
        }}
      />

      {/* Keyboard Shortcuts Modal */}
      {shortcutsOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/25 p-4 backdrop-blur-[1px]"
          onClick={() => setShortcutsOpen(false)}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-[440px] rounded-2xl border border-vaidh-cardBorder bg-white p-6 shadow-2xl"
          >
            <div className="flex items-start justify-between">
              <div>
                <h2 className="font-serif text-[22px] font-normal text-ink">{t.shortcuts.title}</h2>
                <p className="mt-0.5 text-[12px] text-ink-subtle">{t.shortcuts.subtitle}</p>
              </div>
              <button
                onClick={() => setShortcutsOpen(false)}
                className="rounded-lg border border-vaidh-border p-1.5 text-ink-muted hover:text-ink"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="mt-4 divide-y divide-slate-100">
              {t.shortcuts.items.map((it) => (
                <div key={it.key} className="flex items-center justify-between gap-4 py-2.5 text-[12.5px]">
                  <span className="text-ink-muted">{it.desc}</span>
                  <kbd className="shrink-0 rounded border border-vaidh-border bg-[#FAF9F6] px-2 py-0.5 font-mono text-[11px] font-semibold text-ink">
                    {it.key}
                  </kbd>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
