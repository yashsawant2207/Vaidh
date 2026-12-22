import React, { useEffect, useMemo, useState } from 'react'
import { AlertTriangle, CheckSquare, Download, Lock, Printer, Square } from 'lucide-react'
import { api, ClientId, SourceRef } from '../api/client'
import { friendlyMeetingRole, I18N, UiLang } from '../i18n'
import {
  exportMinutesCsv,
  exportMinutesMarkdown,
  MinutesExportRow,
  printMinutesChecklist,
} from '../utils/exportBrief'

interface Props {
  lang: UiLang
  activeClient: ClientId
  onSelectSource: (ref: SourceRef) => void
}

const ROLE_PILL: Record<string, string> = {
  FACT: 'pill-date',
  LEGAL_REFERENCE: 'pill-law',
  LEGAL_INTERPRETATION: 'bg-violet-50 text-violet-800',
  DOCUMENT_STATUS: 'pill-invoice',
  ACTION_ITEM: 'pill-amount',
  DECISION: 'pill-law',
  RECOMMENDATION: 'pill-party',
  OPEN_QUESTION: 'bg-fuchsia-50 text-fuchsia-800',
  RISK: 'bg-red-50 text-red-800',
  SCHEDULED_EVENT: 'pill-date',
  DEADLINE: 'pill-invoice',
  OTHER: 'bg-slate-100 text-ink-subtle',
}

const STORAGE_KEY = 'vaidh_minutes_checked_v1'
const LOW_CONF_THRESHOLD = 0.65

export const MinutesTab: React.FC<Props> = ({ lang, activeClient, onSelectSource }) => {
  const t = I18N[lang].minutes
  const te = I18N[lang].minutesExtras
  const tw = I18N[lang].warnings

  const [minutes, setMinutes] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [showAll, setShowAll] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [quickFilter, setQuickFilter] = useState<'all' | 'missing' | 'low_conf'>('all')
  const [speakerFilter, setSpeakerFilter] = useState<string>('ALL')
  const [roleFilter, setRoleFilter] = useState<string>('ALL')
  const [checkedIds, setCheckedIds] = useState<Record<string, boolean>>(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY)
      return raw ? JSON.parse(raw) : {}
    } catch {
      return {}
    }
  })

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(checkedIds))
    } catch {
      // ignore storage quota errors
    }
  }, [checkedIds])

  useEffect(() => {
    if (activeClient !== 'matter-a') {
      setMinutes(null)
      setError(null)
      return
    }
    setLoading(true)
    api
      .getMinutes()
      .then(setMinutes)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [activeClient])

  const speakers = useMemo(() => {
    const s = new Set<string>()
    for (const sp of minutes?.predicted_spans || []) {
      if (sp.speaker) s.add(sp.speaker)
    }
    return Array.from(s)
  }, [minutes])

  const roles = useMemo(() => {
    const r = new Set<string>()
    for (const sp of minutes?.predicted_spans || []) {
      if (sp.predicted_role) r.add(sp.predicted_role)
    }
    return Array.from(r)
  }, [minutes])

  if (activeClient !== 'matter-a') {
    return (
      <div className="space-y-6">
        <h1 className="font-serif text-[36px] font-normal leading-[1.18] text-ink">{t.lockedTitle}</h1>
        <div className="editorial-card border-emerald-200 bg-emerald-50/50 p-6 text-[13.5px] text-emerald-950">
          <div className="flex items-center gap-2 font-semibold">
            <Lock className="h-4 w-4" />
            {t.lockedHeading}
          </div>
          <p className="mt-2 leading-relaxed text-emerald-900/80">{t.lockedBody}</p>
        </div>
      </div>
    )
  }

  const toggleCheck = (spanId: string, e: React.MouseEvent) => {
    e.stopPropagation()
    setCheckedIds((prev) => ({ ...prev, [spanId]: !prev[spanId] }))
  }

  const openSpan = (sp: any) => {
    onSelectSource({
      kind: 'transcript',
      document_id: 'client_a_meeting',
      offset_start: sp.offset_start,
      offset_end: sp.offset_end,
    })
  }

  const sectionOrder = [
    'pending_actions',
    'decisions',
    'required_documents',
    'recommendations_not_committed',
    'scheduled_events_and_deadlines',
    'relevant_statements_and_law',
    'risks',
    'open_questions',
  ]

  const matchesFilters = (it: any, isAction: boolean): boolean => {
    if (speakerFilter !== 'ALL' && it.speaker !== speakerFilter) return false
    if (roleFilter !== 'ALL' && it.predicted_role !== roleFilter) return false
    if (quickFilter === 'missing') {
      if (!isAction) return false
      return it.owner === 'not stated' || it.deadline === 'not stated'
    }
    if (quickFilter === 'low_conf') {
      return typeof it.confidence === 'number' && it.confidence < LOW_CONF_THRESHOLD
    }
    return true
  }

  const buildExportRows = (): MinutesExportRow[] => {
    if (!minutes?.minutes) return []
    const rows: MinutesExportRow[] = []
    for (const key of sectionOrder) {
      const secTitle = t.sections[key]?.title || key
      for (const it of minutes.minutes[key] || []) {
        if (!matchesFilters(it, key === 'pending_actions')) continue
        rows.push({
          span_id: it.span_id,
          section: secTitle,
          role: it.predicted_role || '',
          speaker: it.speaker || it.turn_id || '',
          owner: key === 'pending_actions' ? it.owner || 'not stated' : '',
          deadline: key === 'pending_actions' ? it.deadline || 'not stated' : '',
          checked: !!checkedIds[it.span_id],
          confidence: typeof it.confidence === 'number' ? it.confidence : null,
          text: it.text || '',
        })
      }
    }
    return rows
  }

  const actionItems = minutes?.minutes?.pending_actions || []
  const doneCount = actionItems.filter((a: any) => checkedIds[a.span_id]).length

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-[36px] font-normal leading-[1.18] tracking-[-0.015em] text-ink">
          {t.title}
        </h1>
        <p className="mt-2.5 max-w-[640px] text-[15px] leading-relaxed text-ink-muted">{t.subtitle}</p>
      </div>

      {loading && <p className="text-xs text-ink-subtle">{t.loading}</p>}
      {error && <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-800">{error}</div>}

      {minutes && (
        <>
          {/* Filter + Export Toolbar */}
          <section className="editorial-card flex flex-col gap-3 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5">
                {(
                  [
                    ['all', te.filterAll],
                    ['missing', te.filterMissing],
                    ['low_conf', te.filterLowConf],
                  ] as const
                ).map(([id, label]) => (
                  <button
                    key={id}
                    onClick={() => setQuickFilter(id)}
                    className={`rounded-full border px-3 py-1 text-[11.5px] font-medium transition ${
                      quickFilter === id
                        ? 'border-vaidh-navy bg-vaidh-navy text-white'
                        : 'border-vaidh-border bg-[#FAF9F6] text-ink-muted hover:text-ink'
                    }`}
                  >
                    {label}
                  </button>
                ))}
                {speakers.length > 0 && (
                  <select
                    value={speakerFilter}
                    onChange={(e) => setSpeakerFilter(e.target.value)}
                    className="rounded-full border border-vaidh-border bg-white px-2.5 py-1 text-[11.5px] text-ink"
                  >
                    <option value="ALL">{te.speakerAll}</option>
                    {speakers.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                )}
                {roles.length > 0 && (
                  <select
                    value={roleFilter}
                    onChange={(e) => setRoleFilter(e.target.value)}
                    className="rounded-full border border-vaidh-border bg-white px-2.5 py-1 text-[11.5px] text-ink"
                  >
                    <option value="ALL">{te.roleAll}</option>
                    {roles.map((r) => (
                      <option key={r} value={r}>
                        {friendlyMeetingRole(r, lang)}
                      </option>
                    ))}
                  </select>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  onClick={() => exportMinutesCsv(buildExportRows())}
                  className="inline-flex items-center gap-1 rounded-lg border border-vaidh-border bg-white px-2.5 py-1.5 text-[11.5px] font-medium text-ink hover:border-vaidh-navy/40"
                >
                  <Download className="h-3 w-3" /> {te.exportCsv}
                </button>
                <button
                  onClick={() => exportMinutesMarkdown(buildExportRows())}
                  className="inline-flex items-center gap-1 rounded-lg border border-vaidh-border bg-white px-2.5 py-1.5 text-[11.5px] font-medium text-ink hover:border-vaidh-navy/40"
                >
                  <Download className="h-3 w-3" /> {te.exportMd}
                </button>
                <button
                  onClick={() => printMinutesChecklist(buildExportRows(), t.title)}
                  className="inline-flex items-center gap-1 rounded-lg bg-vaidh-navy px-2.5 py-1.5 text-[11.5px] font-medium text-white hover:bg-vaidh-navyHover"
                >
                  <Printer className="h-3 w-3" /> {te.printBtn}
                </button>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2 text-[11.5px] text-ink-subtle">
              <span>
                {t.countLabel.replace('{n}', String(minutes.total_predicted_spans))}
                {actionItems.length > 0 && (
                  <>
                    {' '}
                    • <strong className="text-ink">{te.doneCount.replace('{done}', String(doneCount)).replace('{total}', String(actionItems.length))}</strong>
                  </>
                )}
              </span>
              <button onClick={() => setShowAll((s) => !s)} className="editorial-link text-[12.5px]">
                {showAll ? t.showStructuredBtn : t.showAllBtn}
              </button>
            </div>
          </section>

          {!showAll ? (
            <div className="grid gap-4 md:grid-cols-2">
              {sectionOrder.map((key) => {
                const sec = t.sections[key]
                const rawItems = minutes.minutes?.[key] || []
                const items = rawItems.filter((it: any) => matchesFilters(it, key === 'pending_actions'))
                if (items.length === 0 && (quickFilter !== 'all' || speakerFilter !== 'ALL' || roleFilter !== 'ALL')) {
                  return null
                }
                return (
                  <section key={key} className="editorial-card p-5">
                    <h2 className="text-[14px] font-semibold text-ink">
                      {sec.title} <span className="font-normal text-ink-subtle">({items.length})</span>
                    </h2>
                    <div className="mt-3 max-h-72 space-y-2 overflow-y-auto pr-1">
                      {items.length === 0 && <p className="text-[12px] italic text-ink-subtle">{sec.empty}</p>}
                      {items.map((it: any) => {
                        const isChecked = !!checkedIds[it.span_id]
                        const lowConf = typeof it.confidence === 'number' && it.confidence < LOW_CONF_THRESHOLD
                        return (
                          <div
                            key={it.span_id}
                            onClick={() => openSpan(it)}
                            className={`flex cursor-pointer items-start gap-2.5 rounded-lg border p-3 text-left text-[12.5px] transition ${
                              isChecked
                                ? 'border-emerald-200 bg-emerald-50/40'
                                : 'border-vaidh-border bg-[#FAF9F6] hover:border-vaidh-navy/40 hover:bg-white'
                            }`}
                          >
                            {key === 'pending_actions' && (
                              <button
                                onClick={(e) => toggleCheck(it.span_id, e)}
                                className="mt-0.5 shrink-0 text-vaidh-navy"
                                aria-label="Toggle checklist item"
                              >
                                {isChecked ? (
                                  <CheckSquare className="h-4 w-4 text-emerald-700" />
                                ) : (
                                  <Square className="h-4 w-4 text-slate-400" />
                                )}
                              </button>
                            )}
                            <div className="min-w-0 flex-1">
                              <p className={`leading-relaxed ${isChecked ? 'line-through text-ink-subtle' : 'text-ink'}`}>
                                {it.text}
                              </p>
                              <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-ink-subtle">
                                <span className="font-medium text-ink-muted">{it.speaker || it.turn_id}</span>
                                {key === 'pending_actions' && (
                                  <>
                                    <span>
                                      • {t.whoLabel}{' '}
                                      <strong className="font-medium text-ink">
                                        {it.owner === 'not stated' ? t.notAssigned : it.owner}
                                      </strong>
                                    </span>
                                    <span>
                                      • {t.dueLabel}{' '}
                                      <strong className="font-medium text-ink">
                                        {it.deadline === 'not stated' ? t.noDeadline : it.deadline}
                                      </strong>
                                    </span>
                                  </>
                                )}
                                {lowConf && (
                                  <span
                                    title={tw.lowConfHint}
                                    className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-medium text-amber-900"
                                  >
                                    <AlertTriangle className="h-2.5 w-2.5" />
                                    {tw.lowConfBadge.replace('{pct}', String(Math.round(it.confidence * 100)))}
                                  </span>
                                )}
                                {it.status && it.status !== 'active' && (
                                  <span className="pill-invoice rounded-full px-2 py-0.5 text-[10px] font-medium">
                                    {t.cancelledBadge}
                                  </span>
                                )}
                              </div>
                            </div>
                          </div>
                        )
                      })}
                    </div>
                  </section>
                )
              })}
            </div>
          ) : (
            <section className="editorial-card p-5">
              <div className="max-h-[540px] space-y-2 overflow-y-auto pr-1 text-[12.5px]">
                {minutes.predicted_spans
                  .filter((sp: any) => matchesFilters(sp, sp.predicted_role === 'ACTION_ITEM'))
                  .map((sp: any) => {
                    const lowConf = typeof sp.confidence === 'number' && sp.confidence < LOW_CONF_THRESHOLD
                    return (
                      <button
                        key={sp.span_id}
                        onClick={() => openSpan(sp)}
                        className="flex w-full items-start gap-2.5 rounded-lg border border-slate-100 p-2.5 text-left transition hover:border-vaidh-navy/30 hover:bg-[#FAF9F6]"
                      >
                        <span className="shrink-0 text-[11px] font-medium text-ink-subtle">{sp.speaker || sp.turn_id}</span>
                        <span
                          className={`shrink-0 rounded-full px-2 py-0.5 text-[10.5px] font-medium ${
                            ROLE_PILL[sp.predicted_role] || ROLE_PILL.OTHER
                          }`}
                        >
                          {friendlyMeetingRole(sp.predicted_role, lang)}
                        </span>
                        <span className="flex-1 text-ink">{sp.text}</span>
                        {lowConf && (
                          <span className="shrink-0 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-medium text-amber-900">
                            {Math.round(sp.confidence * 100)}%
                          </span>
                        )}
                      </button>
                    )
                  })}
              </div>
            </section>
          )}
        </>
      )}
    </div>
  )
}
