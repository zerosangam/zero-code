#!/usr/bin/env python3
"""
STAR-GEN Telegram Bot — World-class Terminal-in-Telegram
=========================================================
Features:
  • Live ANSI output streaming (text HTML + full-color image mode)
  • Progress bar auto-detection (e.g. "3/5 done" → [███░░░░])
  • Arbitrary shell command execution  (/shell <cmd>)
  • Job control: start / status / stop / logs / render / zip
  • Full-color terminal screen rendered as PNG (Pillow)
  • Inline keyboard menu
  • Admin-only access (ADMIN_ID)
  • Auto ZIP delivery on job completion

Environment variables:
  BOT_TOKEN     — Telegram bot token            (required)
  ADMIN_ID      — Telegram numeric user id      (required)
  OUTPUT_MODE   — "text" (default) | "image"    (optional)

Requirements:
  pip install python-telegram-bot[job-queue] Pillow
"""
import os
import re
import io
import html
import time
import shutil
import asyncio
import logging
from enum import Enum
from dataclasses import dataclass, field
from typing import List, Tuple, Dict, Optional

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import (
    ApplicationBuilder, CommandHandler,
    CallbackQueryHandler, ContextTypes,
)
from telegram.constants import ParseMode
from telegram.error import TelegramError

# ── optional Pillow (needed for /render and image mode) ────────────────
try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# ═══════════════════════════════════════════════════════════════════════
#  CONFIG
# ═══════════════════════════════════════════════════════════════════════
BOT_TOKEN   = os.environ["BOT_TOKEN"]
ADMIN_ID    = int(os.environ["ADMIN_ID"])
BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
GEN_SCRIPT  = os.path.join(BASE_DIR, "gen.py")
ZIP_BASE    = os.path.join(BASE_DIR, "STAR-GEN")     # → STAR-GEN.zip

EDIT_THROTTLE = 1.5      # seconds between live message edits
MAX_MSG_CHARS = 3500     # safe under Telegram's 4096
MAX_LOG_LINES = 500      # ring-buffer size for /logs
DEFAULT_LINES_SHOWN = 25

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("star-bot")

# ═══════════════════════════════════════════════════════════════════════
#  ANSI PARSING  →  HTML  /  PNG
# ═══════════════════════════════════════════════════════════════════════
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]")
SGR_RE  = re.compile(r"\x1b\[([0-9;]*)m")
PROG_RE = re.compile(r"(\d+)\s*/\s*(\d+)")

# 16-color VT palette → hex (for image renderer)
PALETTE = {
    30: "#1e1e1e", 31: "#f14c4c", 32: "#23d18b", 33: "#f5f543",
    34: "#3b8eea", 35: "#d670d6", 36: "#29b8db", 37: "#e5e5e5",
    90: "#666666", 91: "#f14c4c", 92: "#23d18b", 93: "#f5f543",
    94: "#3b8eea", 95: "#d670d6", 96: "#29b8db", 97: "#ffffff",
}

def xterm256(idx: int) -> str:
    if idx < 16:
        return PALETTE.get(30 + idx, "#ffffff")
    if idx < 232:
        idx -= 16
        r, g, b = idx // 36, (idx % 36) // 6, idx % 6
        v = [0, 95, 135, 175, 215, 255]
        return f"#{v[r]:02x}{v[g]:02x}{v[b]:02x}"
    g = 8 + (idx - 232) * 10
    return f"#{g:02x}{g:02x}{g:02x}"

def parse_ansi(line: str) -> List[Tuple[str, Dict]]:
    """Return [(text, style_dict), …] for one line."""
    out, style, pos = [], {}, 0
    for m in SGR_RE.finditer(line):
        if m.start() > pos:
            out.append((line[pos:m.start()], dict(style)))
        codes = m.group(1)
        if not codes:
            style = {}
        else:
            parts = [int(x) if x.isdigit() else 0 for x in codes.split(";")]
            i = 0
            while i < len(parts):
                c = parts[i]
                if   c == 0:  style = {}
                elif c == 1:  style["bold"] = True
                elif c == 2:  style["dim"] = True
                elif c == 3:  style["italic"] = True
                elif c == 4:  style["underline"] = True
                elif c == 7:  style["reverse"] = True
                elif c == 22: style.pop("bold", None); style.pop("dim", None)
                elif c == 23: style.pop("italic", None)
                elif c == 24: style.pop("underline", None)
                elif c == 27: style.pop("reverse", None)
                elif 30 <= c <= 37: style["fg"] = PALETTE.get(c)
                elif c == 39: style.pop("fg", None)
                elif 90 <= c <= 97: style["fg"] = PALETTE.get(c)
                elif 40 <= c <= 47: style["bg"] = PALETTE.get(c - 10 + 30)
                elif c == 49: style.pop("bg", None)
                elif c == 38:
                    if i + 2 < len(parts) and parts[i+1] == 5:
                        style["fg"] = xterm256(parts[i+2]); i += 2
                    elif i + 4 < len(parts) and parts[i+1] == 2:
                        style["fg"] = f"#{parts[i+2]:02x}{parts[i+3]:02x}{parts[i+4]:02x}"
                        i += 4
                elif c == 48:
                    if i + 2 < len(parts) and parts[i+1] == 5:
                        style["bg"] = xterm256(parts[i+2]); i += 2
                    elif i + 4 < len(parts) and parts[i+1] == 2:
                        style["bg"] = f"#{parts[i+2]:02x}{parts[i+3]:02x}{parts[i+4]:02x}"
                        i += 4
                i += 1
        pos = m.end()
    if pos < len(line):
        out.append((line[pos:], dict(style)))
    return out or [(line, {})]

def strip_ansi(s: str) -> str:
    return ANSI_RE.sub("", s)

def to_html_line(line: str) -> str:
    """ANSI → Telegram-safe HTML (bold / italic / underline only)."""
    out = []
    for text, st in parse_ansi(line):
        esc = html.escape(text, quote=False)
        if st.get("bold") and st.get("italic"):
            esc = f"<b><i>{esc}</i></b>"
        elif st.get("bold"):
            esc = f"<b>{esc}</b>"
        elif st.get("italic"):
            esc = f"<i>{esc}</i>"
        elif st.get("underline"):
            esc = f"<u>{esc}</u>"
        out.append(esc)
    return "".join(out)

def render_image(lines: List[str], cols: int = 110,
                 font_size: int = 14, bg: str = "#0d1117") -> io.BytesIO:
    """Render ANSI-colored lines to a PNG — the 'same-to-same' color view."""
    if not HAS_PIL:
        raise RuntimeError("Pillow not installed:  pip install Pillow")
    font = None
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        "/System/Library/Fonts/Menlo.ttc",
        "C:\\Windows\\Fonts\\consola.ttf",
    ):
        if os.path.exists(p):
            try:
                font = ImageFont.truetype(p, font_size)
                break
            except Exception:
                pass
    if font is None:
        font = ImageFont.load_default()

    cw  = font.getlength("M")
    lh  = font_size + 3
    max_cols = min(cols, max((len(strip_ansi(l)) for l in lines), default=cols))
    W   = int(cw * max_cols) + 16
    H   = lh * len(lines) + 16
    img = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(img)

    y = 8
    for line in lines:
        x = 8
        for text, st in parse_ansi(line):
            fg  = st.get("fg", "#d4d4d4")
            bgc = st.get("bg")
            if st.get("reverse"):
                fg, bgc = bgc or "#d4d4d4", fg
            if bgc:
                draw.rectangle([x, y, x + cw * len(text), y + lh], fill=bgc)
            if st.get("bold"):
                for dx in (0, 1):
                    draw.text((x + dx, y), text, font=font, fill=fg)
            else:
                draw.text((x, y), text, font=font, fill=fg)
            x += cw * len(text)
        y += lh

    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    buf.seek(0)
    return buf

# ═══════════════════════════════════════════════════════════════════════
#  JOB STATE
# ═══════════════════════════════════════════════════════════════════════
class Status(Enum):
    IDLE    = "⚪ IDLE"
    RUNNING = "🟢 RUNNING"
    DONE    = "✅ DONE"
    FAILED  = "❌ FAILED"
    KILLED  = "🛑 KILLED"

@dataclass
class Job:
    status:     Status = Status.IDLE
    proc:       Optional[asyncio.subprocess.Process] = None
    lines:      List[str] = field(default_factory=list)   # raw, with ANSI
    started:    Optional[float] = None
    ended:      Optional[float] = None
    exit_code:  Optional[int]   = None
    chat_id:    Optional[int]   = None
    message_id: Optional[int]   = None
    title:      str = ""

class Manager:
    def __init__(self):
        self.job  = Job()
        self.mode = os.environ.get("OUTPUT_MODE", "text")

MANAGER = Manager()

# ═══════════════════════════════════════════════════════════════════════
#  HELPERS
# ═══════════════════════════════════════════════════════════════════════
def is_admin(update: Update) -> bool:
    return bool(update.effective_user and update.effective_user.id == ADMIN_ID)

def make_zip() -> str:
    zp = f"{ZIP_BASE}.zip"
    if os.path.exists(zp):
        os.remove(zp)
    if not os.path.isdir(ZIP_BASE):
        raise FileNotFoundError(f"STAR-GEN folder not found: {ZIP_BASE}")
    return shutil.make_archive(ZIP_BASE, "zip",
                               root_dir=BASE_DIR, base_dir="STAR-GEN")

def truncate_line(s: str, n: int = 160) -> str:
    return s if len(s) <= n else s[: n - 3] + "…"

def detect_progress(lines: List[str]) -> Optional[Tuple[int, int]]:
    for l in reversed(lines[-5:]):
        m = PROG_RE.search(strip_ansi(l))
        if m:
            cur, tot = int(m.group(1)), int(m.group(2))
            if 0 < tot and cur <= tot:
                return cur, tot
    return None

def progress_bar(cur: int, tot: int, w: int = 18) -> str:
    filled = int(w * cur / tot)
    return "█" * filled + "░" * (w - filled)

def status_header(job: Job) -> str:
    elapsed = int((job.ended or time.time()) - job.started) if job.started else 0
    line = f"{job.status.value}  ⏱ {elapsed}s  📜 {len(job.lines)} lines"
    prog = detect_progress(job.lines)
    if prog:
        cur, tot = prog
        pct = int(100 * cur / tot)
        line += f"\n<code>{progress_bar(cur, tot)} {pct}% ({cur}/{tot})</code>"
    return line

# ═══════════════════════════════════════════════════════════════════════
#  JOB EXECUTION
# ═══════════════════════════════════════════════════════════════════════
async def push_view(bot, job: Job, final: bool = False) -> None:
    """Edit the job's message with current terminal output."""
    if not (job.chat_id and job.message_id):
        return

    # In image mode, render only at the very end
    if final and MANAGER.mode == "image" and HAS_PIL and job.lines:
        try:
            png = render_image(job.lines[-80:], cols=110)
            await bot.send_photo(
                chat_id=job.chat_id,
                photo=InputFile(png, "final.png"),
                caption=f"🎨 <b>Final terminal state</b>\n{status_header(job)}",
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            log.exception("final image failed")

    # Live text update (always)
    body_lines = job.lines[-DEFAULT_LINES_SHOWN:]
    body = "\n".join(to_html_line(truncate_line(l)) for l in body_lines) \
           or "<i>waiting for output…</i>"
    body = body[-MAX_MSG_CHARS:]

    text = (
        f"<b>{status_header(job)}</b>\n"
        f"<code>{html.escape(job.title)}</code>\n"
        f"<pre>{body}</pre>"
    )
    try:
        await bot.edit_message_text(
            chat_id=job.chat_id,
            message_id=job.message_id,
            text=text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
    except TelegramError as e:
        if "not modified" not in str(e).lower():
            log.debug("edit failed: %s", e)

async def run_generation(app, region: str, prefix: str,
                         count: int, threads: int,
                         chat_id: int, message_id: int) -> None:
    """Spawn gen.py, stream its ANSI output live, then send ZIP."""
    j = MANAGER.job
    if j.status == Status.RUNNING:
        await app.bot.send_message(chat_id, "⚠️ A job is already running. /status")
        return

    stdin_payload = f"1\n{region}\n{prefix}\n{count}\n{threads}\n"
    MANAGER.job = Job(
        status=Status.RUNNING,
        started=time.time(),
        chat_id=chat_id,
        message_id=message_id,
        title=f"STAR-GEN · {region} · {prefix} · n={count} · T={threads}",
    )
    j = MANAGER.job

    try:
        proc = await asyncio.create_subprocess_exec(
            "python3", GEN_SCRIPT,
            cwd=BASE_DIR,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        j.proc = proc
        proc.stdin.write(stdin_payload.encode())
        await proc.stdin.drain()
        proc.stdin.close()

        last_edit = 0.0
        async for raw in proc.stdout:
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if not line:
                continue
            j.lines.append(line)
            if len(j.lines) > MAX_LOG_LINES:
                j.lines = j.lines[-MAX_LOG_LINES:]

            now = time.time()
            if now - last_edit >= EDIT_THROTTLE:
                last_edit = now
                await push_view(app.bot, j)

        rc = await proc.wait()
        j.exit_code = rc
        j.status = Status.DONE if rc == 0 else Status.FAILED

    except Exception as e:
        log.exception("job crashed")
        j.lines.append(f"‼️ EXCEPTION: {e}")
        j.status = Status.FAILED
    finally:
        j.ended = time.time()
        j.proc = None
        await push_view(app.bot, j, final=True)

        # auto-send ZIP
        try:
            zp = make_zip()
            with open(zp, "rb") as f:
                await app.bot.send_document(
                    chat_id=chat_id,
                    document=f,
                    filename="STAR-GEN.zip",
                    caption=f"📦 <b>STAR-GEN.zip</b>\n{status_header(j)}",
                    parse_mode=ParseMode.HTML,
                )
        except Exception as e:
            log.exception("zip send failed")
            await app.bot.send_message(chat_id, f"❌ ZIP failed: {e}")

# ═══════════════════════════════════════════════════════════════════════
#  COMMAND HANDLERS
# ═══════════════════════════════════════════════════════════════════════
HELP_TEXT = (
    "<b>🤖 STAR-GEN Bot — Commands</b>\n\n"
    "<b>/gen</b> <code>REGION PREFIX COUNT THREADS</code>\n"
    "  → start a generation job\n"
    "  e.g. <code>/gen IND ZERO 5 2</code>\n\n"
    "<b>/status</b> — live status + last 25 lines\n"
    "<b>/logs</b> — full log (file if long)\n"
    "<b>/render</b> — PNG of current terminal (full color)\n"
    "<b>/stop</b> — kill the running job\n"
    "<b>/zip</b> — download STAR-GEN.zip now\n"
    "<b>/shell</b> <code>cmd…</code> — run arbitrary shell command\n"
    "<b>/mode</b> <code>text|image</code> — switch output mode\n"
    "<b>/menu</b> — inline keyboard"
)

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🚀 Generate", callback_data="m:gen"),
         InlineKeyboardButton("📊 Status",   callback_data="m:status")],
        [InlineKeyboardButton("🎨 Render",   callback_data="m:render"),
         InlineKeyboardButton("📦 ZIP",      callback_data="m:zip")],
        [InlineKeyboardButton("🖥 Mode",     callback_data="m:mode"),
         InlineKeyboardButton("❓ Help",     callback_data="m:help")],
    ])
    await update.message.reply_text(
        "🎛 <b>STAR-GEN Control Center</b>\n\nPick an action:",
        reply_markup=kb,
        parse_mode=ParseMode.HTML,
    )

async def cmd_gen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    if MANAGER.job.status == Status.RUNNING:
        await update.message.reply_text("⚠️ A job is already running. /status")
        return

    args = context.args
    region  = (args[0] if len(args) > 0 else "IND").upper()
    prefix  = (args[1] if len(args) > 1 else "ZERO").upper()
    try:
        count   = int(args[2]) if len(args) > 2 else 5
        threads = int(args[3]) if len(args) > 3 else 2
    except ValueError:
        await update.message.reply_text("❌ COUNT and THREADS must be integers.")
        return

    msg = await update.message.reply_text(
        f"<pre>🚀 launching…\n  region = {region}\n  prefix = {prefix}\n"
        f"  count  = {count}\n  threads= {threads}</pre>",
        parse_mode=ParseMode.HTML,
    )
    asyncio.create_task(run_generation(
        context.application, region, prefix, count, threads,
        msg.chat_id, msg.message_id,
    ))

async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    j = MANAGER.job
    body = "\n".join(to_html_line(truncate_line(l)) for l in j.lines[-25:]) \
           or "<i>no logs yet</i>"
    await update.message.reply_text(
        f"<b>{status_header(j)}</b>\n<pre>{body[-MAX_MSG_CHARS:]}</pre>",
        parse_mode=ParseMode.HTML,
    )

async def cmd_logs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    j = MANAGER.job
    if not j.lines:
        await update.message.reply_text("No logs yet.")
        return
    txt = "\n".join(strip_ansi(l) for l in j.lines)
    if len(txt) > 3500:
        buf = io.BytesIO(txt.encode("utf-8"))
        await update.message.reply_document(
            InputFile(buf, filename="star-gen.log"),
            caption=f"📄 {len(j.lines)} lines",
        )
    else:
        await update.message.reply_text(
            f"<pre>{html.escape(txt, quote=False)}</pre>",
            parse_mode=ParseMode.HTML,
        )

async def cmd_render(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    if not HAS_PIL:
        await update.message.reply_text("❌ pip install Pillow")
        return
    j = MANAGER.job
    if not j.lines:
        await update.message.reply_text("Nothing to render yet.")
        return
    png = render_image(j.lines[-50:], cols=110)
    await update.message.reply_photo(
        InputFile(png, "term.png"),
        caption=f"🖥 <b>Terminal state</b>\n{status_header(j)}",
        parse_mode=ParseMode.HTML,
    )

async def cmd_stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    j = MANAGER.job
    if j.status != Status.RUNNING or not j.proc:
        await update.message.reply_text("Nothing to stop.")
        return
    try:
        j.proc.terminate()
        try:
            await asyncio.wait_for(j.proc.wait(), timeout=3)
        except asyncio.TimeoutError:
            j.proc.kill()
        j.status = Status.KILLED
        await update.message.reply_text("🛑 Job stopped.")
    except Exception as e:
        await update.message.reply_text(f"❌ {e}")

async def cmd_zip(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    try:
        zp = make_zip()
        with open(zp, "rb") as f:
            await update.message.reply_document(f, filename="STAR-GEN.zip")
    except Exception as e:
        await update.message.reply_text(f"❌ {e}")

async def cmd_mode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    if context.args:
        m = context.args[0].lower()
        if m not in ("text", "image"):
            await update.message.reply_text("Usage: /mode text|image")
            return
        if m == "image" and not HAS_PIL:
            await update.message.reply_text("❌ Pillow missing: pip install Pillow")
            return
        MANAGER.mode = m
    await update.message.reply_text(
        f"🖥 Mode: <b>{MANAGER.mode}</b>",
        parse_mode=ParseMode.HTML,
    )

async def cmd_shell(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    if not context.args:
        await update.message.reply_text("Usage: /shell <command>")
        return
    cmd = " ".join(context.args)
    msg = await update.message.reply_text(
        f"<pre>$ {html.escape(cmd)}</pre>", parse_mode=ParseMode.HTML
    )
    try:
        proc = await asyncio.create_subprocess_shell(
            cmd, cwd=BASE_DIR,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=120)
        text = out.decode("utf-8", "replace").rstrip() or "(no output)"
        await msg.edit_text(
            f"<pre>{html.escape(text[-MAX_MSG_CHARS:], quote=False)}</pre>",
            parse_mode=ParseMode.HTML,
        )
    except asyncio.TimeoutError:
        await msg.edit_text("⏱ Timeout (120s)")
    except Exception as e:
        await msg.edit_text(f"❌ {e}")

async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    await update.message.reply_text(HELP_TEXT, parse_mode=ParseMode.HTML)

async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await cmd_start(update, context)

# ── inline callback ────────────────────────────────────────────────────
async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    j = MANAGER.job

    if data == "m:gen":
        await q.message.reply_text(
            "Usage: <code>/gen IND ZERO 5 2</code>",
            parse_mode=ParseMode.HTML,
        )
    elif data == "m:status":
        body = "\n".join(to_html_line(truncate_line(l))
                         for l in j.lines[-25:]) or "<i>no logs</i>"
        await q.message.reply_text(
            f"<b>{status_header(j)}</b>\n<pre>{body[-MAX_MSG_CHARS:]}</pre>",
            parse_mode=ParseMode.HTML,
        )
    elif data == "m:render":
        if not HAS_PIL:
            await q.message.reply_text("❌ pip install Pillow")
        elif not j.lines:
            await q.message.reply_text("Nothing to render.")
        else:
            png = render_image(j.lines[-50:], cols=110)
            await q.message.reply_photo(
                InputFile(png, "term.png"),
                caption=f"🖥 <b>Terminal</b>\n{status_header(j)}",
                parse_mode=ParseMode.HTML,
            )
    elif data == "m:zip":
        try:
            zp = make_zip()
            with open(zp, "rb") as f:
                await q.message.reply_document(f, filename="STAR-GEN.zip")
        except Exception as e:
            await q.message.reply_text(f"❌ {e}")
    elif data == "m:mode":
        if not HAS_PIL:
            await q.message.reply_text("❌ Pillow missing.")
        else:
            MANAGER.mode = "image" if MANAGER.mode == "text" else "text"
            await q.message.reply_text(
                f"🖥 Mode: <b>{MANAGER.mode}</b>", parse_mode=ParseMode.HTML
            )
    elif data == "m:help":
        await q.message.reply_text(HELP_TEXT, parse_mode=ParseMode.HTML)

# ═══════════════════════════════════════════════════════════════════════
#  ENTRYPOINT
# ═══════════════════════════════════════════════════════════════════════
def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start",  cmd_start))
    app.add_handler(CommandHandler("help",   cmd_help))
    app.add_handler(CommandHandler("menu",   cmd_menu))
    app.add_handler(CommandHandler("gen",    cmd_gen))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("logs",   cmd_logs))
    app.add_handler(CommandHandler("render", cmd_render))
    app.add_handler(CommandHandler("stop",   cmd_stop))
    app.add_handler(CommandHandler("zip",    cmd_zip))
    app.add_handler(CommandHandler("mode",   cmd_mode))
    app.add_handler(CommandHandler("shell",  cmd_shell))
    app.add_handler(CallbackQueryHandler(on_callback))

    log.info("🟢 STAR-GEN bot starting (mode=%s, PIL=%s)",
             MANAGER.mode, HAS_PIL)
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()