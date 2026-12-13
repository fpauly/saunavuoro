# AI Usage Log

This file documents how AI tools were used during the project, as required by the course.

| Date       | Member  | Tool   | Purpose                                                                                                                                                                      | How the output was used                                  |
| ---------- | ------- | ------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------- |
| 2026-10-05 | Fan Yin | Claude | Discussed topic ideas                                                                                                                                                        | Reviewed and edited by the team before submission        |
| 2026-10-07 | Fan Yin | Claude | Translate and refine a first draft of the topic proposal document                                                                                                            | To be reviewed, discussed and revised by the team        |
| 2026-10-08 | Fan Yin | Claude | Generated the initial repository structure and README skeleton                                                                                                               | Reviewed and committed by Fan Yin                        |
| 2026-11-09 | Fan Yin | Claude | Created and organised the project architecture: Clean Architecture layers, Apartment CRUD as the example feature, tests, OpenAPI documentation, design document and ADR 0001 | Reviewed, tested and committed by Fan Yin                |
| 2026-11-28 | Fan Yin | Claude | Reviewed project progress against the assignment criteria; drafted ADRs 0002–0006 and the trade-off analysis (docs/trade-offs.md)                                            | Reviewed, checked against the code and edited by Fan Yin |
| 2026-12-13 | Fan Yin | Claude | Wrote the optional demo page and its start script (`demo-client/`) for the presentation                                                                                      | Reviewed and tested in the browser (desktop and phone) by Fan Yin |

## Business rules implementation – Kiia

**AI tool:** ChatGPT

**Purpose:** Assistance with implementing and testing business rules for sauna bookings and weekly fixed turns.

AI was used to:

- Review the existing Clean Architecture implementation.
- Identify missing business rules.
- Generate and refine domain validation methods.
- Integrate validation into application use cases.
- Improve timezone handling and clock dependency injection.
- Correct repository time-range queries.
- Generate domain, application, repository and API integration tests.
- Review database constraints and identify concurrency limitations.
- Assist with technical documentation.

The latest confirmed test run passed all 121 tests, including 50 newly added tests.

Full protection against concurrent PostgreSQL transactions remains outside the verified implementation.
