
from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    Float
)

from sqlalchemy.orm import relationship

from pydantic import BaseModel, EmailStr, Field, ConfigDict

from database import Base


# ==========================================
# USER DATABASE MODEL
# ==========================================

class UserDB(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), default="borrower", nullable=False)

    loans = relationship("LoanDB", back_populates="user")


# ==========================================
# BOOK DATABASE MODEL
# ==========================================

class BookDB(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    author = Column(String(150), nullable=False)
    isbn = Column(String(20), unique=True, index=True, nullable=False)
    total_copies = Column(Integer, default=1, nullable=False)

    loans = relationship("LoanDB", back_populates="book")


# ==========================================
# LOAN DATABASE MODEL
# ==========================================

class LoanDB(Base):
    __tablename__ = "loans"

    id = Column(Integer, primary_key=True, index=True)

    book_id = Column(
        Integer,
        ForeignKey("books.id"),
        nullable=False
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False
    )

    checkout_date = Column(DateTime, default=datetime.utcnow)
    due_date = Column(DateTime, nullable=False)

    returned = Column(Boolean, default=False, nullable=False)
    returned_at = Column(DateTime, nullable=True)

    fine_amount = Column(Float, default=0.0, nullable=False)
    fine_paid = Column(Boolean, default=False, nullable=False)

    book = relationship("BookDB", back_populates="loans")
    user = relationship("UserDB", back_populates="loans")


# ==========================================
# PYDANTIC REQUEST MODELS
# ==========================================

class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class BookCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    author: str = Field(min_length=1, max_length=150)
    isbn: str = Field(min_length=10, max_length=20)
    total_copies: int = Field(default=1, ge=1)


class CheckoutRequest(BaseModel):
    isbn: str = Field(min_length=10, max_length=20)
from dataclasses import dataclass
from datetime import date


@dataclass
class Book:
    title: str
    author: str
    isbn: str


@dataclass
class Copy:
    copy_id: str
    book: Book
    is_available: bool = True


@dataclass
class Loan:
    loan_id: str
    copy: Copy
    borrower_name: str
    due_date: date
    returned: bool = False

    from dataclasses import dataclass
from datetime import date


@dataclass
class Book:
    title: str
    author: str
    isbn: str


@dataclass
class Copy:
    copy_id: str
    book: Book
    is_available: bool = True


@dataclass
class Loan:
    loan_id: str
    copy: Copy
    borrower_name: str
    due_date: date
    returned: bool = False