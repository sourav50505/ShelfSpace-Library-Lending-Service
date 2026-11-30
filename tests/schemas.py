pip install sqlalchemy

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class BookCreate(BaseModel):
    title: str
    author: str
    isbn: str
    total_copies: int = Field(default=1, ge=1)


class CheckoutRequest(BaseModel):
    isbn: str


class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
