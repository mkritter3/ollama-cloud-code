"""Unit tests for Anthropic ↔ OpenAI translation functions"""
import json
import pytest

from proxy.models.anthropic import (
    MessagesRequest,
    Message,
    TextContent,
    ToolUseContent,
    Tool as AnthropicTool,
    ToolInputSchema,
)
from proxy.models.openai import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatCompletionChoice,
    ChatCompletionMessage,
    CompletionUsage,
    ToolCall,
    FunctionCall,
)
from proxy.translation.request import translate_request
from proxy.translation.response import translate_response


class TestRequestTranslation:
    """Test Anthropic → OpenAI request translation"""

    def test_simple_text_message(self):
        """Test simple user message translation"""
        anthropic_req = MessagesRequest(
            model="kimi-k2-thinking",
            messages=[
                Message(role="user", content="Hello, world!")
            ],
            max_tokens=1024
        )

        openai_req = translate_request(anthropic_req)

        assert openai_req.model == "kimi-k2-thinking"
        assert len(openai_req.messages) == 1
        assert openai_req.messages[0].role == "user"
        assert openai_req.messages[0].content == "Hello, world!"
        assert openai_req.max_tokens == 1024

    def test_system_prompt_translation(self):
        """Test system prompt moves from root to first message"""
        anthropic_req = MessagesRequest(
            model="kimi-k2",
            messages=[
                Message(role="user", content="What is 2+2?")
            ],
            system="You are a helpful math tutor.",
            max_tokens=512
        )

        openai_req = translate_request(anthropic_req)

        # System message should be first
        assert len(openai_req.messages) == 2
        assert openai_req.messages[0].role == "system"
        assert openai_req.messages[0].content == "You are a helpful math tutor."
        assert openai_req.messages[1].role == "user"
        assert openai_req.messages[1].content == "What is 2+2?"

    def test_multi_turn_conversation(self):
        """Test multi-turn conversation translation"""
        anthropic_req = MessagesRequest(
            model="gemini-3-pro",
            messages=[
                Message(role="user", content="Hi!"),
                Message(role="assistant", content="Hello! How can I help?"),
                Message(role="user", content="Tell me a joke."),
            ],
            max_tokens=256
        )

        openai_req = translate_request(anthropic_req)

        assert len(openai_req.messages) == 3
        assert openai_req.messages[0].role == "user"
        assert openai_req.messages[1].role == "assistant"
        assert openai_req.messages[2].role == "user"

    def test_tool_definition_translation(self):
        """Test tool definitions are translated correctly"""
        anthropic_req = MessagesRequest(
            model="kimi-k2",
            messages=[
                Message(role="user", content="What's the weather?")
            ],
            tools=[
                AnthropicTool(
                    name="get_weather",
                    description="Get current weather for a location",
                    input_schema=ToolInputSchema(
                        type="object",
                        properties={
                            "location": {
                                "type": "string",
                                "description": "City name"
                            },
                            "units": {
                                "type": "string",
                                "enum": ["celsius", "fahrenheit"]
                            }
                        },
                        required=["location"]
                    )
                )
            ],
            max_tokens=512
        )

        openai_req = translate_request(anthropic_req)

        assert openai_req.tools is not None
        assert len(openai_req.tools) == 1

        tool = openai_req.tools[0]
        assert tool.type == "function"
        assert tool.function.name == "get_weather"
        assert tool.function.description == "Get current weather for a location"
        assert tool.function.parameters.type == "object"
        assert "location" in tool.function.parameters.properties
        assert "units" in tool.function.parameters.properties
        assert tool.function.parameters.required == ["location"]

    def test_content_blocks_translation(self):
        """Test content blocks (text) are translated"""
        anthropic_req = MessagesRequest(
            model="kimi-k2",
            messages=[
                Message(
                    role="user",
                    content=[
                        TextContent(type="text", text="Hello"),
                        TextContent(type="text", text=" world"),
                    ]
                )
            ],
            max_tokens=128
        )

        openai_req = translate_request(anthropic_req)

        # Multiple text blocks should be concatenated
        assert openai_req.messages[0].content == "Hello world"

    def test_optional_parameters(self):
        """Test optional parameters are passed through"""
        anthropic_req = MessagesRequest(
            model="deepseek-v3",
            messages=[Message(role="user", content="Hi")],
            max_tokens=2048,
            temperature=0.7,
            top_p=0.9,
            stop_sequences=["END", "STOP"]
        )

        openai_req = translate_request(anthropic_req)

        assert openai_req.temperature == 0.7
        assert openai_req.top_p == 0.9
        assert openai_req.stop == ["END", "STOP"]
        assert openai_req.stream is False


class TestResponseTranslation:
    """Test OpenAI → Anthropic response translation"""

    def test_simple_text_response(self):
        """Test simple assistant text response"""
        openai_resp = ChatCompletionResponse(
            id="chatcmpl-123",
            object="chat.completion",
            created=1234567890,
            model="kimi-k2-thinking",
            choices=[
                ChatCompletionChoice(
                    index=0,
                    message=ChatCompletionMessage(
                        role="assistant",
                        content="Hello! How can I help you today?"
                    ),
                    finish_reason="stop"
                )
            ],
            usage=CompletionUsage(
                prompt_tokens=10,
                completion_tokens=8,
                total_tokens=18
            )
        )

        anthropic_resp = translate_response(openai_resp)

        assert anthropic_resp.type == "message"
        assert anthropic_resp.role == "assistant"
        assert anthropic_resp.model == "kimi-k2-thinking"
        assert len(anthropic_resp.content) == 1
        assert anthropic_resp.content[0].type == "text"
        assert anthropic_resp.content[0].text == "Hello! How can I help you today?"
        assert anthropic_resp.stop_reason == "end_turn"
        assert anthropic_resp.usage.input_tokens == 10
        assert anthropic_resp.usage.output_tokens == 8

    def test_stop_reason_mapping(self):
        """Test finish_reason → stop_reason mapping"""
        test_cases = [
            ("stop", "end_turn"),
            ("length", "max_tokens"),
            ("tool_calls", "tool_use"),
            ("content_filter", "stop_sequence"),
        ]

        for openai_reason, expected_anthropic_reason in test_cases:
            openai_resp = ChatCompletionResponse(
                id="chatcmpl-test",
                object="chat.completion",
                created=1234567890,
                model="test-model",
                choices=[
                    ChatCompletionChoice(
                        index=0,
                        message=ChatCompletionMessage(
                            role="assistant",
                            content="Test response"
                        ),
                        finish_reason=openai_reason
                    )
                ],
                usage=CompletionUsage(
                    prompt_tokens=5,
                    completion_tokens=5,
                    total_tokens=10
                )
            )

            anthropic_resp = translate_response(openai_resp)
            assert anthropic_resp.stop_reason == expected_anthropic_reason

    def test_tool_call_translation(self):
        """Test tool calls are translated to tool_use blocks"""
        openai_resp = ChatCompletionResponse(
            id="chatcmpl-456",
            object="chat.completion",
            created=1234567890,
            model="kimi-k2",
            choices=[
                ChatCompletionChoice(
                    index=0,
                    message=ChatCompletionMessage(
                        role="assistant",
                        content=None,  # No text when making tool calls
                        tool_calls=[
                            ToolCall(
                                id="call_abc123",
                                type="function",
                                function=FunctionCall(
                                    name="get_weather",
                                    arguments='{"location": "San Francisco", "units": "celsius"}'
                                )
                            )
                        ]
                    ),
                    finish_reason="tool_calls"
                )
            ],
            usage=CompletionUsage(
                prompt_tokens=50,
                completion_tokens=20,
                total_tokens=70
            )
        )

        anthropic_resp = translate_response(openai_resp)

        assert len(anthropic_resp.content) == 1
        tool_use = anthropic_resp.content[0]
        assert tool_use.type == "tool_use"
        assert tool_use.id == "call_abc123"
        assert tool_use.name == "get_weather"
        assert tool_use.input == {
            "location": "San Francisco",
            "units": "celsius"
        }
        assert anthropic_resp.stop_reason == "tool_use"

    def test_text_and_tool_calls(self):
        """Test response with both text and tool calls"""
        openai_resp = ChatCompletionResponse(
            id="chatcmpl-789",
            object="chat.completion",
            created=1234567890,
            model="kimi-k2",
            choices=[
                ChatCompletionChoice(
                    index=0,
                    message=ChatCompletionMessage(
                        role="assistant",
                        content="Let me check the weather for you.",
                        tool_calls=[
                            ToolCall(
                                id="call_xyz789",
                                type="function",
                                function=FunctionCall(
                                    name="get_weather",
                                    arguments='{"location": "Tokyo"}'
                                )
                            )
                        ]
                    ),
                    finish_reason="tool_calls"
                )
            ],
            usage=CompletionUsage(
                prompt_tokens=30,
                completion_tokens=25,
                total_tokens=55
            )
        )

        anthropic_resp = translate_response(openai_resp)

        # Should have both text and tool_use content blocks
        assert len(anthropic_resp.content) == 2
        assert anthropic_resp.content[0].type == "text"
        assert anthropic_resp.content[0].text == "Let me check the weather for you."
        assert anthropic_resp.content[1].type == "tool_use"
        assert anthropic_resp.content[1].name == "get_weather"

    def test_malformed_tool_arguments(self):
        """Test handling of malformed JSON in tool call arguments"""
        openai_resp = ChatCompletionResponse(
            id="chatcmpl-error",
            object="chat.completion",
            created=1234567890,
            model="test-model",
            choices=[
                ChatCompletionChoice(
                    index=0,
                    message=ChatCompletionMessage(
                        role="assistant",
                        tool_calls=[
                            ToolCall(
                                id="call_bad",
                                type="function",
                                function=FunctionCall(
                                    name="bad_tool",
                                    arguments="{invalid json"  # Malformed
                                )
                            )
                        ]
                    ),
                    finish_reason="tool_calls"
                )
            ],
            usage=CompletionUsage(
                prompt_tokens=10,
                completion_tokens=5,
                total_tokens=15
            )
        )

        anthropic_resp = translate_response(openai_resp)

        # Should fallback to empty dict on JSON parse error
        tool_use = anthropic_resp.content[0]
        assert tool_use.input == {}

    def test_message_id_format(self):
        """Test Anthropic message ID format (msg_<24-char-hex>)"""
        openai_resp = ChatCompletionResponse(
            id="chatcmpl-123",
            object="chat.completion",
            created=1234567890,
            model="test-model",
            choices=[
                ChatCompletionChoice(
                    index=0,
                    message=ChatCompletionMessage(
                        role="assistant",
                        content="Test"
                    ),
                    finish_reason="stop"
                )
            ],
            usage=CompletionUsage(
                prompt_tokens=5,
                completion_tokens=1,
                total_tokens=6
            )
        )

        anthropic_resp = translate_response(openai_resp)

        # Check ID format
        assert anthropic_resp.id.startswith("msg_")
        assert len(anthropic_resp.id) == 28  # "msg_" (4) + 24 hex chars
        # Verify it's valid hex
        assert all(c in "0123456789abcdef" for c in anthropic_resp.id[4:])


class TestRoundTripTranslation:
    """Test round-trip translation consistency"""

    def test_simple_conversation_roundtrip(self):
        """Test that simple conversations can round-trip"""
        # Create Anthropic request
        anthropic_req = MessagesRequest(
            model="test-model",
            messages=[
                Message(role="user", content="Hello")
            ],
            max_tokens=100,
            temperature=0.5
        )

        # Translate to OpenAI
        openai_req = translate_request(anthropic_req)

        # Verify key fields preserved
        assert openai_req.model == anthropic_req.model
        assert openai_req.max_tokens == anthropic_req.max_tokens
        assert openai_req.temperature == anthropic_req.temperature

    def test_tool_definition_roundtrip(self):
        """Test tool definitions preserve structure in round-trip"""
        tool_schema = {
            "location": {"type": "string"},
            "units": {"type": "string", "enum": ["C", "F"]}
        }

        anthropic_req = MessagesRequest(
            model="test-model",
            messages=[Message(role="user", content="Weather?")],
            tools=[
                AnthropicTool(
                    name="get_weather",
                    description="Get weather",
                    input_schema=ToolInputSchema(
                        type="object",
                        properties=tool_schema,
                        required=["location"]
                    )
                )
            ],
            max_tokens=100
        )

        openai_req = translate_request(anthropic_req)

        # Verify tool structure preserved
        assert len(openai_req.tools) == 1
        assert openai_req.tools[0].function.name == "get_weather"
        assert openai_req.tools[0].function.parameters.properties == tool_schema
        assert openai_req.tools[0].function.parameters.required == ["location"]
