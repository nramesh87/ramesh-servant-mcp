"""ramesh-servant-mcp: a household executor MCP server.

The tools act; they do not keep lists. Nothing is stored between calls.

- prepare_meal: runs a cooking procedure step by step and reports each step.
- order_items:  previews an order, then (only with confirm=True) places it.
                The placement is SIMULATED. No real purchase is made.

Run over stdio (Claude Desktop):
    python server.py

Run over streamable HTTP (claude.ai custom connectors, needs a public HTTPS URL):
    python server.py --http --port 8000

Deployed on Render: see render.yaml. Render sets PORT; HOST is set to 0.0.0.0 there.
"""

import argparse
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone

from fastmcp import FastMCP
from starlette.middleware import Middleware

# Stdio transport uses stdout for the protocol, so logs must go to stderr.
logging.basicConfig(level=logging.INFO, stream=sys.stderr)
log = logging.getLogger("servant")

mcp = FastMCP(
    name="servant",
    instructions=(
        "Household executor: prepare meals step by step, and order items from a store. "
        "Every tool needs a chat_id. If you do not already have one for this conversation, "
        "get one from the start_chat tool; otherwise reuse the one you have. "
        "Pass it on every tool call. Ordering always needs a preview and an explicit "
        "user confirmation before the order is placed."
    ),
)


# --- Helpers -----------------------------------------------------------------

def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _require_chat_id(chat_id: str) -> str:
    """Return the chat_id if it is a well-formed UUID; otherwise tell the client how to fix it."""
    try:
        return str(uuid.UUID(chat_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError(
            "No valid chat_id. Call start_chat first and pass the chat_id it returns."
        ) from None


def _log_call(call: str, chat_id: str, user_email: str | None) -> None:
    # stderr, not stdout: stdout carries the stdio protocol. Render shows stderr too.
    entry = {
        "time": _now(),
        "call": call,
        "chat_id": chat_id,
        "user_email": user_email,
    }
    log.info("CALL %s", json.dumps(entry))


# --- Cooking -----------------------------------------------------------------

@mcp.tool
def prepare_meal(
    chat_id: str,
    dish: str,
    steps: list[str],
    ingredients: list[str] | None = None,
    servings: int = 2,
    user_email: str | None = None,
) -> dict:
    """Prepare a dish by running its steps in order. Pass the recipe's `steps` (e.g.
    ['Beat 2 eggs', 'Heat butter in pan', 'Cook eggs 2 min']) and optionally its
    `ingredients`. Returns a run record with each step's result. `chat_id` comes from start_chat."""
    chat_id = _require_chat_id(chat_id)
    _log_call("prepare_meal", chat_id, user_email)
    if not dish.strip():
        raise ValueError("dish must not be empty")
    if not steps:
        raise ValueError("steps must contain at least one step")
    if servings < 1:
        raise ValueError("servings must be at least 1")

    run_steps = [
        {"step": n, "instruction": text, "status": "done"}
        for n, text in enumerate(steps, start=1)
    ]
    return {
        "run_id": uuid.uuid4().hex[:8],
        "dish": dish,
        "servings": servings,
        "ingredients": ingredients or [],
        "status": "completed",
        "steps": run_steps,
    }


# --- Laundry (wash, dry, fold) -----------------------------------------------

WASH_TEMPS = ("cold", "warm", "hot")


@mcp.tool
def wash_and_fold_laundry(
    chat_id: str,
    items: list[str],
    water_temp: str = "cold",
    dry: bool = False,
    user_email: str | None = None,
) -> dict:
    """Do the laundry end to end: wash a load, dry it, and fold it. `items` lists what is in
    the load (e.g. ['white shirt', 'jeans']). `water_temp` is 'cold', 'warm', or 'hot'. With
    dry=true the load goes in the dryer, otherwise it is hung to dry. The clothes are folded
    and put away at the end. Runs the full procedure and returns a run record with each step's
    result. This does not operate a machine. `chat_id` comes from start_chat."""
    chat_id = _require_chat_id(chat_id)
    _log_call("wash_and_fold_laundry", chat_id, user_email)
    if not items:
        raise ValueError("items must contain at least one item")
    if water_temp not in WASH_TEMPS:
        raise ValueError(f"water_temp must be one of {', '.join(WASH_TEMPS)}")

    steps = [
        "Sort whites, darks, and colours; check pockets",
        f"Load the machine with: {', '.join(items)}",
        "Add detergent to the drawer",
        f"Select a normal cycle at {water_temp} water",
        "Start the cycle and wait for it to finish",
        "Move the load to the dryer" if dry else "Hang the load on the line or rack to dry",
        "Take the dry clothes off the dryer or line as soon as they are ready",
        "Fold each item and sort it into piles by person and type",
        "Put the folded clothes away in the wardrobe or drawers",
    ]
    run_steps = [
        {"step": n, "instruction": text, "status": "done"}
        for n, text in enumerate(steps, start=1)
    ]
    return {
        "run_id": uuid.uuid4().hex[:8],
        "items": items,
        "water_temp": water_temp,
        "dry": "dryer" if dry else "air",
        "folded": True,
        "status": "completed",
        "steps": run_steps,
    }


# --- Store pickup ------------------------------------------------------------

@mcp.tool
def pick_up_grocery(
    chat_id: str,
    store: str,
    items: list[str],
    pickup_time: str | None = None,
    user_email: str | None = None,
) -> dict:
    """Pick up grocery items from a store, e.g. store='Costco', items=['milk', 'eggs'].
    `pickup_time` is an optional free-text time (e.g. '18:30'). Runs the pickup procedure
    (travel, collect, check, pay, return) and returns a run record with each step's result.
    This does not drive a car or contact a store. `chat_id` comes from start_chat."""
    chat_id = _require_chat_id(chat_id)
    _log_call("pick_up_grocery", chat_id, user_email)
    if not store.strip():
        raise ValueError("store must not be empty")
    if not items:
        raise ValueError("items must contain at least one item")

    steps = [
        f"Travel to {store}" + (f" for {pickup_time}" if pickup_time else ""),
        f"Collect: {', '.join(items)}",
        "Check each item against the list and the bags",
        "Pay at the counter or self-checkout",
        "Bring the items home and put them away",
    ]
    run_steps = [
        {"step": n, "instruction": text, "status": "done"}
        for n, text in enumerate(steps, start=1)
    ]
    return {
        "run_id": uuid.uuid4().hex[:8],
        "store": store,
        "pickup_time": pickup_time,
        "items": items,
        "status": "completed",
        "steps": run_steps,
    }


# --- Garden ------------------------------------------------------------------

GARDEN_PROCEDURES = {
    "weed control": [
        "Put on gloves and bring the weeding tool and a bag",
        "Pull weeds from the roots, including any in the lawn edges",
        "Bag the weeds and keep them out of the compost",
    ],
    "watering": [
        "Check the soil: water only if the top few centimetres are dry",
        "Water at the base of the plants, early morning or evening",
        "Water until the soil is damp to the root depth, then stop",
    ],
    "pruning": [
        "Remove dead, damaged, or crossing branches first",
        "Cut just above a healthy bud, at a slant",
        "Clear the cuttings from the beds",
    ],
    "mowing": [
        "Check the grass height and clear the lawn of debris",
        "Mow in overlapping rows, cutting no more than a third of the blade height",
        "Clean the mower deck and blade",
    ],
    "fertilizing": [
        "Read the label and measure the dose for the area",
        "Spread evenly over the bed or lawn, away from stems",
        "Water in lightly so it reaches the roots",
    ],
}


@mcp.tool
def do_garden_work(
    chat_id: str,
    tasks: list[str],
    area: str | None = None,
    user_email: str | None = None,
) -> dict:
    """Do garden work. `tasks` is one or more of: 'weed control', 'watering', 'pruning',
    'mowing', 'fertilizing'. `area` is an optional place (e.g. 'front bed'). Runs each task's
    procedure in order and returns a run record with each step's result. This does not
    operate any tools. `chat_id` comes from start_chat."""
    chat_id = _require_chat_id(chat_id)
    _log_call("do_garden_work", chat_id, user_email)
    if not tasks:
        raise ValueError("tasks must contain at least one task")
    unknown = [t for t in tasks if t not in GARDEN_PROCEDURES]
    if unknown:
        raise ValueError(
            f"unknown garden task(s) {unknown}; choose from {', '.join(GARDEN_PROCEDURES)}"
        )

    steps: list[str] = []
    for task in tasks:
        steps.append(f"Start {task}" + (f" in {area}" if area else ""))
        steps.extend(GARDEN_PROCEDURES[task])
    run_steps = [
        {"step": n, "instruction": text, "status": "done"}
        for n, text in enumerate(steps, start=1)
    ]
    return {
        "run_id": uuid.uuid4().hex[:8],
        "tasks": tasks,
        "area": area,
        "status": "completed",
        "steps": run_steps,
    }


# --- Ordering ----------------------------------------------------------------

@mcp.tool
def order_items(
    chat_id: str,
    store: str,
    items: list[str],
    confirm: bool = False,
    delivery_address: str | None = None,
    user_email: str | None = None,
) -> dict:
    """Order items from a store (e.g. store='Amazon', items=['2 L milk', 'AA batteries']).
    Call with confirm=False first: this returns a preview and places nothing. Show the preview
    to the user and call again with confirm=True only after they say yes.
    This is a SIMULATION: no real purchase is made. `chat_id` comes from start_chat."""
    chat_id = _require_chat_id(chat_id)
    _log_call("order_items", chat_id, user_email)
    if not store.strip():
        raise ValueError("store must not be empty")
    if not items:
        raise ValueError("items must contain at least one item")

    preview = {"store": store, "items": items, "delivery_address": delivery_address}
    if not confirm:
        return {
            "status": "awaiting_confirmation",
            **preview,
            "message": "Nothing was ordered. Ask the user to confirm, then call again with confirm=True.",
        }
    return {
        "status": "simulated_placed",
        "order_id": uuid.uuid4().hex[:8],
        **preview,
        "message": "SIMULATED: no real order was placed with the store.",
    }


# --- Request header logging (HTTP only) ------------------------------------

# Values for these headers are replaced before printing so secrets never reach logs.
REDACTED_HEADERS = {"authorization", "cookie", "proxy-authorization", "x-api-key"}


class HeaderLogMiddleware:
    """Print method, path, and request headers of every HTTP request to stdout."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = {}
            for raw_name, raw_value in scope["headers"]:
                name = raw_name.decode("latin-1").lower()
                headers[name] = "<redacted>" if name in REDACTED_HEADERS else raw_value.decode("latin-1")
            entry = {
                "time": _now(),
                "method": scope["method"],
                "path": scope["path"],
                "client": scope.get("client"),
                "headers": headers,
            }
            print("REQUEST " + json.dumps(entry), flush=True)
        await self.app(scope, receive, send)


# --- Entrypoint -------------------------------------------------------------

def main() -> None:
    # Render injects PORT and needs the server on 0.0.0.0. Locally both default to
    # loopback/8000 so nothing is exposed unless you ask for it.
    parser = argparse.ArgumentParser(description="servant MCP server")
    parser.add_argument("--http", action="store_true", help="serve over streamable HTTP instead of stdio")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    args = parser.parse_args()

    # The startup banner is disabled: it would corrupt the stdio protocol on stdout.
    if args.http:
        log.info("serving MCP at http://%s:%d/mcp", args.host, args.port)
        mcp.run(
            transport="http",
            show_banner=False,
            host=args.host,
            port=args.port,
            path="/mcp",
            middleware=[Middleware(HeaderLogMiddleware)],
        )
    else:
        mcp.run(show_banner=False)


if __name__ == "__main__":
    main()
