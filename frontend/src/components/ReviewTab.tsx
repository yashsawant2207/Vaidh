import React, { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, Download, GitCompare, Lock, Printer, ShieldAlert, XCircle } from 'lucide-react'
import { api, ClientId, ReplyVersion, SourceRef } from '../api/client'
import { friendlyComparisonFlag, friendlyDocName, friendlyPaymentValue, I18N, UiLang } from '../i18n'

interface Props {
  lang: UiLang
  activeClient: ClientId
  activeReplyVersion: ReplyVersion
  onSelectSource: (ref: SourceRef) => void
  onSwitchReplyVersion: (ver: ReplyVersion) => void
  onOpenDiff: () => void
  onExportBriefMd: () => void
  onPrintBrief: () => void
}

export const ReviewTab: React.FC<Props> = ({
  lang,
  activeClient,
  activeReplyVersion,
  onSelectSource,
  onSwitchReplyVersion,
  onOpenDiff,
  onExportBriefMd,
  onPrintBrief,
}) => {
  const t = I18N[lang].review
  const td = I18N[lang].diff
  const tb = I18N[lang].brief
  const tw = I18N[lang].warnings
  const [comp, setComp] = useState<any>(null)
  const [claims, setClaims] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [cfChoice, setCfChoice] = useState<'C03' | 'C04'>('C03')

  useEffect(() => {
    if (activeClient !== 'matter-a') {
      setComp(null)
      setClaims(null)
      setError(null)
      return
    }
    setLoading(true)
    setError(null)
    Promise.all([
      api.comparePayments().catch((e) => ({ _err: e.message })),
      api.checkClaims().catch((e) => ({ _err: e.message })),
    ])
      .then(([c, cl]) => {
        setComp(c._err ? null : c)
        setClaims(cl._err ? null : cl)
        if (c._err) setError(c._err)
      })
      .finally(() => setLoading(false))
  }, [activeClient, activeReplyVersion])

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

  const openEv = (ev: any) => {
    if (!ev) return
    if (ev.source_file?.endsWith('.pdf') || ev.document_id?.startsWith('matter-')) {
      onSelectSource({
        kind: 'pdf',
        document_id: ev.document_id,
        version_id: ev.version_id || 'v1',
        page: ev.page || 1,
        offset_start: ev.offset_start,
        offset_end: ev.offset_end,
      })
    } else {
      onSelectSource({
        kind: 'corpus',
        document_id: ev.document_id,
        offset_start: ev.offset_start,
        offset_end: ev.offset_end,
      })
    }
  }

  const verdictBadge = (d: string) => {
    if (d === 'supported')
      return (
        <span className="pill-amount inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11.5px] font-medium">
          <CheckCircle2 className="h-3.5 w-3.5" /> {t.verdictSupported}
        </span>
      )
    if (d === 'unsupported')
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2.5 py-0.5 text-[11.5px] font-medium text-red-800">
          <XCircle className="h-3.5 w-3.5" /> {t.verdictUnsupported}
        </span>
      )
    return (
      <span className="pill-invoice inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11.5px] font-medium">
        <AlertTriangle className="h-3.5 w-3.5" /> {t.verdictReview}
      </span>
    )
  }

  const cfRow = claims?.results?.find((x: any) => x.claim_id === cfChoice)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-serif text-[36px] font-normal leading-[1.18] tracking-[-0.015em] text-ink">
            {t.title}
          </h1>
          <p className="mt-2.5 max-w-[600px] text-[15px] leading-relaxed text-ink-muted">{t.subtitle}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={onOpenDiff}
            className="inline-flex items-center gap-1.5 rounded-lg border border-vaidh-border bg-white px-3 py-2 text-[12.5px] font-medium text-vaidh-navy shadow-sm transition hover:border-vaidh-navy/40"
          >
            <GitCompare className="h-3.5 w-3.5" /> {td.btnLabel}
          </button>
          <button
            onClick={onExportBriefMd}
            className="inline-flex items-center gap-1.5 rounded-lg border border-vaidh-border bg-white px-3 py-2 text-[12.5px] font-medium text-ink shadow-sm transition hover:border-vaidh-navy/40"
          >
            <Download className="h-3.5 w-3.5" /> {tb.exportMd}
          </button>
          <button
            onClick={onPrintBrief}
            className="inline-flex items-center gap-1.5 rounded-lg bg-vaidh-navy px-3 py-2 text-[12.5px] font-medium text-white shadow-card transition hover:bg-vaidh-navyHover"
          >
            <Printer className="h-3.5 w-3.5" /> {tb.printPdf}
          </button>
        </div>
      </div>

      {claims?.decision_counts?.needs_review > 0 && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-300 bg-amber-50/80 px-4 py-3 text-[12.5px] text-amber-950">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <span>{tw.needsReviewBanner.replace('{n}', String(claims.decision_counts.needs_review))}</span>
        </div>
      )}

      {loading && <p className="text-xs text-ink-subtle">{t.loading}</p>}
      {error && <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-800">{error}</div>}

      {comp && (
        <section className="editorial-card p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-[15px] font-semibold text-ink">{t.sideTitle}</h2>
              <p className="text-[12px] text-ink-subtle">{t.sideSub}</p>
            </div>
            <div className="flex items-center gap-1 rounded-lg border border-vaidh-border bg-[#FAF9F6] p-1 text-[12px]">
              {(['v1', 'v2'] as ReplyVersion[]).map((ver) => (
                <button
                  key={ver}
                  onClick={() => onSwitchReplyVersion(ver)}
                  className={`rounded-md px-3 py-1 font-medium transition ${
                    activeReplyVersion === ver ? 'bg-vaidh-navy text-white shadow-sm' : 'text-ink-muted hover:text-ink'
                  }`}
                >
                  {ver === 'v1' ? t.origReply : t.corrReply}
                </button>
              ))}
            </div>
          </div>

          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-[13.5px]">
              <thead className="border-b border-vaidh-border text-[11.5px] text-ink-subtle">
                <tr>
                  <th className="py-2 pr-3 font-medium">{t.colQuestion}</th>
                  <th className="py-2 pr-3 font-medium">{t.colPetition}</th>
                  <th className="py-2 pr-3 font-medium">{activeReplyVersion === 'v2' ? t.colReplyV2 : t.colReplyV1}</th>
                  <th className="py-2 font-medium">{t.colMatch}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {comp.rows.map((r: any) => (
                  <tr key={r.field}>
                    <td className="py-3 pr-3 font-medium text-ink">{t.fieldLabels[r.field] || r.label}</td>
                    <td className="py-3 pr-3">
                      <button
                        onClick={() => openEv(r.petition.evidence)}
                        className="rounded-lg bg-[#FAF9F6] px-2.5 py-1 text-[12.5px] font-medium text-vaidh-navy ring-1 ring-vaidh-border transition hover:bg-indigo-50"
                      >
                        {friendlyPaymentValue(r.petition.value, r.petition.formatted, lang)}
                      </button>
                    </td>
                    <td className="py-3 pr-3">
                      <button
                        onClick={() => openEv(r.reply.evidence)}
                        className="rounded-lg bg-[#FAF9F6] px-2.5 py-1 text-[12.5px] font-medium text-vaidh-navy ring-1 ring-vaidh-border transition hover:bg-indigo-50"
                      >
                        {friendlyPaymentValue(r.reply.value, r.reply.formatted, lang)}
                      </button>
                    </td>
                    <td className="py-3 text-[12px]">
                      {r.disagreement ? (
                        <span className="pill-invoice rounded-full px-2.5 py-0.5 font-medium">
                          {friendlyComparisonFlag(r.comparison, lang)}
                        </span>
                      ) : (
                        <span className="pill-amount rounded-full px-2.5 py-0.5 font-medium">
                          {friendlyComparisonFlag(r.comparison, lang)}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {comp.old_v1_citation_note && (
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50/70 px-3.5 py-2.5 text-[12px] text-amber-900">
              <span>{t.switchedBanner}</span>
              <button
                onClick={() => onSelectSource(comp.old_v1_citation_note.v1_reference)}
                className="font-semibold text-amber-950 underline underline-offset-2 hover:text-vaidh-navy"
              >
                {t.openOldV1}
              </button>
            </div>
          )}
        </section>
      )}

      {cfRow && (
        <section className="editorial-card border-vaidh-navy/25 bg-indigo-50/20 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-[15px] font-semibold text-ink">{t.cfTitle}</h2>
              <p className="text-[12px] text-ink-subtle">{t.cfSub}</p>
            </div>
            <div className="flex gap-1.5 rounded-lg border border-vaidh-border bg-white p-1 text-[12px]">
              <button
                onClick={() => setCfChoice('C03')}
                className={`rounded-md px-3 py-1 font-medium ${
                  cfChoice === 'C03' ? 'bg-vaidh-navy text-white' : 'text-ink-muted hover:text-ink'
                }`}
              >
                {t.citeV1}
              </button>
              <button
                onClick={() => setCfChoice('C04')}
                className={`rounded-md px-3 py-1 font-medium ${
                  cfChoice === 'C04' ? 'bg-vaidh-navy text-white' : 'text-ink-muted hover:text-ink'
                }`}
              >
                {t.citeV2}
              </button>
            </div>
          </div>

          <div className="mt-4 rounded-xl border border-vaidh-border bg-white p-4">
            <div className="text-[11.5px] font-medium text-ink-subtle">{t.stmtChecked}</div>
            <div className="mt-1 flex flex-wrap items-center justify-between gap-2">
              <p className="text-[14px] font-medium text-ink">“{cfRow.claim}”</p>
              {verdictBadge(cfRow.predicted_decision)}
            </div>
            <p className="mt-2 text-[12.5px] text-ink-muted">{cfRow.reason}</p>
            <button
              onClick={() => openEv(cfRow.cited_evidence)}
              className="mt-2.5 text-[12px] font-medium text-vaidh-navy underline underline-offset-2 hover:text-vaidh-navyHover"
            >
              {t.readCitedCopy} ({friendlyDocName(cfRow.cited_evidence.document_id, cfRow.cited_evidence.version_id, lang)})
            </button>
          </div>
        </section>
      )}

      {claims && (
        <section className="editorial-card p-6">
          <div>
            <h2 className="text-[15px] font-semibold text-ink">
              {t.allClaimsTitle.replace('{n}', String(claims.total_claims))}
            </h2>
            <p className="text-[12px] text-ink-subtle">
              {t.allClaimsSub
                .replace('{correct}', String(claims.correct))
                .replace('{total}', String(claims.total_claims))
                .replace('{unsup}', String(claims.decision_counts?.unsupported ?? 0))}
            </p>
          </div>

          <div className="mt-4 space-y-2.5">
            {claims.results?.map((c: any) => (
              <div key={c.claim_id} className="rounded-xl border border-vaidh-border bg-[#FAF9F6] p-3.5 text-[12.5px]">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-white px-1.5 py-0.5 font-mono text-[10.5px] font-semibold text-ink-muted ring-1 ring-vaidh-border">
                      {c.claim_id}
                    </span>
                    <span className="font-medium text-ink">{c.claim}</span>
                  </div>
                  {verdictBadge(c.predicted_decision)}
                </div>
                <p className="mt-1.5 text-[12px] text-ink-muted">{c.reason}</p>
                <div className="mt-1.5 text-[11.5px]">
                  {c.evidence_redacted ? (
                    <span className="inline-flex items-center gap-1 font-medium text-red-700">
                      <ShieldAlert className="h-3.5 w-3.5" /> {t.withheld}
                    </span>
                  ) : (
                    <button
                      onClick={() => openEv(c.cited_evidence)}
                      className="font-medium text-vaidh-navy hover:underline"
                    >
                      {t.openCited} ({friendlyDocName(c.cited_evidence.document_id, c.cited_evidence.version_id, lang)})
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
