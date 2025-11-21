"""Pydantic models for OpenAI Chat Completions API

Based on: https://platform.openai.com/docs/api-reference/chat
"""
from typing import Any, Literal, Optional, Union
from pydantic import BaseModel, Field, ConfigDict


# Request Models

class FunctionParameters(BaseModel):
    """Function parameters schema"""
    type: Literal["object"] = "object"
    properties: dict[str, Any]
    required: list[str] = Field(default_factory=list)


class Function(BaseModel):
    """Function definition"""
    name: str
    description: Optional[str] = None
    parameters: Union[FunctionParameters, dict[str, Any]]


class Tool(BaseModel):
    """Tool definition for function calling"""
    type: Literal["function"] = "function"
    function: Function


class TextContent(BaseModel):
    """Text content"""
    type: Literal["text"] = "text"
    text: str


class ImageUrl(BaseModel):
    """Image URL"""
    url: str
    detail: Optional[Literal["auto", "low", "high"]] = "auto"


class ImageContent(BaseModel):
    """Image content"""
    type: Literal["image_url"] = "image_url"
    image_url: ImageUrl


MessageContent = Union[str, list[Union[TextContent, ImageContent]]]


class ChatMessage(BaseModel):
    """Message in conversation"""
    role: Literal["system", "user", "assistant", "tool"]
    content: Optional[MessageContent] = None
    name: Optional[str] = None
    tool_call_id: Optional[str] = None  # For tool role
    tool_calls: Optional[list["ToolCall"]] = None  # For assistant role


class FunctionCall(BaseModel):
    """Function call details"""
    name: str
    arguments: str  # JSON string


class ToolCall(BaseModel):
    """Tool call in assistant message"""
    id: str
    type: Literal["function"] = "function"
    function: FunctionCall


class ResponseFormat(BaseModel):
    """Response format for JSON mode"""
    type: Literal["text", "json_object"] = "text"


class ChatCompletionRequest(BaseModel):
    """OpenAI Chat Completions API request with pass-through support

    Supports standard OpenAI fields plus pass-through for provider-specific
    parameters (e.g., Anthropic's cache_control, thinking)
    """
    model_config = ConfigDict(extra='allow')  # Allow pass-through fields

    model: str
    messages: list[ChatMessage]
    max_tokens: Optional[int] = None
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    n: Optional[int] = None
    stream: bool = False
    stop: Optional[Union[str, list[str]]] = None
    presence_penalty: Optional[float] = None
    frequency_penalty: Optional[float] = None
    logit_bias: Optional[dict[str, float]] = None
    user: Optional[str] = None
    tools: Optional[list[Tool]] = None
    tool_choice: Optional[Union[Literal["none", "auto"], dict[str, Any]]] = None
    response_format: Optional[ResponseFormat] = None


# Response Models

class CompletionUsage(BaseModel):
    """Token usage statistics"""
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class ChatCompletionMessage(BaseModel):
    """Completed message from assistant"""
    role: Literal["assistant"] = "assistant"
    content: Optional[str] = None
    tool_calls: Optional[list[ToolCall]] = None


class ChatCompletionChoice(BaseModel):
    """Choice in completion response"""
    index: int
    message: ChatCompletionMessage
    finish_reason: Optional[Literal["stop", "length", "tool_calls", "content_filter"]] = None


class ChatCompletionResponse(BaseModel):
    """OpenAI Chat Completions API response (non-streaming)"""
    id: str
    object: Literal["chat.completion"] = "chat.completion"
    created: int
    model: str
    choices: list[ChatCompletionChoice]
    usage: CompletionUsage


# Streaming Response Models

class ChatCompletionChunkDelta(BaseModel):
    """Delta in streaming chunk"""
    role: Optional[Literal["assistant"]] = None
    content: Optional[str] = None
    tool_calls: Optional[list[dict[str, Any]]] = None  # Partial tool calls


class ChatCompletionStreamChoice(BaseModel):
    """Choice in streaming chunk"""
    index: int
    delta: ChatCompletionChunkDelta
    finish_reason: Optional[Literal["stop", "length", "tool_calls", "content_filter"]] = None


class ChatCompletionChunk(BaseModel):
    """Streaming chunk"""
    id: str
    object: Literal["chat.completion.chunk"] = "chat.completion.chunk"
    created: int
    model: str
    choices: list[ChatCompletionStreamChoice]


# Update forward references
ChatMessage.model_rebuild()
