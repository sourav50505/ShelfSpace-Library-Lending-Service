class BookRepository:
    def __init__(self):
        self.books = {}
        self.copies = {}

    def add(self, book):
        self.books[book.isbn] = book

    def get(self, isbn):
        return self.books.get(isbn)

    def list(self):
        return list(self.books.values())

    def add_copy(self, copy):
        self.copies[copy.copy_id] = copy

    def get_copies_by_isbn(self, isbn):
        return [
            copy for copy in self.copies.values()
            if copy.book.isbn == isbn
        ]


class LoanRepository:
    def __init__(self):
        self.loans = {}

    def add(self, loan):
        self.loans[loan.loan_id] = loan

    def get(self, loan_id):
        return self.loans.get(loan_id)

    def list(self):
        return list(self.loans.values())