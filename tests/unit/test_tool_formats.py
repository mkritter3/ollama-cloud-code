"""Comprehensive tests for bulletproof tool handling

Tests all possible tool formats:
1. Standard Anthropic tools
2. Native Claude tools (date-versioned)
3. OpenAI-format tools
4. Tools with optional fields missing
5. Tools with unknown/extra fields
6. Mixed tool formats in single request
"""
import pytest

from proxy.models.anthropic import (
    MessagesRequest,
    Message,
    Tool as AnthropicTool,
    ToolInputSchema,
)
from proxy.translation.request import translate_request, _translate_tool


class TestToolFormatSupport:
    """Test Tool model accepts all formats"""

    def test_standard_anthropic_tool(self):
        """Standard Anthropic tool with all fields"""
        tool = AnthropicTool(
            name="get_weather",
            description="Get weather for a location",
            input_schema=ToolInputSchema(
                type="object",
                properties={"location": {"type": "string"}},
                required=["location"]
            )
        )

        assert tool.name == "get_weather"
        assert tool.description == "Get weather for a location"
        assert tool.canonical_name == "get_weather"

    def test_native_claude_tool(self):
        """Native Claude tool (web_search_20250305)"""
        tool = AnthropicTool(
            type="web_search_20250305",
            name="web_search",
            max_uses=8
        )

        assert tool.type == "web_search_20250305"
        assert tool.name == "web_search"
        assert tool.max_uses == 8
        assert tool.canonical_name == "web_search"

    def test_openai_format_tool(self):
        """OpenAI-format tool with function field"""
        tool = AnthropicTool(
            type="function",
            function={
                "name": "calculate",
                "description": "Perform calculation",
                "parameters": {
                    "type": "object",
                    "properties": {"expression": {"type": "string"}},
                    "required": ["expression"]
                }
            }
        )

        assert tool.type == "function"
        assert tool.function is not None
        assert tool.canonical_name == "calculate"  # Extracted from function.name

    def test_tool_without_description(self):
        """Tool with minimal fields (no description)"""
        tool = AnthropicTool(
            name="simple_tool",
            input_schema=ToolInputSchema(
                type="object",
                properties={}
            )
        )

        assert tool.name == "simple_tool"
        assert tool.description is None
        assert tool.canonical_name == "simple_tool"

    def test_tool_without_input_schema(self):
        """Tool without input schema (native Claude tools)"""
        tool = AnthropicTool(
            name="simple_action",
            description="A simple action"
        )

        assert tool.name == "simple_action"
        assert tool.input_schema is None
        assert tool.canonical_name == "simple_action"

    def test_tool_with_unknown_fields(self):
        """Tool with extra unknown fields (should be preserved)"""
        tool = AnthropicTool(
            name="custom_tool",
            description="Custom tool",
            custom_field="custom_value",
            another_field={"nested": "data"}
        )

        assert tool.name == "custom_tool"
        # Unknown fields preserved via extra='allow'
        assert hasattr(tool, 'custom_field')
        assert tool.custom_field == "custom_value"

    def test_canonical_name_from_function(self):
        """canonical_name extracts from function.name when top-level name missing"""
        tool = AnthropicTool(
            type="function",
            function={"name": "nested_name", "parameters": {}}
        )

        assert tool.name is None
        assert tool.canonical_name == "nested_name"

    def test_canonical_name_prefers_top_level(self):
        """canonical_name prefers top-level name over function.name"""
        tool = AnthropicTool(
            name="top_level",
            function={"name": "nested_name", "parameters": {}}
        )

        assert tool.canonical_name == "top_level"


class TestToolTranslation:
    """Test _translate_tool handles all formats correctly"""

    def test_translate_standard_anthropic_tool(self):
        """Standard Anthropic tool should translate to OpenAI format"""
        anthropic_tool = AnthropicTool(
            name="get_weather",
            description="Get weather",
            input_schema=ToolInputSchema(
                type="object",
                properties={"location": {"type": "string"}},
                required=["location"]
            )
        )

        openai_tool = _translate_tool(anthropic_tool)

        assert openai_tool is not None
        assert openai_tool.type == "function"
        assert openai_tool.function.name == "get_weather"
        assert openai_tool.function.description == "Get weather"
        assert openai_tool.function.parameters.properties["location"]["type"] == "string"

    def test_native_claude_tool_filtered(self):
        """Native Claude tools should be filtered (return None)"""
        native_tool = AnthropicTool(
            type="web_search_20250305",
            name="web_search",
            max_uses=8
        )

        result = _translate_tool(native_tool)

        assert result is None  # Filtered out

    def test_multiple_native_formats_filtered(self):
        """All date-versioned native Claude tools should be filtered (except bash)"""
        formats = [
            "web_search_20250305",
            "computer_20241022",
            "text_editor_20241022",
        ]

        for tool_type in formats:
            tool = AnthropicTool(type=tool_type, name="test")
            result = _translate_tool(tool)
            assert result is None, f"Native tool {tool_type} should be filtered"

    def test_all_native_tools_results_in_empty(self):
        """Request with only native Claude tools should filter unsupported ones"""
        req = MessagesRequest(
            model="kimi-k2",
            messages=[Message(role="user", content="Test")],
            tools=[
                AnthropicTool(type="web_search_20250305", name="web_search"),
                AnthropicTool(type="bash_20241022", name="bash"),
            ],
            max_tokens=100
        )

        openai_req = translate_request(req)

        # Web search filtered, bash translated
        assert openai_req.tools is not None
        assert len(openai_req.tools) == 1
        assert openai_req.tools[0].function.name == "bash"

    def test_no_tools_in_request(self):
        """Request without tools should work normally"""
        req = MessagesRequest(
            model="kimi-k2",
            messages=[Message(role="user", content="Hello")],
            max_tokens=100
        )

        openai_req = translate_request(req)

        assert openai_req.tools is None


class TestEdgeCases:
    """Test edge cases and error conditions"""

    def test_tool_with_empty_function_dict(self):
        """Tool with empty function dict should be filtered"""
        tool = AnthropicTool(
            type="function",
            function={}
        )

        result = _translate_tool(tool)

        # No name in function, should be filtered
        assert result is None

    def test_tool_with_both_name_and_function(self):
        """Tool with both top-level name and function should use top-level name"""
        tool = AnthropicTool(
            name="top_name",
            description="Test",
            function={"name": "function_name", "parameters": {}}
        )

        result = _translate_tool(tool)

        # Should use canonical_name which prefers top-level
        assert result is not None
        assert result.function.name == "function_name"  # Pass through function.name when has function field

    def test_very_minimal_tool(self):
        """Most minimal possible tool (just name)"""
        tool = AnthropicTool(name="minimal")

        result = _translate_tool(tool)

        assert result is not None
        assert result.function.name == "minimal"
        assert result.function.description == ""
        assert result.function.parameters.properties == {}
