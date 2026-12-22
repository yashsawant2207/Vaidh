import React, { useEffect, useState } from 'react'
import { ArrowRight, GitCompare, X } from 'lucide-react'
import { api, SourceRef } from '../api/client'
import { I18N, UiLang } from '../i18n'

interface Props {
  open: boolean
  lang: UiLang
  onClose: () => void
  onOpenSource: (ref: SourceRef) => void
}

export const ReplyDiffModal: React.FC<Props> = ({ open, lang, onClose, onOpenSource }) => {
  const t = I18N[lang].diff
  const [diff, setDiff] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    setLoading(true)
    setErr(null)
    api
      .diffDocumentVersions('matter-a-response', 'v1', 'v2')
      .then(setDiff)
      .catch((e) => setErr(e.message))
      .finally(() => setLoading(false))
  }, [open])

  if (!open) return null

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4 backdrop-blur-[1px]"
      onClick={onClose}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="flex max-h-[88vh] w-full max-w-[980px] flex-col overflow-hidden rounded-2xl border border-vaidh-cardBorder bg-[#FAF9F6] shadow-2xl"
      >
        {/* Header */}
        <div className="flex items-start justify-between border-b border-vaidh-border bg-white px-6 py-4">
          <div>
            <div className="flex items-center gap-2">
              <GitCompare className="h-4.5 w-4.5 text-vaidh-navy" />
              <h2 className="font-serif text-[24px] font-normal text-ink">{t.title}</h2>
            </div>
            <p className="mt-0.5 text-[12.5px] text-ink-subtle">{t.subtitle}</p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg border border-vaidh-border bg-white p-1.5 text-ink-muted hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6">
          {loading && <p className="text-[13px] text-ink-subtle">{t.loading}</p>}
          {err && (
            <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-[12.5px] text-red-800">{err}</div>
          )}

          {diff && (
            <div className="space-y-5">
              {/* Summary strip */}
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-vaidh-border bg-white px-4 py-3">
                <span className="text-[13px] font-medium text-ink">
                  {t.changeCount.replace('{n}', String(diff.change_count))}
                </span>
                <div className="flex flex-wrap gap-2 text-[11px] font-mono text-ink-subtle">
                  <span>v1: {String(diff.from_sha256 || '').slice(0, 10)}</span>
                  <span>•</span>
                  <span>v2: {String(diff.to_sha256 || '').slice(0, 10)}</span>
                </div>
              </div>

              {/* Exact changed pairs */}
              {diff.changes?.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-[11.5px] font-semibold uppercase tracking-wider text-ink-subtle">
                    {t.changedTitle}
                  </h3>
                  <div className="space-y-1.5">
                    {diff.changes.map((c: any, idx: number) => (
                      <div
                        key={idx}
                        className="flex flex-wrap items-center gap-2 rounded-lg border border-vaidh-border bg-white px-3.5 py-2 text-[12.5px]"
                      >
                        <span className="rounded bg-red-50 px-2 py-0.5 font-medium text-red-800 line-through">
                          {c.old || '∅'}
                        </span>
                        <ArrowRight className="h-3.5 w-3.5 shrink-0 text-ink-subtle" />
                        <span className="rounded bg-emerald-50 px-2 py-0.5 font-medium text-emerald-900">
                          {c.new || '∅'}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Side-by-side full text */}
              <div className="grid gap-4 md:grid-cols-2">
                {/* Left: v1 */}
                <div className="rounded-xl border border-vaidh-border bg-white p-4">
                  <div className="mb-3 flex items-center justify-between border-b border-slate-100 pb-2">
                    <div>
                      <div className="text-[13.5px] font-semibold text-ink">{t.origHeading}</div>
                      <div className="text-[11px] text-ink-subtle">response_v1.pdf • p.{diff.from_page}</div>
                    </div>
                    <button
                      onClick={() => {
                        onOpenSource({ kind: 'pdf', document_id: 'matter-a-response', version_id: 'v1', page: 1 })
                        onClose()
                      }}
                      className="text-[11.5px] font-medium text-vaidh-navy hover:underline"
                    >
                      {t.openSource}
                    </button>
                  </div>
                  <div className="whitespace-pre-wrap text-[12.5px] leading-[1.65] text-ink-muted">
                    {diff.segments.map((seg: any, i: number) => {
                      if (seg.op === 'equal') return <span key={i}>{seg.old}</span>
                      if (seg.old) {
                        return (
                          <mark key={i} className="rounded bg-red-100/90 px-0.5 font-medium text-red-900 line-through">
                            {seg.old}
                          </mark>
                        )
                      }
                      return null
                    })}
                  </div>
                </div>

                {/* Right: v2 */}
                <div className="rounded-xl border border-vaidh-border bg-white p-4">
                  <div className="mb-3 flex items-center justify-between border-b border-slate-100 pb-2">
                    <div>
                      <div className="text-[13.5px] font-semibold text-ink">{t.corrHeading}</div>
                      <div className="text-[11px] text-ink-subtle">response_v2.pdf • p.{diff.to_page}</div>
                    </div>
                    <button
                      onClick={() => {
                        onOpenSource({ kind: 'pdf', document_id: 'matter-a-response', version_id: 'v2', page: 1 })
                        onClose()
                      }}
                      className="text-[11.5px] font-medium text-vaidh-navy hover:underline"
                    >
                      {t.openSource}
                    </button>
                  </div>
                  <div className="whitespace-pre-wrap text-[12.5px] leading-[1.65] text-ink-muted">
                    {diff.segments.map((seg: any, i: number) => {
                      if (seg.op === 'equal') return <span key={i}>{seg.new}</span>
                      if (seg.new) {
                        return (
                          <mark key={i} className="rounded bg-emerald-100/90 px-0.5 font-medium text-emerald-950">
                            {seg.new}
                          </mark>
                        )
                      }
                      return null
                    })}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
