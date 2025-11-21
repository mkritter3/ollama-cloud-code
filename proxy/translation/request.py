"""Translate Anthropic Messages API requests to OpenAI Chat Completions format"""
import json
import os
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


# Model name translation: Claude model names -> Ollama model names
CLAUDE_TO_OLLAMA_MODEL_MAP = {
    # Claude Sonnet models -> Kimi K2 Thinking (most capable)
    "claude-3-5-sonnet-20241022": "kimi-k2-thinking:cloud",
    "claude-3-5-sonnet-20240620": "kimi-k2-thinking:cloud",
    "claude-3-sonnet-20240229": "kimi-k2-thinking:cloud",
    # Claude Haiku models -> Kimi K2 Thinking (fast but capable)
    "claude-3-5-haiku-20241022": "kimi-k2-thinking:cloud",
    "claude-haiku-4-5-20251001": "kimi-k2-thinking:cloud",  # Claude Code subagents
    "claude-3-haiku-20240307": "kimi-k2-thinking:cloud",
    # Claude Opus models -> Gemini 3 Pro (most powerful alternative)
    "claude-3-opus-20240229": "gemini-3-pro-preview:latest",
}


def _translate_model_name(claude_model: str) -> str:
    """Translate Claude model names to Ollama model names

    If the model name starts with 'claude-', translate it to an Ollama model.
    Otherwise, pass through the model name unchanged (already an Ollama model).

    Priority order:
    1. DEFAULT_OLLAMA_MODEL env var (set by shell functions like c-gemini)
    2. Hardcoded mapping for specific Claude models
    3. Fallback to kimi-k2-thinking:cloud
    """
    # If already an Ollama model format (contains ':'), pass through
    if ':' in claude_model:
        return claude_model

    # Check if it's a Claude model
    if claude_model.startswith('claude-'):
        # Priority 1: Use env var if explicitly set (from shell functions)
        env_model = os.getenv('DEFAULT_OLLAMA_MODEL')
        if env_model:
            return env_model

        # Priority 2: Use hardcoded mapping for known Claude models
        if claude_model in CLAUDE_TO_OLLAMA_MODEL_MAP:
            return CLAUDE_TO_OLLAMA_MODEL_MAP[claude_model]

        # Priority 3: Fallback
        return 'kimi-k2-thinking:cloud'

    # Not a Claude model, pass through
    return claude_model


def translate_request(anthropic_req: MessagesRequest) -> ChatCompletionRequest:
    """Translate Anthropic request to OpenAI format

    Key translations:
    1. Model name: Translate Claude models to Ollama models
    2. System prompt: Move from root to first message with role="system"
    3. Messages: Convert content blocks to OpenAI format
    4. Tools: Wrap input_schema in function.parameters
    5. Tool results: Convert role="user" with tool_result to role="tool"
    """
    # Translate model name
    model_name = _translate_model_name(anthropic_req.model)

    # Debug logging
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"Model translation: {anthropic_req.model} -> {model_name}")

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

    # Build OpenAI request with standard fields
    openai_req = ChatCompletionRequest(
        model=model_name,  # Use translated model name
        messages=messages,
        max_tokens=anthropic_req.max_tokens,
        temperature=anthropic_req.temperature,
        top_p=anthropic_req.top_p,
        stream=anthropic_req.stream,
        stop=anthropic_req.stop_sequences,
    )

    # Translate tools if present (filter out None for native Claude tools)
    if anthropic_req.tools:
        translated_tools = [_translate_tool(tool) for tool in anthropic_req.tools]
        openai_req.tools = [t for t in translated_tools if t is not None]

    # Pass through Anthropic-specific parameters via extra fields
    # These will be preserved if the provider supports them
    if anthropic_req.thinking:
        # Anthropic's extended thinking mode
        openai_req.thinking = anthropic_req.thinking.model_dump()
        logger.info(f"Pass-through: thinking mode enabled with config: {openai_req.thinking}")

    if anthropic_req.metadata:
        # Anthropic's metadata for tracking
        openai_req.metadata = anthropic_req.metadata
        logger.info("Pass-through: metadata included in request")

    # Pass through OpenAI-specific parameters if present in Anthropic request
    # (allows clients to send hybrid requests)
    if hasattr(anthropic_req, 'tool_choice') and anthropic_req.tool_choice:
        openai_req.tool_choice = anthropic_req.tool_choice
        logger.info(f"Pass-through: tool_choice = {openai_req.tool_choice}")

    if hasattr(anthropic_req, 'response_format') and anthropic_req.response_format:
        from proxy.models.openai import ResponseFormat
        if isinstance(anthropic_req.response_format, dict):
            openai_req.response_format = ResponseFormat(**anthropic_req.response_format)
        else:
            openai_req.response_format = anthropic_req.response_format
        logger.info(f"Pass-through: response_format = {openai_req.response_format}")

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
            if isinstance(block.content, str):
                content = block.content
            elif isinstance(block.content, list):
                # Convert Pydantic models to dicts before serializing
                content_dicts = [
                    item.model_dump() if hasattr(item, 'model_dump') else item
                    for item in block.content
                ]
                content = json.dumps(content_dicts)
            else:
                content = json.dumps(block.content)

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


def _translate_tool(anthropic_tool: AnthropicTool) -> OpenAITool | None:
    """Translate Anthropic tool definition to OpenAI format

    Handles multiple tool formats:
    1. Standard Anthropic: {name, description, input_schema} -> Translate to OpenAI
    2. Native Claude: {type: "web_search_20250305", ...} -> Skip (Claude-specific)
    3. OpenAI format: {function: {name, parameters}} -> Pass through
    4. Unknown: Attempt best-effort translation

    Returns None if tool should be filtered (native Claude tools)
    """
    import logging
    logger = logging.getLogger(__name__)

    # Native Claude tools (date-versioned types) are for Claude itself, not downstream
    if anthropic_tool.type and "_202" in str(anthropic_tool.type):
        logger.info(f"Filtering native Claude tool: {anthropic_tool.type}")
        return None

    # If tool is already in OpenAI format (has function field), pass through
    if anthropic_tool.function:
        logger.info(f"Passing through OpenAI-format tool: {anthropic_tool.canonical_name}")
        return OpenAITool(
            type="function",
            function=Function(
                name=anthropic_tool.function.get("name", ""),
                description=anthropic_tool.function.get("description"),
                parameters=anthropic_tool.function.get("parameters", {})
            )
        )

    # Standard Anthropic tool - translate to OpenAI format
    tool_name = anthropic_tool.canonical_name
    if not tool_name:
        logger.warning(f"Tool missing name, skipping: {anthropic_tool.model_dump()}")
        return None

    # Handle optional fields with defaults
    description = anthropic_tool.description or ""

    # Build parameters from input_schema if present
    if anthropic_tool.input_schema:
        if isinstance(anthropic_tool.input_schema, dict):
            # Raw dict format
            parameters = anthropic_tool.input_schema
        else:
            # ToolInputSchema model
            parameters = FunctionParameters(
                type="object",
                properties=anthropic_tool.input_schema.properties,
                required=anthropic_tool.input_schema.required
            )
    else:
        # No input schema - empty object
        parameters = FunctionParameters(
            type="object",
            properties={},
            required=[]
        )

    return OpenAITool(
        type="function",
        function=Function(
            name=tool_name,
            description=description,
            parameters=parameters
        )
    )
