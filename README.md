# Fyers Broker Setup Guide

This project helps you complete the Fyers API login flow and generate an access token.

## Prerequisites

- Python 3.x
- A Fyers app created at https://myapi.fyers.in/dashboard/
- Redirect URI configured in Fyers app as:
  - `https://localhost:8000/fyercallback`

## Project Files

- `main.py` - handles Fyers auth URL generation and token exchange
- `flaskapp.py` - local HTTPS callback server on port `8000`
- `.env` - stores your credentials and runtime values

## 1) Activate virtual environment

```bash
source venv/bin/activate
```

## 2) Install dependencies

```bash
pip install fyers-apiv3 flask cryptography
```

Why `cryptography` is needed:
- Flask dev server uses an ad-hoc SSL certificate for `https://localhost`, and Werkzeug requires `cryptography` for that.

## 3) Configure `.env`

Make sure `.env` has these values:

```env
FYERS_REDIRECT_URI=https://localhost:8000/fyercallback
FYERS_CLIENT_ID=FX701659PK-100
FYERS_SECRET_KEY=YOUR_SECRET_KEY
FYERS_GRANT_TYPE=authorization_code
FYERS_RESPONSE_TYPE=code
FYERS_STATE=test_state
FYERS_AUTH_CODE=
FYERS_ACCESS_TOKEN=
FYERS_REFRESH_TOKEN=
FYERS_LOG_PATH=
```

Notes:
- Keep `FYERS_AUTH_CODE` empty initially.
- `FYERS_ACCESS_TOKEN` and `FYERS_REFRESH_TOKEN` are placeholders for your own tracking.

## 4) Start callback server

In terminal 1:

```bash
python flaskapp.py
```

Expected:
- Server runs on `https://localhost:8000`
- Endpoint available at `/fyercallback`

If browser shows SSL warning for localhost, proceed/accept (expected for local self-signed cert).

## 5) Generate login URL and authorize

In terminal 2:

```bash
python main.py
```

What happens:
- `main.py` generates Fyers login URL
- Opens it in browser
- After successful login, Fyers redirects to:
  - `https://localhost:8000/fyercallback?...&auth_code=...`
- `flaskapp.py` captures `auth_code` and saves it to `.env` as `FYERS_AUTH_CODE`

## 6) Generate access token

Run again:

```bash
python main.py
```

Now `main.py` will:
- Read `FYERS_AUTH_CODE` from `.env`
- Exchange it for `access_token`
- Save token to `.env` as `FYERS_ACCESS_TOKEN`
- Initialize `FyersModel`
- Call profile API as a quick validation

## Trading commands

After `FYERS_ACCESS_TOKEN` is available, you can run:

```bash
python main.py positions
python main.py buy --symbol NSE:SBIN-EQ --qty 1 --product-type INTRADAY
python main.py sell --symbol NSE:SBIN-EQ --qty 1 --product-type INTRADAY
python main.py buyclose
python main.py sellclose
python main.py closeall
```

What each command does:
- `buy` - market buy order (`side=1`)
- `sell` - market sell order (`side=-1`)
- `positions` - fetch current position book
- `buyclose` - close all long positions (`netQty > 0`)
- `sellclose` - close all short positions (`netQty < 0`)
- `closeall` - call Fyers exit-all positions API

## Common issues

- `TypeError: Using ad-hoc certificates requires the cryptography library.`
  - Fix: `pip install cryptography`

- `Missing required environment variable: ...`
  - Fix: fill missing key in `.env`

- Access token generation fails
  - Ensure `FYERS_AUTH_CODE` is fresh (auth code can expire)
  - Run the login flow again to get a new code

## Quick run sequence

```bash
source venv/bin/activate
python flaskapp.py
# in another terminal (same project + venv)
python main.py
python main.py
```
