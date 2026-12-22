import React, { useEffect, useState } from 'react'
import { AlertTriangle, GitBranch, Search, Sparkles } from 'lucide-react'
import { api, ClientId, ReplyVersion, SourceRef } from '../api/client'
import { friendlyDocName, I18N, UiLang } from '../i18n'
import { CitationGraphView } from './CitationGraphView'

interface Props {
  lang: UiLang
  activeClient: ClientId
  activeReplyVersion: ReplyVersion
  simulateFailure: boolean
  onSelectSource: (ref: SourceRef) => void
  onSearchCompleted?: (res: any) => void
  searchInputRef?: React.RefObject<HTMLTextAreaElement>
}

const SAMPLE_QUERIES = [
  {
    q: 'What limit does Section 74 place on compensation for a contractual penalty?',
    court: 'Supreme Court of India',
    dateTo: '2005-12-31',
    docType: '',
  },
  {
    q: 'Does giving a no-dues certificate or accepting a final bill always prevent a contractor from raising a genuine further claim?',
    court: 'Supreme Court of India',
    dateTo: '',
    docType: '',
  },
  {
    q: 'In the supplied Indian Contract Act extract, what compensation does Section 74 describe when a contract names a penalty or a sum payable on breach?',
    court: '',
    dateTo: '',
    docType: 'statutory_extract',
  },
]

export const SearchTab: React.FC<Props> = ({ lang, activeClient, onSelectSource, onSearchCompleted, searchInputRef }) => {
  const t = I18N[lang].search
  const tw = I18N[lang].warnings
  const [question, setQuestion] = useState('')
  const [method, setMethod] = useState<'sparse' | 'dense' | 'hybrid' | 'hybrid_rerank'>('hybrid_rerank')
  const [graphEnabled, setGraphEnabled] = useState(true)
  const [court, setCourt] = useState('Supreme Court of India')
  const [dateTo, setDateTo] = useState('')
  const [docType, setDocType] = useState('')
  const [loading, setLoading] = useState(false)
  const [resp, setResp] = useState<any>(null)
  const [err, setErr] = useState<string | null>(null)
  const [showFilters, setShowFilters] = useState(false)

  // Clear previous client's query & results when switching workspaces
  useEffect(() => {
    setResp(null)
    setErr(null)
    setQuestion('')
  }, [activeClient])

  const runSearch = async (override?: { q?: string; court?: string; dateTo?: string; docType?: string }) => {
    const q = (override?.q ?? question).trim()
    if (!q) {
      setErr(t.emptyWarn)
      return
    }
    setLoading(true)
    setErr(null)
    try {
      const data = await api.searchQuery({
        question: q,
        method,
        graph_enabled: graphEnabled,
        court: (override?.court ?? court).trim() || null,
        decision_date_to: (override?.dateTo ?? dateTo).trim() || null,
        document_type: (override?.docType ?? docType) || null,
        top_k: 6,
      })
      setResp(data)
      onSearchCompleted?.(data)
    } catch (e: any) {
      setErr(e.message)
    } finally {
      setLoading(false)
    }
  }

  const runPetition = async () => {
    setLoading(true)
    setErr(null)
    try {
      const data = await api.searchPetition({ method, graph_enabled: graphEnabled })
      setQuestion(data.petition_info?.derived_question || '')
      setCourt('Supreme Court of India')
      setDateTo('')
      setDocType('')
      setResp(data)
      onSearchCompleted?.(data)
    } catch (e: any) {
      setErr(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-[36px] font-normal leading-[1.18] tracking-[-0.015em] text-ink">
          {t.title}
        </h1>
        <p className="mt-2.5 max-w-[630px] text-[15px] leading-relaxed text-ink-muted">{t.subtitle}</p>
      </div>

      <section className="editorial-card p-5">
        <textarea
          ref={searchInputRef}
          rows={2}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              runSearch()
            }
          }}
          placeholder={t.placeholder}
          className="w-full rounded-lg border border-vaidh-border bg-[#FAF9F6] p-3 text-[14px] leading-relaxed text-ink placeholder:text-ink-subtle/80 focus:border-vaidh-navy focus:bg-white focus:outline-none"
        />

        <div className="mt-3.5 flex flex-wrap items-center gap-3">
          <button
            onClick={() => runSearch()}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg bg-vaidh-navy px-5 py-2.5 text-[13.5px] font-medium text-white shadow-card transition hover:bg-vaidh-navyHover disabled:opacity-60"
          >
            <Search className="h-4 w-4" />
            {loading ? t.searchingBtn : t.searchBtn}
          </button>

          {activeClient === 'matter-a' && (
            <button
              onClick={runPetition}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-lg border border-vaidh-navy/30 bg-indigo-50/70 px-4 py-2.5 text-[13px] font-medium text-vaidh-navy transition hover:bg-indigo-100/70 disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {t.petitionBtn}
            </button>
          )}

          <button
            onClick={() => setShowFilters((s) => !s)}
            className="ml-auto text-[12.5px] text-ink-subtle underline underline-offset-4 hover:text-ink"
          >
            {showFilters ? t.hideOptions : t.showOptions}
          </button>
        </div>

        <div className="mt-3.5 flex flex-wrap items-center gap-2 text-[11.5px]">
          <span className="text-ink-subtle">{t.tryLabel}</span>
          {SAMPLE_QUERIES.map((sq, idx) => (
            <button
              key={idx}
              onClick={() => {
                setQuestion(sq.q)
                setCourt(sq.court)
                setDateTo(sq.dateTo)
                setDocType(sq.docType)
                runSearch({ q: sq.q, court: sq.court, dateTo: sq.dateTo, docType: sq.docType })
              }}
              className="rounded-full border border-vaidh-border bg-[#FAF9F6] px-2.5 py-1 text-ink-muted transition hover:border-vaidh-navy/40 hover:text-vaidh-navy"
            >
              {t.chips[idx]}
            </button>
          ))}
        </div>

        {showFilters && (
          <div className="mt-4 grid gap-3 border-t border-slate-100 pt-4 text-[12px] sm:grid-cols-2 lg:grid-cols-4">
            <label className="block">
              <span className="mb-1 block text-ink-subtle">{t.styleLabel}</span>
              <select
                value={method}
                onChange={(e) => setMethod(e.target.value as any)}
                className="w-full rounded-lg border border-vaidh-border bg-white px-2.5 py-1.5 text-ink"
              >
                <option value="hybrid_rerank">{t.styleBest}</option>
                <option value="hybrid">{t.styleHybrid}</option>
                <option value="dense">{t.styleDense}</option>
                <option value="sparse">{t.styleSparse}</option>
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-ink-subtle">{t.typeLabel}</span>
              <select
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
                className="w-full rounded-lg border border-vaidh-border bg-white px-2.5 py-1.5 text-ink"
              >
                <option value="">{t.typeAll}</option>
                <option value="judgment">{t.typeJudgment}</option>
                <option value="statutory_extract">{t.typeStatute}</option>
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-ink-subtle">{t.courtLabel}</span>
              <input
                value={court}
                onChange={(e) => setCourt(e.target.value)}
                placeholder={t.courtPh}
                className="w-full rounded-lg border border-vaidh-border bg-white px-2.5 py-1.5"
              />
            </label>
            <label className="block">
              <span className="mb-1 block text-ink-subtle">{t.dateToLabel}</span>
              <input
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
                placeholder="YYYY-MM-DD"
                className="w-full rounded-lg border border-vaidh-border bg-white px-2.5 py-1.5"
              />
            </label>
            <label className="flex cursor-pointer items-center gap-2 sm:col-span-2 lg:col-span-4 text-ink-muted">
              <input
                type="checkbox"
                checked={graphEnabled}
                onChange={(e) => setGraphEnabled(e.target.checked)}
                className="accent-vaidh-navy"
              />
              <GitBranch className="h-3.5 w-3.5 text-emerald-700" />
              <span>{t.followLinks}</span>
            </label>
          </div>
        )}
      </section>

      {err && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-[12.5px] text-amber-900">{err}</div>
      )}

      {resp?.warnings?.length > 0 && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-[12.5px] text-amber-900">
          <div className="flex items-center gap-1.5 font-semibold">
            <AlertTriangle className="h-4 w-4" />
            {t.backupWarnTitle}
          </div>
          <p className="mt-1">{t.backupWarnBody}</p>
        </div>
      )}

      {resp && (
        <>
          {(!resp.answer?.sufficient_evidence || (resp.results?.length || 0) === 0) && (
            <div className="flex items-start gap-2.5 rounded-xl border border-amber-300 bg-amber-50/80 px-4 py-3 text-[12.5px] text-amber-950">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
              <div>
                <div className="font-semibold">{tw.searchAbstainTitle}</div>
                <p className="mt-0.5 text-[12px] text-amber-900">{tw.searchAbstainBody}</p>
              </div>
            </div>
          )}

          <section className="editorial-card p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-serif text-[21px] font-medium text-ink">
                {resp.answer?.sufficient_evidence ? t.shortAnswer : t.insufficient}
              </h2>
              <span className="text-[11.5px] text-ink-subtle">
                {t.searchedCount.replace('{n}', String(resp.filter_diagnostics?.eligible_passages?.toLocaleString() || 0))}
              </span>
            </div>

            <div className="mt-3 space-y-2.5 text-[14px] leading-relaxed text-ink">
              {resp.answer?.sufficient_evidence ? (
                resp.answer.sentences.map((s: any, i: number) => (
                  <p key={i}>
                    {s.text}{' '}
                    {s.is_opposing && (
                      <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10.5px] font-medium text-amber-800 ring-1 ring-amber-200">
                        {t.noteLimit}
                      </span>
                    )}{' '}
                    <button
                      onClick={() =>
                        onSelectSource({
                          kind: 'corpus',
                          document_id: s.document_id,
                          page: s.pdf_page || undefined,
                          offset_start: s.offset_start,
                          offset_end: s.offset_end,
                        })
                      }
                      className="text-[12px] font-medium text-vaidh-navy underline underline-offset-2 hover:text-vaidh-navyHover"
                    >
                      {t.readSource}
                    </button>
                  </p>
                ))
              ) : (
                <p className="italic text-ink-muted">{resp.answer?.answer_text}</p>
              )}
            </div>
          </section>

          {resp.graph_info && (
            <CitationGraphView
              graphInfo={resp.graph_info}
              lang={lang}
              onSelectSource={onSelectSource}
            />
          )}

          <div className="space-y-2.5">
            <h3 className="text-[12px] font-semibold uppercase tracking-wider text-ink-subtle">
              {t.matchingPassages.replace('{n}', String(resp.results?.length || 0))}
            </h3>
            {resp.results?.map((r: any) => (
              <button
                key={r.passage_id}
                onClick={() =>
                  onSelectSource({
                    kind: 'corpus',
                    document_id: r.document_id,
                    page: r.pdf_page || undefined,
                    offset_start: r.offset_start,
                    offset_end: r.offset_end,
                  })
                }
                className="editorial-card block w-full p-4 text-left transition hover:border-vaidh-navy/40"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-[13.5px] font-semibold text-ink">
                    <span className="rounded bg-vaidh-crest px-1.5 py-0.5 text-[10.5px] text-white">#{r.rank}</span>
                    <span>
                      {friendlyDocName(r.document_id, undefined, lang) !== r.document_id
                        ? friendlyDocName(r.document_id, undefined, lang)
                        : r.title}
                    </span>
                  </div>
                  <span className="text-[11.5px] font-medium text-vaidh-navy">{t.readFullPassage}</span>
                </div>
                <div className="mt-1 text-[11.5px] text-ink-subtle">
                  {r.document_type === 'statutory_extract' ? t.statuteLabel : t.judgmentLabel}
                  {r.court ? ` • ${r.court}` : ''}
                  {r.decision_date ? ` • ${r.decision_date}` : ''}
                </div>
                <p className="mt-2 line-clamp-3 text-[13px] leading-relaxed text-ink-muted">{r.text}</p>
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  )
}
