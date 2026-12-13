"use client";

import {
  FormEvent,
  MouseEvent as ReactMouseEvent,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { Document, Page, pdfjs } from "react-pdf";
import {
  CitationMention,
  DocumentPageTranslation,
  DocumentTranslationJob,
  DocumentOutlineNode,
  DocumentReference,
  DocumentPeople,
  PeopleSource,
  EvidenceAnchor,
  documentTranslationExportUrl,
  getDocumentOutline,
  getDocumentPeople,
  getDocumentReferences,
  getDocumentTranslationStatus,
  startDocumentTranslation,
  translateDocumentPage,
  translateSelection,
  TranslationResponse,
} from "../lib/api";
import { readableRequestError } from "../lib/requestError";
import { readingOrder, readingPosition, readingSpans, wheelTurn, type Column } from "../lib/bilingualReading";
import { bboxToPercentRect } from "../lib/pdfGeometry";
import {
  adjacentCitationLocation,
  nearestCitationLocation,
} from "../lib/readerNavigation";
import { linkifyNumericCitations, linkifyPageCitations } from "../lib/referenceMarkup";
import {
  inferTranslationTarget,
  MAX_TRANSLATION_CHARS,
} from "../lib/translation";
import DocumentPeoplePanel from "./DocumentPeoplePanel";

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url,
).toString();

interface PdfReaderProps {
  documentId: string;
  evidence?: EvidenceAnchor | null;
  fileUrl: string;
  title: string;
  initialPage?: number;
  onClose: () => void;
}

const MIN_SCALE = 0.65;
const MAX_SCALE = 2.2;
const SCALE_STEP = 0.15;

function clamp(value: number, minimum: number, maximum: number): number {
  return Math.min(Math.max(value, minimum), maximum);
}

function flattenOutline(items: DocumentOutlineNode[]): DocumentOutlineNode[] {
  return items.flatMap((item) => [item, ...flattenOutline(item.children)]);
}

interface OutlineTreeProps {
  activeBlockId?: string;
  items: DocumentOutlineNode[];
  onSelect: (item: DocumentOutlineNode) => void;
}

type SidebarTab = "outline" | "references" | "people";
type ReferenceTargetKind = "reference" | "citation";
type HighlightTarget = ReferenceTarget | {
  kind: "evidence" | "people";
  label: string;
  pageNumber: number;
  bbox: number[] | null;
  context: string;
};

interface ReferenceTarget {
  kind: ReferenceTargetKind;
  targetId: string;
  label: string;
  pageNumber: number;
  bbox: number[] | null;
  context: string;
}

interface SelectionDraft {
  text: string;
  x: number;
  y: number;
}

interface ReferencePanelProps {
  activeTarget: ReferenceTarget | null;
  items: DocumentReference[];
  mentions: CitationMention[];
  onSelectMention: (mention: CitationMention) => void;
  onSelectReference: (reference: DocumentReference) => void;
}

function ReferencePanel({
  activeTarget,
  items,
  mentions,
  onSelectMention,
  onSelectReference,
}: ReferencePanelProps) {
  return (
    <div className="pdf-reference-list">
      {items.map((reference) => {
        const locations = mentions.filter((item) => item.label === reference.label);
        const referenceActive = activeTarget?.kind === "reference"
          && activeTarget.label === reference.label;
        return (
          <article className={referenceActive ? "active" : ""} key={reference.reference_id}>
            <button
              className="pdf-reference-entry"
              onClick={() => onSelectReference(reference)}
              title={reference.text}
              type="button"
            >
              <span><strong>{reference.label.startsWith("author-year-") ? "文献" : `[${reference.label}]`}</strong><small>第 {reference.page_number} 页</small></span>
              <p>{reference.text}</p>
            </button>
            <div className="pdf-citation-locations">
              {locations.slice(0, 8).map((mention, index) => (
                <button
                  className={activeTarget?.kind === "citation"
                    && activeTarget.label === mention.label
                    && activeTarget.targetId === mention.citation_id ? "active" : ""}
                  key={mention.citation_id}
                  onClick={() => onSelectMention(mention)}
                  title={mention.context}
                  type="button"
                >
                  正文 {index + 1} · p.{mention.page_number}
                </button>
              ))}
              {locations.length === 0 && <span>正文未检测到编号标记</span>}
              {locations.length > 8 && <span>另有 {locations.length - 8} 处</span>}
            </div>
          </article>
        );
      })}
    </div>
  );
}

function OutlineTree({ activeBlockId, items, onSelect }: OutlineTreeProps) {
  return (
    <ul className="pdf-outline-list">
      {items.map((item) => (
        <li key={item.block_id}>
          <button
            aria-current={item.block_id === activeBlockId ? "location" : undefined}
            className={item.block_id === activeBlockId ? "active" : ""}
            onClick={() => onSelect(item)}
            title={item.text}
            type="button"
          >
            <span>{item.text}</span>
            <small>{item.page_number}</small>
          </button>
          {item.children.length > 0 && (
            <OutlineTree activeBlockId={activeBlockId} items={item.children} onSelect={onSelect} />
          )}
        </li>
      ))}
    </ul>
  );
}

export default function PdfReader({
  documentId,
  evidence,
  fileUrl,
  title,
  initialPage = 1,
  onClose,
}: PdfReaderProps) {
  const [numPages, setNumPages] = useState(0);
  const [pageNumber, setPageNumber] = useState(Math.max(1, initialPage));
  const [pageInput, setPageInput] = useState(String(Math.max(1, initialPage)));
  const [scale, setScale] = useState(1);
  const [outline, setOutline] = useState<DocumentOutlineNode[]>([]);
  const [outlineLoading, setOutlineLoading] = useState(true);
  const [outlineError, setOutlineError] = useState<string | null>(null);
  const [references, setReferences] = useState<DocumentReference[]>([]);
  const [mentions, setMentions] = useState<CitationMention[]>([]);
  const [citationTextItems, setCitationTextItems] = useState<{ page: number; items: string[] }>({ page: 0, items: [] });
  const textContentRequest = useRef(0);
  const [referencesLoading, setReferencesLoading] = useState(true);
  const [referencesError, setReferencesError] = useState<string | null>(null);
  const [sidebarTab, setSidebarTab] = useState<SidebarTab>("outline");
  const [people, setPeople] = useState<DocumentPeople | null>(null);
  const [peopleLoading, setPeopleLoading] = useState(false);
  const [peopleError, setPeopleError] = useState<string | null>(null);
  const [peopleRetry, setPeopleRetry] = useState(0);
  const [peopleTarget, setPeopleTarget] = useState<(HighlightTarget & { blockId: string }) | null>(null);
  const [referenceTarget, setReferenceTarget] = useState<ReferenceTarget | null>(null);
  const [citationOrigin, setCitationOrigin] = useState<ReferenceTarget | null>(null);
  const [selectionDraft, setSelectionDraft] = useState<SelectionDraft | null>(null);
  const [translation, setTranslation] = useState<TranslationResponse | null>(null);
  const [translationLoading, setTranslationLoading] = useState(false);
  const [translationError, setTranslationError] = useState<string | null>(null);
  const [bilingualOpen, setBilingualOpen] = useState(false);
  const [synchronizedScroll, setSynchronizedScroll] = useState(true);
  const [activeTranslationBlock, setActiveTranslationBlock] = useState<string | null>(null);
  const [translationFontSize, setTranslationFontSize] = useState(16);
  const [viewportWidth, setViewportWidth] = useState(0);
  const [continuousReading, setContinuousReading] = useState(false);
  const [paintedPage, setPaintedPage] = useState(0);
  const previousEnd = useRef<number | null>(null);
  const wheelTime = useRef({ last: -Infinity, turn: -Infinity });
  const syncedPositions = useRef(new WeakMap<HTMLElement, number>());
  const sourceColumnRef = useRef<Column>("left");
  const [bilingualTarget, setBilingualTarget] = useState<"zh" | "en">("zh");
  const [loadedTranslation, setPageTranslation] = useState<DocumentPageTranslation | null>(null);
  const [pageTranslationLoading, setPageTranslationLoading] = useState(false);
  const [pageTranslationError, setPageTranslationError] = useState<string | null>(null);
  const [translationJob, setTranslationJob] = useState<DocumentTranslationJob | null>(null);
  const [translationJobStarting, setTranslationJobStarting] = useState(false);
  const [outlineOpen, setOutlineOpen] = useState(
    () => typeof window === "undefined" || window.innerWidth > 760,
  );
  const [pageSize, setPageSize] = useState<{ width: number; height: number } | null>(null);
  const outlineRef = useRef<HTMLElement>(null);
  const bilingualRef = useRef<HTMLElement>(null);
  const translationCacheRef = useRef(new Map<string, DocumentPageTranslation>());
  const translationRequestRef = useRef<string | null>(null);
  const pageShellRef = useRef<HTMLDivElement>(null);
  const viewportRef = useRef<HTMLDivElement>(null);
  const highlightRef = useRef<HTMLDivElement>(null);

  const pageTranslation = loadedTranslation?.document_id === documentId
    && loadedTranslation.page_number === pageNumber && loadedTranslation.target_language === bilingualTarget
    ? loadedTranslation : null;
  const spans = useMemo(() => readingSpans(pageTranslation?.segments ?? [], pageSize?.width ?? 0),
    [pageTranslation, pageSize]);
  const orderedSegments = useMemo(() => readingOrder(pageTranslation?.segments ?? [], spans),
    [pageTranslation, spans]);
  const flatOutline = useMemo(() => flattenOutline(outline), [outline]);
  const activeOutline = useMemo(
    () => flatOutline.reduce<DocumentOutlineNode | undefined>(
      (active, item) => item.page_number <= pageNumber ? item : active,
      undefined,
    ),
    [flatOutline, pageNumber],
  );
  const referenceLabels = useMemo(
    () => new Set(references.map((reference) => reference.label)),
    [references],
  );
  const activePageTarget = useMemo<HighlightTarget | null>(() => {
    if (peopleTarget?.pageNumber === pageNumber) return peopleTarget;
    if (referenceTarget?.pageNumber === pageNumber) return referenceTarget;
    if (evidence?.page_number === pageNumber) {
      return {
        kind: "evidence",
        label: evidence.evidence_id,
        pageNumber: evidence.page_number,
        bbox: evidence.bbox,
        context: evidence.quote,
      };
    }
    return null;
  }, [evidence, pageNumber, peopleTarget, referenceTarget]);
  const highlightRect = useMemo(
    () => activePageTarget && pageSize
      ? bboxToPercentRect(activePageTarget.bbox, pageSize.width, pageSize.height)
      : null,
    [activePageTarget, pageSize],
  );
  const pageCitationMarkup = useMemo(() => citationTextItems.page === pageNumber
    ? linkifyPageCitations(citationTextItems.items,
      mentions.filter(item => item.page_number === pageNumber), referenceLabels)
    : [], [citationTextItems, pageNumber, mentions, referenceLabels]);
  const renderCitationText = useCallback(
    ({ str, itemIndex }: { str: string; itemIndex: number }) =>
      citationTextItems.items[itemIndex] === str && pageCitationMarkup[itemIndex] !== undefined
        ? pageCitationMarkup[itemIndex] : linkifyNumericCitations(str, referenceLabels),
    [citationTextItems, pageCitationMarkup, referenceLabels],
  );
  const loadPageTranslation = useCallback(async (
    targetPage: number,
    targetLanguage: "zh" | "en",
  ) => {
    const cacheKey = `${documentId}:${targetPage}:${targetLanguage}`;
    translationRequestRef.current = cacheKey;
    const cached = translationCacheRef.current.get(cacheKey);
    if (cached) {
      setPageTranslation(cached);
      setPageTranslationError(null);
      setPageTranslationLoading(false);
      return;
    }
    setPageTranslation(null);
    setPageTranslationError(null);
    setPageTranslationLoading(true);
    try {
      const result = await translateDocumentPage(documentId, targetPage, targetLanguage);
      translationCacheRef.current.set(cacheKey, result);
      if (translationRequestRef.current === cacheKey) setPageTranslation(result);
    } catch (error) {
      if (translationRequestRef.current === cacheKey) {
        setPageTranslationError(readableRequestError(error, "当前页翻译失败"));
      }
    } finally {
      if (translationRequestRef.current === cacheKey) setPageTranslationLoading(false);
    }
  }, [documentId]);

  useEffect(() => {
    if (sidebarTab !== "people") return;
    const controller = new AbortController();
    setPeople(null);
    setPeopleError(null);
    setPeopleLoading(true);
    void getDocumentPeople(documentId, controller.signal)
      .then((response) => { if (!controller.signal.aborted) setPeople(response); })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setPeopleError(readableRequestError(error, "署名信息加载失败"));
      })
      .finally(() => { if (!controller.signal.aborted) setPeopleLoading(false); });
    return () => controller.abort();
  }, [documentId, peopleRetry, sidebarTab]);

  useEffect(() => {
    setPeopleTarget(null);
    setCitationTextItems({ page: 0, items: [] });
    textContentRequest.current++;
  }, [documentId]);

  useEffect(() => {
    const evidenceReady = activePageTarget?.kind === "evidence" && paintedPage === pageNumber;
    if ((activePageTarget?.kind === "people" || evidenceReady) && highlightRect) {
      highlightRef.current?.scrollIntoView({ block: "center", inline: "nearest" });
    }
  }, [activePageTarget, highlightRect, paintedPage, pageNumber]);

  useEffect(() => {
    let active = true;
    setOutlineLoading(true);
    setOutlineError(null);
    void getDocumentOutline(documentId)
      .then((response) => {
        if (active) setOutline(response.items);
      })
      .catch((error: unknown) => {
        if (!active) return;
        setOutlineError(readableRequestError(error, "目录加载失败"));
      })
      .finally(() => {
        if (active) setOutlineLoading(false);
      });
    return () => {
      active = false;
    };
  }, [documentId]);

  useEffect(() => {
    let active = true;
    setReferencesLoading(true);
    setReferencesError(null);
    void getDocumentReferences(documentId)
      .then((response) => {
        if (!active) return;
        setReferences(response.items);
        setMentions(response.mentions);
      })
      .catch((error: unknown) => {
        if (!active) return;
        setReferencesError(readableRequestError(error, "参考文献加载失败"));
      })
      .finally(() => {
        if (active) setReferencesLoading(false);
      });
    return () => {
      active = false;
    };
  }, [documentId]);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
        return;
      }
      if (event.target instanceof HTMLInputElement) return;
      if (event.key === "ArrowLeft") {
        setPageNumber((current) => Math.max(1, current - 1));
      }
      if (event.key === "ArrowRight" && numPages) {
        setPageNumber((current) => Math.min(numPages, current + 1));
      }
    }

    const originalOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = originalOverflow;
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [numPages, onClose]);

  useEffect(() => {
    setPageInput(String(pageNumber));
    setPageSize(null);
    setPaintedPage(0);
    setSelectionDraft(null);
    setTranslation(null);
    setTranslationError(null);
    viewportRef.current?.scrollTo({ top: 0, left: 0 });
  }, [pageNumber]);

  useEffect(() => {
    outlineRef.current
      ?.querySelector<HTMLElement>('[aria-current="location"]')
      ?.scrollIntoView({ block: "nearest" });
  }, [activeOutline?.block_id]);

  useEffect(() => {
    if (bilingualOpen) void loadPageTranslation(pageNumber, bilingualTarget);
  }, [bilingualOpen, bilingualTarget, loadPageTranslation, pageNumber]);

  useEffect(() => {
    if (!bilingualOpen) return;
    let active = true;
    void getDocumentTranslationStatus(documentId, bilingualTarget)
      .then((status) => {
        if (active) setTranslationJob(status);
      })
      .catch(() => {
        if (active) setTranslationJob(null);
      });
    return () => {
      active = false;
    };
  }, [bilingualOpen, bilingualTarget, documentId]);

  useEffect(() => {
    if (!translationJob || !["queued", "processing"].includes(translationJob.status)) return;
    let active = true;
    const timer = window.setInterval(() => {
      void getDocumentTranslationStatus(documentId, bilingualTarget)
        .then((status) => {
          if (!active) return;
          setTranslationJob(status);
          const cacheKey = `${documentId}:${pageNumber}:${bilingualTarget}`;
          if (
            status.completed_pages >= pageNumber
            && !translationCacheRef.current.has(cacheKey)
          ) {
            void loadPageTranslation(pageNumber, bilingualTarget);
          }
        })
        .catch(() => undefined);
    }, 2500);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [
    bilingualTarget,
    documentId,
    loadPageTranslation,
    pageNumber,
    translationJob?.status,
  ]);

  useEffect(() => {
    const viewport = viewportRef.current;
    if (!viewport) return;
    const measure = () => setViewportWidth(viewport.clientWidth);
    const observer = new ResizeObserver(measure);
    observer.observe(viewport);
    const settled = window.setTimeout(measure, 300);
    return () => { observer.disconnect(); window.clearTimeout(settled); };
  }, [bilingualOpen, outlineOpen]);

  useEffect(() => {
    setActiveTranslationBlock(null);
    sourceColumnRef.current = "left";
    if (previousEnd.current !== pageNumber) previousEnd.current = null;
    bilingualRef.current?.scrollTo({ top: 0 });
  }, [documentId, pageNumber, bilingualTarget]);

  useEffect(() => {
    if (!bilingualOpen) previousEnd.current = null;
    if (previousEnd.current !== pageNumber || paintedPage !== pageNumber || !pageTranslation) return;
    const source = viewportRef.current;
    const target = bilingualRef.current;
    const shell = pageShellRef.current;
    const text = target?.querySelector(".pdf-bilingual-segments");
    if (!source || !target || !shell || !text) return;
    const last = spans.find(item => item.id === orderedSegments.at(-1)?.block_id);
    sourceColumnRef.current = last?.column ?? "right";
    setActiveTranslationBlock(last?.id ?? null);
    // Loading fonts and fitting the canvas can reflow either pane after paint.
    // Keep the end anchored only until the reader takes control.
    const observer = new ResizeObserver(() => {
      scrollToPosition(source, source.scrollHeight);
      scrollToPosition(target, target.scrollHeight);
    });
    observer.observe(shell);
    observer.observe(text);
    const stop = () => {
      observer.disconnect();
      if (previousEnd.current === pageNumber) previousEnd.current = null;
    };
    const events = ["pointerdown", "keydown", "wheel", "touchstart"];
    for (const event of events) window.addEventListener(event, stop, { capture: true, passive: true });
    return () => {
      observer.disconnect();
      for (const event of events) window.removeEventListener(event, stop, true);
    };
  }, [bilingualOpen, pageNumber, paintedPage, pageTranslation, spans, orderedSegments]);

  function scrollToPosition(pane: HTMLElement, top: number) {
    pane.scrollTop = top;
    // Ignore only the scroll we initiated. A new user gesture wins immediately.
    syncedPositions.current.set(pane, pane.scrollTop);
  }

  function focusTranslation(blockId: string, origin: "pdf" | "translation", manual = false, progress = 0) {
    const segment = pageTranslation?.segments.find(item => item.block_id === blockId);
    const source = viewportRef.current;
    const target = bilingualRef.current;
    const shell = pageShellRef.current;
    if (!segment || !source || !target || !shell || !pageSize) return;
    setActiveTranslationBlock(blockId);
    const column = spans.find(item => item.id === blockId)?.column;
    if (column) sourceColumnRef.current = column;
    if (origin === "translation" && segment.bbox) {
      const rect = shell.getBoundingClientRect();
      const viewport = source.getBoundingClientRect();
      const [, top, , bottom] = segment.bbox;
      scrollToPosition(source, source.scrollTop + rect.top - viewport.top
        + (top + progress * (bottom - top)) / pageSize.height * rect.height - 60);
      source.scrollLeft += rect.left - viewport.left + segment.bbox[0] / pageSize.width * rect.width - 24;
    }
    if (origin === "pdf" || manual) {
      const article = Array.from(target.querySelectorAll<HTMLElement>("[data-block-id]"))
        .find(item => item.dataset.blockId === blockId);
      const rect = article?.querySelector("p")?.getBoundingClientRect();
      if (rect) scrollToPosition(target, target.scrollTop + rect.top + progress * rect.height
        - target.getBoundingClientRect().top - 110);
    }
  }

  useEffect(() => {
    const source = viewportRef.current;
    const target = bilingualRef.current;
    const shell = pageShellRef.current;
    if (!bilingualOpen || !synchronizedScroll || !source || !target || !shell || !pageSize
      || paintedPage !== pageNumber || !pageTranslation) return;
    const synced = (pane: HTMLElement) => {
      const expected = syncedPositions.current.get(pane);
      syncedPositions.current.delete(pane);
      return previousEnd.current !== null
        || (expected !== undefined && Math.abs(expected - pane.scrollTop) < 1);
    };
    const selectColumn = (event: PointerEvent | WheelEvent) => {
      const rect = shell.getBoundingClientRect();
      const x = (event.clientX - rect.left) / rect.width;
      if (x > .04 && x < .47) sourceColumnRef.current = "left";
      if (x > .53 && x < .96) sourceColumnRef.current = "right";
    };
    const fromPdf = () => {
      if (synced(source)) return;
      const rect = shell.getBoundingClientRect();
      const y = (source.getBoundingClientRect().top + 60 - rect.top) / rect.height * pageSize.height;
      const match = readingPosition(spans, y, sourceColumnRef.current);
      if (match) focusTranslation(match.id, "pdf", false, match.progress);
    };
    const articles = Array.from(target.querySelectorAll<HTMLElement>("[data-block-id]"));
    const fromTranslation = () => {
      if (synced(target)) return;
      const translated = articles.map(article => {
        const { top, bottom } = article.querySelector("p")!.getBoundingClientRect();
        return { id: article.dataset.blockId!, top, bottom };
      });
      const match = readingPosition(translated, target.getBoundingClientRect().top + 110);
      if (match) focusTranslation(match.id, "translation", false, match.progress);
    };
    source.addEventListener("pointermove", selectColumn);
    source.addEventListener("wheel", selectColumn, { passive: true });
    source.addEventListener("scroll", fromPdf, { passive: true });
    target.addEventListener("scroll", fromTranslation, { passive: true });
    return () => {
      source.removeEventListener("pointermove", selectColumn);
      source.removeEventListener("wheel", selectColumn);
      source.removeEventListener("scroll", fromPdf);
      target.removeEventListener("scroll", fromTranslation);
    };
  }, [bilingualOpen, pageTranslation, synchronizedScroll, pageSize, spans, paintedPage, pageNumber]);

  useEffect(() => {
    const source = viewportRef.current;
    const target = bilingualRef.current;
    if (!bilingualOpen || !continuousReading || !source || !target) return;
    const turn = (event: WheelEvent) => {
      if (event.ctrlKey || event.shiftKey || Math.abs(event.deltaX) >= Math.abs(event.deltaY)
        || (event.target instanceof Element && event.target.closest("select, input"))) return;
      const pane = event.currentTarget as HTMLElement;
      const now = performance.now();
      const times = wheelTime.current;
      const direction = wheelTurn({ top: pane.scrollTop, max: pane.scrollHeight - pane.clientHeight,
        delta: event.deltaY, idleMs: now - times.last, sinceTurnMs: now - times.turn });
      times.last = now;
      const next = pageNumber + direction;
      if (!direction || !pageTranslation || paintedPage !== pageNumber || next < 1 || next > numPages) return;
      // Don't let the same wheel event scroll the freshly mounted page.
      event.preventDefault();
      times.turn = now;
      previousEnd.current = direction < 0 ? next : null;
      setPageNumber(next);
    };
    source.addEventListener("wheel", turn, { passive: false });
    target.addEventListener("wheel", turn, { passive: false });
    return () => {
      source.removeEventListener("wheel", turn);
      target.removeEventListener("wheel", turn);
    };
  }, [bilingualOpen, continuousReading, pageNumber, numPages, pageTranslation, paintedPage]);

  function goToPage(target: number) {
    const roundedTarget = Math.max(1, Math.round(target));
    const finalPage = numPages ? Math.min(roundedTarget, numPages) : roundedTarget;
    setPageNumber(finalPage);
    setPageInput(String(finalPage));
  }

  function submitPage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const target = Number(pageInput);
    if (Number.isFinite(target)) goToPage(target);
    else setPageInput(String(pageNumber));
  }

  function selectOutline(item: DocumentOutlineNode) {
    goToPage(item.page_number);
    if (window.innerWidth <= 760) setOutlineOpen(false);
  }

  function showReferenceTarget(target: ReferenceTarget) {
    setPeopleTarget(null);
    setReferenceTarget(target);
    setSidebarTab("references");
    goToPage(target.pageNumber);
    if (window.innerWidth <= 760) setOutlineOpen(false);
  }

  function selectPeopleSource(source: PeopleSource, label: string) {
    setReferenceTarget(null);
    setCitationOrigin(null);
    setPeopleTarget({
      kind: "people", label, blockId: source.block_id,
      pageNumber: source.page_number, bbox: source.bbox, context: source.text,
    });
    goToPage(source.page_number);
    if (window.innerWidth <= 760) setOutlineOpen(false);
  }

  function selectReference(reference: DocumentReference, origin?: ReferenceTarget) {
    setCitationOrigin((current) => origin ?? (
      current?.label === reference.label ? current : null
    ));
    showReferenceTarget({
      kind: "reference",
      targetId: reference.reference_id,
      label: reference.label,
      pageNumber: reference.page_number,
      bbox: reference.bbox,
      context: reference.text,
    });
  }

  function selectMention(mention: CitationMention) {
    showReferenceTarget({
      kind: "citation",
      targetId: mention.citation_id,
      label: mention.label,
      pageNumber: mention.page_number,
      bbox: mention.bbox,
      context: mention.context,
    });
  }

  function handlePageClick(event: ReactMouseEvent<HTMLDivElement>) {
    if (!(event.target instanceof Element)) return;
    // Native PDF link annotations sit above the text layer. Resolve the marked
    // text underneath before PDF.js handles that link, so the return origin is kept.
    const marker = event.target.closest<HTMLElement>("[data-reference-label]")
      || document.elementsFromPoint(event.clientX, event.clientY)
        .map(element => element.closest<HTMLElement>("[data-reference-label]"))
        .find(element => element && pageShellRef.current?.contains(element));
    const label = marker?.dataset.referenceLabel;
    if (!label) {
      const rect = pageShellRef.current?.getBoundingClientRect();
      if (bilingualOpen && rect && pageSize && !window.getSelection()?.toString()) {
        const x = (event.clientX - rect.left) / rect.width * pageSize.width;
        const y = (event.clientY - rect.top) / rect.height * pageSize.height;
        const segment = pageTranslation?.segments.find(item => item.bbox
          && x >= item.bbox[0] && x <= item.bbox[2] && y >= item.bbox[1] && y <= item.bbox[3]);
        if (segment) {
          const [, top, , bottom] = segment.bbox!;
          focusTranslation(segment.block_id, "pdf", false, bottom > top ? (y - top) / (bottom - top) : 0);
        }
      }
      return;
    }
    const reference = references.find((item) => item.label === label);
    if (!reference) return;
    event.preventDefault();
    event.stopPropagation();
    const shell = pageShellRef.current;
    const shellRect = shell?.getBoundingClientRect();
    const pagePoint = shellRect && pageSize ? {
      x: (event.clientX - shellRect.left) / shellRect.width * pageSize.width,
      y: (event.clientY - shellRect.top) / shellRect.height * pageSize.height,
    } : undefined;
    const mention = nearestCitationLocation(mentions, label, pageNumber, pagePoint);
    const origin = mention ? {
      kind: "citation" as const,
      targetId: mention.citation_id,
      label: mention.label,
      pageNumber: mention.page_number,
      bbox: mention.bbox,
      context: mention.context,
    } : undefined;
    selectReference(reference, origin);
  }

  function cycleCitation(direction: -1 | 1) {
    if (!referenceTarget) return;
    const currentId = referenceTarget.kind === "citation"
      ? referenceTarget.targetId
      : citationOrigin?.label === referenceTarget.label
        ? citationOrigin.targetId
        : null;
    const mention = adjacentCitationLocation(
      mentions,
      referenceTarget.label,
      currentId,
      direction,
    );
    if (mention) selectMention(mention);
  }

  function returnToCitationOrigin() {
    if (!citationOrigin) return;
    showReferenceTarget(citationOrigin);
  }

  function captureTextSelection() {
    const selection = window.getSelection();
    if (!selection || selection.isCollapsed || selection.rangeCount === 0) return;
    const range = selection.getRangeAt(0);
    if (!pageShellRef.current?.contains(range.commonAncestorContainer)) return;
    const text = selection.toString().trim();
    if (text.length < 2) return;
    const rect = range.getBoundingClientRect();
    setSelectionDraft({
      text: text.slice(0, MAX_TRANSLATION_CHARS),
      x: clamp(rect.left, 16, window.innerWidth - 150),
      y: Math.max(16, rect.top - 44),
    });
    setTranslation(null);
    setTranslationError(null);
  }

  async function translateSelectedText() {
    if (!selectionDraft || translationLoading) return;
    const targetLanguage = inferTranslationTarget(selectionDraft.text);
    setTranslationLoading(true);
    setTranslation(null);
    setTranslationError(null);
    try {
      setTranslation(await translateSelection(selectionDraft.text, targetLanguage));
    } catch (error) {
      setTranslationError(readableRequestError(error, "翻译请求失败"));
    } finally {
      setTranslationLoading(false);
    }
  }

  function closeTranslation() {
    setSelectionDraft(null);
    setTranslation(null);
    setTranslationError(null);
    window.getSelection()?.removeAllRanges();
  }

  function toggleBilingualReader() {
    if (!bilingualOpen) { setOutlineOpen(false); setScale(1); }
    setBilingualOpen((current) => !current);
  }

  function changeBilingualTarget(targetLanguage: "zh" | "en") {
    setBilingualTarget(targetLanguage);
    setTranslationJob(null);
    setBilingualOpen(true);
  }

  async function startWholeDocumentTranslation() {
    if (translationJobStarting) return;
    setTranslationJobStarting(true);
    setPageTranslationError(null);
    try {
      const status = await startDocumentTranslation(documentId, bilingualTarget);
      setTranslationJob(status);
    } catch (error) {
      setPageTranslationError(readableRequestError(error, "整篇翻译任务创建失败"));
    } finally {
      setTranslationJobStarting(false);
    }
  }

  return (
    <div className="pdf-reader-backdrop" role="presentation" onMouseDown={onClose}>
      <section
        aria-label={`阅读 ${title}`}
        aria-modal="true"
        className="pdf-reader"
        role="dialog"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header className="pdf-reader-header">
          <div>
            <span className="pdf-reader-kicker">PDF 阅读器</span>
            <h2 title={title}>{title}</h2>
          </div>
          <div className="pdf-reader-controls" aria-label="PDF 阅读控制">
            <button
              aria-controls="pdf-document-outline"
              aria-label="文档导航"
              aria-expanded={outlineOpen}
              className={`pdf-outline-toggle ${outlineOpen ? "active" : ""}`}
              onClick={() => setOutlineOpen((current) => !current)}
              type="button"
            >
              ☰ <span>导航</span>
            </button>
            <button
              aria-pressed={bilingualOpen}
              className={`pdf-bilingual-toggle ${bilingualOpen ? "active" : ""}`}
              onClick={toggleBilingualReader}
              title="按当前页生成段落对齐译文"
              type="button"
            >
              中英
            </button>
            <span className="pdf-control-divider" />
            <button
              aria-label="上一页"
              disabled={pageNumber <= 1}
              onClick={() => goToPage(pageNumber - 1)}
              type="button"
            >
              ←
            </button>
            <form className="pdf-page-form" onSubmit={submitPage}>
              <label htmlFor="pdf-page-number">页码</label>
              <input
                id="pdf-page-number"
                inputMode="numeric"
                min="1"
                max={numPages || undefined}
                onChange={(event) => setPageInput(event.target.value)}
                value={pageInput}
              />
              <span>/ {numPages || "…"}</span>
            </form>
            <button
              aria-label="下一页"
              disabled={!numPages || pageNumber >= numPages}
              onClick={() => goToPage(pageNumber + 1)}
              type="button"
            >
              →
            </button>
            <span className="pdf-control-divider" />
            <button
              aria-label="缩小"
              disabled={scale <= MIN_SCALE}
              onClick={() => setScale((current) => clamp(current - SCALE_STEP, MIN_SCALE, MAX_SCALE))}
              type="button"
            >
              −
            </button>
            <output aria-label="当前缩放比例">{Math.round(scale * 100)}%</output>
            <button
              aria-label="放大"
              disabled={scale >= MAX_SCALE}
              onClick={() => setScale((current) => clamp(current + SCALE_STEP, MIN_SCALE, MAX_SCALE))}
              type="button"
            >
              +
            </button>
            <button className="pdf-reader-close" aria-label="关闭阅读器" onClick={onClose} type="button">
              ×
            </button>
          </div>
        </header>

        <div className={`pdf-reader-body ${outlineOpen ? "" : "outline-collapsed"} ${bilingualOpen ? "bilingual-open" : ""}`}>
          <aside className="pdf-outline" id="pdf-document-outline" ref={outlineRef}>
            <div className="pdf-sidebar-tabs" role="tablist" aria-label="文档导航类型">
              <button
                aria-selected={sidebarTab === "outline"}
                className={sidebarTab === "outline" ? "active" : ""}
                onClick={() => setSidebarTab("outline")}
                role="tab"
                type="button"
              >
                目录 <span>{flatOutline.length}</span>
              </button>
              <button
                aria-selected={sidebarTab === "references"}
                className={sidebarTab === "references" ? "active" : ""}
                onClick={() => setSidebarTab("references")}
                role="tab"
                type="button"
              >
                引用 <span>{references.length}</span>
              </button>
              <button
                aria-selected={sidebarTab === "people"}
                className={sidebarTab === "people" ? "active" : ""}
                onClick={() => setSidebarTab("people")}
                role="tab"
                type="button"
              >
                署名与贡献
              </button>
            </div>
            {sidebarTab === "outline" ? (
              <>
                <div className="pdf-outline-heading">
                  <div><span>页面结构</span><strong>文档目录</strong></div>
                  <small>{flatOutline.length} 个标题</small>
                </div>
                {outlineLoading && <div className="pdf-outline-message">正在读取标题树…</div>}
                {outlineError && <div className="pdf-outline-message error">{outlineError}</div>}
                {!outlineLoading && !outlineError && outline.length === 0 && (
                  <div className="pdf-outline-message">这篇文献暂未解析出标题。</div>
                )}
                {outline.length > 0 && (
                  <nav aria-label="论文标题导航">
                    <OutlineTree
                      activeBlockId={activeOutline?.block_id}
                      items={outline}
                      onSelect={selectOutline}
                    />
                  </nav>
                )}
              </>
            ) : sidebarTab === "people" ? (
              <>
                {peopleLoading && <div className="pdf-outline-message" role="status">正在读取署名信息…</div>}
                {peopleError && (
                  <div className="pdf-outline-message error" role="alert">
                    {peopleError} <button onClick={() => setPeopleRetry((n) => n + 1)} type="button">重试</button>
                  </div>
                )}
                {people?.document_id === documentId && !peopleLoading && !peopleError && (
                  <DocumentPeoplePanel data={people} activeBlockId={peopleTarget?.blockId} onSelectSource={selectPeopleSource} />
                )}
              </>
            ) : (
              <>
                <div className="pdf-outline-heading">
                  <div><span>引用位置</span><strong>参考文献</strong></div>
                  <small>{mentions.length} 处正文引用</small>
                </div>
                {referencesLoading && <div className="pdf-outline-message">正在建立引用链接…</div>}
                {referencesError && <div className="pdf-outline-message error">{referencesError}</div>}
                {!referencesLoading && !referencesError && references.length === 0 && (
                  <div className="pdf-outline-message">这篇文献暂未解析出编号参考文献。</div>
                )}
                {references.length > 0 && (
                  <ReferencePanel
                    activeTarget={referenceTarget}
                    items={references}
                    mentions={mentions}
                    onSelectMention={selectMention}
                    onSelectReference={selectReference}
                  />
                )}
              </>
            )}
          </aside>
          <div className="pdf-reader-viewport" ref={viewportRef}>
            <Document
              error={<div className="pdf-reader-state error">PDF 加载失败，请确认后端服务可用。</div>}
              file={fileUrl}
              loading={<div className="pdf-reader-state">正在加载 PDF…</div>}
              noData={<div className="pdf-reader-state">没有可读取的 PDF 文件。</div>}
              onLoadSuccess={({ numPages: loadedPages }) => {
                const targetPage = clamp(initialPage, 1, loadedPages);
                setNumPages(loadedPages);
                setPageNumber(targetPage);
                setPageInput(String(targetPage));
              }}
            >
              <div
                className="pdf-page-shell"
                onClickCapture={handlePageClick}
                onMouseUp={captureTextSelection}
                ref={pageShellRef}
              >
                <Page
                  customTextRenderer={renderCitationText}
                  loading={<div className="pdf-page-loading">正在渲染第 {pageNumber} 页…</div>}
                  onLoadSuccess={(page) => {
                    setPageSize({ width: page.originalWidth, height: page.originalHeight });
                    const request = ++textContentRequest.current;
                    void page.getTextContent().then(content => {
                      if (request !== textContentRequest.current) return;
                      setCitationTextItems({ page: page.pageNumber,
                        items: content.items.map(item => "str" in item ? item.str : "") });
                    }).catch(() => {
                      if (request === textContentRequest.current) setCitationTextItems({ page: 0, items: [] });
                    });
                  }}
                  pageNumber={pageNumber}
                  onRenderSuccess={() => setPaintedPage(pageNumber)}
                  renderAnnotationLayer
                  renderTextLayer
                  width={bilingualOpen && viewportWidth ? Math.max(240, viewportWidth - 48) : undefined}
                  scale={scale}
                />
                {bilingualOpen && pageSize && pageTranslation?.segments.filter(item => item.block_id === activeTranslationBlock && item.bbox).map(item => {
                  const rect = bboxToPercentRect(item.bbox, pageSize.width, pageSize.height);
                  return rect && <div key={item.block_id} className="pdf-translation-highlight" aria-label="当前译文对应原文"
                    style={{ left: `${rect.left}%`, top: `${rect.top}%`, width: `${rect.width}%`, height: `${rect.height}%` }} />;
                })}
                {highlightRect && (
                  <div
                    aria-label={`${activePageTarget?.kind === "people" ? "署名与贡献" : activePageTarget?.kind === "evidence" ? "证据" : "引用"} ${activePageTarget?.label} 的原文位置`}
                    ref={highlightRef}
                    className={`pdf-evidence-highlight ${activePageTarget?.kind ?? ""}`}
                    style={{
                      left: `${highlightRect.left}%`,
                      top: `${highlightRect.top}%`,
                      width: `${highlightRect.width}%`,
                      height: `${highlightRect.height}%`,
                    }}
                    title={activePageTarget?.context}
                  >
                    <span>{["evidence", "people"].includes(activePageTarget?.kind ?? "")
                      ? activePageTarget?.label
                      : activePageTarget?.label.startsWith("author-year-")
                        ? "引用" : `[${activePageTarget?.label}]`}</span>
                  </div>
                )}
              </div>
            </Document>
          </div>
          <aside className="pdf-bilingual-pane" ref={bilingualRef}>
            <header>
              <div>
                <span>对照阅读</span>
                <strong>第 {pageNumber} 页译文</strong>
              </div>
              <div className="pdf-bilingual-actions">
                <button
                  className="pdf-translate-all"
                  disabled={translationJobStarting || ["queued", "processing", "completed"].includes(translationJob?.status ?? "")}
                  onClick={() => void startWholeDocumentTranslation()}
                  title="后台逐页翻译，失败后可从已完成页面继续"
                  type="button"
                >{translationJobStarting
                    ? "创建中"
                    : translationJob?.status === "failed"
                      ? "继续"
                      : translationJob?.status === "completed"
                        ? "完成"
                        : "整篇"}</button>
                <button
                  className={bilingualTarget === "zh" ? "active" : ""}
                  onClick={() => changeBilingualTarget("zh")}
                  type="button"
                >中</button>
                <button
                  className={bilingualTarget === "en" ? "active" : ""}
                  onClick={() => changeBilingualTarget("en")}
                  type="button"
                >EN</button>
                <button
                  aria-pressed={synchronizedScroll}
                  className={synchronizedScroll ? "active" : ""}
                  onClick={() => setSynchronizedScroll((current) => !current)}
                  title={synchronizedScroll ? "关闭双向同步滚动" : "开启双向同步滚动"}
                  type="button"
                >联动</button>
                <button aria-label="关闭双语对照" onClick={() => setBilingualOpen(false)} type="button">×</button>
              </div>
            </header>
            <div className="pdf-reading-preferences">
              <label>译文字号 <select aria-label="译文字号" value={translationFontSize} onChange={event => setTranslationFontSize(Number(event.target.value))}>
                {[14, 16, 18, 20].map(size => <option key={size} value={size}>{size}</option>)}
              </select></label>
              <label title="滚到页首或页尾，停顿后再滚动可翻页。未翻译的页面将请求翻译。">
                <input type="checkbox" checked={continuousReading}
                  onChange={event => setContinuousReading(event.target.checked)} /> 滚轮连翻
              </label>
              <span>{continuousReading ? "页边停顿后再滚动，将翻页并加载译文" : "点击段落可核对原文"}</span>
            </div>
            {translationJob && (
              <div className={`pdf-translation-job ${translationJob.status}`}>
                <div>
                  <span>{translationJob.status === "completed"
                    ? "整篇翻译已完成"
                    : translationJob.status === "failed"
                      ? "任务已暂停，可继续"
                      : translationJob.status === "partial"
                        ? "已有页级缓存"
                        : "整篇翻译处理中"}</span>
                  <strong>{translationJob.completed_pages}/{translationJob.page_count} 页</strong>
                </div>
                <progress max="100" value={translationJob.percentage} />
                {translationJob.status === "completed" && (
                  <div className="pdf-translation-exports">
                    <span>双语全文导出</span>
                    <a
                      download
                      href={documentTranslationExportUrl(documentId, bilingualTarget, "markdown")}
                    >Markdown</a>
                    <a
                      download
                      href={documentTranslationExportUrl(documentId, bilingualTarget, "html")}
                    >HTML</a>
                  </div>
                )}
                {translationJob.error && <small>{translationJob.error}</small>}
              </div>
            )}
            {pageTranslationLoading && (
              <div className="pdf-bilingual-state">正在按段落翻译当前页…</div>
            )}
            {pageTranslationError && (
              <div className="pdf-bilingual-state error">{pageTranslationError}</div>
            )}
            {pageTranslation && (
              <div className="pdf-bilingual-segments" style={{ fontSize: translationFontSize }}>
                {orderedSegments.map((segment, index) => (
                  <article data-block-id={segment.block_id} key={segment.block_id} className={activeTranslationBlock === segment.block_id ? "active" : ""}>
                    <button type="button" className="pdf-locate-translation" disabled={!segment.bbox}
                      onClick={() => focusTranslation(segment.block_id, "translation", true)}>段落 {index + 1} · {segment.bbox ? "定位原文" : "暂无坐标"}</button>
                    <p>{segment.translation}</p>
                    <details>
                      <summary>查看原文</summary>
                      <blockquote>{segment.source_text}</blockquote>
                    </details>
                  </article>
                ))}
                {pageTranslation.truncated && (
                  <div className="pdf-bilingual-warning">当前页文本超过单次翻译上限，仅显示已处理段落。</div>
                )}
                <footer>{pageTranslation.model || pageTranslation.provider} · {synchronizedScroll
                  ? "双向滚动联动已开启"
                  : "双向滚动联动已暂停"}</footer>
              </div>
            )}
          </aside>
        </div>

        {selectionDraft && !translationLoading && !translation && !translationError && (
          <button
            className="pdf-translate-action"
            onClick={() => void translateSelectedText()}
            onMouseDown={(event) => event.preventDefault()}
            style={{ left: selectionDraft.x, top: selectionDraft.y }}
            type="button"
          >
            译为 {inferTranslationTarget(selectionDraft.text) === "en" ? "English" : "中文"}
          </button>
        )}
        {selectionDraft && (translationLoading || translation || translationError) && (
          <aside className="pdf-translation-panel" aria-live="polite">
            <header>
              <div><span>学术翻译</span><strong>选区翻译</strong></div>
              <button aria-label="关闭翻译" onClick={closeTranslation} type="button">×</button>
            </header>
            <blockquote>{selectionDraft.text}</blockquote>
            {translationLoading && <p className="pdf-translation-state">正在保持术语和公式格式进行翻译…</p>}
            {translationError && <p className="pdf-translation-state error">{translationError}</p>}
            {translation && (
              <div className="pdf-translation-result">
                <p>{translation.translation}</p>
                <small>{translation.model || translation.provider} · {translation.target_language === "zh" ? "译为中文" : "Translated to English"}</small>
              </div>
            )}
          </aside>
        )}

        <footer className="pdf-reader-footer">
          <div className="pdf-reader-location">
            {activePageTarget ? (
              <>
                <strong className={activePageTarget.kind}>{["evidence", "people"].includes(activePageTarget.kind)
                  ? activePageTarget.label
                  : activePageTarget.label.startsWith("author-year-")
                    ? "引用" : `[${activePageTarget.label}]`}</strong>
                <span className="pdf-evidence-status">{highlightRect
                  ? activePageTarget.kind === "people"
                    ? "已定位署名与贡献原文"
                    : activePageTarget.kind === "evidence"
                    ? "已高亮原文证据"
                    : activePageTarget.kind === "reference"
                      ? "已定位参考文献条目"
                      : "已定位正文引用"
                  : "已定位目标页，暂无可用坐标"}</span>
              </>
            ) : (
              <span className="pdf-reader-section" title={activeOutline?.text}>
                {activeOutline ? `当前章节：${activeOutline.text}` : "拖拽选中文字可翻译 · 方向键翻页 · Esc 关闭"}
              </span>
            )}
          </div>
          <div className="pdf-reader-footer-actions">
            {referenceTarget && mentions.some((item) => item.label === referenceTarget.label) && (
              <>
                {referenceTarget.kind === "reference"
                  && citationOrigin?.label === referenceTarget.label && (
                    <button onClick={returnToCitationOrigin} type="button">
                      {referenceTarget.label.startsWith("author-year-")
                        ? "返回正文" : `返回正文 [${referenceTarget.label}]`}
                    </button>
                  )}
                <button onClick={() => cycleCitation(-1)} type="button">上一处引用</button>
                <button onClick={() => cycleCitation(1)} type="button">下一处引用</button>
              </>
            )}
            {evidence && evidence.page_number !== pageNumber && (
              <button onClick={() => goToPage(evidence.page_number)} type="button">
                返回证据 {evidence.evidence_id}
              </button>
            )}
            <a href={`${fileUrl}#page=${pageNumber}`} rel="noreferrer" target="_blank">
              在浏览器新标签打开 ↗
            </a>
          </div>
        </footer>
      </section>
    </div>
  );
}
