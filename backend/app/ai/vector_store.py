"""FAISS vector index. MySQL holds the text, FAISS holds only the vectors.

Each vector ID is a document_chunks.id, so a search result maps straight back
to its document and page. MySQL is the source of truth: if the index is missing,
out of date or made by another embedding model, it is rebuilt from MySQL.
"""

import json
import logging
import threading

import faiss
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import DocumentChunk

log = logging.getLogger("resolveiq")
_lock = threading.RLock()  # one index per process, so run a single server worker
_index: faiss.IndexIDMap2 | None = None
_embedder = None


class SentenceEmbedder:
    min_score = 0.35  # below this a chunk is not considered relevant

    def __init__(self, name: str):
        from sentence_transformers import SentenceTransformer  # slow import, so done late

        self.name = name
        try:  # use the saved copy, so the app also starts without internet
            self.model = SentenceTransformer(name, device="cpu", local_files_only=True)
        except Exception:  # first run: download it
            self.model = SentenceTransformer(name, device="cpu")

    def encode(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False).astype("float32")


class KeywordEmbedder:
    """Offline fallback: matches words, not meaning."""

    name = "keyword-hashing"
    min_score = 0.18

    def __init__(self):
        from sklearn.feature_extraction.text import HashingVectorizer

        self.vectorizer = HashingVectorizer(n_features=2048, stop_words="english", alternate_sign=False)

    def encode(self, texts: list[str]) -> np.ndarray:
        return self.vectorizer.transform(texts).toarray().astype("float32")


def get_embedder():
    global _embedder
    with _lock:
        if _embedder is None:
            name = get_settings().embedding_model
            if name == KeywordEmbedder.name:
                _embedder = KeywordEmbedder()
            else:
                try:
                    _embedder = SentenceEmbedder(name)
                except Exception as error:  # no internet on first use, for example
                    log.warning("Embedding model unavailable, using keyword search: %s", error)
                    _embedder = KeywordEmbedder()
        return _embedder


def _paths():
    folder = get_settings().storage_dir
    return folder / "knowledge.faiss", folder / "knowledge.json"


def _save() -> None:
    index_file, info_file = _paths()
    index_file.parent.mkdir(parents=True, exist_ok=True)
    # serialize_index avoids FAISS problems with non-English Windows paths.
    index_file.write_bytes(faiss.serialize_index(_index).tobytes())
    info_file.write_text(json.dumps({"embedder": get_embedder().name}))


def _ids(chunks) -> np.ndarray:
    return np.array([chunk.id for chunk in chunks], dtype="int64")


def rebuild(db: Session) -> int:
    global _index
    with _lock:
        embedder = get_embedder()
        chunks = db.scalars(select(DocumentChunk).order_by(DocumentChunk.id)).all()
        size = embedder.encode(["size"]).shape[1]
        # Inner product on normalised vectors is cosine similarity.
        _index = faiss.IndexIDMap2(faiss.IndexFlatIP(size))
        if chunks:
            _index.add_with_ids(embedder.encode([c.content for c in chunks]), _ids(chunks))
        _save()
        return len(chunks)


def sync(db: Session) -> None:
    """Load the saved index and rebuild it if it does not match MySQL."""
    global _index
    with _lock:
        index_file, info_file = _paths()
        try:
            saved = json.loads(info_file.read_text())
            index = faiss.deserialize_index(np.frombuffer(index_file.read_bytes(), dtype="uint8"))
            stored_ids = set(faiss.vector_to_array(index.id_map).tolist())
        except (OSError, ValueError, RuntimeError):
            saved, index, stored_ids = {}, None, set()
        mysql_ids = set(db.scalars(select(DocumentChunk.id)))
        if index is not None and saved.get("embedder") == get_embedder().name and stored_ids == mysql_ids:
            _index = index
        else:
            log.info("Rebuilding the FAISS index with %s chunks", len(mysql_ids))
            rebuild(db)


def _ready(db: Session) -> None:
    if _index is None:
        sync(db)


def add(db: Session, chunks: list[DocumentChunk], vectors: np.ndarray) -> None:
    with _lock:
        _ready(db)
        ids = _ids(chunks)
        _index.remove_ids(ids)  # harmless when absent; prevents double entries
        _index.add_with_ids(vectors, ids)
        _save()


def remove(db: Session, chunk_ids: list[int]) -> None:
    with _lock:
        _ready(db)
        _index.remove_ids(np.array(chunk_ids, dtype="int64"))
        _save()


def search(db: Session, query: str, limit: int = 4) -> list[tuple[DocumentChunk, float]]:
    with _lock:
        _ready(db)
        if _index.ntotal == 0:
            return []
        embedder = get_embedder()
        scores, ids = _index.search(embedder.encode([query]), min(limit, _index.ntotal))
    found = {int(i): float(s) for i, s in zip(ids[0], scores[0], strict=True) if i != -1 and s >= embedder.min_score}
    chunks = db.scalars(select(DocumentChunk).where(DocumentChunk.id.in_(found))).all() if found else []
    return sorted(((c, min(found[c.id], 1.0)) for c in chunks), key=lambda x: -x[1])


def status() -> dict:
    with _lock:
        return {
            "embedder": _embedder.name if _embedder else None,
            "vectors": _index.ntotal if _index is not None else 0,
        }
