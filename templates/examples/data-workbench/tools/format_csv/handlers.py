from agentos_sdk import capability, tool


@tool("format_csv")
class FormatCsv:
    @capability("to_csv")
    async def to_csv(self, payload: dict, ctx) -> dict:
        rows = payload.get("rows", [])
        if not rows:
            return {"csv": ""}
        headers = list(rows[0].keys())
        lines = [",".join(headers)]
        for row in rows:
            lines.append(",".join(str(row.get(h, "")) for h in headers))
        return {"csv": "\n".join(lines)}
