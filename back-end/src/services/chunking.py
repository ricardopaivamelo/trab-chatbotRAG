"""Recursive text splitter — preserva fronteiras semânticas.

Inspirado no RecursiveCharacterTextSplitter do LangChain, mas sem a dependência.
Tenta dividir o texto pela maior estrutura possível (parágrafos > linhas >
sentenças > vírgulas > palavras), recursivamente. Nunca corta no meio de
uma palavra (a menos que a palavra sozinha já seja maior que chunk_size).
"""
import hashlib
from dataclasses import dataclass

# Ordem importa: do mais "grosso" (parágrafos) pro mais "fino" (char a char).
DEFAULT_SEPARATORS = ["\n\n", "\n", ". ", "! ", "? ", "; ", ", ", " ", ""]


@dataclass(frozen=True)
class Chunk:
    """Trecho de texto + identidade pra dedup."""

    text: str
    content_hash: str  # SHA-256 truncado em 16 hex chars
    char_count: int

    @classmethod
    def of(cls, text: str) -> "Chunk":
        text = text.strip()
        h = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        return cls(text=text, content_hash=h, char_count=len(text))


class RecursiveChunker:
    """Splitter recursivo com overlap respeitoso de fronteiras.

    Algoritmo:
    1. Se texto cabe em chunk_size, retorna inteiro.
    2. Senão, encontra o primeiro separador presente no texto.
    3. Divide pelo separador, reanexando-o no fim de cada pedaço.
    4. Pedaços ainda maiores que chunk_size são recursivamente divididos
       com o próximo separador (mais fino).
    5. Pedaços resultantes são gulosamente mesclados até chunk_size, com
       overlap usando os últimos pedaços do chunk anterior — sem cortar
       no meio de palavras.
    """

    strategy = "recursive"

    def __init__(
        self,
        chunk_size: int = 800,
        chunk_overlap: int = 120,
        separators: list[str] | None = None,
    ):
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap precisa ser menor que chunk_size.")
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap
        self._separators = separators or DEFAULT_SEPARATORS

    def split(self, text: str) -> list[Chunk]:
        if not text or not text.strip():
            return []
        pieces = self._split_recursive(text, self._separators)
        merged = self._merge(pieces)
        return [Chunk.of(m) for m in merged if m.strip()]

    # ---------- internals ----------

    def _split_recursive(self, text: str, separators: list[str]) -> list[str]:
        if len(text) <= self._chunk_size:
            return [text]
        for i, sep in enumerate(separators):
            if sep == "":
                return self._hard_split(text)
            if sep in text:
                parts = text.split(sep)
                parts = [p + sep for p in parts[:-1]] + [parts[-1]]
                result: list[str] = []
                for p in parts:
                    if not p.strip():
                        continue
                    if len(p) <= self._chunk_size:
                        result.append(p)
                    else:
                        result.extend(self._split_recursive(p, separators[i + 1:]))
                return result
        return [text]

    def _hard_split(self, text: str) -> list[str]:
        out: list[str] = []
        start = 0
        while start < len(text):
            end = min(start + self._chunk_size, len(text))
            out.append(text[start:end])
            start = end
        return out

    def _merge(self, pieces: list[str]) -> list[str]:
        chunks: list[str] = []
        current: list[str] = []
        current_len = 0

        for piece in pieces:
            plen = len(piece)
            if current_len + plen <= self._chunk_size:
                current.append(piece)
                current_len += plen
                continue

            if current:
                chunks.append("".join(current))
                overlap: list[str] = []
                o_len = 0
                for p in reversed(current):
                    if o_len + len(p) > self._chunk_overlap:
                        break
                    overlap.insert(0, p)
                    o_len += len(p)
                current = overlap + [piece]
                current_len = o_len + plen
            else:
                # Pedaço já maior que chunk_size sem nada antes — emite isolado
                chunks.append(piece)
                current = []
                current_len = 0

        if current:
            chunks.append("".join(current))

        return chunks
