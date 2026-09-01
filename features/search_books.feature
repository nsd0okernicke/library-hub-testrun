Feature: Search books
  As a librarian, I want to search the catalog by title, author or genre so
  that I can find books that match my query, with the results paginated.

  Service: Catalog Service.
  The catalog service exposes GET /books.
  Optional query filters title, author and genre each use case-insensitive
  substring matching; when several are given, a book must match all of them
  (AND). A filter that is absent (or empty) matches every book on that field.
  Pagination uses page (1-indexed integer, default 1) and page_size
  (integer, default 20, maximum 100).
  The response has status 200 and contains total (the number of matching
  books across all pages), the page and page_size actually used, and the
  list of book entries for that page. Each entry contains the book's full
  metadata (isbn, title, author, genre, description) and its current
  available stock count.
  Entries are ordered by title ascending (case-sensitive, ascending byte
  order); total is independent of pagination.
  A page value <= 0, a page_size <= 0, or a page_size > 100 is rejected
  with status 400. A page beyond the last matching page succeeds with an
  empty result list (total is still the full matching count).

  Background:
    Given the catalog service is running
    And the catalog contains exactly these books:
      | isbn              | title      | author          | genre           | stock |
      | 978-3-16-148410-0 | Dune       | Frank Herbert   | Science Fiction | 7     |
      | 978-3-16-148411-7 | Emma       | Jane Austen     | Novel           | 1     |
      | 978-3-16-148412-4 | Sapiens    | Y. N. Harari    | Non-fiction     | 4     |
      | 978-3-16-148413-1 | The Hobbit | J.R.R. Tolkien  | Fantasy         | 5     |

  # --- Filtering by field ---

  Scenario Outline: A title filter returns only books whose title contains the term
    Given a search with title "<term>" and no other filters
    Then the response has status 200
    And the response's total is <total>
    And the results are exactly <titles> in that order

    Examples:
      | term   | total | titles |
      | Dune   | 1     | "Dune" |
      | Hobbit | 1     | "The Hobbit" |

  Scenario Outline: An author filter returns only books whose author contains the term
    Given a search with author "<term>" and no other filters
    Then the response has status 200
    And the response's total is <total>
    And the results are exactly <titles> in that order

    Examples:
      | term    | total | titles |
      | Tolkien | 1     | "The Hobbit" |
      | Austen  | 1     | "Emma" |

  Scenario Outline: A genre filter returns only books whose genre contains the term
    Given a search with genre "<term>" and no other filters
    Then the response has status 200
    And the response's total is <total>
    And the results are exactly <titles> in that order

    Examples:
      | term            | total | titles |
      | Fantasy         | 1     | "The Hobbit" |
      | Fiction         | 1     | "Dune" |

  Scenario: A filter term is matched case-insensitively
    Given a search with author "tOlkien" and no other filters
    Then the response has status 200
    And the response's total is 1
    And the results are exactly "The Hobbit" in that order

  Scenario: A filter term is matched as a substring, not an exact value
    Given a search with author "Herb" and no other filters
    Then the response has status 200
    And the response's total is 1
    And the results are exactly "Dune" in that order

  Scenario: Several given filters are combined with AND
    Given a search with title "Dune", author "Herbert" and genre "Science Fiction"
    Then the response has status 200
    And the response's total is 1
    And the results are exactly "Dune" in that order

  Scenario: A book matching one filter but not all of several filters is excluded
    Given a search with title "Dune" and genre "Fantasy"
    Then the response has status 200
    And the response's total is 0
    And the results are empty

  # --- Pagination ---

  Scenario Outline: A page of results is returned with the matching total
    Given a search with no filters, page <page> and page_size <page_size>
    Then the response has status 200
    And the response's total is 4
    And the response's page is <page> and its page_size is <page_size>
    And the results are exactly <titles> in that order

    Examples:
      | page | page_size | titles                                  |
      | 1    | 2         | "Dune", "Emma"                           |
      | 2    | 2         | "Sapiens", "The Hobbit"                  |
      | 1    | 4         | "Dune", "Emma", "Sapiens", "The Hobbit"  |

  Scenario: Filters apply before pagination and total counts all matches
    Given a search with genre "Fiction", page 1 and page_size 1
    Then the response has status 200
    And the response's total is 1
    And the results are exactly "Dune" in that order

  Scenario: The default page and page_size are used when pagination is omitted
    Given a search with no filters and no pagination
    Then the response has status 200
    And the response's page is 1 and its page_size is 20
    And the response's total is 4
    And the results are exactly "Dune", "Emma", "Sapiens", "The Hobbit" in that order

  Scenario: A page beyond the last matching page returns an empty result list
    Given a search with no filters, page 3 and page_size 2
    Then the response has status 200
    And the response's total is 4
    And the results are empty

  Scenario: The maximum page_size of 100 is accepted
    Given a search with no filters, page 1 and page_size 100
    Then the response has status 200
    And the response's total is 4
    And the results are exactly "Dune", "Emma", "Sapiens", "The Hobbit" in that order

  Scenario Outline: An invalid pagination value is rejected
    Given a search with no filters, page <page> and page_size <page_size>
    Then the response has status 400

    Examples:
      | page | page_size |
      | 0    | 10        |
      | 1    | 0         |
      | 1    | 101       |

  # --- Entry content ---

  Scenario: Each result entry contains the book's full metadata and current stock
    Given a search with title "Dune" and no other filters
    Then the response has status 200
    And the entry for "Dune" has isbn "9783161484100", author "Frank Herbert", genre "Science Fiction" and stock count 7

  # --- Empty catalog ---

  Scenario: Searching an empty catalog succeeds with zero results
    Given the catalog has been emptied
    When a search is performed with no filters
    Then the response has status 200
    And the response's total is 0
    And the results are empty
