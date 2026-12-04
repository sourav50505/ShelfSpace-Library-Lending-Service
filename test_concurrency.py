
from concurrent.futures import ThreadPoolExecutor
import uuid

from fastapi.testclient import TestClient

from main import app, book_cache
from database import SessionLocal
from models import UserDB, BookDB, LoanDB
from auth import hash_password, create_access_token


def test_concurrent_checkout_does_not_overborrow():

    suffix = uuid.uuid4().hex[:12]
    isbn = "979" + suffix

    with TestClient(app) as client:

        db = SessionLocal()

        user = UserDB(
            name="Concurrency Test",
            email=f"concurrency_{suffix}@example.com",
            hashed_password=hash_password("TestPass123!"),
            role="borrower"
        )

        book = BookDB(
            title="Concurrency Test Book",
            author="ShelfSpace Test",
            isbn=isbn,
            total_copies=1
        )

        try:
            db.add_all([user, book])
            db.commit()
            db.refresh(user)
            db.refresh(book)

            user_id = user.id
            book_id = book.id

            token = create_access_token(user_id)

        finally:
            db.close()

        headers = {
            "Authorization": f"Bearer {token}"
        }

        try:
            # Eight simultaneous requests for one available copy.
            with ThreadPoolExecutor(max_workers=8) as executor:
                responses = list(
                    executor.map(
                        lambda _: client.post(
                            "/checkout",
                            json={"isbn": isbn},
                            headers=headers
                        ),
                        range(8)
                    )
                )

            statuses = [response.status_code for response in responses]

            assert statuses.count(201) == 1, statuses
            assert statuses.count(409) == 7, statuses

        finally:
            cleanup = SessionLocal()

            try:
                cleanup.query(LoanDB).filter(
                    LoanDB.book_id == book_id
                ).delete(synchronize_session=False)

                cleanup.query(BookDB).filter(
                    BookDB.id == book_id
                ).delete(synchronize_session=False)

                cleanup.query(UserDB).filter(
                    UserDB.id == user_id
                ).delete(synchronize_session=False)

                cleanup.commit()
                book_cache.clear()

            finally:
                cleanup.close()
