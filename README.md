# Google Photos Near-Duplicate Finder

A local web app that scans your Google Photos library, identifies visually similar burst-shot photos, and helps you delete the ones you don't need.

## How It Works

1. Connects to Google Photos via OAuth 2.0
2. Downloads 256×256 thumbnails and computes a [dHash](http://www.hackerfactor.com/blog/index.php?/archives/529-Kind-of-Like-That.html) for each photo
3. Groups photos taken within a configurable time window (default: 5 min) and compares their hashes
4. Presents duplicate groups in a browser UI for side-by-side review
5. Shows Google Photos links for selected photos — you delete them manually (the API doesn't support deletion)

Photo hashes are cached in a local SQLite database (`cache.db`), so subsequent scans are incremental.

---

## Setup

### 1. Create a Google Cloud Project

1. Go to [console.cloud.google.com](https://console.cloud.google.com/)
2. Create a new project (or use an existing one)
3. In the left menu, go to **APIs & Services → Library**
4. Search for **Google Photos Library API** and click **Enable**

### 2. Configure OAuth Credentials

1. Go to **APIs & Services → Credentials**
2. Click **Create Credentials → OAuth client ID**
3. If prompted, configure the **OAuth consent screen** first:
   - User type: **External**
   - Fill in app name (e.g., "My Duplicate Finder"), support email
   - Add scope: `.../auth/photoslibrary.readonly`
   - **Add your Google account as a Test User** (this keeps the app in Testing mode, which allows access to all your photos even after March 2025)
4. Back in Credentials, create an OAuth client ID:
   - Application type: **Web application**
   - Authorized redirect URIs: `http://localhost:5000/auth/callback`
5. Download the JSON file and save it as **`client_secret.json`** in the project root

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

Python 3.10+ required.

### 4. Run the App

```bash
python app.py
```

Open [http://localhost:5000](http://localhost:5000) in your browser.

---

## Usage

1. **Connect** — Click "Connect Google Photos" and sign in with your Google account
2. **Scan** — Configure the time window and similarity threshold, then click "Start Scan"
   - The scan fetches thumbnails for new photos (cached photos are skipped on re-runs)
   - Progress is shown in real time
3. **Review** — Browse duplicate groups side by side; toggle Keep/Delete/Skip per photo
4. **Delete** — Click "Confirm Deletions" to get a list of Google Photos links; open each and delete manually

---

## Configuration

| Parameter | Default | Description |
|-----------|---------|-------------|
| Time window | 5 min | Photos taken within this window are candidates for comparison |
| Similarity threshold | 10 | Max dHash Hamming distance (0 = identical, ≤10 = near-duplicate, 64 = max) |

---

## Notes on the Google Photos API

- **No delete API**: Google Photos does not provide a delete endpoint in its API. Deletion must be done through the Google Photos UI.
- **API scope**: `photoslibrary.readonly` requires the app to be in **Testing** mode (or published). For personal use, keeping it in Testing mode (with yourself as a test user) is sufficient and grants access to all your photos.
- **Base URLs expire**: Photo base URLs are valid for ~60 minutes. They are fetched fresh during each scan and are not stored in the cache.

---

## Privacy

- No photo data is sent to any server other than Google
- Thumbnail hashes (not the images themselves) are stored locally in `cache.db`
- OAuth tokens are stored only in the Flask session (in-memory, cleared on restart)
