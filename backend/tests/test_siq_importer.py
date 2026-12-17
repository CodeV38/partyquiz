"""Тесты безопасного импорта .siq."""
from __future__ import annotations

import io
import zipfile

import pytest

from app.services.siq_importer import SiqImportError, parse_siq_bytes, sanitize_member_path

SAMPLE_XML = """<?xml version="1.0" encoding="utf-8"?>
<package name="Test">
  <rounds>
    <round name="Раунд 1">
      <themes>
        <theme name="География">
          <questions>
            <question price="500">
              <scenario>
                <atom type="say"><item>Столица Франции?</item></atom>
                <atom type="image"><item>images/paris.jpg</item></atom>
              </scenario>
              <right><answer><atom type="say"><item>Париж</item></atom></answer></right>
              <wrong>
                <answer><atom type="say"><item>Лондон</item></atom></answer>
                <answer><atom type="say"><item>Берлин</item></atom></answer>
                <answer><atom type="say"><item>Мадрид</item></atom></answer>
              </wrong>
            </question>
          </questions>
        </theme>
      </themes>
    </round>
  </rounds>
</package>
"""


def build_zip(extra: dict[str, bytes] | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.xml", SAMPLE_XML.encode("utf-8"))
        zf.writestr("images/paris.jpg", b"\xff\xd8\xff\xd9fakejpeg")
        if extra:
            for name, data in extra.items():
                zf.writestr(name, data)
    return buf.getvalue()


def test_import_siq_parses_question_and_extracts_media(tmp_path):
    result = parse_siq_bytes(build_zip(), tmp_path, category="general", difficulty="easy")
    try:
        assert len(result.questions) == 1
        q = result.questions[0]
        assert q["text"] == "Столица Франции?"
        assert len(q["options"]) == 4
        assert q["options"][q["correct_option_index"]] == "Париж"
        assert q["correct_answer_text"] == "Париж"
        assert q["points"] == 500
        assert q["media_type"] == "image"
        assert q["media_url"].startswith("/media/siq_")
        assert q["source"] == "siq_import"
        assert len(result.extracted_files) == 1
        assert result.extracted_files[0].exists()
        assert result.media_dir is not None and result.media_dir.exists()
    finally:
        result.cleanup()
    assert not result.media_dir.exists()


def test_import_siq_skips_question_without_enough_wrong_answers(tmp_path):
    xml = SAMPLE_XML.replace(
        "<wrong>\n                <answer><atom type=\"say\"><item>Лондон</item></atom></answer>\n                <answer><atom type=\"say\"><item>Берлин</item></atom></answer>\n                <answer><atom type=\"say\"><item>Мадрид</item></atom></answer>\n              </wrong>",
        "<wrong><answer><atom type=\"say\"><item>Лондон</item></atom></answer></wrong>",
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.xml", xml.encode("utf-8"))
    result = parse_siq_bytes(buf.getvalue(), tmp_path)
    assert result.questions == []
    assert result.skipped and "недостаточно неверных ответов" in result.skipped[0].lower()


def test_zip_slip_is_rejected(tmp_path):
    with pytest.raises(SiqImportError):
        sanitize_member_path("../evil.txt")
    with pytest.raises(SiqImportError):
        sanitize_member_path("images/../../evil.txt")
    with pytest.raises(SiqImportError):
        sanitize_member_path("/absolute/path.jpg")
    with pytest.raises(SiqImportError):
        sanitize_member_path("C:/windows/evil.jpg")
    with pytest.raises(SiqImportError):
        parse_siq_bytes(build_zip({"../evil.txt": b"boom"}), tmp_path)
    assert not (tmp_path.parent / "evil.txt").exists()


def test_siq_limits_and_required_content(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("readme.txt", b"no content")
    with pytest.raises(SiqImportError, match="content.xml"):
        parse_siq_bytes(buf.getvalue(), tmp_path)

    with pytest.raises(SiqImportError, match="много файлов"):
        parse_siq_bytes(build_zip(), tmp_path, max_files=1)

    with pytest.raises(SiqImportError, match="больше"):
        parse_siq_bytes(build_zip(), tmp_path, max_archive_mb=0)
