
from models import Book, Copy


def seed_library(book_repo):
    books = [
        Book("Clean Code", "Robert C. Martin", "9780132350884"),
        Book("Python Crash Course", "Eric Matthes", "9781593279288"),
        Book("The Pragmatic Programmer", "Andrew Hunt", "9780201616224"),
    ]

    for book in books:
        book_repo.add(book)

        # Create 3 available copies for each book
        if not book_repo.get_copies_by_isbn(book.isbn):
            for i in range(1, 4):
                copy = Copy(
                    copy_id=f"{book.isbn}-{i}",
                    book=book,
                    is_available=True
                )
                book_repo.add_copy(copy)

    print("Library seeded successfully!")
