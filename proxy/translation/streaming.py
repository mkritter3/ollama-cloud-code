"""Translate OpenAI streaming chunks to Anthropic SSE events

OpenAI streaming format:
- Single stream of ChatCompletionChunk objects
- Deltas contain incremental text or tool_calls
- Tool calls arrive as partial JSON strings across multiple chunks

Anthropic streaming format:
- Structured SSE events with explicit lifecycle
- message_start → content_block_start → content_block_delta* → content_block_stop → message_delta → message_stop
- Each content block (text or tool_use) has its own start/delta/stop sequence
"""
import json
import uuid
import logging
from typing import AsyncIterator, Optional
from collections import defaultdict

from proxy.models.openai import ChatCompletionChunk, ChatCompletionStreamChoice
from proxy.models.anthropic import (
    MessageStartEvent,
    ContentBlockStartEvent,
    ContentBlockDeltaEvent,
    ContentBlockStopEvent,
    MessageDeltaEvent,
    MessageStopEvent,
    TextContent,
    ToolUseContent,
    TextDelta,
    InputJsonDelta,
    MessageDelta,
    MessagesResponse,
    Usage,
)

logger = logging.getLogger(__name__)


class StreamingState:
    """Maintains state across streaming chunks for translation

    Challenges:
    - OpenAI tool calls arrive incrementally across chunks
    - Anthropic requires explicit content_block_start before first delta
    - Need to track which content blocks have been started/stopped
    - Tool call arguments accumulate as JSON string fragments
    - JSON validation needed when tool call completes
    """

    def __init__(self, model: str):
        self.model = model
        self.message_id = f"msg_{uuid.uuid4().hex[:24]}"
        self.content_index = 0  # Current content block index
        self.text_started = False  # Has text content block been started?
        self.tool_calls_started: dict[str, bool] = {}  # tool_call_id -> started
        self.tool_call_buffers: dict[str, dict] = {}  # tool_call_id -> {name, arguments}
        self.tool_call_indices: dict[str, int] = {}  # tool_call_id -> content_index
        self.finish_reason: Optional[str] = None
        self.input_tokens = 0
        self.output_tokens = 0

    def reset_text_block(self):
        """Reset text block state for new content"""
        self.text_started = False

    def validate_tool_call_json(self, tool_id: str) -> tuple[bool, Optional[dict], Optional[str]]:
        """Validate accumulated JSON for a tool call

        Args:
            tool_id: Tool call ID to validate

        Returns:
            Tuple of (is_valid, parsed_json, error_message)
        """
        if tool_id not in self.tool_call_buffers:
            return False, None, f"Tool call {tool_id} not found in buffers"

        buffer = self.tool_call_buffers[tool_id]
        arguments = buffer.get("arguments", "")

        if not arguments:
            # Empty arguments is valid (no-param function)
            return True, {}, None

        try:
            parsed = json.loads(arguments)
            return True, parsed, None
        except json.JSONDecodeError as e:
            error_msg = f"Invalid JSON in tool call {tool_id}: {str(e)}"
            logger.warning(error_msg)
            return False, None, error_msg


async def translate_stream(
    openai_stream: AsyncIterator[ChatCompletionChunk],
    model: str,
) -> AsyncIterator[str]:
    """Translate OpenAI streaming chunks to Anthropic SSE events

    Args:
        openai_stream: Async iterator of OpenAI ChatCompletionChunk objects
        model: Model name for the response

    Yields:
        SSE-formatted event strings (e.g., "event: message_start\\ndata: {...}\\n\\n")
    """
    state = StreamingState(model)

    # Emit message_start event
    yield _format_sse_event(
        "message_start",
        MessageStartEvent(
            type="message_start",
            message=MessagesResponse(
                id=state.message_id,
                type="message",
                role="assistant",
                content=[],
                model=model,
                stop_reason=None,
                usage=Usage(input_tokens=0, output_tokens=0)
            )
        ).model_dump()
    )

    # Process streaming chunks
    async for chunk in openai_stream:
        if not chunk.choices:
            continue

        choice = chunk.choices[0]
        delta = choice.delta

        # Handle text content
        if delta.content:
            # Start text block if not started
            if not state.text_started:
                yield _format_sse_event(
                    "content_block_start",
                    ContentBlockStartEvent(
                        type="content_block_start",
                        index=state.content_index,
                        content_block=TextContent(
                            type="text",
                            text=""
                        )
                    ).model_dump()
                )
                state.text_started = True

            # Emit text delta
            yield _format_sse_event(
                "content_block_delta",
                ContentBlockDeltaEvent(
                    type="content_block_delta",
                    index=state.content_index,
                    delta=TextDelta(
                        type="text_delta",
                        text=delta.content
                    )
                ).model_dump()
            )

        # Handle tool calls
        if delta.tool_calls:
            for tool_call_chunk in delta.tool_calls:
                # OpenAI sends tool calls with index, id, and partial function data
                tool_id = tool_call_chunk.get("id")
                function = tool_call_chunk.get("function", {})

                if not tool_id:
                    # First chunk might not have ID yet, skip
                    continue

                # Initialize buffer for this tool call
                if tool_id not in state.tool_call_buffers:
                    state.tool_call_buffers[tool_id] = {
                        "name": "",
                        "arguments": ""
                    }

                buffer = state.tool_call_buffers[tool_id]

                # Accumulate function name
                if "name" in function and function["name"]:
                    buffer["name"] += function["name"]

                # Accumulate arguments
                if "arguments" in function and function["arguments"]:
                    buffer["arguments"] += function["arguments"]

                # Start tool_use block if not started and we have name
                if tool_id not in state.tool_calls_started and buffer["name"]:
                    # Close previous text block if open
                    if state.text_started:
                        yield _format_sse_event(
                            "content_block_stop",
                            ContentBlockStopEvent(
                                type="content_block_stop",
                                index=state.content_index
                            ).model_dump()
                        )
                        state.content_index += 1
                        state.text_started = False

                    # Start new tool_use block
                    yield _format_sse_event(
                        "content_block_start",
                        ContentBlockStartEvent(
                            type="content_block_start",
                            index=state.content_index,
                            content_block=ToolUseContent(
                                type="tool_use",
                                id=tool_id,
                                name=buffer["name"],
                                input={}
                            )
                        ).model_dump()
                    )
                    state.tool_calls_started[tool_id] = True
                    state.tool_call_indices[tool_id] = state.content_index

                # Emit input JSON delta if we have arguments
                if state.tool_calls_started.get(tool_id) and "arguments" in function:
                    yield _format_sse_event(
                        "content_block_delta",
                        ContentBlockDeltaEvent(
                            type="content_block_delta",
                            index=state.content_index,
                            delta=InputJsonDelta(
                                type="input_json_delta",
                                partial_json=function["arguments"]
                            )
                        ).model_dump()
                    )

        # Handle finish_reason
        if choice.finish_reason:
            state.finish_reason = choice.finish_reason

    # Close any open content blocks and validate tool calls
    if state.text_started:
        yield _format_sse_event(
            "content_block_stop",
            ContentBlockStopEvent(
                type="content_block_stop",
                index=state.content_index
            ).model_dump()
        )
    elif state.tool_calls_started:
        # Validate all tool calls before closing
        has_errors = False
        for tool_id in state.tool_calls_started.keys():
            is_valid, parsed_json, error_msg = state.validate_tool_call_json(tool_id)

            if not is_valid:
                # Log the error and emit error event
                logger.error(f"Tool call validation failed: {error_msg}")
                yield _format_sse_event(
                    "error",
                    {
                        "type": "error",
                        "error": {
                            "type": "invalid_request_error",
                            "message": error_msg
                        }
                    }
                )
                has_errors = True
            else:
                tool_name = state.tool_call_buffers[tool_id]["name"]
                logger.info(f"Tool call {tool_id} validated successfully: {tool_name}")

        # Close the last tool use block
        yield _format_sse_event(
            "content_block_stop",
            ContentBlockStopEvent(
                type="content_block_stop",
                index=state.content_index
            ).model_dump()
        )

        # If there were errors, adjust stop_reason
        if has_errors:
            state.finish_reason = "content_filter"  # Map to error state

    # Map finish_reason to stop_reason
    stop_reason = _map_stop_reason(state.finish_reason)

    # Emit message_delta with stop_reason
    yield _format_sse_event(
        "message_delta",
        MessageDeltaEvent(
            type="message_delta",
            delta=MessageDelta(
                stop_reason=stop_reason,
                stop_sequence=None
            ),
            usage=Usage(
                input_tokens=state.input_tokens,
                output_tokens=state.output_tokens
            )
        ).model_dump()
    )

    # Emit message_stop
    yield _format_sse_event(
        "message_stop",
        MessageStopEvent(
            type="message_stop"
        ).model_dump()
    )


def _format_sse_event(event_type: str, data: dict) -> str:
    """Format data as Server-Sent Event

    Args:
        event_type: SSE event type (e.g., "message_start")
        data: Event data as dictionary

    Returns:
        SSE-formatted string with event type and JSON data
    """
    json_data = json.dumps(data)
    return f"event: {event_type}\ndata: {json_data}\n\n"


def _map_stop_reason(finish_reason: Optional[str]) -> Optional[str]:
    """Map OpenAI finish_reason to Anthropic stop_reason"""
    if not finish_reason:
        return None

    mapping = {
        "stop": "end_turn",
        "length": "max_tokens",
        "tool_calls": "tool_use",
        "content_filter": "stop_sequence",
    }

    return mapping.get(finish_reason, "end_turn")
