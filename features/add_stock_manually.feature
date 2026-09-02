Feature: Add book stock manually
  As an administrator, I want to add a number of copies to a book's stock
  directly so that I can correct stock drift, register new acquisitions, or
  recover from a missed BookReturned event without creating or returning
  loans.

  Service: Catalog Service.
  The catalog service exposes the operations endpoint
  POST /books/{isbn}/stock with a JSON body carrying a single field count:
  the number of copies to add to the book's stock.
  The stock of the matching book increases by exactly count copies, and the
  updated count is the one reported by GET /books/{isbn} and
  GET /books/{isbn}/availability.
  The isbn in the path is matched against the catalog after normalization:
  a hyphenated and an unhyphenated form of the same 13-digit ISBN refer to
  the same book.
  A path value that is not a valid ISBN-13 (wrong length, non-numeric, or
  bad check digit) is rejected with status 400.
  A valid ISBN-13 that matches no book in the catalog is rejected with
  status 404, and no book is created.
  count must be an integer >= 1: a count of 0, a negative count, or a
  missing count field is rejected with status 400.
  Every rejected request changes no stock.
  A successful request returns status 200 with exactly two fields: isbn
  (the normalized 13-digit form without hyphens) and available_count (the
  book's new stock count).
  The endpoint performs no authentication: it is an internal operations
  surface of the catalog service.

  Background:
    Given the catalog service is running

  Scenario Outline: Adding copies increases the stock of the book
    Given a book with isbn <isbn>, title "Dune", author "Frank Herbert", genre "Science Fiction" and stock <stock> exists in the catalog
    When <count> copies are added to the stock of book <isbn>
    Then the response has status 200
    And the response's isbn is <normalized>
    And the response's available count is <after>
    And the response contains exactly the fields isbn and available_count
    And the available stock of book <isbn> is <after>

    Examples:
      | isbn              | normalized    | stock | count | after |
      | 978-3-16-148410-0 | 9783161484100 | 0     | 1     | 1     |
      | 978-0-13-468599-1 | 9780134685991 | 5     | 2     | 7     |
      | 978-3-16-148411-7 | 9783161484117 | 0     | 10    | 10    |
      | 978-3-16-148412-4 | 9783161484124 | 42    | 3     | 45    |

  Scenario: Adding copies via an unhyphenated ISBN matches a hyphenated catalog entry
    Given a book with isbn "978-3-16-148410-0", title "Dune", author "Frank Herbert", genre "Science Fiction" and stock 2 exists in the catalog
    When 3 copies are added to the stock of book "9783161484100"
    Then the response has status 200
    And the response's isbn is "9783161484100"
    And the response's available count is 5
    And the available stock of book "978-3-16-148410-0" is 5

  Scenario: The added copies are visible through the availability endpoint
    Given a book with isbn "978-3-16-148410-0", title "Dune", author "Frank Herbert", genre "Science Fiction" and stock 1 exists in the catalog
    When 2 copies are added to the stock of book "978-3-16-148410-0"
    And the availability of book "978-3-16-148410-0" is checked
    Then the response has status 200
    And the response's available count is 3

  Scenario: Adding copies to an ISBN with no catalog book is rejected with status 404
    Given a book with isbn "978-3-16-148410-0", title "Dune", author "Frank Herbert", genre "Science Fiction" and stock 3 exists in the catalog
    When 2 copies are added to the stock of book "978-3-16-148412-4"
    Then the response has status 404
    And the catalog contains no book with isbn "978-3-16-148412-4"
    And the available stock of book "978-3-16-148410-0" is 3

  Scenario Outline: Adding a count of <count> copies is rejected with status 400
    Given a book with isbn "978-3-16-148410-0", title "Dune", author "Frank Herbert", genre "Science Fiction" and stock 3 exists in the catalog
    When <count> copies are added to the stock of book "978-3-16-148410-0"
    Then the response has status 400
    And the available stock of book "978-3-16-148410-0" is 3

    Examples:
      | count |
      | 0     |
      | -2    |

  Scenario: Adding copies without a count is rejected with status 400
    Given a book with isbn "978-3-16-148410-0", title "Dune", author "Frank Herbert", genre "Science Fiction" and stock 3 exists in the catalog
    When copies are added to the stock of book "978-3-16-148410-0" without a count
    Then the response has status 400
    And the available stock of book "978-3-16-148410-0" is 3

  Scenario Outline: Adding copies for an invalid isbn is rejected with status 400
    When <count> copies are added to the stock of book <isbn>
    Then the response has status 400

    Examples:
      | count | isbn              |
      | 1     | 12345             |
      | 1     | 978-3-16-148410-1 |
      | 2     | 978-3-16-148410   |
