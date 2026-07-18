from agentos_sdk import capability, service


@service("aggregator")
class Aggregator:
    @capability("combine")
    async def combine(self, payload: dict, ctx) -> dict:
        parts = payload.get("parts", [])
        return {"result": " | ".join(str(p) for p in parts)}
