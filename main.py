import json
import logging
import math
import os
from collections import OrderedDict
from datetime import datetime, timedelta
from threading import RLock
from time import perf_counter

from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import Base, SessionLocal, engine, get_db
from models import (
    UserDB,
    BookDB,
    LoanDB,
    RegisterRequest,
    LoginRequest,
    BookCreate,
    CheckoutRequest,
)
from auth import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)


# ==================================================
# CONFIGURATION AND STRUCTURED LOGGING
# ==================================================

LOAN_DAYS = int(os.getenv("LOAN_DAYS", "14"))
FINE_PER_DAY = int(os.getenv("FINE_PER_DAY", "10"))

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper())
logger = logging.getLogger("shelfspace")

app = FastAPI(
    title="ShelfSpace Library Management API",
    description=(
        "Library Management with SQLite, JWT Authentication, LRU Cache, "
        "Batch Import and Concurrency Safety"
    ),
    version="4.0.0",
)

bearer = HTTPBearer(auto_error=False)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """Emit one JSON log record per HTTP request."""
    started = perf_counter()
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        logger.info(
            json.dumps(
                {
                    "event": "http_request",
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": status_code,
                    "duration_ms": round((perf_counter() - started) * 1000, 2),
                },
                separators=(",", ":"),
            )
        )


# ==================================================
# LRU CACHE
# ==================================================

class LRUCache:
    def __init__(self, capacity=100):
        if capacity < 1:
            raise ValueError("Capacity must be positive")
        self.capacity = capacity
        self.cache = OrderedDict()
        self.lock = RLock()

    def get(self, key):
        with self.lock:
            if key not in self.cache:
                return None
            self.cache.move_to_end(key)
            return self.cache[key]

    def put(self, key, value):
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
            self.cache[key] = value
            if len(self.cache) > self.capacity:
                self.cache.popitem(last=False)

    def clear(self):
        with self.lock:
            self.cache.clear()

    def invalidate(self, key):
        with self.lock:
            self.cache.pop(key, None)

    def __len__(self):
        with self.lock:
            return len(self.cache)


book_cache = LRUCache(100)
# This lock protects operations within one Python process only.
checkout_lock = RLock()


# ==================================================
# DATABASE INITIALIZATION
# ==================================================

@app.on_event("startup")
def initialize_database():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        admin_email = os.getenv("SHELFSPACE_ADMIN_EMAIL")
        admin_password = os.getenv("SHELFSPACE_ADMIN_PASSWORD")

        if admin_email and admin_password:
            admin = db.query(UserDB).filter(UserDB.email == admin_email).first()
            if not admin:
                db.add(
                    UserDB(
                        name="ShelfSpace Administrator",
                        email=admin_email,
                        hashed_password=hash_password(admin_password),
                        role="admin",
                    )
                )

        if db.query(BookDB).count() == 0:
            db.add_all(
                [
                    BookDB(
                        title="Clean Code",
                        author="Robert C. Martin",
                        isbn="9780132350884",
                        total_copies=3,
                    ),
                    BookDB(
                        title="Python Crash Course",
                        author="Eric Matthes",
                        isbn="9781593279288",
                        total_copies=4,
                    ),
                    BookDB(
                        title="The Pragmatic Programmer",
                        author="Andrew Hunt",
                        isbn="9780201616224",
                        total_copies=2,
                    ),
                ]
            )

        db.commit()
    except Exception:
        db.rollback()
        logger.exception("database_initialization_failed")
        raise
    finally:
        db.close()


# ==================================================
# AUTHENTICATION
# ==================================================

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(401, "Authentication required")

    user_id = decode_access_token(credentials.credentials)
    if not user_id:
        raise HTTPException(401, "Invalid or expired token")

    try:
        user = db.query(UserDB).filter(UserDB.id == int(user_id)).first()
    except (ValueError, TypeError):
        user = None

    if not user:
        raise HTTPException(401, "User not found")
    return user


def require_admin(user: UserDB = Depends(get_current_user)):
    if user.role != "admin":
        raise HTTPException(403, "Administrator access required")
    return user


# ==================================================
# HOME AND HEALTH
# ==================================================

@app.get("/")
def home():
    return {
        "message": "Welcome to ShelfSpace Library API",
        "version": "4.0.0",
        "status": "running",
    }


@app.get("/health", tags=["Operations"])
def health(db: Session = Depends(get_db)):
    """Check database connectivity and report current cache size."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("health_check_database_failed")
        raise HTTPException(
            status_code=503,
            detail={"status": "unhealthy", "database": "disconnected"},
        )

    return {
        "status": "healthy",
        "database": "connected",
        "cache_size": len(book_cache),
    }


# ==================================================
# REGISTER
# ==================================================

@app.post("/auth/register", status_code=201)
def register(request: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(UserDB).filter(UserDB.email == request.email).first()
    if existing:
        raise HTTPException(409, "Email already registered")

    user = UserDB(
        name=request.name,
        email=request.email,
        hashed_password=hash_password(request.password),
        role="borrower",
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email already registered")
    except Exception:
        db.rollback()
        raise

    return {
        "message": "Registration successful",
        "user_id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
    }


# ==================================================
# LOGIN
# ==================================================

@app.post("/auth/login")
def login(request: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(UserDB).filter(UserDB.email == request.email).first()
    if not user or not verify_password(request.password, user.hashed_password):
        raise HTTPException(401, "Incorrect email or password")

    token = create_access_token(user.id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
        },
    }


# ==================================================
# CURRENT USER
# ==================================================

@app.get("/auth/me")
def my_profile(user: UserDB = Depends(get_current_user)):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
    }


# ==================================================
# ADD BOOK
# ==================================================

@app.post("/books", status_code=201)
def add_book(
    request: BookCreate,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    with checkout_lock:
        isbn = request.isbn.strip()
        existing = db.query(BookDB).filter(BookDB.isbn == isbn).first()
        if existing:
            raise HTTPException(409, "ISBN already exists")

        book = BookDB(
            title=request.title,
            author=request.author,
            isbn=isbn,
            total_copies=request.total_copies,
        )

        try:
            db.add(book)
            db.commit()
            db.refresh(book)
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "ISBN already exists")
        except Exception:
            db.rollback()
            raise

        book_cache.clear()

    return {
        "message": "Book added successfully",
        "id": book.id,
        "title": book.title,
        "isbn": book.isbn,
        "total_copies": book.total_copies,
    }


# ==================================================
# WEEK 4: BATCH BOOK IMPORT
# ==================================================

@app.post("/books/import", tags=["Books"])
def import_books(
    books: list[BookCreate],
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    """Bulk-import books; skip duplicates within the batch and database."""
    with checkout_lock:
        seen_isbns = set()
        unique_items = []
        skipped_in_batch = 0

        for item in books:
            isbn = item.isbn.strip()
            if not isbn:
                raise HTTPException(422, "ISBN cannot be empty")

            if isbn in seen_isbns:
                skipped_in_batch += 1
                continue

            seen_isbns.add(isbn)
            unique_items.append((item, isbn))

        # Query existing ISBNs in bounded chunks to stay below SQLite's
        # bind-parameter limit on older SQLite builds.
        existing_isbns = set()
        isbn_list = list(seen_isbns)
        chunk_size = 500

        for offset in range(0, len(isbn_list), chunk_size):
            chunk = isbn_list[offset : offset + chunk_size]
            rows = db.query(BookDB.isbn).filter(BookDB.isbn.in_(chunk)).all()
            existing_isbns.update(row[0] for row in rows)

        new_books = [
            BookDB(
                title=item.title,
                author=item.author,
                isbn=isbn,
                total_copies=item.total_copies,
            )
            for item, isbn in unique_items
            if isbn not in existing_isbns
        ]

        skipped_existing = len(unique_items) - len(new_books)

        try:
            if new_books:
                db.add_all(new_books)
                db.commit()
                book_cache.clear()
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="An ISBN was added concurrently; retry the import",
            )
        except Exception:
            db.rollback()
            raise

    skipped_total = skipped_in_batch + skipped_existing
    return {
        "message": "Bulk import completed",
        "received": len(books),
        "added": len(new_books),
        "skipped_duplicates": skipped_total,
        "skipped_in_batch": skipped_in_batch,
        "skipped_existing": skipped_existing,
    }


# ==================================================
# LIST AND SEARCH BOOKS WITH LRU CACHE
# ==================================================

@app.get("/books")
@app.get("/books/search")
def get_books(
    q: str = "",
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
):
    if skip < 0 or limit < 1 or limit > 100:
        raise HTTPException(400, "Invalid pagination values")

    cache_key = (q.strip().lower(), skip, limit)
    with checkout_lock:
        cached = book_cache.get(cache_key)
        if cached is not None:
            return {**cached, "cache": "HIT"}

        query = db.query(BookDB)
        if q.strip():
            search = f"%{q.strip()}%"
            query = query.filter(
                (BookDB.title.ilike(search))
                | (BookDB.author.ilike(search))
                | (BookDB.isbn.ilike(search))
            )

        total = query.count()
        books_page = query.order_by(BookDB.id).offset(skip).limit(limit).all()
        results = []

        for book in books_page:
            borrowed = db.query(LoanDB).filter(
                LoanDB.book_id == book.id,
                LoanDB.returned.is_(False),
            ).count()
            results.append(
                {
                    "id": book.id,
                    "title": book.title,
                    "author": book.author,
                    "isbn": book.isbn,
                    "total_copies": book.total_copies,
                    "borrowed_copies": borrowed,
                    "available_copies": book.total_copies - borrowed,
                }
            )

        response = {"total": total, "skip": skip, "limit": limit, "books": results}
        book_cache.put(cache_key, response)
        return {**response, "cache": "MISS"}


# ==================================================
# BOOK AVAILABILITY
# ==================================================

@app.get("/books/{book_id}/availability")
def book_availability(book_id: int, db: Session = Depends(get_db)):
    with checkout_lock:
        book = db.query(BookDB).filter(BookDB.id == book_id).first()
        if not book:
            raise HTTPException(404, "Book not found")

        borrowed = db.query(LoanDB).filter(
            LoanDB.book_id == book.id,
            LoanDB.returned.is_(False),
        ).count()

        return {
            "title": book.title,
            "total_copies": book.total_copies,
            "borrowed_copies": borrowed,
            "available_copies": book.total_copies - borrowed,
        }


# ==================================================
# CHECKOUT
# ==================================================

@app.post("/checkout", status_code=201)
def checkout_book(
    request: CheckoutRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    with checkout_lock:
        try:
            book = db.query(BookDB).filter(BookDB.isbn == request.isbn).first()
            if not book:
                raise HTTPException(404, "Book not found")

            borrowed = db.query(LoanDB).filter(
                LoanDB.book_id == book.id,
                LoanDB.returned.is_(False),
            ).count()
            if borrowed >= book.total_copies:
                raise HTTPException(409, "No copies available")

            now = datetime.utcnow()
            loan = LoanDB(
                book_id=book.id,
                user_id=user.id,
                checkout_date=now,
                due_date=now + timedelta(days=LOAN_DAYS),
                returned=False,
            )
            db.add(loan)
            db.commit()
            db.refresh(loan)

            result = {
                "message": "Book checked out successfully",
                "loan_id": loan.id,
                "book": book.title,
                "borrower": user.name,
                "checkout_date": loan.checkout_date.isoformat(),
                "due_date": loan.due_date.isoformat(),
            }
            book_cache.clear()
            return result
        except HTTPException:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise


# ==================================================
# RETURN AND FINE
# ==================================================

@app.post("/return/{loan_id}")
def return_book(
    loan_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    with checkout_lock:
        try:
            loan = db.query(LoanDB).filter(LoanDB.id == loan_id).first()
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

            result = {
                "message": "Book returned successfully",
                "loan_id": loan.id,
                "returned": True,
                "overdue_days": overdue_days,
                "fine_per_day": FINE_PER_DAY,
                "fine_amount": fine,
                "fine_paid": loan.fine_paid,
            }
            book_cache.clear()
            return result
        except HTTPException:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise


# ==================================================
# MY LOANS
# ==================================================

@app.get("/loans/my")
def my_loans(db: Session = Depends(get_db), user: UserDB = Depends(get_current_user)):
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
            "fine_paid": loan.fine_paid,
        }
        for loan in loans
    ]


# ==================================================
# VIEW LOAN
# ==================================================

@app.get("/loans/{loan_id}")
def get_loan(
    loan_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    loan = db.query(LoanDB).filter(LoanDB.id == loan_id).first()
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
        "returned_at": loan.returned_at.isoformat() if loan.returned_at else None,
        "returned": loan.returned,
        "fine_amount": loan.fine_amount,
        "fine_paid": loan.fine_paid,
    }


# ==================================================
# ADMIN: ALL LOANS
# ==================================================

@app.get("/admin/loans")
def all_loans(db: Session = Depends(get_db), admin: UserDB = Depends(require_admin)):
    loans = db.query(LoanDB).order_by(LoanDB.id.desc()).all()
    return [
        {
            "loan_id": loan.id,
            "book": loan.book.title,
            "borrower": loan.user.name,
            "returned": loan.returned,
            "due_date": loan.due_date.isoformat(),
            "fine_amount": loan.fine_amount,
        }
        for loan in loans
    ]


# ==================================================
# ADMIN: PAY FINE
# ==================================================

@app.post("/admin/loans/{loan_id}/pay-fine")
def mark_fine_paid(
    loan_id: int,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    loan = db.query(LoanDB).filter(LoanDB.id == loan_id).first()
    if not loan:
        raise HTTPException(404, "Loan not found")
    if not loan.returned:
        raise HTTPException(400, "Return book before paying fine")
    if loan.fine_paid:
        raise HTTPException(409, "Fine already paid")

    loan.fine_paid = True
    try:
        db.commit()
        db.refresh(loan)
    except Exception:
        db.rollback()
        raise

    return {
        "message": "Fine marked as paid",
        "loan_id": loan.id,
        "fine_amount": loan.fine_amount,
        "fine_paid": True,
    }


# ==================================================
# ADMIN: CACHE STATUS
# ==================================================

@app.get("/admin/cache")
def cache_status(admin: UserDB = Depends(require_admin)):
    return {
        "cache_type": "LRU",
        "capacity": book_cache.capacity,
        "current_size": len(book_cache),
        "status": "active",
    }


# ==================================================
# ADMIN: CLEAR CACHE
# ==================================================

@app.post("/admin/cache/clear")
def clear_cache(admin: UserDB = Depends(require_admin)):
    book_cache.clear()
    return {"message": "Cache cleared successfully", "current_size": len(book_cache)}
