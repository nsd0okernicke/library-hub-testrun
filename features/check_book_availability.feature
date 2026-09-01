Feature: Check book availability
  As a loan requester (or the loan service), I want to check whether a book
  is currently available by ISBN so that I can make cheap availability
  checks without fetching the book's full metadata.

  Service: Catalog Service.
  The catalog service exposes GET /books/{isbn}/availability.
  A successful check returns status 200 with exactly two fields: isbn and
  available_count — no other book metadata.
  available_count is the book's current available stock count, the same
  value reported by GET /books/{isbn}.
  The isbn in the response is always the normalized 13-digit form without
  hyphens, regardless of the hyphenation used in the path.
  A path value that is not a valid ISBN-13 (wrong length, non-numeric, or
  bad check digit), or a valid ISBN with no matching book, is treated the
  same way: the check returns status 404.
  A book with zero available copies is a successful check with
  available_count 0, not an error.

  Background:
    Given the catalog service is running

  Scenario Outline: An availability check for a known book returns its current available count
    Given a book with isbn <isbn>, title "The Hobbit", author "J.R.R. Tolkien", genre "Fantasy" and stock <stock> exists in the catalog
    When the availability of book <isbn> is checked
    Then the response has status 200
    And the response's isbn is <normalized>
    And the response's available count is <stock>
    And the response contains exactly the fields isbn and available_count

    Examples:
      | isbn              | normalized    | stock |
      | 978-3-16-148410-0 | 9783161484100 | 0     |
      | 978-0-13-468599-1 | 9780134685991 | 3     |
      | 978-3-16-148411-7 | 9783161484117 | 12    |

  Scenario: An availability check with an unhyphenated ISBN returns the same result
    Given a book with isbn "978-0-13-468599-1", title "Sapiens", author "Y. N. Harari", genre "Non-fiction" and stock 4 exists in the catalog
    When the availability of book "9780134685991" is checked
    Then the response has status 200
    And the response's isbn is "9780134685991"
    And the response's available count is 4
    And the response contains exactly the fields isbn and available_count

  Scenario: An availability check for an ISBN with no book in the catalog is rejected with status 404
    When the availability of book "978-3-16-148412-4" is checked
    Then the response has status 404

  Scenario Outline: An availability check with an invalid ISBN is rejected with status 404
    When the availability of book <isbn> is checked
    Then the response has status 404

    Examples:
      | isbn               |
      | 12345              |
      | 978-3-16-148410-1  |
      | 978-3-16-148410    |
