"""Local sentiment adapters, kept independent of communication tone rules."""
import json
import logging
import re
from functools import lru_cache
from pathlib import Path
from threading import Lock

from app.schemas.tone import SentimentFinding
from app.schemas.translation import TranslationRequest, TranslationSuccess
from app.tone import plain_text
from app.translation import get_translator

MODEL_ID = "CobuildX-AI/cbx-indic-sentiment-classifier-36M"
MODEL_REVISION = "f93ae7ff24e19fbb3866549c36c712f2fb31db6b"
MODEL_FILES = ["cbx_config.json", "config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json"]
MAX_TOKENS = 256
MODEL_LOCK = Lock()
logger = logging.getLogger(__name__)

POSITIVE = {"appreciate", "delighted", "excellent", "glad", "good", "grateful", "great", "happy", "pleased", "relieved", "thank", "wonderful"}
NEGATIVE = {"angry", "awful", "bad", "disappointed", "distress", "frustrating", "hate", "poor", "sad", "sorry", "terrible", "unhappy", "upset", "worried"}
NEGATIONS = {"no", "not", "never", "hardly", "cannot", "don't", "isn't", "aren't", "wasn't", "weren't"}


class LocalSentimentModel:
    """Read the publisher's Apache-2.0 weights using standard local model classes."""

    def __init__(self, path):
        import torch
        from safetensors.torch import load_file
        from transformers import AutoConfig, AutoModel, PreTrainedTokenizerFast

        path = Path(path)
        config = json.loads((path / "cbx_config.json").read_text(encoding="utf-8"))
        self.labels = config["labels"]
        if set(self.labels) != {"positive", "negative", "neutral"} or config["max_len"] != MAX_TOKENS:
            raise ValueError("Unexpected sentiment model labels or context length.")
        self.torch = torch
        tokenizer_config = json.loads((path / "tokenizer_config.json").read_text(encoding="utf-8"))
        special_tokens = {name: tokenizer_config[name] for name in (
            "bos_token", "eos_token", "unk_token", "sep_token", "pad_token", "cls_token", "mask_token",
        )}
        self.tokenizer = PreTrainedTokenizerFast(tokenizer_file=str(path / "tokenizer.json"), **special_tokens)
        backbone_config = AutoConfig.from_pretrained(path, local_files_only=True, trust_remote_code=False)
        # The checkpoint stores RoPE settings in Transformers 5 format. Use the corresponding
        # settings explicitly with the Transformers 4 runtime shared with IndicTrans2.
        rope = backbone_config.rope_parameters
        backbone_config.global_rope_theta = rope["full_attention"]["rope_theta"]
        backbone_config.local_rope_theta = rope["sliding_attention"]["rope_theta"]
        backbone_config.reference_compile = False
        self.backbone = AutoModel.from_config(backbone_config, attn_implementation="sdpa", trust_remote_code=False)
        weights = load_file(str(path / "model.safetensors"), device="cpu")
        self.backbone.load_state_dict({key.removeprefix("backbone."): value for key, value in weights.items()
                                       if key.startswith("backbone.")})
        self.backbone.eval()
        self.head_weight = weights["head.weight"]
        self.head_bias = weights["head.bias"]

    def classify(self, text):
        ids = self.tokenizer(text, return_tensors="pt", max_length=MAX_TOKENS, truncation=True)
        truncated = len(self.tokenizer.encode(text, verbose=False)) > MAX_TOKENS
        with self.torch.inference_mode():
            output = self.backbone(input_ids=ids.input_ids, attention_mask=ids.attention_mask)
            hidden = output.last_hidden_state.float()
            mask = ids.attention_mask.unsqueeze(-1).float()
            pooled = (hidden[:, 0] + (hidden * mask).sum(1) / mask.sum(1).clamp(min=1)) / 2
            logits = self.torch.nn.functional.linear(pooled, self.head_weight, self.head_bias)[0]
            confidence, index = logits.softmax(dim=-1).max(dim=-1)
        return self.labels[index.item()], round(confidence.item(), 4), truncated


@lru_cache(maxsize=1)
def get_model():
    from huggingface_hub import snapshot_download

    path = snapshot_download(MODEL_ID, revision=MODEL_REVISION, local_files_only=True)
    return LocalSentimentModel(path)


def english_rules(text):
    positive = negative = 0
    for sentence in re.split(r"[.!?;\n,]+", text.casefold().replace("’", "'")):
        words = re.findall(r"[a-z]+(?:'[a-z]+)?", sentence)
        for index, word in enumerate(words):
            polarity = int(word in POSITIVE) - int(word in NEGATIVE)
            if polarity and NEGATIONS.intersection(words[max(0, index - 3):index]):
                polarity *= -1
            positive += polarity > 0
            negative += polarity < 0
    if positive and negative:
        return "mixed"
    if positive:
        return "positive"
    return "negative" if negative else "neutral"


def translate_sample(text, language, settings):
    if settings.AI_TRANSLATION_PROVIDER != "indictrans2":
        return None
    translator = get_translator(
        settings.AI_TRANSLATION_PROVIDER, settings.AI_TRANSLATION_CONCURRENCY,
        settings.AI_TRANSLATION_EN_INDIC_REVISION, settings.AI_TRANSLATION_INDIC_EN_REVISION,
    )
    request = TranslationRequest(
        source_language=language, target_languages=["en"], texts={"sample": text}, time_budget_seconds=12,
    )
    result = translator.try_translate(request)
    if result and isinstance(result.results[0], TranslationSuccess) and result.results[0].provider == "indictrans2":
        return result.results[0].texts["sample"]
    return None


def analyze_sentiment(copy, language, settings):
    text = plain_text(f"{copy.subject}\n{copy.content}").strip()
    reasons = []
    if not any(char.isalpha() for char in text):
        return SentimentFinding(label="undetermined", method="unavailable", analysis_language=language,
                                limitations=["No analyzable words remain after excluding links and placeholders."])

    if settings.AI_SENTIMENT_USE_MODEL:
        # Serialize cold loading and CPU work, with immediate fallback if the slot is occupied.
        if MODEL_LOCK.acquire(blocking=False):
            try:
                label, confidence, truncated = get_model().classify(text)
                limitations = ["This model score is uncalibrated for public campaign copy and can miss context or sarcasm."]
                if truncated:
                    limitations.append("Model input was truncated to 256 tokens.")
                return SentimentFinding(
                    label=label, method="multilingual_model", confidence=confidence,
                    confidence_kind="uncalibrated_model_score", model=MODEL_ID, revision=MODEL_REVISION,
                    analysis_language=language, limitations=limitations,
                )
            except Exception as exc:  # noqa: BLE001 - optional model libraries use different load and inference errors.
                logger.info("Local sentiment model unavailable (%s)", type(exc).__name__)
                reasons.append("The configured local model was unavailable.")
            finally:
                MODEL_LOCK.release()
        else:
            reasons.append("The configured local model was busy.")
    else:
        reasons.append("Multilingual inference is disabled in this installation.")

    method = "english_rules"
    if language != "en":
        sample = text[:1200].strip()
        if len(text) > len(sample):
            reasons.append("Fallback translation analyzes only the first 1,200 characters.")
        try:
            english = translate_sample(sample, language, settings)
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            logger.info("Sentiment fallback translation unavailable (%s)", type(exc).__name__)
            english = None
        if not english:
            return SentimentFinding(
                label="undetermined", method="unavailable", analysis_language=language,
                limitations=[*reasons, "Local English translation was unavailable. Tone signals are still available."],
            )
        text = english
        method = "translated_english_rules"
        reasons.append("Sentiment is estimated from a local English translation, which can shift meaning.")
    return SentimentFinding(
        label=english_rules(text), method=method, analysis_language="en", model="sandesh-english-rules-v1",
        limitations=[*reasons, "A small English lexicon gives a heuristic label without statistical confidence."],
    )
