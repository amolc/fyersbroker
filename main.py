import argparse
import json
import os
import webbrowser
from pathlib import Path

from fyers_apiv3 import fyersModel


ENV_PATH = Path(__file__).with_name(".env")


def load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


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
    os.environ[key] = value


def require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"Missing required environment variable: {name}")
    return value


def generate_or_open_auth() -> dict:
    redirect_uri = require_env("FYERS_REDIRECT_URI")
    client_id = require_env("FYERS_CLIENT_ID")
    secret_key = require_env("FYERS_SECRET_KEY")
    grant_type = os.getenv("FYERS_GRANT_TYPE", "authorization_code")
    response_type = os.getenv("FYERS_RESPONSE_TYPE", "code")
    state = os.getenv("FYERS_STATE", "sample")
    auth_code = os.getenv("FYERS_AUTH_CODE", "").strip()

    app_session = fyersModel.SessionModel(
        client_id=client_id,
        redirect_uri=redirect_uri,
        response_type=response_type,
        state=state,
        secret_key=secret_key,
        grant_type=grant_type,
    )

    if not auth_code:
        login_url = app_session.generate_authcode()
        webbrowser.open(login_url, new=1)
        return {
            "status": "awaiting_auth_code",
            "message": "Login URL opened in browser. Complete login to capture auth code.",
            "login_url": login_url,
        }

    app_session.set_token(auth_code)
    response = app_session.generate_token()
    access_token = response.get("access_token", "")
    if not access_token:
        return {
            "status": "error",
            "message": "Failed to generate access token",
            "response": response,
        }

    upsert_env_var("FYERS_ACCESS_TOKEN", access_token)
    return {
        "status": "ok",
        "message": "Access token generated",
        "access_token": access_token,
        "response": response,
    }


def get_fyers_client() -> fyersModel.FyersModel:
    client_id = require_env("FYERS_CLIENT_ID")
    log_path = os.getenv("FYERS_LOG_PATH", "")
    access_token = os.getenv("FYERS_ACCESS_TOKEN", "").strip()

    if not access_token:
        auth_result = generate_or_open_auth()
        if auth_result.get("status") != "ok":
            raise RuntimeError(json.dumps(auth_result, indent=2))
        access_token = auth_result["access_token"]

    return fyersModel.FyersModel(
        token=access_token,
        is_async=False,
        client_id=client_id,
        log_path=log_path,
    )


def buy(fyers: fyersModel.FyersModel, symbol: str, qty: int, product_type: str = "INTRADAY") -> dict:
    payload = {
        "symbol": symbol,
        "qty": qty,
        "type": 2,
        "side": 1,
        "productType": product_type,
        "limitPrice": 0,
        "stopPrice": 0,
        "validity": "DAY",
        "disclosedQty": 0,
        "offlineOrder": False,
        "isSliceOrder": False,
    }
    return fyers.place_order(payload)


def sell(fyers: fyersModel.FyersModel, symbol: str, qty: int, product_type: str = "INTRADAY") -> dict:
    payload = {
        "symbol": symbol,
        "qty": qty,
        "type": 2,
        "side": -1,
        "productType": product_type,
        "limitPrice": 0,
        "stopPrice": 0,
        "validity": "DAY",
        "disclosedQty": 0,
        "offlineOrder": False,
        "isSliceOrder": False,
    }
    return fyers.place_order(payload)


def positions(fyers: fyersModel.FyersModel) -> dict:
    return fyers.positions()


def _to_float(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _extract_open_positions(response: dict) -> list:
    candidates = []
    for key in ("netPositions", "positionBook", "positions"):
        val = response.get(key)
        if isinstance(val, list):
            candidates.extend(val)

    open_positions = []
    for pos in candidates:
        net_qty = _to_float(pos.get("netQty", pos.get("qty", 0)))
        if net_qty != 0:
            open_positions.append(pos)
    return open_positions


def _close_by_side(fyers: fyersModel.FyersModel, long_side: bool) -> dict:
    pos_response = fyers.positions()
    open_positions = _extract_open_positions(pos_response)

    results = []
    skipped = []

    for pos in open_positions:
        net_qty = _to_float(pos.get("netQty", pos.get("qty", 0)))
        is_match = net_qty > 0 if long_side else net_qty < 0
        if not is_match:
            continue

        position_id = pos.get("id")
        symbol = pos.get("symbol", "")
        if not position_id:
            skipped.append({"symbol": symbol, "reason": "missing position id"})
            continue

        close_resp = fyers.exit_positions({"id": position_id})
        results.append({"id": position_id, "symbol": symbol, "response": close_resp})

    return {
        "closed_count": len(results),
        "skipped_count": len(skipped),
        "closed": results,
        "skipped": skipped,
    }


def buyclose(fyers: fyersModel.FyersModel) -> dict:
    return _close_by_side(fyers, long_side=True)


def sellclose(fyers: fyersModel.FyersModel) -> dict:
    return _close_by_side(fyers, long_side=False)


def closeall(fyers: fyersModel.FyersModel) -> dict:
    return fyers.exit_positions()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fyers auth and trading utility")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("auth", help="Generate login URL or access token")
    subparsers.add_parser("positions", help="Fetch open positions")
    subparsers.add_parser("buyclose", help="Close all long (buy) positions")
    subparsers.add_parser("sellclose", help="Close all short (sell) positions")
    subparsers.add_parser("closeall", help="Close all open positions")

    buy_parser = subparsers.add_parser("buy", help="Place market buy order")
    buy_parser.add_argument("--symbol", required=True, help="Instrument symbol, eg NSE:SBIN-EQ")
    buy_parser.add_argument("--qty", type=int, required=True, help="Order quantity")
    buy_parser.add_argument("--product-type", default="INTRADAY", help="CNC/INTRADAY/MARGIN/CO/BO")

    sell_parser = subparsers.add_parser("sell", help="Place market sell order")
    sell_parser.add_argument("--symbol", required=True, help="Instrument symbol, eg NSE:SBIN-EQ")
    sell_parser.add_argument("--qty", type=int, required=True, help="Order quantity")
    sell_parser.add_argument("--product-type", default="INTRADAY", help="CNC/INTRADAY/MARGIN/CO/BO")

    return parser.parse_args()


def main() -> None:
    load_env_file(ENV_PATH)
    args = parse_args()
    command = args.command or "auth"

    if command == "auth":
        print(json.dumps(generate_or_open_auth(), indent=2))
        return

    fyers = get_fyers_client()

    if command == "positions":
        result = positions(fyers)
    elif command == "buy":
        result = buy(fyers, args.symbol, args.qty, args.product_type)
    elif command == "sell":
        result = sell(fyers, args.symbol, args.qty, args.product_type)
    elif command == "buyclose":
        result = buyclose(fyers)
    elif command == "sellclose":
        result = sellclose(fyers)
    elif command == "closeall":
        result = closeall(fyers)
    else:
        raise ValueError(f"Unsupported command: {command}")

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
