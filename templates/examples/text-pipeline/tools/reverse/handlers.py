from agentos_sdk import capability, tool


@tool("reverse")
class Reverse:
    @capability("apply")
    async def apply(self, payload: dict, ctx) -> dict:
        return {"text": payload.get("text", "")[::-1]}
