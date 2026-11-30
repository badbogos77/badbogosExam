<template>
  <div class="md-body" v-html="rendered" />
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  content: { type: String, default: "" },
});

function escapeHtml(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function inlineFormat(str) {
  return escapeHtml(str)
    .replace(/\*\*\*(.+?)\*\*\*/g, "<strong><em>$1</em></strong>")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/__(.+?)__/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/_(.+?)_/g, "<em>$1</em>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, (match, text, url) => safeLink(text, url));
}

// AI 답변과 웹 자료에서 온 링크는 http(s) 만 허용합니다 (javascript:, data: 등은 글자만 표시)
function safeLink(text, url) {
  const target = url.trim();
  if (!/^https?:\/\//i.test(target)) return text;
  return `<a href="${target}" target="_blank" rel="noopener noreferrer">${text}</a>`;
}

function parseMarkdown(raw) {
  if (!raw) return "";
  const lines = raw.split("\n");
  let html = "";
  let inCode = false;
  let codeLang = "";
  let codeLines = [];
  let inTable = false;
  let tableHeader = false;

  const closeList = (ctx) => {
    if (ctx.inUl) { html += "</ul>"; ctx.inUl = false; }
    if (ctx.inOl) { html += "</ol>"; ctx.inOl = false; }
  };

  const ctx = { inUl: false, inOl: false };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];

    // Code block
    if (line.startsWith("```")) {
      if (!inCode) {
        closeList(ctx);
        inCode = true;
        codeLang = line.slice(3).trim();
        codeLines = [];
      } else {
        inCode = false;
        html += `<pre><code class="language-${escapeHtml(codeLang)}">${escapeHtml(codeLines.join("\n"))}</code></pre>`;
      }
      continue;
    }
    if (inCode) { codeLines.push(line); continue; }

    // Table
    if (line.startsWith("|")) {
      if (!inTable) { html += "<table>"; inTable = true; tableHeader = true; }
      const cells = line.split("|").filter((_, idx, arr) => idx > 0 && idx < arr.length - 1);
      if (line.match(/^\|[\s\-|]+\|$/)) {
        // Separator row
        if (tableHeader) { html += "<tbody>"; tableHeader = false; }
        continue;
      }
      const tag = tableHeader ? "th" : "td";
      if (tableHeader) html += "<thead><tr>";
      else html += "<tr>";
      cells.forEach(c => { html += `<${tag}>${inlineFormat(c.trim())}</${tag}>`; });
      if (tableHeader) html += "</tr></thead>";
      else html += "</tr>";
      continue;
    } else if (inTable) {
      html += "</tbody></table>"; inTable = false;
    }

    // Headings
    const h4 = line.match(/^#### (.+)/);
    const h3 = line.match(/^### (.+)/);
    const h2 = line.match(/^## (.+)/);
    const h1 = line.match(/^# (.+)/);
    if (h4) { closeList(ctx); html += `<h4>${inlineFormat(h4[1])}</h4>`; continue; }
    if (h3) { closeList(ctx); html += `<h3>${inlineFormat(h3[1])}</h3>`; continue; }
    if (h2) { closeList(ctx); html += `<h2>${inlineFormat(h2[1])}</h2>`; continue; }
    if (h1) { closeList(ctx); html += `<h1>${inlineFormat(h1[1])}</h1>`; continue; }

    // HR
    if (line.match(/^---+$/) || line.match(/^\*\*\*+$/)) {
      closeList(ctx); html += "<hr>"; continue;
    }

    // Blockquote
    const bq = line.match(/^> ?(.*)/);
    if (bq) { closeList(ctx); html += `<blockquote><p>${inlineFormat(bq[1])}</p></blockquote>`; continue; }

    // Unordered list
    const ul = line.match(/^[-*+] (.+)/);
    if (ul) {
      if (ctx.inOl) { html += "</ol>"; ctx.inOl = false; }
      if (!ctx.inUl) { html += "<ul>"; ctx.inUl = true; }
      html += `<li>${inlineFormat(ul[1])}</li>`; continue;
    }

    // Ordered list
    const ol = line.match(/^\d+\. (.+)/);
    if (ol) {
      if (ctx.inUl) { html += "</ul>"; ctx.inUl = false; }
      if (!ctx.inOl) { html += "<ol>"; ctx.inOl = true; }
      html += `<li>${inlineFormat(ol[1])}</li>`; continue;
    }

    // Empty line
    if (line.trim() === "") {
      closeList(ctx);
      html += "<br>"; continue;
    }

    // Paragraph
    closeList(ctx);
    html += `<p>${inlineFormat(line)}</p>`;
  }

  closeList(ctx);
  if (inTable) html += "</tbody></table>";
  return html;
}

const rendered = computed(() => parseMarkdown(props.content));
</script>
