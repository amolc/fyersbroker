from pathlib import Path

from flask import Flask, request


app = Flask(__name__)
ENV_PATH = Path(__file__).with_name(".env")


def upsert_env_var(key: str, value: str) -> None:
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
    else:
        lines = []

    updated = False
    for idx, line in enumerate(lines):
        if line.startswith(f"{key}="):
            lines[idx] = f"{key}={value}"
            updated = True
            break

    if not updated:
        lines.append(f"{key}={value}")

    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


@app.get("/")
def index():
    return {"status": "ok", "message": "Fyers callback server is running"}, 200


@app.get("/fyercallback")
def fyer_callback():
    auth_code = request.args.get("auth_code", "").strip()
    state = request.args.get("state", "")
    status = request.args.get("s", "")
    code = request.args.get("code", "")

    if auth_code:
        upsert_env_var("FYERS_AUTH_CODE", auth_code)

    return {
        "status": status,
        "code": code,
        "state": state,
        "auth_code_saved": bool(auth_code),
        "message": "Auth code saved to .env as FYERS_AUTH_CODE" if auth_code else "No auth_code found",
    }, 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, ssl_context="adhoc", debug=True)
