from agentos_sdk import ServiceContext, capability, service


@service("validator")
class Validator:
    @capability("validate")
    async def validate(self, payload: dict, ctx: ServiceContext) -> dict:
        data = payload.get("data", {})
        required = {"id", "name"}
        valid = required.issubset(data.keys())
        return {"valid": valid, "data": data}
