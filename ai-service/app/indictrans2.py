"""CPU inference over explicitly provisioned Hugging Face snapshots."""
import logging
import re
from os import environ
from pathlib import Path
from threading import Lock
from time import perf_counter

from app.schemas.translation import ModelVersion
from app.translation import ModelUnavailable, TextTooLong, remaining_time

EN_INDIC = "ai4bharat/indictrans2-en-indic-dist-200M"
INDIC_EN = "ai4bharat/indictrans2-indic-en-dist-200M"
ENGLISH = "eng_Latn"
MAX_TOKENS = 256
MAX_SPAN_CHARACTERS = 2000
logger = logging.getLogger(__name__)


class IndicTrans2Provider:
    name = "indictrans2"

    def __init__(self, en_indic_revision, indic_en_revision):
        self.revisions = {EN_INDIC: en_indic_revision, INDIC_EN: indic_en_revision}
        self.loaded = {}
        self.load_lock = Lock()

    def _load(self, model_id):
        with self.load_lock:
            if model_id not in self.loaded:
                self.loaded[model_id] = self._load_snapshot(model_id)
            return self.loaded[model_id]

    def _load_snapshot(self, model_id):
        started = perf_counter()
        try:
            import torch
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

            snapshot = self._snapshot_path(model_id)
            options = {"local_files_only": True, "trust_remote_code": True}
            tokenizer = AutoTokenizer.from_pretrained(snapshot, **options)
            model = AutoModelForSeq2SeqLM.from_pretrained(
                snapshot, torch_dtype=torch.float32, attn_implementation="eager", **options
            ).to("cpu").eval()
        except Exception as exc:
            logger.warning("Checkpoint load failed model=%s elapsed_s=%.3f error=%s",
                           model_id, perf_counter() - started, type(exc).__name__)
            raise ModelUnavailable(model_id) from exc
        logger.info("Checkpoint loaded model=%s revision=%s elapsed_s=%.3f",
                    model_id, snapshot.name, perf_counter() - started)
        return tokenizer, model, ModelVersion(id=model_id, revision=snapshot.name)

    def _snapshot_path(self, model_id):
        # Resolve the existing Hub cache layout without importing its client
        # on the job-submission path or doing any network I/O.
        default_home = Path(environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "huggingface"
        home = Path(environ.get("HF_HOME") or default_home).expanduser()
        cache = Path(environ.get("HF_HUB_CACHE") or environ.get("HUGGINGFACE_HUB_CACHE") or home / "hub").expanduser()
        repository = cache / f"models--{model_id.replace('/', '--')}"
        revision = self.revisions[model_id]
        if not re.fullmatch(r"[0-9a-f]{40}", revision):
            reference = Path(revision)
            if reference.is_absolute() or ".." in reference.parts:
                raise ValueError("Invalid checkpoint ref.")
            revision = (repository / "refs" / reference).read_text(encoding="ascii").strip()
        if not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise ValueError("Invalid cached checkpoint revision.")
        snapshot = repository / "snapshots" / revision
        if not snapshot.is_dir():
            raise FileNotFoundError("Checkpoint snapshot is missing.")
        return snapshot

    def english_revision(self):
        loaded = self.loaded.get(EN_INDIC)
        if loaded:
            return loaded[2].revision
        try:
            return self._snapshot_path(EN_INDIC).name
        except Exception as exc:
            raise ModelUnavailable(EN_INDIC) from exc

    def for_pair(self, source, target):
        stops = [source, target] if ENGLISH in (source, target) else [source, ENGLISH, target]
        legs = [
            (left, right, self._load(EN_INDIC if left == ENGLISH else INDIC_EN))
            for left, right in zip(stops, stops[1:])
        ]

        def infer(batch):
            for left, right, (tokenizer, model, _) in legs:
                batch = self._infer(tokenizer, model, batch, left, right)
            return batch

        return infer, [loaded[2] for _, _, loaded in legs]

    @staticmethod
    def _infer(tokenizer, model, batch, source, target):
        import torch
        from IndicTransToolkit import IndicProcessor

        if any(len(sentence) > MAX_SPAN_CHARACTERS for sentence in batch):
            raise TextTooLong()
        started = perf_counter()
        processor = IndicProcessor(inference=True)
        inputs = processor.preprocess_batch(batch, src_lang=source, tgt_lang=target)
        encoded = tokenizer(inputs, padding="longest", truncation=False, return_tensors="pt")
        if encoded["input_ids"].shape[-1] > MAX_TOKENS:
            raise TextTooLong()
        prepared = perf_counter()
        try:
            with torch.inference_mode():
                output = model.generate(**encoded, num_beams=3, max_new_tokens=MAX_TOKENS,
                                        num_return_sequences=1, max_time=remaining_time(), no_repeat_ngram_size=4)
        finally:
            logger.info("IndicTrans2 batch source=%s target=%s spans=%d preprocess_s=%.3f inference_s=%.3f",
                        source, target, len(batch), prepared - started, perf_counter() - prepared)
        inferred = perf_counter()
        remaining_time()
        for sequence in output.tolist():
            generated = sequence[1:MAX_TOKENS]
            if model.config.eos_token_id not in generated:
                raise TextTooLong()
        decoded = tokenizer.batch_decode(output, skip_special_tokens=True, clean_up_tokenization_spaces=True)
        translated = processor.postprocess_batch(decoded, lang=target)
        logger.info("IndicTrans2 postprocess source=%s target=%s spans=%d elapsed_s=%.3f",
                    source, target, len(batch), perf_counter() - inferred)
        return translated
