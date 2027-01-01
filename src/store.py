"""SQLite-backed Hybrid Search Store (BM25 + TF-IDF + optional Dense Vector Embeddings with RRF)."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

import math
from collections import Counter

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

try:
    from rank_bm25 import BM25Okapi
except ImportError:  # Built-in Okapi BM25 fallback before `pip install -r requirements.txt`
    class BM25Okapi:  # type: ignore[no-redef]
        def __init__(self, corpus: list[list[str]], k1: float = 1.5, b: float = 0.75) -> None:
            self.corpus = corpus
            self.k1 = k1
            self.b = b
            self.doc_len = [len(d) for d in corpus]
            self.avgdl = (sum(self.doc_len) / len(corpus)) if corpus else 0.0
            self.doc_freqs = [Counter(d) for d in corpus]
            df: Counter[str] = Counter()
            for freq in self.doc_freqs:
                for term in freq:
                    df[term] += 1
            n = len(corpus)
            self.idf = {
                term: math.log((n - count + 0.5) / (count + 0.5) + 1.0)
                for term, count in df.items()
            }

        def get_scores(self, query: list[str]) -> np.ndarray:
            scores = np.zeros(len(self.corpus), dtype=np.float64)
            if not self.corpus or self.avgdl == 0:
                return scores
            for i, freq in enumerate(self.doc_freqs):
                dl = self.doc_len[i]
                denom_base = self.k1 * (1.0 - self.b + self.b * dl / self.avgdl)
                s = 0.0
                for term in query:
                    tf = freq.get(term, 0)
                    if tf:
                        s += self.idf.get(term, 0.0) * (tf * (self.k1 + 1.0)) / (tf + denom_base)
                scores[i] = s
            return scores

from src.chunker import ChunkRecord
from src.config import DB_PATH, ensure_directories, get_settings

TOKEN_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]*")


def tokenize(text: str) -> list[str]:
    """Tokenizer preserving ClearPass terms like 6.12, EAP-TLS, CoA-NAK, appadmin, 1812/udp."""
    return [t.lower() for t in TOKEN_RE.findall(text)]


@dataclass
class SearchResult:
    chunk_id: str
    doc_path: str
    title: str
    section: str
    text: str
    version: str
    module: str
    hypervisor: str
    source_type: str
    source_url: str
    error_codes: list[str]
    page_num: int | None
    score: float
    bm25_rank: int | None = None
    tfidf_rank: int | None = None
    vector_rank: int | None = None


def _compute_embeddings(texts: list[str]) -> tuple[str | None, list[list[float]] | None]:
    """Compute dense embeddings if Gemini or OpenAI API key is configured."""
    settings = get_settings()
    provider = settings.active_embed_provider()
    if not provider or not texts:
        return None, None

    try:
        if provider == "gemini":
            from google import genai

            client = genai.Client(api_key=settings.gemini_api_key)
            vectors: list[list[float]] = []
            batch_size = 50
            for i in range(0, len(texts), batch_size):
                batch = texts[i : i + batch_size]
                res = client.models.embed_content(
                    model=settings.gemini_embed_model,
                    contents=batch,
                )
                for emb in res.embeddings:
                    vectors.append(list(emb.values))
            return f"gemini:{settings.gemini_embed_model}", vectors

        if provider == "openai":
            from openai import OpenAI

            client = OpenAI(api_key=settings.openai_api_key)
            vectors = []
            batch_size = 64
            for i in range(0, len(texts), batch_size):
                batch = texts[i : i + batch_size]
                res = client.embeddings.create(model=settings.openai_embed_model, input=batch)
                for item in res.data:
                    vectors.append(list(item.embedding))
            return f"openai:{settings.openai_embed_model}", vectors
    except Exception:
        # Gracefully fall back to offline BM25 + TF-IDF hybrid search
        return None, None
    return None, None


class HybridStore:
    """Persistent SQLite store supporting version-filtered hybrid retrieval via RRF."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        ensure_directories()
        self.db_path = db_path
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_path TEXT NOT NULL,
                    title TEXT NOT NULL,
                    section TEXT NOT NULL,
                    text TEXT NOT NULL,
                    version TEXT NOT NULL,
                    module TEXT NOT NULL,
                    hypervisor TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    error_codes TEXT NOT NULL,
                    page_num INTEGER,
                    embed_model TEXT,
                    embedding BLOB
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(doc_path)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_ver ON chunks(version)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_mod ON chunks(module)")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ingested_files (
                    doc_path TEXT PRIMARY KEY,
                    mtime REAL NOT NULL,
                    size INTEGER NOT NULL,
                    chunk_count INTEGER NOT NULL
                )
                """
            )

    def clear(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM chunks")
            conn.execute("DELETE FROM ingested_files")

    def delete_document(self, doc_path: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM chunks WHERE doc_path = ?", (doc_path,))
            conn.execute("DELETE FROM ingested_files WHERE doc_path = ?", (doc_path,))

    def get_file_state(self, doc_path: str) -> tuple[float, int] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT mtime, size FROM ingested_files WHERE doc_path = ?", (doc_path,)
            ).fetchone()
            if row:
                return float(row["mtime"]), int(row["size"])
            return None

    def list_indexed_files(self) -> set[str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT doc_path FROM ingested_files").fetchall()
            return {r["doc_path"] for r in rows}

    def upsert_document(
        self,
        doc_path: str,
        mtime: float,
        size: int,
        records: list[ChunkRecord],
        compute_dense: bool = True,
    ) -> int:
        embed_model: str | None = None
        embeddings: list[list[float]] | None = None
        if compute_dense and records:
            embed_model, embeddings = _compute_embeddings([r.text for r in records])

        with self._connect() as conn:
            conn.execute("DELETE FROM chunks WHERE doc_path = ?", (doc_path,))
            for i, rec in enumerate(records):
                emb_blob = None
                if embeddings is not None and i < len(embeddings):
                    emb_blob = np.asarray(embeddings[i], dtype=np.float32).tobytes()
                conn.execute(
                    """
                    INSERT OR REPLACE INTO chunks (
                        chunk_id, doc_path, title, section, text, version, module,
                        hypervisor, source_type, source_url, error_codes, page_num,
                        embed_model, embedding
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rec.chunk_id,
                        rec.doc_path,
                        rec.title,
                        rec.section,
                        rec.text,
                        rec.version,
                        rec.module,
                        rec.hypervisor,
                        rec.source_type,
                        rec.source_url,
                        json.dumps(rec.error_codes),
                        rec.page_num,
                        embed_model if emb_blob is not None else None,
                        emb_blob,
                    ),
                )
            conn.execute(
                """
                INSERT OR REPLACE INTO ingested_files (doc_path, mtime, size, chunk_count)
                VALUES (?, ?, ?, ?)
                """,
                (doc_path, mtime, size, len(records)),
            )
        return len(records)

    def stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            total_chunks = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            total_docs = conn.execute("SELECT COUNT(*) FROM ingested_files").fetchone()[0]
            dense_chunks = conn.execute(
                "SELECT COUNT(*) FROM chunks WHERE embedding IS NOT NULL"
            ).fetchone()[0]
            by_version = dict(
                conn.execute(
                    "SELECT version, COUNT(*) FROM chunks GROUP BY version ORDER BY version"
                ).fetchall()
            )
            by_source = dict(
                conn.execute(
                    "SELECT source_type, COUNT(*) FROM chunks GROUP BY source_type ORDER BY source_type"
                ).fetchall()
            )
            by_module = dict(
                conn.execute(
                    "SELECT module, COUNT(*) FROM chunks GROUP BY module ORDER BY COUNT(*) DESC"
                ).fetchall()
            )
        return {
            "total_docs": total_docs,
            "total_chunks": total_chunks,
            "dense_chunks": dense_chunks,
            "by_version": by_version,
            "by_source": by_source,
            "by_module": by_module,
        }

    def _fetch_filtered_rows(
        self,
        version: str = "all",
        hypervisor: str = "all",
        module: str = "all",
    ) -> list[sqlite3.Row]:
        clauses: list[str] = []
        params: list[Any] = []
        if version and version != "all":
            # Include exact version + cross-version ("all") runbooks/notes
            clauses.append("(version = ? OR version = 'all')")
            params.append(version)
        if hypervisor and hypervisor != "all":
            clauses.append("(hypervisor = ? OR hypervisor = 'all')")
            params.append(hypervisor)
        if module and module != "all":
            clauses.append("module = ?")
            params.append(module)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM chunks {where}"
        with self._connect() as conn:
            return conn.execute(sql, params).fetchall()

    def search(
        self,
        query: str,
        top_k: int = 8,
        version: str = "all",
        hypervisor: str = "all",
        module: str = "all",
    ) -> list[SearchResult]:
        """Hybrid search combining BM25 + TF-IDF + optional dense vectors via Reciprocal Rank Fusion."""
        rows = self._fetch_filtered_rows(version=version, hypervisor=hypervisor, module=module)
        if not rows or not query.strip():
            return []

        corpus_texts = [r["text"] for r in rows]
        tokenized_corpus = [tokenize(t) for t in corpus_texts]
        query_tokens = tokenize(query)

        # 1. BM25 (exact keywords, error codes, CLI commands, menu paths)
        bm25 = BM25Okapi(tokenized_corpus)
        bm25_scores = bm25.get_scores(query_tokens)
        bm25_order = np.argsort(-bm25_scores)
        bm25_ranks = {int(idx): rank + 1 for rank, idx in enumerate(bm25_order) if bm25_scores[idx] > 0}

        # 2. TF-IDF n-gram cosine similarity (phrase matching & typo resilience)
        tfidf_ranks: dict[int, int] = {}
        try:
            vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
            matrix = vec.fit_transform(corpus_texts)
            q_vec = vec.transform([query])
            sim = cosine_similarity(q_vec, matrix).ravel()
            sim_order = np.argsort(-sim)
            tfidf_ranks = {int(idx): rank + 1 for rank, idx in enumerate(sim_order) if sim[idx] > 0.02}
        except Exception:
            tfidf_ranks = {}

        # 3. Optional dense vector similarity when matching embeddings exist
        vector_ranks: dict[int, int] = {}
        settings = get_settings()
        active_embed = settings.active_embed_provider()
        if active_embed:
            target_prefix = f"{active_embed}:"
            emb_indices = [
                i
                for i, r in enumerate(rows)
                if r["embedding"] is not None and (r["embed_model"] or "").startswith(target_prefix)
            ]
            if emb_indices:
                _, q_vecs = _compute_embeddings([query])
                if q_vecs:
                    q_arr = np.asarray(q_vecs[0], dtype=np.float32)
                    q_norm = np.linalg.norm(q_arr) + 1e-9
                    sims: list[tuple[int, float]] = []
                    for idx in emb_indices:
                        d_arr = np.frombuffer(rows[idx]["embedding"], dtype=np.float32)
                        if d_arr.shape == q_arr.shape:
                            score = float(np.dot(q_arr, d_arr) / (q_norm * (np.linalg.norm(d_arr) + 1e-9)))
                            sims.append((idx, score))
                    sims.sort(key=lambda x: x[1], reverse=True)
                    for rank, (idx, score) in enumerate(sims):
                        if score > 0.25:
                            vector_ranks[idx] = rank + 1

        # Reciprocal Rank Fusion + boosts for exact version, field notes, and exact error code hits
        rrf_k = 60.0
        query_lower = query.lower()
        scored: list[tuple[int, float]] = []

        for idx, row in enumerate(rows):
            score = 0.0
            if idx in bm25_ranks:
                score += 1.2 / (rrf_k + bm25_ranks[idx])
            if idx in tfidf_ranks:
                score += 1.0 / (rrf_k + tfidf_ranks[idx])
            if idx in vector_ranks:
                score += 1.5 / (rrf_k + vector_ranks[idx])
            if score == 0.0:
                continue

            # Boost exact version match over generic "all"
            if version != "all" and row["version"] == version:
                score *= 1.15
            # Slight boost for verified field notes (real solved POC errors)
            if row["source_type"] == "field_note":
                score *= 1.10
            # Strong boost when query mentions an exact error code present in this chunk
            err_codes = json.loads(row["error_codes"]) if row["error_codes"] else []
            for code in err_codes:
                if code.lower() in query_lower:
                    score *= 1.25
                    break
            scored.append((idx, score))

        scored.sort(key=lambda x: x[1], reverse=True)
        results: list[SearchResult] = []
        for idx, score in scored[:top_k]:
            row = rows[idx]
            results.append(
                SearchResult(
                    chunk_id=row["chunk_id"],
                    doc_path=row["doc_path"],
                    title=row["title"],
                    section=row["section"],
                    text=row["text"],
                    version=row["version"],
                    module=row["module"],
                    hypervisor=row["hypervisor"],
                    source_type=row["source_type"],
                    source_url=row["source_url"],
                    error_codes=json.loads(row["error_codes"]) if row["error_codes"] else [],
                    page_num=row["page_num"],
                    score=round(score, 5),
                    bm25_rank=bm25_ranks.get(idx),
                    tfidf_rank=tfidf_ranks.get(idx),
                    vector_rank=vector_ranks.get(idx),
                )
            )
        return results
