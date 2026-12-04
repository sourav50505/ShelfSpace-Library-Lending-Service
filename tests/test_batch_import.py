import time
import uuid

from fastapi.testclient import TestClient

from auth import create_access_token, hash_password
from database import SessionLocal
from main import app, book_cache
from models import BookDB, UserDB


def test_import_600_books_deduplicates_quickly():
    suffix = uuid.uuid4().hex[:12]
    email = f"week4-admin-{suffix}@example.com"
    base_number = int(uuid.uuid4().hex[:8], 16)
    unique_count = 520
    duplicate_count = 80
    isbns = [f"979{base_number + index:010d}" for index in range(unique_count)]
    payload = [
        {
            "title": f"Week 4 Batch Book {index}",
            "author": "ShelfSpace Test",
            "isbn": isbn,
            "total_copies": 1,
        }
        for index, isbn in enumerate(isbns)
    ]
    payload.extend(payload[:duplicate_count])

    with TestClient(app) as client:
        db = SessionLocal()
        try:
            user = UserDB(
                name="Week 4 Test Admin",
                email=email,
                hashed_password=hash_password("Week4TestPass123!"),
                role="admin",
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            token = create_access_token(user.id)
            user_id = user.id
        finally:
            db.close()

        started = time.perf_counter()
        try:
            response = client.post(
                "/books/import",
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
            )
            elapsed = time.perf_counter() - started

            assert response.status_code == 200, response.text
            result = response.json()
            assert result["received"] == unique_count + duplicate_count
            assert result["added"] == unique_count
            assert result["skipped_duplicates"] == duplicate_count
            assert result["skipped_in_batch"] == duplicate_count
            assert result["skipped_existing"] == 0
            assert elapsed < 5.0, f"Batch import took {elapsed:.2f}s"
        finally:
            cleanup = SessionLocal()
            try:
                cleanup.query(BookDB).filter(BookDB.isbn.in_(isbns)).delete(
                    synchronize_session=False
                )
                cleanup.query(UserDB).filter(UserDB.id == user_id).delete(
                    synchronize_session=False
                )
                cleanup.commit()
                book_cache.clear()
            finally:
                cleanup.close()


def test_health_reports_database_and_cache():
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["database"] == "connected"
    assert isinstance(body["cache_size"], int)
