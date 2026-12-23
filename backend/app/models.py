from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base

# SQLite 要求自增主键为 INTEGER；MySQL 使用 BIGINT。
BigId = BigInteger().with_variant(Integer, "sqlite")
# 思考内容可能超过 TEXT 的 64KB 上限，MySQL 使用 LONGTEXT。
LongText = Text().with_variant(LONGTEXT, "mysql")


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"mysql_engine": "InnoDB"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # MySQL 5.7 + utf8mb4 下 UNIQUE 索引键长上限为 767 字节，191*4=764 刚好满足；
    # DeepSeek API Key 约 35 个字符，191 完全够用。
    api_key: Mapped[str | None] = mapped_column(String(191), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = {"sqlite_autoincrement": True, "mysql_engine": "InnoDB"}

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(
        String(200), nullable=False, default="新对话", server_default="新对话"
    )
    model: Mapped[str] = mapped_column(
        String(50), nullable=False, default="deepseek-flash", server_default="deepseek-flash"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), index=True
    )


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = {"sqlite_autoincrement": True, "mysql_engine": "InnoDB"}

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(LongText, nullable=False, default="")
    reasoning_content: Mapped[str | None] = mapped_column(LongText, nullable=True)
    final_reasoning: Mapped[str | None] = mapped_column(LongText, nullable=True)
    server_tool_calls: Mapped[list | None] = mapped_column(JSON, nullable=True)
    annotations: Mapped[list | None] = mapped_column(JSON, nullable=True)
    model: Mapped[str | None] = mapped_column(String(50), nullable=True)
    thinking_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("0")
    )
    web_search_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("0")
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="done", server_default="done"
    )
    finish_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
