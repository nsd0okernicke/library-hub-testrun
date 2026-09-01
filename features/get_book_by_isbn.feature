Feature: Get book by ISBN
  As a librarian, I want to look up a single book by its ISBN so that I can
  see the book's full metadata (isbn, title, author, genre, description) and
  its current available stock count.

  Service: Catalog Service.
  The catalog service exposes GET /books/{isbn}.
  A successful lookup returns status 200 with the book's full metadata and
  the current available stock count.
  The isbn in the response is always the normalized 13-digit form without
  hyphens, regardless of the hyphenation used in the path.
  A path value that is not a valid ISBN-13 (wrong length, non-numeric, or
  bad check digit) is treated the same as an unknown ISBN: the lookup
  returns status 404.

  Background:
    Given the catalog service is running

  Scenario Outline: A book is retrieved by its ISBN with full metadata and current stock
    Given a book with isbn <isbn>, title "The Hobbit", author "J.R.R. Tolkien", genre "Fantasy" and stock <stock> exists in the catalog
    When a book is retrieved by isbn <isbn>
    Then the response has status 200
    And the response contains title "The Hobbit", author "J.R.R. Tolkien" and genre "Fantasy"
    And the response's stock count is <stock>

    Examples:
      | isbn              | stock |
      | 978-3-16-148410-0 | 5     |
      | 978-0-13-468599-1 | 0     |
      | 978-3-16-148411-7 | 12    |

  Scenario: A book is retrieved by its unhyphenated ISBN
    Given a book with isbn "978-3-16-148410-0", title "The Hobbit", author "J.R.R. Tolkien", genre "Fantasy" and stock 3 exists in the catalog
    When a book is retrieved by isbn "9783161484100"
    Then the response has status 200
    And the response's isbn is "9783161484100"
    And the response contains title "The Hobbit", author "J.R.R. Tolkien" and genre "Fantasy"

  Scenario: A book is retrieved by its hyphenated ISBN and the response normalizes the isbn
    Given a book with isbn "978-0-13-468599-1", title "Sapiens", author "Y. N. Harari", genre "Non-fiction" and stock 4 exists in the catalog
    When a book is retrieved by isbn "978-0-13-468599-1"
    Then the response has status 200
    And the response's isbn is "9780134685991"

  Scenario: A book without a description is retrieved with an empty description
    Given a book with isbn "978-3-16-148412-4", title "Emma", author "Jane Austen", genre "Novel" and stock 1 exists in the catalog
    When a book is retrieved by isbn "978-3-16-148412-4"
    Then the response has status 200
    And the response's description is empty

  Scenario: A book with a description is retrieved with its description
    Given a book with isbn "978-3-16-148413-1", title "Dune", author "Frank Herbert", genre "Science Fiction", description "An epic set on the desert planet Arrakis" and stock 7 exists in the catalog
    When a book is retrieved by isbn "978-3-16-148413-1"
    Then the response has status 200
    And the response's description is "An epic set on the desert planet Arrakis"

  Scenario: Retrieving a book that does not exist is rejected with status 404
    When a book is retrieved by isbn "978-0-13-468599-1"
    Then the response has status 404

  Scenario Outline: Retrieving with an invalid isbn is rejected with status 404
    When a book is retrieved by isbn <isbn>
    Then the response has status 404

    Examples:
      | isbn               |
      | 12345              |
      | 978-3-16-148410-1  |
      | 978-3-16-148410    |
