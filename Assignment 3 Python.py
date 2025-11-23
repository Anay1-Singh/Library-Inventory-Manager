from __future__ import annotations
import json
import logging
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import List, Optional

# --------- Logging setup ----------
LOG_FORMAT = "%(asctime)s — %(levelname)s — %(message)s"
logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
logger = logging.getLogger("library_inventory")
@dataclass
class Book:
    """Simple Book model."""
    title: str
    author: str
    isbn: str
    status: str = "available"  # 'available' or 'issued'

    def __post_init__(self):
        self.status = (self.status or "available").lower()

    def __str__(self) -> str:
        return f"{self.title} — {self.author} (ISBN: {self.isbn}) [{self.status}]"

    def to_dict(self) -> dict:
        return asdict(self)

    def issue(self) -> bool:
        """Issue the book if available. Return True on success."""
        if self.is_available():
            self.status = "issued"
            return True
        return False

    def return_book(self) -> bool:
        """Return the book if it was issued. Return True on success."""
        if not self.is_available():
            self.status = "available"
            return True
        return False

    def is_available(self) -> bool:
        return self.status == "available"
class LibraryInventory:
    """Manage a collection of Book objects with JSON persistence."""

    def __init__(self, storage_path: str | Path = "books.json"):
        self.storage_path = Path(storage_path)
        # ensure directory exists
        if self.storage_path.parent:
            self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._books: List[Book] = []
        self.load_from_file()

    # --- CRUD & actions ---
    def add_book(self, book: Book) -> bool:
        """Add a book. Returns False if ISBN already exists."""
        if self.search_by_isbn(book.isbn) is not None:
            logger.info("Book with ISBN %s already exists. Skipping.", book.isbn)
            return False
        self._books.append(book)
        self.save_to_file()
        logger.info("Added book: %s", book)
        return True

    def search_by_title(self, title: str) -> List[Book]:
        key = title.strip().lower()
        return [b for b in self._books if key in b.title.lower()]

    def search_by_isbn(self, isbn: str) -> Optional[Book]:
        isbn = isbn.strip()
        for b in self._books:
            if b.isbn == isbn:
                return b
        return None

    def display_all(self) -> List[str]:
        return [str(b) for b in self._books]

    def issue_book(self, isbn: str) -> bool:
        book = self.search_by_isbn(isbn)
        if book is None:
            logger.error("Issue failed — ISBN not found: %s", isbn)
            return False
        if book.issue():
            self.save_to_file()
            logger.info("Issued book ISBN: %s", isbn)
            return True
        logger.info("Issue failed — already issued: %s", isbn)
        return False

    def return_book(self, isbn: str) -> bool:
        book = self.search_by_isbn(isbn)
        if book is None:
            logger.error("Return failed — ISBN not found: %s", isbn)
            return False
        if book.return_book():
            self.save_to_file()
            logger.info("Returned book ISBN: %s", isbn)
            return True
        logger.info("Return failed — book was not issued: %s", isbn)
        return False

    # --- Persistence ---
    def save_to_file(self) -> None:
        """Save the in-memory catalog to JSON. Exceptions are logged."""
        try:
            data = [b.to_dict() for b in self._books]
            with self.storage_path.open("w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
            logger.info("Saved %d books to %s", len(self._books), self.storage_path)
        except Exception as exc:
            logger.exception("Failed to save books to file: %s", exc)

    def load_from_file(self) -> None:
        """Load catalog from JSON file. Handles missing and corrupted files."""
        if not self.storage_path.exists():
            logger.info("Storage file not found (%s). Starting with empty catalog.", self.storage_path)
            self._books = []
            return
        try:
            with self.storage_path.open("r", encoding="utf-8") as fh:
                content = json.load(fh)
            books: List[Book] = []
            for item in content:
                # validate expected keys
                try:
                    book = Book(
                        title=str(item["title"]),
                        author=str(item["author"]),
                        isbn=str(item["isbn"]),
                        status=item.get("status", "available"),
                    )
                    books.append(book)
                except KeyError:
                    logger.error("Skipping malformed entry: %s", item)
            self._books = books
            logger.info("Loaded %d books from %s", len(self._books), self.storage_path)
        except json.JSONDecodeError:
            logger.exception("JSON decode error — storage file appears corrupted.")
            self._backup_corrupt_file()
            self._books = []
        except Exception:
            logger.exception("Unexpected error loading storage. Starting empty.")
            self._books = []

    def _backup_corrupt_file(self) -> None:
        """Attempt to move corrupted file to a backup with .corrupt suffix."""
        try:
            corrupt_path = self.storage_path.with_suffix(self.storage_path.suffix + ".corrupt")
            self.storage_path.replace(corrupt_path)
            logger.info("Moved corrupted storage to %s", corrupt_path)
        except Exception:
            logger.exception("Failed to back up corrupted storage file.")


# --------- CLI ----------
def prompt(text: str) -> str:
    try:
        return input(text).strip()
    except EOFError:
        return ""


def cli_loop(store: LibraryInventory) -> None:
    MENU = """
"""
    while True:
        print(MENU)
        choice = prompt("Enter choice (1-7): ")
        try:
            if choice == "1":
                title = prompt("Title: ")
                author = prompt("Author: ")
                isbn = prompt("ISBN: ")
                if not (title and author and isbn):
                    print("All fields required — book not added.")
                    continue
                ok = store.add_book(Book(title=title, author=author, isbn=isbn))
                print("Book added." if ok else "Book not added (ISBN exists).")

            elif choice == "2":
                isbn = prompt("ISBN to issue: ")
                ok = store.issue_book(isbn)
                print("Book issued." if ok else "Issue failed — check ISBN/availability.")

            elif choice == "3":
                isbn = prompt("ISBN to return: ")
                ok = store.return_book(isbn)
                print("Book returned." if ok else "Return failed — check ISBN/status.")

            elif choice == "4":
                all_books = store.display_all()
                if not all_books:
                    print("No books in catalog.")
                else:
                    for line in all_books:
                        print(line)

            elif choice == "5":
                title = prompt("Title search: ")
                results = store.search_by_title(title)
                if not results:
                    print("No matching books.")
                else:
                    for b in results:
                        print(b)

            elif choice == "6":
                isbn = prompt("ISBN search: ")
                book = store.search_by_isbn(isbn)
                if book:
                    print(book)
                else:
                    print("No book with that ISBN.")

            elif choice == "7":
                print("Goodbye — saving and exiting.")
                break

            else:
                print("Invalid choice. Enter a number from 1 to 7.")
        except KeyboardInterrupt:
            print("\nInterrupted — exiting.")
            break
        except Exception as exc:
            logger.exception("Unexpected error in CLI: %s", exc)
            print("An unexpected error occurred. See logs for details.")


# --------- Entry point ----------
def main():
    # default storage file in the same directory as the script
    default_storage = Path("books.json")
    store = LibraryInventory(storage_path=default_storage)
    cli_loop(store)


if __name__ == "__main__":
    main()
