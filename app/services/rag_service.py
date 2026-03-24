"""
RAG: load clinic_data.json, chunk to texts, embed with Sentence Transformers, FAISS index.
Persists index under data/faiss_index for faster restarts.
"""
import os

os.environ.setdefault("TRANSFORMERS_NO_TF", "1")

import hashlib
import json
import os
from typing import Any, Dict, List, Optional

import faiss
import numpy as np

from config import CLINIC_DATA_PATH, FAISS_INDEX_DIR, EMBEDDING_MODEL, RAG_TOP_K


class RAGService:
    def __init__(self):
        self._chunks: List[str] = []
        self._index: Optional[Any] = None
        self._model = None
        self._clinic_data: Dict = {}

    def _ensure_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(EMBEDDING_MODEL)

    def _build_chunks(self, data: Dict) -> List[str]:
        chunks = []
        info = data.get("clinic_info", {})
        chunks.append(
            f"العيادة: {info.get('name')}. الموقع: {info.get('location')}. "
            f"مواعيد العمل: {info.get('working_hours')}. الهاتف: {info.get('phone')}. "
            f"الوصف: {info.get('description')}"
        )
        for spec in data.get("specialties", []):
            sname = spec.get("name", "")
            sdesc = spec.get("description", "")
            chunks.append(f"التخصص {sname}: {sdesc}")
            for doc in spec.get("doctors", []):
                chunks.append(
                    f"الطبيب {doc.get('name')} — التخصص: {sname}. "
                    f"الخبرة: {doc.get('experience')}. "
                    f"أيام العمل: {', '.join(doc.get('working_days', []))}. "
                    f"مواعيد الحجز (24 ساعة): {', '.join(doc.get('working_hours', []))}. "
                    f"سعر الكشف: {doc.get('price')} جنيه مصري. "
                    f"نبذة: {doc.get('bio')}"
                )
        return chunks

    def load_or_build(self, force_rebuild: bool = False) -> None:
        os.makedirs(FAISS_INDEX_DIR, exist_ok=True)
        meta_path = os.path.join(FAISS_INDEX_DIR, "meta.json")
        index_path = os.path.join(FAISS_INDEX_DIR, "index.faiss")

        with open(CLINIC_DATA_PATH, "r", encoding="utf-8") as f:
            self._clinic_data = json.load(f)

        data_fingerprint = hashlib.sha256(
            json.dumps(self._clinic_data, sort_keys=True, ensure_ascii=False).encode(
                "utf-8"
            )
        ).hexdigest()[:32]

        self._chunks = self._build_chunks(self._clinic_data)
        self._ensure_model()
        emb = self._model.encode(self._chunks, show_progress_bar=False, convert_to_numpy=True)
        dim = emb.shape[1]
        emb = np.asarray(emb, dtype=np.float32)
        faiss.normalize_L2(emb)

        if (
            not force_rebuild
            and os.path.isfile(index_path)
            and os.path.isfile(meta_path)
        ):
            try:
                with open(meta_path, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                if (
                    meta.get("num_chunks") == len(self._chunks)
                    and meta.get("data_fingerprint") == data_fingerprint
                ):
                    self._index = faiss.read_index(index_path)
                    return
            except Exception:
                pass

        self._index = faiss.IndexFlatIP(dim)
        self._index.add(emb)
        faiss.write_index(self._index, index_path)
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "num_chunks": len(self._chunks),
                    "dim": dim,
                    "data_fingerprint": data_fingerprint,
                },
                f,
            )

    def retrieve(self, query: str, top_k: Optional[int] = None) -> str:
        if not self._index or not self._chunks:
            self.load_or_build()
        k = top_k or RAG_TOP_K
        self._ensure_model()
        q = self._model.encode([query], convert_to_numpy=True)
        q = np.asarray(q, dtype=np.float32)
        faiss.normalize_L2(q)
        scores, idx = self._index.search(q, min(k, len(self._chunks)))
        parts = []
        seen = set()
        for i in idx[0]:
            if i < 0 or i in seen:
                continue
            seen.add(int(i))
            parts.append(self._chunks[int(i)])
        return "\n\n".join(parts)

    def get_clinic_data(self) -> Dict:
        return self._clinic_data
