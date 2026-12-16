import os
import unittest
from unittest.mock import patch

from apps.sentience_gpt.server import provider_config


class ProviderConfigTests(unittest.TestCase):
    def test_prefers_openrouter_by_default_when_multiple_keys_exist(self):
        env = {
            "OPENROUTER_API_KEY": "or-secret",
            "GEMINI_API_KEY": "gem-secret",
            "OPENAI_API_KEY": "oa-secret",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = provider_config()
        self.assertEqual(cfg["provider"], "openrouter")
        self.assertEqual(cfg["api_key"], "or-secret")
        self.assertEqual(cfg["base_url"], "https://openrouter.ai/api/v1")

    def test_explicit_provider_selection(self):
        env = {
            "SENTIENCE_LLM_PROVIDER": "gemini",
            "GEMINI_API_KEY": "gem-secret",
            "GEMINI_MODEL": "gemini-test-model",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = provider_config()
        self.assertEqual(cfg["provider"], "gemini")
        self.assertEqual(cfg["model"], "gemini-test-model")

    def test_custom_openai_compatible_endpoint(self):
        env = {
            "SENTIENCE_LLM_API_KEY": "custom-secret",
            "SENTIENCE_LLM_BASE_URL": "https://example.invalid/v1",
            "SENTIENCE_LLM_MODEL": "test-model",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = provider_config()
        self.assertEqual(cfg["provider"], "custom")
        self.assertEqual(cfg["base_url"], "https://example.invalid/v1")

    def test_missing_provider_fails_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                provider_config()


if __name__ == "__main__":
    unittest.main()
