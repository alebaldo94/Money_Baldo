"""Balance calculation service."""

from datetime import datetime, date
from sqlalchemy.orm import Session
from sqlalchemy import func
from bot.models import User, Transaction, TransactionTypeEnum, TransactionStatusEnum, Config
from bot.config import SPOTIFY_MONTHLY_COST


def get_spotify_cost(session: Session) -> float:
    """Get current Spotify monthly cost from database.

    Args:
        session: Database session

    Returns:
        Spotify monthly cost (from DB or default from config)
    """
    config = session.query(Config).filter(Config.key == "spotify_monthly_cost").first()
    if config:
        try:
            return float(config.value)
        except ValueError:
            pass
    return SPOTIFY_MONTHLY_COST


def set_spotify_cost(session: Session, cost: float) -> Config:
    """Set Spotify monthly cost in database.

    Args:
        session: Database session
        cost: New monthly cost

    Returns:
        Config instance
    """
    config = session.query(Config).filter(Config.key == "spotify_monthly_cost").first()
    if config:
        config.value = str(cost)
    else:
        config = Config(key="spotify_monthly_cost", value=str(cost))
        session.add(config)
    session.commit()
    session.refresh(config)
    return config


def get_billing_day(session: Session) -> int:
    """Get billing day from database.

    Args:
        session: Database session

    Returns:
        Day of month for billing (1-28), default 1
    """
    config = session.query(Config).filter(Config.key == "billing_day").first()
    if config:
        try:
            day = int(config.value)
            if 1 <= day <= 28:
                return day
        except ValueError:
            pass
    return 1


def set_billing_day(session: Session, day: int) -> Config:
    """Set billing day in database.

    Args:
        session: Database session
        day: Day of month (1-28)

    Returns:
        Config instance
    """
    config = session.query(Config).filter(Config.key == "billing_day").first()
    if config:
        config.value = str(day)
    else:
        config = Config(key="billing_day", value=str(day))
        session.add(config)
    session.commit()
    session.refresh(config)
    return config


def get_participants_count() -> int:
    """Get the number of Spotify participants.

    Returns:
        Number of participants (default 6)
    """
    return 6


def get_cost_per_person(session: Session) -> float:
    """Get cost per person (total cost / participants).

    Args:
        session: Database session

    Returns:
        Cost per person
    """
    total_cost = get_spotify_cost(session)
    participants = get_participants_count()
    return round(total_cost / participants, 2)


def get_user_balance(session: Session, user: User) -> dict:
    """Calculate user's balance.
    
    Args:
        session: Database session
        user: User instance
    
    Returns:
        Dictionary with balance information
    """
    # Get all approved and pending transactions
    transactions = session.query(Transaction).filter(
        Transaction.user_id == user.id,
        Transaction.status.in_([TransactionStatusEnum.APPROVED, TransactionStatusEnum.PENDING])
    ).all()
    
    total_debits = 0.0
    total_payments = 0.0
    
    for transaction in transactions:
        if transaction.type == TransactionTypeEnum.DEBIT:
            total_debits += transaction.amount
        elif transaction.type == TransactionTypeEnum.PAYMENT:
            total_payments += transaction.amount
    
    # Calculate balance: negative means user owes money, positive means paid too much
    balance = total_payments - total_debits
    
    return {
        "user_id": user.id,
        "telegram_id": user.telegram_id,
        "username": user.username,
        "total_debits": round(total_debits, 2),
        "total_payments": round(total_payments, 2),
        "balance": round(balance, 2),
        "owes": abs(balance) if balance < 0 else 0,
        "excess_paid": balance if balance > 0 else 0
    }


def get_all_users_balances(session: Session) -> list[dict]:
    """Get balance information for all users.
    
    Args:
        session: Database session
    
    Returns:
        List of balance dictionaries
    """
    users = session.query(User).all()
    return [get_user_balance(session, user) for user in users]


def get_pending_payments(session: Session) -> list[dict]:
    """Get all pending payment transactions.
    
    Args:
        session: Database session
    
    Returns:
        List of pending payment transactions
    """
    transactions = session.query(Transaction).join(User).filter(
        Transaction.type == TransactionTypeEnum.PAYMENT,
        Transaction.status == TransactionStatusEnum.PENDING
    ).order_by(Transaction.created_at.desc()).all()
    
    result = []
    for t in transactions:
        result.append({
            "id": t.id,
            "user_id": t.user_id,
            "username": t.user.username,
            "telegram_id": t.user.telegram_id,
            "amount": t.amount,
            "description": t.description,
            "image_path": t.image_path,
            "created_at": t.created_at
        })
    
    return result


def add_monthly_debit(session: Session, user: User, amount: float | None = None) -> Transaction:
    """Add monthly Spotify debit to user.
    
    Args:
        session: Database session
        user: User instance
        amount: Amount to debit (defaults to SPOTIFY_MONTHLY_COST)
    
    Returns:
        Transaction instance
    """
    if amount is None:
        amount = SPOTIFY_MONTHLY_COST
    
    transaction = Transaction(
        user_id=user.id,
        type=TransactionTypeEnum.DEBIT,
        amount=amount,
        description=f"Spotify monthly cost",
        status=TransactionStatusEnum.APPROVED
    )
    
    session.add(transaction)
    session.commit()
    session.refresh(transaction)
    
    return transaction


def add_payment(session: Session, user: User, amount: float, description: str | None = None, image_path: str | None = None) -> Transaction:
    """Add payment transaction for user.
    
    Args:
        session: Database session
        user: User instance
        amount: Payment amount
        description: Payment description (optional)
        image_path: Path to payment proof image (optional)
    
    Returns:
        Transaction instance
    """
    transaction = Transaction(
        user_id=user.id,
        type=TransactionTypeEnum.PAYMENT,
        amount=amount,
        description=description,
        image_path=image_path,
        status=TransactionStatusEnum.PENDING
    )
    
    session.add(transaction)
    session.commit()
    session.refresh(transaction)
    
    return transaction


def approve_transaction(session: Session, transaction_id: int) -> Transaction | None:
    """Approve a pending transaction.
    
    Args:
        session: Database session
        transaction_id: Transaction ID
    
    Returns:
        Approved transaction or None if not found
    """
    transaction = session.query(Transaction).filter(Transaction.id == transaction_id).first()
    
    if transaction and transaction.status == TransactionStatusEnum.PENDING:
        transaction.status = TransactionStatusEnum.APPROVED
        session.commit()
        session.refresh(transaction)
    
    return transaction


def reject_transaction(session: Session, transaction_id: int) -> Transaction | None:
    """Reject a pending transaction.
    
    Args:
        session: Database session
        transaction_id: Transaction ID
    
    Returns:
        Rejected transaction or None if not found
    """
    transaction = session.query(Transaction).filter(Transaction.id == transaction_id).first()
    
    if transaction and transaction.status == TransactionStatusEnum.PENDING:
        transaction.status = TransactionStatusEnum.REJECTED
        session.commit()
        session.refresh(transaction)
    
    return transaction


def get_user_transactions(session: Session, user: User, limit: int = 10) -> list[Transaction]:
    """Get user's recent transactions.
    
    Args:
        session: Database session
        user: User instance
        limit: Maximum number of transactions to return
    
    Returns:
        List of transactions
    """
    return session.query(Transaction).filter(
        Transaction.user_id == user.id
    ).order_by(Transaction.created_at.desc()).limit(limit).all()
