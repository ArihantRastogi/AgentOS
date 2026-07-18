from agentos_sdk import capability, tool


@tool("uppercase")
class Uppercase:
    @capability("apply")
    async def apply(self, payload: dict, ctx) -> dict:
        return {"text": payload.get("text", "").upper()}
