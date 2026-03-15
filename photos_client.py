import requests
from io import BytesIO
from PIL import Image

MEDIA_ITEMS_URL = "https://photoslibrary.googleapis.com/v1/mediaItems"
MEDIA_ITEMS_SEARCH_URL = "https://photoslibrary.googleapis.com/v1/mediaItems:search"


def list_all_media_items(credentials):
    """
    Generator yielding MediaItem dicts for all images in the library.
    Each item: {id, filename, baseUrl, productUrl, mediaMetadata}
    """
    headers = {"Authorization": f"Bearer {credentials.token}"}
    params = {"pageSize": 100}

    while True:
        resp = requests.get(MEDIA_ITEMS_URL, headers=headers, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        for item in data.get("mediaItems", []):
            mime = item.get("mimeType", "")
            if mime.startswith("image/"):
                yield item

        next_token = data.get("nextPageToken")
        if not next_token:
            break
        params["pageToken"] = next_token


def list_media_items_in_range(credentials, start_date, end_date):
    """
    Generator yielding image MediaItem dicts within a date range.

    Args:
        credentials: Google OAuth credentials
        start_date: datetime.date — inclusive start
        end_date:   datetime.date — inclusive end
    """
    headers = {"Authorization": f"Bearer {credentials.token}"}
    body = {
        "pageSize": 100,
        "filters": {
            "dateFilter": {
                "ranges": [
                    {
                        "startDate": {
                            "year": start_date.year,
                            "month": start_date.month,
                            "day": start_date.day,
                        },
                        "endDate": {
                            "year": end_date.year,
                            "month": end_date.month,
                            "day": end_date.day,
                        },
                    }
                ]
            },
            "mediaTypeFilter": {"mediaTypes": ["PHOTO"]},
        },
    }

    while True:
        resp = requests.post(MEDIA_ITEMS_SEARCH_URL, headers=headers, json=body, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        for item in data.get("mediaItems", []):
            mime = item.get("mimeType", "")
            if mime.startswith("image/"):
                yield item

        next_token = data.get("nextPageToken")
        if not next_token:
            break
        body["pageToken"] = next_token


def get_thumbnail(base_url, size=256):
    """
    Downloads a thumbnail from a Google Photos baseUrl.
    Returns a PIL Image, or None on failure.
    Note: baseUrls expire after ~60 minutes.
    """
    url = f"{base_url}=w{size}-h{size}"
    try:
        resp = requests.get(url, timeout=20)
        resp.raise_for_status()
        return Image.open(BytesIO(resp.content)).convert("RGB")
    except Exception:
        return None


def count_media_items(credentials):
    """
    Returns the approximate total count of media items (images only).
    Fetches first page only to get a rough idea; iterates for exact count is slow.
    Returns None if unavailable.
    """
    headers = {"Authorization": f"Bearer {credentials.token}"}
    params = {"pageSize": 1}
    try:
        resp = requests.get(MEDIA_ITEMS_URL, headers=headers, params=params, timeout=10)
        resp.raise_for_status()
        # Google Photos API doesn't return total count in the response
        return None
    except Exception:
        return None
