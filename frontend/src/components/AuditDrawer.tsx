import React, { useEffect, useState } from 'react'
import { CheckCircle2, Info, RefreshCw, ShieldAlert, ShieldCheck, X } from 'lucide-react'
import { api } from '../api/client'
import { I18N, UiLang } from '../i18n'

interface Props {
  open: boolean
  lang: UiLang
  onClose: () => void
  refreshTrigger: number
}

export const AuditDrawer: React.FC<Props> = ({ open, lang, onClose, refreshTrigger }) => {
  const t = I18N[lang].audit
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [filter, setFilter] = useState<'all' | 'allowed' | 'blocked' | 'warning'>('all')

  const load = async () => {
    setLoading(true)
    try {
      const res = await api.getAuditLog(120)
      setData(res)
    } catch {
      // keep previous snapshot
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (open) load()
  }, [open, refreshTrigger])

  if (!open) return null

  const events = (data?.events || []).filter((e: any) =>
    filter === 'all' ? true : e.status === filter
  )

  const badge = (status: string) => {
    if (status === 'blocked')
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2 py-0.5 text-[10.5px] font-medium text-red-800">
          <ShieldAlert className="h-3 w-3" /> {t.statusBlocked}
        </span>
      )
    if (status === 'allowed')
      return (
        <span className="pill-amount inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10.5px] font-medium">
          <CheckCircle2 className="h-3 w-3" /> {t.statusAllowed}
        </span>
      )
    if (status === 'warning')
      return (
        <span className="pill-invoice inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10.5px] font-medium">
          <ShieldAlert className="h-3 w-3" /> {t.statusWarning}
        </span>
      )
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[10.5px] font-medium text-ink-muted">
        <Info className="h-3 w-3" /> {t.statusInfo}
      </span>
    )
  }

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/25 backdrop-blur-[1px]" onClick={onClose}>
      <aside
        onClick={(e) => e.stopPropagation()}
        className="flex h-full w-full max-w-[460px] flex-col border-l border-vaidh-cardBorder bg-[#FAF9F6] shadow-2xl"
      >
        <div className="flex items-start justify-between border-b border-vaidh-border bg-white px-5 py-4">
          <div>
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4.5 w-4.5 text-emerald-700" />
              <h2 className="font-serif text-[22px] font-normal text-ink">{t.title}</h2>
            </div>
            <p className="mt-0.5 text-[12px] text-ink-subtle">{t.subtitle}</p>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              onClick={load}
              title={t.refreshBtn}
              className="rounded-lg border border-vaidh-border bg-white p-1.5 text-ink-muted hover:text-ink"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            </button>
            <button
              onClick={onClose}
              className="rounded-lg border border-vaidh-border bg-white p-1.5 text-ink-muted hover:text-ink"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        {/* Live counts */}
        <div className="grid grid-cols-3 gap-2 border-b border-vaidh-border bg-white px-5 py-3 text-center">
          <div className="rounded-lg border border-emerald-200/70 bg-emerald-50/50 py-2">
            <div className="text-[16px] font-semibold text-emerald-900">{data?.allowed_count ?? 0}</div>
            <div className="text-[10.5px] text-emerald-800">{t.allowedLabel}</div>
          </div>
          <div className="rounded-lg border border-red-200/70 bg-red-50/50 py-2">
            <div className="text-[16px] font-semibold text-red-900">{data?.blocked_count ?? 0}</div>
            <div className="text-[10.5px] text-red-800">{t.blockedLabel}</div>
          </div>
          <div className="rounded-lg border border-vaidh-border bg-[#FAF9F6] py-2">
            <div className="text-[16px] font-semibold text-ink">{data?.cache_entries ?? 0}</div>
            <div className="text-[10.5px] text-ink-subtle">{t.cacheLabel}</div>
          </div>
        </div>

        {/* Filter pills */}
        <div className="flex flex-wrap items-center gap-1.5 px-5 py-3">
          {(['all', 'allowed', 'blocked', 'warning'] as const).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`rounded-full border px-3 py-1 text-[11.5px] font-medium transition ${
                filter === f
                  ? 'border-vaidh-navy bg-vaidh-navy text-white'
                  : 'border-vaidh-border bg-white text-ink-muted hover:text-ink'
              }`}
            >
              {f === 'all'
                ? t.filterAll
                : f === 'allowed'
                ? t.statusAllowed
                : f === 'blocked'
                ? t.statusBlocked
                : t.statusWarning}
            </button>
          ))}
        </div>

        {/* Events list */}
        <div className="flex-1 space-y-2 overflow-y-auto px-5 pb-5">
          {events.length === 0 && (
            <div className="rounded-xl border border-dashed border-vaidh-border bg-white p-6 text-center text-[12.5px] text-ink-subtle">
              {t.empty}
            </div>
          )}
          {events.map((e: any) => (
            <div key={e.id} className="rounded-xl border border-vaidh-border bg-white p-3 text-[12px] shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                {badge(e.status)}
                <span className="font-mono text-[10.5px] text-ink-subtle">
                  {String(e.ts || '').replace('T', ' ').replace('Z', '')} • {e.client}
                </span>
              </div>
              <p className="mt-1.5 font-medium text-ink">{e.summary}</p>
              {e.detail && <p className="mt-0.5 text-[11px] leading-relaxed text-ink-subtle">{e.detail}</p>}
            </div>
          ))}
        </div>

        <div className="border-t border-vaidh-border bg-white px-5 py-3 text-[11px] text-ink-subtle">
          {t.footerNote}
        </div>
      </aside>
    </div>
  )
}
