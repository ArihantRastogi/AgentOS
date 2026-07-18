from agentos_sdk import ServiceContext, capability, orchestrator


@orchestrator("main")
class MainOrchestrator:
    @capability("process")
    async def process(self, payload: dict, ctx: ServiceContext) -> dict:
        text = payload.get("text", "")
        transformed = await ctx.call("transformer", "transform", {"text": text})
        combined = await ctx.call("aggregator", "combine", {"parts": transformed["parts"]})
        return {"result": combined["result"], "pipeline": "text-pipeline"}
