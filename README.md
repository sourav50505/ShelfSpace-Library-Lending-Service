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

## \## API Documentation – Swagger UI

## 

## ShelfSpace uses FastAPI's automatic OpenAPI documentation.

## 

## \### Local Development

## 

## Start the server:

## 

## ```bash

## python -m uvicorn main:app --reload

## ```

## 

## Open Swagger UI:

## 

## http://127.0.0.1:8000/docs

## 

## \### API Endpoints

## 

## | Method | Endpoint | Description |

## |---|---|---|

## | GET | /books | Get all books |

## | GET | /books/search | Search and rank books |

## | POST | /checkout | Checkout a book |

## | POST | /return/{loan\_id} | Return a book |

## | GET | /loans/{loan\_id} | Get loan details |

## | POST | /auth/register | Register a user |

## | POST | /auth/login | User login |

## | GET | /auth/me | Get authenticated profile |

## 

## \### OpenAPI Schema

## 

## The API schema is available locally at:

## 

## http://127.0.0.1:8000/openapi.json



Sourav

