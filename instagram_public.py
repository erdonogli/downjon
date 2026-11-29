import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

from instaloader import Instaloader, Post
from instaloader.exceptions import InstaloaderException
from requests import RequestException

from downloads import MAX_BYTES, MAX_FILES


def download_item(context, folder, index, item):
    url = item.video_url if item.is_video else item.display_url
    if not url:
        return
    address = urlsplit(url)
    host = address.hostname or ""
    if address.scheme != "https" or not host.endswith((".cdninstagram.com", ".fbcdn.net")):
        return
    suffix = ".mp4" if item.is_video else ".jpg"
    destination = folder / f"instagram-{index:02d}{suffix}"
    partial = destination.with_suffix(".part")
    try:
        with context.get_raw(url) as response, partial.open("wb") as file:
            expected_type = "video/" if item.is_video else "image/"
            if not response.headers.get("Content-Type", "").startswith(expected_type):
                return
            size = 0
            for chunk in response.iter_content(chunk_size=128 * 1024):
                size += len(chunk)
                if size > MAX_BYTES:
                    return
                file.write(chunk)
        if size:
            partial.replace(destination)
    except (InstaloaderException, RequestException):
        pass
    finally:
        partial.unlink(missing_ok=True)


def download_post(shortcode, folder):
    with Instaloader(quiet=True, request_timeout=12, max_connection_attempts=1) as loader:
        post = Post.from_shortcode(loader.context, shortcode)
        items = list(post.get_sidecar_nodes(end=MAX_FILES - 1)) if post.typename == "GraphSidecar" else [post]
        with ThreadPoolExecutor(max_workers=4) as pool:
            tasks = [
                pool.submit(download_item, loader.context, folder, index, item)
                for index, item in enumerate(items, 1)
            ]
            for task in tasks:
                task.result()


if __name__ == "__main__":
    download_post(sys.argv[1], Path(sys.argv[2]))
