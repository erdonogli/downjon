import asyncio
import logging
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from dotenv import load_dotenv
from telegram.error import BadRequest
from telegram.ext import Application, CommandHandler, MessageHandler, filters

from admin import register_admin
from downloads import (
    AUDIO_EXTENSIONS, MAX_BYTES, DownloadError, download_telegram, download_web,
    extract_audio, media_files, parse_link,
)


HELP = (
    "Send Downjon a link to an Instagram post, Reel or Story, a TikTok video, "
    "photo post or Story, a YouTube video or Short, a Pinterest Pin, or a public Telegram Story. "
    "Use /audio followed by a link to get an MP3."
)
HANDLE = "@downjonrobot"
WELCOME = (
    "<b>Hi! This is a bot for downloading videos/photos/audio from popular social networks.</b>\n\n"
    "<b>How to use it:</b>\n"
    "1. Log into one of the social networks.\n"
    "2. Choose an interesting video/photo.\n"
    '3. Click the "Copy link" button.\n'
    "4. Send the link to the bot and get the downloaded file!\n\n"
    "🔗 <b>The bot can download from:</b>\n"
    "• YouTube\n• Instagram\n• TikTok\n• Pinterest\n\n"
    f"<i>{HANDLE}</i>"
)
LINK_PATTERN = re.compile(r"https://[^\s<>]+", re.IGNORECASE)
logger = logging.getLogger(__name__)


async def help_command(update, context):
    await update.effective_message.reply_text(HELP)


async def start_command(update, context):
    await update.effective_message.reply_text(WELCOME, parse_mode="HTML")


async def audio_command(update, context):
    await download_message(update, context, audio=True)


async def send_file(message, path):
    size = path.stat().st_size
    options = {"caption": f"<i>{HANDLE} .</i>", "parse_mode": "HTML", "write_timeout": 120}
    if path.suffix.lower() in {".jpg", ".jpeg", ".png"} and size <= 10_000_000:
        try:
            await message.reply_photo(path, **options)
            return
        except BadRequest:
            pass
    elif path.suffix.lower() == ".mp4":
        try:
            await message.reply_video(path, supports_streaming=True, **options)
            return
        except BadRequest:
            pass
    elif path.suffix.lower() in AUDIO_EXTENSIONS:
        try:
            await message.reply_audio(path, **options)
            return
        except BadRequest:
            pass
    await message.reply_document(path, **options)


async def download_message(update, context, *, audio=False):
    message = update.effective_message
    settings = context.bot_data
    if settings["allowed_users"] and update.effective_user.id not in settings["allowed_users"]:
        await message.reply_text("This Downjon bot is restricted to approved users.")
        return

    links = [match.rstrip(".,!?)];") for match in LINK_PATTERN.findall(message.text)]
    links.extend(
        entity.url for entity in message.entities if entity.type == "text_link" and entity.url
    )
    supported = list(dict.fromkeys(parsed for link in links if (parsed := parse_link(link))))
    if len(supported) != 1:
        await message.reply_text("Send one supported link at a time." if supported else HELP)
        return
    platform, link = supported[0]
    await message.reply_text("Downloading…")
    try:
        with TemporaryDirectory(prefix="downjon-") as directory:
            folder = Path(directory)
            async with asyncio.timeout(180):
                if platform == "telegram":
                    await download_telegram(settings.get("story_client"), link, folder)
                else:
                    await download_web(platform, link, folder, settings["cookies"].get(platform))
                files = media_files(folder)
                if not files:
                    raise DownloadError(
                        "No media could be downloaded. The link may have expired, require sign-in, "
                        "or exceed Telegram’s 50 MB upload limit."
                    )
                if audio:
                    files = await extract_audio(files, folder)
            skipped = 0
            for path in files:
                if 0 < path.stat().st_size <= MAX_BYTES:
                    await send_file(message, path)
                else:
                    skipped += 1
            if skipped:
                await message.reply_text(f"Skipped {skipped} empty or oversized file(s).")
    except DownloadError as error:
        await message.reply_text(str(error))
    except TimeoutError:
        await message.reply_text("The download timed out. Try again in a moment.")
    except Exception as error:
        logger.warning("%s request failed (%s)", platform, type(error).__name__)
        await message.reply_text("Downjon couldn’t finish this request. Try again in a moment.")


def main():
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise SystemExit("Set BOT_TOKEN in .env before starting Downjon.")
    allowed_users = read_user_ids("ALLOWED_USER_IDS")
    admins = read_user_ids("ADMIN_USER_IDS")
    cookies = {
        platform: Path(value).resolve()
        for platform in ("instagram", "tiktok")
        if (value := os.getenv(f"{platform.upper()}_COOKIES"))
    }
    if cookies and not allowed_users:
        raise SystemExit("Set ALLOWED_USER_IDS before configuring platform cookies.")
    if any(not path.is_file() for path in cookies.values()):
        raise SystemExit("Check the cookie file paths in .env.")

    story_credentials = [os.getenv(key) for key in (
        "TELEGRAM_API_ID", "TELEGRAM_API_HASH", "TELEGRAM_SESSION",
    )]
    if any(story_credentials) and not all(story_credentials):
        raise SystemExit("Set all three Telegram story credentials in .env.")

    async def startup(application):
        if all(story_credentials):
            from telethon import TelegramClient
            from telethon.sessions import StringSession

            api_id, api_hash, session = story_credentials
            client = TelegramClient(StringSession(session), int(api_id), api_hash)
            try:
                await client.connect()
                if not await client.is_user_authorized():
                    raise RuntimeError("TELEGRAM_SESSION needs a valid Telegram user login.")
            except BaseException:
                await client.disconnect()
                raise
            application.bot_data["story_client"] = client
        logger.info("Downjon is polling for Telegram messages.")

    async def shutdown(application):
        if client := application.bot_data.get("story_client"):
            await client.disconnect()

    application = (
        Application.builder().token(token).concurrent_updates(3)
        .post_init(startup).post_shutdown(shutdown).build()
    )
    application.bot_data.update(allowed_users=allowed_users, cookies=cookies)
    register_admin(application, admins)
    private = filters.ChatType.PRIVATE
    application.add_handler(CommandHandler("start", start_command, filters=private))
    application.add_handler(CommandHandler("help", help_command, filters=private))
    application.add_handler(CommandHandler("audio", audio_command, filters=private))
    application.add_handler(MessageHandler(private & filters.TEXT & ~filters.COMMAND, download_message))
    application.run_polling(allowed_updates=["message", "my_chat_member", "callback_query"])


def read_user_ids(name):
    try:
        return {int(value) for item in os.getenv(name, "").split(",") if (value := item.strip())}
    except ValueError:
        raise SystemExit(f"{name} must contain comma-separated numeric Telegram user IDs.") from None


if __name__ == "__main__":
    main()
