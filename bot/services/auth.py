"""Authentication service."""

from sqlalchemy.orm import Session
from bot.models import User, RoleEnum
from bot.config import MASTER_TELEGRAM_ID


def get_or_create_user(session: Session, telegram_id: int, username: str | None = None) -> User:
    """Get or create a user by Telegram ID.
    
    Args:
        session: Database session
        telegram_id: Telegram user ID
        username: Telegram username (optional)
    
    Returns:
        User instance
    """
    user = session.query(User).filter(User.telegram_id == telegram_id).first()
    
    if user:
        # Update username if provided and different
        if username and user.username != username:
            user.username = username
            session.commit()
        return user
    
    # Determine role based on Telegram ID
    role = RoleEnum.MASTER if telegram_id == MASTER_TELEGRAM_ID else RoleEnum.CLIENT
    
    # Create new user
    new_user = User(
        telegram_id=telegram_id,
        username=username,
        role=role
    )
    session.add(new_user)
    session.commit()
    session.refresh(new_user)
    
    return new_user


def is_master(user: User) -> bool:
    """Check if user has MASTER role.
    
    Args:
        user: User instance
    
    Returns:
        True if user is MASTER, False otherwise
    """
    return user.role == RoleEnum.MASTER


def is_client(user: User) -> bool:
    """Check if user has CLIENT role.
    
    Args:
        user: User instance
    
    Returns:
        True if user is CLIENT, False otherwise
    """
    return user.role == RoleEnum.CLIENT


def get_user_by_id(session: Session, user_id: int) -> User | None:
    """Get user by database ID.
    
    Args:
        session: Database session
        user_id: User database ID
    
    Returns:
        User instance or None
    """
    return session.query(User).filter(User.id == user_id).first()


def get_user_by_telegram_id(session: Session, telegram_id: int) -> User | None:
    """Get user by Telegram ID.

    Args:
        session: Database session
        telegram_id: Telegram user ID

    Returns:
        User instance or None
    """
    return session.query(User).filter(User.telegram_id == telegram_id).first()


def get_unassociated_users(session: Session) -> list[User]:
    """Get users with placeholder telegram_id (negative IDs).

    Args:
        session: Database session

    Returns:
        List of users with negative telegram_id
    """
    return session.query(User).filter(User.telegram_id < 0).all()


def associate_user(session: Session, user_id: int, new_telegram_id: int) -> User | None:
    """Associate a user with a new telegram_id.

    Args:
        session: Database session
        user_id: Database user ID
        new_telegram_id: New Telegram ID to associate

    Returns:
        Updated user or None if not found
    """
    user = session.query(User).filter(User.id == user_id).first()
    if user:
        user.telegram_id = new_telegram_id
        session.commit()
        session.refresh(user)
    return user


def is_new_user(session: Session, telegram_id: int) -> bool:
    """Check if a telegram_id is not yet in the database.

    Args:
        session: Database session
        telegram_id: Telegram user ID

    Returns:
        True if user is new, False otherwise
    """
    return session.query(User).filter(User.telegram_id == telegram_id).first() is None
