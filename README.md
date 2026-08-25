# WebWatch

**General-purpose web monitoring platform for tracking changes and conditions on arbitrary websites.**

WebWatch allows users to monitor a specific element on a webpage and automatically receive an email notification when a user-defined condition is satisfied.

It can be used for use cases such as:

* Tracking product prices
* Monitoring product availability
* Detecting internship/job openings
* Tracking government notifications
* Monitoring webpage text for changes
* Watching any other structured content exposed through a webpage

## Features

* Monitor arbitrary webpages using CSS selectors
* Support for static HTML websites using `requests` + BeautifulSoup
* Automatic Playwright fallback for JavaScript-rendered pages
* Number and text-based monitoring
* Configurable conditions:

  * Less than
  * Greater than
  * Less than or equal to
  * Greater than or equal to
  * Equals
  * Contains
  * Does not contain
  * Changed
  * Exists
* Periodic background monitoring with APScheduler
* Stateful alerting to prevent repeated notifications while a condition remains true
* Email notifications through SMTP
* Persistent observation history
* Retry handling with exponential backoff
* Per-domain rate limiting
* Structured application logging
* Graceful handling of scraping, parsing, and notification failures
* REST API built with FastAPI
* Minimal browser-based dashboard
* PostgreSQL for persistent storage
* Dockerized application and database
* Automated tests with pytest

## Example Use Cases

### Track a product price

```text
URL:
https://example.com/product

CSS Selector:
#price

Data Type:
number

Condition:
less_than

Expected Value:
30000
```

WebWatch periodically checks the page and sends an email when:

```text
current_price < 30000
```

### Detect an internship opening

```text
URL:
https://company.com/careers

CSS Selector:
.job-opening

Data Type:
text

Condition:
exists
```

An alert is sent when an element matching `.job-opening` appears.

### Detect webpage changes

```text
URL:
https://example.gov/notifications

CSS Selector:
.notification-list

Data Type:
text

Condition:
changed
```

WebWatch compares the latest extracted value with the previous observation and sends an alert when it changes.

## Architecture

```text
                         ┌───────────────────┐
                         │     Browser UI    │
                         └─────────┬─────────┘
                                   │
                                   ▼
                         ┌───────────────────┐
                         │      FastAPI      │
                         │      REST API     │
                         └─────────┬─────────┘
                                   │
                 ┌─────────────────┼─────────────────┐
                 │                 │                 │
                 ▼                 ▼                 ▼
            Monitor CRUD      Scheduler          Observations
                                 │
                                 ▼
                            Monitor Runner
                                 │
                    ┌────────────┼────────────┐
                    │                         │
                    ▼                         ▼
                Requests                 Playwright
                    │                         │
                    └────────────┬────────────┘
                                 ▼
                           CSS Extraction
                                 │
                                 ▼
                           Value Parsing
                                 │
                                 ▼
                         Rule Evaluation
                                 │
                     ┌───────────┴───────────┐
                     ▼                       ▼
                Observation              Notification
                     │                       │
                     └───────────┬───────────┘
                                 ▼
                            PostgreSQL
```

### Scraping strategy

WebWatch uses a two-stage scraping strategy:

```text
             Request webpage
                    │
                    ▼
             Static HTML?
              /          \
            yes           no
             │             │
             ▼             ▼
       BeautifulSoup    Playwright
             │             │
             └──────┬──────┘
                    ▼
              Extract value
```

The normal HTTP path is used first because it is significantly lighter than launching a browser.

If the target CSS selector cannot be found in the returned HTML, WebWatch automatically falls back to Playwright so that JavaScript-rendered content can also be monitored.

### Resilient scraping

External websites are unreliable, so WebWatch includes:

* Request timeouts
* Retryable HTTP status detection
* Exponential backoff
* `Retry-After` handling for HTTP 429 responses when available
* Per-domain request rate limiting
* Separate handling for fetch and extraction failures

For example:

```text
Request
   │
   ├── success ───────────────► continue
   │
   └── transient failure
             │
             ▼
        wait 1 second
             │
             ▼
          retry
             │
        failure again
             ▼
        wait 2 seconds
             │
             ▼
          retry
             │
            ...
```

### Stateful alerting

WebWatch prevents repeated emails for conditions that remain continuously true.

For example:

```text
14:00  Price = ₹31,000  → condition false
14:30  Price = ₹29,500  → ALERT
15:00  Price = ₹29,200  → no alert
15:30  Price = ₹28,900  → no alert
16:00  Price = ₹30,500  → condition false
17:00  Price = ₹29,700  → ALERT again
```

This is implemented using the monitor's previous condition state.

## Tech Stack

### Backend

* Python
* FastAPI
* SQLAlchemy
* PostgreSQL
* APScheduler

### Web scraping

* Requests
* BeautifulSoup
* Playwright
* Chromium

### Notifications

* SMTP
* Python `email` package

### Frontend

* HTML
* CSS
* JavaScript

### Infrastructure

* Docker
* Docker Compose

### Testing

* pytest
* pytest-mock

## Project Structure

```text
webwatch/
│
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── enums.py
│   ├── scraper.py
│   ├── parser.py
│   ├── evaluator.py
│   ├── runner.py
│   ├── scheduler.py
│   └── notifier.py
│
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── app.js
│
├── tests/
│   ├── conftest.py
│   ├── test_api.py
│   ├── test_parser.py
│   ├── test_evaluator.py
│   ├── test_runner.py
│   ├── test_scheduler.py
│   └── test_scraper.py
│
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .gitignore
└── README.md
```

## API

FastAPI automatically generates interactive API documentation.

After starting the application:

```text
http://localhost:8000/docs
```

Main endpoints:

| Method   | Endpoint                      | Purpose                   |
| -------- | ----------------------------- | ------------------------- |
| `POST`   | `/monitors`                   | Create a monitor          |
| `GET`    | `/monitors`                   | List monitors             |
| `GET`    | `/monitors/{id}`              | Get a monitor             |
| `PATCH`  | `/monitors/{id}`              | Update a monitor          |
| `DELETE` | `/monitors/{id}`              | Delete a monitor          |
| `POST`   | `/monitors/{id}/run`          | Run a monitor immediately |
| `GET`    | `/monitors/{id}/observations` | View monitoring history   |

## Local Development

### Prerequisites

For non-Docker development:

* Python 3.12+
* pip

For the Docker setup:

* Docker
* Docker Compose

### Option 1: Docker Compose

Build the containers:

```bash
docker compose build
```

Start WebWatch:

```bash
docker compose up
```

The application will be available at:

```text
http://localhost:8000
```

The API documentation is available at:

```text
http://localhost:8000/docs
```

PostgreSQL data is stored in a persistent Docker volume.

Stop the application with:

```bash
docker compose down
```

### Option 2: Local Python environment

Create and activate a virtual environment:

```bash
python -m venv venv
```

Windows:

```bash
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Install the Playwright Chromium browser:

```bash
python -m playwright install chromium
```

Run the application:

```bash
uvicorn app.main:app --reload
```

Without a `DATABASE_URL` environment variable, the application falls back to a local SQLite database for development.

## Environment Variables

For Docker/PostgreSQL development, configure:

```env
POSTGRES_DB=webwatch
POSTGRES_USER=webwatch
POSTGRES_PASSWORD=<your-password>
POSTGRES_HOST=db
POSTGRES_PORT=5432

DATABASE_URL=postgresql+psycopg://webwatch:<your-password>@db:5432/webwatch
```

For email notifications:

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=465
SMTP_USERNAME=<your-email>
SMTP_PASSWORD=<your-app-password>
FROM_EMAIL=<your-email>
```

Do not commit `.env` or credentials to the repository.

## Running Tests

Run the full test suite:

```bash
pytest
```

The tests cover:

* Number parsing
* Rule evaluation
* Monitor execution
* Stateful alerting
* Scraper failures
* Notification failures
* Retry behavior
* Rate limiting
* Scheduler timing logic
* FastAPI API behavior

The test suite uses isolated in-memory SQLite databases and mocks external network/email interactions.

## Error Handling and Observability

WebWatch separates expected operational failures from unexpected application errors.

Expected failures such as:

* Network timeout
* HTTP failure
* Selector not found
* Parsing failure
* Email delivery failure

are converted into structured monitor results and/or stored observations.

Unexpected exceptions are logged with tracebacks while being allowed to propagate to the scheduler's final error boundary.

Logs include information such as:

```text
Monitor run started
Monitor run completed
Trigger state
Notification state
Execution duration
Retry attempts
Playwright fallback
Fetch failures
Extraction failures
```

Example:

```text
INFO | app.runner |
Monitor run completed |
monitor_id=12 |
triggered=True |
notification_sent=True |
duration_ms=842
```

## Design Decisions

### Why FastAPI?

FastAPI provides a lightweight REST API, request validation through Pydantic, automatic OpenAPI documentation, and a clean way to separate API and monitoring logic.

### Why SQLAlchemy?

SQLAlchemy decouples application/database logic from the underlying database engine and allows the application to use SQLite for lightweight development and PostgreSQL for deployment.

### Why PostgreSQL?

The system stores monitor configurations and a growing history of observations. PostgreSQL is better suited for persistent multi-user workloads than a local SQLite file.

### Why Playwright as a fallback?

Launching a browser for every request would be unnecessarily expensive. WebWatch therefore uses normal HTTP requests first and only falls back to Playwright when static HTML is insufficient.

### Why an in-process rate limiter?

The MVP runs as a single application process, so an in-memory per-domain limiter is sufficient. A distributed deployment with multiple workers would require shared rate-limit state, for example through Redis.

### Why stateful alerts?

Without condition state, a monitor such as `price < ₹30,000` would send an email every time it was checked while the price stayed below the threshold. Stateful alerting ensures the user is notified when the condition transitions into the triggered state rather than on every check.

## Future Improvements

Potential extensions include:

* Distributed workers using Redis/Celery
* Shared distributed rate limiting
* Smarter selector discovery
* Additional notification channels
* Price/value trend visualizations
* Authentication and multi-user isolation
* More advanced monitoring health metrics

These are intentionally outside the current MVP.
