import React, { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { AlertTriangle, FileText, Image as ImageIcon, Maximize2, Minimize2, Quote, X } from 'lucide-react'
import { api, ClientId, ReplyVersion, SourceContentResponse, SourceRef } from '../api/client'
import { friendlyDocName, friendlyEntityLabel, I18N, UiLang } from '../i18n'

interface Props {
  lang: UiLang
  title: string
  activeClient: ClientId
  activeReplyVersion: ReplyVersion
  sourceRef: SourceRef | null
  entities?: any[]
  onSelectEntity?: (ent: any) => void
  onClose: () => void
  onOpenVersion?: (versionId: 'v1' | 'v2') => void
}

export function entityPillClass(label: string): string {
  switch (label) {
    case 'AMOUNT': return 'pill-amount'
    case 'DATE': return 'pill-date'
    case 'LAW_REF': return 'pill-law'
    case 'INVOICE_REF': return 'pill-invoice'
    default: return 'pill-party'
  }
}

function renderQuote(text: string, start?: number | null, end?: number | null, full = false) {
  if (
    start === null || start === undefined ||
    end === null || end === undefined ||
    start < 0 || end <= start || start >= text.length
  ) {
    const preview = !full && text.length > 520 ? `${text.slice(0, 520)}…` : text
    return <span className="whitespace-pre-wrap">{preview}</span>
  }
  const safeEnd = Math.min(end, text.length)
  const pad = full ? text.length : 160
  const showStart = Math.max(0, start - pad)
  const showEnd = Math.min(text.length, safeEnd + pad)
  return (
    <span className="whitespace-pre-wrap">
      {showStart > 0 ? '…' : ''}
      {text.slice(showStart, start)}
      <mark className="source-highlight" id="vaidh-active-mark">
        {text.slice(start, safeEnd)}
      </mark>
      {text.slice(safeEnd, showEnd)}
      {showEnd < text.length ? '…' : ''}
    </span>
  )
}

export const SourceInspector: React.FC<Props> = ({
  lang,
  title,
  activeClient,
  activeReplyVersion,
  sourceRef,
  entities,
  onSelectEntity,
  onClose,
  onOpenVersion,
}) => {
  const t = I18N[lang].inspector
  const [data, setData] = useState<SourceContentResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [viewMode, setViewMode] = useState<'quote' | 'image'>('quote')
  const [showAllEnts, setShowAllEnts] = useState(false)
  const [fullscreen, setFullscreen] = useState(false)
  const [docVersions, setDocVersions] = useState<any[]>([])
  const quoteRef = useRef<HTMLQuoteElement | null>(null)
  const fullQuoteRef = useRef<HTMLQuoteElement | null>(null)

  useEffect(() => {
    if (!fullscreen) return
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation()
        setFullscreen(false)
      }
    }
    window.addEventListener('keydown', onEsc)
    return () => window.removeEventListener('keydown', onEsc)
  }, [fullscreen])

  useEffect(() => {
    if (activeClient === 'matter-a') {
      api
        .listDocuments()
        .then((res) => {
          setDocVersions((res.client_documents || []).filter((d: any) => d.document_id === 'matter-a-response'))
        })
        .catch(() => setDocVersions([]))
    } else {
      setDocVersions([])
    }
  }, [activeClient, activeReplyVersion])

  useEffect(() => {
    setViewMode('quote')
    if (!sourceRef) {
      setData(null)
      setError(null)
      return
    }
    let cancelled = false
    setLoading(true)
    setError(null)
    api
      .getSource(sourceRef)
      .then((res) => {
        if (!cancelled) {
          setData(res)
          setTimeout(() => {
            const box = quoteRef.current
            const mark = box?.querySelector('#vaidh-active-mark') as HTMLElement | null
            if (box && mark) {
              box.scrollTop = Math.max(0, mark.offsetTop - box.clientHeight / 2)
            }
          }, 60)
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err.message)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [sourceRef])

  const shownEnts = showAllEnts ? entities || [] : (entities || []).slice(0, 6)

  const docDisplayTitle = loading
    ? t.loading
    : data
    ? data.kind === 'upload'
      ? data.title || data.document_id
      : friendlyDocName(data.document_id, data.version_id, lang)
    : t.nothingSelected

  return (
    <>
    <aside className="rounded-2xl border border-vaidh-cardBorder bg-white p-5 shadow-panel">
      <div className="mb-3 flex items-start justify-between gap-2">
        <div>
          <h2 className="font-serif text-[21px] font-medium leading-tight tracking-tight text-ink">{title}</h2>
          <p className="mt-0.5 text-[11.5px] text-ink-subtle">{t.subtitle}</p>
        </div>
        {sourceRef && (
          <div className="flex shrink-0 items-center gap-1">
            {data && (
              <button
                onClick={() => setFullscreen(true)}
                title={t.fullscreenBtn}
                aria-label={t.fullscreenBtn}
                className="rounded-lg p-1 text-ink-subtle transition hover:bg-slate-100 hover:text-vaidh-navy"
              >
                <Maximize2 className="h-4 w-4" />
              </button>
            )}
            <button
              onClick={onClose}
              className="rounded-lg p-1 text-ink-subtle transition hover:bg-slate-100 hover:text-ink"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>

      {error && (
        <div className="mb-3 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800">
          <div className="flex items-center gap-1.5 font-semibold">
            <AlertTriangle className="h-4 w-4" />
            {t.cannotOpen}
          </div>
          <p className="mt-1">{error}</p>
        </div>
      )}

      <div className="space-y-3.5">
        <div className="rounded-xl border border-vaidh-border bg-white p-4">
          <div className="flex items-center justify-between gap-2">
            <div className="text-[13px] font-semibold text-ink">
              {loading
                ? t.loading
                : data
                ? data.kind === 'upload'
                  ? data.title || data.document_id
                  : friendlyDocName(data.document_id, data.version_id, lang)
                : t.nothingSelected}
            </div>
            {data?.page_image_base64 && (
              <div className="flex shrink-0 rounded-md border border-vaidh-border bg-[#FAF9F6] p-0.5 text-[11px]">
                <button
                  onClick={() => setViewMode('quote')}
                  className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-medium ${
                    viewMode === 'quote' ? 'bg-white text-ink shadow-sm' : 'text-ink-subtle'
                  }`}
                >
                  <Quote className="h-3 w-3" /> {t.textBtn}
                </button>
                <button
                  onClick={() => setViewMode('image')}
                  className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-medium ${
                    viewMode === 'image' ? 'bg-white text-ink shadow-sm' : 'text-ink-subtle'
                  }`}
                >
                  <ImageIcon className="h-3 w-3" /> {t.pageBtn}
                </button>
              </div>
            )}
          </div>

          {!data && !loading && (
            <div className="mt-3 flex items-center gap-2 text-xs text-ink-subtle">
              <FileText className="h-4 w-4 text-slate-300" />
              <span>{t.emptyHint}</span>
            </div>
          )}

          {data && !loading && (
            <div className="mt-2.5 space-y-2.5">
              {data.superseded_by && (
                <div className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-[11.5px] leading-snug text-amber-900">
                  <strong>{t.olderCopyTitle}</strong>{' '}
                  {t.olderCopyBody.replace('{ver}', data.superseded_by)}
                </div>
              )}

              {data.extraction_method?.toLowerCase().includes('ocr') && (
                <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50/70 px-3 py-2 text-[11.5px] leading-snug text-amber-950">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-700" />
                  <span>
                    <strong>{I18N[lang].warnings.ocrTitle}</strong> {I18N[lang].warnings.ocrBody}
                  </span>
                </div>
              )}

              {viewMode === 'image' && data.page_image_base64 ? (
                <div className="overflow-hidden rounded-lg border border-vaidh-border bg-slate-50">
                  <img
                    src={`data:image/png;base64,${data.page_image_base64}`}
                    alt={`${data.document_id} page ${data.page}`}
                    className="w-full"
                  />
                </div>
              ) : (
                <>
                  <blockquote
                    ref={quoteRef}
                    className="relative max-h-60 overflow-y-auto rounded-lg bg-[#FAF9F6] px-3 py-2.5 text-[12.5px] leading-relaxed text-ink"
                  >
                    “{renderQuote(data.text, data.offset_start, data.offset_end)}”
                  </blockquote>
                  <p className="text-[10.5px] italic text-ink-subtle">{t.verbatimNote}</p>
                </>
              )}

              <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-ink-subtle">
                {data.page !== undefined && (
                  <span>
                    {data.total_pages
                      ? t.pageOf.replace('{page}', String(data.page)).replace('{total}', String(data.total_pages))
                      : t.pageSingle.replace('{page}', String(data.page))}
                  </span>
                )}
                <span>
                  {data.page !== undefined ? '• ' : ''}
                  {data.scope === 'public_shared' ? t.scopePublic : data.scope === 'matter-a' ? t.scopeA : t.scopeB}
                </span>
                {data.extraction_method?.includes('ocr') && <span>• {t.readFromScan}</span>}
              </div>
            </div>
          )}
        </div>

        {data && entities && entities.length > 0 && (
          <div className="rounded-xl border border-vaidh-border bg-white p-4">
            <div className="text-[13px] font-semibold text-ink">{t.keyDetails}</div>
            <p className="mt-0.5 text-[11px] text-ink-subtle">{t.keyDetailsSub}</p>
            <div className="mt-2.5 flex flex-wrap gap-1.5">
              {shownEnts.map((ent, idx) => (
                <button
                  key={idx}
                  onClick={() => onSelectEntity?.(ent)}
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium transition hover:brightness-95 ${entityPillClass(
                    ent.label
                  )}`}
                >
                  {friendlyEntityLabel(ent.label, lang)}: {ent.text}
                </button>
              ))}
            </div>
            {entities.length > 6 && (
              <button
                onClick={() => setShowAllEnts((v) => !v)}
                className="mt-2.5 text-[11.5px] font-medium text-vaidh-navy hover:underline"
              >
                {showAllEnts ? t.showFewer : t.showAll.replace('{n}', String(entities.length))}
              </button>
            )}
          </div>
        )}

        {activeClient === 'matter-a' ? (
          <div className="rounded-xl border border-vaidh-border bg-white p-4">
            <div className="text-[13px] font-semibold text-ink">{t.replyCopiesTitle}</div>
            <div className="mt-2 space-y-1 text-[12px] text-ink-muted">
              {docVersions.map((dv) => (
                <div key={dv.version_id} className="flex items-center justify-between gap-2">
                  <span>{dv.version_id === 'v1' ? t.origReplyLabel : t.corrReplyLabel}</span>
                  <div className="flex items-center gap-2">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10.5px] font-medium ${
                        dv.is_active_version ? 'pill-amount' : 'bg-slate-100 text-ink-subtle'
                      }`}
                    >
                      {dv.is_active_version ? t.inUseNow : t.archived}
                    </span>
                    {onOpenVersion && (
                      <button
                        onClick={() => onOpenVersion(dv.version_id)}
                        className="text-[11.5px] font-medium text-vaidh-navy hover:underline"
                      >
                        {t.readBtn}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
            <p className="mt-2 text-[11px] text-ink-subtle">{t.replyCopiesNote}</p>
          </div>
        ) : (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-4">
            <div className="text-[13px] font-semibold text-emerald-950">{t.clientBTitle}</div>
            <p className="mt-1 text-[12px] text-emerald-900/80">{t.clientBBody}</p>
          </div>
        )}
      </div>
    </aside>

    {fullscreen && data && createPortal(
      <div
        className="fixed inset-0 z-[100] flex items-center justify-center bg-black/45 p-3 backdrop-blur-[2px] sm:p-6"
        onClick={() => setFullscreen(false)}
      >
        <div
          onClick={(e) => e.stopPropagation()}
          className="flex h-full max-h-[92vh] w-full max-w-[1260px] flex-col overflow-hidden rounded-2xl border border-vaidh-cardBorder bg-[#FAF9F6] shadow-2xl"
        >
          {/* Fullscreen Header */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-vaidh-border bg-white px-6 py-4">
            <div className="min-w-0">
              <div className="truncate font-serif text-[22px] font-normal leading-tight text-ink">
                {docDisplayTitle}
              </div>
              <div className="mt-0.5 flex flex-wrap items-center gap-x-2 text-[11.5px] text-ink-subtle">
                {data.page !== undefined && (
                  <span>
                    {data.total_pages
                      ? t.pageOf.replace('{page}', String(data.page)).replace('{total}', String(data.total_pages))
                      : t.pageSingle.replace('{page}', String(data.page))}
                  </span>
                )}
                <span>
                  {data.page !== undefined ? '• ' : ''}
                  {data.scope === 'public_shared' ? t.scopePublic : data.scope === 'matter-a' ? t.scopeA : t.scopeB}
                </span>
                {data.extraction_method?.includes('ocr') && <span>• {t.readFromScan}</span>}
              </div>
            </div>

            <div className="flex items-center gap-2">
              {data.page_image_base64 && (
                <div className="flex rounded-lg border border-vaidh-border bg-[#FAF9F6] p-0.5 text-[12px]">
                  <button
                    onClick={() => setViewMode('quote')}
                    className={`inline-flex items-center gap-1 rounded-md px-3 py-1 font-medium ${
                      viewMode === 'quote' ? 'bg-white text-ink shadow-sm' : 'text-ink-subtle'
                    }`}
                  >
                    <Quote className="h-3.5 w-3.5" /> {t.textBtn}
                  </button>
                  <button
                    onClick={() => setViewMode('image')}
                    className={`inline-flex items-center gap-1 rounded-md px-3 py-1 font-medium ${
                      viewMode === 'image' ? 'bg-white text-ink shadow-sm' : 'text-ink-subtle'
                    }`}
                  >
                    <ImageIcon className="h-3.5 w-3.5" /> {t.pageBtn}
                  </button>
                </div>
              )}
              <button
                onClick={() => setFullscreen(false)}
                title={t.exitFullscreenBtn}
                className="inline-flex items-center gap-1.5 rounded-lg border border-vaidh-border bg-white px-3 py-1.5 text-[12px] font-medium text-ink transition hover:border-slate-300 hover:bg-slate-50"
              >
                <Minimize2 className="h-3.5 w-3.5" />
                {t.exitFullscreenBtn}
              </button>
            </div>
          </div>

          {/* Fullscreen Body */}
          <div className="grid min-h-0 flex-1 grid-cols-1 gap-5 overflow-hidden p-5 lg:grid-cols-[minmax(0,1fr)_300px]">
            <div className="flex min-h-0 flex-col gap-3 overflow-hidden">
              {data.superseded_by && (
                <div className="shrink-0 rounded-lg border border-amber-300 bg-amber-50 px-3.5 py-2 text-[12px] text-amber-900">
                  <strong>{t.olderCopyTitle}</strong> {t.olderCopyBody.replace('{ver}', data.superseded_by)}
                </div>
              )}
              {data.extraction_method?.toLowerCase().includes('ocr') && (
                <div className="flex shrink-0 items-start gap-2 rounded-lg border border-amber-200 bg-amber-50/70 px-3.5 py-2 text-[12px] text-amber-950">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                  <span>
                    <strong>{I18N[lang].warnings.ocrTitle}</strong> {I18N[lang].warnings.ocrBody}
                  </span>
                </div>
              )}

              {viewMode === 'image' && data.page_image_base64 ? (
                <div className="min-h-0 flex-1 overflow-auto rounded-xl border border-vaidh-border bg-slate-100 p-3 text-center">
                  <img
                    src={`data:image/png;base64,${data.page_image_base64}`}
                    alt={`${data.document_id} page ${data.page}`}
                    className="mx-auto max-w-full rounded bg-white shadow-sm"
                  />
                </div>
              ) : (
                <blockquote
                  ref={fullQuoteRef}
                  className="min-h-0 flex-1 overflow-y-auto rounded-xl border border-vaidh-border bg-white p-6 text-[14.5px] leading-[1.78] text-ink shadow-sm"
                >
                  “{renderQuote(data.text, data.offset_start, data.offset_end, true)}”
                  <div className="mt-4 border-t border-slate-100 pt-3 text-[11.5px] italic text-ink-subtle">
                    {t.verbatimNote}
                  </div>
                </blockquote>
              )}
            </div>

            {/* Fullscreen Right Metadata / Entities Column */}
            <div className="hidden min-h-0 flex-col gap-3 overflow-y-auto lg:flex">
              {entities && entities.length > 0 && (
                <div className="rounded-xl border border-vaidh-border bg-white p-4">
                  <div className="text-[13px] font-semibold text-ink">{t.keyDetails}</div>
                  <p className="mt-0.5 text-[11px] text-ink-subtle">{t.keyDetailsSub}</p>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {entities.map((ent, idx) => (
                      <button
                        key={idx}
                        onClick={() => onSelectEntity?.(ent)}
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium transition hover:brightness-95 ${entityPillClass(
                          ent.label
                        )}`}
                      >
                        {friendlyEntityLabel(ent.label, lang)}: {ent.text}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <div className="rounded-xl border border-vaidh-border bg-white p-4 text-[11.5px] text-ink-subtle">
                <div className="font-semibold text-ink">{title}</div>
                <p className="mt-1 leading-relaxed">{t.verbatimNote}</p>
              </div>
            </div>
          </div>
        </div>
      </div>,
      document.body
    )}
    </>
  )
}
