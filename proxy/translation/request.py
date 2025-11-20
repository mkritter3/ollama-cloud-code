"""Translate Anthropic Messages API requests to OpenAI Chat Completions format"""
import json
from typing import Any

from proxy.models.anthropic import (
    MessagesRequest,
    Message,
    ContentBlock,
    TextContent,
    ImageContent,
    ToolResultContent,
    Tool as AnthropicTool,
)
from proxy.models.openai import (
    ChatCompletionRequest,
    ChatMessage,
    Tool as OpenAITool,
    Function,
    FunctionParameters,
    TextContent as OpenAITextContent,
    ImageContent as OpenAIImageContent,
    ImageUrl,
)


def translate_request(anthropic_req: MessagesRequest) -> ChatCompletionRequest:
    """Translate Anthropic request to OpenAI format

    Key translations:
    1. System prompt: Move from root to first message with role="system"
    2. Messages: Convert content blocks to OpenAI format
    3. Tools: Wrap input_schema in function.parameters
    4. Tool results: Convert role="user" with tool_result to role="tool"
    """
    messages: list[ChatMessage] = []

    # Add system message if present
    if anthropic_req.system:
        # System can be a string or list of TextContent blocks (with cache_control)
        if isinstance(anthropic_req.system, str):
            system_content = anthropic_req.system
        else:
            # Extract text from TextContent blocks, ignoring cache_control
            system_content = " ".join(block.text for block in anthropic_req.system)

        messages.append(ChatMessage(
            role="system",
            content=system_content
        ))

    # Translate conversation messages
    for msg in anthropic_req.messages:
        translated_msgs = _translate_message(msg)
        messages.extend(translated_msgs)

    # Build OpenAI request
    openai_req = ChatCompletionRequest(
        model=anthropic_req.model,
        messages=messages,
        max_tokens=anthropic_req.max_tokens,
        temperature=anthropic_req.temperature,
        top_p=anthropic_req.top_p,
        stream=anthropic_req.stream,
        stop=anthropic_req.stop_sequences,
    )

    # Translate tools if present
    if anthropic_req.tools:
        openai_req.tools = [_translate_tool(tool) for tool in anthropic_req.tools]

    return openai_req


def _translate_message(msg: Message) -> list[ChatMessage]:
    """Translate a single Anthropic message to OpenAI format

    Returns list because tool results need to be split into separate messages
    """
    # Handle simple string content
    if isinstance(msg.content, str):
        return [ChatMessage(
            role=msg.role,
            content=msg.content
        )]

    # Handle content blocks
    result_messages: list[ChatMessage] = []
    text_parts: list[str] = []
    tool_calls: list[dict[str, Any]] = []

    for block in msg.content:
        if isinstance(block, TextContent):
            text_parts.append(block.text)

        elif isinstance(block, ImageContent):
            # OpenAI expects image_url format
            if block.source.type == "url":
                # URL-based image
                image_url = block.source.url
            else:
                # Base64 image - convert to data URL
                media_type = block.source.media_type or "image/jpeg"
                image_url = f"data:{media_type};base64,{block.source.data}"

            # For images, we need to use content array format
            if not text_parts:
                text_parts.append("")  # Placeholder

            # Note: This is simplified - full implementation would handle mixed text/image

        elif isinstance(block, ToolResultContent):
            # Tool results become separate messages with role="tool"
            content = block.content if isinstance(block.content, str) else json.dumps(block.content)
            result_messages.append(ChatMessage(
                role="tool",
                tool_call_id=block.tool_use_id,
                content=content
            ))

        elif hasattr(block, 'type') and block.type == "tool_use":
            # Tool use blocks in assistant messages
            tool_calls.append({
                "id": block.id,
                "type": "function",
                "function": {
                    "name": block.name,
                    "arguments": json.dumps(block.input)
                }
            })

    # Build main message
    main_message = ChatMessage(role=msg.role)

    if text_parts:
        main_message.content = "".join(text_parts)

    if tool_calls:
        from proxy.models.openai import ToolCall, FunctionCall
        main_message.tool_calls = [
            ToolCall(
                id=tc["id"],
                type="function",
                function=FunctionCall(
                    name=tc["function"]["name"],
                    arguments=tc["function"]["arguments"]
                )
            )
            for tc in tool_calls
        ]

    # Add main message first (if it has content or tool_calls)
    if main_message.content or main_message.tool_calls:
        result_messages.insert(0, main_message)

    return result_messages if result_messages else [main_message]


def _translate_tool(anthropic_tool: AnthropicTool) -> OpenAITool:
    """Translate Anthropic tool definition to OpenAI format

    Key change: input_schema becomes function.parameters
    """
    return OpenAITool(
        type="function",
        function=Function(
            name=anthropic_tool.name,
            description=anthropic_tool.description,
            parameters=FunctionParameters(
                type="object",
                properties=anthropic_tool.input_schema.properties,
                required=anthropic_tool.input_schema.required
            )
        )
    )
