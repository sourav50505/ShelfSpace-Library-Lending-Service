total_copies = Column(Integer, default=1, nullable=False)
@property
def available_copies(self):
    return self.total_copies


from sqlalchemy import (
    Column, Integer, String, Boolean,
    DateTime, ForeignKey, Float
)
from sqlalchemy.orm import relationship
from database import Base


class UserDB(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(String, default="borrower", nullable=False)

    loans = relationship("LoanDB", back_populates="user")


class BookDB(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False, index=True)
    author = Column(String, nullable=False)
    isbn = Column(String, unique=True, index=True, nullable=False)
    total_copies = Column(Integer, default=1, nullable=False)

    loans = relationship("LoanDB", back_populates="book")


class LoanDB(Base):
    __tablename__ = "loans"

    id = Column(Integer, primary_key=True, index=True)

    book_id = Column(Integer, ForeignKey("books.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    checkout_date = Column(DateTime, nullable=False)
    due_date = Column(DateTime, nullable=False)
    returned_at = Column(DateTime, nullable=True)

    returned = Column(Boolean, default=False, nullable=False)
    fine_amount = Column(Float, default=0.0, nullable=False)
    fine_paid = Column(Boolean, default=False, nullable=False)

    book = relationship("BookDB", back_populates="loans")
    user = relationship("UserDB", back_populates="loans")
