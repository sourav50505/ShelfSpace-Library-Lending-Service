
import os
import math
from datetime import datetime, timedelta

from fastapi import (
    FastAPI, Depends, HTTPException, status
)
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import Base, engine, get_db, SessionLocal
from db_models import UserDB, BookDB, LoanDB
from schemas import (
    RegisterRequest, LoginRequest,
    BookCreate, CheckoutRequest
)
from security import (
    hash_password, verify_password,
    create_access_token, decode_access_token
)


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="ShelfSpace Library Management API",
    description="Library inventory, borrowing, returns and authentication",
    version="2.0.0"
)

bearer = HTTPBearer(auto_error=False)
FINE_PER_DAY = 5.0
LOAN_DAYS = 14


# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

@app.on_event("startup")
def initialize_database():
    db = SessionLocal()

    try:
        # Create an admin account from environment variables.
        admin_email = os.getenv("SHELFSPACE_ADMIN_EMAIL")
        admin_password = os.getenv("SHELFSPACE_ADMIN_PASSWORD")

        if admin_email and admin_password:
            admin = db.query(UserDB).filter(
                UserDB.email == admin_email
            ).first()

            if not admin:
                admin = UserDB(
                    name="ShelfSpace Administrator",
                    email=admin_email,
                    hashed_password=hash_password(admin_password),
                    role="admin"
                )
                db.add(admin)

        # Add sample books only when the library is empty.
        if db.query(BookDB).count() == 0:
            sample_books = [
                BookDB(
                    title="Clean Code",
                    author="Robert C. Martin",
                    isbn="9780132350884",
                    total_copies=3
                ),
                BookDB(
                    title="Python Crash Course",
                    author="Eric Matthes",
                    isbn="9781593279288",
                    total_copies=4
                ),
                BookDB(
                    title="The Pragmatic Programmer",
                    author="Andrew Hunt",
                    isbn="9780201616224",
                    total_copies=2
                )
            ]

            db.add_all(sample_books)

        db.commit()

    finally:
        db.close()


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db)
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required"
        )

    user_id = decode_access_token(credentials.credentials)

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    try:
        user = db.query(UserDB).filter(
            UserDB.id == int(user_id)
        ).first()
    except ValueError:
        user = None

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    return user


def require_admin(user: UserDB = Depends(get_current_user)):
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Administrator access required"
        )

    return user


# --------------------------------------------------
# HOME
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to ShelfSpace Library API",
        "version": "2.0.0",
        "status": "running"
    }


# --------------------------------------------------
# REGISTER
# --------------------------------------------------

@app.post("/auth/register", status_code=201)
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db)
):
    existing = db.query(UserDB).filter(
        UserDB.email == request.email
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    user = UserDB(
        name=request.name,
        email=request.email,
        hashed_password=hash_password(request.password),
        role="borrower"
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "message": "Registration successful",
        "user_id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role
    }


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

@app.post("/auth/login")
def login(
    request: LoginRequest,
    db: Session = Depends(get_db)
):
    user = db.query(UserDB).filter(
        UserDB.email == request.email
    ).first()

    if not user or not verify_password(
        request.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password"
        )

    token = create_access_token(user.id)

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role
        }
    }


# --------------------------------------------------
# CURRENT USER
# --------------------------------------------------

@app.get("/auth/me")
def my_profile(user: UserDB = Depends(get_current_user)):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role
    }


# --------------------------------------------------
# ADD BOOK (ADMIN ONLY)
# --------------------------------------------------

@app.post("/books", status_code=201)
def add_book(
    request: BookCreate,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin)
):
    existing = db.query(BookDB).filter(
        BookDB.isbn == request.isbn
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="ISBN already exists"
        )

    book = BookDB(
        title=request.title,
        author=request.author,
        isbn=request.isbn,
        total_copies=request.total_copies
    )

    db.add(book)
    db.commit()
    db.refresh(book)

    return {
        "message": "Book added successfully",
        "id": book.id,
        "title": book.title,
        "isbn": book.isbn,
        "total_copies": book.total_copies
    }


# --------------------------------------------------
# LIST BOOKS
# --------------------------------------------------

@app.get("/books")
def get_books(
    q: str = "",
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db)
):
    if skip < 0 or limit < 1 or limit > 100:
        raise HTTPException(400, "Invalid pagination values")

    query = db.query(BookDB)

    if q.strip():
        search = f"%{q.strip()}%"
        query = query.filter(
            (BookDB.title.ilike(search)) |
            (BookDB.author.ilike(search)) |
            (BookDB.isbn.ilike(search))
        )

    total = query.count()
    books = query.order_by(BookDB.id).offset(skip).limit(limit).all()

    results = []

    for book in books:
        borrowed = db.query(LoanDB).filter(
            LoanDB.book_id == book.id,
            LoanDB.returned.is_(False)
        ).count()

        results.append({
            "id": book.id,
            "title": book.title,
            "author": book.author,
            "isbn": book.isbn,
            "total_copies": book.total_copies,
            "borrowed_copies": borrowed,
            "available_copies": book.total_copies - borrowed
        })

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "books": results
    }


# --------------------------------------------------
# BOOK AVAILABILITY
# --------------------------------------------------

@app.get("/books/{book_id}/availability")
def book_availability(
    book_id: int,
    db: Session = Depends(get_db)
):
    book = db.query(BookDB).filter(
        BookDB.id == book_id
    ).first()

    if not book:
        raise HTTPException(404, "Book not found")

    borrowed = db.query(LoanDB).filter(
        LoanDB.book_id == book.id,
        LoanDB.returned.is_(False)
    ).count()

    return {
        "title": book.title,
        "total_copies": book.total_copies,
        "borrowed_copies": borrowed,
        "available_copies": book.total_copies - borrowed
    }


# --------------------------------------------------
# CHECKOUT BOOK
# --------------------------------------------------

@app.post("/checkout", status_code=201)
def checkout_book(
    request: CheckoutRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user)
):
    book = db.query(BookDB).filter(
        BookDB.isbn == request.isbn
    ).first()

    if not book:
        raise HTTPException(404, "Book not found")

    borrowed = db.query(LoanDB).filter(
        LoanDB.book_id == book.id,
        LoanDB.returned.is_(False)
    ).count()

    if borrowed >= book.total_copies:
        raise HTTPException(
            409,
            "No copies available"
        )

    now = datetime.utcnow()

    loan = LoanDB(
        book_id=book.id,
        user_id=user.id,
        checkout_date=now,
        due_date=now + timedelta(days=LOAN_DAYS),
        returned=False
    )

    db.add(loan)
    db.commit()
    db.refresh(loan)

    return {
        "message": "Book checked out successfully",
        "loan_id": loan.id,
        "book": book.title,
        "borrower": user.name,
        "checkout_date": loan.checkout_date.isoformat(),
        "due_date": loan.due_date.isoformat()
    }


# --------------------------------------------------
# RETURN BOOK AND CALCULATE FINE
# --------------------------------------------------

@app.post("/return/{loan_id}")
def return_book(
    loan_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user)
):
    loan = db.query(LoanDB).filter(
        LoanDB.id == loan_id
    ).first()

    if not loan:
        raise HTTPException(404, "Loan not found")

    if user.role != "admin" and loan.user_id != user.id:
        raise HTTPException(403, "Not your loan")

    if loan.returned:
        raise HTTPException(409, "Book already returned")

    now = datetime.utcnow()

    overdue_seconds = (now - loan.due_date).total_seconds()
    overdue_days = max(0, math.ceil(overdue_seconds / 86400))

    fine = overdue_days * FINE_PER_DAY

    loan.returned = True
    loan.returned_at = now
    loan.fine_amount = fine

    db.commit()

    return {
        "message": "Book returned successfully",
        "loan_id": loan.id,
        "returned": True,
        "overdue_days": overdue_days,
        "fine_per_day": FINE_PER_DAY,
        "fine_amount": fine,
        "fine_paid": loan.fine_paid
    }


# --------------------------------------------------
# MY LOANS
# --------------------------------------------------

@app.get("/loans/my")
def my_loans(
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user)
):
    loans = db.query(LoanDB).filter(
        LoanDB.user_id == user.id
    ).order_by(LoanDB.id.desc()).all()

    return [
        {
            "loan_id": loan.id,
            "book": loan.book.title,
            "checkout_date": loan.checkout_date.isoformat(),
            "due_date": loan.due_date.isoformat(),
            "returned": loan.returned,
            "fine_amount": loan.fine_amount,
            "fine_paid": loan.fine_paid
        }
        for loan in loans
    ]


# --------------------------------------------------
# VIEW A LOAN
# --------------------------------------------------

@app.get("/loans/{loan_id}")
def get_loan(
    loan_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user)
):
    loan = db.query(LoanDB).filter(
        LoanDB.id == loan_id
    ).first()

    if not loan:
        raise HTTPException(404, "Loan not found")

    if user.role != "admin" and loan.user_id != user.id:
        raise HTTPException(403, "Not your loan")

    return {
        "loan_id": loan.id,
        "book": loan.book.title,
        "borrower": loan.user.name,
        "checkout_date": loan.checkout_date.isoformat(),
        "due_date": loan.due_date.isoformat(),
        "returned_at": (
            loan.returned_at.isoformat()
            if loan.returned_at else None
        ),
        "returned": loan.returned,
        "fine_amount": loan.fine_amount,
        "fine_paid": loan.fine_paid
    }


# --------------------------------------------------
# ADMIN: VIEW ALL LOANS
# --------------------------------------------------

@app.get("/admin/loans")
def all_loans(
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin)
):
    loans = db.query(LoanDB).order_by(
        LoanDB.id.desc()
    ).all()

    return [
        {
            "loan_id": loan.id,
            "book": loan.book.title,
            "borrower": loan.user.name,
            "returned": loan.returned,
            "due_date": loan.due_date.isoformat(),
            "fine_amount": loan.fine_amount
        }
        for loan in loans
    ]


# --------------------------------------------------
# ADMIN: MARK FINE AS PAID
# --------------------------------------------------

@app.post("/admin/loans/{loan_id}/pay-fine")
def mark_fine_paid(
    loan_id: int,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin)
):
    loan = db.query(LoanDB).filter(
        LoanDB.id == loan_id
    ).first()

    if not loan:
        raise HTTPException(404, "Loan not found")

    if not loan.returned:
        raise HTTPException(
            400,
            "Return the book before settling the fine"
        )

    if loan.fine_paid:
        raise HTTPException(409, "Fine already marked as paid")

    loan.fine_paid = True
    db.commit()

    return {
        "message": "Fine marked as paid",
        "loan_id": loan.id,
        "fine_amount": loan.fine_amount,
        "fine_paid": True
    }
