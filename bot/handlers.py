import os
import tempfile
import mimetypes
from aiogram import Router, F, types
from aiogram.filters import CommandStart, Command
from aiogram.utils.chat_action import ChatActionSender
from aiogram.enums import ParseMode

from bot.gemini import get_chat_response, upload_file_to_gemini
from bot.database import clear_history

router = Router()

SUPPORTED_MIME_PREFIXES = ("image/", "audio/", "video/", "text/")
SUPPORTED_SPECIFIC_MIMES = ("application/pdf", "application/x-javascript", "application/x-python", "application/json")

async def send_long_message(message: types.Message, text: str):
    max_len = 4000 
    parts =[]
    
    while len(text) > 0:
        if len(text) <= max_len:
            parts.append(text)
            break
            
        split_at = text.rfind('\n\n', 0, max_len)
        if split_at == -1:
            split_at = text.rfind('\n', 0, max_len)
        if split_at == -1:
            split_at = max_len 
            
        parts.append(text[:split_at].strip())
        text = text[split_at:].strip()

    for part in parts:
        if not part:
            continue
        try:
            await message.answer(part, parse_mode=ParseMode.MARKDOWN)
        except Exception:
            await message.answer(part)


@router.message(CommandStart())
async def start_cmd(message: types.Message):
    await message.answer(
        "Привет! Я твой продвинутый AI-помощник.\n"
        "Пиши текст, отправляй голосовые, фото, видео или PDF. Проси напомнить о чём-то!\n\n"
        "Доступные команды:\n"
        "/clear - Очистить историю диалога (забыть контекст)."
    )

@router.message(Command("clear"))
async def clear_cmd(message: types.Message):
    await clear_history(message.from_user.id)
    await message.answer("🧹 История диалога и контекст успешно очищены! Мы можем начать новую тему.")

@router.message(F.text & ~F.text.startswith("/"))
async def handle_text(message: types.Message):
    async with ChatActionSender.typing(bot=message.bot, chat_id=message.chat.id):
        response = await get_chat_response(message.from_user.id, text=message.text)
        await send_long_message(message, response)

@router.message(F.voice | F.audio | F.document | F.photo | F.video)
async def handle_media(message: types.Message):
    file_id = None
    mime_type = None
    
    if message.voice:
        file_id = message.voice.file_id
        mime_type = message.voice.mime_type or "audio/ogg"
    elif message.audio:
        file_id = message.audio.file_id
        mime_type = message.audio.mime_type
    elif message.document:
        file_id = message.document.file_id
        mime_type = message.document.mime_type
    elif message.photo:
        file_id = message.photo[-1].file_id
        mime_type = "image/jpeg"
    elif message.video:
        file_id = message.video.file_id
        mime_type = message.video.mime_type
        
    if mime_type:
        is_supported = mime_type.startswith(SUPPORTED_MIME_PREFIXES) or mime_type in SUPPORTED_SPECIFIC_MIMES
        if not is_supported:
            await message.reply("К сожалению, я не могу проанализировать этот тип файла. Поддерживаются картинки, аудио, видео, текст и PDF-документы.")
            return

    async with ChatActionSender.typing(bot=message.bot, chat_id=message.chat.id):
        file_info = await message.bot.get_file(file_id)
        ext = mimetypes.guess_extension(mime_type) if mime_type else ".tmp"
        if not ext and "ogg" in mime_type:
            ext = ".ogg"
            
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as temp_file:
            await message.bot.download_file(file_info.file_path, destination=temp_file.name)
            temp_path = temp_file.name
            
        try:
            uploaded_file = await upload_file_to_gemini(temp_path)
            text = message.caption or "Пожалуйста, проанализируй этот файл."
            response = await get_chat_response(
                user_id=message.from_user.id,
                text=text,
                uploaded_file=uploaded_file
            )
            await send_long_message(message, response)
        except Exception as e:
            await message.answer("Произошла ошибка при обработке медиа.")
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)