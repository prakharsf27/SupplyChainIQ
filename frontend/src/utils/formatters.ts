export function formatNumber(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return new Intl.NumberFormat('en-US', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

export function formatCurrencyBRL(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'BRL',
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatPct(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return `${value.toFixed(digits)}%`;
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('en-US', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: '2-digit' });
}

export function formatCategoryLabel(slug: string | null | undefined): string {
  if (!slug || slug.trim().toLowerCase() === 'unknown') return 'N/A';
  return slug
    .trim()
    .split('_')
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');
}

const LATEX_SYMBOL_MAP: Array<[RegExp, string]> = [
  [/\\ge(?:q)?\b/g, '≥'],
  [/\\le(?:q)?\b/g, '≤'],
  [/\\neq?\b/g, '≠'],
  [/\\approx\b/g, '≈'],
  [/\\times\b/g, '×'],
  [/\\cdot\b/g, '·'],
  [/\\pm\b/g, '±'],
  [/\\rightarrow|\\to\b/g, '→'],
  [/\\leftarrow\b/g, '←'],
  [/\\infty\b/g, '∞'],
  [/\\sum\b/g, '∑'],
  [/\\mu\b/g, 'μ'],
  [/\\sigma\b/g, 'σ'],
  [/\\alpha\b/g, 'α'],
  [/\\beta\b/g, 'β'],
  [/\\%/g, '%'],
  [/\\text\{([^}]*)\}/g, '$1'],
  [/\\mathrm\{([^}]*)\}/g, '$1'],
  [/\\mathbf\{([^}]*)\}/g, '$1'],
];

/**
 * Cleanly converts common inline/display LaTeX math tokens emitted by LLMs
 * (e.g. `$\ge 0.70$`, `$\times$`, `\text{WAPE}`) into readable Unicode text
 * without altering currency strings like `$100` or `R$1,200` or adding KaTeX bloat.
 */
export function formatMathText(markdown: string): string {
  const replaceCommands = (segment: string): string => {
    let out = segment;
    for (const [pattern, replacement] of LATEX_SYMBOL_MAP) {
      out = out.replace(pattern, replacement);
    }
    return out.replace(/\s{2,}/g, ' ').trim();
  };

  // Preserve fenced code blocks & inline code untouched.
  const parts = markdown.split(/(```[\s\S]*?```|`[^`\n]+`)/g);
  return parts
    .map((part, idx) => {
      if (idx % 2 === 1) return part;
      // Display math $$...$$
      let text = part.replace(/\$\$([\s\S]+?)\$\$/g, (_, expr: string) => replaceCommands(expr));
      // Inline math $...$ only when it clearly contains a LaTeX command or math operator
      // (so prose currency values like "$100 to $200" are never altered).
      text = text.replace(/\$([^$\n]{1,120})\$/g, (full, expr: string) => {
        if (/\\[a-zA-Z%]|[=<>±×·≤≥≈≠→←^_]/.test(expr)) {
          return replaceCommands(expr);
        }
        return full;
      });
      // Catch bare LaTeX comparison/operator tokens outside dollar signs too.
      for (const [pattern, replacement] of LATEX_SYMBOL_MAP) {
        text = text.replace(pattern, replacement);
      }
      return text;
    })
    .join('');
}

export function triggerBlobDownload(blob: Blob, filename: string, mimeType: string) {
  const url = URL.createObjectURL(new Blob([blob], { type: mimeType }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
