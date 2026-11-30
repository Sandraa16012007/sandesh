"""Manually provision gated weights or check the offline CPU inference path."""
import argparse

from app.config import get_settings
from app.indictrans2 import IndicTrans2Provider
from app.schemas.translation import TranslationFailure, TranslationRequest
from app.translation import TranslationAdapter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("download", "verify"))
    args = parser.parse_args()
    settings = get_settings()
    provider = IndicTrans2Provider(
        settings.AI_TRANSLATION_EN_INDIC_REVISION, settings.AI_TRANSLATION_INDIC_EN_REVISION,
    )
    if args.action == "download":
        from huggingface_hub import snapshot_download

        for model_id, revision in provider.revisions.items():
            print(snapshot_download(model_id, revision=revision, token=True))
        return 0

    adapter = TranslationAdapter(provider, concurrency=1)
    examples = [
        ("en", ["hi", "ml", "bn", "mr"], "Please bring your identity card. Contact {{department}}."),
        ("hi", ["en", "mr"], "कृपया अपना पहचान पत्र लाएं।"),
    ]
    failed = False
    for source, targets, text in examples:
        response = adapter.try_translate(TranslationRequest(
            source_language=source, target_languages=targets, texts={"content": text},
        ))
        for result in response.results:
            print(result.model_dump_json())
            if isinstance(result, TranslationFailure):
                failed = True
            elif result.texts["content"] == text or (
                "{{department}}" in text and result.texts["content"].count("{{department}}") != 1
            ):
                print(f"Unexpected output for {source} → {result.language}")
                failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
