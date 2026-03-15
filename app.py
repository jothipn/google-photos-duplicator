import os
import re
import threading
import uuid
from datetime import date, datetime, timedelta, timezone
from flask import Flask, render_template, redirect, url_for, request, jsonify, session, send_from_directory

import auth
import database
import photos_client
import duplicate_finder

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", os.urandom(32))

# In-memory scan progress store: {job_id: {total, scanned, found_groups, status, groups}}
_scan_jobs = {}
_scan_lock = threading.Lock()

LOCAL_PHOTOS_DIR = os.path.join(os.path.dirname(__file__), "sample-photos")


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------

@app.route("/auth/login")
def auth_login():
    return auth.login()


@app.route("/auth/callback")
def auth_callback():
    return auth.callback()


@app.route("/auth/logout")
def auth_logout():
    return auth.logout()


# ---------------------------------------------------------------------------
# Local testing routes
# ---------------------------------------------------------------------------

@app.route("/local-photos/<path:filename>")
def local_photo(filename):
    return send_from_directory(LOCAL_PHOTOS_DIR, filename)


@app.route("/local")
def local_index():
    return render_template("local.html")


@app.route("/local/scan/start", methods=["POST"])
def local_scan_start():
    job_id = str(uuid.uuid4())
    time_window = int(request.form.get("time_window", duplicate_finder.DEFAULT_TIME_WINDOW_MINUTES))
    threshold = int(request.form.get("threshold", duplicate_finder.DEFAULT_HASH_DISTANCE_THRESHOLD))

    with _scan_lock:
        _scan_jobs[job_id] = {
            "total": 0,
            "scanned": 0,
            "found_groups": 0,
            "status": "running",
            "groups": [],
            "error": None,
            "date_range_label": "Local sample-photos folder",
        }

    session["last_job_id"] = job_id
    session["local_mode"] = True

    thread = threading.Thread(
        target=_run_local_scan,
        args=(job_id, time_window, threshold),
        daemon=True,
    )
    thread.start()
    return jsonify({"job_id": job_id})


def _run_local_scan(job_id, time_window_minutes, hash_distance_threshold):
    try:
        import imagehash
        from PIL import Image

        photo_files = sorted(
            f for f in os.listdir(LOCAL_PHOTOS_DIR)
            if f.lower().endswith((".jpg", ".jpeg", ".png", ".heic", ".webp"))
        )

        with _scan_lock:
            _scan_jobs[job_id]["total"] = len(photo_files)

        photos = []
        for i, filename in enumerate(photo_files):
            path = os.path.join(LOCAL_PHOTOS_DIR, filename)

            # Parse timestamp from Pixel filename: PXL_YYYYMMDD_HHMMSS...
            m = re.match(r"PXL_(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})", filename)
            if m:
                y, mo, d, h, mi, s = m.groups()
                creation_time = f"{y}-{mo}-{d}T{h}:{mi}:{s}+00:00"
            else:
                mtime = os.path.getmtime(path)
                creation_time = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()

            try:
                img = Image.open(path)
                dhash_val = str(imagehash.dhash(img))
            except Exception:
                with _scan_lock:
                    _scan_jobs[job_id]["scanned"] = i + 1
                continue

            photos.append({
                "media_id": filename,
                "filename": filename,
                "creation_time": creation_time,
                "dhash": dhash_val,
                "product_url": f"/local-photos/{filename}",
            })

            with _scan_lock:
                _scan_jobs[job_id]["scanned"] = i + 1

        groups = duplicate_finder.find_duplicate_groups(
            photos,
            time_window_minutes=time_window_minutes,
            hash_distance_threshold=hash_distance_threshold,
        )

        with _scan_lock:
            _scan_jobs[job_id]["found_groups"] = len(groups)
            _scan_jobs[job_id]["groups"] = groups
            _scan_jobs[job_id]["status"] = "done"

    except Exception as e:
        with _scan_lock:
            _scan_jobs[job_id]["status"] = "error"
            _scan_jobs[job_id]["error"] = str(e)


# ---------------------------------------------------------------------------
# Main routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    authenticated = auth.is_authenticated()
    summary = database.get_scan_summary() if authenticated else None
    last_job_id = session.get("last_job_id")
    last_groups_count = None
    if last_job_id:
        with _scan_lock:
            job = _scan_jobs.get(last_job_id, {})
        if job.get("status") == "done":
            last_groups_count = job.get("found_groups", 0)
    return render_template(
        "index.html",
        authenticated=authenticated,
        summary=summary,
        last_job_id=last_job_id,
        last_groups_count=last_groups_count,
    )


# ---------------------------------------------------------------------------
# Scan routes
# ---------------------------------------------------------------------------

@app.route("/scan")
def scan():
    if not auth.is_authenticated() and not session.get("local_mode"):
        return redirect(url_for("auth_login"))
    job_id = session.get("last_job_id")
    job_status = None
    if job_id:
        with _scan_lock:
            job = _scan_jobs.get(job_id, {})
        job_status = job.get("status")
    return render_template("scan.html", job_id=job_id, job_status=job_status)


@app.route("/scan/start", methods=["POST"])
def scan_start():
    if not auth.is_authenticated() and not session.get("local_mode"):
        return jsonify({"error": "not authenticated"}), 401

    creds = auth.get_credentials()
    job_id = str(uuid.uuid4())

    time_window = int(request.form.get("time_window", duplicate_finder.DEFAULT_TIME_WINDOW_MINUTES))
    threshold = int(request.form.get("threshold", duplicate_finder.DEFAULT_HASH_DISTANCE_THRESHOLD))

    # Date range resolution
    today = date.today()
    preset = request.form.get("date_preset", "all")
    start_date = end_date = None
    date_range_label = "All time"

    if preset == "last_month":
        start_date = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
        end_date = today.replace(day=1) - timedelta(days=1)
        date_range_label = f"Last month ({start_date.strftime('%b %Y')})"
    elif preset == "last_2_months":
        first_this_month = today.replace(day=1)
        end_date = first_this_month - timedelta(days=1)
        start_date = (end_date.replace(day=1) - timedelta(days=1)).replace(day=1)
        date_range_label = f"Last 2 months ({start_date.strftime('%b')}–{end_date.strftime('%b %Y')})"
    elif preset == "last_3_months":
        first_this_month = today.replace(day=1)
        # go back 3 calendar months
        m = today.month - 3
        y = today.year
        if m <= 0:
            m += 12
            y -= 1
        start_date = date(y, m, 1)
        end_date = today
        date_range_label = f"Last 3 months ({start_date.strftime('%b')}–{end_date.strftime('%b %Y')})"
    elif preset == "this_year":
        start_date = date(today.year, 1, 1)
        end_date = today
        date_range_label = f"This year ({today.year})"
    elif preset == "custom":
        try:
            start_date = date.fromisoformat(request.form.get("start_date", ""))
            end_date = date.fromisoformat(request.form.get("end_date", ""))
            date_range_label = f"{start_date.isoformat()} to {end_date.isoformat()}"
        except ValueError:
            return jsonify({"error": "Invalid custom dates. Use YYYY-MM-DD format."}), 400

    with _scan_lock:
        _scan_jobs[job_id] = {
            "total": 0,
            "scanned": 0,
            "found_groups": 0,
            "status": "running",
            "groups": [],
            "error": None,
            "date_range_label": date_range_label,
        }

    session["last_job_id"] = job_id

    thread = threading.Thread(
        target=_run_scan,
        args=(job_id, creds, time_window, threshold, start_date, end_date),
        daemon=True,
    )
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/scan/progress")
def scan_progress():
    job_id = request.args.get("job_id") or session.get("last_job_id")
    if not job_id:
        return jsonify({"error": "no job"}), 404
    with _scan_lock:
        job = dict(_scan_jobs.get(job_id, {}))
    job.pop("groups", None)  # don't send groups over progress endpoint
    return jsonify(job)


def _run_scan(job_id, creds, time_window_minutes, hash_distance_threshold, start_date=None, end_date=None):
    try:
        import imagehash
        database.init_db()
        cached_ids = database.get_cached_ids()

        # Fetch items: date-filtered or full library
        all_items = []
        if start_date and end_date:
            for item in photos_client.list_media_items_in_range(creds, start_date, end_date):
                all_items.append(item)
        else:
            for item in photos_client.list_all_media_items(creds):
                all_items.append(item)

        with _scan_lock:
            _scan_jobs[job_id]["total"] = len(all_items)

        scanned = 0
        for item in all_items:
            media_id = item["id"]
            if media_id not in cached_ids:
                img = photos_client.get_thumbnail(item.get("baseUrl", ""), size=256)
                if img:
                    dhash_val = str(imagehash.dhash(img))
                    database.upsert_hash(
                        media_id=media_id,
                        filename=item.get("filename", ""),
                        creation_time=item.get("mediaMetadata", {}).get("creationTime", ""),
                        dhash=dhash_val,
                        product_url=item.get("productUrl", ""),
                    )
            scanned += 1
            with _scan_lock:
                _scan_jobs[job_id]["scanned"] = scanned

        # Find duplicates within the scoped date range
        if start_date and end_date:
            hashes = database.get_hashes_in_range(start_date.isoformat(), end_date.isoformat())
        else:
            hashes = database.get_all_hashes()

        groups = duplicate_finder.find_duplicate_groups(
            hashes,
            time_window_minutes=time_window_minutes,
            hash_distance_threshold=hash_distance_threshold,
        )

        with _scan_lock:
            _scan_jobs[job_id]["found_groups"] = len(groups)
            _scan_jobs[job_id]["groups"] = groups
            _scan_jobs[job_id]["status"] = "done"

    except Exception as e:
        with _scan_lock:
            _scan_jobs[job_id]["status"] = "error"
            _scan_jobs[job_id]["error"] = str(e)


# ---------------------------------------------------------------------------
# Review routes
# ---------------------------------------------------------------------------

@app.route("/review")
def review():
    if not auth.is_authenticated() and not session.get("local_mode"):
        return redirect(url_for("auth_login"))

    job_id = session.get("last_job_id")
    if not job_id:
        return redirect(url_for("scan"))

    with _scan_lock:
        job = _scan_jobs.get(job_id, {})

    if job.get("status") != "done":
        return redirect(url_for("scan"))

    groups = job.get("groups", [])
    return render_template("review.html", groups=groups, total_groups=len(groups))


@app.route("/results", methods=["POST"])
def results():
    if not auth.is_authenticated() and not session.get("local_mode"):
        return redirect(url_for("auth_login"))

    job_id = session.get("last_job_id")
    with _scan_lock:
        job = _scan_jobs.get(job_id, {})

    groups = job.get("groups", [])

    # Build a map of media_id -> photo info
    photo_map = {}
    for group in groups:
        for photo in group:
            photo_map[photo["media_id"]] = photo

    # Get selected IDs to delete
    delete_ids = request.form.getlist("delete")
    photos_to_delete = [photo_map[mid] for mid in delete_ids if mid in photo_map]

    return render_template("results.html", photos_to_delete=photos_to_delete)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    database.init_db()
    app.run(debug=True, port=5000)
