
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from models import Book
from store import BookRepository, LoanRepository
from library_service import (
    LibraryService,
    NoCopyAvailableError,
    LoanNotFoundError,
    BookNotFoundError
)
from seed import seed_library


# Initialize repositories
book_repo = BookRepository()
loan_repo = LoanRepository()

# Add 20 sample books
seed_library(book_repo)

# Initialize service
library_service = LibraryService(book_repo, loan_repo)

# Create FastAPI application
app = FastAPI(title="ShelfSpace Library API")


# Request model
class CheckoutRequest(BaseModel):
    isbn: str
    borrower_name: str


# POST /checkout
@app.post("/checkout")
def checkout_book(request: CheckoutRequest):
    try:
        loan = library_service.checkout(
            request.isbn,
            request.borrower_name
        )

        return {
            "message": "Book checked out successfully",
            "loan_id": loan.loan_id,
            "book": loan.copy.book.title,
            "borrower": loan.borrower_name,
            "due_date": loan.due_date.isoformat()
        }

    except NoCopyAvailableError as error:
        raise HTTPException(status_code=409, detail=str(error))

    except BookNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))


# POST /return/{loan_id}
@app.post("/return/{loan_id}")
def return_book(loan_id: str):
    try:
        loan = library_service.return_copy(loan_id)

        return {
            "message": "Book returned successfully",
            "loan_id": loan.loan_id,
            "book": loan.copy.book.title,
            "returned": loan.returned
        }

    except LoanNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))

    except Exception as error:
        from library_service import LoanAlreadyReturnedError
        if isinstance(error, LoanAlreadyReturnedError):
            raise HTTPException(status_code=409, detail=str(error))
        raise


# GET /books
@app.get("/books")
def get_books():
    return [
        {
            "title": book.title,
            "author": book.author,
            "isbn": book.isbn
        }
        for book in book_repo.list()
    ]


# GET /loans/{loan_id}
@app.get("/loans/{loan_id}")
def get_loan(loan_id: str):
    loan = loan_repo.get(loan_id)

    if loan is None:
        raise HTTPException(
            status_code=404,
            detail="Loan not found"
        )

    return {
        "loan_id": loan.loan_id,
        "book": loan.copy.book.title,
        "borrower": loan.borrower_name,
        "due_date": loan.due_date.isoformat(),
        "returned": loan.returned
    }


# GET /books/search?q=python
@app.get("/books/search")
def search_books(q: str):
    results = library_service.search_books(q)

    return [
        {
            "title": book.title,
            "author": book.author,
            "isbn": book.isbn
        }
        for book in results
    ]
app = FastAPI(...)
from auth import router as auth_router

app.include_router(auth_router)