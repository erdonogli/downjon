import asyncio
import re

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, MessageOriginChannel
from telegram.error import TelegramError

from languages import dialog


ADMIN_STATUSES = {"administrator", "creator"}


def channel_menu(channels):
    rows = [[InlineKeyboardButton("Add channel", callback_data="dj-menu:channel-add")]]
    rows.extend([
        InlineKeyboardButton(f"Remove {title[:48]}", callback_data=f"dj-menu:channel-remove:{chat_id}")
    ] for chat_id, title, _ in channels)
    rows.append([InlineKeyboardButton("Back", callback_data="dj-menu:home")])
    return InlineKeyboardMarkup(rows)


async def add_channel(message, context):
    origin = message.forward_origin
    text = (message.text or "").strip()
    if isinstance(origin, MessageOriginChannel):
        identifier = origin.chat.id
    elif re.fullmatch(r"-100[0-9]{1,16}", text):
        identifier = int(text)
    elif match := re.fullmatch(r"(?:@|https://t\.me/)([a-zA-Z][a-zA-Z0-9_]{0,31})/?", text):
        identifier = f"@{match[1]}"
    else:
        await message.reply_text("Forward a channel post, or send its @username, public link, or numeric -100… ID.")
        return False

    registry = context.bot_data["audience"]
    try:
        chat = await context.bot.get_chat(identifier)
        if chat.type != "channel":
            await message.reply_text("Choose a Telegram channel.")
            return False
        membership = await context.bot.get_chat_member(chat.id, context.bot.id)
        if membership.status not in ADMIN_STATUSES:
            await message.reply_text("Add Downjon as a channel admin, then try again.")
            return False
        existing = next((url for chat_id, _, url in registry.channels() if chat_id == chat.id), None)
        if chat.username:
            url = f"https://t.me/{chat.username}"
        elif existing and existing.startswith("https://t.me/+"):
            url = existing
        else:
            invite = await context.bot.create_chat_invite_link(chat.id, name="Downjon")
            url = invite.invite_link
    except TelegramError:
        await message.reply_text(
            "Couldn’t set up this channel. Check that Downjon is an admin "
            "and can invite users if the channel is private, then try again."
        )
        return False

    registry.save_channel(chat.id, chat.title, url)
    await message.reply_text(
        f"Required channel added: {chat.title}", reply_markup=channel_menu(registry.channels())
    )
    return True


async def missing_channels(update, context):
    channels = context.bot_data["audience"].channels()
    if not channels:
        return []

    async def joined(chat_id):
        member = await context.bot.get_chat_member(chat_id, update.effective_user.id)
        return member.status in ADMIN_STATUSES | {"member"} or (
            member.status == "restricted" and member.is_member
        )

    results = await asyncio.gather(*(joined(chat_id) for chat_id, _, _ in channels), return_exceptions=True)
    if any(isinstance(result, TelegramError) for result in results):
        return None
    for result in results:
        if isinstance(result, BaseException):
            raise result
    return [channel for channel, result in zip(channels, results) if not result]


def join_buttons(channels, copy):
    rows = [[InlineKeyboardButton(title, url=url)] for _, title, url in channels]
    rows.append([InlineKeyboardButton(copy["joined_button"], callback_data="required:check")])
    return InlineKeyboardMarkup(rows)


async def require_membership(update, context, copy):
    if update.effective_chat.type != "private":
        return True
    missing = await missing_channels(update, context)
    if missing == []:
        return True
    if missing is None:
        await update.effective_message.reply_text(
            copy["join_error"], reply_markup=join_buttons([], copy)
        )
    else:
        await update.effective_message.reply_text(copy["join_required"], reply_markup=join_buttons(missing, copy))
    return False


async def confirm_membership(update, context):
    query = update.callback_query
    await query.answer()
    if update.effective_chat.type != "private":
        return
    copy = dialog(update, context)
    missing = await missing_channels(update, context)
    if missing == []:
        await query.edit_message_text(copy["join_success"])
    else:
        await query.message.reply_text(
            copy["join_error"] if missing is None else copy["join_required"],
            reply_markup=join_buttons(missing or [], copy),
        )
