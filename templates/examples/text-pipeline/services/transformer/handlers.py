from agentos_sdk import ServiceContext, capability, service


@service("transformer")
class Transformer:
    @capability("transform")
    async def transform(self, payload: dict, ctx: ServiceContext) -> dict:
        text = payload.get("text", "")
        upper = await ctx.call("uppercase", "apply", {"text": text})
        rev = await ctx.call("reverse", "apply", {"text": text})
        return {"parts": [upper["text"], rev["text"]]}
