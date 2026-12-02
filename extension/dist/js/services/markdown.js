export function escapeHtml(input) {
    return input
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}
function renderInline(line) {
    let out = escapeHtml(line);
    out = out.replace(/`([^`]+)`/g, "<code>$1</code>");
    out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    out = out.replace(/\[([^\]]+)\]\((https?:\/\/[^\)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
    return out;
}
export function renderSafeMarkdown(markdown) {
    const lines = markdown.split(/\r?\n/);
    const html = [];
    let inCode = false;
    let inList = false;
    const closeList = () => {
        if (inList) {
            html.push("</ul>");
            inList = false;
        }
    };
    for (const line of lines) {
        if (line.trim().startsWith("```")) {
            closeList();
            if (!inCode) {
                html.push("<pre><code>");
                inCode = true;
            }
            else {
                html.push("</code></pre>");
                inCode = false;
            }
            continue;
        }
        if (inCode) {
            html.push(escapeHtml(line) + "\n");
            continue;
        }
        if (line.startsWith("### ")) {
            closeList();
            html.push(`<h3>${renderInline(line.slice(4))}</h3>`);
        }
        else if (line.startsWith("## ")) {
            closeList();
            html.push(`<h2>${renderInline(line.slice(3))}</h2>`);
        }
        else if (line.startsWith("# ")) {
            closeList();
            html.push(`<h1>${renderInline(line.slice(2))}</h1>`);
        }
        else if (line.startsWith("> ")) {
            closeList();
            html.push(`<blockquote>${renderInline(line.slice(2))}</blockquote>`);
        }
        else if (/^[-*]\s+/.test(line)) {
            if (!inList) {
                html.push('<ul class="compact-list">');
                inList = true;
            }
            html.push(`<li>${renderInline(line.replace(/^[-*]\s+/, ""))}</li>`);
        }
        else if (line.trim() === "") {
            closeList();
        }
        else {
            closeList();
            html.push(`<p style="margin:4px 0;">${renderInline(line)}</p>`);
        }
    }
    closeList();
    if (inCode) {
        html.push("</code></pre>");
    }
    return html.join("\n");
}
export function renderUnifiedDiffHtml(diffText) {
    if (!diffText.trim()) {
        return '<span style="color:var(--text-muted)">No changes compared to existing README.md.</span>';
    }
    return diffText
        .split(/\r?\n/)
        .map((line) => {
        const safe = escapeHtml(line);
        if (line.startsWith("+++") || line.startsWith("---") || line.startsWith("@@")) {
            return `<span class="diff-hdr">${safe}</span>`;
        }
        if (line.startsWith("+")) {
            return `<span class="diff-add">${safe}</span>`;
        }
        if (line.startsWith("-")) {
            return `<span class="diff-del">${safe}</span>`;
        }
        return `<span>${safe}\n</span>`;
    })
        .join("");
}
