

import os, glob, asyncio, logging, subprocess, tempfile
import imageio_ffmpeg
import speech_recognition as sr
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

logging.basicConfig(level=logging.INFO)
TOKEN = os.environ["BOT_TOKEN"]
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def transcribe(src):
    rec = sr.Recognizer()
    parts = []
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [FFMPEG, "-y", "-i", src, "-ac", "1", "-ar", "16000",
             "-f", "segment", "-segment_time", "50",
             os.path.join(tmp, "p%03d.wav")],
            check=True, capture_output=True)
        for wav in sorted(glob.glob(os.path.join(tmp, "*.wav"))):
            with sr.AudioFile(wav) as f:
                audio = rec.record(f)
            try:
                parts.append(rec.recognize_google(audio, language="ru-RU"))
            except sr.UnknownValueError:
                pass
    return " ".join(parts)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Привет! Пришли голосовое, и я пришлю его текстом.")


async def voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    media = msg.voice or msg.audio or msg.video_note
    wait = await msg.reply_text("Расшифровываю…")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "in.ogg")
            tg_file = await media.get_file()
            await tg_file.download_to_drive(path)
            text = await asyncio.to_thread(transcribe, path)
    except Exception:
        logging.exception("Ошибка расшифровки")
        await wait.edit_text("Не получилось расшифровать, попробуй ещё раз.")
        return
    if not text:
        await wait.edit_text("Не удалось разобрать слова.")
        return
    await wait.delete()
    for i in range(0, len(text), 4000):
        await msg.reply_text(text[i:i + 4000])


app = Application.builder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO | filters.VIDEO_NOTE, voice))
app.run_polling()
