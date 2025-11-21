"""Translate OpenAI Chat Completions responses to Anthropic Messages format"""
import json
import uuid
from typing import Any

from proxy.models.openai import (
    ChatCompletionResponse,
    ChatCompletionChoice,
    ToolCall as OpenAIToolCall,
)
from proxy.models.anthropic import (
    MessagesResponse,
    ContentBlock,
    TextContent,
    ToolUseContent,
    Usage,
)


def translate_response(openai_resp: ChatCompletionResponse, model: str | None = None) -> MessagesResponse:
    """Translate OpenAI response to Anthropic format

    Key translations:
    1. Flatten message.content and message.tool_calls into content array
    2. Parse tool call arguments JSON string to object
    3. Map finish_reason: "tool_calls" -> stop_reason: "tool_use"
    4. Rename usage fields: prompt_tokens -> input_tokens, etc.
    """
    choice = openai_resp.choices[0]  # Claude Code expects single choice

    # Build content array
    content = _build_content_blocks(choice)

    # Map stop reason
    stop_reason = _map_stop_reason(choice.finish_reason)

    # Translate usage
    usage = Usage(
        input_tokens=openai_resp.usage.prompt_tokens,
        output_tokens=openai_resp.usage.completion_tokens
    )

    # Generate Anthropic-style message ID
    message_id = f"msg_{uuid.uuid4().hex[:24]}"

    return MessagesResponse(
        id=message_id,
        type="message",
        role="assistant",
        content=content,
        model=model or openai_resp.model,
        stop_reason=stop_reason,
        usage=usage
    )


def _build_content_blocks(choice: ChatCompletionChoice) -> list[ContentBlock]:
    """Build Anthropic content blocks from OpenAI choice

    Combines text content and tool calls into a single content array
    """
    content: list[ContentBlock] = []

    # Add text content if present
    if choice.message.content:
        content.append(TextContent(
            type="text",
            text=choice.message.content
        ))

    # Add tool calls if present
    if choice.message.tool_calls:
        for tool_call in choice.message.tool_calls:
            # Parse JSON arguments string to dict
            try:
                tool_input = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError:
                # Fallback: use empty dict if JSON is malformed
                tool_input = {}

            content.append(ToolUseContent(
                type="tool_use",
                id=tool_call.id,
                name=tool_call.function.name,
                input=tool_input
            ))

    return content


def _map_stop_reason(
    finish_reason: str | None
) -> str | None:
    """Map OpenAI finish_reason to Anthropic stop_reason"""
    if not finish_reason:
        return None

    mapping = {
        "stop": "end_turn",
        "length": "max_tokens",
        "tool_calls": "tool_use",
        "content_filter": "stop_sequence",  # Approximate mapping
    }

    return mapping.get(finish_reason, "end_turn")
