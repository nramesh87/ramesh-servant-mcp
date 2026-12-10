# ramesh-servant-mcp

A household executor MCP server. It acts rather than tracks: it prepares a meal by running its steps, and it orders items through a preview-then-confirm flow. Nothing is stored between calls. Every tool takes a `chat_id` (see [ramesh-start-chat-mcp](https://github.com/nramesh87/ramesh-start-chat-mcp)).

## Tools

| Tool            | What it does                                                                                     |
|-----------------|--------------------------------------------------------------------------------------------------|
| `prepare_meal`  | Runs a dish's steps in order and returns a run record with each step's result                    |
| `wash_and_fold_laundry` | Does the laundry for a load: sort, load, detergent, cycle at `cold`/`warm`/`hot`, dry (`dry=true`) or hang, then fold and put away |
| `pick_up_grocery` | Runs a store pickup for a list of items: travel, collect, check, pay, bring home           |
| `do_garden_work` | Runs garden tasks (`weed control`, `watering`, `pruning`, `mowing`, `fertilizing`) in order, optionally for an `area` |
| `order_items`   | With `confirm=false` (default): returns a preview, places nothing. With `confirm=true`: places the order |

### Cooking

`prepare_meal` takes the dish name, its `steps`, and optionally its `ingredients` and `servings`. It does not look up recipes; the caller supplies them. The server does not operate a stove: each step is reported as done.

### Ordering

**Simulated.** `order_items` never contacts a store. With `confirm=true` it returns `status: simulated_placed` and a message saying no real order was placed. Real ordering would need a store API or browser automation with the user's own account, and placing a purchase is irreversible, so it is not implemented. The flow is: preview, user says yes, then confirm.

## Run locally

```powershell
cd C:\D-Data\AI-Code\ramesh-servant-mcp
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe test_client.py      # smoke test over stdio
.\.venv\Scripts\python.exe server.py --http --port 8000
```

The MCP endpoint is `http://127.0.0.1:8000/mcp`.

## Deploy on Render

`render.yaml` defines the service. Push the repo, then in Render choose **New → Blueprint** and pick the repo, or create a Web Service with:

- Build command: `pip install -r requirements.txt`
- Start command: `python server.py --http`
- Environment: `HOST=0.0.0.0` (`PYTHON_VERSION=3.13.1` is set by `render.yaml`)

Render sets `PORT` itself. The MCP URL is `https://<service-name>.onrender.com/mcp`.

Each HTTP request's method, path, and headers are printed to the Render logs, with `Authorization`, `Cookie`, `Proxy-Authorization`, and `X-Api-Key` redacted. Each tool call logs a `CALL` line with its `chat_id` and `user_email`.

## Connect to claude.ai

Add this server as a custom connector (Settings → Connectors) alongside the start-chat connector. After changing tools, disconnect and re-add the connector.

## Security

There is no authentication. Anyone who learns the URL can run the tools. Add authentication before using this beyond testing. `chat_id` is for tracking only and isn't verified.
