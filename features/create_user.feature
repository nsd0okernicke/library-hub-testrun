Feature: Create user
  As a library patron, I want to create a user account with my name and
  email so that I can borrow books; the account needs no password or
  authentication in the MVP.

  Service: Loan Service.
  The loan service exposes the endpoint POST /users with a JSON body
  carrying two fields: name and email.
  name is required and must not be empty or blank.
  email is required and must be syntactically valid: it contains exactly one
  "@" with a non-empty local part and a non-empty domain part.
  email is unique across all users and compared case-insensitively: creating
  a user whose email matches an existing user's email in any letter case is
  rejected with status 409, and no new user is created.
  The system generates a unique user_id for every user; the client never
  supplies one. user_id identifies the user on all subsequent loan calls.
  A successful creation returns status 201 with exactly three fields:
  user_id (the generated identifier), name, and email.
  A missing or invalid name, or a missing or invalid email, is rejected
  with status 400, and no user is created.
  The endpoint performs no authentication: no password or login exists in
  the MVP.

  Background:
    Given the loan service is running

  Scenario Outline: A user is created with name and email
    When a user is created with name <name> and email <email>
    Then the response has status 201
    And the response's name is <name>
    And the response's email is <email>
    And the response's user_id is a non-empty identifier
    And the response contains exactly the fields user_id, name and email
    And the loan service contains a user with email <email> and the response's user id

    Examples:
      | name  | email         |
      | Alice | alice@example.com |
      | Bob   | bob@example.com   |
      | Carol | carol@example.com |

  Scenario: Two users get different user ids
    When a user is created with name "Alice" and email "alice@example.com"
    And a user is created with name "Bob" and email "bob@example.com"
    Then both responses have status 201
    And the user id of the response for "alice@example.com" differs from the user id of the response for "bob@example.com"

  Scenario: Creating a user with an already existing email is rejected
    Given a user with name "Alice" and email "alice@example.com" exists in the loan service
    When a user is created with name "Bob" and email "alice@example.com"
    Then the creation is rejected with status 409
    And the loan service contains exactly one user with email "alice@example.com"
    And the loan service contains no user with name "Bob"

  Scenario: Creating a user with an email that matches in a different letter case is rejected
    Given a user with name "Alice" and email "alice@example.com" exists in the loan service
    When a user is created with name "Bob" and email "Alice@Example.COM"
    Then the creation is rejected with status 409
    And the loan service contains exactly one user with email "alice@example.com"
    And the loan service contains no user with name "Bob"

  Scenario: A user with an empty name is rejected
    When a user is created with name "" and email "bob@example.com"
    Then the creation is rejected with status 400
    And the loan service contains no user with email "bob@example.com"

  Scenario: A user with a blank name is rejected
    When a user is created with name "   " and email "bob@example.com"
    Then the creation is rejected with status 400
    And the loan service contains no user with email "bob@example.com"

  Scenario: A user with a missing name is rejected
    When a user is created with email "bob@example.com" without a name
    Then the creation is rejected with status 400
    And the loan service contains no user with email "bob@example.com"

  Scenario: A user with a missing email is rejected
    When a user is created with name "Bob" without an email
    Then the creation is rejected with status 400
    And the loan service contains no user with name "Bob"

  Scenario Outline: A user with an invalid email format is rejected
    When a user is created with name "Bob" and email <email>
    Then the creation is rejected with status 400
    And the loan service contains no user with name "Bob"

    Examples:
      | email              |
      | not-an-email       |
      | bob@               |
      | @example.com       |
      | bob@@example.com   |
