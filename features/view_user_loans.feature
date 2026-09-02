Feature: View all loans for a user
  As a library patron, I want to see the list of all my loans, newest
  first, so that I can check what I have borrowed, what is still pending
  and what was rejected.

  Service: Loan Service.
  The loan service exposes the endpoint GET /loans with a required query
  parameter user_id.
  The response has status 200 and contains total (the number of loans of
  that user across all pages), the page and page_size actually used, and
  the list of loan entries for that page. Each entry contains exactly the
  fields loan_id, user_id, isbn, status and due_date.
  status is one of PENDING, ACTIVE and REJECTED; due_date is a timestamp
  for an ACTIVE loan and null for a PENDING or REJECTED loan, exactly as
  in the single-loan view.
  Loans of every status are listed; nothing is filtered out.
  Pagination uses page (1-indexed integer, default 1) and page_size
  (integer, default 20, maximum 100).
  Entries are ordered by created_at descending (newest first); when two
  loans share a created_at value, the tie is broken by loan_id ascending.
  A user_id that has no loans — whether or not the user exists in the
  loan service — succeeds with status 200, total 0 and an empty list.
  A missing or blank user_id is rejected with status 400.
  A page value <= 0, a page_size <= 0, or a page_size > 100 is rejected
  with status 400. A page beyond the last matching page succeeds with an
  empty result list (total is still the full loan count for that user).

  Background:
    Given the loan service is running

  # --- Listing and ordering ---

  Scenario: The user's loans are returned newest first
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-0001" for the user "user-1001" and book "978-3-16-148410-0" is in status PENDING created at 2026-01-01T09:00:00Z
    And a loan with id "loan-0002" for the user "user-1001" and book "978-0-13-468599-1" is in status ACTIVE created at 2026-01-03T09:00:00Z
    And a loan with id "loan-0003" for the user "user-1001" and book "978-3-16-148411-7" is in status REJECTED created at 2026-01-02T09:00:00Z
    When the loans of the user "user-1001" are requested
    Then the response has status 200
    And the response's total is 3
    And the response's loan ids are exactly "loan-0002", "loan-0003", "loan-0001" in that order

  Scenario: Loans of other users are not included
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a user with id "user-2002" and email "bob@example.com" exists in the loan service
    And a loan with id "loan-0001" for the user "user-1001" and book "978-3-16-148410-0" is in status PENDING created at 2026-01-01T09:00:00Z
    And a loan with id "loan-9001" for the user "user-2002" and book "978-3-16-148412-4" is in status ACTIVE created at 2026-02-01T09:00:00Z
    When the loans of the user "user-1001" are requested
    Then the response has status 200
    And the response's total is 1
    And the response's loan ids are exactly "loan-0001" in that order

  Scenario: Two loans with the same creation time are ordered by loan id ascending
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-0004" for the user "user-1001" and book "978-0-13-468599-1" is in status PENDING created at 2026-01-02T09:00:00Z
    And a loan with id "loan-0003" for the user "user-1001" and book "978-3-16-148411-7" is in status PENDING created at 2026-01-02T09:00:00Z
    When the loans of the user "user-1001" are requested
    Then the response has status 200
    And the response's loan ids are exactly "loan-0003", "loan-0004" in that order

  # --- Entry content ---

  Scenario Outline: Each entry carries the loan's current state
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-0001" for the user "user-1001" and book "978-3-16-148410-0" is in status <status> created at 2026-01-01T09:00:00Z
    When the loans of the user "user-1001" are requested
    Then the response has status 200
    And the entry for the loan "loan-0001" has user_id "user-1001", isbn "978-3-16-148410-0", status <status> and due date <due_date>
    And every entry contains exactly the fields loan_id, user_id, isbn, status and due_date

    Examples:
      | status   | due_date    |
      | PENDING  | null        |
      | ACTIVE   | a timestamp |
      | REJECTED | null        |

  # --- Pagination ---

  Scenario Outline: A page of the user's loans is returned with the matching total
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-0001" for the user "user-1001" and book "978-3-16-148410-0" is in status PENDING created at 2026-01-01T09:00:00Z
    And a loan with id "loan-0002" for the user "user-1001" and book "978-0-13-468599-1" is in status ACTIVE created at 2026-01-02T09:00:00Z
    And a loan with id "loan-0003" for the user "user-1001" and book "978-3-16-148411-7" is in status REJECTED created at 2026-01-03T09:00:00Z
    When the loans of the user "user-1001" are requested with page <page> and page_size <page_size>
    Then the response has status 200
    And the response's total is 3
    And the response's page is <page> and its page_size is <page_size>
    And the response's loan ids are exactly <ids> in that order

    Examples:
      | page | page_size | ids                                        |
      | 1    | 2         | "loan-0003", "loan-0002"                   |
      | 2    | 2         | "loan-0001"                                |
      | 1    | 3         | "loan-0003", "loan-0002", "loan-0001"      |

  Scenario: The default page and page_size are used when pagination is omitted
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-0001" for the user "user-1001" and book "978-3-16-148410-0" is in status PENDING created at 2026-01-01T09:00:00Z
    And a loan with id "loan-0002" for the user "user-1001" and book "978-0-13-468599-1" is in status ACTIVE created at 2026-01-02T09:00:00Z
    When the loans of the user "user-1001" are requested
    Then the response has status 200
    And the response's page is 1 and its page_size is 20
    And the response's total is 2

  Scenario: A page beyond the last page returns an empty result list
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-0001" for the user "user-1001" and book "978-3-16-148410-0" is in status PENDING created at 2026-01-01T09:00:00Z
    And a loan with id "loan-0002" for the user "user-1001" and book "978-0-13-468599-1" is in status ACTIVE created at 2026-01-02T09:00:00Z
    When the loans of the user "user-1001" are requested with page 3 and page_size 2
    Then the response has status 200
    And the response's total is 2
    And the response's loan ids are empty

  Scenario: The maximum page_size of 100 is accepted
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    And a loan with id "loan-0001" for the user "user-1001" and book "978-3-16-148410-0" is in status PENDING created at 2026-01-01T09:00:00Z
    When the loans of the user "user-1001" are requested with page 1 and page_size 100
    Then the response has status 200
    And the response's total is 1
    And the response's page is 1 and its page_size is 100

  Scenario Outline: An invalid pagination value is rejected
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    When the loans of the user "user-1001" are requested with page <page> and page_size <page_size>
    Then the response has status 400

    Examples:
      | page | page_size |
      | 0    | 10        |
      | 1    | 0         |
      | 1    | 101       |

  # --- Missing or empty user filter ---

  Scenario: A request without user_id is rejected
    When the loans are requested without a user_id
    Then the response has status 400

  Scenario Outline: A user_id without loans returns an empty list
    When the loans of the user <user_id> are requested
    Then the response has status 200
    And the response's total is 0
    And the response's loan ids are empty

    Examples:
      | user_id  |
      | user-1001 |
      | user-9999 |
