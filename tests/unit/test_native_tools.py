import pytest
from proxy.models.anthropic import MessagesRequest, Tool
from proxy.translation.request import translate_request

class TestNativeToolTranslation:
    def test_bash_tool_translation(self):
        """Test that native bash tool is translated to OpenAI function"""
        request = MessagesRequest(
            model="claude-3-5-sonnet-20241022",
            messages=[{"role": "user", "content": "Run ls"}],
            tools=[
                Tool(
                    name="bash",
                    type="bash_20241022",
                    description="Run a bash command",
                    # Native tools might not have input_schema, or it might be implicit
                    # But let's assume we want to synthesize one if missing
                )
            ]
        )

        openai_req = translate_request(request)
        
        # Currently this fails (tools list will be empty or None)
        # We want it to contain a tool named "bash"
        assert openai_req.tools is not None
        assert len(openai_req.tools) == 1
        tool = openai_req.tools[0]
        assert tool.function.name == "bash"
        assert "command" in tool.function.parameters.properties
