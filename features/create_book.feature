Feature: Create book
  As a librarian, I want to create a new book in the catalog with its metadata
  (isbn, title, author, genre, description) and initial stock count so that the
  book becomes available for borrowing.

  Service: Catalog Service.
  isbn must be a valid ISBN-13 (13 digits, correct check digit; hyphens allowed).
  title, author and genre are required and must not be empty.
  description is optional and has no format constraints.
  initial_stock is an integer >= 0.
  Rejections for invalid input return status 400; a duplicate isbn returns
  status 409. In both cases no new book is created.

  Background:
    Given the catalog service is running

  Scenario Outline: A book is created with metadata and initial stock
    When a book is created with isbn <isbn>, title "The Hobbit", author "J.R.R. Tolkien", genre "Fantasy" and initial stock <stock>
    Then the catalog contains a book with isbn <isbn>
    And the book's stock count is <stock>

    Examples:
      | isbn              | stock |
      | 978-3-16-148410-0 | 3     |
      | 978-0-13-468599-1 | 0     |
      | 978-3-16-148411-7 | 12    |

  Scenario: A book is created without the optional description
    When a book is created with isbn "978-3-16-148412-4", title "Emma", author "Jane Austen", genre "Novel" and initial stock 1
    Then the catalog contains a book with isbn "978-3-16-148412-4"
    And the book's description is empty

  Scenario: Creating a book with an already existing isbn is rejected
    Given a book with isbn "978-3-16-148410-0" exists in the catalog
    When a book is created with isbn "978-3-16-148410-0", title "The Hobbit", author "J.R.R. Tolkien", genre "Fantasy" and initial stock 2
    Then the creation is rejected with status 409
    And the catalog still contains exactly one book with isbn "978-3-16-148410-0"

  Scenario: A book with an invalid isbn format is rejected
    When a book is created with isbn "12345", title "The Hobbit", author "J.R.R. Tolkien", genre "Fantasy" and initial stock 3
    Then the creation is rejected with status 400
    And the catalog contains no book with isbn "12345"

  Scenario: A book with a negative initial stock is rejected
    When a book is created with isbn "978-3-16-148410-0", title "The Hobbit", author "J.R.R. Tolkien", genre "Fantasy" and initial stock -1
    Then the creation is rejected with status 400
    And the catalog contains no book with isbn "978-3-16-148410-0"

  Scenario: A book with a missing required field is rejected
    When a book is created with isbn "978-3-16-148410-0", author "J.R.R. Tolkien", genre "Fantasy" and initial stock 3 without a title
    Then the creation is rejected with status 400
    And the catalog contains no book with isbn "978-3-16-148410-0"
