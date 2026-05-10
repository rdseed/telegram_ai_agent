import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, delete
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from bot.config import settings

Base = declarative_base()

class UserMessage(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, index=True)
    role = Column(String) 
    text = Column(Text)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

class Reminder(Base):
    __tablename__ = "reminders"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, index=True)
    message = Column(Text)
    remind_at = Column(DateTime)
    is_sent = Column(Boolean, default=False)

engine = create_async_engine(settings.db_url, echo=False)
AsyncSessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

async def add_message(user_id: int, role: str, text: str):
    async with AsyncSessionLocal() as session:
        session.add(UserMessage(user_id=user_id, role=role, text=text))
        await session.commit()

async def get_history(user_id: int, limit: int = 20):
    from sqlalchemy import select
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(UserMessage).where(UserMessage.user_id == user_id).order_by(UserMessage.timestamp.desc()).limit(limit)
        )
        return list(reversed(result.scalars().all()))

async def add_reminder(user_id: int, message: str, remind_at: datetime.datetime):
    async with AsyncSessionLocal() as session:
        session.add(Reminder(user_id=user_id, message=message, remind_at=remind_at))
        await session.commit()

async def get_pending_reminders():
    from sqlalchemy import select
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Reminder).where(Reminder.is_sent == False, Reminder.remind_at <= datetime.datetime.utcnow())
        )
        return result.scalars().all()

async def mark_reminder_sent(rem_id: int):
    async with AsyncSessionLocal() as session:
        rem = await session.get(Reminder, rem_id)
        if rem:
            rem.is_sent = True
            await session.commit()

async def clear_history(user_id: int):
    async with AsyncSessionLocal() as session:
        await session.execute(
            delete(UserMessage).where(UserMessage.user_id == user_id)
        )
        await session.commit()