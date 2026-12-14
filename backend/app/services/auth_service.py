from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.note import NoteCategory
from app.models.provider import LLMProviderConfig
from app.models.user import User, UserSettings
from app.repositories.user_repository import UserRepository
from app.schemas.auth import AuthTokenResponse, UserLoginRequest, UserRegisterRequest, UserResponse

STARTER_CATEGORIES = [
    ("General", "#6366f1", "file-text"),
    ("Lecture", "#0ea5e9", "graduation-cap"),
    ("Technical", "#10b981", "cpu"),
    ("Research", "#8b5cf6", "flask-conical"),
    ("Meeting", "#f59e0b", "users"),
    ("Project", "#ec4899", "kanban"),
    ("Study", "#14b8a6", "book-open"),
    ("Personal", "#64748b", "bookmark"),
]


class AuthService:
    """Handles registration, authentication, and initial user workspace seeding."""

    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)
        self.settings = get_settings()

    def register(self, payload: UserRegisterRequest) -> AuthTokenResponse:
        normalized_email = payload.email.lower().strip()
        if self.users.get_by_email(normalized_email):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        user = User(
            email=normalized_email,
            full_name=payload.full_name.strip(),
            password_hash=hash_password(payload.password),
            is_active=True,
            role="user",
        )
        self.users.create(user)

        user_settings = UserSettings(
            user_id=user.id,
            theme="system",
            default_llm_provider=self.settings.DEFAULT_LLM_PROVIDER,
        )
        self.db.add(user_settings)

        # Default LLM provider is Groq with NO preloaded API key.
        default_provider = LLMProviderConfig(
            user_id=user.id,
            provider_name=self.settings.DEFAULT_LLM_PROVIDER,
            selected_model=self.settings.DEFAULT_LLM_MODEL,
            temperature=0.3,
            max_tokens=2048,
            is_default=True,
            is_enabled=True,
            last_test_status="untested",
        )
        self.db.add(default_provider)

        for name, color, icon in STARTER_CATEGORIES:
            self.db.add(
                NoteCategory(user_id=user.id, name=name, color=color, icon=icon)
            )

        self.db.commit()
        user = self.users.get_by_id(user.id)
        token = create_access_token(subject=str(user.id))
        return AuthTokenResponse(
            access_token=token,
            user=UserResponse.model_validate(user),
        )

    def login(self, payload: UserLoginRequest) -> AuthTokenResponse:
        user = self.users.get_by_email(payload.email)
        if not user or not verify_password(payload.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is inactive.",
            )

        token = create_access_token(subject=str(user.id))
        return AuthTokenResponse(
            access_token=token,
            user=UserResponse.model_validate(user),
        )
