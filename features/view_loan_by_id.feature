Feature: View single loan status
  As a library patron, I want to look up the current status of one of my
  loans by its loan id so that I always see where the loan stands.

  Service: Loan Service.
  The loan service exposes the endpoint GET /loans/{loan_id}.
  A request for an existing loan id returns status 200 and the current
  state of that loan. The response contains exactly the fields loan_id,
  user_id, isbn, status and due_date.
  status is one of PENDING, ACTIVE, REJECTED and always reflects the
  loan's current state at the moment of the request, including any
  reservation result that arrived after the borrow.
  due_date is a timestamp for an ACTIVE loan and null for a PENDING or
  REJECTED loan.
  A request for a loan id that does not exist in the loan service is
  rejected with status 404 and the response carries no loan fields.

  Background:
    Given the loan service is running

  Scenario Outline: The loan's current state is returned for a known loan id
    Given a user with id <user_id> and email <email> exists in the loan service
    And a loan with id <loan_id> for the user <user_id> and book <isbn> is in status <status>
    When the status of the loan <loan_id> is requested
    Then the response has status 200
    And the response's loan_id is <loan_id>
    And the response's user_id is <user_id>
    And the response's isbn is <isbn>
    And the response's status is <status>
    And the response's due date is <due_date>
    And the response contains exactly the fields loan_id, user_id, isbn, status and due_date

    Examples:
      | loan_id   | user_id   | email             | isbn              | status   | due_date    |
      | loan-0001 | user-1001 | alice@example.com | 978-3-16-148410-0 | PENDING  | null        |
      | loan-0002 | user-2002 | bob@example.com   | 978-0-13-468599-1 | ACTIVE   | a timestamp |
      | loan-0003 | user-3003 | carol@example.com | 978-3-16-148411-7 | REJECTED | null        |

  Scenario: The request reflects a reservation result that arrived after the borrow
    Given a user with id "user-1001" and email "alice@example.com" exists in the loan service
    When a book "978-3-16-148410-0" is borrowed on behalf of the user "user-1001"
    And a reservation result ACTIVE arrives for the loan
    And the status of the response's loan_id is requested
    Then the response has status 200
    And the response's status is ACTIVE
    And the response's due date is a timestamp

  Scenario: A request for an unknown loan id is rejected with status 404
    When the status of the loan "loan-does-not-exist" is requested
    Then the response has status 404
    And the response contains no loan fields
