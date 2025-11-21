"""Handler for /v1/messages endpoint (Anthropic Messages API)"""
import logging
from typing import Union, AsyncIterator
from fastapi import HTTPException, status
from fastapi.responses import StreamingResponse

from proxy.models.anthropic import MessagesRequest, MessagesResponse
from proxy.clients.ollama import OllamaCloudClient, OllamaCloudError
from proxy.translation.request import translate_request
from proxy.translation.response import translate_response
from proxy.translation.streaming import translate_stream

logger = logging.getLogger(__name__)


async def handle_messages_request(
    request: MessagesRequest,
    ollama_client: OllamaCloudClient,
) -> Union[MessagesResponse, StreamingResponse]:
    """Handle Anthropic Messages API request (streaming or non-streaming)

    Flow:
    1. Validate Anthropic request (already done by Pydantic)
    2. Translate Anthropic → OpenAI format
    3. Call Ollama Cloud API (streaming or non-streaming)
    4. Translate OpenAI → Anthropic format
    5. Return response

    Args:
        request: Validated Anthropic MessagesRequest
        ollama_client: Initialized Ollama Cloud HTTP client

    Returns:
        MessagesResponse (non-streaming) or StreamingResponse (streaming)

    Raises:
        HTTPException: On validation, translation, or API errors
    """
    logger.info(
        "Handling messages request",
        extra={
            "model": request.model,
            "messages_count": len(request.messages),
            "has_system": bool(request.system),
            "has_tools": bool(request.tools),
            "stream": request.stream,
        }
    )

    try:
        # Step 1: Translate Anthropic → OpenAI
        logger.debug("Translating Anthropic request to OpenAI format")
        openai_request = translate_request(request)

        # Step 2: Handle streaming vs non-streaming
        if request.stream:
            return await _handle_streaming(request, openai_request, ollama_client)
        else:
            return await _handle_non_streaming(request, openai_request, ollama_client)

    except OllamaCloudError as e:
        # Map Ollama Cloud errors to appropriate HTTP status codes
        logger.error(f"Ollama Cloud API error: {e}")

        error_str = str(e)

        # Extract status code from error message if present (e.g., "API returned 400: ...")
        if "API returned " in error_str:
            try:
                status_code = int(error_str.split("API returned ")[1].split(":")[0])
                # Pass through 4xx errors as bad requests
                if 400 <= status_code < 500:
                    raise HTTPException(
                        status_code=status_code,
                        detail={"error": {"type": "invalid_request_error", "message": error_str}}
                    )
            except (ValueError, IndexError):
                pass

        # Handle specific error patterns with Anthropic error format
        if "rate limit" in error_str.lower() or "429" in error_str:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "type": "error",
                    "error": {
                        "type": "rate_limit_error",
                        "message": str(e)
                    }
                }
            )
        elif "timeout" in error_str.lower() or "time out" in error_str.lower() or "timed out" in error_str.lower() or "504" in error_str:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail={
                    "type": "error",
                    "error": {
                        "type": "timeout_error",
                        "message": str(e)
                    }
                }
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={
                    "type": "error",
                    "error": {
                        "type": "api_error",
                        "message": f"Ollama Cloud error: {e}"
                    }
                }
            )

    except ValueError as e:
        # Translation or validation errors
        logger.error(f"Translation error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "type": "error",
                "error": {
                    "type": "invalid_request_error",
                    "message": f"Invalid request format: {e}"
                }
            }
        )

    except Exception as e:
        # Unexpected errors
        logger.error(f"Unexpected error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "type": "error",
                "error": {
                    "type": "api_error",
                    "message": "Internal server error"
                }
            }
        )


async def _handle_non_streaming(
    anthropic_request: MessagesRequest,
    openai_request,
    ollama_client: OllamaCloudClient,
) -> MessagesResponse:
    """Handle non-streaming request"""
    # Call Ollama Cloud
    logger.debug(
        "Calling Ollama Cloud API (non-streaming)",
        extra={
            "model": openai_request.model,
            "messages_count": len(openai_request.messages),
        }
    )
    openai_response = await ollama_client.create_chat_completion(openai_request)

    # Translate OpenAI → Anthropic
    logger.debug("Translating OpenAI response to Anthropic format")
    # Pass requested model name to avoid confusion (Gemini's fix)
    anthropic_response = translate_response(openai_response, anthropic_request.model)

    logger.info(
        "Successfully completed non-streaming request",
        extra={
            "stop_reason": anthropic_response.stop_reason,
            "input_tokens": anthropic_response.usage.input_tokens,
            "output_tokens": anthropic_response.usage.output_tokens,
        }
    )

    return anthropic_response


async def _handle_streaming(
    anthropic_request: MessagesRequest,
    openai_request,
    ollama_client: OllamaCloudClient,
) -> StreamingResponse:
    """Handle streaming request

    Args:
        anthropic_request: Original Anthropic request
        openai_request: Translated OpenAI request
        ollama_client: Ollama Cloud HTTP client

    Returns:
        StreamingResponse with SSE format
    """
    logger.debug(
        "Calling Ollama Cloud API (streaming)",
        extra={
            "model": openai_request.model,
            "messages_count": len(openai_request.messages),
        }
    )

    async def event_generator() -> AsyncIterator[str]:
        """Generate SSE events from streaming response"""
        try:
            # Get OpenAI streaming chunks
            openai_stream = ollama_client.create_chat_completion_stream(openai_request)

            # Translate to Anthropic SSE events
            # Use requested model name to avoid confusion (Gemini's fix)
            async for sse_event in translate_stream(openai_stream, anthropic_request.model):
                yield sse_event

            logger.info("Successfully completed streaming request")

        except OllamaCloudError as e:
            logger.error(f"Streaming error: {e}")
            # Send error event in SSE format with Anthropic error structure
            error_str = str(e).replace('"', '\\"')  # Escape quotes for JSON
            error_event = (
                f"event: error\n"
                f'data: {{"type": "error", "error": {{"type": "api_error", "message": "{error_str}"}}}}\n\n'
            )
            yield error_event

        except Exception as e:
            logger.error(f"Unexpected streaming error: {e}", exc_info=True)
            error_event = (
                f"event: error\n"
                f'data: {{"type": "error", "error": {{"type": "api_error", "message": "Internal server error"}}}}\n\n'
            )
            yield error_event

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable buffering in nginx
        }
    )
