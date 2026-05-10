import asyncio
import logging
from aiogram import Bot, Dispatcher
from bot.config import settings
from bot.handlers import router
from bot.database import init_db
from bot.scheduler import start_scheduler

logging.basicConfig(level=logging.INFO)

async def main():
    await init_db()
    
    bot = Bot(token=settings.bot_token)
    dp = Dispatcher()
    dp.include_router(router)
    
    start_scheduler(bot)
    
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())