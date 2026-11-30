"""Download the pinned sentiment checkpoint explicitly, or verify it offline."""
import argparse

from app.sentiment import MODEL_FILES, MODEL_ID, MODEL_REVISION, get_model

EXAMPLES = {
    "en": "Thank you for your help. I'm very happy with the support.",
    "hi": "कार्यालय सोमवार को सुबह दस बजे खुलेगा।",
    "ml": "സഹായത്തിന് നന്ദി. എനിക്ക് വളരെ സന്തോഷമുണ്ട്.",
    "bn": "এই অভিজ্ঞতায় আমি খুব হতাশ।",
    "mr": "कार्यालय सोमवारी सकाळी दहा वाजता उघडेल.",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["download", "verify"])
    if parser.parse_args().action == "download":
        from huggingface_hub import snapshot_download

        snapshot_download(MODEL_ID, revision=MODEL_REVISION, allow_patterns=[*MODEL_FILES, "LICENSE", "NOTICE"])
        print(f"Cached {MODEL_ID}@{MODEL_REVISION}")
        return
    model = get_model()
    for language, text in EXAMPLES.items():
        label, score, truncated = model.classify(text)
        print(f"{language}: {label} ({score:.2f}, truncated={truncated})")


if __name__ == "__main__":
    main()
