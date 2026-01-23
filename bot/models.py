"""Database models for Money Baldo bot."""

from datetime import datetime
from enum import Enum
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Enum as SQLEnum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class RoleEnum(str, Enum):
    """User roles enumeration."""
    MASTER = "MASTER"
    CLIENT = "CLIENT"


class TransactionTypeEnum(str, Enum):
    """Transaction types enumeration."""
    DEBIT = "DEBIT"      # Spotify charge
    PAYMENT = "PAYMENT"  # User payment


class TransactionStatusEnum(str, Enum):
    """Transaction status enumeration."""
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class User(Base):
    """User model representing a Telegram user."""
    
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True)
    telegram_id = Column(Integer, unique=True, nullable=False, index=True)
    username = Column(String(255), nullable=True)
    role = Column(SQLEnum(RoleEnum), default=RoleEnum.CLIENT, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    transactions = relationship("Transaction", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<User(telegram_id={self.telegram_id}, username={self.username}, role={self.role})>"


class Transaction(Base):
    """Transaction model representing a financial transaction."""

    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    type = Column(SQLEnum(TransactionTypeEnum), nullable=False)
    amount = Column(Float, nullable=False)
    description = Column(String(500), nullable=True)
    image_path = Column(String(500), nullable=True)
    status = Column(SQLEnum(TransactionStatusEnum), default=TransactionStatusEnum.PENDING, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="transactions")

    def __repr__(self):
        return f"<Transaction(user_id={self.user_id}, type={self.type}, amount={self.amount}, status={self.status})>"


class Config(Base):
    """Configuration model for storing app settings."""

    __tablename__ = "config"

    id = Column(Integer, primary_key=True)
    key = Column(String(100), unique=True, nullable=False, index=True)
    value = Column(String(500), nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<Config(key={self.key}, value={self.value})>"
