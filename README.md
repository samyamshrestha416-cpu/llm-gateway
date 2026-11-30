# LLM Gateway

A FastAPI service that sits in front of the Gemini API. Users sign up, log in, and chat. Their conversations are saved in PostgreSQL, so the client only sends the **new message** and the server remembers the rest.

> Built as Project 3 of my AI engineering roadmap. It extends my Project 2 gateway with authentication and chat history.

<!-- Add a screenshot of /docs with the Authorize button, or a short GIF of signup, login and a saved conversation. -->

## Features

- **Signup and login** with email and password
- **JWT access tokens** (Bearer tokens) that expire
- **Protected endpoints**: no valid token means `401`
- **Saved conversations**: the server loads history from the database and calls Gemini
- **Per-user data**: every query is limited to the logged-in user
- **Database migrations** with Alembic
- **One JSON error shape** for every error, with a request ID
- **Structured JSON logs** that carry request IDs and user IDs, but never message text or passwords
- Async from top to bottom (FastAPI, SQLAlchemy, asyncpg)

## Tech stack

| Part | Tool |
|---|---|
| API | FastAPI |
| Database | PostgreSQL 17 (Docker) |
| ORM | SQLAlchemy 2 (async) with asyncpg |
| Migrations | Alembic |
| Passwords | Argon2 (pwdlib) |
| Tokens | JWT (PyJWT) |
| Validation | Pydantic |
| LLM | Gemini API |
| Package manager | uv |

## How login works

1. **Signup.** The client sends an email and password. The server hashes the password with Argon2 and saves the user. The real password is never stored.
2. **Login.** The client sends the email and password again. The server checks them against the saved hash. If they match, it returns a signed token that holds the user ID and an expiry time.
3. **Every later request.** The client sends `Authorization: Bearer <token>`. The server checks the signature and expiry, then loads the user and checks the account is active.
4. **Chat.** The server finds the conversation that belongs to this user, loads its saved messages, calls Gemini, saves the new question and the answer, and returns the reply.

## Endpoints

| Method | Path | Login needed | What it does |
|---|---|---|---|
| POST | `/auth/signup` | No | Create an account |
| POST | `/auth/login` | No | Get a token |
| GET | `/auth/me` | Yes | Show who I am |
| POST | `/conversations` | Yes | Start a conversation |
| GET | `/conversations` | Yes | List my conversations (newest first, with `limit` and `offset`) |
| GET | `/conversations/{id}` | Yes | Show one conversation with its messages |
| DELETE | `/conversations/{id}` | Yes | Delete one of my conversations |
| POST | `/conversations/{id}/messages` | Yes | Send a message and get the reply, with history saved |
| POST | `/chat` | Yes | Stateless chat (client sends the history) |
| GET | `/health` | No | Is the service alive |
| GET | `/health/db` | No | Is the database alive |

Interactive docs are at `http://127.0.0.1:8000/docs` while the server is running.

### Example error

Every error has the same shape:

```json
{
  "error": {
    "type": "unauthorized",
    "message": "Could not validate credentials",
    "request_id": "6499909a"
  }
}
```

## Data model

```
users
  id, email (unique), hashed_password, is_active, created_at
    |
    | one user has many conversations
    v
conversations
  id, user_id -> users.id, title, created_at
    |
    | one conversation has many messages
    v
messages
  id, conversation_id -> conversations.id, role, text,
  input_tokens, output_tokens, created_at
```

Deleting a user deletes their conversations, and deleting a conversation deletes its messages (cascade).

## Project structure

```
app/
  main.py            app, middleware, error handlers, routers
  config.py          settings from .env
  db.py              engine, session, Base
  models.py          database tables as Python classes
  schemas.py         request and response models
  security.py        password hashing and tokens
  deps.py            get the current user
  llm.py             Gemini calls
  logging_setup.py   JSON logging
  routers/
    auth.py          signup, login, me
    conversations.py saved conversations
alembic/             migrations
docker-compose.yml   PostgreSQL
test_client.py       manual test client
test_auth.py         auth and ownership checks
```

## Run it

You need Python 3.12 or newer, [uv](https://docs.astral.sh/uv/), and Docker Desktop (running).

**1. Clone and install**

```powershell
git clone https://github.com/<your-username>/llm-gateway.git
cd llm-gateway
uv sync
```

**2. Create your `.env`**

```powershell
Copy-Item .env.example .env
```

Fill in the values:

```
GEMINI_API_KEY=your_key_here
DB_PASSWORD=choose_a_dev_password
DATABASE_URL=postgresql+asyncpg://gateway:choose_a_dev_password@localhost:5433/gateway
SECRET_KEY=generate_with_the_command_below
```

Use a development password with only letters and numbers. Symbols such as `@`, `:`, `/` and `%` break the database URL.

Generate the secret key and paste it after `SECRET_KEY=`:

```powershell
uv run python -c "import secrets; print(secrets.token_hex(32))"
```

**3. Start the database**

```powershell
docker compose up -d
```

**4. Create the tables**

```powershell
uv run python -m alembic upgrade head
```

**5. Start the server**

```powershell
uv run python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs`, sign up, click **Authorize**, and try the conversation endpoints.

## Tests

Keep the server running, then in a second terminal:

```powershell
uv run python test_auth.py
```

The script creates two users and tries to break the rules on purpose. It checks that passwords never appear in responses, that login errors are identical for a wrong password and an unknown email, that missing or bad tokens give `401`, and that one user cannot see, write to, or delete another user's conversation.

## Security rules applied

- Passwords are hashed with Argon2 and never stored or logged
- Tokens are signed and expire; the secret key must be at least 32 characters and lives only in `.env`
- Wrong password and unknown email return the same message, so attackers cannot discover which emails exist
- Password hashing runs in a thread, so it does not block the event loop
- Every conversation query filters by the current user's ID
- Another user's conversation returns `404`, not `403`, so its existence is not revealed
- The owner of a new conversation comes from the token, never from the request body (protection against mass assignment)
- Separate input and output models keep `hashed_password` out of every response
- A disabled account is locked out immediately, even with a still-valid token
- Messages are saved only after Gemini answers successfully
- Logs hold IDs and token counts, never message text, passwords or tokens
- The database schema is changed only through Alembic migrations

## Limitations

These are real features of production login systems that I left out on purpose:

- **No refresh tokens or logout.** A token stays valid until it expires.
- **No password reset or email verification.** Both need an email service.
- **No rate limiting on login.** Someone could try many passwords. This is planned for the next project.
- **No HTTPS.** Tokens and passwords travel over plain HTTP in development. A real deployment must run behind HTTPS.
- **No roles or permissions** (for example admins).
- **The database connection is held during the Gemini call.** With many users this could exhaust the connection pool.

## What I learned

<!-- Write this part in your own words. Ideas: -->

- Why passwords are hashed and not encrypted, and what a salt does
- How a JWT proves who you are without the server storing anything
- The difference between authentication and authorization
- Why migrations are safer than changing tables by hand
- How dependency injection (`Depends`) gives endpoints a session and the current user
- Debugging Windows problems: blocked compiled files, Docker not running, and typos in names

## Roadmap

Next: rate limiting, caching, and cost and latency tracking per user (Project 4).
