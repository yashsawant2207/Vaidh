import React, { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, XCircle } from 'lucide-react'
import { api, ClientId, ReplyVersion } from '../api/client'
import { friendlyMeetingRole, I18N, UiLang } from '../i18n'

interface Props {
  lang: UiLang
  activeClient: ClientId
  activeReplyVersion: ReplyVersion
  simulateFailure: boolean
  onToggleFailure: () => void
}

export const SystemTab: React.FC<Props> = ({ lang, simulateFailure, onToggleFailure }) => {
  const t = I18N[lang].system
  const [m, setM] = useState<any>(null)
  const [corruptDiag, setCorruptDiag] = useState<any>(null)

  useEffect(() => {
    api.getMetrics().then(setM).catch(console.error)
  }, [])

  const testCorruptPdf = async () => {
    setCorruptDiag(null)
    const fd = new FormData()
    fd.append('file', new Blob(['%CORRUPT-NOT-A-PDF%%%'], { type: 'application/pdf' }), 'broken_scan.pdf')
    fd.append('language', 'en')
    try {
      await api.uploadDocument(fd)
    } catch (err: any) {
      try {
        setCorruptDiag(JSON.parse(err.message))
      } catch {
        setCorruptDiag({ failed_step: 'upload', message: err.message })
      }
    }
  }

  if (!m) {
    return <p className="text-xs text-ink-subtle">{t.loading}</p>
  }

  return (
    <div className="space-y-6">
      <div>
        <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-ink-subtle">{t.eyebrow}</div>
        <h1 className="mt-2 font-serif text-[36px] font-normal leading-[1.18] tracking-[-0.015em] text-ink">
          {t.title}
        </h1>
        <p className="mt-2.5 max-w-[650px] text-[15px] leading-relaxed text-ink-muted">{t.subtitle}</p>
      </div>

      <section className="editorial-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[14px] font-semibold text-ink">{t.errTitle}</h2>
            <p className="text-[12px] text-ink-subtle">{t.errSub}</p>
          </div>
          <div className="flex flex-wrap gap-2 text-[12px]">
            <button
              onClick={onToggleFailure}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 font-medium transition ${
                simulateFailure
                  ? 'border-red-300 bg-red-50 text-red-800'
                  : 'border-vaidh-border bg-[#FAF9F6] text-ink hover:bg-slate-100'
              }`}
            >
              <AlertTriangle className="h-3.5 w-3.5" />
              {simulateFailure ? t.simOn : t.simOff}
            </button>
            <button
              onClick={testCorruptPdf}
              className="rounded-lg border border-vaidh-border bg-[#FAF9F6] px-3 py-1.5 font-medium text-ink transition hover:bg-slate-100"
            >
              {t.testCorrupt}
            </button>
          </div>
        </div>
        {corruptDiag && (
          <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-[12px] text-amber-950">
            <strong>
              {t.caughtPrefix} <span className="font-mono">{corruptDiag.failed_step}</span>:
            </strong>{' '}
            {corruptDiag.message}
          </div>
        )}
      </section>

      {m.task1_metrics && (
        <section className="editorial-card p-5">
          <h2 className="text-[14px] font-semibold text-ink">{t.t1Title}</h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {m.task1_metrics.ocr_cer?.map((r: any) => (
              <div key={r.document_id} className="rounded-lg border border-slate-100 bg-[#FAF9F6] p-3 text-[12px]">
                <div className="font-semibold text-ink">{r.document_id}</div>
                <div className="mt-1 text-ink-muted">
                  Raw CER: <strong>{r.cer_raw_pct}%</strong> • Norm: <strong>{r.cer_norm_pct}%</strong>
                  {r.cer_num_norm_pct !== undefined && (
                    <> • Digit: <strong>{r.cer_num_norm_pct}%</strong></>
                  )}
                </div>
              </div>
            ))}
          </div>
          <p className="mt-2.5 text-[12px] text-ink-subtle">
            NER (n={m.task1_metrics.ner_checked_sample?.gold_entity_count}): P=
            {m.task1_metrics.ner_checked_sample?.precision}, R={m.task1_metrics.ner_checked_sample?.recall}, F1=
            {m.task1_metrics.ner_checked_sample?.f1}.
          </p>
        </section>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {m.task5_perf_benchmark && (
          <section className="editorial-card p-5">
            <h2 className="text-[14px] font-semibold text-ink">{t.t5PerfTitle}</h2>
            <p className="mt-0.5 text-[11.5px] text-ink-subtle">
              {m.task5_perf_benchmark.hardware?.gpu} • Q01–Q10 × 2
            </p>
            <table className="mt-3 w-full text-left text-[12px]">
              <thead className="border-b border-vaidh-border text-[10.5px] uppercase text-ink-subtle">
                <tr>
                  <th className="py-1.5">Run</th>
                  <th className="py-1.5">Mean ms</th>
                  <th className="py-1.5">Med ms</th>
                  <th className="py-1.5">RAM MiB</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono text-[11.5px]">
                <tr>
                  <td className="py-2 font-sans">{t.before} (FP32, bs=1)</td>
                  <td className="py-2">{m.task5_perf_benchmark.before?.mean_latency_ms}</td>
                  <td className="py-2">{m.task5_perf_benchmark.before?.median_latency_ms}</td>
                  <td className="py-2">{m.task5_perf_benchmark.before?.peak_ram_mib}</td>
                </tr>
                <tr className="bg-emerald-50/50">
                  <td className="py-2 font-sans font-medium text-emerald-950">{t.after} (FP16, bs=20)</td>
                  <td className="py-2 font-semibold text-emerald-900">{m.task5_perf_benchmark.after?.mean_latency_ms}</td>
                  <td className="py-2 font-semibold text-emerald-900">{m.task5_perf_benchmark.after?.median_latency_ms}</td>
                  <td className="py-2">{m.task5_perf_benchmark.after?.peak_ram_mib}</td>
                </tr>
              </tbody>
            </table>
            <p className="mt-2.5 text-[11.5px] text-ink-muted">
              −<strong>{m.task5_perf_benchmark.mean_latency_reduction_pct}%</strong> • Parity:{' '}
              <strong>{String(m.task5_perf_benchmark.quality_parity)}</strong> ({m.task5_perf_benchmark.decision})
            </p>
          </section>
        )}

        {m.task5_scenario_checks && (
          <section className="editorial-card p-5">
            <h2 className="text-[14px] font-semibold text-ink">
              {t.t5ScenTitle} ({m.task5_scenario_checks.passed_count}/{m.task5_scenario_checks.total_checks})
            </h2>
            <div className="mt-3 space-y-1.5">
              {m.task5_scenario_checks.checks?.map((c: any) => (
                <div
                  key={c.id}
                  className="flex items-center justify-between rounded-lg border border-slate-100 bg-[#FAF9F6] px-3 py-1.5 text-[12px]"
                >
                  <span className="font-mono text-ink">{c.id}</span>
                  {c.passed ? (
                    <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" /> {t.pass}
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-[11px] font-medium text-red-700">
                      <XCircle className="h-3.5 w-3.5" /> {t.fail}
                    </span>
                  )}
                </div>
              ))}
            </div>
          </section>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {m.task2_retrieval && (
          <section className="editorial-card p-5">
            <h2 className="text-[14px] font-semibold text-ink">{t.t2Title}</h2>
            <table className="mt-2.5 w-full text-left text-[12px]">
              <thead className="border-b border-vaidh-border text-[10.5px] uppercase text-ink-subtle">
                <tr>
                  <th className="py-1.5">Method</th>
                  <th className="py-1.5">P-R@5</th>
                  <th className="py-1.5">P-MRR@5</th>
                  <th className="py-1.5">D-MRR@5</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono text-[11.5px]">
                {Object.entries(m.task2_retrieval.averages_10_cases || {}).map(([k, v]: any) => (
                  <tr key={k}>
                    <td className="py-1.5 font-sans font-medium">{k}</td>
                    <td className="py-1.5">{v['passage_recall@5']}</td>
                    <td className="py-1.5">{v['passage_mrr@5']}</td>
                    <td className="py-1.5">{v['doc_mrr@5']}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}

        {m.task3_reranker_eval && (
          <section className="editorial-card p-5">
            <h2 className="text-[14px] font-semibold text-ink">
              {t.t3Title} ({m.task3_dataset_summary?.total_rows})
            </h2>
            <table className="mt-2.5 w-full text-left text-[12px]">
              <thead className="border-b border-vaidh-border text-[10.5px] uppercase text-ink-subtle">
                <tr>
                  <th className="py-1.5">Pipeline</th>
                  <th className="py-1.5">P-R@5</th>
                  <th className="py-1.5">P-MRR@5</th>
                  <th className="py-1.5">D-MRR@5</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono text-[11.5px]">
                {Object.entries(m.task3_reranker_eval.averages_10_cases || {}).map(([k, v]: any) => (
                  <tr key={k}>
                    <td className="py-1.5 font-sans font-medium">{k.replace('hybrid_plus_', '+ ')}</td>
                    <td className="py-1.5">{v['passage_recall@5']}</td>
                    <td className="py-1.5">{v['passage_mrr@5']}</td>
                    <td className="py-1.5">{v['doc_mrr@5']}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}
      </div>

      {m.task4_meetings && (
        <section className="editorial-card p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-[14px] font-semibold text-ink">
              {t.t4Title} ({m.task4_meetings.splits?.public_eval_spans})
            </h2>
            <div className="flex gap-2 font-mono text-[11px]">
              <span className="pill-party rounded-full px-2.5 py-0.5">
                {t.before}: {m.task4_meetings.initial_public_eval?.macro_f1}
              </span>
              <span className="pill-amount rounded-full px-2.5 py-0.5 font-semibold">
                {t.after}: {m.task4_meetings.finetuned_public_eval?.macro_f1} (+{m.task4_meetings.macro_f1_delta})
              </span>
            </div>
          </div>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-[12px]">
              <thead className="border-b border-vaidh-border text-[10.5px] uppercase text-ink-subtle">
                <tr>
                  <th className="py-1.5">Role</th>
                  <th className="py-1.5">{t.before} F1</th>
                  <th className="py-1.5">Prec</th>
                  <th className="py-1.5">Rec</th>
                  <th className="py-1.5">{t.after} F1</th>
                  <th className="py-1.5">n</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono text-[11.5px]">
                {m.task4_meetings.finetuned_public_eval?.per_class?.map((row: any, i: number) => (
                  <tr key={row.label}>
                    <td className="py-1.5 font-sans font-medium text-ink">
                      {friendlyMeetingRole(row.label, lang)}{' '}
                      <span className="text-[10.5px] text-ink-subtle">({row.label})</span>
                    </td>
                    <td className="py-1.5 text-ink-subtle">{m.task4_meetings.initial_public_eval?.per_class?.[i]?.f1}</td>
                    <td className="py-1.5">{row.precision}</td>
                    <td className="py-1.5">{row.recall}</td>
                    <td className="py-1.5 font-semibold text-ink">{row.f1}</td>
                    <td className="py-1.5">{row.support}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  )
}
