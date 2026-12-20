/* ═════════════════════════════════════════════════════════════════════════
   ANOTADOR CORE — Utilidades compartidas entre el Modo Aula y la ventana
   desacoplada (anotador.html). Sin dependencias externas.
   ═════════════════════════════════════════════════════════════════════════ */
(function (global) {
  'use strict';

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function fmtTiempo(seg) {
    const s = Math.max(0, Math.floor(Number(seg) || 0));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const r = s % 60;
    const mm = String(m).padStart(2, '0');
    const ss = String(r).padStart(2, '0');
    return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
  }

  function parseTiempo(txt) {
    const m = String(txt || '').trim().match(/^(\d{1,2}):(\d{2})(?::(\d{2}))?$/);
    if (!m) return null;
    if (m[3] != null) {
      const h = parseInt(m[1], 10), min = parseInt(m[2], 10), sec = parseInt(m[3], 10);
      if (min > 59 || sec > 59) return null;
      return h * 3600 + min * 60 + sec;
    }
    const min = parseInt(m[1], 10), sec = parseInt(m[2], 10);
    if (sec > 59) return null;
    return min * 60 + sec;
  }

  // Formato inline seguro: recibe texto YA escapado con esc()
  function renderInline(escapedText, enableTs) {
    const codeSlots = [];
    let out = escapedText.replace(/`([^`\n]+)`/g, (_, c) => {
      const idx = codeSlots.length;
      codeSlots.push(`<code class="an-icode">${c}</code>`);
      return `\u0000IC${idx}\u0000`;
    });

    // Negrita y cursiva
    out = out.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
    out = out.replace(/(^|[\s(>])\*([^*\n]+)\*(?=$|[\s.,;:!?<)])/g, '$1<em>$2</em>');
    out = out.replace(/(^|[\s(>])_([^_\n]+)_(?=$|[\s.,;:!?<)])/g, '$1<em>$2</em>');

    // Timestamps clicables (solo cuando hay reproductor de video, desactivable en Notas)
    if (enableTs !== false) {
      out = out.replace(/\[(\d{1,2}:\d{2}(?::\d{2})?)\]|(?<![\w/:])(\d{1,2}:\d{2}(?::\d{2})?)(?![\w/:])/g, (full, a, b) => {
        const raw = a || b;
        const seg = parseTiempo(raw);
        if (seg == null) return full;
        return `<button type="button" class="an-ts" data-seek="${seg}" title="Ir a ${raw} en el video">▶ ${raw}</button>`;
      });
    }

    out = out.replace(/\u0000IC(\d+)\u0000/g, (_, i) => codeSlots[Number(i)]);
    return out;
  }

  // Render Markdown completo y seguro (títulos, listas, checklists interactivas, bloques de código con Copiar y timestamps)
  function renderMarkdown(rawText, opts) {
    const enableTs = !(opts && opts.timestamps === false);
    const emptyMsg = (opts && opts.emptyHtml) || 'Todavía no escribiste apuntes acá.<br>Pasá a <b>Editar</b> o presioná <kbd>Ctrl+M</kbd> para marcar el minuto actual del video.';
    const text = String(rawText || '').replace(/\r\n?/g, '\n');
    if (!text.trim()) {
      return `<div class="an-empty">${emptyMsg}</div>`;
    }

    const lines = text.split('\n');
    let html = '';
    let inCode = false;
    let codeLang = '';
    let codeBuf = [];
    let listType = null; // 'ul' | 'ol' | 'check'

    const closeList = () => {
      if (!listType) return;
      html += listType === 'ol' ? '</ol>' : '</ul>';
      listType = null;
    };

    lines.forEach((line, lineIdx) => {
      const fence = line.match(/^```([\w.+#-]*)\s*$/);
      if (fence) {
        if (!inCode) {
          closeList();
          inCode = true;
          codeLang = fence[1] || '';
          codeBuf = [];
        } else {
          const codeTxt = codeBuf.join('\n');
          html += `<div class="an-codeblock">
            <div class="an-codeblock-head">
              <span>${esc(codeLang || 'código')}</span>
              <button type="button" class="an-copy-btn" data-copy-code="1">Copiar</button>
            </div>
            <pre><code>${esc(codeTxt)}</code></pre>
          </div>`;
          inCode = false;
          codeLang = '';
          codeBuf = [];
        }
        return;
      }

      if (inCode) {
        codeBuf.push(line);
        return;
      }

      if (!line.trim()) {
        closeList();
        return;
      }

      if (/^(-{3,}|\*{3,})$/.test(line.trim())) {
        closeList();
        html += '<hr class="an-hr">';
        return;
      }

      const h = line.match(/^(#{1,3})\s+(.+)$/);
      if (h) {
        closeList();
        const lvl = h[1].length;
        html += `<h${lvl + 2} class="an-h an-h${lvl}">${renderInline(esc(h[2]), enableTs)}</h${lvl + 2}>`;
        return;
      }

      const q = line.match(/^>\s?(.*)$/);
      if (q) {
        closeList();
        html += `<blockquote class="an-quote">${renderInline(esc(q[1]), enableTs)}</blockquote>`;
        return;
      }

      const chk = line.match(/^\s*[-*]\s+\[([ xX])\]\s*(.*)$/);
      if (chk) {
        if (listType !== 'check') {
          closeList();
          html += '<ul class="an-checklist">';
          listType = 'check';
        }
        const done = chk[1].toLowerCase() === 'x';
        html += `<li class="an-check-item${done ? ' done' : ''}">
          <input type="checkbox" class="itin-cb chico" data-toggle-line="${lineIdx}" ${done ? 'checked' : ''} aria-label="Marcar punto">
          <span>${renderInline(esc(chk[2]), enableTs)}</span>
        </li>`;
        return;
      }

      const ul = line.match(/^\s*[-*•]\s+(.+)$/);
      if (ul) {
        if (listType !== 'ul') {
          closeList();
          html += '<ul class="an-ul">';
          listType = 'ul';
        }
        html += `<li>${renderInline(esc(ul[1]), enableTs)}</li>`;
        return;
      }

      const ol = line.match(/^\s*\d+[.)]\s+(.+)$/);
      if (ol) {
        if (listType !== 'ol') {
          closeList();
          html += '<ol class="an-ol">';
          listType = 'ol';
        }
        html += `<li>${renderInline(esc(ol[1]), enableTs)}</li>`;
        return;
      }

      closeList();
      html += `<p class="an-p">${renderInline(esc(line), enableTs)}</p>`;
    });

    if (inCode) {
      const codeTxt = codeBuf.join('\n');
      html += `<div class="an-codeblock">
        <div class="an-codeblock-head">
          <span>${esc(codeLang || 'código')}</span>
          <button type="button" class="an-copy-btn" data-copy-code="1">Copiar</button>
        </div>
        <pre><code>${esc(codeTxt)}</code></pre>
      </div>`;
    }
    closeList();
    return html;
  }

  function toggleChecklistLine(rawText, lineIdx) {
    const lines = String(rawText || '').replace(/\r\n?/g, '\n').split('\n');
    if (lineIdx < 0 || lineIdx >= lines.length) return rawText;
    lines[lineIdx] = lines[lineIdx].replace(/^(\s*[-*]\s+\[)([ xX])(\])/, (_, a, b, c) =>
      a + (b.toLowerCase() === 'x' ? ' ' : 'x') + c
    );
    return lines.join('\n');
  }

  function aplicarAccionTextarea(ta, accion, extra) {
    if (!ta) return;
    const val = ta.value;
    const s = ta.selectionStart;
    const e = ta.selectionEnd;
    const sel = val.slice(s, e);

    const reemplazar = (texto, selStart, selEnd) => {
      ta.focus();
      ta.value = val.slice(0, s) + texto + val.slice(e);
      ta.setSelectionRange(selStart, selEnd);
      ta.dispatchEvent(new Event('input', { bubbles: true }));
    };

    if (accion === 'bold') {
      const inner = sel || 'texto';
      reemplazar(`**${inner}**`, s + 2, s + 2 + inner.length);
    } else if (accion === 'italic') {
      const inner = sel || 'texto';
      reemplazar(`*${inner}*`, s + 1, s + 1 + inner.length);
    } else if (accion === 'h2') {
      const pref = (s > 0 && val[s - 1] !== '\n') ? '\n## ' : '## ';
      const inner = sel || 'Título';
      reemplazar(pref + inner, s + pref.length, s + pref.length + inner.length);
    } else if (accion === 'list') {
      const pref = (s > 0 && val[s - 1] !== '\n') ? '\n- ' : '- ';
      reemplazar(pref + sel, s + pref.length + sel.length, s + pref.length + sel.length);
    } else if (accion === 'check') {
      const pref = (s > 0 && val[s - 1] !== '\n') ? '\n- [ ] ' : '- [ ] ';
      reemplazar(pref + sel, s + pref.length + sel.length, s + pref.length + sel.length);
    } else if (accion === 'code') {
      const pre = (s > 0 && val[s - 1] !== '\n') ? '\n' : '';
      const inner = sel || 'código acá';
      const bloque = `${pre}\`\`\`\n${inner}\n\`\`\`\n`;
      const ini = s + pre.length + 4;
      reemplazar(bloque, ini, ini + inner.length);
    } else if (accion === 'timestamp') {
      const ts = `[${fmtTiempo(extra || 0)}] `;
      const pref = (s > 0 && val[s - 1] !== '\n' && val[s - 1] !== ' ') ? ' ' : '';
      const txt = pref + ts;
      reemplazar(txt, s + txt.length, s + txt.length);
    }
  }

  function construirMarkdownCurso(car) {
    if (!car) return '';
    const out = [];
    const total = (car.videos || []).length;
    const vistos = (car.videos || []).filter(v => v.visto).length;
    out.push(`# ${car.nombre || 'Curso'}`);
    const meta = [];
    if (car.etiqueta) meta.push(`Etiqueta: ${car.etiqueta}`);
    meta.push(`Progreso: ${vistos}/${total} clases`);
    meta.push(`Exportado: ${new Date().toLocaleDateString('es-AR')}`);
    out.push(`> ${meta.join(' · ')}`);
    out.push('');

    if (car.notas && car.notas.trim()) {
      out.push('## Cuaderno general del curso');
      out.push('');
      out.push(car.notas.trim());
      out.push('');
    }

    const conApuntes = (car.videos || [])
      .map((v, i) => ({ v, i }))
      .filter(({ v }) => v.notas && v.notas.trim());

    if (conApuntes.length) {
      out.push('## Apuntes por clase');
      out.push('');
      conApuntes.forEach(({ v, i }) => {
        const num = String(i + 1).padStart(2, '0');
        out.push(`### ${num}. ${v.titulo || 'Video de YouTube'}${v.visto ? ' ✓' : ''}`);
        out.push(`- Video: https://www.youtube.com/watch?v=${v.yt}`);
        if (v.canal) out.push(`- Canal: ${v.canal}`);
        out.push('');
        out.push(v.notas.trim());
        out.push('');
      });
    } else if (!(car.notas && car.notas.trim())) {
      out.push('_Todavía no hay apuntes guardados en este curso._');
      out.push('');
    }
    return out.join('\n');
  }

  function copiarTexto(texto, btn) {
    const done = () => {
      if (!btn) return;
      const orig = btn.textContent;
      btn.textContent = '✓ Copiado';
      btn.classList.add('copiado');
      setTimeout(() => { btn.textContent = orig; btn.classList.remove('copiado'); }, 1200);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(texto).then(done).catch(() => {
        const ta = document.createElement('textarea');
        ta.value = texto; document.body.appendChild(ta); ta.select();
        try { document.execCommand('copy'); } catch (_) {}
        document.body.removeChild(ta);
        done();
      });
    } else {
      const ta = document.createElement('textarea');
      ta.value = texto; document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); } catch (_) {}
      document.body.removeChild(ta);
      done();
    }
  }

  global.AnotadorCore = {
    esc,
    fmtTiempo,
    parseTiempo,
    renderMarkdown,
    toggleChecklistLine,
    aplicarAccionTextarea,
    construirMarkdownCurso,
    copiarTexto
  };
})(window);
