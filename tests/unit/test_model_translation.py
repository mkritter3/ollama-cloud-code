"""Unit tests for model name translation logic

Tests all three priority paths in _translate_model_name():
1. ENV var (DEFAULT_OLLAMA_MODEL) takes precedence
2. Hardcoded mapping fallback
3. Default fallback for unknown models
4. Passthrough for Ollama format (contains ':')
"""
import os
import pytest
from unittest.mock import patch

from proxy.translation.request import (
    _translate_model_name,
    CLAUDE_TO_OLLAMA_MODEL_MAP,
)


class TestEnvVarPriority:
    """Test Priority 1: ENV var takes precedence over everything"""

    def test_env_var_overrides_hardcoded_mapping(self):
        """ENV var should override hardcoded mapping"""
        with patch.dict(os.environ, {"DEFAULT_OLLAMA_MODEL": "gemini-3-pro-preview:latest"}):
            result = _translate_model_name("claude-3-5-sonnet-20241022")
            assert result == "gemini-3-pro-preview:latest"

    def test_env_var_overrides_for_subagent_model(self):
        """ENV var should override hardcoded mapping for Claude Code subagents"""
        with patch.dict(os.environ, {"DEFAULT_OLLAMA_MODEL": "deepseek-v3.1:671b-cloud"}):
            result = _translate_model_name("claude-haiku-4-5-20251001")
            assert result == "deepseek-v3.1:671b-cloud"

    def test_env_var_works_for_unknown_claude_model(self):
        """ENV var should work even for unknown Claude models"""
        with patch.dict(os.environ, {"DEFAULT_OLLAMA_MODEL": "qwen3-vl:cloud"}):
            result = _translate_model_name("claude-unknown-model-123")
            assert result == "qwen3-vl:cloud"

    def test_empty_env_var_falls_through(self):
        """Empty ENV var should fall through to mapping"""
        with patch.dict(os.environ, {"DEFAULT_OLLAMA_MODEL": ""}):
            result = _translate_model_name("claude-3-5-sonnet-20241022")
            # Empty string is falsy, so should use hardcoded mapping
            assert result == "kimi-k2-thinking:cloud"


class TestHardcodedMapping:
    """Test Priority 2: Hardcoded mapping for known Claude models"""

    def test_sonnet_models_map_to_kimi(self):
        """All Claude Sonnet models should map to kimi-k2-thinking:cloud"""
        sonnet_models = [
            "claude-3-5-sonnet-20241022",
            "claude-3-5-sonnet-20240620",
            "claude-3-sonnet-20240229",
        ]
        for model in sonnet_models:
            result = _translate_model_name(model)
            assert result == "kimi-k2-thinking:cloud", f"{model} should map to kimi-k2-thinking:cloud"

    def test_haiku_models_map_to_kimi(self):
        """All Claude Haiku models should map to kimi-k2-thinking:cloud"""
        haiku_models = [
            "claude-3-5-haiku-20241022",
            "claude-haiku-4-5-20251001",  # Claude Code subagents
            "claude-3-haiku-20240307",
        ]
        for model in haiku_models:
            result = _translate_model_name(model)
            assert result == "kimi-k2-thinking:cloud", f"{model} should map to kimi-k2-thinking:cloud"

    def test_opus_models_map_to_gemini(self):
        """Claude Opus models should map to gemini-3-pro-preview:latest"""
        result = _translate_model_name("claude-3-opus-20240229")
        assert result == "gemini-3-pro-preview:latest"

    def test_all_mapped_models_in_dict(self):
        """All models in map should translate correctly"""
        for claude_model, expected_ollama in CLAUDE_TO_OLLAMA_MODEL_MAP.items():
            result = _translate_model_name(claude_model)
            assert result == expected_ollama, f"{claude_model} should map to {expected_ollama}"


class TestFallbackForUnknown:
    """Test Priority 3: Fallback to kimi-k2-thinking:cloud for unknown Claude models"""

    def test_unknown_claude_model_uses_fallback(self):
        """Unknown Claude model should use fallback"""
        result = _translate_model_name("claude-unknown-12345")
        assert result == "kimi-k2-thinking:cloud"

    def test_new_claude_version_uses_fallback(self):
        """New Claude version not in map should use fallback"""
        result = _translate_model_name("claude-4-sonnet-20260101")
        assert result == "kimi-k2-thinking:cloud"

    def test_typo_claude_model_uses_fallback(self):
        """Typo in Claude model name should still use fallback"""
        result = _translate_model_name("claude-sonet-typo")
        assert result == "kimi-k2-thinking:cloud"


class TestOllamaPassthrough:
    """Test Priority 4: Passthrough for Ollama format (contains ':')"""

    def test_ollama_model_passes_through(self):
        """Ollama model format should pass through unchanged"""
        ollama_models = [
            "kimi-k2-thinking:cloud",
            "gemini-3-pro-preview:latest",
            "deepseek-v3.1:671b-cloud",
            "qwen3-vl:cloud",
        ]
        for model in ollama_models:
            result = _translate_model_name(model)
            assert result == model, f"{model} should pass through unchanged"

    def test_ollama_with_tag_passes_through(self):
        """Ollama model with tag should pass through"""
        result = _translate_model_name("llama3:8b-instruct-q4_0")
        assert result == "llama3:8b-instruct-q4_0"

    def test_custom_ollama_model_passes_through(self):
        """Custom Ollama model should pass through"""
        result = _translate_model_name("my-custom-model:latest")
        assert result == "my-custom-model:latest"


class TestNonClaudeModels:
    """Test non-Claude, non-Ollama model names"""

    def test_openai_model_passes_through(self):
        """OpenAI model names should pass through"""
        result = _translate_model_name("gpt-4")
        assert result == "gpt-4"

    def test_random_string_passes_through(self):
        """Random string without ':' should pass through"""
        result = _translate_model_name("random-model-name")
        assert result == "random-model-name"


class TestEdgeCases:
    """Test edge cases and boundary conditions"""

    def test_empty_string(self):
        """Empty string should pass through"""
        result = _translate_model_name("")
        assert result == ""

    def test_just_colon(self):
        """Just ':' should pass through (Ollama format detected)"""
        result = _translate_model_name(":")
        assert result == ":"

    def test_claude_prefix_but_has_colon(self):
        """Model starting with 'claude-' but containing ':' should pass through"""
        # This is an edge case - technically invalid but should passthrough
        result = _translate_model_name("claude-model:custom")
        assert result == "claude-model:custom"

    def test_case_sensitivity(self):
        """Model translation should be case-sensitive"""
        # "Claude" vs "claude" - uppercase should not match
        result = _translate_model_name("Claude-3-opus-20240229")
        assert result == "Claude-3-opus-20240229"  # Passes through, not translated


class TestIntegrationWithEnv:
    """Integration tests with environment variable combinations"""

    def test_c_gemini_shell_function_scenario(self):
        """Simulate c-gemini shell function setting DEFAULT_OLLAMA_MODEL"""
        with patch.dict(os.environ, {"DEFAULT_OLLAMA_MODEL": "gemini-3-pro-preview:latest"}):
            # Main agent model
            assert _translate_model_name("claude-sonnet-4-5-20250929") == "gemini-3-pro-preview:latest"
            # Subagent model
            assert _translate_model_name("claude-haiku-4-5-20251001") == "gemini-3-pro-preview:latest"
            # Ollama model passthrough
            assert _translate_model_name("gemini-3-pro-preview:latest") == "gemini-3-pro-preview:latest"

    def test_c_deepseek_shell_function_scenario(self):
        """Simulate c-deepseek shell function setting DEFAULT_OLLAMA_MODEL"""
        with patch.dict(os.environ, {"DEFAULT_OLLAMA_MODEL": "deepseek-v3.1:671b-cloud"}):
            assert _translate_model_name("claude-3-5-sonnet-20241022") == "deepseek-v3.1:671b-cloud"
            assert _translate_model_name("claude-haiku-4-5-20251001") == "deepseek-v3.1:671b-cloud"

    def test_no_env_var_uses_defaults(self):
        """When no ENV var set, should use hardcoded mappings"""
        # Ensure DEFAULT_OLLAMA_MODEL is not set
        env_copy = os.environ.copy()
        env_copy.pop("DEFAULT_OLLAMA_MODEL", None)

        with patch.dict(os.environ, env_copy, clear=True):
            assert _translate_model_name("claude-3-5-sonnet-20241022") == "kimi-k2-thinking:cloud"
            assert _translate_model_name("claude-haiku-4-5-20251001") == "kimi-k2-thinking:cloud"
            assert _translate_model_name("claude-3-opus-20240229") == "gemini-3-pro-preview:latest"
