"""
    @Author: JH9
    @Time: 2026/12/8
    @Desc: 
"""
import pytest

from app.services.chunking import clean_markdown, split_text


# ---------- clean_markdown ----------

def test_clean_removes_image():
    out = clean_markdown("前面 ![图](image-1.png) 后面")
    assert "image-1.png" not in out
    assert "前面" in out and "后面" in out


def test_clean_keeps_link_text():
    assert clean_markdown("见 [文档](https://x.com)") == "见 文档"


def test_clean_removes_code_fence():
    out = clean_markdown("```sql\nSELECT 1;\n```")
    assert "```" not in out
    assert "SELECT 1;" in out


# ---------- split_text ----------

def test_split_rejects_bad_args():
    with pytest.raises(ValueError):
        split_text("x" * 100, size=100, overlap=100)      # overlap >= size
    with pytest.raises(ValueError):
        split_text("x" * 100, size=0, overlap=0)          # size <= 0


def test_split_empty_returns_empty_list():
    assert split_text("", 200, 20) == []


def test_split_respects_size():
    text = "".join(f"[{i:03d}]" for i in range(120))
    chunks = split_text(text, size=200, overlap=30)
    assert all(len(c) <= 200 for c in chunks)
    assert len(chunks) >= 3


def test_split_has_overlap():
    text = "".join(f"[{i:03d}]" for i in range(120))
    chunks = split_text(text, size=200, overlap=30)
    for i in range(len(chunks) - 1):
        assert chunks[i][-30:] in chunks[i + 1][:60]


def test_split_loses_no_content():
    import re
    text = "".join(f"[{i:03d}]" for i in range(120))
    chunks = split_text(text, 200, 30)
    merged = chunks[0]
    for c in chunks[1:]:
        for k in range(min(len(merged), len(c)), 0, -1):
            if merged.endswith(c[:k]):
                merged += c[k:]
                break
        else:
            merged += c
    assert re.sub(r"\s", "", merged) == re.sub(r"\s", "", text)