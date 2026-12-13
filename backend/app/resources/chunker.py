import re
from dataclasses import dataclass
from typing import List, Optional, Tuple
from pypdf import PdfReader


@dataclass
class ChunkData:
    chunk_index: int
    page_number: Optional[int]
    content: str
    token_estimate: int


def extract_pages(file_path: str, content_type: str = "") -> List[Tuple[Optional[int], str]]:
    """
    Extract text grouped by 1-based page number for PDFs, or a single (None, text) entry for plain text.
    Falls back to UTF-8 text reading if a .pdf file is actually plain text (e.g. test fixtures).
    """
    is_pdf = content_type == "application/pdf" or file_path.lower().endswith(".pdf")
    if is_pdf:
        try:
            reader = PdfReader(file_path)
            pages: List[Tuple[Optional[int], str]] = []
            for idx, page in enumerate(reader.pages, start=1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    pages.append((idx, txt))
            if pages:
                return pages
        except Exception:
            pass

    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read().strip()
    return [(None, text)] if text else []


def _split_sentences(text: str) -> List[str]:
    """Split text into sentences while preserving paragraph boundaries."""
    cleaned = re.sub(r"\r\n?", "\n", text)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
    sentences: List[str] = []
    for para in paragraphs:
        # Collapse single line breaks inside a PDF paragraph into spaces
        normalized_para = re.sub(r"\n+", " ", para).strip()
        parts = re.split(r"(?<=[.!?])\s+", normalized_para)
        for part in parts:
            part = part.strip()
            if part:
                sentences.append(part)
    return sentences


def _hard_split(text: str, target_chars: int, overlap_chars: int) -> List[str]:
    step = max(1, target_chars - overlap_chars)
    pieces: List[str] = []
    start = 0
    while start < len(text):
        piece = text[start : start + target_chars].strip()
        if piece:
            pieces.append(piece)
        start += step
    return pieces


def chunk_pages(
    pages: List[Tuple[Optional[int], str]],
    target_chars: int = 900,
    overlap_chars: int = 160,
) -> List[ChunkData]:
    """
    Sentence-aware chunker tuned to ~850-900 characters per chunk with overlap,
    preserving the starting page number of each chunk.
    """
    chunks: List[ChunkData] = []
    chunk_index = 0

    for page_num, page_text in pages:
        sentences = _split_sentences(page_text)
        if not sentences:
            continue

        current_sents: List[str] = []
        current_len = 0

        for sent in sentences:
            if len(sent) > target_chars:
                if current_sents:
                    content = " ".join(current_sents).strip()
                    chunks.append(
                        ChunkData(
                            chunk_index=chunk_index,
                            page_number=page_num,
                            content=content,
                            token_estimate=max(1, len(content) // 4),
                        )
                    )
                    chunk_index += 1
                    current_sents = []
                    current_len = 0
                for piece in _hard_split(sent, target_chars, overlap_chars):
                    chunks.append(
                        ChunkData(
                            chunk_index=chunk_index,
                            page_number=page_num,
                            content=piece,
                            token_estimate=max(1, len(piece) // 4),
                        )
                    )
                    chunk_index += 1
                continue

            projected = current_len + len(sent) + (1 if current_sents else 0)
            if projected > target_chars and current_sents:
                content = " ".join(current_sents).strip()
                chunks.append(
                    ChunkData(
                        chunk_index=chunk_index,
                        page_number=page_num,
                        content=content,
                        token_estimate=max(1, len(content) // 4),
                    )
                )
                chunk_index += 1

                # Retain trailing sentences up to overlap_chars
                overlap_sents: List[str] = []
                overlap_len = 0
                for prev_sent in reversed(current_sents):
                    if overlap_len + len(prev_sent) + (1 if overlap_sents else 0) <= overlap_chars:
                        overlap_sents.insert(0, prev_sent)
                        overlap_len += len(prev_sent) + (1 if len(overlap_sents) > 1 else 0)
                    else:
                        break
                current_sents = overlap_sents
                current_len = sum(len(s) for s in current_sents) + max(0, len(current_sents) - 1)

            current_sents.append(sent)
            current_len += len(sent) + (1 if len(current_sents) > 1 else 0)

        if current_sents:
            content = " ".join(current_sents).strip()
            chunks.append(
                ChunkData(
                    chunk_index=chunk_index,
                    page_number=page_num,
                    content=content,
                    token_estimate=max(1, len(content) // 4),
                )
            )
            chunk_index += 1

    return chunks
