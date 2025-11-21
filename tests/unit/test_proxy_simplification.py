import pytest
from unittest.mock import AsyncMock, MagicMock
from proxy.handlers.messages import handle_messages_request
from proxy.models.anthropic import MessagesRequest, Message, TextContent
from proxy.models.openai import ChatCompletionResponse, ChatCompletionChoice, ChatMessage, ChatCompletionMessage
from proxy.clients.ollama import OllamaCloudClient

@pytest.mark.asyncio
async def test_model_name_passthrough():
    """Verify that the original model name is preserved in the response"""
    # Setup
    request = MessagesRequest(
        model="claude-3-5-sonnet-20241022",
        messages=[Message(role="user", content="Hello")]
    )
    
    mock_client = AsyncMock(spec=OllamaCloudClient)
    
    # Mock OpenAI response with a different model name (what Ollama returns)
    mock_openai_response = ChatCompletionResponse(
        id="chatcmpl-123",
        object="chat.completion",
        created=1234567890,
        model="kimi-k2-thinking:cloud",  # Different model
        choices=[
            ChatCompletionChoice(
                index=0,
                message=ChatCompletionMessage(
                    role="assistant",
                    content="Hello there!"
                ),
                finish_reason="stop"
            )
        ],
        usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
    )
    mock_client.create_chat_completion.return_value = mock_openai_response

    # Execute
    response = await handle_messages_request(request, mock_client)

    # Verify
    # The response model should match the REQUESTED model, not the OLLAMA model
    # Wait, looking at the code:
    # In _handle_non_streaming:
    #   openai_response = await ollama_client.create_chat_completion(openai_request)
    #   anthropic_response = translate_response(openai_response)
    #
    # In translate_response:
    #   return MessagesResponse(..., model=openai_resp.model, ...)
    #
    # Ah, I missed updating translate_response in my plan! 
    # I only updated translate_stream.
    # I need to fix translate_response as well.
    
    # Let's assert what happens now (it will fail, which is good verification)
    assert response.model == "claude-3-5-sonnet-20241022"

