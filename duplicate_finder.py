from datetime import datetime, timezone
import imagehash
from collections import defaultdict

DEFAULT_TIME_WINDOW_MINUTES = 5
DEFAULT_HASH_DISTANCE_THRESHOLD = 10


def _parse_time(creation_time_str):
    """Parse ISO 8601 timestamp from Google Photos API."""
    if not creation_time_str:
        return datetime.min.replace(tzinfo=timezone.utc)
    try:
        # Handle both 'Z' suffix and '+00:00'
        ts = creation_time_str.replace("Z", "+00:00")
        return datetime.fromisoformat(ts)
    except ValueError:
        return datetime.min.replace(tzinfo=timezone.utc)


def _hamming_distance(hash_str_a, hash_str_b):
    """Compute Hamming distance between two hex hash strings."""
    try:
        h1 = imagehash.hex_to_hash(hash_str_a)
        h2 = imagehash.hex_to_hash(hash_str_b)
        return h1 - h2
    except Exception:
        return 999


def find_duplicate_groups(
    photos,
    time_window_minutes=DEFAULT_TIME_WINDOW_MINUTES,
    hash_distance_threshold=DEFAULT_HASH_DISTANCE_THRESHOLD,
):
    """
    Find groups of visually similar photos.

    Args:
        photos: list of dicts with keys: media_id, filename, creation_time, dhash, product_url
        time_window_minutes: photos within this time window are candidates for comparison
        hash_distance_threshold: max dHash Hamming distance to consider similar (0=identical)

    Returns:
        list of groups, each group is a list of photo dicts with added 'similarity' key
    """
    if not photos:
        return []

    # Sort by creation time
    sorted_photos = sorted(photos, key=lambda p: _parse_time(p["creation_time"]))
    time_window_secs = time_window_minutes * 60

    # Build temporal groups: sliding window
    # Each photo is compared only to nearby photos within time_window
    n = len(sorted_photos)
    times = [_parse_time(p["creation_time"]) for p in sorted_photos]

    # Union-Find for grouping
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x, y):
        px, py = find(x), find(y)
        if px != py:
            parent[px] = py

    # For each photo, compare with temporally nearby photos
    for i in range(n):
        for j in range(i + 1, n):
            delta = (times[j] - times[i]).total_seconds()
            if delta > time_window_secs:
                break  # sorted, so no need to check further
            dist = _hamming_distance(sorted_photos[i]["dhash"], sorted_photos[j]["dhash"])
            if dist <= hash_distance_threshold:
                union(i, j)

    # Collect groups
    groups_map = defaultdict(list)
    for i in range(n):
        groups_map[find(i)].append(i)

    # Build output: only groups with 2+ photos
    duplicate_groups = []
    for root, indices in groups_map.items():
        if len(indices) < 2:
            continue

        group_photos = []
        for i in indices:
            photo = dict(sorted_photos[i])
            # Compute min distance to any other photo in group (as similarity score)
            min_dist = min(
                _hamming_distance(sorted_photos[i]["dhash"], sorted_photos[j]["dhash"])
                for j in indices
                if j != i
            )
            photo["min_distance"] = min_dist
            photo["similarity_pct"] = max(0, round((1 - min_dist / 64) * 100))
            group_photos.append(photo)

        # Sort group: oldest first
        group_photos.sort(key=lambda p: _parse_time(p["creation_time"]))
        duplicate_groups.append(group_photos)

    # Sort groups by creation time of first photo
    duplicate_groups.sort(key=lambda g: _parse_time(g[0]["creation_time"]))
    return duplicate_groups
