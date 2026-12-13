export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

export type DocumentStatus = "queued" | "processing" | "ready" | "failed";

export interface DocumentRecord {
  id: string;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  sha256: string;
  status: DocumentStatus;
  error_message: string | null;
  title: string | null;
  page_count: number | null;
  arxiv_id: string | null;
  arxiv_version: number | null;
  parser_name: string | null;
  parser_version: string | null;
  duplicate_of_id: string | null;
  duplicate_score: number | null;
  duplicate_recommendation: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentProgress {
  document_id: string;
  status: DocumentStatus;
  completed_pages: number;
  page_count: number | null;
  percentage: number;
  resumable: boolean;
  updated_at: string | null;
}

export type DuplicateResolutionAction = "keep_existing" | "replace_existing" | "keep_both";

export interface DuplicateResolutionResponse {
  action: DuplicateResolutionAction;
  kept_document: DocumentRecord;
  removed_document_id: string | null;
  message: string;
}

export interface VersionHeadingDifference {
  text: string;
  page_number: number;
  level: number;
}

export interface VersionPassageDifference {
  page_number: number;
  block_id: string;
  text: string;
}

export interface DocumentVersionDifference {
  current_document_id: string;
  existing_document_id: string;
  current_label: string;
  existing_label: string;
  content_overlap: number;
  page_delta: number;
  text_character_delta: number;
  structure_deltas: Record<string, number>;
  added_headings: VersionHeadingDifference[];
  removed_headings: VersionHeadingDifference[];
  possibly_added_passages: VersionPassageDifference[];
  possibly_removed_passages: VersionPassageDifference[];
  summary: string[];
}

export interface DocumentOutlineNode {
  text: string;
  level: 1 | 2 | 3;
  page_number: number;
  block_id: string;
  bbox: number[] | null;
  children: DocumentOutlineNode[];
}

interface DocumentOutlineResponse {
  document_id: string;
  items: DocumentOutlineNode[];
}

export interface DocumentReference {
  reference_id: string;
  label: string;
  text: string;
  page_number: number;
  bbox: number[] | null;
  block_ids: string[];
}

export interface PeopleSource {
  page_number: number;
  block_id: string;
  bbox: number[];
  text: string;
}

export interface DocumentPeople {
  document_id: string;
  authors: string[];
  affiliations: string[];
  author_sources: PeopleSource[];
  contributor_groups: { role: string; members: string[]; sources: PeopleSource[] }[];
  contributor_status: "available" | "not_detected" | "legacy" | "unverified";
}

export interface CitationMention {
  citation_id: string;
  label: string;
  page_number: number;
  block_id: string;
  bbox: number[] | null;
  context: string;
  citation_text?: string | null;
  start_offset?: number | null;
  end_offset?: number | null;
}

interface DocumentReferencesResponse {
  document_id: string;
  items: DocumentReference[];
  mentions: CitationMention[];
}

interface DocumentListResponse {
  items: DocumentRecord[];
  total: number;
  limit: number;
  offset: number;
}

interface UploadResponse {
  document: DocumentRecord;
  exact_duplicate: boolean;
  message: string;
}

export type PaperProvider = "semantic_scholar" | "arxiv" | "crossref";

export interface PaperCandidate {
  source: PaperProvider;
  source_id: string;
  title: string;
  authors: string[];
  abstract: string | null;
  year: number | null;
  published_at: string | null;
  venue: string | null;
  doi: string | null;
  arxiv_id: string | null;
  arxiv_version: number | null;
  citation_count: number | null;
  influential_citation_count: number | null;
  landing_url: string | null;
  pdf_url: string | null;
  license: string | null;
  code_url: string | null;
  code_stars: number | null;
  importable: boolean;
  import_reason: string | null;
}

export interface PaperSearchResponse {
  query: string;
  query_kind: "title" | "doi" | "arxiv";
  items: PaperCandidate[];
  warnings: string[];
}

export interface ReferenceCandidateMatch {
  paper: PaperCandidate;
  match_score: number;
  match_reason: string;
}

export interface ReferenceResolution {
  reference_id: string;
  label: string;
  text: string;
  page_number: number;
  status: "matched" | "uncertain" | "not_found" | "error";
  query_kind: "title" | "doi" | "arxiv" | null;
  candidates: ReferenceCandidateMatch[];
  warnings: string[];
  citation_value?: {
    role: "method" | "baseline" | "background" | "incidental" | "unknown";
    recommended: boolean;
    reason: string;
    mention_count: number;
    contexts: Array<{
      citation_id: string;
      page_number: number;
      block_id: string;
      bbox: number[] | null;
      quote: string;
      role: string;
    }>;
  } | null;
}

export interface ReferenceResolveResponse {
  document_id: string;
  total_references: number;
  attempted: number;
  matched: number;
  importable: number;
  items: ReferenceResolution[];
  excluded_incidental: number;
}

interface PaperImportResponse extends UploadResponse {
  source: PaperCandidate;
}

export interface ArxivSubscription {
  id: string;
  name: string;
  query: string;
  category: string | null;
  max_results: number;
  active: boolean;
  last_refreshed_at: string | null;
  last_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface PaperRecommendation {
  id: string;
  subscription_id: string;
  arxiv_id: string;
  arxiv_version: number | null;
  title: string;
  authors: string[];
  abstract: string | null;
  categories: string[];
  published_at: string | null;
  landing_url: string;
  pdf_url: string;
  code_url: string | null;
  code_stars: number | null;
  relevance_score: number;
  freshness_score: number;
  final_score: number;
  recommendation_reason: string;
  feedback: "neutral" | "like" | "dislike";
  discovered_at: string;
  updated_at: string;
}

export type CitationGraphRole =
  | "cornerstone"
  | "bridge"
  | "derivative"
  | "isolated"
  | "peripheral";

export interface CitationGraphNode {
  document_id: string;
  title: string;
  authors: string[];
  arxiv_id: string | null;
  arxiv_version: number | null;
  page_count: number | null;
  in_degree: number;
  out_degree: number;
  pagerank: number;
  foundation_score: number;
  role: CitationGraphRole;
}

export interface CitationGraphEdge {
  edge_id: string;
  source_document_id: string;
  target_document_id: string;
  reference_ids: string[];
  reference_labels: string[];
  reference_pages: number[];
  sample_reference: string;
  mention_count: number;
  match_score: number;
  match_reason: string;
}

export interface CitationGraphResponse {
  generated_at: string;
  nodes: CitationGraphNode[];
  edges: CitationGraphEdge[];
  stats: {
    document_count: number;
    relation_count: number;
    total_references: number;
    matched_references: number;
    unmatched_references: number;
    cornerstone_count: number;
    derivative_count: number;
    density: number;
  };
  warnings: string[];
}

export interface ReviewEvidence extends EvidenceAnchor {
  evidence_kind: "overview" | "future_work" | "later_progress" | "citation_relation";
}

export interface ReviewPaper {
  document_id: string;
  title: string;
  publication_year: number | null;
  metadata_evidence?: EvidenceAnchor | null;
  graph_role: CitationGraphRole;
  foundation_score: number;
  overview_evidence_ids: string[];
  future_work_evidence_ids: string[];
}

export interface FutureDirection {
  direction_id: string;
  text: string;
  source_document_id: string;
  source_title: string;
  source_year: number | null;
  source_evidence_id: string;
  status: "open" | "possibly_addressed" | "confirmed_addressed" | "evidence_addressed";
  possibly_addressed_by_document_ids: string[];
  progress_evidence_ids: string[];
  exploration_score: number;
  reason: string;
  confirmation: FutureWorkConfirmation | null;
  assessment?: FutureWorkAssessment | null;
}

export interface FutureWorkAssessment {
  direction_id: string;
  status: "insufficient" | "partial_progress" | "supported_progress";
  facets: Array<{
    goal_quote: string;
    status: "addressed" | "partial" | "not_established";
    explanation: string;
    evidence_ids: string[];
    proof: Array<{ evidence_id: string; quote: string }>;
  }>;
  progress_evidence: EvidenceAnchor[];
  scope_coverage_complete: boolean;
  automatically_resolved: false;
  excluded_from_recommendations?: boolean;
  exclusion_review?: {
    status: "approved" | "rejected" | "unavailable";
    scope_check: "supported" | "unsupported" | "uncertain";
    facet_checks: Array<"supported" | "unsupported" | "uncertain">;
  } | null;
  provider: string;
  model: string | null;
  warnings: string[];
  updated_at: string;
}

export async function assessFutureWorkProgress(
  directionId: string, source: ReviewEvidence, progress: ReviewEvidence[],
): Promise<FutureWorkAssessment> {
  const passage = (item: ReviewEvidence) => ({
    document_id: item.document_id, page_number: item.page_number,
    block_ids: item.block_ids, quote: item.quote,
  });
  const response = await assertResponse(await fetch(
    `${API_BASE_URL}/reviews/future-directions/${directionId}/assess`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source: passage(source), progress: progress.map(passage) }),
    },
  ));
  return response.json();
}

export interface FutureWorkConfirmation {
  direction_id: string;
  decision: "open" | "needs_review" | "confirmed_addressed";
  reason: string;
  progress_evidence: EvidenceAnchor[];
  updated_at: string;
}

export async function saveFutureWorkDecision(
  directionId: string,
  source: ReviewEvidence,
  decision: FutureWorkConfirmation["decision"],
  reason: string,
  progress: ReviewEvidence[],
): Promise<FutureWorkConfirmation> {
  const passage = (item: ReviewEvidence) => ({
    document_id: item.document_id, page_number: item.page_number,
    block_ids: item.block_ids, quote: item.quote,
  });
  const response = await assertResponse(await fetch(
    `${API_BASE_URL}/reviews/future-directions/${directionId}/decision`, {
      method: "PUT", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source: passage(source), decision, reason, progress: progress.map(passage) }),
    },
  ));
  return response.json();
}

export interface ResearchReviewResponse {
  citation_relations?: Array<{
    source_document_id: string;
    source_title: string;
    target_document_id: string;
    target_title: string;
    evidence_id: string;
    match_reason: string;
  }>;
  generated_at: string;
  review: string;
  claims: Array<{ text: string; evidence_ids: string[] }>;
  papers: ReviewPaper[];
  future_directions: FutureDirection[];
  evidence: ReviewEvidence[];
  /** Local candidates, not extra evidence included in the model prompt. */
  future_work_evidence?: ReviewEvidence[];
  themes?: Array<{
    title: string;
    claim_indices: number[];
    cross_paper_claim_indices: number[];
  }>;
  graph_stats: CitationGraphResponse["stats"];
  provider: string;
  model: string | null;
  insufficient_evidence: boolean;
  warnings: string[];
}

export interface WritingSection {
  section_id: "abstract" | "introduction" | "related_work";
  title: string;
  content_markdown: string;
  evidence_ids: string[];
}

export interface VerifiedReference {
  citation_key: string;
  document_id: string;
  title: string;
  authors: string[];
  publication_year: number | null;
  venue: string | null;
  doi: string | null;
  arxiv_id: string | null;
  landing_url: string | null;
  provenance: string;
  verified_fields: string[];
  formatted_citation: string;
  metadata_evidence?: EvidenceAnchor | null;
  evidence_ids: string[];
}

export interface WritingOutlineResponse {
  proposed_title: string;
  idea: string;
  topic?: string | null;
  sections: WritingSection[];
  references: VerifiedReference[];
  claims: Array<{ text: string; evidence_ids: string[] }>;
  deferred_claims?: Array<{ text: string; evidence_ids: string[] }>;
  grounding_audit?: {
    input_claim_count: number;
    accepted_claim_count: number;
    document_claim_counts: Record<string, number>;
    rejections: Array<{ claim_index: number; evidence_ids: string[]; reasons: string[] }>;
  } | null;
  evidence: EvidenceAnchor[];
  provider: string;
  model: string | null;
  insufficient_evidence: boolean;
  warnings: string[];
}

export type CsvChartRequestType = "auto" | "line" | "bar" | "radar3d";
export type CsvChartType = Exclude<CsvChartRequestType, "auto">;
export type CsvAggregationMode = "raw" | "mean";
export type CsvErrorBarMode = "none" | "std" | "sem" | "ci95";

export interface CsvColumnSummary {
  name: string;
  kind: "numeric" | "date" | "categorical" | "empty";
  missing_count: number;
  distinct_count: number;
  numeric_count: number;
  minimum: number | null;
  maximum: number | null;
  mean: number | null;
}

export interface ScientificChart {
  chart_type: CsvChartType;
  title: string;
  categories: string[];
  x_coordinates?: number[];
  series: Array<{
    name: string;
    values: Array<number | null>;
    errors: Array<number | null>;
    sample_sizes: number[];
  }>;
  x_label: string;
  y_label: string;
  normalization: string | null;
  caption: string;
  caption_facts: string[];
  matplotlib_script: string;
  x_column: string | null;
  y_columns: string[];
  group_column: string | null;
  aggregation: CsvAggregationMode;
  error_mode: CsvErrorBarMode;
  statistics: Array<{
    name: string;
    count: number;
    mean: number | null;
    standard_deviation: number | null;
    minimum: number | null;
    maximum: number | null;
  }>;
}

export interface CsvVisualizationResponse {
  filename: string;
  sha256: string;
  encoding: string;
  delimiter: string;
  row_count: number;
  column_count: number;
  columns: CsvColumnSummary[];
  preview_rows: Array<Record<string, string | null>>;
  chart: ScientificChart;
  warnings: string[];
}

export type DiagramLayout = "left-to-right" | "top-down";
export type DiagramFormat = "mermaid" | "graphviz" | "tikz" | "matplotlib";

export interface ArchitectureDiagramResponse {
  title: string;
  layout: DiagramLayout;
  nodes: Array<{ node_id: string; label: string; x: number; y: number }>;
  edges: Array<{ source: string; target: string }>;
  canvas_width: number;
  canvas_height: number;
  scripts: Array<{
    format: DiagramFormat;
    language: string;
    filename: string;
    content: string;
  }>;
  warnings: string[];
}

export interface AcademicTranslationResponse {
  translation: string;
  source_language: "auto" | "zh" | "en";
  target_language: "zh" | "en";
  document_type: "abstract" | "paper";
  provider: string;
  model: string | null;
  source_characters: number;
  translated_characters: number;
  paragraph_count: number;
  request_count: number;
  glossary_applied: Array<{ source: string; target: string; count: number }>;
  preservation_checks: Array<{
    kind: "formula" | "code" | "citation" | "url" | "number";
    count: number;
  }>;
  warnings: string[];
}

export interface TranslationGlossary {
  id: string;
  name: string;
  source_language: "zh" | "en";
  target_language: "zh" | "en";
  terms: Array<{ source: string; target: string }>;
  term_count: number;
  created_at: string;
  updated_at: string;
}

export interface AcademicTranslationDraft {
  id: string;
  title: string;
  source_text: string;
  translated_text: string;
  source_language: "auto" | "zh" | "en";
  target_language: "zh" | "en";
  document_type: "abstract" | "paper";
  status: "draft" | "reviewed";
  glossary_id: string | null;
  provider: string | null;
  model: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface EvidenceAnchor {
  evidence_id: string;
  chunk_id: string | null;
  document_id: string;
  document_title: string | null;
  page_number: number;
  block_ids: string[];
  bbox: number[] | null;
  section: string | null;
  source_type: "text" | "abstract" | "table" | "figure" | "formula" | "reference";
  retrieval_mode: "lexical" | "vector" | "hybrid" | "reranked" | "local_context";
  recall_mode?: "lexical" | "vector" | "hybrid" | null;
  quote: string;
  score: number;
}

export interface AgentTraceStep {
  skill: string;
  status: string;
  summary: string;
  duration_ms: number;
}

export interface AgentAskResponse {
  answer: string;
  claims: Array<{ text: string; evidence_ids: string[] }>;
  evidence: EvidenceAnchor[];
  insufficient_evidence: boolean;
  provider: string;
  model: string | null;
  trace: AgentTraceStep[];
}

export type ComparisonRelation =
  | "agreement"
  | "difference"
  | "conflict"
  | "single_source"
  | "unclassified";

export interface ComparisonPaper {
  document_id: string;
  title: string;
  evidence_ids: string[];
  evidence_count: number;
  candidate_count: number;
  evidence_page_count: number;
  source_types: string[];
  coverage: "supported" | "no_evidence";
}

export interface ComparisonClaim {
  text: string;
  dimension: string;
  relation: ComparisonRelation;
  evidence_ids: string[];
  document_ids: string[];
}

export interface ComparisonMatrixCell {
  document_id: string;
  title: string;
  status: "cited" | "not_cited";
  evidence_ids: string[];
  summary: string;
}

export interface ComparisonMatrixRow {
  dimension: string;
  relation: ComparisonRelation;
  statement: string;
  cells: ComparisonMatrixCell[];
}

export interface ComparisonAudit {
  generated_claim_count: number;
  accepted_claim_count: number;
  rejected_claim_count: number;
  derived_claim_count: number;
  published_claim_citation_coverage: number;
  evidence_utilization: number;
  referenced_document_count: number;
  cross_document_claim_count: number;
  rejection_reasons: string[];
}

export interface CrossPaperComparisonResponse {
  question: string;
  answer: string;
  papers: ComparisonPaper[];
  claims: ComparisonClaim[];
  matrix: ComparisonMatrixRow[];
  evidence: EvidenceAnchor[];
  stats: {
    agreement_count: number;
    difference_count: number;
    conflict_count: number;
    single_source_count: number;
    unclassified_count: number;
    supported_document_count: number;
  };
  audit: ComparisonAudit;
  insufficient_evidence: boolean;
  provider: string;
  model: string | null;
  trace: AgentTraceStep[];
  warnings: string[];
}

export interface ConversationMessage {
  id: string;
  conversation_id: string;
  sequence: number;
  role: "user" | "assistant";
  content: string;
  claims: Array<{ text: string; evidence_ids: string[] }>;
  evidence: EvidenceAnchor[];
  trace: AgentTraceStep[];
  insufficient_evidence: boolean;
  provider: string | null;
  model: string | null;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  document_ids: string[];
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: ConversationMessage[];
}

export interface ConversationTurn {
  conversation: ConversationSummary;
  user_message: ConversationMessage;
  assistant_message: ConversationMessage;
}

export interface ConversationStreamHandlers {
  onStatus?: (payload: { phase: string; message: string }) => void;
  onStart?: (payload: {
    message_id: string;
    provider: string | null;
    model: string | null;
    insufficient_evidence: boolean;
  }) => void;
  onDelta?: (text: string) => void;
  onClaims?: (items: ConversationMessage["claims"]) => void;
  onEvidence?: (items: EvidenceAnchor[]) => void;
  onTrace?: (items: ConversationMessage["trace"]) => void;
  onDone?: (turn: ConversationTurn) => void;
}

export interface AgentStatus {
  provider: string;
  model: string | null;
  llm_configured: boolean;
  translation_configured: boolean;
  retrieval_mode: string;
  embedding_provider: string;
  embedding_model: string;
  reranker_provider: string;
  reranker_model: string | null;
  skills: string[];
}

export interface TranslationResponse {
  translation: string;
  source_language: "auto" | "zh" | "en";
  target_language: "zh" | "en";
  provider: string;
  model: string | null;
}

export interface PageTranslationSegment {
  block_id: string;
  bbox: number[] | null;
  source_text: string;
  translation: string;
}

export interface DocumentPageTranslation {
  document_id: string;
  page_number: number;
  source_language: "auto";
  target_language: "zh" | "en";
  provider: string;
  model: string | null;
  truncated: boolean;
  segments: PageTranslationSegment[];
}

export interface DocumentTranslationJob {
  document_id: string;
  source_language: "auto";
  target_language: "zh" | "en";
  provider: string;
  model: string | null;
  status: "partial" | "queued" | "processing" | "completed" | "failed";
  page_count: number;
  completed_pages: number;
  percentage: number;
  resumable: boolean;
  error: string | null;
  updated_at: string | null;
}

async function assertResponse(response: Response): Promise<Response> {
  if (response.ok) return response;
  let message = `请求失败 (${response.status})`;
  try {
    const body = (await response.json()) as { detail?: string };
    if (body.detail) message = body.detail;
  } catch {
    // Preserve the status-based fallback message.
  }
  throw new Error(message);
}

export async function listDocuments(): Promise<DocumentListResponse> {
  const response = await assertResponse(await fetch(`${API_BASE_URL}/documents`, { cache: "no-store" }));
  return response.json();
}

export async function uploadDocument(file: File): Promise<UploadResponse> {
  const form = new FormData();
  form.append("file", file);
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/documents`, { method: "POST", body: form }),
  );
  return response.json();
}

export async function searchPapers(query: string): Promise<PaperSearchResponse> {
  const params = new URLSearchParams({ q: query });
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/discovery/papers?${params}`, { cache: "no-store" }),
  );
  return response.json();
}

export async function importPaper(
  candidate: Pick<PaperCandidate, "source" | "source_id">,
): Promise<PaperImportResponse> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/discovery/import`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source: candidate.source, source_id: candidate.source_id }),
    }),
  );
  return response.json();
}

export async function listArxivSubscriptions(): Promise<ArxivSubscription[]> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/recommendations/subscriptions`, { cache: "no-store" }),
  );
  return (await response.json()).items;
}

export async function createArxivSubscription(input: {
  name: string;
  query: string;
  category?: string;
  max_results?: number;
}): Promise<ArxivSubscription> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/recommendations/subscriptions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...input, refresh_now: true }),
    }),
  );
  return response.json();
}

export async function refreshArxivSubscription(subscriptionId: string): Promise<void> {
  await assertResponse(
    await fetch(`${API_BASE_URL}/recommendations/subscriptions/${subscriptionId}/refresh`, {
      method: "POST",
    }),
  );
}

export async function deleteArxivSubscription(subscriptionId: string): Promise<void> {
  await assertResponse(
    await fetch(`${API_BASE_URL}/recommendations/subscriptions/${subscriptionId}`, {
      method: "DELETE",
    }),
  );
}

export async function listPaperRecommendations(): Promise<PaperRecommendation[]> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/recommendations?limit=30`, { cache: "no-store" }),
  );
  return (await response.json()).items;
}

export async function setRecommendationFeedback(
  recommendationId: string,
  feedback: PaperRecommendation["feedback"],
): Promise<PaperRecommendation> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/recommendations/${recommendationId}/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ feedback }),
    }),
  );
  return response.json();
}

export async function buildCitationGraph(
  documentIds: string[] = [],
): Promise<CitationGraphResponse> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/citation-graph`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ document_ids: documentIds, match_threshold: 0.72 }),
    }),
  );
  return response.json();
}

export async function generateResearchReview(
  documentIds: string[],
  generationMode: "configured" | "extractive" = "configured",
): Promise<ResearchReviewResponse> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/reviews/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        document_ids: documentIds,
        match_threshold: 0.72,
        max_evidence: 30,
        generation_mode: generationMode,
      }),
    }),
  );
  return response.json();
}

export async function generateWritingOutline(input: {
  idea: string;
  topic?: string;
  documentIds: string[];
  language?: "zh" | "en";
}): Promise<WritingOutlineResponse> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/writing/outline`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        idea: input.idea,
        topic: input.topic,
        document_ids: input.documentIds || [],
        top_k: 12,
        language: input.language || "zh",
      }),
    }),
  );
  return response.json();
}

export async function analyzeCsv(
  file: File,
  chartType: CsvChartRequestType,
  config: {
    xColumn?: string;
    yColumns?: string[];
    groupColumn?: string;
    aggregation?: CsvAggregationMode;
    errorMode?: CsvErrorBarMode;
  } = {},
): Promise<CsvVisualizationResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("chart_type", chartType);
  if (config.xColumn) form.append("x_column", config.xColumn);
  config.yColumns?.forEach((column) => form.append("y_columns", column));
  if (config.groupColumn) form.append("group_column", config.groupColumn);
  form.append("aggregation", config.aggregation ?? "raw");
  form.append("error_mode", config.errorMode ?? "none");
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/visualizations/analyze`, {
      method: "POST",
      body: form,
    }),
  );
  return response.json();
}

export async function generateArchitectureDiagram(input: {
  title: string;
  idea: string;
  layout: DiagramLayout;
}): Promise<ArchitectureDiagramResponse> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/diagrams/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...input,
        formats: ["mermaid", "graphviz", "tikz", "matplotlib"],
      }),
    }),
  );
  return response.json();
}

export async function translateAcademicText(input: {
  text: string;
  sourceLanguage: "auto" | "zh" | "en";
  targetLanguage: "zh" | "en";
  documentType: "abstract" | "paper";
  glossary: Array<{ source: string; target: string }>;
}): Promise<AcademicTranslationResponse> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/writing/translate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: input.text,
        source_language: input.sourceLanguage,
        target_language: input.targetLanguage,
        document_type: input.documentType,
        glossary: input.glossary,
      }),
    }),
  );
  return response.json();
}

export async function listTranslationGlossaries(): Promise<TranslationGlossary[]> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/writing/glossaries`, { cache: "no-store" }),
  );
  const payload = (await response.json()) as { items: TranslationGlossary[] };
  return payload.items;
}

export async function saveTranslationGlossary(input: {
  id?: string;
  name: string;
  sourceLanguage: "zh" | "en";
  targetLanguage: "zh" | "en";
  terms: Array<{ source: string; target: string }>;
}): Promise<TranslationGlossary> {
  const response = await assertResponse(
    await fetch(
      input.id
        ? `${API_BASE_URL}/writing/glossaries/${input.id}`
        : `${API_BASE_URL}/writing/glossaries`,
      {
        method: input.id ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: input.name,
          source_language: input.sourceLanguage,
          target_language: input.targetLanguage,
          terms: input.terms,
        }),
      },
    ),
  );
  return response.json();
}

export async function deleteTranslationGlossary(glossaryId: string): Promise<void> {
  await assertResponse(
    await fetch(`${API_BASE_URL}/writing/glossaries/${glossaryId}`, { method: "DELETE" }),
  );
}

export async function listTranslationDrafts(): Promise<AcademicTranslationDraft[]> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/writing/drafts`, { cache: "no-store" }),
  );
  const payload = (await response.json()) as { items: AcademicTranslationDraft[] };
  return payload.items;
}

export async function createTranslationDraft(input: {
  title: string;
  sourceText: string;
  translatedText: string;
  sourceLanguage: "auto" | "zh" | "en";
  targetLanguage: "zh" | "en";
  documentType: "abstract" | "paper";
  status: "draft" | "reviewed";
  glossaryId: string | null;
  provider: string | null;
  model: string | null;
}): Promise<AcademicTranslationDraft> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/writing/drafts`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: input.title,
        source_text: input.sourceText,
        translated_text: input.translatedText,
        source_language: input.sourceLanguage,
        target_language: input.targetLanguage,
        document_type: input.documentType,
        status: input.status,
        glossary_id: input.glossaryId,
        provider: input.provider,
        model: input.model,
      }),
    }),
  );
  return response.json();
}

export async function updateTranslationDraft(
  draftId: string,
  input: {
    title?: string;
    translatedText?: string;
    status?: "draft" | "reviewed";
  },
): Promise<AcademicTranslationDraft> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/writing/drafts/${draftId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: input.title,
        translated_text: input.translatedText,
        status: input.status,
      }),
    }),
  );
  return response.json();
}

export async function deleteTranslationDraft(draftId: string): Promise<void> {
  await assertResponse(
    await fetch(`${API_BASE_URL}/writing/drafts/${draftId}`, { method: "DELETE" }),
  );
}

export async function resolveDocumentReferences(
  documentId: string,
  limit = 12,
  selectionMode: "recommended" | "all" = "recommended",
): Promise<ReferenceResolveResponse> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/discovery/references/resolve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        document_id: documentId,
        limit,
        candidates_per_reference: 3,
        selection_mode: selectionMode,
      }),
    }),
  );
  return response.json();
}

export async function deleteDocument(documentId: string): Promise<void> {
  await assertResponse(
    await fetch(`${API_BASE_URL}/documents/${documentId}`, { method: "DELETE" }),
  );
}

export async function resolveDocumentDuplicate(
  documentId: string,
  action: DuplicateResolutionAction,
): Promise<DuplicateResolutionResponse> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/documents/${documentId}/duplicates/resolve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action }),
    }),
  );
  return response.json();
}

export async function getDocumentVersionDifference(
  documentId: string,
): Promise<DocumentVersionDifference> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/documents/${documentId}/duplicates/diff`, {
      cache: "no-store",
    }),
  );
  return response.json();
}

export async function getDocumentProgress(documentId: string): Promise<DocumentProgress> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/documents/${documentId}/progress`, { cache: "no-store" }),
  );
  return response.json();
}

export async function getDocumentOutline(documentId: string): Promise<DocumentOutlineResponse> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/documents/${documentId}/outline`, { cache: "no-store" }),
  );
  return response.json();
}

export async function getDocumentReferences(documentId: string): Promise<DocumentReferencesResponse> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/documents/${documentId}/references`, { cache: "no-store" }),
  );
  return response.json();
}

export async function getDocumentPeople(documentId: string, signal?: AbortSignal): Promise<DocumentPeople> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/documents/${documentId}/people`, { cache: "no-store", signal }),
  );
  return response.json();
}

export async function askAgent(
  question: string,
  documentIds?: string[],
): Promise<AgentAskResponse> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/agent/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, document_ids: documentIds, top_k: 6 }),
    }),
  );
  return response.json();
}

export async function comparePapers(
  question: string,
  documentIds: string[],
): Promise<CrossPaperComparisonResponse> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/agent/compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        document_ids: documentIds,
        evidence_per_document: 5,
      }),
    }),
  );
  return response.json();
}

export interface DisputeReport {
  filtered_count: number;
  scanned_chunks: Record<string, number>;
  skipped_pairs: number;
  truncated: boolean;
  semantic_status: "off" | "unavailable" | "insufficient" | "checked";
  findings: Array<{
    topic: string;
    kind: "direction" | "conditions" | "method";
    origin: "local" | "semantic";
    explanation: string;
    sides: Array<{ position: string; source: EvidenceAnchor }>;
  }>;
}

export async function scanDisputes(
  ids: string[], semantic = false, signal?: AbortSignal,
): Promise<DisputeReport> {
  const response = await assertResponse(await fetch(API_BASE_URL + "/agent/compare/disputes", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ document_ids: ids, semantic }),
    signal,
  }));
  return response.json();
}

export interface FeasibilityReport {
  preview: { evidence_ids: string[]; digest: string };
  terms: string[];
  matches: { terms: string[]; source: EvidenceAnchor }[];
  directions: {
    status: "open" | "possibly_addressed" | "confirmed_addressed" | "evidence_addressed";
    source: EvidenceAnchor;
    progress: EvidenceAnchor[];
  }[];
  contrasts: DisputeReport["findings"];
  citations: EvidenceAnchor[];
  experiment: { comparison: string; controls: string; measurement: string } | null;
  skipped_versions: string[];
  missing_text: string[];
}

export interface RelatedPaper {
  terms: string[];
  source: EvidenceAnchor;
  contrast_topic: string | null;
}

export async function findRelatedPapers(
  ids: string[], idea: string, signal: AbortSignal,
): Promise<RelatedPaper[]> {
  const response = await assertResponse(await fetch(API_BASE_URL + "/agent/compare/related", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ document_ids: ids, idea }),
    signal,
  }));
  return response.json();
}

export async function assessIdea(
  ids: string[], idea: string, signal: AbortSignal,
): Promise<FeasibilityReport> {
  const response = await assertResponse(await fetch(API_BASE_URL + "/agent/compare/feasibility", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ document_ids: ids, idea }),
    signal,
  }));
  return response.json();
}

export interface HypothesisReport {
  status: "checked" | "unavailable" | "insufficient";
  findings: {
    evidence_id: string;
    relation: "supports" | "counterexample" | "different_conditions";
    reason: string;
  }[];
  withheld: number;
  scope_excluded: number;
  missing_scope: string[];
}

export async function checkHypothesis(
  ids: string[], idea: string, hypothesis: string, digest: string, signal: AbortSignal,
): Promise<HypothesisReport> {
  const response = await assertResponse(await fetch(API_BASE_URL + "/agent/compare/hypothesis", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ document_ids: ids, idea, hypothesis, digest }),
    signal,
  }));
  return response.json();
}

export interface MeasurementReview {
  groups: {value: string; excerpt: string; conditions: Record<string, string>; source: EvidenceAnchor; condition_sources: EvidenceAnchor[]}[][];
  supplemented: boolean[];
  verdicts: {status: "comparable" | "conflict" | "insufficient"; reason: string; wording: string}[][];
}

export async function reviewMeasurements(metric: "bleu" | "parameters", ids: string[], question: string): Promise<MeasurementReview> {
  const response = await assertResponse(await fetch(`${API_BASE_URL}/agent/compare/conditions`, {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({metric, document_ids: ids, question}),
  }));
  return response.json();
}

export async function createConversation(
  documentIds: string[],
  title?: string,
): Promise<ConversationDetail> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/agent/conversations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ document_ids: documentIds, title }),
    }),
  );
  return response.json();
}

export async function listConversations(): Promise<ConversationSummary[]> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/agent/conversations`, { cache: "no-store" }),
  );
  return response.json();
}

export async function getConversation(conversationId: string): Promise<ConversationDetail> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/agent/conversations/${conversationId}`, {
      cache: "no-store",
    }),
  );
  return response.json();
}

export async function deleteConversation(conversationId: string): Promise<void> {
  await assertResponse(
    await fetch(`${API_BASE_URL}/agent/conversations/${conversationId}`, {
      method: "DELETE",
    }),
  );
}

export async function streamConversationMessage(
  conversationId: string,
  question: string,
  handlers: ConversationStreamHandlers,
): Promise<ConversationTurn> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/agent/conversations/${conversationId}/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify({ question, top_k: 6 }),
    }),
  );
  if (!response.body) throw new Error("浏览器未提供流式响应读取能力。");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let completed: ConversationTurn | null = null;

  const consume = (block: string) => {
    const lines = block.split(/\r?\n/);
    const event = lines.find((line) => line.startsWith("event: "))?.slice(7) || "message";
    const dataText = lines
      .filter((line) => line.startsWith("data: "))
      .map((line) => line.slice(6))
      .join("\n");
    if (!dataText) return;
    const data = JSON.parse(dataText);
    if (event === "status") handlers.onStatus?.(data);
    if (event === "message_start") handlers.onStart?.(data);
    if (event === "delta") handlers.onDelta?.(String(data.text || ""));
    if (event === "claims") handlers.onClaims?.(data.items || []);
    if (event === "evidence") handlers.onEvidence?.(data.items || []);
    if (event === "trace") handlers.onTrace?.(data.items || []);
    if (event === "done") {
      completed = data as ConversationTurn;
      handlers.onDone?.(completed);
    }
    if (event === "error") throw new Error(String(data.message || "问答生成失败"));
  };

  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    const blocks = buffer.split(/\r?\n\r?\n/);
    buffer = blocks.pop() || "";
    blocks.filter(Boolean).forEach(consume);
    if (done) break;
  }
  if (buffer.trim()) consume(buffer.trim());
  if (!completed) throw new Error("流式回答提前结束，未收到完成事件。");
  return completed;
}

export async function getAgentStatus(): Promise<AgentStatus> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/agent/status`, { cache: "no-store" }),
  );
  return response.json();
}

export async function translateSelection(
  sourceText: string,
  targetLanguage: "zh" | "en",
): Promise<TranslationResponse> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/agent/translate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: sourceText,
        source_language: "auto",
        target_language: targetLanguage,
      }),
    }),
  );
  return response.json();
}

export async function translateDocumentPage(
  documentId: string,
  pageNumber: number,
  targetLanguage: "zh" | "en",
): Promise<DocumentPageTranslation> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/documents/${documentId}/translations/pages/${pageNumber}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target_language: targetLanguage }),
    }),
  );
  return response.json();
}

export async function startDocumentTranslation(
  documentId: string,
  targetLanguage: "zh" | "en",
  force = false,
): Promise<DocumentTranslationJob> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/documents/${documentId}/translations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target_language: targetLanguage, force }),
    }),
  );
  return response.json();
}

export async function getDocumentTranslationStatus(
  documentId: string,
  targetLanguage: "zh" | "en",
): Promise<DocumentTranslationJob> {
  const response = await assertResponse(
    await fetch(`${API_BASE_URL}/documents/${documentId}/translations/${targetLanguage}`, {
      cache: "no-store",
    }),
  );
  return response.json();
}

export function documentTranslationExportUrl(
  documentId: string,
  targetLanguage: "zh" | "en",
  format: "markdown" | "html",
  mode: "translation" | "bilingual" = "bilingual",
): string {
  const params = new URLSearchParams({ format, mode });
  return `${API_BASE_URL}/documents/${documentId}/translations/${targetLanguage}/export?${params}`;
}

export function documentFileUrl(documentId: string, pageNumber?: number): string {
  const pageAnchor = pageNumber ? `#page=${pageNumber}` : "";
  return `${API_BASE_URL}/documents/${documentId}/file${pageAnchor}`;
}
