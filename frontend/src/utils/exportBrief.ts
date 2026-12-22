import { ClientId, ReplyVersion } from '../api/client'

function downloadTextFile(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: `${mime};charset=utf-8` })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function escapeHtml(s: string): string {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function escapeCsvCell(s: string): string {
  let val = String(s ?? '')
  // Prevent CSV formula injection in Excel / Google Sheets
  if (/^[=+\-@\t\r]/.test(val)) val = `'${val}`
  if (/[",\n\r]/.test(val)) return `"${val.replace(/"/g, '""')}"`
  return val
}

export interface CaseBriefPayload {
  activeClient: ClientId
  activeReplyVersion: ReplyVersion
  comparison?: any | null
  claims?: any | null
  minutes?: any | null
  lastSearch?: any | null
}

export function buildCaseBriefMarkdown(data: CaseBriefPayload): string {
  const ts = new Date().toISOString().replace('T', ' ').slice(0, 19) + ' UTC'
  const lines: string[] = [
    `# Vaidh Legal Case Brief`,
    ``,
    `- **Generated:** ${ts}`,
    `- **Workspace:** ${data.activeClient === 'matter-a' ? 'Matter A — Contractor Payment (Aster / Horizon)' : 'Matter B — Supplier Dispute (Malabar / Coastal)'}`,
    `- **Active Reply Copy:** ${data.activeClient === 'matter-a' ? data.activeReplyVersion : 'N/A'}`,
    `- **Isolation Guarantee:** Generated strictly from active workspace data; no cross-client sources included.`,
    ``,
  ]

  if (data.activeClient === 'matter-a' && data.comparison?.rows?.length) {
    lines.push(`## 1. Payment Comparison (${data.activeReplyVersion})`, ``)
    lines.push(`| Field | Petition | Reply (${data.activeReplyVersion}) | Status |`)
    lines.push(`| --- | --- | --- | --- |`)
    for (const r of data.comparison.rows) {
      const petVal = typeof r.petition === 'object' ? (r.petition?.formatted || r.petition?.value || 'not stated') : (r.petition ?? 'not stated')
      const repVal = typeof r.reply === 'object' ? (r.reply?.formatted || r.reply?.value || 'not stated') : (r.response ?? 'not stated')
      lines.push(`| ${r.label || r.field} | ${petVal} | ${repVal} | ${r.comparison || r.status || ''} |`)
    }
    lines.push(``)
  }

  if (data.activeClient === 'matter-a' && data.claims?.results?.length) {
    lines.push(`## 2. Claim Verification Summary`, ``)
    const dc = data.claims.decision_counts || {}
    lines.push(
      `Accuracy: **${data.claims.correct ?? 0}/${data.claims.total_claims ?? data.claims.results.length}** • Supported: **${dc.supported ?? 0}** • Unsupported: **${dc.unsupported ?? 0}** • Needs Review: **${dc.needs_review ?? 0}**`,
      ``
    )
    for (const c of data.claims.results) {
      const ev = c.cited_evidence || c.evidence
      const cite = ev
        ? `${ev.document_id}${ev.version_id ? ` (${ev.version_id})` : ''}${ev.page ? `, p.${ev.page}` : ''}`
        : 'no citation'
      lines.push(`### ${c.claim_id} — ${String(c.predicted_decision || '').toUpperCase()}`)
      lines.push(`> ${c.claim || c.claim_text || ''}`)
      lines.push(`- **Reason:** ${c.reason || ''}`)
      lines.push(`- **Source:** ${cite}`)
      lines.push(``)
    }
  }

  if (data.activeClient === 'matter-a' && data.minutes?.minutes) {
    lines.push(`## 3. Client A Meeting Action Items & Decisions`, ``)
    const actions = data.minutes.minutes.pending_actions || []
    if (actions.length) {
      lines.push(`### Pending Actions (${actions.length})`, ``)
      lines.push(`| Action | Speaker | Owner | Deadline | Confidence |`)
      lines.push(`| --- | --- | --- | --- | --- |`)
      for (const a of actions) {
        const conf = typeof a.confidence === 'number' ? `${Math.round(a.confidence * 100)}%` : '—'
        lines.push(`| ${a.text.replace(/\|/g, '/')} | ${a.speaker || ''} | ${a.owner || 'not stated'} | ${a.deadline || 'not stated'} | ${conf} |`)
      }
      lines.push(``)
    }
    const decisions = data.minutes.minutes.decisions || []
    if (decisions.length) {
      lines.push(`### Decisions (${decisions.length})`, ``)
      for (const d of decisions) {
        lines.push(`- **${d.speaker || d.turn_id}:** ${d.text}`)
      }
      lines.push(``)
    }
  }

  if (data.lastSearch?.results?.length) {
    lines.push(`## ${data.activeClient === 'matter-a' ? '4' : '1'}. Legal Authorities Retrieved`, ``)
    lines.push(`- **Query:** ${data.lastSearch.question}`)
    lines.push(`- **Method:** ${data.lastSearch.method}${data.lastSearch.active_reranker ? ` (${data.lastSearch.active_reranker})` : ''}`)
    lines.push(``)
    for (const r of data.lastSearch.results.slice(0, 6)) {
      lines.push(
        `### #${r.rank} ${r.title || r.document_id}`,
        `*${r.document_type || ''}${r.court ? ` • ${r.court}` : ''}${r.decision_date ? ` • ${r.decision_date}` : ''}*`,
        ``,
        `> ${String(r.text || '').slice(0, 380)}${String(r.text || '').length > 380 ? '…' : ''}`,
        ``
      )
    }
  }

  if (data.activeClient !== 'matter-a' && !data.lastSearch?.results?.length) {
    lines.push(
      `## Workspace Summary`,
      ``,
      `Matter B is isolated from Client A's documents, claim checks, and meeting transcript. Run a legal search in **Find Law** before exporting to include relevant public authorities.`
    )
  }

  lines.push(``, `---`, `*Exported offline by Vaidh Local Legal Workbench. Verify all verbatim citations before court submission.*`)
  return lines.join('\n')
}

export function exportCaseBriefMarkdown(data: CaseBriefPayload) {
  const md = buildCaseBriefMarkdown(data)
  const slug = data.activeClient === 'matter-a' ? `vaidh_brief_matter_a_${data.activeReplyVersion}` : 'vaidh_brief_matter_b'
  downloadTextFile(`${slug}.md`, md, 'text/markdown')
}

export function printCaseBrief(data: CaseBriefPayload) {
  const ts = new Date().toLocaleString()
  const sections: string[] = []

  if (data.activeClient === 'matter-a' && data.comparison?.rows?.length) {
    const rows = data.comparison.rows
      .map((r: any) => {
        const petVal = typeof r.petition === 'object' ? (r.petition?.formatted || r.petition?.value || 'not stated') : (r.petition ?? 'not stated')
        const repVal = typeof r.reply === 'object' ? (r.reply?.formatted || r.reply?.value || 'not stated') : (r.response ?? 'not stated')
        return `<tr><td>${escapeHtml(r.label || r.field)}</td><td>${escapeHtml(petVal)}</td><td>${escapeHtml(repVal)}</td><td>${escapeHtml(r.comparison || r.status || '')}</td></tr>`
      })
      .join('')
    sections.push(
      `<h2>Payment Comparison (Reply ${escapeHtml(data.activeReplyVersion)})</h2>
       <table><thead><tr><th>Field</th><th>Petition</th><th>Reply (${escapeHtml(data.activeReplyVersion)})</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table>`
    )
  }

  if (data.activeClient === 'matter-a' && data.claims?.results?.length) {
    const items = data.claims.results
      .map((c: any) => {
        const badgeCls =
          c.predicted_decision === 'supported' ? 'ok' : c.predicted_decision === 'unsupported' ? 'bad' : 'warn'
        const ev = c.cited_evidence || c.evidence
        const cite = ev
          ? `${ev.document_id}${ev.version_id ? ` (${ev.version_id})` : ''}${ev.page ? `, p.${ev.page}` : ''}`
          : 'none'
        return `<div class="card"><div class="row"><strong>${escapeHtml(c.claim_id)}</strong><span class="pill ${badgeCls}">${escapeHtml(c.predicted_decision)}</span></div>
          <p class="quote">“${escapeHtml(c.claim || c.claim_text || '')}”</p>
          <p class="meta">${escapeHtml(c.reason || '')}<br/><em>Source: ${escapeHtml(cite)}</em></p></div>`
      })
      .join('')
    sections.push(`<h2>Claim Verification Summary</h2>${items}`)
  }

  if (data.activeClient === 'matter-a' && data.minutes?.minutes?.pending_actions?.length) {
    const rows = data.minutes.minutes.pending_actions
      .map(
        (a: any) =>
          `<tr><td>☐</td><td>${escapeHtml(a.text)}</td><td>${escapeHtml(a.speaker || '')}</td><td>${escapeHtml(a.owner || 'not stated')}</td><td>${escapeHtml(a.deadline || 'not stated')}</td></tr>`
      )
      .join('')
    sections.push(
      `<h2>Meeting Action Checklist</h2>
       <table><thead><tr><th></th><th>Action</th><th>Speaker</th><th>Owner</th><th>Deadline</th></tr></thead><tbody>${rows}</tbody></table>`
    )
  }

  if (data.lastSearch?.results?.length) {
    const items = data.lastSearch.results
      .slice(0, 6)
      .map(
        (r: any) =>
          `<div class="card"><strong>#${r.rank} ${escapeHtml(r.title || r.document_id)}</strong>
           <p class="meta">${escapeHtml(r.court || '')} ${escapeHtml(r.decision_date || '')}</p>
           <p class="quote">${escapeHtml(String(r.text || '').slice(0, 380))}${String(r.text || '').length > 380 ? '…' : ''}</p></div>`
      )
      .join('')
    sections.push(
      `<h2>Legal Authorities Retrieved</h2><p class="meta">Query: ${escapeHtml(data.lastSearch.question)}</p>${items}`
    )
  }

  const html = `<!doctype html><html><head><meta charset="utf-8"><title>Vaidh Case Brief</title>
    <style>
      body{font-family:Georgia,serif;color:#111827;margin:36px auto;max-width:820px;line-height:1.45;}
      h1{font-size:28px;margin:0 0 4px;} .sub{color:#4b5563;font-family:system-ui,sans-serif;font-size:12px;margin-bottom:24px;}
      h2{font-size:18px;border-bottom:1px solid #d1d5db;padding-bottom:6px;margin-top:26px;}
      table{width:100%;border-collapse:collapse;font-family:system-ui,sans-serif;font-size:12px;margin-top:10px;}
      th,td{border:1px solid #e5e7eb;padding:7px 9px;text-align:left;vertical-align:top;}
      th{background:#f9fafb;font-weight:600;}
      .card{border:1px solid #e5e7eb;border-radius:8px;padding:10px 12px;margin:10px 0;page-break-inside:avoid;}
      .row{display:flex;justify-content:space-between;align-items:center;font-family:system-ui,sans-serif;font-size:12px;}
      .quote{margin:6px 0;font-size:13px;} .meta{margin:4px 0 0;color:#4b5563;font-family:system-ui,sans-serif;font-size:11px;}
      .pill{padding:2px 8px;border-radius:99px;font-size:10px;text-transform:uppercase;font-weight:600;}
      .ok{background:#ecfdf5;color:#065f46;} .bad{background:#fef2f2;color:#991b1b;} .warn{background:#fffbeb;color:#92400e;}
      @media print{body{margin:16px;}}
    </style></head><body>
    <h1>Vaidh Legal Case Brief</h1>
    <div class="sub">Workspace: ${escapeHtml(data.activeClient)} ${data.activeClient === 'matter-a' ? `• Reply copy: ${escapeHtml(data.activeReplyVersion)}` : ''} • Generated: ${escapeHtml(ts)}</div>
    ${sections.join('') || '<p>No matter-specific items available to print in this workspace yet.</p>'}
    <p class="sub" style="margin-top:28px;">Exported locally by Vaidh. Always verify exact verbatim wording in the original source PDF before filing.</p>
    </body></html>`

  const w = window.open('', '_blank', 'width=920,height=720')
  if (!w) return
  w.document.open()
  w.document.write(html)
  w.document.close()
  w.focus()
  setTimeout(() => w.print(), 300)
}

export interface MinutesExportRow {
  span_id: string
  section: string
  role: string
  speaker: string
  owner: string
  deadline: string
  checked: boolean
  confidence: number | null
  text: string
}

export function exportMinutesCsv(rows: MinutesExportRow[]) {
  const header = ['Done', 'Span ID', 'Section', 'Role', 'Speaker', 'Owner', 'Deadline', 'Confidence', 'Quote']
  const lines = [
    header.map(escapeCsvCell).join(','),
    ...rows.map((r) =>
      [
        r.checked ? 'YES' : 'NO',
        r.span_id,
        r.section,
        r.role,
        r.speaker,
        r.owner,
        r.deadline,
        r.confidence !== null ? `${Math.round(r.confidence * 100)}%` : '',
        r.text,
      ]
        .map(escapeCsvCell)
        .join(',')
    ),
  ]
  downloadTextFile('vaidh_client_a_meeting_checklist.csv', lines.join('\r\n'), 'text/csv')
}

export function exportMinutesMarkdown(rows: MinutesExportRow[]) {
  const lines = [
    '# Client A Meeting Minutes Checklist',
    '',
    `Exported ${rows.length} item(s) • Missing owners/deadlines preserved as \`not stated\`.`,
    '',
  ]
  for (const r of rows) {
    const box = r.checked ? '[x]' : '[ ]'
    const meta = [r.speaker, r.role, r.owner ? `owner: ${r.owner}` : '', r.deadline ? `due: ${r.deadline}` : '']
      .filter(Boolean)
      .join(' • ')
    lines.push(`- ${box} ${r.text}  \n  *${meta}*`)
  }
  downloadTextFile('vaidh_client_a_meeting_checklist.md', lines.join('\n'), 'text/markdown')
}

export function printMinutesChecklist(rows: MinutesExportRow[], title: string) {
  const trs = rows
    .map(
      (r) =>
        `<tr><td>${r.checked ? '☑' : '☐'}</td><td>${escapeHtml(r.text)}</td><td>${escapeHtml(r.role)}</td><td>${escapeHtml(r.speaker)}</td><td>${escapeHtml(r.owner)}</td><td>${escapeHtml(r.deadline)}</td></tr>`
    )
    .join('')
  const html = `<!doctype html><html><head><meta charset="utf-8"><title>${escapeHtml(title)}</title>
    <style>
      body{font-family:system-ui,sans-serif;color:#111827;margin:28px;font-size:12px;}
      h1{font-family:Georgia,serif;font-size:24px;margin-bottom:4px;}
      p{color:#4b5563;margin-top:0;}
      table{width:100%;border-collapse:collapse;margin-top:14px;}
      th,td{border:1px solid #d1d5db;padding:6px 8px;text-align:left;vertical-align:top;}
      th{background:#f3f4f6;}
    </style></head><body>
    <h1>${escapeHtml(title)}</h1>
    <p>${rows.length} item(s) • Source-linked Client A transcript • Missing fields kept as "not stated".</p>
    <table><thead><tr><th>Done</th><th>Statement</th><th>Role</th><th>Speaker</th><th>Owner</th><th>Deadline</th></tr></thead><tbody>${trs}</tbody></table>
    </body></html>`
  const w = window.open('', '_blank', 'width=900,height=680')
  if (!w) return
  w.document.open()
  w.document.write(html)
  w.document.close()
  w.focus()
  setTimeout(() => w.print(), 250)
}
