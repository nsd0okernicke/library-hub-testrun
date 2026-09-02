Feature: View overdue loans (admin)
  As a library administrator, I want to see every loan that is currently
  overdue so that I can follow up with patrons and clear backlogs,
  without having to filter down a single user.

  Service: Loan Service.
  The loan service exposes a separate, unauthenticated endpoint
  GET /loans/overdue. It is an admin-facing listing: it takes no user_id
  filter and requires no authentication, and it is distinct from the
  patron endpoints GET /loans?user_id and GET /loans/{loan_id}.
  A loan is overdue when its status is ACTIVE and its due_date is strictly
  before the moment of the request (now). A loan whose due_date equals
  now is not overdue. PENDING, REJECTED and RETURNED loans are never
  overdue, even if a stored due date would lie in the past.
  The response has status 200 and contains total (the number of overdue
  loans across all pages), the page and page_size actually used, and the
  list of overdue loan entries for that page. Each entry contains exactly
  the fields loan_id, user_id, isbn, status and due_date. Because only
  ACTIVE loans are overdue, every entry has status ACTIVE and a non-null
  due_date.
  Entries are ordered by due_date ascending, so the most overdue loan
  (the oldest due date) comes first; when two loans share a due_date, the
  tie is broken by loan_id ascending.
  Pagination uses page (1-indexed integer, default 1) and page_size
  (integer, default 20, maximum 100). A page beyond the last matching
  page succeeds with an empty result list (total is still the full
  overdue count). A page value <= 0, a page_size <= 0, or a page_size >
  100 is rejected with status 400.
  When there are no overdue loans the request succeeds with status 200,
  total 0 and an empty list.

  Background:
    Given the loan service is running

  # --- Listing and ordering ---

  Scenario: Overdue loans from all users are returned
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a user with id "user-2002" and email "bob@example.com" exists in the loan service
    And a loan with id "loan-1001" for the user "user-1001" and book "978-3-16-148410-0" is in status ACTIVE with due date 3 days in the past
    And a loan with id "loan-1002" for the user "user-2002" and book "978-0-13-468599-1" is in status ACTIVE with due date 1 day in the past
    When the overdue loans are requested
    Then the response has status 200
    And the response's total is 2
    And the response's loan ids are exactly "loan-1002", "loan-1001" in that order

  Scenario: Overdue loans are ordered by due date ascending, most overdue first
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-1001" for the user "user-1001" and book "978-3-16-148410-0" is in status ACTIVE with due date 3 days in the past
    And a loan with id "loan-1002" for the user "user-1001" and book "978-0-13-468599-1" is in status ACTIVE with due date 1 day in the past
    And a loan with id "loan-1003" for the user "user-1001" and book "978-3-16-148411-7" is in status ACTIVE with due date 10 days in the past
    When the overdue loans are requested
    Then the response has status 200
    And the response's loan ids are exactly "loan-1003", "loan-1001", "loan-1002" in that order

  Scenario: Two overdue loans with the same due date are ordered by loan id ascending
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-1004" for the user "user-1001" and book "978-0-13-468599-1" is in status ACTIVE with due date 2 days in the past
    And a loan with id "loan-1003" for the user "user-1001" and book "978-3-16-148411-7" is in status ACTIVE with due date 2 days in the past
    When the overdue loans are requested
    Then the response has status 200
    And the response's loan ids are exactly "loan-1003", "loan-1004" in that order

  # --- Exclusion rules ---

  Scenario Outline: An ACTIVE loan that is not yet overdue is not listed
    Given a user with id <user_id> and email <email> exists in the loan service
    And a loan with id <loan_id> for the user <user_id> and book <isbn> is in status ACTIVE with due date <due_position>
    When the overdue loans are requested
    Then the response has status 200
    And the response's total is 0
    And the response's loan ids are empty

    Examples:
      | loan_id  | user_id   | email             | isbn              | due_position          |
      | loan-2001 | user-1001 | alice@example.com | 978-3-16-148410-0 | 5 days in the future  |
      | loan-2002 | user-2002 | bob@example.com   | 978-0-13-468599-1 | now                   |

  Scenario Outline: A loan in a non-ACTIVE status is not listed
    Given a user with id <user_id> and email <email> exists in the loan service
    And a loan with id <loan_id> for the user <user_id> and book <isbn> is in status <status>
    When the overdue loans are requested
    Then the response has status 200
    And the response's total is 0
    And the response's loan ids are empty

    Examples:
      | loan_id  | user_id   | email             | isbn              | status   |
      | loan-2003 | user-3003 | carol@example.com | 978-3-16-148411-7 | PENDING  |
      | loan-2004 | user-4004 | dave@example.com  | 978-3-16-148412-4 | REJECTED |

  Scenario: A returned loan whose due date was in the past is not listed
    Given a user with id "user-5005" and email "erin@example.com" exists in the loan service
    And a loan with id "loan-2005" for the user "user-5005" and book "978-3-16-148413-1" is in status RETURNED with due date 5 days in the past
    When the overdue loans are requested
    Then the response has status 200
    And the response's total is 0
    And the response's loan ids are empty

  Scenario: Only the overdue loans are listed when overdue and non-overdue loans coexist
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-1001" for the user "user-1001" and book "978-3-16-148410-0" is in status ACTIVE with due date 3 days in the past
    And a loan with id "loan-2001" for the user "user-1001" and book "978-0-13-468599-1" is in status ACTIVE with due date 5 days in the future
    And a loan with id "loan-2003" for the user "user-1001" and book "978-3-16-148411-7" is in status PENDING
    When the overdue loans are requested
    Then the response has status 200
    And the response's total is 1
    And the response's loan ids are exactly "loan-1001" in that order

  # --- Entry content ---

  Scenario: Each overdue entry carries exactly the loan's fields
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-1001" for the user "user-1001" and book "978-3-16-148410-0" is in status ACTIVE with due date 3 days in the past
    When the overdue loans are requested
    Then the response has status 200
    And the entry for the loan "loan-1001" has user_id "user-1001", isbn "978-3-16-148410-0", status ACTIVE and due date a timestamp
    And every entry contains exactly the fields loan_id, user_id, isbn, status and due_date

  # --- Empty result ---

  Scenario: With no loans at all the request returns an empty list
    When the overdue loans are requested
    Then the response has status 200
    And the response's total is 0
    And the response's loan ids are empty

  # --- Pagination ---

  Scenario Outline: A page of the overdue loans is returned with the matching total
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-1001" for the user "user-1001" and book "978-3-16-148410-0" is in status ACTIVE with due date 3 days in the past
    And a loan with id "loan-1002" for the user "user-1001" and book "978-0-13-468599-1" is in status ACTIVE with due date 5 days in the past
    And a loan with id "loan-1003" for the user "user-1001" and book "978-3-16-148411-7" is in status ACTIVE with due date 7 days in the past
    When the overdue loans are requested with page <page> and page_size <page_size>
    Then the response has status 200
    And the response's total is 3
    And the response's page is <page> and its page_size is <page_size>
    And the response's loan ids are exactly <ids> in that order

    Examples:
      | page | page_size | ids                                        |
      | 1    | 2         | "loan-1003", "loan-1002"                   |
      | 2    | 2         | "loan-1001"                                |
      | 1    | 3         | "loan-1003", "loan-1002", "loan-1001"      |

  Scenario: The default page and page_size are used when pagination is omitted
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-1001" for the user "user-1001" and book "978-3-16-148410-0" is in status ACTIVE with due date 3 days in the past
    And a loan with id "loan-1002" for the user "user-1001" and book "978-0-13-468599-1" is in status ACTIVE with due date 5 days in the past
    When the overdue loans are requested
    Then the response has status 200
    And the response's page is 1 and its page_size is 20
    And the response's total is 2

  Scenario: A page beyond the last page returns an empty result list
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-1001" for the user "user-1001" and book "978-3-16-148410-0" is in status ACTIVE with due date 3 days in the past
    And a loan with id "loan-1002" for the user "user-1001" and book "978-0-13-468599-1" is in status ACTIVE with due date 5 days in the past
    When the overdue loans are requested with page 3 and page_size 2
    Then the response has status 200
    And the response's total is 2
    And the response's loan ids are empty

  Scenario: The maximum page_size of 100 is accepted
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-1001" for the user "user-1001" and book "978-3-16-148410-0" is in status ACTIVE with due date 3 days in the past
    When the overdue loans are requested with page 1 and page_size 100
    Then the response has status 200
    And the response's total is 1
    And the response's page is 1 and its page_size is 100

  Scenario Outline: An invalid pagination value is rejected
    When the overdue loans are requested with page <page> and page_size <page_size>
    Then the response has status 400

    Examples:
      | page | page_size |
      | 0    | 10        |
      | 1    | 0         |
      | 1    | 101       |
