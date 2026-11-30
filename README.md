# ShelfSpace - Library Lending Service

A Python-based library lending service built using
clean layered architecture and in-memory repositories.

## Features

* Book and copy management
* Checkout available books
* Automatic 14-day due date
* Return borrowed books
* Custom exception handling
* Prevent duplicate returns
* Unit testing using pytest

## Project Structure

* models.py: Domain models
* store.py: In-memory repositories
* library\_service.py: Business logic
* tests/: Unit tests

## Installation

pip install -r requirements.txt

## Run Tests

python -m pytest -v

## Technologies

Python 3, Dataclasses, Pytest, UUID

## Author

Sourav

