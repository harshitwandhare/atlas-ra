import socket
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from atlas.ingest.pipeline import fetch_video_transcript, ingest
from atlas.ingest.procedures import extract_procedure
from atlas.memory.semantic import SemanticStore


def test_text_ingest_and_search(tmp_path):
    src = tmp_path / "notes.md"
    src.write_text("Wan 2.2 needs the 5B model for 10GB VRAM budgets.", encoding="utf-8")
    store = SemanticStore(str(tmp_path / "sem"))
    ingest(str(src), store)
    hits = store.search("what model fits a 10GB VRAM budget?")
    assert hits and "5B" in hits[0].text


def test_procedure_extraction_from_tutorial():
    transcript = """
    welcome to the tutorial
    1. Install Python 3.10 from python.org
    2. Clone the StreamDiffusion repository
    3. Run pip install -e . inside the venv
    4. Open the examples folder and run main.py
    """
    draft = extract_procedure(transcript)
    assert draft and "DRAFT" in draft and "Clone the StreamDiffusion" in draft


def test_no_procedure_in_prose():
    assert extract_procedure("This is just an essay about art history.") is None


def test_repeated_caption_lines_do_not_pass_min_steps():
    # Auto-captions repeat each line; three copies of one step is still one step.
    assert extract_procedure("Install the package now\n" * 3) is None


def test_procedure_extraction_handles_unclosed_tag_runs():
    # A line with many "<" and no closing ">" used to make the tag-stripping
    # regex backtrack quadratically. It should stay fast and just pass the
    # line through untouched by the tag stripper.
    hostile_line = "1. Install the tool " + "<" * 20000
    transcript = "\n".join(
        [
            hostile_line,
            "2. Clone the repository",
            "3. Run the setup script",
        ]
    )
    draft = extract_procedure(transcript)
    assert draft and "Install the tool" in draft


def test_fetch_video_transcript_rejects_url_with_unsafe_chars(tmp_path):
    # A URL containing a space fails the character allowlist check before
    # reaching subprocess, so subprocess is never called.
    hostile_url = "https://example.com/--exec=touch pwned"
    with patch("subprocess.run") as mock_run:
        result = fetch_video_transcript(hostile_url, str(tmp_path))
    assert result is None
    mock_run.assert_not_called()


def test_fetch_video_transcript_passes_url_after_double_dash(tmp_path):
    # A valid-character URL that starts with -- (percent-encoded path) must be
    # passed to yt-dlp after the -- separator, never as a flag.
    flag_like_url = "https://example.com/--exec%3Dtouch%20pwned"
    with patch("subprocess.run") as mock_run, patch("socket.getaddrinfo") as mock_dns:
        mock_dns.return_value = [(None, None, None, None, ("93.184.216.34", 0))]
        mock_run.return_value.returncode = 0
        fetch_video_transcript(flag_like_url, str(tmp_path))
    if mock_run.call_args is not None:
        cmd = mock_run.call_args[0][0]
        assert cmd[-2:] == ["--", flag_like_url]
        assert mock_run.call_args.kwargs.get("shell") is not True


def test_fetch_video_transcript_rejects_non_http_scheme(tmp_path):
    with patch("subprocess.run") as mock_run:
        result = fetch_video_transcript("file:///etc/passwd", str(tmp_path))

    assert result is None
    mock_run.assert_not_called()


@pytest.mark.parametrize("url", ["https://", "https:///watch?v=abc"])
def test_fetch_video_transcript_rejects_url_without_host(tmp_path, url):
    # "https://" dies at the character filter; "https:///x" passes it and has to
    # be caught by the netloc check instead.
    with patch("subprocess.run") as mock_run:
        result = fetch_video_transcript(url, str(tmp_path))

    assert result is None
    mock_run.assert_not_called()


def test_fetch_video_transcript_rejects_loopback_host(tmp_path):
    with patch("subprocess.run") as mock_run:
        result = fetch_video_transcript("http://127.0.0.1:8080/internal", str(tmp_path))

    assert result is None
    mock_run.assert_not_called()


@pytest.mark.parametrize("addr", ["100.100.100.200", "::ffff:100.100.100.200", "::ffff:127.0.0.1"])
def test_fetch_video_transcript_rejects_non_global_resolution(tmp_path, addr):
    infos = [(socket.AF_INET, socket.SOCK_STREAM, 0, "", (addr, 0))]
    with (
        patch("socket.getaddrinfo", return_value=infos),
        patch("subprocess.run") as mock_run,
    ):
        result = fetch_video_transcript("https://metadata.example/latest", str(tmp_path))

    assert result is None
    mock_run.assert_not_called()


def test_fetch_video_transcript_rejects_private_network_host(tmp_path):
    with patch("subprocess.run") as mock_run:
        result = fetch_video_transcript("http://10.0.0.5/metadata", str(tmp_path))

    assert result is None
    mock_run.assert_not_called()


def test_fetch_video_transcript_allows_public_host(tmp_path):
    with patch("subprocess.run") as mock_run, patch("socket.getaddrinfo") as mock_dns:
        mock_dns.return_value = [(2, 1, 6, "", ("93.184.216.34", 0))]
        mock_run.return_value.returncode = 0
        fetch_video_transcript("https://example.com/watch?v=abc", str(tmp_path))

    mock_run.assert_called_once()


def test_ingest_unsupported_format(tmp_path):
    src = tmp_path / "notes.xyz"
    src.write_text("some content", encoding="utf-8")
    store = SemanticStore(str(tmp_path / "sem"))
    doc = ingest(str(src), store)
    assert "[unsupported format" in doc.text
    assert ".xyz" in doc.text


def test_ingest_url_no_subtitles(tmp_path):
    store = SemanticStore(str(tmp_path / "sem"))
    with patch("atlas.ingest.pipeline.fetch_video_transcript", return_value=None):
        doc = ingest("https://example.com/watch?v=abc", store)
    assert "no subtitles found" in doc.text


def test_fetch_video_transcript_dns_failure(tmp_path):
    import socket

    with (
        patch("subprocess.run") as mock_run,
        patch("socket.getaddrinfo", side_effect=socket.gaierror("name not found")),
    ):
        result = fetch_video_transcript("https://unresolvable-host-xyz.example/v=1", str(tmp_path))

    assert result is None
    mock_run.assert_not_called()


def test_fetch_video_transcript_returns_none_when_ytdlp_fails(tmp_path):
    import subprocess

    with (
        patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 0))]),
        patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, "yt-dlp")),
    ):
        result = fetch_video_transcript("https://example.com/watch?v=abc", str(tmp_path))

    assert result is None


def _fake_ytdlp(*names):
    """Stand in for yt-dlp: write the named subtitle files next to the -o target."""

    def run(cmd, **kwargs):
        out = Path(cmd[cmd.index("-o") + 1]).parent
        for name in names:
            (out / name).write_text(name, encoding="utf-8")

    return run


def _fetch_with(tmp_path, *names):
    with (
        patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 0))]),
        patch("subprocess.run", side_effect=_fake_ytdlp(*names)),
    ):
        return fetch_video_transcript("https://example.com/watch?v=abc", str(tmp_path))


def test_fetch_video_transcript_returns_first_subtitle_file(tmp_path):
    result = _fetch_with(tmp_path, "b.srt", "a.srt")

    assert result is not None and result.name == "a.srt"


def test_fetch_video_transcript_ignores_earlier_downloads(tmp_path):
    first = _fetch_with(tmp_path, "aaa.srt")
    second = _fetch_with(tmp_path, "zzz.srt")

    assert first is not None and first.read_text(encoding="utf-8") == "aaa.srt"
    assert second is not None and second.read_text(encoding="utf-8") == "zzz.srt"


def test_fetch_video_transcript_without_subtitles_returns_none_and_cleans_up(tmp_path):
    (tmp_path / "stale.srt").write_text("another video", encoding="utf-8")

    assert _fetch_with(tmp_path) is None
    assert [p.name for p in tmp_path.iterdir()] == ["stale.srt"]


@pytest.mark.parametrize(
    ("suffix", "module", "hint"),
    [
        (".pdf", "pypdf", "pypdf"),
        (".pptx", "pptx", "python-pptx"),
        (".docx", "docx", "python-docx"),
    ],
)
def test_ingest_reports_missing_optional_dependency(tmp_path, monkeypatch, suffix, module, hint):
    # A None entry in sys.modules makes the import raise ImportError.
    monkeypatch.setitem(sys.modules, module, None)
    src = tmp_path / f"file{suffix}"
    src.write_bytes(b"")
    store = SemanticStore(str(tmp_path / "sem"))

    doc = ingest(str(src), store)

    assert f"install {hint}" in doc.text


def _stub_module(monkeypatch, name, **attrs):
    import types

    mod = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(mod, key, value)
    monkeypatch.setitem(sys.modules, name, mod)


def test_ingest_pdf_joins_pages_and_tolerates_empty_ones(tmp_path, monkeypatch):
    class _Page:
        def __init__(self, text):
            self._text = text

        def extract_text(self):
            return self._text

    class _Reader:
        def __init__(self, path):
            self.pages = [_Page("first page"), _Page(None), _Page("third page")]

    _stub_module(monkeypatch, "pypdf", PdfReader=_Reader)
    src = tmp_path / "notes.pdf"
    src.write_bytes(b"")

    doc = ingest(str(src), SemanticStore(str(tmp_path / "sem")))

    assert doc.text == "first page\n\nthird page"


def test_ingest_pptx_collects_only_text_shapes(tmp_path, monkeypatch):
    from types import SimpleNamespace as NS

    def _shape(text):
        return NS(has_text_frame=text is not None, text_frame=NS(text=text))

    slides = [NS(shapes=[_shape("Title"), _shape(None)]), NS(shapes=[_shape("Body")])]
    _stub_module(monkeypatch, "pptx", Presentation=lambda path: NS(slides=slides))
    src = tmp_path / "deck.pptx"
    src.write_bytes(b"")

    doc = ingest(str(src), SemanticStore(str(tmp_path / "sem")))

    assert doc.text == "Title\nBody"


def test_ingest_docx_joins_paragraphs(tmp_path, monkeypatch):
    from types import SimpleNamespace as NS

    paragraphs = [NS(text="one"), NS(text="two")]
    _stub_module(monkeypatch, "docx", Document=lambda path: NS(paragraphs=paragraphs))
    src = tmp_path / "memo.docx"
    src.write_bytes(b"")

    doc = ingest(str(src), SemanticStore(str(tmp_path / "sem")))

    assert doc.text == "one\ntwo"


def test_fetch_video_transcript_rejects_unparseable_address(tmp_path):
    infos = [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("not-an-address", 0))]
    with (
        patch("socket.getaddrinfo", return_value=infos),
        patch("subprocess.run") as mock_run,
    ):
        result = fetch_video_transcript("https://odd.example/video", str(tmp_path))

    assert result is None
    mock_run.assert_not_called()


def test_ingest_stores_procedure_draft_in_meta(tmp_path):
    src = tmp_path / "tutorial.md"
    src.write_text(
        "1. Install Python 3.10 from python.org\n"
        "2. Clone the StreamDiffusion repository\n"
        "3. Run pip install -e . inside the venv\n"
        "4. Open the examples folder and run main.py\n",
        encoding="utf-8",
    )
    store = SemanticStore(str(tmp_path / "sem"))
    doc = ingest(str(src), store)
    assert "Clone the StreamDiffusion" in doc.meta["procedure_draft"]


def test_ingest_plain_prose_has_no_procedure_draft(tmp_path):
    src = tmp_path / "essay.md"
    src.write_text("An essay about art history with no steps in it.", encoding="utf-8")
    store = SemanticStore(str(tmp_path / "sem"))
    doc = ingest(str(src), store)
    assert "procedure_draft" not in doc.meta
