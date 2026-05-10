import asyncio
import datetime
import logging
from tenacity import retry, wait_fixed, stop_after_attempt, retry_if_exception_type
from google.genai import Client, types
from bot.config import settings
from bot.database import add_message, get_history, add_reminder

logger = logging.getLogger(__name__)

genai_client = Client(api_key=settings.gemini_api_key)
async_client = genai_client.aio

@retry(wait=wait_fixed(3), stop=stop_after_attempt(15), retry=retry_if_exception_type(Exception))
async def safe_generate_content(model, contents, config):
    try:
        return await async_client.models.generate_content(
            model=model, contents=contents, config=config
        )
    except Exception as e:
        logger.warning(f"Ошибка Gemini API (возможно лимит), повторяем через 3 сек... {e}")
        raise e

async def upload_file_to_gemini(file_path: str):
    def _upload():
        return genai_client.files.upload(file=file_path)
    return await asyncio.to_thread(_upload)

def set_reminder(user_id: int, message: str, delay_minutes: int) -> str:
    try:
        uid = int(user_id)
        delay = int(delay_minutes)
    except ValueError:
        return "Ошибка типов."
        
    remind_at = datetime.datetime.utcnow() + datetime.timedelta(minutes=delay)
    
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(add_reminder(uid, message, remind_at))
    except RuntimeError:
        asyncio.run(add_reminder(uid, message, remind_at))
        
    return f"Напоминание успешно установлено на {delay} минут(ы) вперед."

async def get_chat_response(user_id: int, text: str, uploaded_file=None) -> str:
    history = await get_history(user_id, limit=30)
    contents =[]
    
    current_role = None
    current_parts =[]
    for msg in history:
        if current_role is None:
            current_role = msg.role
            current_parts.append(types.Part.from_text(text=msg.text))
        elif current_role == msg.role:
            current_parts.append(types.Part.from_text(text="\n" + msg.text))
        else:
            contents.append(types.Content(role=current_role, parts=current_parts))
            current_role = msg.role
            current_parts = [types.Part.from_text(text=msg.text)]
            
    if current_role is not None:
         contents.append(types.Content(role=current_role, parts=current_parts))
         
    parts =[]
    if uploaded_file:
        parts.append(types.Part.from_uri(file_uri=uploaded_file.uri, mime_type=uploaded_file.mime_type))
    if text:
        parts.append(types.Part.from_text(text=text))
        
    if contents and contents[-1].role == "user":
        contents[-1].parts.extend(parts)
    else:
        contents.append(types.Content(role="user", parts=parts))
    
    system_instruction = f"""Ты полезный AI ассистент в Telegram. Твоя модель Gemini 3.1.
У тебя есть доступ к функции `set_reminder` для создания напоминаний пользователю. 
Твоя задача — отвечать на вопросы, анализировать голос/текст/фото, помогать с задачами. Голосовые сообщения передаются тебе как аудиофайлы, просто слушай их и отвечай.
ID текущего пользователя: {user_id}. Строго передавай этот ID при вызове `set_reminder`."""

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        tools=[set_reminder], 
        temperature=0.7,
    )
    
    response = await safe_generate_content(settings.gemini_model, contents, config)
    
    await add_message(user_id, "user", text if text else "[Медиа/Голосовое сообщение]")
    
    final_text = response.text if response.text else "Готово!"
    await add_message(user_id, "model", final_text)
    
    return final_text