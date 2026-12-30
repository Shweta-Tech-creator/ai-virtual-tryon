import json
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any

from config import settings

_DB_LOCK = threading.Lock()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect() -> sqlite3.Connection:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(settings.db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS uploaded_images (
                    image_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    sha256 TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS garments (
                    garment_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    image_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    job_type TEXT NOT NULL,
                    engine TEXT NOT NULL DEFAULT 'yisol/IDM-VTON',
                    status TEXT NOT NULL,
                    stage_label TEXT NOT NULL,
                    progress_pct INTEGER NOT NULL,
                    result_id TEXT,
                    output_image_url TEXT,
                    video_file TEXT,
                    error TEXT,
                    error_details_json TEXT NOT NULL,
                    cancel_requested INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tryon_results (
                    result_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    person_image_id TEXT NOT NULL,
                    garment_id TEXT NOT NULL,
                    person_file TEXT NOT NULL,
                    garment_file TEXT NOT NULL,
                    result_file TEXT NOT NULL,
                    mask_file TEXT,
                    category TEXT NOT NULL,
                    garment_description TEXT NOT NULL,
                    engine TEXT NOT NULL DEFAULT 'yisol/IDM-VTON',
                    denoise_steps INTEGER NOT NULL,
                    seed INTEGER NOT NULL,
                    is_saved INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS generated_videos (
                    video_id TEXT PRIMARY KEY,
                    result_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    video_file TEXT NOT NULL,
                    fps INTEGER NOT NULL,
                    num_frames INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            for table, default_val in (("jobs", "'yisol/IDM-VTON'"), ("tryon_results", "'yisol/IDM-VTON'")):
                cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
                if "engine" not in cols:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN engine TEXT NOT NULL DEFAULT {default_val}")
            job_cols = {r[1] for r in conn.execute("PRAGMA table_info(jobs)").fetchall()}
            if "output_image_url" not in job_cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN output_image_url TEXT")
            if "video_file" not in job_cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN video_file TEXT")
            conn.execute(
                "INSERT OR IGNORE INTO users (user_id, display_name, created_at) VALUES (?, ?, ?)",
                ("local_atelier_user", "Atelier User", _utc_now()),
            )
            conn.commit()
        finally:
            conn.close()


def ensure_user(user_id: str) -> None:
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                "INSERT OR IGNORE INTO users (user_id, display_name, created_at) VALUES (?, ?, ?)",
                (user_id, user_id, _utc_now()),
            )
            conn.commit()
        finally:
            conn.close()


def record_uploaded_image(
    image_id: str,
    user_id: str,
    kind: str,
    filename: str,
    file_path: str,
    width: int,
    height: int,
    sha256: str,
) -> None:
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO uploaded_images
                (image_id, user_id, kind, filename, file_path, width, height, sha256, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (image_id, user_id, kind, filename, file_path, width, height, sha256, _utc_now()),
            )
            conn.commit()
        finally:
            conn.close()


def record_garment(
    garment_id: str,
    user_id: str,
    image_id: str,
    category: str,
    description: str,
) -> None:
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO garments (garment_id, user_id, image_id, category, description, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (garment_id, user_id, image_id, category, description, _utc_now()),
            )
            conn.commit()
        finally:
            conn.close()


def create_job(
    job_id: str,
    job_type: str,
    stage_label: str,
    engine: str = "yisol/IDM-VTON",
) -> dict[str, Any]:
    now = _utc_now()
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO jobs (job_id, job_type, engine, status, stage_label, progress_pct, error_details_json, created_at, updated_at)
                VALUES (?, ?, ?, 'queued', ?, 0, '[]', ?, ?)
                """,
                (job_id, job_type, engine, stage_label, now, now),
            )
            conn.commit()
        finally:
            conn.close()
    return get_job(job_id) or {}


def update_job(
    job_id: str,
    *,
    status: str | None = None,
    stage_label: str | None = None,
    progress_pct: int | None = None,
    result_id: str | None = None,
    output_image_url: str | None = None,
    video_file: str | None = None,
    error: str | None = None,
    error_details: list[str] | None = None,
) -> None:
    fields: list[str] = ["updated_at = ?"]
    values: list[Any] = [_utc_now()]
    if status is not None:
        fields.append("status = ?")
        values.append(status)
    if stage_label is not None:
        fields.append("stage_label = ?")
        values.append(stage_label)
    if progress_pct is not None:
        fields.append("progress_pct = ?")
        values.append(progress_pct)
    if result_id is not None:
        fields.append("result_id = ?")
        values.append(result_id)
    if output_image_url is not None:
        fields.append("output_image_url = ?")
        values.append(output_image_url)
    if video_file is not None:
        fields.append("video_file = ?")
        values.append(video_file)
    if error is not None:
        fields.append("error = ?")
        values.append(error)
    if error_details is not None:
        fields.append("error_details_json = ?")
        values.append(json.dumps(error_details))

    values.append(job_id)
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(f"UPDATE jobs SET {', '.join(fields)} WHERE job_id = ?", values)
            conn.commit()
        finally:
            conn.close()


def request_job_cancel(job_id: str) -> dict[str, Any] | None:
    with _DB_LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            if row is None:
                return None
            if row["status"] not in ("completed", "failed", "cancelled"):
                conn.execute(
                    "UPDATE jobs SET cancel_requested = 1, status = 'cancelled', stage_label = 'Cancelled by user', updated_at = ? WHERE job_id = ?",
                    (_utc_now(), job_id),
                )
                conn.commit()
        finally:
            conn.close()
    return get_job(job_id)


def is_job_cancelled(job_id: str) -> bool:
    with _DB_LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT cancel_requested, status FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            if row is None:
                return True
            return bool(row["cancel_requested"]) or row["status"] == "cancelled"
        finally:
            conn.close()


def get_job(job_id: str) -> dict[str, Any] | None:
    with _DB_LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            if row is None:
                return None
            keys = set(row.keys())
            result_id = row["result_id"]
            output_image_url = row["output_image_url"] if "output_image_url" in keys else None
            job_video_file = row["video_file"] if "video_file" in keys else None
            video_url = f"/api/v1/files/videos/{job_video_file}" if job_video_file else None
            if not video_url and result_id:
                v = conn.execute(
                    "SELECT video_file FROM generated_videos WHERE result_id = ? ORDER BY created_at DESC LIMIT 1",
                    (result_id,),
                ).fetchone()
                if v:
                    video_url = f"/api/v1/files/videos/{v['video_file']}"
            return {
                "job_id": row["job_id"],
                "job_type": row["job_type"],
                "engine": row["engine"] if "engine" in keys else "yisol/IDM-VTON",
                "status": row["status"],
                "stage_label": row["stage_label"],
                "progress_pct": row["progress_pct"],
                "result_id": result_id,
                "result_url": output_image_url or (f"/api/v1/results/{result_id}" if result_id else None),
                "output_image_url": output_image_url,
                "video_url": video_url,
                "error": row["error"],
                "error_details": json.loads(row["error_details_json"] or "[]"),
            }
        finally:
            conn.close()


def save_tryon_result(
    *,
    result_id: str,
    user_id: str,
    person_image_id: str,
    garment_id: str,
    person_file: str,
    garment_file: str,
    result_file: str,
    mask_file: str | None,
    category: str,
    garment_description: str,
    denoise_steps: int,
    seed: int,
    engine: str = "yisol/IDM-VTON",
) -> dict[str, Any]:
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO tryon_results
                (result_id, user_id, person_image_id, garment_id, person_file, garment_file,
                 result_file, mask_file, category, garment_description, engine, denoise_steps, seed, is_saved, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    result_id,
                    user_id,
                    person_image_id,
                    garment_id,
                    person_file,
                    garment_file,
                    result_file,
                    mask_file,
                    category,
                    garment_description,
                    engine,
                    denoise_steps,
                    seed,
                    _utc_now(),
                ),
            )
            conn.commit()
        finally:
            conn.close()
    return get_result(result_id) or {}


def _serialize_result(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    video_row = conn.execute(
        "SELECT video_file, prompt FROM generated_videos WHERE result_id = ? ORDER BY created_at DESC LIMIT 1",
        (row["result_id"],),
    ).fetchone()
    return {
        "result_id": row["result_id"],
        "user_id": row["user_id"],
        "category": row["category"],
        "garment_description": row["garment_description"],
        "engine": row["engine"] if "engine" in row.keys() else "yisol/IDM-VTON",
        "person_image_url": f"/api/v1/files/uploads/{row['person_file']}",
        "garment_image_url": f"/api/v1/files/uploads/{row['garment_file']}",
        "result_image_url": f"/api/v1/files/results/{row['result_file']}",
        "mask_image_url": f"/api/v1/files/masks/{row['mask_file']}" if row["mask_file"] else None,
        "video_url": f"/api/v1/files/videos/{video_row['video_file']}" if video_row else None,
        "video_prompt": video_row["prompt"] if video_row else None,
        "denoise_steps": row["denoise_steps"],
        "seed": row["seed"],
        "is_saved": bool(row["is_saved"]),
        "created_at": row["created_at"],
    }


def get_result(result_id: str) -> dict[str, Any] | None:
    with _DB_LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM tryon_results WHERE result_id = ?", (result_id,)).fetchone()
            if row is None:
                return None
            return _serialize_result(conn, row)
        finally:
            conn.close()


def get_result_raw_row(result_id: str) -> dict[str, Any] | None:
    with _DB_LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM tryon_results WHERE result_id = ?", (result_id,)).fetchone()
            return dict(row) if row is not None else None
        finally:
            conn.close()


def list_gallery(saved_only: bool = False) -> list[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            sql = "SELECT * FROM tryon_results"
            if saved_only:
                sql += " WHERE is_saved = 1"
            sql += " ORDER BY created_at DESC LIMIT 100"
            rows = conn.execute(sql).fetchall()
            return [_serialize_result(conn, r) for r in rows]
        finally:
            conn.close()


def set_result_saved(result_id: str, saved: bool) -> dict[str, Any] | None:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                "UPDATE tryon_results SET is_saved = ? WHERE result_id = ?",
                (1 if saved else 0, result_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                return None
        finally:
            conn.close()
    return get_result(result_id)


def delete_result(result_id: str) -> dict[str, Any] | None:
    with _DB_LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM tryon_results WHERE result_id = ?", (result_id,)).fetchone()
            if row is None:
                return None
            videos = conn.execute("SELECT video_file FROM generated_videos WHERE result_id = ?", (result_id,)).fetchall()
            conn.execute("DELETE FROM generated_videos WHERE result_id = ?", (result_id,))
            conn.execute("DELETE FROM tryon_results WHERE result_id = ?", (result_id,))
            conn.commit()
            info = dict(row)
            info["video_files"] = [v["video_file"] for v in videos]
            return info
        finally:
            conn.close()


def record_generated_video(
    *,
    video_id: str,
    result_id: str,
    user_id: str,
    prompt: str,
    video_file: str,
    fps: int,
    num_frames: int,
) -> None:
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO generated_videos (video_id, result_id, user_id, prompt, video_file, fps, num_frames, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (video_id, result_id, user_id, prompt, video_file, fps, num_frames, _utc_now()),
            )
            conn.commit()
        finally:
            conn.close()
