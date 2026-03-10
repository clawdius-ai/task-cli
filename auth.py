"""Simple user authentication for Task CLI."""

import hashlib
import json
import secrets
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Tuple

from sqlalchemy.orm import Session

from models import User
from database import get_session
from config import get_config
from utils import validate_username, validate_password


class AuthError(Exception):
    """Authentication error."""
    pass


def hash_password(password: str, salt: Optional[str] = None) -> Tuple[str, str]:
    """
    Hash a password using SHA-256 with salt.
    
    Args:
        password: Plain text password.
        salt: Optional salt (generated if not provided).
    
    Returns:
        Tuple of (hashed_password, salt).
    """
    if salt is None:
        salt = secrets.token_hex(16)
    
    salted = f"{salt}{password}"
    hashed = hashlib.sha256(salted.encode()).hexdigest()
    return f"{salt}${hashed}", salt


def verify_password(password: str, stored_hash: str) -> bool:
    """
    Verify a password against a stored hash.
    
    Args:
        password: Plain text password to verify.
        stored_hash: Stored hash in format "salt$hash".
    
    Returns:
        True if password matches, False otherwise.
    """
    try:
        salt, _ = stored_hash.split("$")
        new_hash, _ = hash_password(password, salt)
        return secrets.compare_digest(new_hash, stored_hash)
    except (ValueError, AttributeError):
        return False


class AuthManager:
    """Manages user authentication and sessions."""
    
    def __init__(self):
        """Initialize auth manager."""
        self.config = get_config()
        self._current_user: Optional[dict] = None
        self._load_session()
    
    @property
    def auth_file(self) -> Path:
        """Get the auth session file path."""
        return self.config.auth_file
    
    def _load_session(self) -> None:
        """Load existing session from file."""
        if not self.auth_file.exists():
            return
        
        try:
            with open(self.auth_file, "r") as f:
                data = json.load(f)
            
            # Check if session is expired
            expires_at = datetime.fromisoformat(data.get("expires_at", ""))
            if datetime.utcnow() > expires_at:
                self._clear_session()
                return
            
            self._current_user = data
        except (json.JSONDecodeError, ValueError, KeyError):
            self._clear_session()
    
    def _save_session(self, user: User) -> None:
        """
        Save session to file.
        
        Args:
            user: User to save session for.
        """
        expires_at = datetime.utcnow() + timedelta(hours=self.config.session_timeout_hours)
        
        data = {
            "user_id": user.id,
            "username": user.username,
            "expires_at": expires_at.isoformat(),
            "created_at": datetime.utcnow().isoformat(),
        }
        
        with open(self.auth_file, "w") as f:
            json.dump(data, f, indent=2)
        
        self._current_user = data
    
    def _clear_session(self) -> None:
        """Clear the current session."""
        self._current_user = None
        if self.auth_file.exists():
            self.auth_file.unlink()
    
    @property
    def is_logged_in(self) -> bool:
        """Check if a user is currently logged in."""
        return self._current_user is not None
    
    @property
    def current_user_id(self) -> Optional[int]:
        """Get the current user's ID."""
        if self._current_user:
            return self._current_user.get("user_id")
        return None
    
    @property
    def current_username(self) -> Optional[str]:
        """Get the current user's username."""
        if self._current_user:
            return self._current_user.get("username")
        return None
    
    def register(self, username: str, password: str, email: Optional[str] = None) -> User:
        """
        Register a new user.
        
        Args:
            username: Desired username.
            password: Password.
            email: Optional email address.
        
        Returns:
            The created User object.
        
        Raises:
            AuthError: If registration fails.
        """
        # Validate inputs
        valid, msg = validate_username(username)
        if not valid:
            raise AuthError(msg)
        
        valid, msg = validate_password(password)
        if not valid:
            raise AuthError(msg)
        
        with get_session() as session:
            # Check if username exists
            existing = session.query(User).filter(User.username == username).first()
            if existing:
                raise AuthError(f"Username '{username}' is already taken")
            
            # Check if email exists
            if email:
                existing = session.query(User).filter(User.email == email).first()
                if existing:
                    raise AuthError(f"Email '{email}' is already registered")
            
            # Create user
            password_hash, _ = hash_password(password)
            user = User(
                username=username,
                password_hash=password_hash,
                email=email,
            )
            session.add(user)
            session.flush()
            
            # Auto-login after registration
            self._save_session(user)
            
            return user
    
    def login(self, username: str, password: str) -> User:
        """
        Log in a user.
        
        Args:
            username: Username.
            password: Password.
        
        Returns:
            The logged-in User object.
        
        Raises:
            AuthError: If login fails.
        """
        with get_session() as session:
            user = session.query(User).filter(User.username == username).first()
            
            if not user:
                raise AuthError("Invalid username or password")
            
            if not user.is_active:
                raise AuthError("Account is deactivated")
            
            if not verify_password(password, user.password_hash):
                raise AuthError("Invalid username or password")
            
            # Update last login
            user.last_login = datetime.utcnow()
            session.flush()
            
            # Save session
            self._save_session(user)
            
            return user
    
    def logout(self) -> None:
        """Log out the current user."""
        self._clear_session()
    
    def require_auth(self) -> int:
        """
        Require authentication for an operation.
        
        Returns:
            The current user's ID.
        
        Raises:
            AuthError: If not logged in.
        """
        if not self.is_logged_in:
            raise AuthError("Please log in first (use 'task login' or 'task register')")
        return self.current_user_id
    
    def get_current_user(self, session: Session) -> Optional[User]:
        """
        Get the current user object.
        
        Args:
            session: Database session.
        
        Returns:
            User object or None if not logged in.
        """
        if not self.current_user_id:
            return None
        return session.query(User).filter(User.id == self.current_user_id).first()
    
    def change_password(self, old_password: str, new_password: str) -> None:
        """
        Change the current user's password.
        
        Args:
            old_password: Current password.
            new_password: New password.
        
        Raises:
            AuthError: If password change fails.
        """
        user_id = self.require_auth()
        
        valid, msg = validate_password(new_password)
        if not valid:
            raise AuthError(msg)
        
        with get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            
            if not verify_password(old_password, user.password_hash):
                raise AuthError("Current password is incorrect")
            
            user.password_hash, _ = hash_password(new_password)


# Global auth manager instance
_auth_manager: Optional[AuthManager] = None


def get_auth() -> AuthManager:
    """Get or create the global auth manager."""
    global _auth_manager
    if _auth_manager is None:
        _auth_manager = AuthManager()
    return _auth_manager


def reset_auth() -> None:
    """Reset the global auth manager (useful for testing)."""
    global _auth_manager
    _auth_manager = None
