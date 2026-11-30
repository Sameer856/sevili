"""Called during the image build. Downloads public weights without credentials."""

from app.audio import Models

if __name__ == "__main__":
    models = Models()
    models.load(allow_download=True)
    if any(value != "ready" for value in models.status.values()):
        raise SystemExit(
            "Model preparation failed. Check network access to TF Hub / Hugging Face, then rebuild."
        )
    print("YAMNet and multilingual Whisper are cached and ready.")
