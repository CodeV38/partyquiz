"""Безопасный импорт архивов .siq (SIGame) в вопросы и медиа."""
from __future__ import annotations

import io
import random
import re
import shutil
import uuid
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

ALLOWED_MEDIA_EXT = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".mp3",
    ".ogg",
    ".wav",
    ".m4a",
    ".mp4",
    ".webm",
}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
AUDIO_EXT = {".mp3", ".ogg", ".wav", ".m4a", ".mp4", ".webm"}
MAX_XML_BYTES = 10 * 1024 * 1024
CHUNK = 1024 * 1024


class SiqImportError(ValueError):
    """Архив не прошёл проверку безопасности или структуры."""


@dataclass
class SiqImportResult:
    questions: list[dict] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    extracted_files: list[Path] = field(default_factory=list)
    media_dir: Path | None = None

    def cleanup(self) -> None:
        if self.media_dir and self.media_dir.exists():
            shutil.rmtree(self.media_dir, ignore_errors=True)


def sanitize_member_path(name: str) -> PurePosixPath:
    """Проверяет имя файла в ZIP и возвращает нормализованный относительный путь."""
    if not name or "\x00" in name:
        raise SiqImportError("Пустое или некорректное имя файла в архиве")
    normalized = name.replace("\\", "/")
    if normalized.startswith("/"):
        raise SiqImportError(f"Абсолютный путь в архиве запрещён: {name}")
    # Диск Windows (C:/...) или UNC уже отсечены выше; проверяем двоеточие в первом сегменте.
    parts = [part for part in normalized.split("/") if part not in ("", ".")]
    if not parts:
        raise SiqImportError("Некорректный путь в архиве")
    if any(part == ".." for part in parts):
        raise SiqImportError(f"Path traversal в архиве запрещён: {name}")
    if ":" in parts[0]:
        raise SiqImportError(f"Диск в пути архива запрещён: {name}")
    return PurePosixPath(*parts)


def _read_limited(zf: zipfile.ZipFile, info: zipfile.ZipInfo, limit: int) -> bytes:
    with zf.open(info, "r") as handle:
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = handle.read(CHUNK)
            if not chunk:
                break
            total += len(chunk)
            if total > limit:
                raise SiqImportError(f"Файл {info.filename} превышает лимит {limit} байт")
            chunks.append(chunk)
        return b"".join(chunks)


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _atom_texts(atom: ET.Element) -> list[str]:
    texts: list[str] = []
    for item in atom.iter():
        if _local(item.tag) == "item":
            value = "".join(item.itertext()).strip()
            if value:
                texts.append(value)
    return texts


def _collect_say_text(container: ET.Element | None) -> str:
    if container is None:
        return ""
    parts: list[str] = []
    for atom in container.iter():
        if _local(atom.tag) != "atom":
            continue
        if (atom.get("type") or "").lower() in ("say", "voice", ""):
            parts.extend(_atom_texts(atom))
    return " ".join(parts).strip()


def _iter_questions(element: ET.Element):
    for node in element.iter():
        if _local(node.tag) == "question":
            yield node


def _extract_question(
    qnode: ET.Element,
    media_map: dict[str, str],
    media_by_basename: dict[str, str],
    category: str,
    difficulty: str,
    skipped: list[str],
) -> dict | None:
    text_parts: list[str] = []
    media_url: str | None = None
    media_type = "none"

    scenario = next((child for child in qnode if _local(child.tag) == "scenario"), None)
    if scenario is None:
        # Некоторые паки кладут атомы сценария напрямую в question.
        scenario = qnode
    for atom in scenario.iter():
        if _local(atom.tag) != "atom":
            continue
        atom_type = (atom.get("type") or "").lower()
        items = _atom_texts(atom)
        if atom_type in ("say", "voice", ""):
            text_parts.extend(items)
        elif atom_type in ("image", "audio", "video"):
            for item in items:
                key = item.replace("\\", "/").lstrip("./")
                url = media_map.get(key) or media_map.get(key.lower()) or media_by_basename.get(PurePosixPath(key).name.lower())
                if not url:
                    continue
                suffix = Path(key).suffix.lower()
                if suffix in IMAGE_EXT and media_type == "none":
                    media_type, media_url = "image", url
                elif suffix in AUDIO_EXT and media_type == "none":
                    media_type, media_url = "audio", url

    question_text = " ".join(" ".join(text_parts).split()).strip()
    if len(question_text) < 3:
        skipped.append("Вопрос без текста — пропущен")
        return None

    right = next((child for child in qnode if _local(child.tag) == "right"), None)
    correct = ""
    if right is not None:
        answer = next((n for n in right.iter() if _local(n.tag) == "answer"), None)
        correct = _collect_say_text(answer) if answer is not None else " ".join(
            "".join(n.itertext()).strip() for n in right.iter() if _local(n.tag) == "item"
        ).strip()
    if not correct:
        # Иногда правильный ответ хранится в <answer> без <atom type="say">.
        for n in qnode.iter():
            if _local(n.tag) == "answer" and (n.text or "").strip():
                correct = "".join(n.itertext()).strip()
                break
    if not correct:
        skipped.append(f"«{question_text[:50]}»: нет правильного ответа")
        return None

    wrong_answers: list[str] = []
    wrong_nodes = [child for child in qnode if _local(child.tag) == "wrong"]
    for wrong in wrong_nodes:
        for answer in wrong.iter():
            if _local(answer.tag) != "answer":
                continue
            value = _collect_say_text(answer)
            if not value:
                value = " ".join("".join(answer.itertext()).split()).strip()
            if value and value.casefold() != correct.casefold():
                if all(value.casefold() != existing.casefold() for existing in wrong_answers):
                    wrong_answers.append(value)

    if len(wrong_answers) < 3:
        skipped.append(f"«{question_text[:50]}»: недостаточно неверных ответов ({len(wrong_answers)})")
        return None

    options = [correct, *wrong_answers[:3]]
    random.Random(question_text).shuffle(options)
    try:
        points = max(100, int(float(qnode.get("price") or 1000)))
    except ValueError:
        points = 1000

    theme_name = None
    return {
        "category": category,
        "subcategory": theme_name,
        "difficulty": difficulty,
        "question_type": "multiple_choice",
        "text": question_text,
        "media_type": media_type,
        "media_url": media_url,
        "options": options,
        "correct_option_index": options.index(correct),
        "correct_answer_text": correct,
        "points": points,
        "source": "siq_import",
    }


def parse_siq_bytes(
    data: bytes,
    media_root: Path,
    *,
    category: str = "custom",
    difficulty: str = "medium",
    max_archive_mb: int = 50,
    max_unpacked_mb: int = 200,
    max_files: int = 500,
) -> SiqImportResult:
    """Проверяет .siq, распаковывает медиа в media_root и возвращает вопросы."""
    if len(data) > max_archive_mb * 1024 * 1024:
        raise SiqImportError(f"Архив больше {max_archive_mb} МБ")
    try:
        zf = zipfile.ZipFile(io.BytesIO(data), "r")
    except zipfile.BadZipFile as exc:
        raise SiqImportError("Файл не является корректным ZIP-архивом .siq") from exc

    with zf:
        infos = zf.infolist()
        if len(infos) > max_files:
            raise SiqImportError(f"В архиве слишком много файлов (лимит {max_files})")
        total_declared = 0
        xml_info: zipfile.ZipInfo | None = None
        media_infos: list[tuple[zipfile.ZipInfo, PurePosixPath]] = []

        for info in infos:
            path = sanitize_member_path(info.filename)
            if info.flag_bits & 0x1:
                raise SiqImportError("Зашифрованные файлы в архиве не поддерживаются")
            total_declared += max(0, info.file_size)
            if total_declared > max_unpacked_mb * 1024 * 1024:
                raise SiqImportError(f"Распакованный объём превышает {max_unpacked_mb} МБ")
            if info.is_dir():
                continue
            name_lower = path.name.lower()
            if name_lower == "content.xml":
                if xml_info is not None:
                    raise SiqImportError("В архиве несколько content.xml")
                xml_info = info
                continue
            if path.suffix.lower() in ALLOWED_MEDIA_EXT:
                media_infos.append((info, path))

        if xml_info is None:
            raise SiqImportError("В архиве нет content.xml")
        if xml_info.file_size > MAX_XML_BYTES:
            raise SiqImportError("content.xml слишком большой")
        xml_bytes = _read_limited(zf, xml_info, MAX_XML_BYTES)

        result = SiqImportResult()
        media_root.mkdir(parents=True, exist_ok=True)
        target_dir = media_root / f"siq_{uuid.uuid4().hex[:12]}"
        media_map: dict[str, str] = {}
        media_by_basename: dict[str, str] = {}
        total_actual = len(xml_bytes)

        try:
            if media_infos:
                target_dir.mkdir(parents=True, exist_ok=True)
            for info, path in media_infos:
                remaining_total = max_unpacked_mb * 1024 * 1024 - total_actual
                if remaining_total <= 0:
                    raise SiqImportError("Распакованный объём архива превышает лимит")
                payload = _read_limited(zf, info, min(25 * 1024 * 1024, remaining_total))
                total_actual += len(payload)
                new_name = f"{uuid.uuid4().hex[:16]}{path.suffix.lower()}"
                target = (target_dir / new_name).resolve()
                if target_dir.resolve() not in target.parents:
                    raise SiqImportError("Попытка выхода за пределы каталога медиа")
                target.write_bytes(payload)
                result.extracted_files.append(target)
                url = f"/media/{target_dir.name}/{new_name}"
                key = str(path).lower()
                media_map[key] = url
                media_map[str(path)] = url
                media_by_basename[path.name.lower()] = url
            result.media_dir = target_dir if media_infos else None

            try:
                root = ET.fromstring(xml_bytes)
            except ET.ParseError as exc:
                raise SiqImportError("Не удалось разобрать content.xml") from exc

            seen_texts: set[str] = set()
            for qnode in _iter_questions(root):
                # Определяем тему по ближайшему родителю <theme>, если он есть.
                item = _extract_question(qnode, media_map, media_by_basename, category, difficulty, result.skipped)
                if item is None:
                    continue
                key = item["text"].casefold()
                if key in seen_texts:
                    result.skipped.append(f"Дубликат внутри архива: «{item['text'][:50]}»")
                    continue
                seen_texts.add(key)
                result.questions.append(item)
        except Exception:
            if target_dir.exists():
                shutil.rmtree(target_dir, ignore_errors=True)
            raise

    return result
