import React, { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, Copy, FileText, GitCompare, Trash2, Upload } from 'lucide-react'
import { api, ClientId, ReplyVersion, SourceRef } from '../api/client'
import { friendlyDocName, I18N, UiLang } from '../i18n'

interface Props {
  lang: UiLang
  activeClient: ClientId
  activeReplyVersion: ReplyVersion
  onSelectSource: (ref: SourceRef, entities?: any[]) => void
  onSwitchReplyVersion: (ver: ReplyVersion) => void
  onGoMetrics: () => void
  onOpenDiff: () => void
}

export const DocumentsTab: React.FC<Props> = ({
  lang,
  activeClient,
  activeReplyVersion,
  onSelectSource,
  onSwitchReplyVersion,
  onOpenDiff,
}) => {
  const t = I18N[lang].docs
  const td = I18N[lang].diff
  const [docs, setDocs] = useState<any>(null)
  const [uploads, setUploads] = useState<{ files: any[]; unreadable_count: number }>({ files: [], unreadable_count: 0 })
  const [uploading, setUploading] = useState(false)
  const [uploadResult, setUploadResult] = useState<any>(null)
  const [uploadErr, setUploadErr] = useState<any>(null)
  const [uploadLang, setUploadLang] = useState<'en' | 'hi'>('en')
  const [selectedDocKey, setSelectedDocKey] = useState<string>('')

  const refreshUploads = () => {
    api.listUploads().then(setUploads).catch(console.error)
  }

  useEffect(() => {
    api.listDocuments().then(setDocs).catch(console.error)
    refreshUploads()
  }, [activeClient, activeReplyVersion])

  const openUploaded = async (u: any) => {
    const key = `upload-${u.upload_id}`
    setSelectedDocKey(key)
    try {
      const res = await fetch(
        `/api/documents/uploads/${encodeURIComponent(u.upload_id)}/extract?page=1&include_image=false`
      )
      const data = await res.json()
      if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail))
      onSelectSource(
        {
          kind: 'upload',
          document_id: u.upload_id,
          page: 1,
          title: u.original_filename,
        },
        data.entities || []
      )
    } catch (e: any) {
      setUploadErr({ failed_step: 'open_upload', message: e.message })
    }
  }

  const handleDeleteUpload = async (u: any, e: React.MouseEvent) => {
    e.stopPropagation()
    try {
      await api.deleteUpload(u.upload_id)
      if (selectedDocKey === `upload-${u.upload_id}`) setSelectedDocKey('')
      refreshUploads()
    } catch (err: any) {
      setUploadErr({ failed_step: 'delete_upload', message: err.message })
    }
  }

  const formatSize = (bytes: number) => {
    if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
    return `${Math.max(1, Math.round(bytes / 1024))} KB`
  }

  const openDocument = async (docId: string, versionId = 'v1') => {
    setSelectedDocKey(`${docId}-${versionId}`)
    try {
      const res = await fetch(
        `/api/documents/extract?document_id=${encodeURIComponent(docId)}&version_id=${encodeURIComponent(
          versionId
        )}&include_image=false`
      )
      const data = await res.json()
      if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail))
      onSelectSource(
        {
          kind: 'pdf',
          document_id: data.document_id,
          version_id: data.version_id,
          page: data.page,
        },
        data.entities || []
      )
    } catch (e: any) {
      setUploadErr({ failed_step: 'open_file', message: e.message })
    }
  }

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setUploading(true)
    setUploadResult(null)
    setUploadErr(null)
    const fd = new FormData()
    fd.append('file', file)
    fd.append('language', uploadLang)
    try {
      const res = await api.uploadDocument(fd)
      setUploadResult(res)
      refreshUploads()
    } catch (err: any) {
      try {
        setUploadErr(JSON.parse(err.message))
      } catch {
        setUploadErr({ failed_step: 'upload', message: err.message })
      }
    } finally {
      setUploading(false)
      e.target.value = ''
    }
  }

  const dupRow = docs?.duplicate_checks?.find((d: any) => d.is_duplicate)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-[36px] font-normal leading-[1.18] tracking-[-0.015em] text-ink sm:text-[40px]">
          {t.title}
        </h1>
        <p className="mt-2.5 max-w-[620px] text-[15px] leading-relaxed text-ink-muted">{t.subtitle}</p>
      </div>

      <section className="editorial-card flex flex-wrap items-center justify-between gap-4 p-5">
        <div>
          <div className="text-[14px] font-semibold text-ink">{t.uploadTitle}</div>
          <p className="mt-0.5 text-[12.5px] text-ink-subtle">{t.uploadSub}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={uploadLang}
            onChange={(e) => setUploadLang(e.target.value as 'en' | 'hi')}
            className="rounded-lg border border-vaidh-border bg-[#FAF9F6] px-2.5 py-2 text-[12.5px] text-ink"
          >
            <option value="en">{t.langEn}</option>
            <option value="hi">{t.langHi}</option>
          </select>
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-vaidh-navy px-4 py-2 text-[13px] font-medium text-white shadow-card transition hover:bg-vaidh-navyHover">
            <Upload className="h-3.5 w-3.5" />
            {uploading ? t.uploadingBtn : t.uploadBtn}
            <input type="file" accept=".pdf" onChange={handleUpload} className="hidden" />
          </label>
        </div>
      </section>

      {uploadErr && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-[12.5px] text-red-800">
          <div className="flex items-center gap-1.5 font-semibold">
            <AlertTriangle className="h-4 w-4" />
            {t.cannotRead}
          </div>
          <p className="mt-1">{uploadErr.message}</p>
          {uploadErr.recovery && <p className="mt-1 text-red-700">{uploadErr.recovery}</p>}
        </div>
      )}

      {uploadResult && (
        <div
          className={`rounded-xl border p-4 text-[12.5px] ${
            uploadResult.is_duplicate
              ? 'border-amber-300 bg-amber-50 text-amber-900'
              : 'border-emerald-200 bg-emerald-50 text-emerald-900'
          }`}
        >
          <div className="flex items-center gap-2 font-semibold">
            {uploadResult.is_duplicate ? <Copy className="h-4 w-4" /> : <CheckCircle2 className="h-4 w-4" />}
            {uploadResult.is_duplicate ? t.dupDetected : t.uploadSuccess}
          </div>
          <p className="mt-1 font-mono text-[11.5px] opacity-80">
            {uploadResult.filename} • SHA-256: {uploadResult.sha256?.slice(0, 12)}…
          </p>
          {uploadResult.is_duplicate && uploadResult.duplicate_of && (
            <p className="mt-1 text-[11.5px] opacity-90">
              {uploadResult.duplicate_of.original_filename || uploadResult.duplicate_of.path}
            </p>
          )}
        </div>
      )}

      <section className="editorial-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[14.5px] font-semibold text-ink">
              {activeClient === 'matter-a' ? t.clientAFiles : t.clientBFiles}
            </h2>
            <p className="text-[12px] text-ink-subtle">{t.privateOnly}</p>
          </div>
          {activeClient === 'matter-a' && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                onClick={onOpenDiff}
                className="inline-flex items-center gap-1.5 rounded-lg border border-vaidh-border bg-white px-3 py-1.5 text-[12px] font-medium text-vaidh-navy transition hover:border-vaidh-navy/40 hover:bg-indigo-50/40"
              >
                <GitCompare className="h-3.5 w-3.5" />
                {td.btnLabel}
              </button>
              <div className="flex items-center gap-1.5 rounded-lg border border-vaidh-border bg-[#FAF9F6] p-1 text-[12px]">
                <span className="px-1.5 text-ink-subtle">{t.useReply}</span>
                {(['v1', 'v2'] as ReplyVersion[]).map((ver) => (
                  <button
                    key={ver}
                    onClick={() => onSwitchReplyVersion(ver)}
                    className={`rounded-md px-2.5 py-1 font-medium transition ${
                      activeReplyVersion === ver ? 'bg-vaidh-navy text-white shadow-sm' : 'text-ink-muted hover:text-ink'
                    }`}
                  >
                    {ver === 'v1' ? t.origBtn : t.corrBtn}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="mt-3.5 space-y-2">
          {docs?.client_documents?.map((d: any) => {
            const key = `${d.document_id}-${d.version_id}`
            const selected = selectedDocKey === key
            return (
              <button
                key={key}
                onClick={() => openDocument(d.document_id, d.version_id)}
                className={`flex w-full items-center justify-between gap-3 rounded-xl border px-4 py-3 text-left transition ${
                  selected
                    ? 'border-vaidh-navy bg-indigo-50/40'
                    : 'border-vaidh-border bg-[#FAF9F6] hover:border-vaidh-navy/40 hover:bg-white'
                }`}
              >
                <div className="flex items-center gap-3">
                  <FileText className="h-4 w-4 shrink-0 text-vaidh-navy" />
                  <div>
                    <div className="text-[13.5px] font-medium text-ink">
                      {friendlyDocName(d.document_id, d.version_id, lang)}
                    </div>
                    <div className="text-[11.5px] text-ink-subtle">
                      {d.path.split('/').pop()} • {t.onePage}
                    </div>
                  </div>
                </div>
                <span
                  className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                    d.document_id === 'matter-a-response'
                      ? d.is_active_version
                        ? 'pill-amount'
                        : 'bg-slate-200/70 text-ink-subtle'
                      : 'pill-date'
                  }`}
                >
                  {d.document_id === 'matter-a-response'
                    ? d.is_active_version
                      ? t.inUseNow
                      : t.archivedCopy
                    : t.openBtn}
                </span>
              </button>
            )
          })}
        </div>
      </section>

      {/* Uploaded Files (persisted in artifacts/uploads/ & scoped per client) */}
      <section className="editorial-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-[14.5px] font-semibold text-ink">
              {t.uploadsTitle}{' '}
              <span className="font-normal text-ink-subtle">({uploads.files.length})</span>
            </h2>
            <p className="text-[12px] text-ink-subtle">{t.uploadsSub}</p>
          </div>
        </div>

        <div className="mt-3.5 space-y-2">
          {uploads.files.length === 0 ? (
            <p className="rounded-xl border border-dashed border-vaidh-border bg-[#FAF9F6] px-4 py-3 text-[12.5px] text-ink-subtle">
              {t.uploadsEmpty}
            </p>
          ) : (
            uploads.files.map((u) => {
              const key = `upload-${u.upload_id}`
              const selected = selectedDocKey === key
              return (
                <div
                  key={u.upload_id}
                  onClick={() => openUploaded(u)}
                  className={`flex cursor-pointer flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-3 text-left transition ${
                    selected
                      ? 'border-vaidh-navy bg-indigo-50/40'
                      : 'border-vaidh-border bg-[#FAF9F6] hover:border-vaidh-navy/40 hover:bg-white'
                  }`}
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <FileText className="h-4 w-4 shrink-0 text-vaidh-navy" />
                    <div className="min-w-0">
                      <div className="truncate text-[13.5px] font-medium text-ink">
                        {u.original_filename}
                      </div>
                      <div className="text-[11px] text-ink-subtle">
                        {t.uploadsPages.replace('{n}', String(u.total_pages))} • {formatSize(u.size_bytes)} • SHA:{' '}
                        <span className="font-mono">{String(u.sha256 || '').slice(0, 10)}</span>
                      </div>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    {u.fallback_triggered && (
                      <span className="pill-date rounded-full px-2 py-0.5 text-[10.5px] font-medium">
                        {t.uploadsOcr}
                      </span>
                    )}
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                        u.is_duplicate
                          ? 'bg-amber-100 text-amber-900'
                          : 'bg-emerald-50 text-emerald-800'
                      }`}
                    >
                      {u.is_duplicate ? t.uploadsDup : t.uploadsUnique}
                    </span>
                    <button
                      onClick={(e) => handleDeleteUpload(u, e)}
                      title={t.uploadsDelete}
                      className="rounded-lg border border-transparent p-1.5 text-ink-subtle transition hover:border-red-200 hover:bg-red-50 hover:text-red-700"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              )
            })
          )}
        </div>

        {uploads.unreadable_count > 0 && (
          <p className="mt-2.5 text-[11px] text-ink-subtle">
            {t.uploadsSkippedNote.replace('{n}', String(uploads.unreadable_count))}
          </p>
        )}
      </section>

      <section className="editorial-card p-5">
        <h2 className="text-[14.5px] font-semibold text-ink">{t.sharedTitle}</h2>
        <p className="text-[12px] text-ink-subtle">{t.sharedSub}</p>
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {docs?.public_documents?.map((d: any) => {
            const key = `${d.document_id}-v1`
            return (
              <button
                key={d.document_id}
                onClick={() => openDocument(d.document_id, 'v1')}
                className={`flex items-center justify-between gap-2 rounded-xl border px-3.5 py-2.5 text-left transition ${
                  selectedDocKey === key
                    ? 'border-vaidh-navy bg-indigo-50/40'
                    : 'border-vaidh-border bg-[#FAF9F6] hover:border-vaidh-navy/40 hover:bg-white'
                }`}
              >
                <div>
                  <div className="text-[13px] font-medium text-ink">{friendlyDocName(d.document_id, undefined, lang)}</div>
                  <div className="text-[11px] text-ink-subtle">
                    {t.pageWord} {d.page} • {d.synthetic ? t.scannedImg : t.digitalPdf}
                  </div>
                </div>
                <span className="text-[11px] font-medium text-vaidh-navy">{t.readBtn}</span>
              </button>
            )
          })}
        </div>

        {dupRow && (
          <div className="mt-3.5 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50/70 px-3 py-2 text-[12px] text-amber-900">
            <Copy className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>
              <strong>{t.dupFlagged}</strong>{' '}
              <span className="font-medium">{dupRow.path.split('/').pop()}</span> {t.dupIsCopyOf}{' '}
              <span className="font-medium">{dupRow.duplicate_of?.split('/').pop()}</span> {t.dupTail}
            </span>
          </div>
        )}
      </section>
    </div>
  )
}
