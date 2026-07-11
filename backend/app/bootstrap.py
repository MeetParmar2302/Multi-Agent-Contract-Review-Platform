"""Process-wide bootstrap that must run before any networked library.

On corporate networks with TLS interception (e.g. an inspecting proxy), Python's
bundled CA set rejects the proxy's certificate, which breaks model downloads
from huggingface.co. `truststore` makes Python use the OS trust store (the
Windows certificate store), which already trusts the corporate root CA.
"""
from __future__ import annotations


def install() -> None:
    import logging
    import os

    # Quiet noisy, harmless warnings from optional deps.
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
    os.environ.setdefault("CHROMA_TELEMETRY_IMPL", "none")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

    # ChromaDB's anonymous-telemetry client logs a harmless error on every event
    # when the installed `posthog` version has a different `capture()` signature
    # ("capture() takes 1 positional argument but 3 were given"). No telemetry is
    # actually sent; mute the loggers so they don't clutter the console.
    for name in (
        "chromadb.telemetry",
        "chromadb.telemetry.product",
        "chromadb.telemetry.product.posthog",
    ):
        logging.getLogger(name).setLevel(logging.CRITICAL)

    try:
        import truststore

        truststore.inject_into_ssl()
    except Exception:
        # If truststore isn't available we silently continue; downloads will
        # only work on networks without TLS interception.
        pass
