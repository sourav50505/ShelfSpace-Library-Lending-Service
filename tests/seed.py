from models import Book, Copy


def seed_library(book_repo):
    books = [
        ("Python", "Guido Rossum"),
        ("Python Programming", "John Smith"),
        ("Advanced Python", "David Miller"),
        ("Python for Beginners", "Sarah Wilson"),
        ("Learning Python", "Mark Lutz"),
        ("Java Programming", "James Gosling"),
        ("Advanced Java", "Herbert Schildt"),
        ("Java for Beginners", "John Smith"),
        ("Clean Code", "Robert Martin"),
        ("Clean Architecture", "Robert Martin"),
        ("Data Structures", "Narasimha Karumanchi"),
        ("Advanced Data Structures", "Mark Allen"),
        ("Algorithms", "Thomas Cormen"),
        ("Python Algorithms", "Magnus Lie Hetland"),
        ("Database Systems", "Raghu Ramakrishnan"),
        ("Database Management", "Abraham Silberschatz"),
        ("Web Development", "Jon Duckett"),
        ("Flask Web Development", "Miguel Grinberg"),
        ("FastAPI Development", "Sebastian Ramirez"),
        ("Machine Learning", "Andrew Ng")
    ]

    for index, (title, author) in enumerate(books, start=1):
        book = Book(
            title=title,
            author=author,
            isbn=f"ISBN{index:04d}"
        )

        book_repo.add(book)

        copy = Copy(
            copy_id=f"COPY{index:04d}",
            book=book
        )

        book_repo.add_copy(copy)

from models import Book


def seed_library(book_repo):
    sample_books = [
        Book("Clean Code", "Robert C. Martin", "9780132350884"),
        Book("The Pragmatic Programmer", "Andrew Hunt", "9780201616224"),
        Book("Python Crash Course", "Eric Matthes", "9781593279288"),
        Book("Automate the Boring Stuff", "Al Sweigart", "9781593279929"),
        Book("Deep Learning", "Ian Goodfellow", "9780262035613"),
        Book("Introduction to Algorithms", "Thomas H. Cormen", "9780262046305"),
        Book("Design Patterns", "Erich Gamma", "9780201633610"),
        Book("Refactoring", "Martin Fowler", "9780134757599"),
        Book("Effective Java", "Joshua Bloch", "9780134685991"),
        Book("The Art of Computer Programming", "Donald Knuth", "9780201896831"),
        Book("Computer Networks", "Andrew Tanenbaum", "9780132126953"),
        Book("Operating System Concepts", "Abraham Silberschatz", "9781119800361"),
        Book("Database System Concepts", "Abraham Silberschatz", "9780078022159"),
        Book("Artificial Intelligence", "Stuart Russell", "9780134610993"),
        Book("Hands-On Machine Learning", "Aurélien Géron", "9781098125974"),
        Book("Fluent Python", "Luciano Ramalho", "9781492056355"),
        Book("Java: The Complete Reference", "Herbert Schildt", "9781260440232"),
        Book("C++ Primer", "Stanley Lippman", "9780321714114"),
        Book("Learning SQL", "Alan Beaulieu", "9781492057611"),
        Book("The Lean Startup", "Eric Ries", "9780307887894")
    ]

    for book in sample_books:
        try:
            book_repo.add(book)
        except Exception:
            pass
