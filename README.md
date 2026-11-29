# Downjon

Downjon is a Telegram bot that takes one media link per message and sends its photos or videos back to you.

Choose Uzbek, Russian, or English from `/start` or `/language`. Downjon remembers the choice across restarts.

| Platform | Supported links |
| --- | --- |
| Instagram | Posts, carousels, Reels and individual Stories |
| TikTok | Videos, photo slideshows, shared short links and Stories |
| YouTube | Videos and Shorts |
| Pinterest | Photo and video Pins, including `pin.it` links |
| Telegram | Public Stories that allow forwarding, using a link such as `https://t.me/username/s/123` |

Instagram links with a profile prefix, such as `instagram.com/username/p/POST_ID/`, work alongside standard post links. Photo and video carousels are sent as Telegram albums when the file types and sizes allow it.

Users can send publicly accessible Instagram, TikTok, and YouTube links without signing in to the bot or sharing credentials. Downjon tries an anonymous extractor first for standard Instagram posts and Reels. Content that a platform restricts or blocks from the hosting network may still be unavailable.

## Start Downjon on Windows

1. Open [@BotFather](https://t.me/BotFather), send `/newbot` and choose **Downjon** as the display name. Use `downjonrobot` if available so the username matches the welcome message and captions. Keep the token for the next step.
2. With Python 3.11 or newer installed, run these commands in PowerShell from this folder.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   Copy-Item .env.example .env
   notepad .env
   ```

3. Save the bot token as `BOT_TOKEN` in `.env`. Everyone can request public downloads.
4. Run `.\.venv\Scripts\python.exe bot.py` and keep the process running. Open your bot in Telegram, send `/start`, then paste a link.

For YouTube, have [Deno](https://docs.deno.com/runtime/getting_started/installation/) or Node.js 22+ on PATH so yt-dlp can run YouTube’s JavaScript challenges. Install [FFmpeg](https://ffmpeg.org/download.html) on PATH to let yt-dlp merge higher-quality video and audio streams. [yt-dlp setup guide](https://github.com/yt-dlp/yt-dlp#dependencies)

With FFmpeg installed, send `/audio <link>` to extract an MP3 from a supported video.

### YouTube on PythonAnywhere

Run the following from the repository in a Bash console to update the extractor
and check whether YouTube is reachable from the server.

```bash
.venv/bin/python -m pip install --upgrade 'yt-dlp[default]'
command -v deno || node --version
.venv/bin/python -m yt_dlp --js-runtimes node -F 'https://www.youtube.com/watch?v=jNQXAC9IVRw'
```

Use the same JavaScript runtime PATH in the console and Always-on task. If yt-dlp
reports a proxy error or a YouTube or media CDN request is blocked, check the
hosting plan’s outbound access. PythonAnywhere free accounts restrict outbound
connections. [PythonAnywhere proxy documentation](https://help.pythonanywhere.com/pages/403ForbiddenError/)

## Enable Stories

- **Instagram and TikTok** may require a signed-in session. Point `INSTAGRAM_COOKIES` or `TIKTOK_COOKIES` to an exported Netscape-format cookie file for that platform. Only users in `ADMIN_USER_IDS` can use these sessions in private chats. For TikTok's active stories, you can also send `https://www.tiktok.com/@username/stories`. [gallery-dl documentation](https://github.com/mikf/gallery-dl)
- **Telegram** requires a user session for story retrieval. Get an API ID and hash from [my.telegram.org](https://my.telegram.org), add them to `.env` as `TELEGRAM_API_ID` and `TELEGRAM_API_HASH`, and run `.\.venv\Scripts\python.exe login_stories.py` locally. Sign in when prompted, copy the printed `TELEGRAM_SESSION` line into `.env`, and restart Downjon. Keep the session string, bot token and cookie files private. [Telegram story API](https://core.telegram.org/method/stories.getStoriesByID)

Downjon processes up to 20 files per link. The hosted Telegram Bot API allows up to 50 MB per upload. An expired story, a platform sign-in requirement, or a change to a platform’s site can prevent a download. Download media you own or have permission to save. [Telegram Bot API limits](https://core.telegram.org/bots/faq#handling-media)

## Admin broadcasts

1. Set `ADMIN_USER_IDS` in `.env` to the numeric Telegram IDs of your admins, separated by commas, and restart Downjon.
2. In a private chat with Downjon, send `/admkai123`. The command is hidden from the public welcome and help messages.
3. Tap **Stats** to see the number of registered private users and groups. Or choose **Send message** or **Send ad**, then send text, a photo, or a video with an optional caption.
4. Choose **Users**, **Groups**, or **All (users and groups)**, review the recipient count, and tap **Send now**. Downjon reports the delivery totals when the broadcast finishes.

Downjon keeps its recipient list in `downjon.sqlite3`. Users join the list by messaging the bot. Groups join when the bot receives a membership update or a group message. For a group that already had Downjon before this update, send `/start@downjonrobot` in that group so the bot sees it.

### Required channels

In the private admin panel, tap **Required channels → Add channel**. Add Downjon as an admin in each channel first. Send the channel's public `@username` or link, forward one of its posts, or enter its numeric `-100…` ID. For a private channel, give Downjon permission to invite users so it can generate a join link.

Users requesting downloads in private must join every configured channel. The **I joined** button checks their membership and asks them to resend the media link once confirmed. Downjon also rechecks membership on each private download request. Use **Remove** beside a channel to stop requiring it. With an empty list, private downloads are open. Group downloads are separate from this check.

## Downloads in Telegram groups

Any group member can send `/download@downjonrobot <link>` or `/audio@downjonrobot <link>` after the bot is added and allowed to send media. To let members paste plain links, disable Group Privacy in [@BotFather](https://t.me/BotFather) with `/setprivacy`, then remove and re-add the bot to existing groups. [Telegram privacy mode](https://core.telegram.org/bots/features#privacy-mode)

Group downloads use publicly accessible media. Downjon uses configured Instagram and TikTok session cookies only for admins in private chats.
