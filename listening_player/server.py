"""Local HTTP Range streaming server and API for Synchronized Listening Player."""
from __future__ import annotations

import argparse
from contextlib import contextmanager, ExitStack
from email import policy
from email.parser import Parser
import io
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
import pathlib
import queue
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from typing import Callable
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

if __package__:
    from .scripts import document_text, question_parser
    from .scripts.directions import protect_narration
    from .scripts.languages import BY_CODE, LANGUAGES, SOURCES
else:
    from scripts import document_text, question_parser
    from scripts.directions import protect_narration
    from scripts.languages import BY_CODE, LANGUAGES, SOURCES

if getattr(sys, "frozen", False):
    PLAYER_DIR = pathlib.Path(sys.executable).resolve().parent
else:
    PLAYER_DIR = pathlib.Path(__file__).resolve().parent
WORKSPACE_DIR = PLAYER_DIR.parent
WEB_DIR = PLAYER_DIR / "web"
DATA_DIR = PLAYER_DIR / "data"
SUBTITLES_DIR = PLAYER_DIR / "subtitles"
RAW_DIR = PLAYER_DIR / "raw"
UPLOADS_DIR = PLAYER_DIR / "uploads"
JOBS_DIR = PLAYER_DIR / "jobs"
SCRIPTS_DIR = PLAYER_DIR / "scripts"
MODELS_DIR = PLAYER_DIR / "models"
DEFAULT_LOCAL_TRANSLATION_MODEL = MODELS_DIR / "Qwen2.5-1.5B-Instruct"
AUDIO_DIR = WORKSPACE_DIR / "真题与听力"
STATE_FILE = PLAYER_DIR / "server.state.json"
LOG_FILE = PLAYER_DIR / "server.log"
PROJECTS_FILE = PLAYER_DIR / "library_projects.json"
PROJECTS_LOCK = threading.RLock()
DEFAULT_CET6_PROJECT_ID = "proj_cet6"
PROJECT_ID_RE = re.compile(r"^proj_[a-z0-9_-]{3,48}$")
RESERVED_PROJECT_NAMES = {"未分类", "全部", "全部项目"}
NO_WINDOW_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)

DATES = ("2026-06", "2025-12", "2025-06", "2024-12", "2024-06", "2023-12")
SET_ID_RE = re.compile(r"^(?:[0-9]{4}-[0-9]{2}_set[12]|custom_[a-z0-9_-]{3,64})$")
JOB_ID_RE = re.compile(r"^job_[a-z0-9_-]{3,64}$")

ALLOWED_AUDIO_EXTS = {".mp3", ".m4a", ".wav", ".flac", ".ogg", ".aac", ".mp4", ".webm", ".opus"}
ALLOWED_TRANSLATE_MODES = {"local", "none", "openai"}
ALLOWED_QUESTION_EXTS = question_parser.ALLOWED_QUESTION_EXTS
MAX_TEXT_BYTES = document_text.MAX_TEXT_BYTES
BOUNDARY_LOCK = threading.Lock()
MAX_UPLOAD_BYTES = 250 * 1024 * 1024  # 250 MB

MIME_OVERRIDES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".srt": "text/plain; charset=utf-8",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".wav": "audio/wav",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
    ".aac": "audio/aac",
    ".mp4": "audio/mp4",
    ".webm": "audio/webm",
    ".opus": "audio/opus",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}


CONFIG_LOCAL_FILE = PLAYER_DIR / "config.local.json"


def _subprocess_win_kwargs() -> dict:
    if os.name == "nt" and NO_WINDOW_FLAGS:
        return {"creationflags": NO_WINDOW_FLAGS}
    return {}


def resolve_asr_python() -> str:
    env_py = os.environ.get("LISTENING_ASR_PYTHON", "").strip()
    if env_py and pathlib.Path(env_py).is_file():
        return env_py

    if CONFIG_LOCAL_FILE.is_file():
        try:
            cfg = json.loads(CONFIG_LOCAL_FILE.read_text(encoding="utf-8"))
            cfg_py = str(cfg.get("asr_python") or "").strip()
            if cfg_py and pathlib.Path(cfg_py).is_file():
                return cfg_py
        except Exception:
            pass

    for candidate in (
        PLAYER_DIR / ".venv" / "Scripts" / "python.exe",
        PLAYER_DIR / ".venv" / "bin" / "python",
        WORKSPACE_DIR / ".venv" / "Scripts" / "python.exe",
        WORKSPACE_DIR / ".venv" / "bin" / "python",
    ):
        if candidate.is_file():
            return str(candidate)

    if not getattr(sys, "frozen", False):
        exe_path = pathlib.Path(sys.executable)
        if exe_path.name.lower() == "pythonw.exe":
            sibling_py = exe_path.with_name("python.exe")
            if sibling_py.is_file():
                return str(sibling_py)
        return sys.executable

    for cmd_name in ("python", "python3"):
        found = shutil.which(cmd_name)
        if found:
            return found
    raise RuntimeError("未找到可用的外部 Python 环境，请在 listening_player/config.local.json 中配置 asr_python 或创建 .venv")


BROWSE_DIR_CALLBACK: Callable[[str | None], str] | None = None


TOKENIZER_MARKER_FILES = (
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.json",
    "source.spm",
    "spiece.model",
    "sentencepiece.bpe.model",
)


def _check_single_model_dir(model_dir: pathlib.Path) -> tuple[bool, str, dict]:
    """Validate whether model_dir is a usable local HuggingFace translation/LLM model directory."""
    if not model_dir.exists():
        return False, f"目录不存在：{model_dir}", {}
    if not model_dir.is_dir():
        return False, f"路径不是文件夹：{model_dir}", {}

    cfg_path = model_dir / "config.json"
    if not cfg_path.is_file():
        return False, "该目录下缺少 config.json，不是有效的本地模型目录", {}

    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, f"读取 config.json 失败：{exc}", {}

    model_type = str(cfg.get("model_type") or "").strip()
    architectures = [str(a) for a in (cfg.get("architectures") or []) if str(a).strip()]
    if model_type.lower() == "whisper" or any("SpeechSeq2Seq" in a or "Whisper" in a for a in architectures):
        return (
            False,
            "检测到这是语音识别（Whisper）模型，不能用于文本翻译；请选择如 Qwen2.5-1.5B-Instruct 等本地翻译/对话模型目录",
            {"model_type": model_type, "architectures": architectures},
        )

    weight_files = [
        p
        for p in model_dir.iterdir()
        if p.is_file()
        and (
            p.suffix.lower() in (".safetensors", ".bin")
            or p.name.endswith(".safetensors.index.json")
            or p.name.endswith(".bin.index.json")
        )
    ]
    if not weight_files:
        return (
            False,
            "该目录下未找到模型权重文件（*.safetensors 或 *.bin）",
            {"model_type": model_type, "architectures": architectures},
        )

    has_tokenizer = any((model_dir / name).is_file() for name in TOKENIZER_MARKER_FILES)
    if not has_tokenizer:
        return (
            False,
            "该目录下未找到分词器文件（tokenizer.json / tokenizer_config.json / vocab.json / source.spm）",
            {"model_type": model_type, "architectures": architectures},
        )

    total_bytes = sum(p.stat().st_size for p in weight_files if p.suffix.lower() in (".safetensors", ".bin"))
    size_gb = round(total_bytes / (1024 ** 3), 2)
    arch_label = architectures[0] if architectures else (model_type or "LocalModel")
    return (
        True,
        f"已检测到可用本地翻译模型：{model_dir.name}（{arch_label}，{size_gb:.2f} GB）",
        {"model_type": model_type, "architectures": architectures, "size_gb": size_gb},
    )


def discover_local_translation_models() -> list[dict]:
    found: list[dict] = []
    if not MODELS_DIR.is_dir():
        return found
    for child in sorted(MODELS_DIR.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        ok, _, info = _check_single_model_dir(child)
        if ok:
            found.append(
                {
                    "name": child.name,
                    "path": str(child.resolve()),
                    "model_type": info.get("model_type", ""),
                    "architectures": info.get("architectures", []),
                    "size_gb": info.get("size_gb", 0.0),
                }
            )
    return found


def inspect_local_translation_model(raw_path: str | None = None) -> dict:
    candidates = discover_local_translation_models()
    default_dir = DEFAULT_LOCAL_TRANSLATION_MODEL
    if not default_dir.is_dir() and candidates:
        default_dir = pathlib.Path(candidates[0]["path"])
    default_path = str(default_dir.resolve()) if default_dir.exists() else str(default_dir)

    chosen_str = (raw_path or "").strip() or default_path
    target = pathlib.Path(chosen_str)
    resolved_str = str(target.resolve()) if target.exists() else str(target)

    ok, msg, info = _check_single_model_dir(target)
    return {
        "ok": ok,
        "path": resolved_str,
        "default_path": default_path,
        "model_type": info.get("model_type", ""),
        "architectures": info.get("architectures", []),
        "size_gb": info.get("size_gb", 0.0),
        "message": msg,
        "candidates": candidates,
    }


def browse_local_directory(initial_dir: str | None = None) -> str:
    init_path = pathlib.Path(initial_dir.strip()) if (initial_dir or "").strip() else MODELS_DIR
    if not init_path.is_dir():
        init_path = MODELS_DIR if MODELS_DIR.is_dir() else PLAYER_DIR

    if BROWSE_DIR_CALLBACK is not None:
        return str(BROWSE_DIR_CALLBACK(str(init_path)) or "").strip()

    py_cmd = resolve_asr_python() if getattr(sys, "frozen", False) else sys.executable
    if getattr(sys, "frozen", False) and pathlib.Path(py_cmd).resolve() == pathlib.Path(sys.executable).resolve():
        raise RuntimeError("未找到可用的系统 Python，请手动粘贴或输入本地模型目录路径")

    helper_code = (
        "import json, sys, tkinter as tk; "
        "from tkinter import filedialog; "
        "root = tk.Tk(); root.withdraw(); "
        "root.attributes('-topmost', True); "
        "p = filedialog.askdirectory(initialdir=sys.argv[1], title='选择本地翻译模型目录'); "
        "root.destroy(); "
        "print(json.dumps({'path': p or ''}, ensure_ascii=False))"
    )
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(
        [py_cmd, "-c", helper_code, str(init_path)],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
        **_subprocess_win_kwargs(),
    )
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or "打开系统文件夹选择对话框失败").strip())
    raw_out = (proc.stdout or "").strip().splitlines()
    if not raw_out:
        return ""
    data = json.loads(raw_out[-1])
    return str(data.get("path") or "").strip()


def atomic_write_json(path: pathlib.Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + f".{os.getpid()}.{threading.get_ident()}.tmp")
    tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_path, path)


def guess_mime(path: pathlib.Path) -> str:
    ext = path.suffix.lower()
    if ext in MIME_OVERRIDES:
        return MIME_OVERRIDES[ext]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


def find_audio_rel(date: str, form: int) -> str | None:
    for ext in (".mp3", ".m4a"):
        candidate = AUDIO_DIR / date / f"第{form}套_听力{ext}"
        if candidate.is_file():
            return f"{date}/第{form}套_听力{ext}"
    return None


def encode_audio_url(audio_rel: str | None) -> str | None:
    if not audio_rel:
        return None
    return "/audio/" + urllib.parse.quote(audio_rel.replace("\\", "/"), safe="/")


def _collect_set_files(set_id: str) -> list[pathlib.Path]:
    """Collect all listening audio, transcript JSON, raw JSON, and SRT files owned by set_id."""
    if not SET_ID_RE.match(set_id):
        return []

    seen: set[pathlib.Path] = set()
    files: list[pathlib.Path] = []

    def add_if_file(p: pathlib.Path | None) -> None:
        if p is not None and p.is_file():
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                files.append(rp)

    data_path = DATA_DIR / f"{set_id}.json"
    srt_path = SUBTITLES_DIR / f"{set_id}.srt"
    raw_path = RAW_DIR / f"{set_id}.json"

    audio_rel = ""
    if data_path.is_file():
        try:
            payload = json.loads(data_path.read_text(encoding="utf-8"))
            audio_rel = str(payload.get("audio_rel") or "")
        except Exception:
            audio_rel = ""

    add_if_file(data_path)
    add_if_file(srt_path)
    add_if_file(raw_path)

    if set_id.startswith("custom_"):
        if audio_rel.startswith("uploads/"):
            cand = resolve_safe_path(UPLOADS_DIR, audio_rel[len("uploads/"):])
            if cand is not None and cand.suffix.lower() in ALLOWED_AUDIO_EXTS:
                add_if_file(cand)
        if UPLOADS_DIR.is_dir():
            for cand in UPLOADS_DIR.glob(f"{set_id}.*"):
                add_if_file(cand)
    else:
        date, _, form_str = set_id.partition("_set")
        if audio_rel:
            cand = resolve_safe_path(AUDIO_DIR, audio_rel)
            if cand is not None and cand.suffix.lower() in ALLOWED_AUDIO_EXTS:
                add_if_file(cand)
        if date and form_str.isdigit():
            form_num = int(form_str)
            for ext in (".mp3", ".m4a"):
                add_if_file(AUDIO_DIR / date / f"第{form_num}套_听力{ext}")

    return files


def delete_set_by_id(set_id: str) -> tuple[int, dict]:
    if not SET_ID_RE.fullmatch(set_id):
        return int(HTTPStatus.BAD_REQUEST), {"error": f"Invalid set_id: {set_id}"}

    # Check and delete under the same lock as fill admission and question writes.
    with BOUNDARY_LOCK, _edit_track(set_id) as writable:
        if not writable:
            return int(HTTPStatus.CONFLICT), {"error": f"{set_id} 正在处理中，请等待任务结束后再删除"}
        targets = _collect_set_files(set_id)
        if not targets:
            return int(HTTPStatus.NOT_FOUND), {"error": f"未找到曲目 {set_id} 的相关文件"}

        freed_bytes = 0
        removed: list[str] = []
        for target in targets:
            if target.is_file():
                sz = target.stat().st_size
                target.unlink()
                freed_bytes += sz
                removed.append(str(target))

    remove_set_project_assignment(set_id)

    return int(HTTPStatus.OK), {
        "deleted": set_id,
        "freed_bytes": freed_bytes,
        "removed_files": removed,
    }


def _resolve_existing_audio_rel(audio_rel: str | None) -> str | None:
    if not audio_rel:
        return None
    clean_rel = audio_rel.replace("\\", "/").lstrip("/")
    if clean_rel.startswith("uploads/"):
        target = resolve_safe_path(UPLOADS_DIR, clean_rel[len("uploads/"):])
    else:
        target = resolve_safe_path(AUDIO_DIR, clean_rel)
    if target is not None and target.is_file():
        return clean_rel
    return None


class UploadTooLarge(ValueError):
    pass


class MultipartReader:
    """Content-Length bounded multipart parser. Keep a possible split delimiter across reads."""
    def __init__(self, stream, length, boundary):
        if not boundary or len(boundary) > 70 or not re.fullmatch(r"[ -~]+", boundary):
            raise ValueError("无效的 multipart boundary")
        self.stream = stream
        self.remaining = length
        self.buf = bytearray()
        self.marker = b"--" + boundary.encode("ascii")

    def fill(self):
        chunk = self.stream.read(min(self.remaining, 256 * 1024)) if self.remaining else b""
        if not chunk:
            raise ValueError("表单数据不完整")
        self.remaining -= len(chunk)
        self.buf.extend(chunk)

    def copy_until(self, delimiter, dest, limit, *, boundary=False):
        total = 0
        while True:
            pos = self.buf.find(delimiter)
            if pos < 0:
                size = max(0, len(self.buf) - len(delimiter) + 1)
            else:
                size = pos
                if boundary:
                    end = pos + len(delimiter)
                    while len(self.buf) < end + 2:
                        self.fill()
                    if self.buf[end:end+2] not in (b"--", b"\r\n"):
                        # A boundary-like byte pattern in the audio, not a delimiter.
                        size, pos = pos + len(delimiter), -1
            total += size
            if total > limit:
                raise UploadTooLarge(f"上传的文件或字段超过 {limit // 1024} KB")
            dest.write(self.buf[:size])
            del self.buf[:size]
            if pos >= 0:
                del self.buf[:len(delimiter)]
                return total
            if len(self.buf) < len(delimiter):
                self.fill()

    def parse(self, job_id, set_id, files):
        fields = {}
        while len(self.buf) < len(self.marker) + 2:
            self.fill()
        if not self.buf.startswith(self.marker + b"\r\n"):
            raise ValueError("无效的表单开头")
        del self.buf[:len(self.marker)+2]
        for _ in range(32):
            header = io.BytesIO()
            self.copy_until(b"\r\n\r\n", header, 16384)
            part = Parser(policy=policy.default).parsestr(header.getvalue().decode("utf-8") + "\r\n\r\n")
            name = part.get_param("name", header="content-disposition")
            if not name or name in fields or name in files:
                raise ValueError("表单字段缺失或重复")
            delimiter = b"\r\n" + self.marker
            if name in ("audio", "transcript_file", "translation_file", "questions_file"):
                if set_id is None and name != "questions_file":
                    raise ValueError("此接口仅接受题目与解析文件")
                filename = pathlib.Path((part.get_filename() or "").replace("\\", "/")).name
                ext = pathlib.Path(filename).suffix.lower()
                if name == "audio":
                    if ext not in ALLOWED_AUDIO_EXTS:
                        raise ValueError("不支持的音频格式")
                    path = UPLOADS_DIR / (set_id + ext)
                    fields["filename"] = filename
                    limit = MAX_UPLOAD_BYTES
                elif not filename:
                    self.copy_until(delimiter, io.BytesIO(), 0, boundary=True)
                    path = None
                else:
                    if name == "questions_file":
                        if ext not in ALLOWED_QUESTION_EXTS:
                            raise ValueError("题目与解析仅支持 Word（DOCX、DOC）、PDF、TXT、MD、JSON")
                    elif ext not in document_text.TEXT_EXTS:
                        raise ValueError("原文和译文仅支持 Word（DOCX、DOC）、PDF、TXT、SRT、VTT")
                    path = JOBS_DIR / f"{job_id}_{name}{ext}"
                    limit = MAX_TEXT_BYTES
                if path:
                    # The ASR worker can run in a different Python environment. Only
                    # pass it normalized UTF-8 text; never persist the binary document.
                    document = None
                    if ext in document_text.DOCUMENT_EXTS:
                        buf = io.BytesIO()
                        self.copy_until(delimiter, buf, limit, boundary=True)
                        try:
                            document = document_text.extract_document(
                                buf.getvalue(), ext, questions=name == "questions_file")
                        except document_text.DocumentError as exc:
                            label = {"questions_file": "题目", "transcript_file": "原文", "translation_file": "译文"}[name]
                            raise ValueError(f"{label}：{exc}") from exc
                        path = path.with_suffix(".txt")
                    with path.open("xb") as dest:
                        files[name] = path
                        if document is not None:
                            dest.write(document.encode("utf-8"))
                        elif not self.copy_until(delimiter, dest, limit, boundary=True):
                            raise ValueError("上传文件为空")
            else:
                value = io.BytesIO()
                self.copy_until(delimiter, value, 16384, boundary=True)
                fields[name] = value.getvalue().decode("utf-8-sig").strip()
            if self.buf.startswith(b"--"):
                while self.remaining:
                    self.buf.clear()
                    self.fill()
                return fields
            del self.buf[:2]
        raise ValueError("表单字段过多")


def track_metadata(payload, default_mode):
    questions = payload.get("questions") if isinstance(payload.get("questions"), dict) else {}
    return {
        "question_count": len(questions),
        "has_answers": any(isinstance(q, dict) and bool(str(q.get("answer") or "").strip())
                           for q in questions.values()),
        "source_lang": payload.get("source_lang") or "en",
        "target_lang": payload.get("target_lang", "zh"),
        "import_mode": payload.get("import_mode") or default_mode,
        "has_translation": any(str(s.get("zh") or "").strip() for s in payload.get("segments") or []
                               if isinstance(s, dict)),
    }


def _default_projects_store() -> dict:
    now_iso = datetime.now().isoformat(timespec="seconds")
    return {
        "version": 1,
        "projects": [
            {
                "id": DEFAULT_CET6_PROJECT_ID,
                "name": "六级真题",
                "created_at": now_iso,
            }
        ],
        "assignments": {},
    }


def save_projects_store(store: dict) -> None:
    with PROJECTS_LOCK:
        atomic_write_json(PROJECTS_FILE, store)


def load_projects_store() -> dict:
    with PROJECTS_LOCK:
        if not PROJECTS_FILE.is_file():
            store = _default_projects_store()
            save_projects_store(store)
            return store
        try:
            raw = json.loads(PROJECTS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return _default_projects_store()
        if not isinstance(raw, dict):
            return _default_projects_store()

        projects: list[dict] = []
        seen_pids: set[str] = set()
        raw_projects = raw.get("projects")
        if isinstance(raw_projects, list):
            for entry in raw_projects:
                if not isinstance(entry, dict):
                    continue
                pid = str(entry.get("id") or "").strip()
                name = " ".join(str(entry.get("name") or "").split())[:60]
                if not pid or not PROJECT_ID_RE.fullmatch(pid) or not name or pid in seen_pids:
                    continue
                seen_pids.add(pid)
                projects.append(
                    {
                        "id": pid,
                        "name": name,
                        "created_at": str(entry.get("created_at") or ""),
                    }
                )

        assignments: dict[str, str] = {}
        raw_assign = raw.get("assignments")
        if isinstance(raw_assign, dict):
            for k, v in raw_assign.items():
                sid = str(k or "").strip()
                pid = str(v or "").strip()
                if SET_ID_RE.fullmatch(sid) and (pid == "" or PROJECT_ID_RE.fullmatch(pid)):
                    assignments[sid] = pid

        return {
            "version": 1,
            "projects": projects,
            "assignments": assignments,
        }


def resolve_set_project(set_id: str, is_custom: bool, store: dict) -> tuple[str, str]:
    proj_map = {p["id"]: p["name"] for p in store["projects"]}
    if set_id in store["assignments"]:
        pid = str(store["assignments"][set_id] or "")
        return (pid, proj_map[pid]) if pid in proj_map else ("", "")
    if not is_custom and DEFAULT_CET6_PROJECT_ID in proj_map:
        return DEFAULT_CET6_PROJECT_ID, proj_map[DEFAULT_CET6_PROJECT_ID]
    return "", ""


def _validate_project_name(raw_name: object, store: dict, *, exclude_id: str = "") -> str:
    name = " ".join(str(raw_name or "").split()).strip()
    if not name:
        raise ValueError("项目名称不能为空")
    if len(name) > 60:
        raise ValueError("项目名称不能超过 60 个字符")
    if name in RESERVED_PROJECT_NAMES:
        raise ValueError(f"“{name}”为系统保留分组名称，请使用其他名称")
    lower_name = name.casefold()
    for p in store["projects"]:
        if p["id"] != exclude_id and str(p["name"]).casefold() == lower_name:
            raise ValueError(f"已存在同名项目“{p['name']}”")
    return name


def _build_raw_sets_catalog() -> list[dict]:
    catalog: list[dict] = []

    # Official CET-6 exam sets (skip if both data and audio have been deleted)
    for date in DATES:
        year, month = date.split("-")
        for form in (1, 2):
            set_id = f"{date}_set{form}"
            default_title = f"{year} 年 {int(month)} 月六级听力第 {form} 套"
            data_path = DATA_DIR / f"{set_id}.json"
            srt_path = SUBTITLES_DIR / f"{set_id}.srt"

            payload = {}
            ready = False
            title = default_title
            duration = None
            segment_count = 0
            audio_rel = find_audio_rel(date, form)

            if data_path.is_file():
                try:
                    payload = json.loads(data_path.read_text(encoding="utf-8"))
                    segments = payload.get("segments")
                    if isinstance(segments, list) and len(segments) > 0:
                        ready = True
                        segment_count = len(segments)
                    title = payload.get("title") or default_title
                    duration = payload.get("duration")
                    if payload.get("audio_rel"):
                        audio_rel = payload["audio_rel"]
                except Exception:
                    ready = False

            valid_audio_rel = _resolve_existing_audio_rel(audio_rel)
            if not ready and not valid_audio_rel:
                continue

            size_bytes = sum(p.stat().st_size for p in _collect_set_files(set_id) if p.is_file())
            catalog.append(
                {
                    "set_id": set_id,
                    "date": date,
                    "form": form,
                    "title": title,
                    "ready": ready,
                    "duration": duration,
                    "segment_count": segment_count,
                    "has_srt": srt_path.is_file(),
                    "has_audio": bool(valid_audio_rel),
                    "audio_url": encode_audio_url(valid_audio_rel),
                    **track_metadata(payload, "official"),
                    "is_custom": False,
                    "size_bytes": size_bytes,
                }
            )

    # Custom user-imported audio sets (newest first)
    custom_items: list[dict] = []
    if DATA_DIR.is_dir():
        for data_path in DATA_DIR.glob("custom_*.json"):
            set_id = data_path.stem
            if not SET_ID_RE.match(set_id):
                continue
            try:
                payload = json.loads(data_path.read_text(encoding="utf-8"))
            except Exception:
                continue

            segments = payload.get("segments")
            ready = isinstance(segments, list) and len(segments) > 0
            segment_count = len(segments) if isinstance(segments, list) else 0
            valid_audio_rel = _resolve_existing_audio_rel(payload.get("audio_rel"))
            srt_path = SUBTITLES_DIR / f"{set_id}.srt"
            created_at = str(payload.get("created_at") or "")
            size_bytes = sum(p.stat().st_size for p in _collect_set_files(set_id) if p.is_file())
            custom_items.append(
                {
                    "set_id": set_id,
                    "date": None,
                    "form": None,
                    "title": payload.get("title") or set_id,
                    "ready": ready,
                    "duration": payload.get("duration"),
                    "segment_count": segment_count,
                    "has_srt": srt_path.is_file(),
                    "has_audio": bool(valid_audio_rel),
                    "audio_url": encode_audio_url(valid_audio_rel),
                    **track_metadata(payload, "asr"),
                    "is_custom": True,
                    "created_at": created_at,
                    "source_filename": payload.get("source_filename") or "",
                    "size_bytes": size_bytes,
                }
            )

    custom_items.sort(key=lambda item: (item.get("created_at") or "", item["set_id"]), reverse=True)
    return catalog + custom_items


def build_catalog_with_projects() -> tuple[list[dict], list[dict]]:
    raw_items = _build_raw_sets_catalog()
    store = load_projects_store()
    counts: dict[str, int] = {}
    for item in raw_items:
        pid, pname = resolve_set_project(item["set_id"], bool(item.get("is_custom")), store)
        item["project_id"] = pid
        item["project_name"] = pname
        if pid:
            counts[pid] = counts.get(pid, 0) + 1
    projects_out = [
        {
            "id": p["id"],
            "name": p["name"],
            "created_at": p.get("created_at", ""),
            "track_count": counts.get(p["id"], 0),
        }
        for p in store["projects"]
    ]
    return raw_items, projects_out


def build_sets_catalog() -> list[dict]:
    return build_catalog_with_projects()[0]


def _known_valid_set_ids() -> set[str]:
    return {item["set_id"] for item in _build_raw_sets_catalog()} | JOB_MANAGER.active_set_ids()


def create_project(raw_name: object, initial_set_ids: list | None = None) -> tuple[dict, list[str]]:
    with PROJECTS_LOCK:
        store = load_projects_store()
        name = _validate_project_name(raw_name, store)
        pid = f"proj_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(4)}"
        proj = {
            "id": pid,
            "name": name,
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
        store["projects"].append(proj)
        moved_ids: list[str] = []
        if initial_set_ids:
            known = _known_valid_set_ids()
            seen: set[str] = set()
            for raw_sid in initial_set_ids:
                sid = str(raw_sid or "").strip()
                if sid and sid not in seen and SET_ID_RE.fullmatch(sid) and sid in known:
                    seen.add(sid)
                    store["assignments"][sid] = pid
                    moved_ids.append(sid)
        save_projects_store(store)
        return dict(proj), moved_ids


def rename_project(project_id: str, raw_name: object) -> dict:
    with PROJECTS_LOCK:
        clean_pid = str(project_id or "").strip()
        store = load_projects_store()
        target = next((p for p in store["projects"] if p["id"] == clean_pid), None)
        if target is None:
            raise LookupError("未找到指定的项目")
        target["name"] = _validate_project_name(raw_name, store, exclude_id=clean_pid)
        save_projects_store(store)
        return dict(target)


def reorder_projects(ordered_ids: list) -> list[dict]:
    with PROJECTS_LOCK:
        store = load_projects_store()
        by_id = {p["id"]: p for p in store["projects"]}
        new_list: list[dict] = []
        seen: set[str] = set()
        for raw_pid in (ordered_ids if isinstance(ordered_ids, list) else []):
            pid = str(raw_pid or "").strip()
            if pid in by_id and pid not in seen:
                seen.add(pid)
                new_list.append(by_id[pid])
        for p in store["projects"]:
            if p["id"] not in seen:
                new_list.append(p)
        store["projects"] = new_list
        save_projects_store(store)
        return list(store["projects"])


def delete_project(project_id: str) -> dict:
    with PROJECTS_LOCK:
        clean_pid = str(project_id or "").strip()
        store = load_projects_store()
        idx = next((i for i, p in enumerate(store["projects"]) if p["id"] == clean_pid), -1)
        if idx < 0:
            raise LookupError("未找到指定的项目")
        raw_items = _build_raw_sets_catalog()
        for item in raw_items:
            resolved_pid, _ = resolve_set_project(item["set_id"], bool(item.get("is_custom")), store)
            if resolved_pid == clean_pid:
                store["assignments"][item["set_id"]] = ""
        for sid, val in list(store["assignments"].items()):
            if val == clean_pid:
                store["assignments"][sid] = ""
        deleted_proj = dict(store["projects"].pop(idx))
        save_projects_store(store)
        return deleted_proj


def move_sets_to_project(raw_set_ids: list, target_project_id: str) -> tuple[list[str], str, str]:
    with PROJECTS_LOCK:
        store = load_projects_store()
        clean_pid = str(target_project_id or "").strip()
        if clean_pid:
            target = next((p for p in store["projects"] if p["id"] == clean_pid), None)
            if target is None:
                raise LookupError("目标项目不存在")
            proj_name = target["name"]
        else:
            proj_name = "未分类"
        known = _known_valid_set_ids()
        moved_ids: list[str] = []
        seen: set[str] = set()
        for raw_sid in (raw_set_ids if isinstance(raw_set_ids, list) else []):
            sid = str(raw_sid or "").strip()
            if sid and sid not in seen and SET_ID_RE.fullmatch(sid) and sid in known:
                seen.add(sid)
                store["assignments"][sid] = clean_pid
                moved_ids.append(sid)
        if not moved_ids:
            raise ValueError("未找到可移动的有效音频曲目")
        save_projects_store(store)
        return moved_ids, clean_pid, proj_name


def remove_set_project_assignment(set_id: str) -> None:
    with PROJECTS_LOCK:
        if PROJECTS_FILE.is_file():
            store = load_projects_store()
            if set_id in store["assignments"]:
                store["assignments"].pop(set_id, None)
                save_projects_store(store)


def _track_lock(set_id: str) -> pathlib.Path:
    # New imports already use job_<stamp> for custom_<stamp>. A later fill has
    # a distinct job ID, but must still exclude edits to the original track.
    return JOBS_DIR / ("job_" + set_id.removeprefix("custom_") + ".lock")


def _claim_job(path: pathlib.Path):
    """Hold a non-blocking lease across atomic status replacements and worker startup."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lease = path.with_suffix(".lock").open("a+b")
    try:
        if os.name == "nt":
            import msvcrt
            lease.seek(0)
            msvcrt.locking(lease.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if not os.path.samestat(os.fstat(lease.fileno()), os.stat(lease.name)):
                raise BlockingIOError("Track lease changed")
    except OSError:
        lease.close()
        raise
    return lease


def _release_job(lease) -> None:
    # Windows denies unlink of an open file. On POSIX unlink while still
    # holding the lock so that we cannot remove a subsequent owner's lease.
    if os.name == "nt":
        lease.close()
    try:
        pathlib.Path(lease.name).unlink(missing_ok=True)
    except OSError:
        pass
    finally:
        lease.close()


@contextmanager
def _edit_track(set_id: str):
    """Hold the same lease as an import/fill for the entire read-modify-write."""
    if not set_id.startswith("custom_"):
        yield True
        return
    try:
        lease = _claim_job(_track_lock(set_id))
    except OSError:
        yield False
        return
    try:
        yield True
    finally:
        _release_job(lease)


def _upload_identity(path: pathlib.Path) -> list:
    stat = path.stat()
    return [path.name, stat.st_ino, stat.st_size, stat.st_mtime_ns]


def _discard_queued_import(job: dict) -> None:
    """Only a new, never-started import owns a disposable copy. Old records lack proof."""
    sid = job["set_id"]
    identity = job.get("queued_upload")
    if (job.get("kind") == "fill" or job.get("import_mode") == "fill"
            or sid != "custom_" + job["job_id"][4:] or not isinstance(identity, list)
            or not identity or not isinstance(identity[0], str)):
        return
    ext = pathlib.Path(identity[0]).suffix
    if ext not in ALLOWED_AUDIO_EXTS or identity[0] != sid + ext:
        return
    audio = UPLOADS_DIR / identity[0]
    if ((DATA_DIR / (sid + ".json")).exists() or (SUBTITLES_DIR / (sid + ".srt")).exists()
            or audio.is_symlink() or not audio.is_file() or _upload_identity(audio) != identity):
        return
    audio.unlink()
    remove_set_project_assignment(sid)


class JobManager:
    """Serial single-GPU worker queue for background audio import jobs."""

    def __init__(self) -> None:
        self._queue: queue.Queue[dict] = queue.Queue()
        self._lock = threading.Lock()
        self._live_job_ids: set[str] = set()
        self._live_set_jobs: dict[str, str] = {}
        self._worker_started = False

    def _ensure_worker(self) -> None:
        with self._lock:
            if not self._worker_started:
                t = threading.Thread(target=self._worker_loop, name="audio-import-worker", daemon=True)
                t.start()
                self._worker_started = True

    def is_set_busy(self, set_id: str) -> bool:
        if not _track_lock(set_id).exists():
            return False
        with _edit_track(set_id) as writable:
            return not writable

    def has_active_jobs(self) -> bool:
        with self._lock:
            return bool(self._live_job_ids)

    def active_set_ids(self) -> set[str]:
        with self._lock:
            return set(self._live_set_jobs.keys())

    def submit_fill(self, set_id: str) -> tuple[int, dict]:
        """Queue local translation only. Never create a track or re-upload its files."""
        if not SET_ID_RE.fullmatch(set_id):
            return 400, {"error": "无效的曲目编号"}
        if not set_id.startswith("custom_"):
            return 403, {"error": "仅支持为自己导入的曲目补译"}
        path = DATA_DIR / f"{set_id}.json"
        with BOUNDARY_LOCK, ExitStack() as cleanup:
            try:
                lease = _claim_job(_track_lock(set_id))
            except (BlockingIOError, PermissionError):
                return 409, {"error": "该曲目正在处理中，请等待任务完成"}
            cleanup.callback(_release_job, lease)
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
            except FileNotFoundError:
                return 404, {"error": "找不到对应的曲目数据"}
            except (ValueError, OSError):
                return 400, {"error": "无法读取曲目数据，请核对文件"}
            if not isinstance(data, dict) or data.get("set_id") != set_id:
                return 400, {"error": "曲目数据与编号不匹配"}
            source, target = data.get("source_lang"), data.get("target_lang")
            if not all(isinstance(code, str) and code in BY_CODE for code in (source, target)):
                return 400, {"error": "曲目缺少有效的原文或译文语种"}
            if source == target:
                return 400, {"error": "原文和译文语种相同，无需补译"}
            segments = data.get("segments")
            if not isinstance(segments, list) or not all(
                isinstance(s, dict) and isinstance(s.get("en"), str) and isinstance(s.get("zh") or "", str)
                for s in segments
            ):
                return 400, {"error": "曲目字幕格式无效"}
            if not any(s["en"].strip() and not (s.get("zh") or "").strip() for s in segments):
                return 400, {"error": "没有需要补译的句子"}
            audio_rel = str(data.get("audio_rel") or "").replace("\\", "/")
            audio = (resolve_safe_path(UPLOADS_DIR, audio_rel[len("uploads/"):])
                     if audio_rel.startswith("uploads/") else None)
            if audio is None or not audio.is_file() or audio.suffix.lower() not in ALLOWED_AUDIO_EXTS:
                return 404, {"error": "找不到对应的音频文件"}
            model = inspect_local_translation_model()
            if not model["ok"]:
                return 400, {"error": model["message"]}
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + secrets.token_hex(6)
            job = self.submit(
                job_id="job_" + stamp, set_id=set_id, title=str(data.get("title") or set_id),
                source_filename=str(data.get("source_filename") or audio.name),
                audio_path=audio, audio_rel=audio_rel, source_lang=source, target_lang=target,
                translate_mode="local", local_model_path=model["path"], fill_missing=True, lease=lease,
            )
            cleanup.pop_all()  # The worker now owns this lease.
        return 202, job

    def submit(
        self,
        *,
        job_id: str,
        set_id: str,
        title: str,
        source_filename: str,
        audio_path: pathlib.Path,
        audio_rel: str,
        translate_mode: str,
        local_model_path: str = "",
        api_base: str = "",
        api_key: str = "",
        api_model: str = "",
        source_lang: str = "auto",
        target_lang: str = "zh",
        project_id: str = "",
        transcript_file: pathlib.Path | None = None,
        translation_file: pathlib.Path | None = None,
        questions_file: pathlib.Path | None = None,
        fill_missing: bool = False,
        lease=None,
    ) -> dict:
        JOBS_DIR.mkdir(parents=True, exist_ok=True)
        now_iso = datetime.now().isoformat(timespec="seconds")
        import_mode = "fill" if fill_missing else document_text.import_mode(transcript_file)
        initial = {
            "source_lang": source_lang,
            "detected_lang": "" if source_lang == "auto" else source_lang,
            "target_lang": target_lang,
            "project_id": project_id,
            "import_mode": import_mode,
            "has_transcript_file": bool(transcript_file),
            "has_translation_file": bool(translation_file),
            "has_questions_file": bool(questions_file),
            "job_id": job_id,
            "set_id": set_id,
            "title": title,
            "source_filename": source_filename,
            "translate_mode": translate_mode,
            "local_model_path": local_model_path,
            "status": "queued",
            "stage": "queued",
            "progress": 2,
            "message": "已加入处理队列，等待执行...",
            "created_at": now_iso,
            "updated_at": now_iso,
        }
        if fill_missing:
            initial.update(kind="fill", message="已加入本地补译队列")
        elif audio_path.parent == UPLOADS_DIR:
            initial["queued_upload"] = _upload_identity(audio_path)
        status_path = JOBS_DIR / f"{job_id}.json"

        task = {
            "fill_missing": fill_missing,
            "source_lang": source_lang,
            "target_lang": target_lang,
            "transcript_file": transcript_file,
            "translation_file": translation_file,
            "questions_file": questions_file,
            "job_id": job_id,
            "set_id": set_id,
            "title": title,
            "source_filename": source_filename,
            "audio_path": audio_path,
            "audio_rel": audio_rel,
            "translate_mode": translate_mode,
            "local_model_path": local_model_path,
            "api_base": api_base,
            "api_key": api_key,
            "api_model": api_model,
            "status_path": status_path,
        }
        self._ensure_worker()
        task["lease"] = lease or _claim_job(_track_lock(set_id))
        try:
            with self._lock:
                # Pollers must not reconcile a new status before the job is registered.
                atomic_write_json(status_path, initial)
                self._live_job_ids.add(job_id)
                self._live_set_jobs[set_id] = job_id
        except OSError:
            if lease is None:
                _release_job(task["lease"])
            raise
        self._queue.put(task)
        return initial

    @staticmethod
    def _read_job(path: pathlib.Path) -> dict | None:
        # Uploads such as job_..._questions_file.json live alongside real statuses.
        if path.stem.endswith(("_questions_file", "_transcript_file", "_translation_file")):
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            return None
        if (not isinstance(data, dict) or data.get("job_id") != path.stem
                or not isinstance(data.get("set_id"), str) or not SET_ID_RE.fullmatch(data["set_id"])
                or data.get("status") not in ("queued", "running", "done", "error")
                or not isinstance(data.get("created_at", ""), str)):
            return None
        return data

    def _read_and_reconcile_job(self, path: pathlib.Path) -> dict | None:
        # Take the liveness snapshot before reading: a worker can finish and
        # remove its ID between the file read and the liveness check.
        with self._lock:
            is_live = path.stem in self._live_job_ids
        data = self._read_job(path)
        if not data or is_live or data["status"] not in ("queued", "running"):
            return data
        try:
            lease = _claim_job(_track_lock(data["set_id"]))
        except OSError:
            return data  # Another server may still own this queue or worker.
        try:
            # A worker may have completed since the first read.
            data = self._read_job(path)
            if not data or data["status"] not in ("queued", "running"):
                return data
            if data["status"] == "queued" and data.get("stage") == "queued" and data.get("queued_upload"):
                _discard_queued_import(data)
                for field in ("transcript_file", "translation_file", "questions_file"):
                    for attachment in JOBS_DIR.glob(f"{path.stem}_{field}.*"):
                        attachment.unlink(missing_ok=True)
            data.update(status="error", stage="error", message="任务已中断",
                        updated_at=datetime.now().isoformat(timespec="seconds"))
            data["error"] = ("本地补译已中断，请重试。" if data.get("kind") == "fill"
                             else "服务曾经重启或退出，该后台导入任务已中断，请重新导入。")
            atomic_write_json(path, data)
        except OSError:
            # Leave the on-disk status available for a later retry.
            data.update(status="error", stage="error", error="中断任务清理失败，请检查文件权限。")
        finally:
            _release_job(lease)
        return data

    def get_job(self, job_id: str) -> dict | None:
        if not JOB_ID_RE.match(job_id):
            return None
        path = JOBS_DIR / f"{job_id}.json"
        if not path.is_file():
            return None
        return self._read_and_reconcile_job(path)

    def list_jobs(self, limit: int = 20) -> list[dict]:
        if not JOBS_DIR.is_dir():
            return []
        jobs: list[dict] = []
        for path in JOBS_DIR.glob("job_*.json"):
            if not JOB_ID_RE.match(path.stem):
                continue
            item = self._read_and_reconcile_job(path)
            if item is not None:
                jobs.append(item)
        jobs.sort(key=lambda j: (j.get("created_at") or "", j.get("job_id") or ""), reverse=True)
        return jobs[:limit]

    def _worker_loop(self) -> None:
        while True:
            task = self._queue.get()
            job_id = task["job_id"]
            set_id = task["set_id"]
            status_path: pathlib.Path = task["status_path"]
            audio_path: pathlib.Path = task["audio_path"]
            try:
                cmd = [
                    resolve_asr_python(),
                    str(SCRIPTS_DIR / "import_audio.py"),
                    "--audio",
                    str(audio_path),
                    "--set-id",
                    set_id,
                    "--title=" + task["title"],
                    "--audio-rel",
                    task["audio_rel"],
                    "--source-filename=" + task["source_filename"],
                    "--job-id",
                    job_id,
                    "--status-file",
                    str(status_path),
                    "--translate-mode",
                    task["translate_mode"],
                    "--source-lang", task["source_lang"],
                    "--target-lang", task["target_lang"],
                ]
                if task["fill_missing"]:
                    cmd.append("--fill-missing")
                for key in ("transcript_file", "translation_file", "questions_file"):
                    if task.get(key):
                        cmd.extend(["--" + key.replace("_", "-"), str(task[key])])
                if task.get("local_model_path"):
                    cmd.extend(["--local-model-path", task["local_model_path"]])
                if task["api_base"]:
                    cmd.extend(["--api-base", task["api_base"]])
                if task["api_model"]:
                    cmd.extend(["--api-model", task["api_model"]])

                env = os.environ.copy()
                env["PYTHONUTF8"] = "1"
                cache_dir = PLAYER_DIR / "models" / ".cache"
                cache_dir.mkdir(parents=True, exist_ok=True)
                for cache_var in ("HF_HOME", "HUGGINGFACE_HUB_CACHE", "MODELSCOPE_CACHE", "TORCH_HOME", "XDG_CACHE_HOME"):
                    env[cache_var] = str(cache_dir)
                if task["api_key"]:
                    env["IMPORT_API_KEY"] = task["api_key"]
                if task["fill_missing"]:
                    env.pop("IMPORT_API_KEY", None)
                    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")

                # Commit the handoff before spawning: a surviving child must never
                # be confused with an upload that did not leave the queue.
                starting = json.loads(status_path.read_text(encoding="utf-8"))
                starting.pop("queued_upload", None)
                starting.update(status="running", stage="starting", message="正在启动处理任务…",
                                updated_at=datetime.now().isoformat(timespec="seconds"))
                atomic_write_json(status_path, starting)
                proc = subprocess.run(
                    cmd,
                    cwd=str(PLAYER_DIR),
                    env=env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    **_subprocess_win_kwargs(),
                )
                if proc.returncode != 0:
                    cur = {}
                    if status_path.is_file():
                        try:
                            cur = json.loads(status_path.read_text(encoding="utf-8"))
                        except Exception:
                            cur = {}
                    if cur.get("status") != "error":
                        if task["fill_missing"]:
                            cur["kind"] = "fill"
                        err_tail = (proc.stderr or proc.stdout or f"进程退出码 {proc.returncode}").strip()[-600:]
                        cur.update(
                            {
                                "job_id": job_id,
                                "set_id": set_id,
                                "title": task["title"],
                                "status": "error",
                                "stage": "error",
                                "message": "生成失败",
                                "error": err_tail,
                                "updated_at": datetime.now().isoformat(timespec="seconds"),
                            }
                        )
                        atomic_write_json(status_path, cur)
            except Exception as exc:
                try:
                    cur = json.loads(status_path.read_text(encoding="utf-8")) if status_path.is_file() else {}
                except Exception:
                    cur = {}
                if task["fill_missing"]:
                    cur["kind"] = "fill"
                cur.update(
                    {
                        "job_id": job_id,
                        "set_id": set_id,
                        "title": task["title"],
                        "status": "error",
                        "stage": "error",
                        "message": "后台任务执行异常",
                        "error": str(exc),
                        "updated_at": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                atomic_write_json(status_path, cur)
            finally:
                _release_job(task["lease"])
                for key in ("transcript_file", "translation_file", "questions_file"):
                    if task.get(key):
                        try:
                            task[key].unlink(missing_ok=True)
                        except OSError:
                            pass
                # Clean up orphaned uploaded audio if generation failed before producing data JSON
                data_path = DATA_DIR / f"{set_id}.json"
                if not task["fill_missing"] and not data_path.is_file():
                    remove_set_project_assignment(set_id)
                    if audio_path.is_file():
                        try:
                            audio_path.unlink()
                            (SUBTITLES_DIR / f"{set_id}.srt").unlink(missing_ok=True)
                        except OSError:
                            pass
                with self._lock:
                    self._live_job_ids.discard(job_id)
                    if self._live_set_jobs.get(set_id) == job_id:
                        self._live_set_jobs.pop(set_id, None)
                self._queue.task_done()


JOB_MANAGER = JobManager()


class ClientTracker:
    """Tracks active browser tabs so background server auto-exits when all tabs close."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._clients: dict[str, float] = {}
        self._seen_any_client = False
        self._started_at = time.monotonic()
        self._empty_since: float | None = None
        self._grace_until = 0.0

    def ping(self, cid: str) -> None:
        clean_id = (cid or "").strip()[:80]
        if not clean_id:
            return
        now = time.monotonic()
        with self._lock:
            self._clients[clean_id] = now
            self._seen_any_client = True
            self._empty_since = None

    def leave(self, cid: str) -> None:
        clean_id = (cid or "").strip()[:80]
        if not clean_id:
            return
        now = time.monotonic()
        with self._lock:
            self._clients.pop(clean_id, None)
            if self._seen_any_client and not self._clients and self._empty_since is None:
                self._empty_since = now

    def touch_activity(self, extend_seconds: float = 10.0) -> None:
        now = time.monotonic()
        with self._lock:
            self._grace_until = max(self._grace_until, now + max(0.0, extend_seconds))

    def should_shutdown(
        self,
        *,
        idle_client_timeout: float = 90.0,
        leave_grace: float = 4.0,
        startup_grace: float = 60.0,
    ) -> bool:
        if JOB_MANAGER.has_active_jobs():
            return False
        now = time.monotonic()
        with self._lock:
            stale = [k for k, ts in self._clients.items() if now - ts > idle_client_timeout]
            for k in stale:
                self._clients.pop(k, None)
            if self._seen_any_client and not self._clients and self._empty_since is None:
                self._empty_since = now
            if now < self._grace_until:
                return False
            if self._clients:
                return False
            if not self._seen_any_client:
                return (now - self._started_at) >= startup_grace
            return self._empty_since is not None and (now - self._empty_since) >= leave_grace


CLIENT_TRACKER = ClientTracker()


def parse_range_header(range_header: str, file_size: int) -> tuple[int, int] | None:
    """Parse a single HTTP byte Range header. Returns (start, end) inclusive, or None if invalid."""
    if not range_header or not range_header.startswith("bytes="):
        return None
    spec = range_header[6:].strip()
    if "," in spec:
        spec = spec.split(",", 1)[0].strip()
    if "-" not in spec:
        return None

    start_str, end_str = spec.split("-", 1)
    start_str = start_str.strip()
    end_str = end_str.strip()

    if file_size <= 0:
        return None

    try:
        if start_str == "":
            # Suffix byte-range-spec: -N
            suffix_len = int(end_str)
            if suffix_len <= 0:
                return None
            start = max(0, file_size - suffix_len)
            end = file_size - 1
        elif end_str == "":
            start = int(start_str)
            if start < 0 or start >= file_size:
                return None
            end = file_size - 1
        else:
            start = int(start_str)
            end = int(end_str)
            if start < 0 or end < start or start >= file_size:
                return None
            end = min(end, file_size - 1)
    except ValueError:
        return None

    return start, end


def resolve_safe_path(base_dir: pathlib.Path, rel_path: str) -> pathlib.Path | None:
    base_resolved = base_dir.resolve()
    parts = [p for p in rel_path.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        return None
    target = (base_resolved / pathlib.Path(*parts)).resolve() if parts else base_resolved
    try:
        target.relative_to(base_resolved)
    except ValueError:
        return None
    return target


class CET6ListeningHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args) -> None:
        if sys.stderr is None:
            return
        try:
            sys.stderr.write(f"[http] {self.address_string()} - {format % args}\n")
        except Exception:
            pass

    def do_HEAD(self) -> None:
        self._handle_request(send_body=False)

    def do_GET(self) -> None:
        self._handle_request(send_body=True)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        raw_path = urllib.parse.unquote(parsed.path)
        query = urllib.parse.parse_qs(parsed.query)

        if raw_path == "/api/import":
            self._handle_import_post(query)
            return

        if raw_path.startswith("/api/sets/") and raw_path.endswith("/fill-translations"):
            if self.headers.get("Transfer-Encoding") or self.headers.get("Content-Length", "0") != "0":
                self.close_connection = True
                self._send_error_json(400, "补译不需要上传文件或参数")
                return
            try:
                status, result = JOB_MANAGER.submit_fill(raw_path[len("/api/sets/"):-len("/fill-translations")])
            except OSError:
                self._send_error_json(500, "无法启动补译任务，请检查本地文件和可用空间")
                return
            self._send_json(status, result)
            return

        if raw_path.startswith("/api/sets/") and raw_path.endswith("/questions"):
            self._handle_questions(raw_path[len("/api/sets/"):-len("/questions")], clear=False)
            return

        if raw_path == "/api/sets/delete":
            self._handle_batch_delete_post()
            return

        if raw_path == "/api/sets/move":
            self._handle_move_sets_post()
            return

        if raw_path == "/api/projects":
            self._handle_create_project_post()
            return

        if raw_path == "/api/projects/rename":
            self._handle_rename_project_post()
            return

        if raw_path == "/api/projects/reorder":
            self._handle_reorder_projects_post()
            return

        if raw_path == "/api/projects/delete":
            self._handle_delete_project_post()
            return

        if raw_path == "/api/models/browse":
            initial_dir = (query.get("initial_dir") or [""])[0].strip()
            try:
                chosen = browse_local_directory(initial_dir)
                check = inspect_local_translation_model(chosen) if chosen else None
                self._send_json(HTTPStatus.OK, {"path": chosen, "check": check})
            except Exception as exc:
                self._send_error_json(HTTPStatus.INTERNAL_SERVER_ERROR, f"打开目录选择器失败: {exc}")
            return

        if raw_path == "/api/client/ping":
            cid = (query.get("cid") or [""])[0].strip()
            CLIENT_TRACKER.ping(cid)
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        if raw_path == "/api/client/leave":
            cid = (query.get("cid") or [""])[0].strip()
            CLIENT_TRACKER.leave(cid)
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        if raw_path == "/api/shutdown":
            self._send_json(HTTPStatus.OK, {"ok": True, "message": "后台服务正在关闭..."})
            threading.Timer(0.15, self.server.shutdown).start()
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, "Unsupported POST endpoint")

    def do_DELETE(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        raw_path = urllib.parse.unquote(parsed.path)

        if raw_path.startswith("/api/sets/") and raw_path.endswith("/questions"):
            self._handle_questions(raw_path[len("/api/sets/"):-len("/questions")], clear=True)
            return

        if raw_path.startswith("/api/sets/"):
            set_id = raw_path[len("/api/sets/"):].strip("/")
            self._handle_delete_set(set_id)
            return

        if raw_path.startswith("/api/projects/"):
            project_id = raw_path[len("/api/projects/"):].strip("/")
            self._handle_delete_project(project_id)
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, "Unsupported DELETE endpoint")

    def _handle_import_post(self, query: dict[str, list[str]]) -> None:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + secrets.token_hex(6)
        job_id, set_id = "job_" + stamp, "custom_" + stamp
        files = {}
        reader = None
        try:
            length = int(self.headers.get("Content-Length") or 0)
            multipart = self.headers.get_content_type() == "multipart/form-data"
            if length <= 0:
                raise ValueError("请求体为空或缺少有效的 Content-Length")
            if length > MAX_UPLOAD_BYTES + (3 * MAX_TEXT_BYTES + 1024 * 1024 if multipart else 0):
                raise UploadTooLarge("上传过大：音频上限 250 MB，原文、译文和题目各 20 MB")
            UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
            JOBS_DIR.mkdir(parents=True, exist_ok=True)
            fields = {key: values[0].strip() for key, values in query.items() if key in
                      ("filename", "title", "source_lang", "target_lang", "translate_mode", "local_model_path", "project_id")}
            if multipart:
                reader = MultipartReader(self.rfile, length, self.headers.get_boundary())
                fields.update(reader.parse(job_id, set_id, files))
                if "audio" not in files:
                    raise ValueError("请上传音频文件 audio")
                if "questions_file" in files:
                    question_parser.parse_questions_file(files["questions_file"])
            else:
                fields["filename"] = fields.get("filename") or "audio.mp3"
                ext = pathlib.Path(fields["filename"]).suffix.lower()
                if ext not in ALLOWED_AUDIO_EXTS:
                    raise ValueError("不支持的音频格式")
                path = UPLOADS_DIR / (set_id + ext)
                with path.open("xb") as dest:
                    files["audio"] = path
                    while length:
                        chunk = self.rfile.read(min(length, 256 * 1024))
                        if not chunk:
                            raise ValueError("上传连接提前中断")
                        dest.write(chunk)
                        length -= len(chunk)

            source = (fields.get("source_lang") or "auto").lower()
            target = (fields.get("target_lang") or "zh").lower()
            mode = (fields.get("translate_mode") or "none").lower()
            if source not in SOURCES or target not in BY_CODE:
                raise ValueError("原文或译文语种无效")
            if mode not in ALLOWED_TRANSLATE_MODES:
                raise ValueError("不支持的翻译模式")
            filename = fields["filename"]
            title = fields.get("title") or pathlib.Path(filename).stem or "未命名音频"
            local = fields.get("local_model_path", "")
            api = {key: fields.get(key) or (self.headers.get("X-" + key.replace("_", "-")) or "").strip()
                   for key in ("api_key", "api_base", "api_model")}
            # Validate translation config upfront whenever translation may actually run
            needs_translation_check = (
                mode in ("local", "openai")
                and "translation_file" not in files
                and (source == "auto" or source != target)
            )
            if needs_translation_check:
                if mode == "local":
                    check = inspect_local_translation_model(local)
                    if not check["ok"]:
                        raise ValueError(check["message"])
                    local = check["path"]
                elif mode == "openai" and (not api["api_base"] or not api["api_key"]):
                    raise ValueError("使用 OpenAI 兼容模式时请填写 API Base URL 和 API Key")

            req_project_id = (fields.get("project_id") or "").strip()
            if req_project_id:
                with PROJECTS_LOCK:
                    store = load_projects_store()
                    if any(p["id"] == req_project_id for p in store["projects"]):
                        store["assignments"][set_id] = req_project_id
                        save_projects_store(store)
                    else:
                        req_project_id = ""

            job = JOB_MANAGER.submit(
                job_id=job_id, set_id=set_id, title=title[:120], source_filename=filename,
                audio_path=files["audio"], audio_rel=f"uploads/{files['audio'].name}",
                translate_mode=mode, local_model_path=local, source_lang=source, target_lang=target,
                project_id=req_project_id,
                transcript_file=files.get("transcript_file"), translation_file=files.get("translation_file"),
                questions_file=files.get("questions_file"),
                **api,
            )
        except (OSError, ValueError) as exc:
            self.close_connection = True
            # An unread request body can reset the connection before the browser receives the JSON error.
            if reader is not None and reader.remaining and not isinstance(exc, OSError):
                self.connection.settimeout(2)
                try:
                    while reader.remaining:
                        reader.buf.clear()
                        reader.fill()
                except (OSError, ValueError):
                    pass
            for path in files.values():
                path.unlink(missing_ok=True)
            remove_set_project_assignment(set_id)
            status = HTTPStatus.REQUEST_ENTITY_TOO_LARGE if isinstance(exc, UploadTooLarge) else HTTPStatus.BAD_REQUEST
            self._send_error_json(status, str(exc))
            return
        self._send_json(HTTPStatus.ACCEPTED, job)

    def _read_questions(self):
        media_type = self.headers.get_content_type()
        if media_type == "application/json":
            fields = self._read_json_object(MAX_TEXT_BYTES)
            if fields is None:
                self.close_connection = True
                return None  # _read_json_object already sent the error.
        elif media_type == "multipart/form-data":
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                raise ValueError("请求体为空或缺少有效的 Content-Length")
            if length > MAX_TEXT_BYTES + 1024 * 1024:
                raise UploadTooLarge("题目与解析文件上限 20 MB")
            reader = MultipartReader(self.rfile, length, self.headers.get_boundary())
            JOBS_DIR.mkdir(parents=True, exist_ok=True)
            files = {}
            try:
                fields = reader.parse(f"q_{secrets.token_hex(6)}", None, files)
                if "questions_file" in files:
                    return question_parser.parse_questions_file(files["questions_file"])
            finally:
                for path in files.values():
                    path.unlink(missing_ok=True)
        else:
            raise ValueError("请提交 JSON 或 multipart/form-data")
        content = fields.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("请上传题目与解析文件或填写题目内容")
        return question_parser.parse_questions_content(content, str(fields.get("filename") or ""))

    def _handle_questions(self, set_id: str, *, clear: bool) -> None:
        # A rejected upload may still have unread bytes on the HTTP/1.1 connection.
        def reject(status, message):
            self.close_connection = True
            self._send_error_json(status, message)

        if not SET_ID_RE.fullmatch(set_id):
            return reject(400, "无效的曲目编号")
        if not set_id.startswith("custom_"):
            return reject(403, "内置六级真题已包含完整官方题目与解析，不支持覆盖")
        if JOB_MANAGER.is_set_busy(set_id):
            return reject(409, "该曲目正在后台处理中，请稍后再试")
        data_path = DATA_DIR / f"{set_id}.json"
        if not data_path.is_file():
            return reject(404, "找不到对应的曲目数据")
        try:
            parsed = {} if clear else self._read_questions()
            if parsed is None:
                return
        except UploadTooLarge as exc:
            return reject(413, str(exc))
        except (ValueError, OSError) as exc:
            return reject(400, str(exc))

        try:
            with BOUNDARY_LOCK, _edit_track(set_id) as writable:
                if not writable:
                    return reject(409, "该曲目正在后台处理中，请稍后再试")
                payload = json.loads(data_path.read_text(encoding="utf-8"))
                segments = payload.get("segments") or []
                for seg in segments:
                    if seg.get("kind") != "question":
                        seg["question_num"] = None
                try:
                    linked = {} if clear else question_parser.link_questions_to_segments(
                        parsed, segments, duration=payload.get("duration"))
                except ValueError as exc:
                    return reject(400, str(exc))
                # Compare against the exact version being replaced, including for
                # updates made from the library while another track is playing.
                previous = payload.get("questions") or {}
                unchanged = [key for key, q in linked.items() if key in previous
                             and previous[key].get("stem", "") == q.get("stem", "")
                             and previous[key].get("options") == q["options"]]
                payload["questions"] = linked
                atomic_write_json(data_path, payload)
        except FileNotFoundError:
            return reject(404, "找不到对应的曲目数据")
        except (ValueError, OSError) as exc:
            return reject(500, f"更新曲目题目失败：{exc}")

        result = {"ok": True, "set_id": set_id, "question_count": len(linked),
                  "has_answers": any(q.get("answer") for q in linked.values()), "questions": linked}
        if not clear:
            result["unchanged_question_ids"] = unchanged
            result["evidence_count"] = sum(q.get("evidence_seg_id") is not None or q.get("evidence_time") is not None
                                           for q in linked.values())
        self._send_json(200, result)

    def _handle_boundaries(self, set_id, send_body):
        if not SET_ID_RE.fullmatch(set_id):
            self._send_error_json(400, "无效的曲目编号", send_body)
            return
        path = DATA_DIR / f"{set_id}.json"
        try:
            with BOUNDARY_LOCK, _edit_track(set_id) as writable:
                payload = json.loads(path.read_text(encoding="utf-8"))
                if "pause_skips" not in payload:
                    if not writable:
                        self._send_error_json(409, "该曲目正在后台处理中，请稍后再试", send_body)
                        return
                    if not _resolve_existing_audio_rel(payload.get("audio_rel")):
                        self._send_error_json(404, "找不到音频文件", send_body)
                        return
                    subprocess.run(
                        [resolve_asr_python(), "-X", "utf8", str(SCRIPTS_DIR / "audio_boundaries.py"),
                         "--set-id", set_id], cwd=PLAYER_DIR, check=True, capture_output=True, timeout=300,
                        **_subprocess_win_kwargs(),
                    )
                    payload = json.loads(path.read_text(encoding="utf-8"))
            self._send_json(200, {
                "set_id": set_id, "pause_skips": payload["pause_skips"],
                "segments": [{key: s.get(key) for key in ("id", "speech_start", "speech_end")}
                             for s in payload["segments"]],
            }, send_body)
        except FileNotFoundError:
            self._send_error_json(404, "找不到曲目或分析程序", send_body)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            self._send_error_json(500, "语音边界分析失败，请检查音频及 ASR 环境", send_body)

    def _read_json_object(self, max_bytes: int = 1024 * 1024) -> dict | None:
        raw_len = self.headers.get("Content-Length")
        try:
            content_len = int(raw_len) if raw_len is not None else -1
        except ValueError:
            content_len = -1
        if content_len <= 0 or content_len > max_bytes:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid request body size")
            return None
        try:
            body_bytes = self.rfile.read(content_len)
            data = json.loads(body_bytes.decode("utf-8"))
        except Exception as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, f"JSON 解析失败: {exc}")
            return None
        if not isinstance(data, dict):
            self._send_error_json(HTTPStatus.BAD_REQUEST, "请求体必须是 JSON 对象")
            return None
        return data

    def _handle_delete_set(self, set_id: str) -> None:
        status_code, payload = delete_set_by_id(set_id)
        self._send_json(status_code, payload)

    def _handle_batch_delete_post(self) -> None:
        data = self._read_json_object()
        if data is None:
            return

        raw_ids = data.get("set_ids")
        if not isinstance(raw_ids, list) or not raw_ids:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "请提供要删除的 set_ids 列表")
            return

        deleted: list[str] = []
        failed: list[dict] = []
        total_freed = 0
        seen: set[str] = set()
        for item in raw_ids:
            set_id = str(item).strip()
            if not set_id or set_id in seen:
                continue
            seen.add(set_id)
            code, payload = delete_set_by_id(set_id)
            if code == int(HTTPStatus.OK):
                deleted.append(set_id)
                total_freed += int(payload.get("freed_bytes") or 0)
            else:
                failed.append({"set_id": set_id, "error": payload.get("error", f"HTTP {code}")})

        self._send_json(
            HTTPStatus.OK,
            {"deleted": deleted, "failed": failed, "freed_bytes": total_freed},
        )

    def _handle_create_project_post(self) -> None:
        data = self._read_json_object()
        if data is None:
            return
        raw_set_ids = data.get("set_ids")
        if raw_set_ids is not None and not isinstance(raw_set_ids, list):
            self._send_error_json(HTTPStatus.BAD_REQUEST, "set_ids 必须是数组")
            return
        try:
            proj, moved = create_project(data.get("name"), raw_set_ids)
        except ValueError as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return
        _, projects = build_catalog_with_projects()
        self._send_json(HTTPStatus.OK, {"project": proj, "moved": moved, "projects": projects})

    def _handle_rename_project_post(self) -> None:
        data = self._read_json_object()
        if data is None:
            return
        project_id = str(data.get("project_id") or "").strip()
        try:
            proj = rename_project(project_id, data.get("name"))
        except LookupError as exc:
            self._send_error_json(HTTPStatus.NOT_FOUND, str(exc))
            return
        except ValueError as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return
        _, projects = build_catalog_with_projects()
        self._send_json(HTTPStatus.OK, {"project": proj, "projects": projects})

    def _handle_reorder_projects_post(self) -> None:
        data = self._read_json_object()
        if data is None:
            return
        ordered_ids = data.get("project_ids")
        if not isinstance(ordered_ids, list):
            self._send_error_json(HTTPStatus.BAD_REQUEST, "请提供 project_ids 列表")
            return
        reorder_projects(ordered_ids)
        _, projects = build_catalog_with_projects()
        self._send_json(HTTPStatus.OK, {"projects": projects})

    def _handle_delete_project(self, project_id: str) -> None:
        try:
            delete_project(project_id)
        except LookupError as exc:
            self._send_error_json(HTTPStatus.NOT_FOUND, str(exc))
            return
        _, projects = build_catalog_with_projects()
        self._send_json(HTTPStatus.OK, {"deleted": project_id, "projects": projects})

    def _handle_delete_project_post(self) -> None:
        data = self._read_json_object()
        if data is None:
            return
        project_id = str(data.get("project_id") or "").strip()
        self._handle_delete_project(project_id)

    def _handle_move_sets_post(self) -> None:
        data = self._read_json_object()
        if data is None:
            return
        raw_ids = data.get("set_ids")
        if not isinstance(raw_ids, list) or not raw_ids:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "请提供要移动的 set_ids 列表")
            return
        project_id = str(data.get("project_id") or "").strip()
        try:
            moved, pid, pname = move_sets_to_project(raw_ids, project_id)
        except LookupError as exc:
            self._send_error_json(HTTPStatus.NOT_FOUND, str(exc))
            return
        except ValueError as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return
        _, projects = build_catalog_with_projects()
        self._send_json(
            HTTPStatus.OK,
            {"moved": moved, "project_id": pid, "project_name": pname, "projects": projects},
        )

    def _send_json(self, status: int, data: object, send_body: bool = True) -> None:
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if send_body:
            self._safe_write(body)

    def _send_error_json(self, status: int, message: str, send_body: bool = True) -> None:
        self._send_json(status, {"error": message}, send_body=send_body)

    def _safe_write(self, data: bytes) -> bool:
        try:
            self.wfile.write(data)
            return True
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            return False

    def _serve_file(
        self,
        file_path: pathlib.Path,
        mime_type: str,
        send_body: bool = True,
        support_range: bool = False,
        download_filename: str | None = None,
        cache_control: str = "no-cache",
    ) -> None:
        if not file_path.is_file():
            self._send_error_json(HTTPStatus.NOT_FOUND, "File not found", send_body=send_body)
            return

        file_size = file_path.stat().st_size
        range_header = self.headers.get("Range")

        if support_range and range_header:
            byte_range = parse_range_header(range_header, file_size)
            if byte_range is None:
                self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                self.send_header("Content-Range", f"bytes */{file_size}")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return

            start, end = byte_range
            length = end - start + 1
            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self.send_header("Content-Type", mime_type)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", cache_control)
            self.end_headers()

            if send_body:
                self._stream_file_range(file_path, start, length)
            return

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime_type)
        if support_range:
            self.send_header("Accept-Ranges", "bytes")
        if download_filename:
            quoted_name = urllib.parse.quote(download_filename)
            self.send_header(
                "Content-Disposition",
                f'attachment; filename="{download_filename}"; filename*=UTF-8\'\'{quoted_name}',
            )
        self.send_header("Content-Length", str(file_size))
        self.send_header("Cache-Control", cache_control)
        self.end_headers()

        if send_body:
            self._stream_file_range(file_path, 0, file_size)

    def _stream_file_range(self, file_path: pathlib.Path, start: int, length: int) -> None:
        chunk_size = 256 * 1024
        remaining = length
        try:
            with file_path.open("rb") as f:
                if start > 0:
                    f.seek(start)
                while remaining > 0:
                    chunk = f.read(min(chunk_size, remaining))
                    if not chunk:
                        break
                    if not self._safe_write(chunk):
                        break
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def _handle_request(self, send_body: bool) -> None:
        parsed = urllib.parse.urlparse(self.path)
        raw_path = urllib.parse.unquote(parsed.path)
        query = urllib.parse.parse_qs(parsed.query)

        if raw_path == "/api/health":
            if query.get("touch", ["0"])[0] in ("1", "true", "yes"):
                CLIENT_TRACKER.touch_activity(12.0)
            port = self.server.server_address[1]
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "app": "sync-listening-player",
                    "pid": os.getpid(),
                    "port": port,
                    "url": f"http://127.0.0.1:{port}/",
                },
                send_body=send_body,
            )
            return

        if raw_path == "/api/languages":
            self._send_json(HTTPStatus.OK, {"languages": LANGUAGES}, send_body=send_body)
            return

        if raw_path.startswith("/api/boundaries/"):
            self._handle_boundaries(raw_path[len("/api/boundaries/"):], send_body)
            return

        if raw_path == "/api/sets":
            sets, projects = build_catalog_with_projects()
            self._send_json(HTTPStatus.OK, {"sets": sets, "projects": projects}, send_body=send_body)
            return

        if raw_path == "/api/projects":
            _, projects = build_catalog_with_projects()
            self._send_json(HTTPStatus.OK, {"projects": projects}, send_body=send_body)
            return

        if raw_path == "/api/models/check":
            raw_model_path = (query.get("path") or [""])[0].strip()
            self._send_json(
                HTTPStatus.OK,
                inspect_local_translation_model(raw_model_path),
                send_body=send_body,
            )
            return

        if raw_path == "/api/jobs":
            self._send_json(HTTPStatus.OK, {"jobs": JOB_MANAGER.list_jobs()}, send_body=send_body)
            return

        if raw_path.startswith("/api/jobs/"):
            job_id = raw_path[len("/api/jobs/"):].strip("/")
            if not JOB_ID_RE.match(job_id):
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid job_id", send_body=send_body)
                return
            job = JOB_MANAGER.get_job(job_id)
            if job is None:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Job not found", send_body=send_body)
                return
            self._send_json(HTTPStatus.OK, job, send_body=send_body)
            return

        if raw_path.startswith("/api/data/"):
            filename = raw_path[len("/api/data/"):]
            if not filename.endswith(".json"):
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid data path", send_body=send_body)
                return
            set_id = filename[:-5]
            if not SET_ID_RE.match(set_id):
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid set_id", send_body=send_body)
                return
            target = DATA_DIR / f"{set_id}.json"
            if set_id.startswith("custom_") and target.is_file():
                try:
                    payload = json.loads(target.read_text(encoding="utf-8-sig"))
                except (ValueError, OSError):
                    self._send_error_json(HTTPStatus.INTERNAL_SERVER_ERROR, "Unreadable track", send_body)
                    return
                if isinstance(payload, dict) and isinstance(payload.get("segments"), list):
                    protect_narration(payload["segments"])  # Never rewrite the user's original file.
                self._send_json(HTTPStatus.OK, payload, send_body)
                return
            self._serve_file(
                target,
                "application/json; charset=utf-8",
                send_body=send_body,
                cache_control="no-store",
            )
            return

        if raw_path.startswith("/subtitles/"):
            filename = raw_path[len("/subtitles/"):]
            if not filename.endswith(".srt"):
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid subtitle path", send_body=send_body)
                return
            set_id = filename[:-4]
            if not SET_ID_RE.match(set_id):
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid set_id", send_body=send_body)
                return
            target = SUBTITLES_DIR / f"{set_id}.srt"
            download_flag = query.get("download", ["0"])[0] in ("1", "true", "yes")
            self._serve_file(
                target,
                "text/plain; charset=utf-8",
                send_body=send_body,
                download_filename=f"{set_id}.srt" if download_flag else None,
                cache_control="no-cache",
            )
            return

        if raw_path.startswith("/audio/"):
            rel_audio = raw_path[len("/audio/"):].lstrip("/")
            if rel_audio.startswith("uploads/"):
                target = resolve_safe_path(UPLOADS_DIR, rel_audio[len("uploads/"):])
            else:
                target = resolve_safe_path(AUDIO_DIR, rel_audio)
            if target is None or not target.is_file():
                self._send_error_json(HTTPStatus.NOT_FOUND, "Audio file not found", send_body=send_body)
                return
            self._serve_file(
                target,
                guess_mime(target),
                send_body=send_body,
                support_range=True,
                cache_control="public, max-age=3600",
            )
            return

        # Static web files
        if raw_path == "/favicon.ico":
            ico_path = PLAYER_DIR / "assets" / "app_icon.ico"
            if ico_path.is_file():
                self._serve_file(ico_path, "image/x-icon", send_body=send_body, cache_control="public, max-age=86400")
                return
        if raw_path in ("", "/"):
            CLIENT_TRACKER.touch_activity(8.0)
        rel_web = "index.html" if raw_path in ("", "/") else raw_path.lstrip("/")
        target = resolve_safe_path(WEB_DIR, rel_web)
        if target is None or not target.is_file():
            self._send_error_json(HTTPStatus.NOT_FOUND, "Static file not found", send_body=send_body)
            return
        self._serve_file(
            target,
            guess_mime(target),
            send_body=send_body,
            cache_control="no-cache",
        )


class QuietThreadingHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer that suppresses noisy client-abort socket errors (e.g. WinError 10053)."""

    def handle_error(self, request, client_address) -> None:
        _, exc, _ = sys.exc_info()
        if isinstance(exc, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


def create_server(host: str, preferred_port: int) -> tuple[QuietThreadingHTTPServer, int]:
    """Bind QuietThreadingHTTPServer to preferred_port, falling back to subsequent ports if busy."""
    last_err: OSError | None = None
    for port in range(preferred_port, preferred_port + 20):
        try:
            server = QuietThreadingHTTPServer((host, port), CET6ListeningHandler)
            return server, server.server_address[1]
        except OSError as exc:
            last_err = exc
    try:
        server = QuietThreadingHTTPServer((host, 0), CET6ListeningHandler)
        return server, server.server_address[1]
    except OSError as exc:
        raise last_err or exc


def _probe_health_url(url: str) -> dict | None:
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=0.7) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and data.get("app") == "sync-listening-player":
                return data
    except Exception:
        return None
    return None


def probe_existing_server(preferred_port: int, *, touch: bool = False) -> dict | None:
    suffix = "?touch=1" if touch else ""
    if STATE_FILE.is_file():
        try:
            st = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            st_port = int(st.get("port") or 0)
            if st_port > 0:
                info = _probe_health_url(f"http://127.0.0.1:{st_port}/api/health{suffix}")
                if info is not None:
                    return info
        except Exception:
            pass
    return _probe_health_url(f"http://127.0.0.1:{preferred_port}/api/health{suffix}")


def stop_running_server(preferred_port: int) -> bool:
    info = probe_existing_server(preferred_port)
    if info is None:
        if STATE_FILE.is_file():
            try:
                STATE_FILE.unlink()
            except OSError:
                pass
        return False

    port = int(info.get("port") or preferred_port)
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/shutdown", data=b"", method="POST")
    try:
        with urllib.request.urlopen(req, timeout=3.0):
            pass
    except Exception:
        pass

    deadline = time.time() + 5.0
    while time.time() < deadline:
        if _probe_health_url(f"http://127.0.0.1:{port}/api/health") is None:
            break
        time.sleep(0.15)

    if STATE_FILE.is_file():
        try:
            STATE_FILE.unlink()
        except OSError:
            pass
    return True


def configure_background_streams() -> None:
    """Redirect stdout/stderr to server.log when launched silently via pythonw.exe."""
    if sys.stdout is None or sys.stderr is None:
        log_fp = LOG_FILE.open("w", encoding="utf-8", buffering=1, errors="replace")
        if sys.stdout is None:
            sys.stdout = log_fp
        if sys.stderr is None:
            sys.stderr = log_fp


def main() -> None:
    configure_background_streams()

    parser = argparse.ArgumentParser(description="Synchronized Listening Web Player Server")
    parser.add_argument("--port", type=int, default=8765, help="Preferred port (default: 8765)")
    parser.add_argument("--open", action="store_true", help="Open player URL in default browser")
    parser.add_argument("--reuse", action="store_true", help="Reuse an already running server instead of starting another")
    parser.add_argument("--stop", action="store_true", help="Stop the running background server and exit")
    parser.add_argument("--auto-exit", action="store_true", help="Automatically exit when all browser tabs close")
    parser.add_argument("--leave-grace", type=float, default=4.0, help="Grace seconds after last tab closes before auto-exit")
    args = parser.parse_args()

    if args.stop:
        stopped = stop_running_server(args.port)
        print("Synchronized Listening Player background server stopped." if stopped else "No running Synchronized Listening Player server found.")
        return

    if args.reuse:
        existing = probe_existing_server(args.port, touch=True)
        if existing is not None:
            url = str(existing.get("url") or f"http://127.0.0.1:{args.port}/")
            print(f"Reusing existing Synchronized Listening Player at {url}", flush=True)
            if args.open:
                webbrowser.open(url)
            return

    host = "127.0.0.1"
    server, actual_port = create_server(host, args.port)
    url = f"http://{host}:{actual_port}/"
    atomic_write_json(STATE_FILE, {"pid": os.getpid(), "port": actual_port, "url": url})

    print(f"Synchronized Listening Player serving at {url}", flush=True)
    print(f"  Web root  : {WEB_DIR}", flush=True)
    print(f"  Data dir  : {DATA_DIR}", flush=True)
    print(f"  Audio dir : {AUDIO_DIR}", flush=True)
    print(f"  Uploads   : {UPLOADS_DIR}", flush=True)
    try:
        asr_py_display = resolve_asr_python()
    except RuntimeError as exc:
        asr_py_display = f"(unavailable: {exc})"
    print(f"  ASR Python: {asr_py_display}", flush=True)

    if args.open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    if args.auto_exit:
        def _watchdog() -> None:
            while True:
                time.sleep(0.4)
                if CLIENT_TRACKER.should_shutdown(leave_grace=max(0.5, float(args.leave_grace))):
                    print("All browser tabs closed; shutting down background server.", flush=True)
                    server.shutdown()
                    return

        threading.Thread(target=_watchdog, name="client-watchdog", daemon=True).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...", flush=True)
    finally:
        server.server_close()
        if STATE_FILE.is_file():
            try:
                cur = json.loads(STATE_FILE.read_text(encoding="utf-8"))
                if int(cur.get("pid") or -1) == os.getpid():
                    STATE_FILE.unlink()
            except Exception:
                pass


if __name__ == "__main__":
    main()
