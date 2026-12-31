"""Private Mem0 SDK worker. One independent in-memory store per authorized snapshot."""
import json
import logging
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import install_layout
os.environ.update(MEM0_TELEMETRY="false", MEM0_DIR=str(install_layout.DATA / "mem0-local"),
                  HF_HUB_OFFLINE="1", TOKENIZERS_PARALLELISM="false")


def offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto", "subprocess.Popen"}:
        raise PermissionError("offline memory worker")


sys.addaudithook(offline)
logging.disable(logging.CRITICAL)
from mem0 import Memory
from mem0.configs.base import MemoryConfig
from mem0.memory.storage import SQLiteManager
from mem0.vector_stores.qdrant import Qdrant
import semantic_index


class LocalBGE:
    def __init__(self, texts):
        self.vectors = {}
        self.encode = semantic_index.encoder()
        values = list(dict.fromkeys(texts))
        for i in range(0, len(values), 12):
            batch = values[i:i+12]
            self.vectors.update(zip(batch, self.encode(batch).tolist()))

    def embed(self, text, memory_action=None):
        if memory_action == "search":
            return self.encode(["为这个句子生成表示以用于检索相关文章：" + text])[0].tolist()
        return self.vectors[text]


class LocalMemory(Memory):
    """Inject local providers explicitly. Never construct a default LLM client."""
    def __init__(self, texts):
        self.config = MemoryConfig(history_db_path=":memory:")
        self.embedding_model = LocalBGE(texts)
        self.llm = self.reranker = self._entity_store = None
        self.collection_name = "qianxun"
        self.api_version = self.config.version
        self.custom_instructions = None
        self.vector_store = Qdrant(self.collection_name, 512, path=":memory:")
        self.db = SQLiteManager(":memory:")

    def _compute_entity_boosts(self, *args, **kwargs):
        # infer=False only indexes explicit notes, never inferred entities.
        return {}


def recall(request):
    texts = request["rows"]
    store = LocalMemory(texts)
    try:
        ids = {}
        for i, text in enumerate(texts):
            result = store.add(text, user_id="snapshot", infer=False)
            ids[result["results"][0]["id"]] = i
        records = store.search(request["query"], filters={"user_id": "snapshot"},
                               top_k=request["limit"], threshold=0.0)["results"]
        return [[ids[r["id"]], round(float(r["score"]), 5)] for r in records if r["id"] in ids]
    finally:
        store.vector_store.client.close()
        store.db.connection.close()


if __name__ == "__main__":
    for line in sys.stdin.buffer:
        try:
            answer = {"indices": recall(json.loads(line))}
        except Exception as exc:
            answer = {"error": type(exc).__name__}
        del line
        print(json.dumps(answer), flush=True)
