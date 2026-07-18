import json

from agentos_sdk import capability, tool


@tool("parse_json")
class ParseJson:
    @capability("parse")
    async def parse(self, payload: dict, ctx) -> dict:
        raw = payload.get("raw", "{}")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = {"id": "0", "name": "invalid"}
        return {"data": data}
