from agentos_sdk import ServiceContext, capability, service


@service("enricher")
class Enricher:
    @capability("enrich")
    async def enrich(self, payload: dict, ctx: ServiceContext) -> dict:
        data = payload.get("data", {})
        rows = [
            {"id": data.get("id", ""), "name": data.get("name", ""), "source": "workbench"},
        ]
        return {"rows": rows, "count": len(rows), "data": data}
