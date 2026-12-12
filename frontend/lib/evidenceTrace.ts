import type { EvidenceAnchor } from "./api";

// Resolve only unambiguous IDs in this answer. A matching ID says nothing about
// whether the passage entails the claim, which still needs human inspection.
export function citedSources(claims: { evidence_ids: string[] }[], evidence: EvidenceAnchor[]) {
  const byId = new Map<string, EvidenceAnchor | null>();
  for (const item of evidence) {
    byId.set(item.evidence_id, byId.has(item.evidence_id) ? null : item);
  }
  const sources = new Set<EvidenceAnchor>();
  let linked = 0;
  for (const claim of claims) {
    let complete = claim.evidence_ids.length > 0;
    for (const id of claim.evidence_ids) {
      const source = byId.get(id);
      if (source) sources.add(source);
      else complete = false;
    }
    if (complete) linked++;
  }
  return { linked, sources: [...sources] };
}
