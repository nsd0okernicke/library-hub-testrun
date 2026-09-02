Feature: Return book
  As a library patron, I want to return a book I am borrowing so that the
  loan is closed and the catalog stock is refilled through the event the
  loan service publishes.

  Service: Loan Service.
  The loan service exposes the endpoint POST /loans/{loan_id}/return with
  no request body.
  Only a loan whose status is ACTIVE can be returned. A return request for
  a loan that is PENDING, REJECTED or already RETURNED is rejected with
  status 409 Conflict: the loan's status is unchanged and no event is
  published.
  A successful return transitions the loan to RETURNED and returns status
  200. The response contains exactly the fields loan_id, user_id, isbn,
  status and due_date, with status RETURNED and the due_date the loan
  already carried as an ACTIVE loan.
  The due date plays no part in the decision: an active loan is returned
  and a BookReturned event is published whether the due date is still in
  the future or already past, and nothing distinguishes the two cases.
  As soon as the loan has transitioned to RETURNED, the loan service
  publishes a BookReturned event carrying the loan's isbn and loan_id,
  the same event the catalog service consumes to increase stock.
  A return request for a loan id that does not exist in the loan service
  is rejected with status 404 and no event is published.

  Background:
    Given the loan service is running

  Scenario Outline: An active loan is returned to RETURNED and publishes BookReturned
    Given a user with id <user_id> and email <email> exists in the loan service
    And a loan with id <loan_id> for the user <user_id> and book <isbn> is in status ACTIVE with due date <due_position>
    When the loan <loan_id> is returned
    Then the response has status 200
    And the response's loan_id is <loan_id>
    And the response's status is RETURNED
    And the response's due date is the due date the loan carried as an ACTIVE loan
    And the response contains exactly the fields loan_id, user_id, isbn, status and due_date
    And the loan with id <loan_id> has status RETURNED
    And a BookReturned event for the loan <loan_id> with isbn <isbn> is published

    Examples:
      | loan_id  | user_id   | email             | isbn              | due_position   |
      | loan-2001 | user-1001 | alice@example.com | 978-3-16-148410-0 | 3 days in the future |
      | loan-2002 | user-2002 | bob@example.com   | 978-0-13-468599-1 | 5 days in the past   |
      | loan-2003 | user-3003 | carol@example.com | 978-3-16-148411-7 | 3 days in the future |

  Scenario Outline: A loan that is not ACTIVE cannot be returned
    Given a user with id <user_id> and email <email> exists in the loan service
    And a loan with id <loan_id> for the user <user_id> and book <isbn> is in status <status>
    When the loan <loan_id> is returned
    Then the response has status 409
    And the loan with id <loan_id> still has status <status>
    And no BookReturned event for the loan <loan_id> is published

    Examples:
      | loan_id  | user_id   | email             | isbn              | status   |
      | loan-3001 | user-1001 | alice@example.com | 978-3-16-148410-0 | PENDING  |
      | loan-3002 | user-2002 | bob@example.com   | 978-0-13-468599-1 | REJECTED |
      | loan-3003 | user-3003 | carol@example.com | 978-3-16-148411-7 | RETURNED |

  Scenario: Returning an unknown loan is rejected with status 404
    When the loan "loan-does-not-exist" is returned
    Then the response has status 404
    And no BookReturned event is published
