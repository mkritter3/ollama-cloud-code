"""Pydantic models for Anthropic Messages API

Based on: https://docs.anthropic.com/en/api/messages
"""
from typing import Any, Literal, Optional, Union
from pydantic import BaseModel, Field


# Request Models

class ToolInputSchema(BaseModel):
    """JSON Schema for tool input"""
    type: Literal["object"] = "object"
    properties: dict[str, Any]
    required: list[str] = Field(default_factory=list)


class Tool(BaseModel):
    """Tool definition for function calling

    Supports both:
    - Standard Anthropic tools (description + input_schema required)
    - Native Claude tools (type field, like web_search_20250305)
    """
    name: str
    description: Optional[str] = None
    input_schema: Optional[ToolInputSchema] = None
    # Native Claude tool fields
    type: Optional[str] = None  # e.g., "web_search_20250305"
    max_uses: Optional[int] = None


class CacheControl(BaseModel):
    """Cache control for prompt caching"""
    type: Literal["ephemeral"] = "ephemeral"


class TextContent(BaseModel):
    """Text content block"""
    type: Literal["text"] = "text"
    text: str
    cache_control: Optional[CacheControl] = None


class ImageSource(BaseModel):
    """Image source (base64 or URL)"""
    type: Literal["base64", "url"]
    media_type: Optional[str] = None
    data: Optional[str] = None  # For base64
    url: Optional[str] = None    # For URL


class ImageContent(BaseModel):
    """Image content block"""
    type: Literal["image"] = "image"
    source: ImageSource


class ToolUseContent(BaseModel):
    """Tool use block in assistant message"""
    type: Literal["tool_use"] = "tool_use"
    id: str
    name: str
    input: dict[str, Any]


class ToolResultContent(BaseModel):
    """Tool result block in user message"""
    type: Literal["tool_result"] = "tool_result"
    tool_use_id: str
    content: Union[str, list[Union[TextContent, ImageContent]]]
    is_error: bool = False


ContentBlock = Union[
    TextContent,
    ImageContent,
    ToolUseContent,
    ToolResultContent
]


class Message(BaseModel):
    """Message in conversation"""
    role: Literal["user", "assistant"]
    content: Union[str, list[ContentBlock]]


class ThinkingConfig(BaseModel):
    """Extended thinking configuration"""
    type: Literal["enabled", "disabled"]
    budget_tokens: Optional[int] = None  # Only for type="enabled"


class MessagesRequest(BaseModel):
    """Anthropic Messages API request"""
    model: str
    messages: list[Message]
    max_tokens: int = 4096
    system: Optional[Union[str, list[TextContent]]] = None
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    top_k: Optional[int] = None
    stop_sequences: Optional[list[str]] = None
    stream: bool = False
    tools: Optional[list[Tool]] = None
    thinking: Optional[ThinkingConfig] = None  # Extended thinking mode
    metadata: Optional[dict[str, Any]] = None


# Response Models

class Usage(BaseModel):
    """Token usage statistics"""
    input_tokens: int
    output_tokens: int
    cache_creation_input_tokens: int = 0  # Tokens written to cache
    cache_read_input_tokens: int = 0      # Tokens read from cache


class MessagesResponse(BaseModel):
    """Anthropic Messages API response (non-streaming)"""
    id: str
    type: Literal["message"] = "message"
    role: Literal["assistant"] = "assistant"
    content: list[ContentBlock]
    model: str
    stop_reason: Optional[Literal["end_turn", "max_tokens", "stop_sequence", "tool_use"]] = None
    stop_sequence: Optional[str] = None
    usage: Usage


# Streaming Event Models

class MessageStartEvent(BaseModel):
    """Streaming event: message start"""
    type: Literal["message_start"] = "message_start"
    message: MessagesResponse


class ContentBlockStartEvent(BaseModel):
    """Streaming event: content block start"""
    type: Literal["content_block_start"] = "content_block_start"
    index: int
    content_block: ContentBlock


class TextDelta(BaseModel):
    """Text delta for streaming"""
    type: Literal["text_delta"] = "text_delta"
    text: str


class InputJsonDelta(BaseModel):
    """Tool input JSON delta for streaming"""
    type: Literal["input_json_delta"] = "input_json_delta"
    partial_json: str


class ContentBlockDeltaEvent(BaseModel):
    """Streaming event: content block delta"""
    type: Literal["content_block_delta"] = "content_block_delta"
    index: int
    delta: Union[TextDelta, InputJsonDelta]


class ContentBlockStopEvent(BaseModel):
    """Streaming event: content block stop"""
    type: Literal["content_block_stop"] = "content_block_stop"
    index: int


class MessageDelta(BaseModel):
    """Message delta for final streaming event"""
    stop_reason: Optional[str] = None
    stop_sequence: Optional[str] = None


class MessageDeltaEvent(BaseModel):
    """Streaming event: message delta"""
    type: Literal["message_delta"] = "message_delta"
    delta: MessageDelta
    usage: Usage


class MessageStopEvent(BaseModel):
    """Streaming event: message stop"""
    type: Literal["message_stop"] = "message_stop"


class PingEvent(BaseModel):
    """Streaming event: ping (heartbeat)"""
    type: Literal["ping"] = "ping"


class ErrorEvent(BaseModel):
    """Streaming event: error"""
    type: Literal["error"] = "error"
    error: dict[str, Any]


StreamingEvent = Union[
    MessageStartEvent,
    ContentBlockStartEvent,
    ContentBlockDeltaEvent,
    ContentBlockStopEvent,
    MessageDeltaEvent,
    MessageStopEvent,
    PingEvent,
    ErrorEvent
]
