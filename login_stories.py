import asyncio
import os

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.sessions import StringSession


async def main():
    load_dotenv()
    api_id, api_hash = os.getenv("TELEGRAM_API_ID"), os.getenv("TELEGRAM_API_HASH")
    if not api_id or not api_hash:
        raise SystemExit("Set TELEGRAM_API_ID and TELEGRAM_API_HASH in .env first.")
    client = TelegramClient(StringSession(), int(api_id), api_hash)
    try:
        await client.start()
        print("Copy this line into your local .env and keep it private.")
        print(f"TELEGRAM_SESSION={client.session.save()}")
    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
