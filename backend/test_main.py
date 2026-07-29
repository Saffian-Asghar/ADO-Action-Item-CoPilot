import os
import unittest
from unittest.mock import patch

from main import get_provider_settings, parse_llm_response


class MeetingOutputTests(unittest.TestCase):
    def test_provider_settings_default_to_heuristic(self):
        with patch.dict(os.environ, {}, clear=True):
            provider_settings = get_provider_settings()

        self.assertEqual(provider_settings["provider"], "heuristic")
        self.assertEqual(provider_settings["model"], "phi3:latest")

    def test_parse_llm_response_handles_json_code_fence(self):
        payload = '```json\n{"summary": "Done", "decisions": ["Ship"], "action_items": []}\n```'

        result = parse_llm_response(payload)

        self.assertEqual(result["summary"], "Done")
        self.assertEqual(result["decisions"], ["Ship"])


if __name__ == "__main__":
    unittest.main()
