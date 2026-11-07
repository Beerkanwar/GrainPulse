import os
import sys
import json
import subprocess
import urllib.request
import urllib.error

REPO = "Beerkanwar/GrainPulse"
TAG = "v1.0.0"
TITLE = "GrainPulse 1.0.0"
ZIP_PATH = os.path.abspath("dist/GrainPulse-v1.0.0-Windows-x64.zip")
NOTES_PATH = os.path.abspath("RELEASE_NOTES.md")

def get_github_token():
    proc = subprocess.Popen(
        ["git", "credential", "fill"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    stdout, _ = proc.communicate("protocol=https\nhost=github.com\n\n")
    for line in stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1].strip()
    return None

def main():
    token = get_github_token()
    if not token:
        print("[ERROR] Could not retrieve GitHub token from Git Credential Manager.")
        sys.exit(1)

    print(f"[INFO] Authenticated with GitHub token (length={len(token)}).")

    if not os.path.exists(ZIP_PATH):
        print(f"[ERROR] Release zip not found at: {ZIP_PATH}")
        sys.exit(1)

    file_size_mb = os.path.getsize(ZIP_PATH) / (1024 * 1024)
    print(f"[INFO] Release package found: {ZIP_PATH} ({file_size_mb:.2f} MB)")

    # Read release notes
    body = ""
    if os.path.exists(NOTES_PATH):
        with open(NOTES_PATH, "r", encoding="utf-8") as f:
            body = f.read()

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "GrainPulse-Release-Agent",
        "X-GitHub-Api-Version": "2022-11-28"
    }

    # 1. Check if release already exists for this tag
    release_url = f"https://api.github.com/repos/{REPO}/releases/tags/{TAG}"
    req = urllib.request.Request(release_url, headers=headers)
    release = None

    try:
        with urllib.request.urlopen(req) as resp:
            release = json.loads(resp.read().decode("utf-8"))
            print(f"[INFO] Existing release found: ID {release['id']}")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            print(f"[INFO] Release for tag '{TAG}' does not exist yet. Creating new release...")
        else:
            print(f"[ERROR] Failed checking release: {e}")
            sys.exit(1)

    # 2. Create release if not exists, or update title and body if it exists
    if not release:
        create_url = f"https://api.github.com/repos/{REPO}/releases"
        payload = {
            "tag_name": TAG,
            "target_commitish": "main",
            "name": TITLE,
            "body": body,
            "draft": False,
            "prerelease": False
        }
        create_req = urllib.request.Request(
            create_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={**headers, "Content-Type": "application/json"},
            method="POST"
        )
        try:
            with urllib.request.urlopen(create_req) as resp:
                release = json.loads(resp.read().decode("utf-8"))
                print(f"[SUCCESS] Release created: {release['html_url']} (ID: {release['id']})")
        except urllib.error.HTTPError as e:
            print(f"[ERROR] Failed to create release: {e.code} - {e.read().decode('utf-8')}")
            sys.exit(1)
    else:
        update_url = f"https://api.github.com/repos/{REPO}/releases/{release['id']}"
        update_payload = {
            "name": TITLE,
            "body": body,
            "draft": False,
            "prerelease": False
        }
        update_req = urllib.request.Request(
            update_url,
            data=json.dumps(update_payload).encode("utf-8"),
            headers={**headers, "Content-Type": "application/json"},
            method="PATCH"
        )
        try:
            with urllib.request.urlopen(update_req) as resp:
                release = json.loads(resp.read().decode("utf-8"))
                print(f"[SUCCESS] Updated release heading and description on GitHub: {release['html_url']}")
        except urllib.error.HTTPError as e:
            print(f"[ERROR] Failed to update release: {e.code} - {e.read().decode('utf-8')}")
            sys.exit(1)

    release_id = release["id"]
    upload_url_template = release["upload_url"] # e.g. "https://uploads.github.com/repos/.../assets{?name,label}"
    base_upload_url = upload_url_template.split("{")[0]

    # 3. Check if asset already attached
    assets_url = f"https://api.github.com/repos/{REPO}/releases/{release_id}/assets"
    assets_req = urllib.request.Request(assets_url, headers=headers)
    with urllib.request.urlopen(assets_req) as resp:
        assets = json.loads(resp.read().decode("utf-8"))

    asset_name = os.path.basename(ZIP_PATH)
    for asset in assets:
        if asset["name"] == asset_name:
            print(f"[INFO] Asset '{asset_name}' already exists (ID: {asset['id']}). Deleting old asset...")
            del_req = urllib.request.Request(
                f"https://api.github.com/repos/{REPO}/releases/assets/{asset['id']}",
                headers=headers,
                method="DELETE"
            )
            with urllib.request.urlopen(del_req) as del_resp:
                print(f"[INFO] Old asset deleted.")

    # 4. Upload binary asset
    print(f"[INFO] Uploading {asset_name} ({file_size_mb:.2f} MB) to GitHub Release...")
    upload_url = f"{base_upload_url}?name={asset_name}"
    
    with open(ZIP_PATH, "rb") as f:
        zip_data = f.read()

    upload_headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/zip",
        "Content-Length": str(len(zip_data)),
        "User-Agent": "GrainPulse-Release-Agent"
    }

    upload_req = urllib.request.Request(
        upload_url,
        data=zip_data,
        headers=upload_headers,
        method="POST"
    )

    try:
        with urllib.request.urlopen(upload_req) as resp:
            uploaded_asset = json.loads(resp.read().decode("utf-8"))
            print(f"[SUCCESS] Asset successfully uploaded!")
            print(f"  * Download URL: {uploaded_asset['browser_download_url']}")
            print(f"  * Release Page: {release['html_url']}")
    except urllib.error.HTTPError as e:
        print(f"[ERROR] Failed to upload asset: {e.code} - {e.read().decode('utf-8')}")
        sys.exit(1)

if __name__ == "__main__":
    main()
