"""Provider-independent batching and lossless handling of invariant tokens."""
import logging
import re
from collections.abc import Callable
from contextvars import ContextVar
from functools import lru_cache
from threading import BoundedSemaphore
from time import perf_counter
from typing import Protocol

from app.schemas.translation import (
    ModelVersion,
    TranslationFailure,
    TranslationRequest,
    TranslationResponse,
    TranslationSuccess,
    validate_unicode,
)

logger = logging.getLogger(__name__)
deadline = ContextVar("translation_deadline", default=None)
LANGUAGES = {"en": "eng_Latn", "hi": "hin_Deva", "ml": "mal_Mlym", "bn": "ben_Beng", "mr": "mar_Deva"}
BATCH_SIZE = 8
TEMPLATE = r"\{\{[^{}\r\n]*\}\}|\{%[^{}\r\n]*%\}|\$\{[^{}\s]+\}|\{[\w.]+\}"
INVARIANT = re.compile(
    rf"({TEMPLATE}"
    rf"|(?:https?://|www\.)(?:{TEMPLATE}|[^\s<>\x22{{}}]|[{{}}])+(?<![.,!?;:।॥)\]])"
    r"|[\w.+%-]+@[\w.-]+\.[^\W\d_]{2,}"
    r"|</?[a-z][^<>\r\n]*>|&(?:\w+|#\d+|#x[0-9a-f]+);"
    r"|(?<!\w)[+#]?(?:[A-Z]+-?)?\d+(?:[-.,:/+%][\w]+)*%?(?!\w))",
    re.IGNORECASE,
)
SENTENCE_BREAK = re.compile(r"((?<=[.!?।॥。！？])[^\S\r\n]+|[\r\n]+)")
SPAN_EDGES = re.compile(r"(\s*)(.*?)(\s*)", re.DOTALL)


class ModelUnavailable(Exception):
    pass


class TextTooLong(Exception):
    pass


class TranslationDeadlineExceeded(Exception):
    pass


def remaining_time():
    end = deadline.get()
    if end is None:
        return None
    seconds = end - perf_counter()
    if seconds <= 0:
        raise TranslationDeadlineExceeded()
    return seconds


class TranslationProvider(Protocol):
    name: str

    def for_pair(self, source: str, target: str) -> tuple[Callable[[list[str]], list[str]], list[ModelVersion]]:
        """Prepare a batch translator and report the exact models it uses."""


class MockTranslationProvider:
    name = "mock"

    def for_pair(self, source, target):
        return lambda batch: [f"[{target}] {text}" for text in batch], [ModelVersion(id="mock-translation", revision="1")]


def split_text(text: str) -> list[tuple[str, bool]]:
    """Split text into sentences and literal spans."""
    parts = []
    for index, part in enumerate(INVARIANT.split(text)):
        if index % 2:
            parts.append((part, False))
            continue
        for sentence in SENTENCE_BREAK.split(part):
            before, content, after = SPAN_EDGES.fullmatch(sentence).groups()
            parts.extend(((before, False), (content, any(char.isalpha() for char in content)), (after, False)))
    return parts


class TranslationAdapter:
    def __init__(self, provider: TranslationProvider, concurrency: int):
        self.provider = provider
        self.slots = BoundedSemaphore(concurrency)

    def try_translate(self, request: TranslationRequest) -> TranslationResponse | None:
        if not self.slots.acquire(blocking=False):
            return None
        try:
            return self.translate(request)
        finally:
            self.slots.release()

    def translate(self, request: TranslationRequest) -> TranslationResponse:
        token = deadline.set(perf_counter() + request.time_budget_seconds)
        try:
            return self._translate(request)
        finally:
            deadline.reset(token)

    def _translate(self, request):
        started = perf_counter()
        indices = {}
        span_count = 0
        layouts = {}
        for key, text in request.texts.items():
            layout = []
            for part, translatable in split_text(text):
                if translatable:
                    layout.append(indices.setdefault(part, len(indices)))
                    span_count += 1
                else:
                    layout.append(part)
            layouts[key] = layout

        results = []
        sentences = list(indices)
        logger.info("Translation split fields=%d spans=%d unique=%d elapsed_s=%.3f",
                    len(layouts), span_count, len(sentences), perf_counter() - started)
        for target in request.target_languages:
            target_started = perf_counter()
            result = self._translate_target(request, target, layouts, sentences)
            results.append(result)
            logger.info("Translation language source=%s target=%s status=%s code=%s elapsed_s=%.3f",
                        request.source_language, target, result.status, getattr(result, "code", "-"),
                        perf_counter() - target_started)
        logger.info("Translation request targets=%d elapsed_s=%.3f", len(results), perf_counter() - started)
        return TranslationResponse(source_language=request.source_language, results=results)

    def _translate_target(self, request, target, layouts, sentences):
        if target == request.source_language or not sentences:
            return TranslationSuccess(language=target, texts=request.texts, provider="identity", models=[])
        try:
            remaining_time()
            infer, models = self.provider.for_pair(LANGUAGES[request.source_language], LANGUAGES[target])
            if request.model_revision and not any(model.revision == request.model_revision for model in models):
                return TranslationFailure(language=target, code="model_changed")
            translated = []
            for start in range(0, len(sentences), BATCH_SIZE):
                batch = sentences[start:start + BATCH_SIZE]
                remaining_time()
                output = infer(batch)
                remaining_time()
                if len(output) != len(batch):
                    raise ValueError("Unexpected batch size.")
                for sentence in output:
                    sentence = validate_unicode(sentence.strip())
                    if re.search(TEMPLATE, sentence):
                        raise ValueError("Model introduced template syntax.")
                    translated.append(sentence)
            texts = {
                key: "".join(translated[part] if isinstance(part, int) else part for part in layout)
                for key, layout in layouts.items()
            }
            return TranslationSuccess(language=target, texts=texts, provider=self.provider.name, models=models)
        except ModelUnavailable:
            return TranslationFailure(language=target, code="model_unavailable")
        except TextTooLong:
            return TranslationFailure(language=target, code="text_too_long")
        except TranslationDeadlineExceeded:
            return TranslationFailure(language=target, code="translation_timeout")
        except Exception as exc:
            logger.warning("Translation failed for %s (%s)", target, type(exc).__name__)
            return TranslationFailure(language=target, code="translation_failed")


@lru_cache(maxsize=8)
def get_translator(provider: str, concurrency: int, en_indic_revision: str, indic_en_revision: str):
    if provider == "mock":
        return TranslationAdapter(MockTranslationProvider(), concurrency)
    from app.indictrans2 import IndicTrans2Provider

    return TranslationAdapter(IndicTrans2Provider(en_indic_revision, indic_en_revision), concurrency)
