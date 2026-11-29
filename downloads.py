import asyncio
import re
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryFile
from urllib.parse import parse_qs, urlsplit


MAX_BYTES = 50_000_000
MAX_FILES = 20
PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".avif"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm", ".mkv"}
AUDIO_EXTENSIONS = {".mp3"}


class DownloadError(Exception):
    pass


def parse_link(link):
    """Validate supported content URLs and rebuild them without tracking parameters."""
    try:
        parsed = urlsplit(link)
    except ValueError:
        return None
    if parsed.scheme != "https" or not re.fullmatch(r"[a-zA-Z0-9.]+", parsed.netloc):
        return None
    host = parsed.netloc.lower()
    path = parsed.path.rstrip("/")
    if host in {"instagram.com", "www.instagram.com"}:
        if re.fullmatch(r"/(?:(?:p|reel|reels|tv)/[\w-]+|stories/[\w.]+/[0-9]+)", path, re.ASCII):
            return "instagram", f"https://www.instagram.com{path}/"
    elif host in {"tiktok.com", "www.tiktok.com", "m.tiktok.com"}:
        if re.fullmatch(r"/@[\w.-]+/(?:(?:video|photo|story)/[0-9]+|stories)|/t/[a-zA-Z0-9]+", path, re.ASCII):
            return "tiktok", f"https://www.tiktok.com{path}"
    elif host in {"vm.tiktok.com", "vt.tiktok.com"}:
        if re.fullmatch(r"/[a-zA-Z0-9]+", path):
            return "tiktok", f"https://{host}{path}/"
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}:
        video_id = ""
        if host == "youtu.be":
            video_id = path.removeprefix("/")
        elif path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        elif re.fullmatch(r"/(?:shorts|live)/[a-zA-Z0-9_-]{11}", path):
            video_id = path.split("/")[-1]
        if re.fullmatch(r"[a-zA-Z0-9_-]{11}", video_id):
            return "youtube", f"https://www.youtube.com/watch?v={video_id}"
    elif host in {"t.me", "telegram.me"}:
        if re.fullmatch(r"/[a-zA-Z][a-zA-Z0-9_]{0,31}/s/[0-9]{1,10}", path):
            return "telegram", f"https://t.me{path}"
    elif host in {"pinterest.com", "www.pinterest.com"}:
        if re.fullmatch(r"/pin/[0-9]+", path):
            return "pinterest", f"https://www.pinterest.com{path}/"
    elif host == "pin.it":
        if re.fullmatch(r"/[a-zA-Z0-9]+", path):
            return "pinterest", f"https://pin.it{path}"
    return None


async def run_command(*args, stderr=asyncio.subprocess.DEVNULL):
    process = await asyncio.create_subprocess_exec(
        *args,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=stderr,
    )
    try:
        await asyncio.wait_for(process.wait(), timeout=85)
        return process.returncode
    finally:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.wait()


async def run_extractor(module, args, *, stderr=asyncio.subprocess.DEVNULL):
    return await run_command(sys.executable, "-m", module, *args, stderr=stderr)


def youtube_error(diagnostics):
    message = diagnostics.lower()
    network_errors = (
        "proxyerror", "proxy error", "tunnel connection", "403 forbidden",
        "503 service unavailable", "connection refused",
    )
    if any(marker in message for marker in network_errors):
        return "The bot server couldn’t reach YouTube or its media servers. Check the hosting network."
    if "not a bot" in message or "too many requests" in message or "http error 429" in message:
        return "YouTube is limiting downloads from the bot server. Try again later."
    if "javascript runtime" in message or "challenge solving failed" in message:
        return "YouTube extraction needs an up-to-date yt-dlp and a supported JavaScript runtime on the bot server."
    if "sign in" in message or "private video" in message or "unavailable" in message:
        return "YouTube reported that this video is unavailable or requires sign-in."
    return "YouTube returned no downloadable video that fits Telegram’s 50 MB upload limit."


async def download_youtube(link, folder):
    node = shutil.which("node")
    runtime_args = ["--js-runtimes", f"node:{node}"] if node else []
    progressive = "b[ext=mp4]/b"
    video_format = small_format = progressive
    if shutil.which("ffmpeg"):
        video_format = f"bv[ext=mp4][vcodec^=avc1]+ba[ext=m4a]/{progressive}"
        small_format = f"{progressive}/bv[ext=mp4][vcodec^=avc1]+ba[ext=m4a]"
    args = [
        "--ignore-config", "--no-playlist", "--no-live-from-start",
        "--match-filter", "!is_live", "--socket-timeout", "15",
        "--retries", "1", "--fragment-retries", "1",
        "--max-filesize", str(MAX_BYTES), "--windows-filenames",
        "--merge-output-format", "mp4",
        "--output", str(folder / "%(id)s.%(ext)s"), *runtime_args,
    ]
    for format_selector, order in ((video_format, "res:720"), (small_format, "+size,+res")):
        with TemporaryFile() as diagnostics:
            status = await run_extractor("yt_dlp", [
                *args, "--format", format_selector, "--format-sort", order, "--", link,
            ], stderr=diagnostics)
            end = diagnostics.seek(0, 2)
            diagnostics.seek(max(0, end - 8192))
            output = diagnostics.read().decode("utf-8", errors="replace")
        if status == 0:
            files = media_files(folder)
            if any(0 < path.stat().st_size <= MAX_BYTES for path in files):
                return
            for path in files:
                path.unlink()
        elif "requested format is not available" not in output.lower():
            raise DownloadError(youtube_error(output))
    raise DownloadError(youtube_error(output))


async def extract_audio(files, folder):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise DownloadError("Audio downloads require FFmpeg on the bot server.")
    tracks = []
    for index, path in enumerate(files, 1):
        if path.suffix.lower() not in VIDEO_EXTENSIONS:
            continue
        track = folder / f"downjon-audio-{index}.mp3"
        status = await run_command(
            ffmpeg, "-nostdin", "-i", str(path), "-map", "0:a:0", "-b:a", "128k", str(track)
        )
        if status == 0:
            tracks.append(track)
    if not tracks:
        raise DownloadError("No audio track was found in this media.")
    return tracks


async def download_web(platform, link, folder, cookie_file):
    if platform == "youtube":
        await download_youtube(link, folder)
        return
    cookie_args = []
    if cookie_file:
        # yt-dlp can write back to the cookie jar. Give each request its own copy.
        request_cookies = folder / "cookies.txt"
        shutil.copyfile(cookie_file, request_cookies)
        cookie_args = ["--cookies", str(request_cookies)]
    if platform in {"instagram", "pinterest"} or (
        platform == "tiktok" and "/video/" not in link
    ):
        gallery_link = link
        gallery_options = []
        if platform == "tiktok":
            gallery_options.extend(["-o", "extractor.tiktok.audio=false"])
            if "/story/" in link:
                profile, story_id = link.split("/story/")
                gallery_link = f"{profile}/stories"
                gallery_options.extend(["--filter", f"str(id) == '{story_id}'"])
        await run_extractor("gallery_dl", [
            "--config-ignore", "--destination", str(folder),
            "--filesize-max", str(MAX_BYTES),
            "--range", f"1-{MAX_FILES}", *gallery_options, *cookie_args, "--", gallery_link,
        ])
    if not media_files(folder) and (
        platform != "tiktok" or not any(part in link for part in ("/photo/", "/stories", "/story/"))
    ):
        progressive = "b[ext=mp4][height<=720]/b[ext=mp4]/b"
        video_format = progressive
        if shutil.which("ffmpeg"):
            video_format = (
                f"bv[ext=mp4][vcodec^=avc1][height<=720]+ba[ext=m4a]/{progressive}"
            )
        runtime_args = ["--js-runtimes", "node"] if shutil.which("node") else []
        await run_extractor("yt_dlp", [
            "--ignore-config", "--no-playlist", "--playlist-end", str(MAX_FILES),
            "--no-live-from-start", "--match-filter", "!is_live",
            "--socket-timeout", "15", "--retries", "1", "--fragment-retries", "1",
            "--max-filesize", str(MAX_BYTES), "--windows-filenames",
            "--format", video_format, "--merge-output-format", "mp4",
            "--output", str(folder / "%(playlist_index)s-%(id)s.%(ext)s"),
            *runtime_args, *cookie_args, "--", link,
        ])


def media_files(folder):
    files = (
        path for path in folder.rglob("*")
        if path.is_file() and path.suffix.lower() in PHOTO_EXTENSIONS | VIDEO_EXTENSIONS
    )
    return sorted(files, key=lambda path: [
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in re.split(r"([0-9]+)", str(path.relative_to(folder)))
    ])[:MAX_FILES]


async def download_telegram(client, link, folder):
    from telethon import functions, types

    if client is None:
        raise DownloadError("Telegram story downloads are disabled on this bot.")
    username, _, story_id = urlsplit(link).path.strip("/").split("/")
    if not 0 < int(story_id) <= 2_147_483_647:
        raise DownloadError("That Telegram story link has an invalid ID.")
    # Resolve by username to avoid reusing a stale username from the session cache.
    peer = await client.get_entity(f"@{username}")
    result = await client(functions.stories.GetStoriesByIDRequest(peer, [int(story_id)]))
    story = next((item for item in result.stories if isinstance(item, types.StoryItem)), None)
    if story is None or not story.public or story.noforwards:
        raise DownloadError("That story is unavailable for public download.")
    media = story.media
    if isinstance(media, types.MessageMediaPhoto):
        suffix = ".jpg"
    elif isinstance(media, types.MessageMediaDocument) and isinstance(media.document, types.Document):
        if media.document.size > MAX_BYTES:
            raise DownloadError("That story exceeds Telegram’s 50 MB upload limit.")
        suffix = ".mp4"
    else:
        raise DownloadError("That story has no downloadable photo or video.")
    await client.download_media(media, file=str(Path(folder) / f"story-{story_id}{suffix}"))
