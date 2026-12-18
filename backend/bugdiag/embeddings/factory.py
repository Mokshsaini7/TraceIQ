"""Factory and cached singleton manager for embedding models.

The real SentenceTransformer model is slow to import/download, so it is loaded in a
background thread at application startup (``start_embedding_warmup``). Request paths
use ``get_embedding_model(block=False)`` and never wait for it: until the model is
ready, dense retrieval is skipped and BM25 results are used, so a diagnosis returns
in well under a couple of seconds.
"""

import threading
from bugdiag.core.config import get_settings
from bugdiag.core.logging import get_logger
from bugdiag.embeddings.base import BaseEmbeddingModel
from bugdiag.embeddings.sentence_transformer import SentenceTransformerEmbeddings

logger = get_logger("embeddings.factory")

_cached_instance: SentenceTransformerEmbeddings | None = None
_lock = threading.Lock()
_ready = threading.Event()
_warmup_started = False


def _instance() -> SentenceTransformerEmbeddings:
    global _cached_instance
    with _lock:
        if _cached_instance is None:
            settings = get_settings()
            _cached_instance = SentenceTransformerEmbeddings(
                model_name=settings.EMBEDDING_MODEL, device=settings.EMBEDDING_DEVICE, load=False
            )
        return _cached_instance


def _warmup() -> None:
    inst = _instance()
    try:
        inst._load_model()
    finally:
        _ready.set()
        logger.info("Embedding warm-up finished (using_fallback=%s).", inst.using_fallback)


def start_embedding_warmup() -> None:
    """Load the embedding model in a daemon thread (idempotent, non-blocking)."""
    global _warmup_started
    with _lock:
        if _warmup_started:
            return
        _warmup_started = True
    threading.Thread(target=_warmup, name="embedding-warmup", daemon=True).start()


def is_embedding_ready() -> bool:
    return _ready.is_set()


def get_embedding_model(block: bool = True) -> BaseEmbeddingModel:
    """Return the shared embedding model.

    block=True  (ingestion, analytics): wait until the model finished loading.
    block=False (live diagnosis/search): return immediately; may be in fallback mode
                while the model is still loading.
    """
    inst = _instance()
    if not _warmup_started:
        start_embedding_warmup()
    if block:
        _ready.wait()
    return inst
