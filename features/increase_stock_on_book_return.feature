Feature: Increase stock when a book is returned
  As a librarian, I want the catalog stock to increase automatically when a
  returned book is announced so that availability stays current without
  manual correction.

  Service: Catalog Service.
  The catalog service consumes `BookReturned` events published by the Loan
  Service on the shared message broker. A `BookReturned` event carries the
  ISBN of the returned book and the `loan_id` of the loan that was returned.
  When such an event arrives, the available stock of the matching book
  increases by exactly one copy, and the updated count is the one reported
  by GET /books/{isbn} and GET /books/{isbn}/availability.
  The ISBN in the event is matched against the catalog after normalization:
  a hyphenated and an unhyphenated form of the same 13-digit ISBN refer to
  the same book.
  Each `loan_id` is applied at most once: a second delivery of a
  `BookReturned` event carrying an already-processed `loan_id` is ignored
  (no additional increase).
  A `BookReturned` event whose ISBN is not a valid ISBN-13, or whose ISBN
  matches no book in the catalog, is ignored: it is acknowledged without
  error, changes no stock, and does not stop the service from processing
  later events.

  Background:
    Given the catalog service is running

  Scenario Outline: A BookReturned event increases the stock of the returned book by one
    Given a book with isbn <isbn>, title "Dune", author "Frank Herbert", genre "Science Fiction" and stock <stock> exists in the catalog
    When a BookReturned event with isbn <isbn> and loan id <loan_id> is delivered
    Then the available stock of book <isbn> is <after>

    Examples:
      | isbn              | stock | after | loan_id  |
      | 978-3-16-148410-0 | 0     | 1     | loan-r-1 |
      | 978-0-13-468599-1 | 3     | 4     | loan-r-2 |
      | 978-3-16-148411-7 | 9     | 10    | loan-r-3 |

  Scenario: Returns for different loans of the same book increase the stock once each
    Given a book with isbn "978-3-16-148410-0", title "Dune", author "Frank Herbert", genre "Science Fiction" and stock 0 exists in the catalog
    When a BookReturned event with isbn "978-3-16-148410-0" and loan id "loan-r-4" is delivered
    And a BookReturned event with isbn "978-3-16-148410-0" and loan id "loan-r-5" is delivered
    Then the available stock of book "978-3-16-148410-0" is 2

  Scenario: A BookReturned event with an unhyphenated ISBN matches a hyphenated catalog entry
    Given a book with isbn "978-3-16-148410-0", title "Dune", author "Frank Herbert", genre "Science Fiction" and stock 2 exists in the catalog
    When a BookReturned event with isbn "9783161484100" and loan id "loan-r-6" is delivered
    Then the available stock of book "978-3-16-148410-0" is 3

  Scenario: A second delivery of the same loan id does not increase the stock again
    Given a book with isbn "978-3-16-148410-0", title "Dune", author "Frank Herbert", genre "Science Fiction" and stock 1 exists in the catalog
    When a BookReturned event with isbn "978-3-16-148410-0" and loan id "loan-r-7" is delivered
    And the same BookReturned event is delivered again
    Then the available stock of book "978-3-16-148410-0" is 2

  Scenario: A BookReturned event for an ISBN with no catalog book is ignored
    Given a book with isbn "978-3-16-148410-0", title "Dune", author "Frank Herbert", genre "Science Fiction" and stock 4 exists in the catalog
    When a BookReturned event with isbn "978-3-16-148412-4" and loan id "loan-r-8" is delivered
    Then the available stock of book "978-3-16-148410-0" is 4

  Scenario: A BookReturned event with an invalid ISBN is ignored
    Given a book with isbn "978-3-16-148410-0", title "Dune", author "Frank Herbert", genre "Science Fiction" and stock 4 exists in the catalog
    When a BookReturned event with isbn "12345" and loan id "loan-r-9" is delivered
    Then the available stock of book "978-3-16-148410-0" is 4

  Scenario: The service keeps processing events after an ignored one
    Given a book with isbn "978-3-16-148410-0", title "Dune", author "Frank Herbert", genre "Science Fiction" and stock 0 exists in the catalog
    When a BookReturned event with isbn "12345" and loan id "loan-r-10" is delivered
    And a BookReturned event with isbn "978-3-16-148410-0" and loan id "loan-r-11" is delivered
    Then the available stock of book "978-3-16-148410-0" is 1

  Scenario: The increased stock is visible through the availability endpoint
    Given a book with isbn "978-3-16-148410-0", title "Dune", author "Frank Herbert", genre "Science Fiction" and stock 5 exists in the catalog
    When a BookReturned event with isbn "978-3-16-148410-0" and loan id "loan-r-12" is delivered
    And the availability of book "978-3-16-148410-0" is checked
    Then the response has status 200
    And the response's available count is 6
