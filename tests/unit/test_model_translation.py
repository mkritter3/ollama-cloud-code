"""Unit tests for model name translation logic

Tests the simplified priority paths in _translate_model_name():
1. ENV var (DEFAULT_OLLAMA_MODEL) takes precedence for 'claude-' models
2. Default fallback (kimi-k2-thinking:cloud) for 'claude-' models if no ENV var
3. Passthrough for everything else
"""
import os
import pytest
from unittest.mock import patch

from proxy.translation.request import _translate_model_name


class TestEnvVarPriority:
    """Test Priority 1: ENV var takes precedence for claude- models"""

    def test_env_var_overrides_fallback(self):
        """ENV var should override default fallback"""
        with patch.dict(os.environ, {"DEFAULT_OLLAMA_MODEL": "gemini-3-pro-preview:latest"}):
            result = _translate_model_name("claude-3-5-sonnet-20241022")
            assert result == "gemini-3-pro-preview:latest"

    def test_env_var_works_for_unknown_claude_model(self):
        """ENV var should work for any claude- model"""
        with patch.dict(os.environ, {"DEFAULT_OLLAMA_MODEL": "qwen3-vl:cloud"}):
            result = _translate_model_name("claude-unknown-model-123")
            assert result == "qwen3-vl:cloud"

    def test_empty_env_var_falls_back(self):
        """Empty ENV var should trigger fallback"""
        with patch.dict(os.environ, {"DEFAULT_OLLAMA_MODEL": ""}):
            result = _translate_model_name("claude-3-5-sonnet-20241022")
            # Empty string is falsy, so should use fallback
            assert result == "kimi-k2-thinking:cloud"


class TestFallbackBehavior:
    """Test Priority 2: Fallback to kimi-k2-thinking:cloud for claude- models"""

    def test_claude_model_uses_fallback(self):
        """Any claude- model should use fallback if no env var"""
        # Ensure DEFAULT_OLLAMA_MODEL is not set
        with patch.dict(os.environ, {}, clear=True):
            result = _translate_model_name("claude-3-5-sonnet-20241022")
            assert result == "kimi-k2-thinking:cloud"

            result = _translate_model_name("claude-haiku-4-5-20251001")
            assert result == "kimi-k2-thinking:cloud"

            result = _translate_model_name("claude-unknown-123")
            assert result == "kimi-k2-thinking:cloud"


class TestPassthrough:
    """Test Priority 3: Passthrough for non-claude models"""

    def test_ollama_model_passes_through(self):
        """Ollama model format should pass through unchanged"""
        ollama_models = [
            "kimi-k2-thinking:cloud",
            "gemini-3-pro-preview:latest",
            "deepseek-v3.1:671b-cloud",
            "qwen3-vl:cloud",
            "llama3:8b",
        ]
        for model in ollama_models:
            result = _translate_model_name(model)
            assert result == model

    def test_openai_model_passes_through(self):
        """OpenAI model names should pass through"""
        result = _translate_model_name("gpt-4")
        assert result == "gpt-4"

    def test_random_string_passes_through(self):
        """Random string without claude- prefix should pass through"""
        result = _translate_model_name("random-model-name")
        assert result == "random-model-name"


class TestEdgeCases:
    """Test edge cases"""

    def test_empty_string(self):
        """Empty string should pass through"""
        result = _translate_model_name("")
        assert result == ""

    def test_just_colon(self):
        """Just ':' should pass through"""
        result = _translate_model_name(":")
        assert result == ":"

    def test_claude_prefix_but_has_colon(self):
        """Model starting with 'claude-' but containing ':' should pass through"""
        result = _translate_model_name("claude-model:custom")
        assert result == "claude-model:custom"

    def test_case_sensitivity(self):
        """Model translation should be case-sensitive"""
        # "Claude" vs "claude" - uppercase should not match prefix check
        result = _translate_model_name("Claude-3-opus-20240229")
        assert result == "Claude-3-opus-20240229"
