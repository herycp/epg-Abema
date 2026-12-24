#!/usr/bin/env python3
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import quote
import argparse
import base64
import datetime
import hashlib
import hmac
import html
import json
import os
import threading
import time
import uuid

import requests

DEFAULT_TIMETABLE_URLS = [
    "https://api.abema.io/v1/timetable/dataSet",
    "https://api.abema.io/v1/media/timetable",
]
USER_AUTH_URL = "https://api.abema.io/v1/users"

ABEMA_SECRETKEY = (
    b"v+Gjs=25Aw5erR!J8ZuvRrCx*rGswhB&qdHd_SYerEWdU&a?3DzN9BRbp5KwY4hEmcj5#fykMjJ="
    b"AuWz5GSMY-d@H7DMEh3M@9n2G552Us$$k9cD=3TxwWe86!x#Zyhe"
)

README_START_MARKER = "<!-- ABEMA_EPG_REPORT:START -->"
README_END_MARKER = "<!-- ABEMA_EPG_REPORT:END -->"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate full JA XMLTV + incremental translated Abema XMLTV + catchup slots JSON + README report."
    )
    parser.add_argument(
        "--keep-days",
        type=int,
        default=0,
        help="0 = ambil semua hari yang tersedia (default: 0)",
    )
    parser.add_argument(
        "--translate-langs",
        default="en,id",
        help="Bahasa translate yang dicicil per run (contoh: en,id)",
    )
    parser.add_argument(
        "--batch-per-lang",
        type=int,
        default=120,
        help="Maksimal item baru diterjemahkan per bahasa per run (0 = tanpa batas)",
    )
    parser.add_argument(
        "--max-runtime-sec",
        type=float,
        default=180.0,
        help="Batas durasi translate per bahasa agar aman untuk cron 30 menit",
    )
    parser.add_argument("--translate-desc", action="store_true")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--out-dir", default="dist/epg")
    parser.add_argument(
        "--catchup-slots-file",
        default="",
        help="Path JSON slot catchup (default: <out-dir>/catchup_slots.json)",
    )
    parser.add_argument("--cache-file", default="cache/abema_translate_cache.json")
    parser.add_argument("--token-file", default="cache/abema_token.json")
    parser.add_argument("--fallback-timetable", default="cache/timetable.json")
    parser.add_argument("--readme-file", default="README.md")
    parser.add_argument("--repo-slug", default="", help="owner/repo (fallback GITHUB_REPOSITORY)")
    parser.add_argument("--branch", default="", help="branch (fallback GITHUB_REF_NAME)")
    parser.add_argument("--input-json", default="", help="Optional local timetable JSON override")
    parser.add_argument(
        "--auto-auth",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Minta user token baru ke /v1/users dengan AKS jika token kosong/401 (default: aktif)",
    )
    return parser.parse_args()


def filter_slots_by_keep_days(slots: list[dict], keep_days: int) -> list[dict]:
    if not slots or keep_days <= 0:
        return list(slots or [])

    jst = datetime.timezone(datetime.timedelta(hours=9))
    today = datetime.datetime.now(jst).date()
    offsets = {0}
    step = 1
    while len(offsets) < keep_days:
        offsets.add(-step)
        if len(offsets) < keep_days:
            offsets.add(step)
        step += 1
    allowed_dates = {today + datetime.timedelta(days=off) for off in offsets}

    out: list[dict] = []
    for slot in slots:
        start_at = float(slot.get("startAt", 0) or 0)
        end_at = float(slot.get("endAt", 0) or 0)
        if start_at <= 0 and end_at <= 0:
            out.append(slot)
            continue
        s_date = datetime.datetime.fromtimestamp(start_at or end_at, jst).date()
        e_date = datetime.datetime.fromtimestamp(end_at or start_at, jst).date()
        if s_date in allowed_dates or e_date in allowed_dates:
            out.append(slot)
    return out


def curate_slots(slots: list[dict]) -> list[dict]:
    by_key: dict[str, dict] = {}
    order: list[str] = []

    def completeness(s: dict) -> int:
        score = 0
        if str(s.get("content") or "").strip():
            score += 2
        if str(s.get("displayProgramId") or "").strip():
            score += 1
        if str(s.get("title") or "").strip():
            score += 1
        return score

    for slot in slots or []:
        slot_id = str(slot.get("id") or "").strip()
        if slot_id:
            key = f"id:{slot_id}"
        else:
            key = (
                f"sig:{slot.get('channelId', '')}|"
                f"{int(float(slot.get('startAt', 0) or 0))}|"
                f"{int(float(slot.get('endAt', 0) or 0))}|"
                f"{str(slot.get('title') or '').strip()}"
            )
        if key not in by_key:
            by_key[key] = slot
            order.append(key)
        elif completeness(slot) > completeness(by_key[key]):
            by_key[key] = slot

    curated = [by_key[k] for k in order]
    curated.sort(
        key=lambda s: (
            float(s.get("startAt", 0) or 0),
            float(s.get("endAt", 0) or 0),
            str(s.get("channelId") or ""),
            str(s.get("id") or ""),
        )
    )
    return curated


def extract_catchup_slots(slots: list[dict]) -> list[dict]:
    """Ekstrak daftar slot & jam tayang terstandarisasi untuk lookup server catchup."""
    jst = datetime.timezone(datetime.timedelta(hours=9))
    extracted: list[dict] = []

    for slot in slots or []:
        channel_id = str(slot.get("channelId") or "").strip()
        slot_id = str(slot.get("id") or "").strip()
        program_id = str(slot.get("displayProgramId") or "").strip()
        title = str(slot.get("title") or "").strip()
        content = str(slot.get("content") or "").strip()

        start_ts = int(float(slot.get("startAt", 0) or 0))
        end_ts = int(float(slot.get("endAt", 0) or 0))
        duration_sec = max(0, end_ts - start_ts) if (end_ts > start_ts) else 0

        start_utc = (
            datetime.datetime.fromtimestamp(start_ts, datetime.timezone.utc).isoformat()
            if start_ts > 0
            else ""
        )
        end_utc = (
            datetime.datetime.fromtimestamp(end_ts, datetime.timezone.utc).isoformat()
            if end_ts > 0
            else ""
        )
        start_jst = (
            datetime.datetime.fromtimestamp(start_ts, jst).isoformat()
            if start_ts > 0
            else ""
        )
        end_jst = (
            datetime.datetime.fromtimestamp(end_ts, jst).isoformat()
            if end_ts > 0
            else ""
        )

        extracted.append(
            {
                "id": slot_id,
                "channelId": channel_id,
                "displayProgramId": program_id,
                "startAt": start_ts,
                "endAt": end_ts,
                "durationSec": duration_sec,
                "startUtc": start_utc,
                "endUtc": end_utc,
                "startJst": start_jst,
                "endJst": end_jst,
                "title": title,
                "content": content,
            }
        )

    extracted.sort(
        key=lambda item: (
            item["channelId"],
            item["startAt"],
            item["endAt"],
            item["id"],
        )
    )
    return extracted


def _slot_fingerprint(entries: list[dict]) -> str:
    payload = json.dumps(entries, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def sync_catchup_slots_json(output_path: Path, slots: list[dict]) -> dict:
    """
    Simpan & perbarui JSON slot catchup hanya jika ada perubahan jadwal/slot.
    Menggabungkan slot lama yang belum kedaluwarsa/masih relevan? Tidak: menyelaraskan
    dengan daftar slot aktif hasil kurasi agar tidak ada slot stale, lalu mencatat hash.
    """
    entries = extract_catchup_slots(slots)
    new_hash = _slot_fingerprint(entries)

    by_channel: dict[str, list[dict]] = defaultdict(list)
    for item in entries:
        by_channel[item["channelId"]].append(item)

    existing_doc: dict | None = None
    if output_path.exists():
        try:
            existing_doc = json.loads(output_path.read_text(encoding="utf-8"))
        except Exception:
            existing_doc = None

    if isinstance(existing_doc, dict) and existing_doc.get("slots_hash") == new_hash:
        return {
            "file": output_path.name,
            "updated": False,
            "slots_count": len(entries),
            "channels_count": len(by_channel),
            "slots_hash": new_hash,
        }

    now_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    doc = {
        "updated_at_utc": now_utc,
        "slots_hash": new_hash,
        "slots_count": len(entries),
        "channels_count": len(by_channel),
        "slots": entries,
        "by_channel": {ch: ch_slots for ch, ch_slots in sorted(by_channel.items())},
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(output_path)

    return {
        "file": output_path.name,
        "updated": True,
        "slots_count": len(entries),
        "channels_count": len(by_channel),
        "slots_hash": new_hash,
    }


def build_priority_queue(slots: list[dict], translate_desc: bool) -> tuple[list[str], int, int]:
    title_count: Counter[str] = Counter()
    title_seconds: defaultdict[str, float] = defaultdict(float)
    desc_count: Counter[str] = Counter()
    raw_texts: list[str] = []

    for slot in slots:
        title = str(slot.get("title") or "").strip()
        content = str(slot.get("content") or "").strip()
        start_at = float(slot.get("startAt", 0) or 0)
        end_at = float(slot.get("endAt", 0) or 0)
        dur = max(0.0, end_at - start_at) if (end_at > start_at) else 0.0

        if title:
            raw_texts.append(title)
            title_count[title] += 1
            title_seconds[title] += dur
        if translate_desc and content:
            raw_texts.append(content)
            desc_count[content] += 1

    ranked_titles = sorted(
        title_count.keys(),
        key=lambda t: (-title_seconds[t], -title_count[t], t),
    )
    queue = list(ranked_titles)

    if translate_desc and desc_count:
        ranked_descs = sorted(desc_count.keys(), key=lambda d: (-desc_count[d], d))
        queue.extend(ranked_descs)

    return queue, len(raw_texts), len(set(raw_texts))


def _normalize_timetable(data: object) -> dict | None:
    if not isinstance(data, dict):
        return None
    if "slots" in data or "channels" in data:
        return data
    inner = data.get("data")
    if isinstance(inner, dict) and ("slots" in inner or "channels" in inner):
        return inner
    return None


def _normalize_bearer(raw_token: str) -> str:
    tok = (raw_token or "").strip()
    if not tok:
        return ""
    if tok.lower().startswith("bearer "):
        return "bearer " + tok.split(" ", 1)[1].strip()
    return f"bearer {tok}"


def _jwt_exp(token_value: str) -> float:
    raw = token_value.split(" ", 1)[-1].strip()
    parts = raw.split(".")
    if len(parts) != 3:
        return 0.0
    payload_b64 = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(payload_b64.encode("ascii")).decode("utf-8"))
        return float(payload.get("exp", 0) or 0)
    except Exception:
        return 0.0


def _load_cached_token(token_file: Path) -> str:
    if not token_file.exists():
        return ""
    try:
        data = json.loads(token_file.read_text(encoding="utf-8"))
        tok = _normalize_bearer(str((data or {}).get("token") or ""))
        if not tok:
            return ""
        exp = _jwt_exp(tok)
        if exp > 0 and time.time() >= (exp - 120):
            return ""
        return tok
    except Exception:
        return ""


def _save_cached_token(token_file: Path, bearer_token: str) -> None:
    token_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = token_file.with_suffix(".tmp")
    tmp.write_text(
        json.dumps({"token": bearer_token, "saved_at": int(time.time())}, ensure_ascii=False),
        encoding="utf-8",
    )
    tmp.replace(token_file)


def _generate_aks(device_id: str) -> str:
    dev_bytes = device_id.encode("utf-8")
    now_ts = int(time.time())
    ts_1hour = int((now_ts // 3600 + 1) * 3600)
    time_struct = time.gmtime(ts_1hour)
    ts_1hour_bytes = str(ts_1hour).encode("utf-8")

    tmp = b""

    def mix_once(nonce: bytes) -> None:
        nonlocal tmp
        h = hmac.new(ABEMA_SECRETKEY, digestmod=hashlib.sha256)
        h.update(nonce)
        tmp = h.digest()

    def mix_tmp(count: int) -> None:
        for _ in range(max(0, count)):
            mix_once(tmp)

    def mix_twist(nonce: bytes) -> None:
        encoded = base64.urlsafe_b64encode(tmp).rstrip(b"=")
        mix_once(encoded + nonce)

    mix_once(ABEMA_SECRETKEY)
    mix_tmp(time_struct.tm_mon)
    mix_twist(dev_bytes)
    mix_tmp(time_struct.tm_mday % 5)
    mix_twist(ts_1hour_bytes)
    mix_tmp(time_struct.tm_hour % 5)

    return base64.urlsafe_b64encode(tmp).rstrip(b"=").decode("utf-8")


def _request_guest_token(session: requests.Session, token_file: Path) -> tuple[str, str]:
    device_id = str(uuid.uuid4())
    aks = _generate_aks(device_id)
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Origin": "https://abema.tv",
        "Referer": "https://abema.tv/",
    }
    try:
        resp = session.post(
            USER_AUTH_URL,
            headers=headers,
            json={"deviceId": device_id, "applicationKeySecret": aks},
            timeout=(8, 20),
        )
        if resp.status_code == 200:
            data = resp.json() if resp.text else {}
            tok = _normalize_bearer(
                str(data.get("token") or data.get("accessToken") or "")
            )
            if tok:
                _save_cached_token(token_file, tok)
                return tok, ""
            return "", f"POST /v1/users -> 200 tanpa token ({list(data.keys())})"
        snippet = (resp.text or "")[:160].replace("\n", " ")
        return "", f"POST /v1/users -> HTTP {resp.status_code}: {snippet}"
    except Exception as exc:
        return "", f"POST /v1/users -> {type(exc).__name__}: {exc}"


def resolve_auth_header(
    session: requests.Session,
    token_file: Path,
    auto_auth: bool,
) -> tuple[str, list[str]]:
    notes: list[str] = []
    for env_key in ("ABEMA_BEARER_TOKEN", "ABEMA_TOKEN", "ABEMA_AUTH_TOKEN"):
        tok = _normalize_bearer(os.getenv(env_key, ""))
        if tok:
            return tok, notes

    cached = _load_cached_token(token_file)
    if cached:
        return cached, notes

    if auto_auth:
        tok, err = _request_guest_token(session, token_file)
        if tok:
            return tok, notes
        if err:
            notes.append(err)

    return "", notes


def fetch_timetable(
    session: requests.Session,
    input_json: str,
    fallback_path: Path,
    token_file: Path,
    auto_auth: bool,
) -> dict:
    if input_json:
        loaded = _normalize_timetable(json.loads(Path(input_json).read_text(encoding="utf-8")))
        if loaded is not None:
            return loaded
        raise RuntimeError(f"Invalid timetable JSON in --input-json: {input_json}")

    auth_header, auth_notes = resolve_auth_header(session, token_file, auto_auth=auto_auth)
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://abema.tv",
        "Referer": "https://abema.tv/",
    }
    if auth_header:
        headers["Authorization"] = auth_header

    custom_url = os.getenv("ABEMA_TIMETABLE_URL", "").strip()
    urls = [custom_url] if custom_url else DEFAULT_TIMETABLE_URLS

    errors: list[str] = list(auth_notes)
    refreshed_on_401 = False

    for base_url in urls:
        params = {"debug": "false"} if "timetable/dataSet" in base_url else {}
        try:
            resp = session.get(base_url, headers=headers, params=params, timeout=(8, 25))
            if resp.status_code == 401 and auto_auth and not refreshed_on_401:
                refreshed_on_401 = True
                fresh_auth, fresh_err = _request_guest_token(session, token_file)
                if fresh_auth:
                    headers["Authorization"] = fresh_auth
                    resp = session.get(base_url, headers=headers, params=params, timeout=(8, 25))
                elif fresh_err:
                    errors.append(fresh_err)

            if resp.status_code == 200:
                try:
                    payload = resp.json()
                except Exception as exc:
                    snippet = (resp.text or "")[:120].replace("\n", " ")
                    errors.append(f"{base_url} -> 200 non-JSON ({exc}): {snippet}")
                    continue
                normalized = _normalize_timetable(payload)
                if normalized is not None:
                    fallback_path.parent.mkdir(parents=True, exist_ok=True)
                    tmp = fallback_path.with_suffix(".tmp")
                    tmp.write_text(json.dumps(normalized, ensure_ascii=False), encoding="utf-8")
                    tmp.replace(fallback_path)
                    return normalized
                keys = list(payload.keys()) if isinstance(payload, dict) else type(payload).__name__
                errors.append(f"{base_url} -> 200 unexpected schema ({keys})")
            else:
                snippet = (resp.text or "")[:160].replace("\n", " ")
                errors.append(f"{base_url} -> HTTP {resp.status_code}: {snippet}")
        except Exception as exc:
            errors.append(f"{base_url} -> {type(exc).__name__}: {exc}")

    if fallback_path.exists():
        try:
            cached = _normalize_timetable(json.loads(fallback_path.read_text(encoding="utf-8")))
            if cached is not None:
                print(
                    f"[WARN] Upstream timetable failed ({' | '.join(errors)}); "
                    f"using cached fallback: {fallback_path}"
                )
                return cached
        except Exception as exc:
            errors.append(f"fallback({fallback_path}) -> {type(exc).__name__}: {exc}")

    raise RuntimeError("Failed to fetch Abema timetable: " + " | ".join(errors))


def load_cache(cache_path: Path) -> dict[str, dict[str, str]]:
    if not cache_path.exists():
        return {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_cache(cache_path: Path, cache: dict[str, dict[str, str]]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = cache_path.with_suffix(".tmp")
    tmp_path.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    tmp_path.replace(cache_path)


def translate_incremental(
    queue: list[str],
    target_lang: str,
    cache: dict[str, dict[str, str]],
    batch_limit: int,
    max_runtime_sec: float,
    workers: int,
    cache_path: Path,
) -> dict:
    lang_cache = cache.setdefault(target_lang, {})
    unique_queue = list(dict.fromkeys(queue))
    pending = [t for t in unique_queue if t and t not in lang_cache]
    total_unique = len(unique_queue)
    cached_before = max(0, total_unique - len(pending))

    batch = pending[:batch_limit] if (batch_limit and batch_limit > 0) else pending

    lock = threading.Lock()
    rate_lock = threading.Lock()
    last_req = [0.0]
    started = time.monotonic()
    translated_now = 0

    def one(text: str) -> str | None:
        url = (
            "https://translate.googleapis.com/translate_a/single"
            f"?client=gtx&sl=ja&tl={quote(target_lang)}&dt=t&q={quote(text)}"
        )
        try:
            with rate_lock:
                now = time.monotonic()
                wait = 0.05 - (now - last_req[0])
                if wait > 0:
                    time.sleep(wait)
                resp = requests.get(url, timeout=(4, 10))
                last_req[0] = time.monotonic()
            if resp.status_code == 200:
                payload = resp.json()
                if isinstance(payload, list) and payload and isinstance(payload[0], list):
                    parts = [
                        seg[0]
                        for seg in payload[0]
                        if isinstance(seg, list) and seg and isinstance(seg[0], str)
                    ]
                    joined = "".join(parts).strip()
                    if joined:
                        return joined
        except Exception:
            return None
        return None

    try:
        if batch:
            with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
                futures = {pool.submit(one, t): t for t in batch}
                for fut in as_completed(futures):
                    if (time.monotonic() - started) >= max_runtime_sec:
                        break
                    orig = futures[fut]
                    try:
                        val = fut.result(timeout=12)
                    except Exception:
                        val = None
                    if val is not None:
                        with lock:
                            lang_cache[orig] = val
                            translated_now += 1
    finally:
        save_cache(cache_path, cache)

    remaining_after = sum(1 for t in unique_queue if t not in lang_cache)
    cached_after = max(0, total_unique - remaining_after)
    coverage_pct = round((cached_after / total_unique) * 100, 1) if total_unique else 100.0

    return {
        "total_unique": total_unique,
        "cached_before": cached_before,
        "batch_budget": len(batch),
        "translated_now": translated_now,
        "remaining_after_run": remaining_after,
        "coverage_pct": coverage_pct,
        "elapsed_sec": round(time.monotonic() - started, 1),
    }


def format_xmltv_ts(utime) -> str:
    dt = datetime.datetime.fromtimestamp(float(utime), datetime.timezone.utc)
    return dt.strftime("%Y%m%d%H%M%S +0000")


def build_xmltv(
    channels: list[dict],
    slots: list[dict],
    lang: str,
    cache: dict[str, dict[str, str]],
    translate_desc: bool,
) -> str:
    lines = ["<?xml version='1.0' encoding='UTF-8'?>", "<tv>"]
    for ch in channels:
        ch_id = html.escape(str(ch.get("id", "")))
        title = html.escape(str(ch.get("name") or ch_id))
        logo = html.escape(f"https://image.p-c2-x.abema-tv.com/image/channels/{ch_id}/logo.png")
        lines.append(
            f'<channel id="{ch_id}">\n'
            f"  <display-name>{title}</display-name>\n"
            f'  <icon src="{logo}" />\n'
            f"</channel>"
        )

    lang_cache = cache.get(lang, {})
    for slot in slots:
        ch_id = html.escape(str(slot.get("channelId", "")))
        slot_id = html.escape(str(slot.get("id", "")))
        start = format_xmltv_ts(slot.get("startAt", 0))
        stop = format_xmltv_ts(slot.get("endAt", 0))

        raw_title = str(slot.get("title", ""))
        raw_desc = str(slot.get("content", ""))
        t_clean = raw_title.strip()
        d_clean = raw_desc.strip()

        if lang in ("en", "id"):
            raw_title = lang_cache.get(t_clean, raw_title)
            if translate_desc and d_clean:
                raw_desc = lang_cache.get(d_clean, raw_desc)

        prog_id = html.escape(str(slot.get("displayProgramId", "")))
        icon = html.escape(
            f"https://image.p-c2-x.abema-tv.com/image/programs/{prog_id}/thumb001.png"
        )
        lines.append(
            f'<programme channel="{ch_id}" start="{start}" stop="{stop}" catchup-id="{slot_id}">\n'
            f"  <title>{html.escape(raw_title)}</title>\n"
            f"  <desc>{html.escape(raw_desc)}</desc>\n"
            f'  <icon src="{icon}" />\n'
            f"</programme>"
        )

    lines.append("</tv>")
    return "\n".join(lines)


def _resolve_repo_info(repo_slug: str, branch: str) -> tuple[str, str]:
    slug = (repo_slug or os.getenv("GITHUB_REPOSITORY") or "herycp/abema-epg").strip()
    ref = (branch or os.getenv("GITHUB_REF_NAME") or "main").strip()
    if ref.startswith("refs/heads/"):
        ref = ref[len("refs/heads/"):]
    return slug, ref or "main"


def build_readme_report_section(
    report: dict,
    out_dir: Path,
    repo_slug: str = "",
    branch: str = "",
) -> str:
    slug, ref = _resolve_repo_info(repo_slug, branch)
    raw_base = f"https://raw.githubusercontent.com/{slug}/{ref}/{out_dir.as_posix().strip('/')}"
    generated_at = report.get("generated_at_utc", "")
    keep_days = report.get("keep_days", 0)
    cron_min = report.get("cron_interval_minutes", 30)
    catchup_meta = report.get("catchup_slots", {})
    langs: dict[str, dict] = report.get("languages", {})

    rows = [
        "| Bahasa | Mode / Status | Raw Total | Unique After Dedup | Dedup Removed | Dedup (%) | Total Queue | Cached | Batch / Queued | Done Now | Remaining | Coverage |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]

    for lang, st in langs.items():
        if lang == "ja":
            rows.append(
                f"| `ja` | `{st.get('mode', 'full')}` | {st.get('slots', 0)} | {st.get('slots', 0)} | 0 | 0.0% | {st.get('slots', 0)} | - | 0 | 0 | 0 | 100.0% |"
            )
            continue

        raw_total = int(st.get("raw_total", 0))
        unique_total = int(st.get("unique_after_dedup", 0))
        removed = int(st.get("dedup_removed", 0))
        dedup_pct = float(st.get("dedup_percent", 0.0))
        total_q = int(st.get("total_unique", 0))
        cached = int(st.get("cached_before", 0))
        batch_budget = int(st.get("batch_budget", 0))
        translated_now = int(st.get("translated_now", 0))
        remaining = int(st.get("remaining_after_run", 0))
        cov = float(st.get("coverage_pct", 0.0))
        status = "done" if remaining == 0 and total_q > 0 else "running"

        rows.append(
            f"| `{lang}` | `{status}` | {raw_total} | {unique_total} | {removed} | {dedup_pct:.1f}% | "
            f"{total_q} | {cached} | {batch_budget} | {translated_now} | {remaining} | {cov:.1f}% |"
        )

    table_md = "\n".join(rows)

    return "\n".join(
        [
            README_START_MARKER,
            "## Laporan Progress Translate EPG",
            "",
            "Bagian ini di-generate otomatis oleh `scripts/generate_abema_epg.py` setelah satu siklus jalan "
            f"(cron `*/{cron_min} * * * *`, `keep_days={keep_days}`, update terakhir UTC: `{generated_at}`). "
            "EPG Jepang (`abema.xml`) dibuat penuh tanpa batas hari, sedangkan bahasa terjemahan dicicil per run "
            "dengan deduplikasi dan cache persisten.",
            "",
            "### Cara Pasang & Alamat Raw",
            "",
            f"- **Status JSON**: `{raw_base}/status.json`",
            f"- **Catchup Slots JSON**: `{raw_base}/{catchup_meta.get('file', 'catchup_slots.json')}` "
            f"(`{catchup_meta.get('slots_count', 0)}` slot, updated={catchup_meta.get('updated', False)})",
            f"- **EPG Jepang (Full)**: `{raw_base}/abema.xml`",
            f"- **EPG Inggris (Cicilan)**: `{raw_base}/abema-en.xml`",
            f"- **EPG Indonesia (Cicilan)**: `{raw_base}/abema-id.xml`",
            "",
            "```bash",
            f'curl -s "{raw_base}/status.json"',
            "```",
            "",
            "### Progress Terjemahan",
            "",
            table_md,
            README_END_MARKER,
        ]
    )


def update_readme(readme_path: Path, section_md: str) -> None:
    readme_path.parent.mkdir(parents=True, exist_ok=True)
    if readme_path.exists():
        content = readme_path.read_text(encoding="utf-8")
        if README_START_MARKER in content and README_END_MARKER in content:
            start_idx = content.index(README_START_MARKER)
            end_idx = content.index(README_END_MARKER) + len(README_END_MARKER)
            new_content = content[:start_idx] + section_md + content[end_idx:]
        else:
            sep = "" if content.endswith("\n") else "\n"
            new_content = f"{content}{sep}\n{section_md}\n"
    else:
        new_content = f"# Abema EPG\n\n{section_md}\n"

    tmp_path = readme_path.with_suffix(".tmp")
    tmp_path.write_text(new_content, encoding="utf-8")
    tmp_path.replace(readme_path)


def main() -> None:
    args = parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_path = Path(args.cache_file)
    token_path = Path(args.token_file)
    fallback_path = Path(args.fallback_timetable)
    catchup_path = (
        Path(args.catchup_slots_file)
        if args.catchup_slots_file.strip()
        else out_dir / "catchup_slots.json"
    )
    cache = load_cache(cache_path)

    with requests.Session() as session:
        timetable = fetch_timetable(
            session,
            args.input_json,
            fallback_path,
            token_file=token_path,
            auto_auth=args.auto_auth,
        )

    channels = sorted(timetable.get("channels", []), key=lambda c: str(c.get("id", "")))
    filtered = filter_slots_by_keep_days(timetable.get("slots", []), keep_days=args.keep_days)
    slots = curate_slots(filtered)

    catchup_meta = sync_catchup_slots_json(catchup_path, slots)

    ja_xml = build_xmltv(channels, slots, "ja", cache, False)
    (out_dir / "abema.xml").write_text(ja_xml, encoding="utf-8")

    queue, raw_total, unique_total = build_priority_queue(slots, translate_desc=args.translate_desc)
    removed = max(0, raw_total - unique_total)

    langs = [x.strip().lower() for x in args.translate_langs.split(",") if x.strip()]
    stats: dict[str, dict] = {
        "ja": {"file": "abema.xml", "slots": len(slots), "mode": "full"}
    }

    for lang in langs:
        if lang in ("ja", "jp", "orig", "raw"):
            continue
        t_stats = translate_incremental(
            queue=queue,
            target_lang=lang,
            cache=cache,
            batch_limit=args.batch_per_lang,
            max_runtime_sec=args.max_runtime_sec,
            workers=args.workers,
            cache_path=cache_path,
        )
        xml_text = build_xmltv(channels, slots, lang, cache, args.translate_desc)
        filename = "abema-en.xml" if lang == "en" else f"abema-{lang}.xml"
        (out_dir / filename).write_text(xml_text, encoding="utf-8")

        stats[lang] = {
            "file": filename,
            "slots": len(slots),
            "raw_total": raw_total,
            "unique_after_dedup": unique_total,
            "dedup_removed": removed,
            "dedup_percent": round((removed / raw_total) * 100, 1) if raw_total else 0.0,
            **t_stats,
        }

    report = {
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "keep_days": args.keep_days,
        "cron_interval_minutes": 30,
        "channels": len(channels),
        "catchup_slots": catchup_meta,
        "languages": stats,
    }
    (out_dir / "status.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    section_md = build_readme_report_section(
        report=report,
        out_dir=out_dir,
        repo_slug=args.repo_slug,
        branch=args.branch,
    )
    update_readme(Path(args.readme_file), section_md)
    print(json.dumps({"catchup_slots": catchup_meta, "languages": stats}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()