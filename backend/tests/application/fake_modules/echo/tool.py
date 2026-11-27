from pydantic import BaseModel, ConfigDict, Field

from app.application.tools import Risk, ToolContext, ToolError


class EchoInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)


class EchoOutput(BaseModel):
    text: str


class EchoTool:
    name: str = "echo"
    version: str = "1.0.0"
    description: str = "Repeat the text back."
    input_model: type[EchoInput] = EchoInput
    output_model: type[EchoOutput] = EchoOutput
    risk: Risk = "read"

    async def run(self, ctx: ToolContext, data: EchoInput) -> EchoOutput:
        if data.text == "unavailable":
            raise ToolError("data not available")
        if data.text == "crash":
            raise RuntimeError("bug in tool")
        return EchoOutput(text=data.text)


TOOL = EchoTool()
