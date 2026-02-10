from sqlalchemy import (
    Column, Integer, String, Text, ForeignKey, DateTime,
    Boolean, Enum, JSON, UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from db.database import Base


class RoleEndpoint(Base):
    __tablename__ = "role_endpoints"

    id = Column(Integer, primary_key=True)
    role_id = Column(
        Integer, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False
    )
    endpoint_id = Column(
        Integer, ForeignKey("endpoints.id", ondelete="CASCADE"), nullable=False
    )
    allowed = Column(Boolean, nullable=False, default=False)
    updated_at = Column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint('role_id', 'endpoint_id', name='uq_role_endpoint'),
    )

    role = relationship(
        "Role",
        back_populates="role_endpoints",
        overlaps="roles,endpoints,endpoint"
    )

    endpoint = relationship(
        "Endpoint",
        back_populates="role_endpoints",
        overlaps="roles,endpoints,role"
    )


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True, nullable=False)
    parent_id = Column(
        Integer, ForeignKey("roles.id", ondelete="SET NULL"), nullable=True
    )
    description = Column(Text, nullable=True)

    users = relationship("User", back_populates="role")
    endpoints = relationship(
        "Endpoint",
        secondary="role_endpoints",
        back_populates="roles",
        overlaps="role_endpoints,roles,endpoint"
    )

    role_endpoints = relationship(
        "RoleEndpoint",
        back_populates="role",
        overlaps="endpoints,roles,endpoint"
    )



class User(Base):
    __tablename__ = "user"
    id = Column(Integer, primary_key=True)
    email = Column(String(120), unique=True, nullable=False)
    password = Column(String(128), nullable=True)
    first_name = Column(String(50), nullable=True)
    last_name = Column(String(50), nullable=True)
    middle_name = Column(String(50), nullable=True)
    about = Column(Text, nullable=True)
    phone = Column(String(20), nullable=True)
    location = Column(String(100), nullable=True)
    professional_summary = Column(Text, nullable=True)
    current_role = Column(String(100), nullable=True)
    years_of_experience = Column(Integer, nullable=True)
    skills = Column(JSON, nullable=True)
    career_objectives = Column(Text, nullable=True)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=True)
    role = relationship("Role", back_populates="users")
    balance = relationship("UserBalance", back_populates="user", uselist=False)
    transactions = relationship("Transaction", back_populates="user")
    sessions = relationship("UserSession", back_populates="user")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
    is_active = Column(Boolean, default=True)
    google_id = Column(String(255), nullable=True, unique=True)
    linkedin_id = Column(String(255), nullable=True, unique=True)

    def __repr__(self):
        return f"<User {self.email}>"

    @property
    def google_connected(self) -> bool:
        return bool(self.google_id)

    @property
    def linkedin_connected(self) -> bool:
        return bool(self.linkedin_id)


class UserBalance(Base):
    __tablename__ = "user_balance"
    id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer, ForeignKey("user.id"), nullable=False, unique=True
    )
    tokens = Column(Integer, nullable=False, default=0)
    has_unlimited = Column(Boolean, default=False)
    user = relationship("User", back_populates="balance")


class TransactionType(Enum):
    CREDIT = "credit"
    DEBIT = "debit"


class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("user.id"), nullable=False)
    amount = Column(Integer, nullable=False)
    transaction_type = Column(
        Enum("credit", "debit", name="transaction_type"), nullable=False
    )
    created_at = Column(DateTime, server_default=func.now())
    user = relationship("User", back_populates="transactions")


class Log(Base):
    __tablename__ = "logs"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("user.id"), nullable=True)
    action = Column(String(100), nullable=False)
    amount = Column(Integer, nullable=True)
    source = Column(String(255), nullable=True)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer, ForeignKey("user.id"), nullable=False, index=True
    )
    session_id = Column(String(255), unique=True, nullable=False)
    refresh_token = Column(String(512), nullable=False)
    device_info = Column(String(255), nullable=True)
    last_activity = Column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
    created_at = Column(DateTime, server_default=func.now())
    is_active = Column(Boolean, default=True, nullable=False)

    user = relationship("User", back_populates="sessions")
