

from datetime import date, timedelta
from uuid import uuid4

from models import Loan


class NoCopyAvailableError(Exception):
    pass


class LoanNotFoundError(Exception):
    pass


class LoanAlreadyReturnedError(Exception):
    pass


class BookNotFoundError(Exception):
    pass


class LibraryService:

    def __init__(self, book_repository, loan_repository):
        self.book_repository = book_repository
        self.loan_repository = loan_repository

    # SEARCH BOOKS
    def search_books(self, query: str):

        query = query.strip().casefold()

        if not query:
            return []

        books = self.book_repository.list()

        results = []

        for book in books:

            title = book.title.casefold()
            author = book.author.casefold()
            isbn = book.isbn.casefold()

            score = 0

            if title == query:
                score += 10
            elif query in title:
                score += 5

            if query in author:
                score += 3

            if query in isbn:
                score += 2

            if score > 0:
                results.append((book, score))

        results.sort(
            key=lambda item: item[1],
            reverse=True
        )

        return [book for book, score in results[:10]]

    # CHECKOUT BOOK
    def checkout(self, isbn, borrower_name):

        book = self.book_repository.get(isbn)

        if book is None:
            raise BookNotFoundError(
                f"Book with ISBN {isbn} not found."
            )

        copies = self.book_repository.get_copies_by_isbn(isbn)

        available_copy = next(
            (copy for copy in copies if copy.is_available),
            None
        )

        if available_copy is None:
            raise NoCopyAvailableError(
                f"No available copies for ISBN {isbn}."
            )

        available_copy.is_available = False

        loan = Loan(
            loan_id=str(uuid4()),
            copy=available_copy,
            borrower_name=borrower_name,
            due_date=date.today() + timedelta(days=14),
            returned=False
        )

        self.loan_repository.add(loan)

        return loan

    # RETURN BOOK
    def return_copy(self, loan_id):

        loan = self.loan_repository.get(loan_id)

        if loan is None:
            raise LoanNotFoundError(
                f"Loan with ID {loan_id} not found."
            )

        if loan.returned:
            raise LoanAlreadyReturnedError(
                f"Loan {loan_id} has already been returned."
            )

        loan.returned = True
        loan.copy.is_available = True

        return loan
