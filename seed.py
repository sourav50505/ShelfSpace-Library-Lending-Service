from models import Book

def seed_library(book_repo):
    books = [
        Book("Clean Code", "Robert C. Martin", "9780132350884"),
        Book("Python Crash Course", "Eric Matthes", "9781593279288"),
        Book("The Pragmatic Programmer", "Andrew Hunt", "9780201616224"),
    ]

    for book in books:
        book_repo.add(book)
