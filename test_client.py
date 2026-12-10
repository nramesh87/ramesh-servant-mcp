"""Smoke test: start server.py over stdio and exercise each executor tool.

    python test_client.py
"""

import asyncio
import os
import sys
import uuid
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

SERVER = Path(__file__).parent / "server.py"


async def call(client: Client, tool: str, **args):
    return (await client.call_tool(tool, args)).data


async def main() -> None:
    transport = StdioTransport(
        command=sys.executable,
        args=[str(SERVER)],
        env={**os.environ},
    )
    async with Client(transport) as client:
        tools = sorted(t.name for t in await client.list_tools())
        print("tools:", tools)
        assert tools == ["do_garden_work", "order_items", "pick_up_grocery", "prepare_meal", "wash_and_fold_laundry"], tools

        # A missing or malformed chat_id must be rejected.
        try:
            await client.call_tool("prepare_meal", {"dish": "Eggs", "steps": ["Crack eggs"]})
            raise SystemExit("FAIL: call without chat_id was accepted")
        except SystemExit:
            raise
        except Exception:
            print("rejected call without chat_id: ok")

        chat = str(uuid.uuid4())

        # Cooking: every step runs and is reported in order.
        run = await call(
            client, "prepare_meal", chat_id=chat, dish="Omelette",
            steps=["Beat eggs", "Cook in butter"], ingredients=["eggs", "butter"],
        )
        assert run["status"] == "completed", run
        assert [s["instruction"] for s in run["steps"]] == ["Beat eggs", "Cook in butter"], run
        assert all(s["status"] == "done" for s in run["steps"]), run
        print("prepare_meal: ok")

        # Cooking with no steps is rejected.
        try:
            await call(client, "prepare_meal", chat_id=chat, dish="Nothing", steps=[])
            raise SystemExit("FAIL: empty steps were accepted")
        except SystemExit:
            raise
        except Exception:
            print("prepare_meal with no steps is rejected: ok")

        # Laundry: the procedure runs, the drying step follows the dry flag, and folding always follows.
        wash = await call(client, "wash_and_fold_laundry", chat_id=chat, items=["white shirt", "jeans"], water_temp="warm", dry=True)
        assert wash["status"] == "completed" and wash["dry"] == "dryer", wash
        assert "white shirt, jeans" in wash["steps"][1]["instruction"], wash
        assert wash["steps"][5]["instruction"] == "Move the load to the dryer", wash
        assert any("Fold" in s["instruction"] for s in wash["steps"]), wash
        assert wash["steps"][-1]["instruction"].startswith("Put the folded clothes away"), wash
        air = await call(client, "wash_and_fold_laundry", chat_id=chat, items=["socks"])
        assert air["dry"] == "air" and air["steps"][5]["instruction"].startswith("Hang"), air
        try:
            await call(client, "wash_and_fold_laundry", chat_id=chat, items=["socks"], water_temp="boiling")
            raise SystemExit("FAIL: invalid water_temp was accepted")
        except SystemExit:
            raise
        except Exception:
            print("wash_and_fold_laundry with bad water_temp is rejected: ok")
        print("wash_and_fold_laundry: ok")

        # Grocery pickup: the run lists the store and the items, and rejects an empty request.
        pickup = await call(client, "pick_up_grocery", chat_id=chat, store="Costco", items=["milk", "eggs"], pickup_time="18:30")
        assert pickup["status"] == "completed" and pickup["store"] == "Costco", pickup
        assert "18:30" in pickup["steps"][0]["instruction"], pickup
        assert "milk, eggs" in pickup["steps"][1]["instruction"], pickup
        try:
            await call(client, "pick_up_grocery", chat_id=chat, store="Costco", items=[])
            raise SystemExit("FAIL: empty pickup items were accepted")
        except SystemExit:
            raise
        except Exception:
            print("pick_up_grocery with no items is rejected: ok")
        print("pick_up_grocery: ok")

        # Garden: each task's steps run in order, and unknown tasks are rejected.
        garden = await call(client, "do_garden_work", chat_id=chat, tasks=["weed control", "watering"], area="front bed")
        assert garden["status"] == "completed", garden
        assert garden["steps"][0]["instruction"] == "Start weed control in front bed", garden
        assert any("Start watering" in s["instruction"] for s in garden["steps"]), garden
        try:
            await call(client, "do_garden_work", chat_id=chat, tasks=["sunbathing"])
            raise SystemExit("FAIL: unknown garden task was accepted")
        except SystemExit:
            raise
        except Exception:
            print("do_garden_work with unknown task is rejected: ok")
        print("do_garden_work: ok")

        # Ordering: without confirm, nothing is placed.
        preview = await call(client, "order_items", chat_id=chat, store="Amazon", items=["AA batteries"])
        assert preview["status"] == "awaiting_confirmation", preview
        assert "order_id" not in preview, preview
        print("order_items preview places nothing: ok")

        # Ordering: with confirm, the simulated order is placed and says so.
        placed = await call(
            client, "order_items", chat_id=chat, store="Amazon",
            items=["AA batteries"], confirm=True,
        )
        assert placed["status"] == "simulated_placed" and placed["order_id"], placed
        assert "SIMULATED" in placed["message"], placed
        print("order_items confirmed (simulated): ok")

    print("all checks passed")


if __name__ == "__main__":
    asyncio.run(main())
