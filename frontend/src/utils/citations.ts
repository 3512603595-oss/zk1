import type { Citation } from "../types";

export interface CitationLink {
  n: number;
  url: string;
  title: string;
}

function escapeUrl(url: string): string {
  return url
    .replace(/\(/g, "%28")
    .replace(/\)/g, "%29")
    .replace(/ /g, "%20");
}

function sortedValidAnnotations(
  annotations: Citation[] | null | undefined,
  maxCodePoints?: number,
): Citation[] {
  const valid = (annotations ?? []).filter((a) => {
    if (!a || a.type !== "url_citation" || !a.url_citation) return false;
    const { start_index, end_index, url } = a.url_citation;
    if (!url || start_index < 0 || end_index <= start_index) return false;
    if (maxCodePoints != null && end_index > maxCodePoints) return false;
    return true;
  });
  return [...valid].sort((a, b) => {
    const sa = a.url_citation.start_index;
    const sb = b.url_citation.start_index;
    if (sa !== sb) return sa - sb;
    return a.url_citation.end_index - b.url_citation.end_index;
  });
}

export function insertCitationMarkers(
  content: string,
  annotations: Citation[] | null | undefined,
): string {
  const cps = Array.from(content);
  const valid = sortedValidAnnotations(annotations, cps.length);
  if (valid.length === 0) return content;

  const byEnd = new Map<number, string[]>();
  valid.forEach((a, idx) => {
    const n = idx + 1;
    const marker = `[${n}](${escapeUrl(a.url_citation.url)})`;
    const end = a.url_citation.end_index;
    const list = byEnd.get(end) ?? [];
    list.push(marker);
    byEnd.set(end, list);
  });

  let out = "";
  for (let i = 0; i <= cps.length; i += 1) {
    const markers = byEnd.get(i);
    if (markers) out += markers.join("");
    if (i < cps.length) out += cps[i];
  }
  return out;
}

export function citationLinks(annotations: Citation[] | null | undefined): CitationLink[] {
  return sortedValidAnnotations(annotations).map((a, idx) => ({
    n: idx + 1,
    url: a.url_citation.url,
    title: a.url_citation.title || a.url_citation.url,
  }));
}
