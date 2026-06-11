#!/usr/bin/env python3
"""Generate a self-contained HTML preview of PhiloBench results.

Usage: uv run scripts/generate_preview.py [--output PATH]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from loader import load_passages
from reporter import find_latest_json

ROOT = Path(__file__).parent.parent
BENCHMARK_DIR = ROOT / "benchmark"
RESULTS_DIR = ROOT / "results"

ALL_MODELS = [
    "gemma4:12b",
    "llama3.1:latest",
    "mistral:7b",
    "olmo-3:7b",
    "qwen3.5:latest",
    "gemma3:4b",
    "gemma4:e4b",
    "gemma4:31b",
]


def build_data() -> dict:
    passages = load_passages(BENCHMARK_DIR)

    pdata: dict = {}
    for p in passages:
        pdata[p.id] = {
            "id": p.id,
            "language": p.language,
            "difficulty": p.difficulty,
            "source": f"{p.source.author}, {p.source.work}, {p.source.section}",
            "date_range": p.source.date_range,
            "genre": p.source.genre,
            "text": p.text.strip(),
            "romanization": p.romanization,
            "english_gloss": p.english_gloss,
            "tasks": p.task_types,
            "key_terms": [kt.term for kt in p.reference_annotations.key_terms],
        }

    rdata: dict = {}
    models: list[str] = []
    for model in ALL_MODELS:
        path = find_latest_json(model, RESULTS_DIR)
        if not path:
            continue
        models.append(model)
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        by_p: dict = {}
        for r in raw["results"]:
            by_p.setdefault(r["passage_id"], {})[r["task_label"]] = {
                "text": r["response_text"],
                "dur": round(r.get("duration_seconds", 0), 1),
                "prompt": r.get("input_messages", []),
            }
        rdata[model] = {
            "total": round(raw.get("total_duration_seconds", 0), 1),
            "by_p": by_p,
        }

    return {"passages": pdata, "models": models, "results": rdata}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate PhiloBench HTML preview")
    parser.add_argument(
        "--output", type=Path, default=ROOT / "docs" / "index.html",
        help="Output path (default: docs/index.html)",
    )
    args = parser.parse_args()

    data = build_data()
    # Encode JSON safely for embedding inside a <script type="application/json"> block.
    # Escape </ to prevent the HTML parser from seeing </script> in string values.
    embedded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", r"<\/")
    html = HTML_TEMPLATE.replace("__PHILOBENCH_DATA__", embedded)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html, encoding="utf-8")
    print(f"Preview written to: {args.output}")


# ---------------------------------------------------------------------------
# HTML template — __PHILOBENCH_DATA__ is replaced with embedded JSON
# ---------------------------------------------------------------------------
HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PhiloBench Preview</title>
<style>
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

:root {
  --hdr: #1a1f36;
  --accent: #4f6ef7;
  --bg: #f2f3f7;
  --card-bg: #fff;
  --border: #e2e4ea;
  --text: #1a1a2e;
  --muted: #6b7280;
  --font-ui: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  --font-passage: 'Palatino Linotype', 'Book Antiqua', 'Georgia', serif;
  --font-mono: 'Menlo', 'Monaco', 'Consolas', monospace;
}

html, body { height: 100%; overflow: hidden; font-family: var(--font-ui); color: var(--text); }

body {
  display: grid;
  grid-template-rows: auto auto 1fr;
  background: var(--bg);
}

/* ── Header ─────────────────────────────────────────────────── */
#header {
  background: var(--hdr);
  color: #e8ecf4;
  padding: 10px 16px 8px;
}
#header h1 {
  font-size: 1.05rem; font-weight: 700; letter-spacing: .04em;
  margin-bottom: 8px;
}
#header h1 span { font-weight: 300; opacity: .6; font-size: .85rem; }

.filter-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-bottom: 6px; }
.filter-row:last-child { margin-bottom: 0; }
.filter-label {
  font-size: .68rem; font-weight: 700; letter-spacing: .1em;
  text-transform: uppercase; opacity: .55; flex-shrink: 0; margin-right: 2px;
}

.pill {
  padding: 3px 11px; border-radius: 20px; font-size: .76rem; font-weight: 500;
  cursor: pointer; border: 1.5px solid rgba(255,255,255,.18);
  background: rgba(255,255,255,.07); color: #e8ecf4;
  transition: all .15s; user-select: none;
}
.pill:hover { background: rgba(255,255,255,.15); }
.pill.active { background: var(--accent); border-color: var(--accent); color: #fff; }

.model-pill {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 3px 10px 3px 8px; border-radius: 20px;
  font-size: .73rem; font-weight: 600;
  cursor: pointer; user-select: none; color: #fff;
  transition: opacity .15s;
}
.model-pill .dot { width: 7px; height: 7px; border-radius: 50%; background: rgba(255,255,255,.7); flex-shrink: 0; }
.model-pill:not(.active) { opacity: .35; }
.model-pill:hover { opacity: .8; }
.model-pill.active { opacity: 1; }

/* ── Task bar ────────────────────────────────────────────────── */
#task-bar {
  background: var(--card-bg); border-bottom: 1px solid var(--border);
  display: flex; overflow-x: auto; padding: 0 8px; flex-shrink: 0;
}
.task-tab {
  padding: 8px 16px; font-size: .82rem; font-weight: 500;
  cursor: pointer; border-bottom: 3px solid transparent;
  white-space: nowrap; color: var(--muted); transition: color .15s;
}
.task-tab:hover { color: var(--text); }
.task-tab.active { color: var(--accent); border-bottom-color: var(--accent); }

/* ── Layout ──────────────────────────────────────────────────── */
#main { display: grid; grid-template-columns: 210px 1fr; overflow: hidden; height: 100%; }

#sidebar {
  background: var(--card-bg); border-right: 1px solid var(--border);
  overflow-y: auto; padding: 4px 0;
}
.lang-group-header {
  padding: 8px 12px 3px; font-size: .67rem; font-weight: 700;
  text-transform: uppercase; letter-spacing: .08em;
  border-top: 1px solid var(--border); margin-top: 2px;
}
.lang-group-header:first-child { border-top: none; margin-top: 0; }

.passage-item {
  padding: 7px 12px; cursor: pointer;
  border-left: 3px solid transparent; transition: all .12s;
}
.passage-item:hover { background: rgba(79,110,247,.06); }
.passage-item.active { background: rgba(79,110,247,.1); border-left-color: var(--accent); }
.p-id { font-size: .69rem; font-weight: 700; font-family: var(--font-mono); color: var(--muted); }
.p-src { font-size: .78rem; color: var(--text); margin-top: 1px; line-height: 1.3; }
.p-diff { font-size: .65rem; color: var(--muted); margin-top: 2px; }

/* ── Content ─────────────────────────────────────────────────── */
#content { display: grid; grid-template-rows: auto 1fr; overflow: hidden; }

#passage-header {
  background: var(--card-bg); border-bottom: 1px solid var(--border);
  padding: 12px 18px;
}
.p-title { font-size: .92rem; font-weight: 600; margin-bottom: 3px; }
.p-meta { font-size: .73rem; color: var(--muted); margin-bottom: 9px; }
.p-text {
  font-family: var(--font-passage); font-size: 1rem; line-height: 1.65;
  white-space: pre-wrap; padding: 10px 14px;
  background: #f9f7f3; border-radius: 6px;
  border-left: 3px solid var(--accent);
}
.p-roman {
  font-family: var(--font-passage); font-size: .83rem; color: #555;
  margin-top: 5px; white-space: pre-wrap;
}
.p-gloss { font-size: .81rem; color: var(--muted); font-style: italic; margin-top: 5px; }

.badge {
  display: inline-block; padding: 1px 7px; border-radius: 4px;
  font-size: .65rem; font-weight: 700; text-transform: uppercase;
  letter-spacing: .04em; margin-left: 6px; vertical-align: middle;
}
.badge-intermediate { background: #ddf4f0; color: #0d6f5e; }
.badge-advanced     { background: #fef3cd; color: #856404; }
.badge-specialist   { background: #fde8e8; color: #b91c1c; }
.badge-beginner     { background: #e8f4fd; color: #1565c0; }

/* ── Responses ───────────────────────────────────────────────── */
#responses-area { overflow-y: auto; padding: 16px 18px; }

.term-section { margin-bottom: 22px; }
.term-header {
  font-size: .8rem; color: var(--muted); margin-bottom: 10px;
  padding-bottom: 6px; border-bottom: 1px solid var(--border);
}
.term-header strong { color: var(--text); font-size: .88rem; }

.model-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 14px;
}

.model-card {
  background: var(--card-bg); border-radius: 8px;
  border: 1px solid var(--border); overflow: hidden;
  display: flex; flex-direction: column;
}
.mc-header {
  display: flex; align-items: center; gap: 7px;
  padding: 7px 12px; font-size: .76rem; font-weight: 600;
  border-bottom: 1px solid var(--border); background: #fafafa;
  flex-shrink: 0;
}
.mc-header .dot { width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; }
.mc-header .name { flex: 1; }
.mc-header .dur { font-size: .68rem; font-weight: 400; color: var(--muted); font-family: var(--font-mono); }
.mc-body {
  padding: 12px; font-size: .81rem; line-height: 1.65;
  overflow-y: auto; max-height: 480px; flex: 1;
  white-space: pre-wrap; word-break: break-word;
}

/* Markdown in cards */
.mc-body h3, .mc-body h4 { font-size: .84rem; font-weight: 700; margin: 10px 0 4px; }
.mc-body p { margin: 5px 0; }
.mc-body ul, .mc-body ol { padding-left: 18px; margin: 4px 0; }
.mc-body li { margin: 3px 0; }
.mc-body table { border-collapse: collapse; font-size: .76rem; width: 100%; margin: 8px 0; display: block; overflow-x: auto; }
.mc-body th, .mc-body td { border: 1px solid var(--border); padding: 4px 8px; text-align: left; }
.mc-body th { background: #f5f5f5; font-weight: 600; }
.mc-body code { font-family: var(--font-mono); font-size: .84em; background: #f0f0f0; padding: 1px 4px; border-radius: 3px; }
.mc-body pre { background: #f5f5f5; padding: 8px 10px; border-radius: 4px; overflow-x: auto; font-family: var(--font-mono); font-size: .78rem; margin: 6px 0; }
.mc-body blockquote { border-left: 3px solid #ddd; padding-left: 10px; color: var(--muted); margin: 6px 0; }
.error-resp { color: #c0392b; font-size: .76rem; font-family: var(--font-mono); padding: 8px; background: #fdf0ed; border-radius: 4px; border: 1px solid #fadbd8; }
.not-run { color: var(--muted); font-style: italic; }

.prompt-toggle {
  font-size: .65rem; padding: 2px 8px; border-radius: 3px;
  border: 1px solid var(--border); background: #f0f0f0;
  cursor: pointer; color: var(--muted); font-weight: 600;
  margin-left: auto; flex-shrink: 0; letter-spacing: .02em;
}
.prompt-toggle:hover { background: #e4e4e4; color: var(--text); }
.prompt-toggle.open { background: var(--accent); border-color: var(--accent); color: #fff; }

.mc-prompt { display: none; border-top: 1px solid var(--border); }
.mc-prompt.open { display: block; }
.mc-prompt-msg { padding: 8px 12px; border-bottom: 1px solid var(--border); }
.mc-prompt-msg:last-child { border-bottom: none; }
.mc-prompt-role {
  font-size: .63rem; font-weight: 700; text-transform: uppercase;
  letter-spacing: .08em; color: var(--muted); margin-bottom: 4px;
}
.mc-prompt-text {
  font-size: .76rem; line-height: 1.55; white-space: pre-wrap;
  word-break: break-word; color: var(--text);
}

.placeholder { display: flex; align-items: center; justify-content: center; height: 100%; color: var(--muted); font-size: .9rem; }

::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-thumb { background: #ccc; border-radius: 3px; }
</style>
</head>
<body>

<div id="header">
  <h1>PhiloBench <span>— Cultural Heritage Language Benchmark</span></h1>
  <div class="filter-row" id="lang-filter"></div>
  <div class="filter-row" id="model-filter"></div>
</div>
<div id="task-bar"></div>
<div id="main">
  <div id="sidebar"></div>
  <div id="content">
    <div id="passage-header"></div>
    <div id="responses-area"></div>
  </div>
</div>

<script type="application/json" id="bench-data">__PHILOBENCH_DATA__</script>
<script>
const DATA = JSON.parse(document.getElementById('bench-data').textContent);

const TASK_ORDER = [
  'key_term_identification','contextual_definition',
  'morphological_analysis','cultural_impact','translation'
];
const TASK_LABELS = {
  key_term_identification: 'Key Terms',
  contextual_definition: 'Definitions',
  morphological_analysis: 'Morphology',
  cultural_impact: 'Cultural Impact',
  translation: 'Translation',
};
const LANG_COLORS = {
  'Latin': '#8b6914',
  'Classical Chinese': '#c0392b',
  'Akkadian': '#d35400',
  'Nahuatl': '#27ae60',
  'Sanskrit': '#8e44ad',
  'Ancient Greek': '#2471a3',
  'Old Norse': '#2c3e50',
};
const MODEL_COLORS = [
  '#4285F4','#E07B39','#E8404A','#1e9e58',
  '#9B59B6','#1ABC9C','#F39C12','#3558ce',
];

// ── State ─────────────────────────────────────────────────────────────────
let selLang = null;
let selPassage = null;
let selTask = TASK_ORDER[0];
let activeModels = new Set(DATA.models);

// ── Helpers ───────────────────────────────────────────────────────────────
function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g,'&amp;').replace(/</g,'&lt;')
    .replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function fmtDur(s) {
  if (!s || s <= 0) return '';
  if (s < 60) return s.toFixed(1) + 's';
  return Math.floor(s/60) + 'm ' + String(Math.floor(s%60)).padStart(2,'0') + 's';
}

function modelColor(m) { return MODEL_COLORS[DATA.models.indexOf(m) % MODEL_COLORS.length]; }
function langColor(l) { return LANG_COLORS[l] || '#555'; }
function languages() { return [...new Set(Object.values(DATA.passages).map(p => p.language))].sort(); }
function filteredPassages() {
  return Object.values(DATA.passages)
    .filter(p => !selLang || p.language === selLang)
    .sort((a,b) => a.id < b.id ? -1 : 1);
}

// ── Text renderer — preserves whitespace, applies only inline formatting ──
function mdToHtml(text) {
  if (!text) return '';
  if (text.startsWith('[ERROR:')) return `<div class="error-resp">${esc(text)}</div>`;
  return esc(text)
    .replace(/\*\*\*(.+?)\*\*\*/g, '<strong><em>$1</em></strong>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*([^*\n]+?)\*/g, '<em>$1</em>')
    .replace(/`([^`\n]+)`/g, '<code>$1</code>');
}

function _unused_mdToHtml(text) {
  if (!text) return '';
  if (text.startsWith('[ERROR:')) return `<div class="error-resp">${esc(text)}</div>`;

  function inl(s) {
    return esc(s)
      .replace(/\*\*\*(.+?)\*\*\*/g, '<strong><em>$1</em></strong>')
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*([^*]+?)\*/g, '<em>$1</em>')
      .replace(/`([^`]+)`/g, '<code>$1</code>');
  }

  // Split on blank lines
  const blocks = text.split(/\n{2,}/);
  let out = '';

  for (const block of blocks) {
    const lines = block.trim().split('\n');
    if (!lines.length || !block.trim()) continue;
    const first = lines[0].trim();

    // Fenced code block
    if (first.startsWith('```')) {
      const inner = lines.slice(1).filter(l => !l.trim().startsWith('```')).join('\n');
      out += `<pre>${esc(inner)}</pre>`;
      continue;
    }

    // Table
    if (first.startsWith('|')) {
      let t = '<table>';
      let thead = true;
      for (const ln of lines) {
        const tr = ln.trim();
        if (!tr.startsWith('|')) continue;
        const cells = tr.slice(1, tr.endsWith('|') ? -1 : undefined).split('|').map(c => c.trim());
        if (cells.every(c => /^[-: ]+$/.test(c))) { t += '</thead><tbody>'; thead = false; continue; }
        if (thead) t += '<thead>';
        const tag = thead ? 'th' : 'td';
        t += '<tr>' + cells.map(c => `<${tag}>${inl(c)}</${tag}>`).join('') + '</tr>';
      }
      out += t + '</tbody></table>';
      continue;
    }

    // Heading
    const hm = first.match(/^(#{1,4}) (.+)/);
    if (hm) { out += `<h${Math.min(hm[1].length+1,4)}>${inl(hm[2])}</h${Math.min(hm[1].length+1,4)}>`; continue; }

    // Blockquote
    if (first.startsWith('>')) {
      const inner = lines.map(l => l.replace(/^>\s?/, '')).join(' ');
      out += `<blockquote><p>${inl(inner)}</p></blockquote>`;
      continue;
    }

    // List
    if (first.match(/^[-*•] /) || first.match(/^\d+\. /)) {
      const isOl = /^\d+\. /.test(first);
      const tag = isOl ? 'ol' : 'ul';
      let html = `<${tag}>`;
      let openLi = false;
      let nested = [];
      const flushNested = () => {
        if (nested.length) {
          html += '<ul>' + nested.map(n => {
            const nm = n.match(/^(?:[-*•]|\d+\.) (.+)/);
            return `<li>${inl(nm ? nm[1] : n)}</li>`;
          }).join('') + '</ul>';
          nested = [];
        }
        if (openLi) { html += '</li>'; openLi = false; }
      };
      for (const l of lines) {
        const trimmed = l.trim();
        if (!trimmed) continue;
        const isIndented = /^\s{2,}/.test(l);
        const m = trimmed.match(/^(?:[-*•]|\d+\.) (.+)/);
        if (!isIndented && m) {
          flushNested();
          html += `<li>${inl(m[1])}`;
          openLi = true;
        } else if (openLi) {
          nested.push(trimmed);
        }
      }
      flushNested();
      html += `</${tag}>`;
      out += html;
      continue;
    }

    // Paragraph
    out += `<p>${inl(lines.join(' '))}</p>`;
  }
  return out || `<p>${esc(text)}</p>`;
}

// ── Render functions ──────────────────────────────────────────────────────

function renderLangFilter() {
  const el = document.getElementById('lang-filter');
  let h = '<span class="filter-label">Language</span>';
  h += '<span class="pill' + (selLang===null?' active':'') + '" onclick="setLang(null)">All</span>';
  for (const lang of languages()) {
    const c = langColor(lang);
    const a = selLang === lang;
    const sty = a ? 'background:'+c+';border-color:'+c : 'border-color:'+c+';color:'+c;
    h += '<span class="pill' + (a?' active':'') + '" style="' + sty + '" onclick="setLang(\'' + lang + '\')">' + esc(lang) + '</span>';
  }
  el.innerHTML = h;
}

function renderModelFilter() {
  const el = document.getElementById('model-filter');
  let h = '<span class="filter-label">Models</span>';
  for (const m of DATA.models) {
    const c = modelColor(m);
    const a = activeModels.has(m);
    const tot = (DATA.results[m] && DATA.results[m].total) || 0;
    h += '<span class="model-pill' + (a?' active':'') + '" style="background:' + c + '" title="Total: ' + fmtDur(tot) + '" onclick="toggleModel(\'' + m + '\')">'
       + '<span class="dot"></span>' + esc(m) + '</span>';
  }
  el.innerHTML = h;
}

function renderTaskBar() {
  const el = document.getElementById('task-bar');
  const p = selPassage ? DATA.passages[selPassage] : null;
  const avail = p ? p.tasks : TASK_ORDER;
  el.innerHTML = TASK_ORDER.filter(function(t){return avail.includes(t);}).map(function(t){
    return '<span class="task-tab' + (selTask===t?' active':'') + '" onclick="setTask(\'' + t + '\')">' + TASK_LABELS[t] + '</span>';
  }).join('');
}

function renderSidebar() {
  const el = document.getElementById('sidebar');
  const passages = filteredPassages();
  if (!passages.length) { el.innerHTML = '<div style="padding:16px;font-size:.82rem;color:#888">No passages</div>'; return; }

  if (!selPassage || !passages.find(p => p.id === selPassage)) {
    selPassage = passages[0].id;
  }

  const byLang = {};
  for (const p of passages) (byLang[p.language] = byLang[p.language] || []).push(p);

  let h = '';
  for (const lang of Object.keys(byLang).sort()) {
    const c = langColor(lang);
    if (!selLang) h += '<div class="lang-group-header" style="color:' + c + '">' + esc(lang) + '</div>';
    for (const p of byLang[lang]) {
      const a = p.id === selPassage;
      const sty = a ? 'border-left-color:'+c : 'background:none';
      h += '<div class="passage-item' + (a?' active':'') + '" style="' + sty + '" onclick="setPassage(\'' + p.id + '\')">'
         + '<div class="p-id">' + esc(p.id) + '</div>'
         + '<div class="p-src">' + esc(p.source) + '</div>'
         + '<div class="p-diff">' + esc(p.difficulty) + '</div>'
         + '</div>';
    }
  }
  el.innerHTML = h;
}

function renderPassageHeader() {
  const el = document.getElementById('passage-header');
  if (!selPassage) { el.innerHTML = ''; return; }
  const p = DATA.passages[selPassage];
  const c = langColor(p.language);
  let h = '<div class="p-title">' + esc(p.source)
    + '<span class="badge badge-' + p.difficulty + '">' + esc(p.difficulty) + '</span>'
    + '<span class="badge" style="background:' + c + '22;color:' + c + '">' + esc(p.language) + '</span>'
    + '</div>'
    + '<div class="p-meta">' + esc(p.date_range) + ' &middot; ' + esc(p.genre) + '</div>'
    + '<div class="p-text">' + esc(p.text) + '</div>';
  if (p.romanization) h += '<div class="p-roman">' + esc(p.romanization) + '</div>';
  if (p.english_gloss) h += '<div class="p-gloss">' + esc(p.english_gloss) + '</div>';
  el.innerHTML = h;
}

function renderResponses() {
  const el = document.getElementById('responses-area');
  if (!selPassage) { el.innerHTML = '<div class="placeholder">Select a passage</div>'; return; }

  const passage = DATA.passages[selPassage];
  const models = DATA.models.filter(m => activeModels.has(m));
  if (!models.length) { el.innerHTML = '<div class="placeholder">No models selected</div>'; return; }

  function card(model, label) {
    const rmap = DATA.results[model];
    const res = rmap && rmap.by_p && rmap.by_p[selPassage] && rmap.by_p[selPassage][label];
    const c = modelColor(model);
    const dur = (res && res.dur) ? '<span class="dur">' + fmtDur(res.dur) + '</span>' : '';
    const body = res ? mdToHtml(res.text) : '<span class="not-run">Not run</span>';
    const msgs = (res && res.prompt) ? res.prompt : [];
    const promptPanel = msgs.length
      ? '<div class="mc-prompt">'
        + msgs.map(function(msg) {
            return '<div class="mc-prompt-msg">'
              + '<div class="mc-prompt-role">' + esc(msg.role) + '</div>'
              + '<div class="mc-prompt-text">' + esc(msg.content) + '</div>'
              + '</div>';
          }).join('')
        + '</div>'
      : '';
    const promptBtn = msgs.length
      ? '<button class="prompt-toggle" onclick="var c=this.closest(\'.model-card\');c.querySelector(\'.mc-prompt\').classList.toggle(\'open\');this.classList.toggle(\'open\')">Prompt</button>'
      : '';
    return '<div class="model-card">'
      + '<div class="mc-header" style="border-top:3px solid ' + c + '">'
      + '<span class="dot" style="background:' + c + '"></span>'
      + '<span class="name">' + esc(model) + '</span>' + dur + promptBtn
      + '</div>'
      + '<div class="mc-body">' + body + '</div>'
      + promptPanel
      + '</div>';
  }

  let h = '';
  if (selTask === 'contextual_definition') {
    for (const term of passage.key_terms) {
      const label = 'contextual_definition:' + term;
      h += '<div class="term-section">'
        + '<div class="term-header"><strong>' + esc(term) + '</strong></div>'
        + '<div class="model-grid">' + models.map(function(m){return card(m,label);}).join('') + '</div>'
        + '</div>';
    }
  } else {
    h = '<div class="model-grid">' + models.map(function(m){return card(m,selTask);}).join('') + '</div>';
  }
  el.innerHTML = h;
}

// ── Events ────────────────────────────────────────────────────────────────
function setLang(lang) {
  selLang = lang;
  const fps = filteredPassages();
  selPassage = fps[0]?.id || null;
  renderAll();
}

function setPassage(id) {
  selPassage = id;
  const p = DATA.passages[id];
  if (p && !p.tasks.includes(selTask)) selTask = p.tasks[0];
  renderAll();
}

function setTask(task) {
  selTask = task;
  renderTaskBar();
  renderResponses();
}

function toggleModel(m) {
  if (activeModels.has(m)) { if (activeModels.size > 1) activeModels.delete(m); }
  else activeModels.add(m);
  renderModelFilter();
  renderResponses();
}

function renderAll() {
  renderLangFilter();
  renderModelFilter();
  renderSidebar();
  renderTaskBar();
  renderPassageHeader();
  renderResponses();
}

// ── Init ──────────────────────────────────────────────────────────────────
const allP = Object.values(DATA.passages).sort((a,b) => a.id < b.id ? -1 : 1);
if (allP.length) selPassage = allP[0].id;
renderAll();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
