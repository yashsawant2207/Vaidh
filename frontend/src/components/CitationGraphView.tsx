import React, { useState } from 'react'
import { GitBranch, Lock } from 'lucide-react'
import { SourceRef } from '../api/client'
import { I18N, UiLang } from '../i18n'

interface Props {
  graphInfo: any
  lang: UiLang
  onSelectSource: (ref: SourceRef) => void
}

function shortNodeLabel(id: string): string {
  if (id.startsWith('law::contract_act::')) return `Sec. ${id.split('::').pop()?.replace('s', '')}`
  if (id.startsWith('law::')) return id.replace('law::', '').replace(/::/g, ' ')
  if (id.startsWith('doc::statute')) return 'Contract Act'
  if (id.startsWith('doc::')) {
    const raw = id.replace('doc::', '')
    return raw.length > 14 ? `${raw.slice(0, 12)}…` : raw
  }
  return id
}

function nodeKind(id: string): 'doc' | 'law' | 'statute' {
  if (id.startsWith('law::')) return 'law'
  if (id.includes('statute')) return 'statute'
  return 'doc'
}

export const CitationGraphView: React.FC<Props> = ({ graphInfo, lang, onSelectSource }) => {
  const t = I18N[lang].graph
  const [selected, setSelected] = useState<{ label: string; detail: string; blocked: boolean } | null>(null)

  const examined = graphInfo?.examined_paths || []
  const blocked = graphInfo?.blocked_attempts || []
  if (examined.length === 0 && blocked.length === 0) return null

  type RowEdge = { from: string; to: string; rel: string; blocked: boolean; reason?: string }
  const rows: RowEdge[] = []

  const pushPath = (p: any, isBlocked: boolean) => {
    const hops = p.hops || []
    for (const h of hops) {
      const exists = rows.some((r) => r.from === h.from && r.to === h.to && r.blocked === isBlocked)
      if (!exists) {
        rows.push({
          from: h.from,
          to: h.to,
          rel: h.relation || 'links_to',
          blocked: isBlocked,
          reason: isBlocked ? p.blocked_reason || t.blockedDefault : t.followedHint,
        })
      }
    }
  }
  examined.slice(0, 3).forEach((ep: any) => pushPath(ep, false))
  blocked.slice(0, 3).forEach((ba: any) => pushPath(ba, true))

  const handleNodeClick = (nodeId: string) => {
    if (nodeId.startsWith('doc::')) {
      const docId = nodeId.replace('doc::', '')
      onSelectSource({ kind: 'corpus', document_id: docId })
    }
  }

  return (
    <section className="rounded-xl border border-emerald-200 bg-emerald-50/35 p-4 text-[12.5px] text-emerald-950">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-semibold">
          <GitBranch className="h-3.5 w-3.5 text-emerald-800" />
          <span>{t.title}</span>
        </div>
        <div className="flex items-center gap-3 text-[11px] text-ink-subtle">
          <span className="inline-flex items-center gap-1">
            <span className="inline-block h-0.5 w-4 bg-vaidh-navy" /> {t.legendFollowed}
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="inline-block h-0.5 w-4 border-t-2 border-dashed border-red-600" /> {t.legendBlocked}
          </span>
        </div>
      </div>

      {/* Crisp minimal SVG node-edge strips */}
      <div className="mt-3 space-y-2 overflow-x-auto">
        {rows.map((r, i) => {
          const fromKind = nodeKind(r.from)
          const toKind = nodeKind(r.to)
          const fillFor = (k: 'doc' | 'law' | 'statute') =>
            k === 'law' ? '#EEF2FF' : k === 'statute' ? '#ECFDF5' : '#FFFFFF'
          const strokeFor = (k: 'doc' | 'law' | 'statute', isBlk: boolean) =>
            isBlk ? '#DC2626' : k === 'law' ? '#1E3A8A' : k === 'statute' ? '#047857' : '#CBD5E1'

          return (
            <div key={i} className="rounded-lg border border-white/80 bg-white/80 p-2">
              <svg viewBox="0 0 540 52" className="h-[52px] w-full min-w-[420px]">
                <defs>
                  <marker
                    id={`arr-${i}`}
                    viewBox="0 0 10 10"
                    refX="9"
                    refY="5"
                    markerWidth="6"
                    markerHeight="6"
                    orient="auto-start-reverse"
                  >
                    <path d="M 0 0 L 10 5 L 0 10 z" fill={r.blocked ? '#DC2626' : '#1E3A8A'} />
                  </marker>
                </defs>

                {/* From node */}
                <g
                  className={r.from.startsWith('doc::') ? 'cursor-pointer' : ''}
                  onClick={() => {
                    handleNodeClick(r.from)
                    setSelected({ label: `${shortNodeLabel(r.from)} → ${shortNodeLabel(r.to)}`, detail: r.reason || '', blocked: r.blocked })
                  }}
                >
                  <rect
                    x="8"
                    y="10"
                    width="156"
                    height="32"
                    rx="8"
                    fill={fillFor(fromKind)}
                    stroke={strokeFor(fromKind, false)}
                    strokeWidth="1.25"
                  />
                  <text x="86" y="30" textAnchor="middle" fill="#14181F" fontSize="11.5" fontWeight="600">
                    {shortNodeLabel(r.from)}
                  </text>
                </g>

                {/* Edge */}
                <line
                  x1="166"
                  y1="26"
                  x2="366"
                  y2="26"
                  stroke={r.blocked ? '#DC2626' : '#1E3A8A'}
                  strokeWidth="1.5"
                  strokeDasharray={r.blocked ? '5 4' : undefined}
                  markerEnd={`url(#arr-${i})`}
                  className="cursor-pointer"
                  onClick={() =>
                    setSelected({
                      label: `${shortNodeLabel(r.from)} → ${shortNodeLabel(r.to)}`,
                      detail: r.reason || '',
                      blocked: r.blocked,
                    })
                  }
                />
                <text
                  x="266"
                  y="19"
                  textAnchor="middle"
                  fill={r.blocked ? '#991B1B' : '#334155'}
                  fontSize="10"
                  fontWeight="500"
                  className="cursor-pointer"
                  onClick={() =>
                    setSelected({
                      label: `${shortNodeLabel(r.from)} → ${shortNodeLabel(r.to)}`,
                      detail: r.reason || '',
                      blocked: r.blocked,
                    })
                  }
                >
                  {r.blocked ? `✕ ${t.blockedChip}` : r.rel.replace(/_/g, ' ')}
                </text>

                {/* To node */}
                <g
                  className={r.to.startsWith('doc::') ? 'cursor-pointer' : ''}
                  onClick={() => {
                    if (!r.blocked) handleNodeClick(r.to)
                    setSelected({
                      label: `${shortNodeLabel(r.from)} → ${shortNodeLabel(r.to)}`,
                      detail: r.reason || '',
                      blocked: r.blocked,
                    })
                  }}
                >
                  <rect
                    x="372"
                    y="10"
                    width="158"
                    height="32"
                    rx="8"
                    fill={r.blocked ? '#FEF2F2' : fillFor(toKind)}
                    stroke={strokeFor(toKind, r.blocked)}
                    strokeWidth="1.25"
                    strokeDasharray={r.blocked ? '4 3' : undefined}
                  />
                  <text x="451" y="30" textAnchor="middle" fill={r.blocked ? '#991B1B' : '#14181F'} fontSize="11.5" fontWeight="600">
                    {shortNodeLabel(r.to)}
                  </text>
                </g>
              </svg>
              {r.blocked && (
                <div className="mt-1 flex items-start gap-1.5 px-1 text-[11px] text-amber-900">
                  <Lock className="mt-0.5 h-3 w-3 shrink-0" />
                  <span>{r.reason}</span>
                </div>
              )}
            </div>
          )
        })}
      </div>

      {selected && !selected.blocked && (
        <p className="mt-2 text-[11px] text-emerald-900">
          <strong>{selected.label}:</strong> {selected.detail}
        </p>
      )}
    </section>
  )
}
