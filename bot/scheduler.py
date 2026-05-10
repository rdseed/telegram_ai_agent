import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from bot.database import get_pending_reminders, mark_reminder_sent

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()

async def check_reminders(bot):
    try:
        reminders = await get_pending_reminders()
        for rem in reminders:
            try:
                await bot.send_message(rem.user_id, f"🔔 **Напоминание:**\n{rem.message}")
                await mark_reminder_sent(rem.id)
            except Exception as e:
                logger.error(f"Ошибка при отправке напоминания {rem.id}: {e}")
    except Exception as e:
        logger.error(f"Ошибка проверки расписания: {e}")

def start_scheduler(bot):
    scheduler.add_job(check_reminders, 'interval', seconds=15, args=[bot])
    scheduler.start()