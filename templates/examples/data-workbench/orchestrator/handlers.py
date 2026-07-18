from agentos_sdk import ServiceContext, capability, orchestrator


@orchestrator("coordinator")
class Coordinator:
    @capability("run")
    async def run(self, payload: dict, ctx: ServiceContext) -> dict:
        raw = payload.get("raw", "{}")
        parsed = await ctx.call("parse_json", "parse", {"raw": raw})
        validated = await ctx.call("validator", "validate", {"data": parsed["data"]})
        enriched = await ctx.call("enricher", "enrich", {"data": validated["data"]})
        csv_out = await ctx.call("format_csv", "to_csv", {"rows": enriched["rows"]})
        return {
            "valid": validated["valid"],
            "csv": csv_out["csv"],
            "record_count": enriched["count"],
        }
