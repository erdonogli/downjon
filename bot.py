import asyncio
import logging
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from dotenv import load_dotenv
from telegram import InputMediaAudio, InputMediaDocument, InputMediaPhoto, InputMediaVideo, ReplyParameters
from telegram.error import BadRequest, TelegramError
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters

from admin import is_admin, register_admin
from channels import confirm_membership, require_membership
from downloads import (
    AUDIO_EXTENSIONS, MAX_BYTES, DownloadError, download_telegram, download_web,
    extract_audio, media_files, parse_link,
)
from languages import LANGUAGE_MENU, PLATFORMS, change_language, dialog, language_command


CAPTION = "<i>@downjonrobot .</i>"
TELEGRAM_PHOTOS = {".jpg", ".jpeg", ".png"}
LINK_PATTERN = re.compile(
    r"https://[^\s<>]+|(?<![\w.@:/-])(?:(?:www\.|m\.)?youtube\.com|youtu\.be)/[^\s<>]+",
    re.IGNORECASE,
)
logger = logging.getLogger(__name__)


async def help_command(update, context):
    await update.effective_message.reply_text(dialog(update, context)["help"], reply_markup=LANGUAGE_MENU)


async def start_command(update, context):
    copy = dialog(update, context)
    if not await require_membership(update, context, copy):
        return
    await update.effective_message.reply_text(
        copy["welcome"] + PLATFORMS, parse_mode="HTML", reply_markup=LANGUAGE_MENU
    )


async def audio_command(update, context):
    await download_message(update, context, audio=True, explicit=True)


async def download_command(update, context):
    await download_message(update, context, explicit=True)


async def send_file(message, path, *, reply_parameters=None):
    size = path.stat().st_size
    options = {
        "caption": CAPTION, "parse_mode": "HTML", "write_timeout": 120,
        "reply_parameters": reply_parameters,
    }
    if path.suffix.lower() in TELEGRAM_PHOTOS and size <= 10_000_000:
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


async def send_files(message, files, *, reply_parameters=None):
    album = []
    album_bytes = 0
    album_kind = None

    async def flush():
        if len(album) > 1:
            items = [
                media_type(path, caption=CAPTION, parse_mode="HTML")
                for path, media_type in album
            ]
            try:
                await message.reply_media_group(
                    items, write_timeout=120, reply_parameters=reply_parameters
                )
                return
            except BadRequest:
                pass
        for path, _ in album:
            await send_file(message, path, reply_parameters=reply_parameters)

    for path in files:
        size = path.stat().st_size
        suffix = path.suffix.lower()
        if suffix in TELEGRAM_PHOTOS and size <= 10_000_000:
            media_type, kind = InputMediaPhoto, "visual"
        elif suffix == ".mp4":
            media_type, kind = InputMediaVideo, "visual"
        elif suffix in AUDIO_EXTENSIONS:
            media_type, kind = InputMediaAudio, "audio"
        else:
            media_type, kind = InputMediaDocument, "document"
        if album and (kind != album_kind or len(album) == 10 or album_bytes + size > MAX_BYTES):
            await flush()
            album.clear()
            album_bytes = 0
        album.append((path, media_type))
        album_bytes += size
        album_kind = kind
    await flush()


async def download_message(update, context, *, audio=False, explicit=False):
    message = update.effective_message
    settings = context.bot_data
    private = update.effective_chat.type == "private"
    if not private and update.effective_user and update.effective_user.is_bot:
        return
    links = [match.rstrip(".,!?)];") for match in LINK_PATTERN.findall(message.text or message.caption or "")]
    links.extend(
        entity.url for entity in (*message.entities, *message.caption_entities)
        if entity.type == "text_link" and entity.url
    )
    supported = list(dict.fromkeys(parsed for link in links if (parsed := parse_link(link))))
    if not supported and not private and not explicit:
        return
    copy = dialog(update, context)
    if len(supported) != 1:
        await message.reply_text(copy["one_link" if supported else "help"])
        return
    if not await require_membership(update, context, copy):
        return
    platform, link = supported[0]
    status_message = await message.reply_text(copy["downloading"])
    reply_parameters = None if private else ReplyParameters(
        message_id=message.message_id, allow_sending_without_reply=True
    )
    try:
        with TemporaryDirectory(prefix="downjon-") as directory:
            folder = Path(directory)
            async with asyncio.timeout(180):
                if platform == "telegram":
                    await download_telegram(settings.get("story_client"), link, folder)
                else:
                    cookies = settings["cookies"].get(platform) if is_admin(update, context) else None
                    await download_web(platform, link, folder, cookies)
                files = media_files(folder)
                if not files:
                    raise DownloadError("no_media")
                if audio:
                    files = await extract_audio(files, folder)
            eligible = [path for path in files if 0 < path.stat().st_size <= MAX_BYTES]
            await send_files(message, eligible, reply_parameters=reply_parameters)
            skipped = len(files) - len(eligible)
            if skipped:
                await message.reply_text(copy["skipped"].format(count=skipped))
    except DownloadError as error:
        await message.reply_text(copy[str(error)])
    except TimeoutError:
        await message.reply_text(copy["timeout"])
    except Exception as error:
        logger.warning("%s request failed (%s)", platform, type(error).__name__)
        await message.reply_text(copy["failed"])
    finally:
        try:
            await status_message.delete()
        except TelegramError as error:
            logger.debug("Couldn’t delete download status (%s)", type(error).__name__)


def main():
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise SystemExit("Set BOT_TOKEN in .env before starting Downjon.")
    admins = read_user_ids("ADMIN_USER_IDS")
    cookies = {
        platform: Path(value).resolve()
        for platform in ("instagram", "tiktok")
        if (value := os.getenv(f"{platform.upper()}_COOKIES"))
    }
    if cookies and not admins:
        raise SystemExit("Set ADMIN_USER_IDS before configuring platform cookies.")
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
    application.bot_data["cookies"] = cookies
    register_admin(application, admins)
    private = filters.ChatType.PRIVATE
    groups = filters.ChatType.GROUPS
    application.add_handler(CommandHandler("start", start_command, filters=private))
    application.add_handler(CommandHandler("help", help_command, filters=private))
    application.add_handler(CommandHandler("language", language_command, filters=private))
    application.add_handler(CallbackQueryHandler(change_language, pattern=r"^lang:(?:uz|ru|en)$"))
    application.add_handler(CallbackQueryHandler(confirm_membership, pattern=r"^required:check$"))
    application.add_handler(CommandHandler("audio", audio_command, filters=private | groups))
    application.add_handler(CommandHandler("download", download_command, filters=private | groups))
    application.add_handler(MessageHandler(
        ((private & filters.TEXT) | (groups & (filters.TEXT | filters.CAPTION))) & ~filters.COMMAND,
        download_message,
    ))
    application.run_polling(allowed_updates=["message", "my_chat_member", "callback_query"])


def read_user_ids(name):
    try:
        return {int(value) for item in os.getenv(name, "").split(",") if (value := item.strip())}
    except ValueError:
        raise SystemExit(f"{name} must contain comma-separated numeric Telegram user IDs.") from None


if __name__ == "__main__":
    main()
