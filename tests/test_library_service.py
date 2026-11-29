
from datetime import date, timedelta

import pytest

from models import Book, Copy
from store import BookRepository, LoanRepository
from library_service import (
    LibraryService,
    NoCopyAvailableError,
    LoanNotFoundError,
    LoanAlreadyReturnedError
)


@pytest.fixture
def setup_library():
    book_repo = BookRepository()
    loan_repo = LoanRepository()

    book = Book(
        title="Python Programming",
        author="John Smith",
        isbn="9781234567890"
    )

    copy = Copy(
        copy_id="COPY001",
        book=book
    )

    book_repo.add(book)
    book_repo.add_copy(copy)

    service = LibraryService(book_repo, loan_repo)

    return service, copy, loan_repo


def test_successful_checkout(setup_library):
    service, copy, loan_repo = setup_library

    loan = service.checkout("9781234567890", "Sourav")

    assert loan.borrower_name == "Sourav"
    assert loan.returned is False
    assert copy.is_available is False
    assert loan.due_date == date.today() + timedelta(days=14)
    assert loan_repo.get(loan.loan_id) == loan


def test_checkout_no_copies_available(setup_library):
    service, copy, loan_repo = setup_library

    service.checkout("9781234567890", "Sourav")

    with pytest.raises(NoCopyAvailableError):
        service.checkout("9781234567890", "Rahul")


def test_successful_return(setup_library):
    service, copy, loan_repo = setup_library

    loan = service.checkout("9781234567890", "Sourav")

    service.return_copy(loan.loan_id)

    assert loan.returned is True
    assert copy.is_available is True


def test_return_already_returned_loan(setup_library):
    service, copy, loan_repo = setup_library

    loan = service.checkout("9781234567890", "Sourav")

    service.return_copy(loan.loan_id)

    with pytest.raises(LoanAlreadyReturnedError):
        service.return_copy(loan.loan_id)


def test_invalid_loan_id(setup_library):
    service, copy, loan_repo = setup_library

    with pytest.raises(LoanNotFoundError):
        service.return_copy("INVALID-ID")
