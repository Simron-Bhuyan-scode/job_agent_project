import json
import unittest
from unittest.mock import patch, MagicMock
from local_llm import LocalLLM, OllamaError

class LocalLLMTests(unittest.TestCase):
    @patch("local_llm.requests.post")
    def test_chat_json_uses_localhost_and_disables_thinking(self, post):
        response = MagicMock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"message":{"content":'{"status":"OK"}'}}
        post.return_value = response
        result = LocalLLM().chat_json("system", "prompt", {"type":"object"})
        self.assertEqual(result, {"status":"OK"})
        args, kwargs = post.call_args
        self.assertEqual(args[0], "http://127.0.0.1:11434/api/chat")
        self.assertFalse(kwargs["json"]["think"])
        self.assertEqual(kwargs["json"]["format"], {"type":"object"})

    @patch("local_llm.requests.post")
    def test_invalid_json_raises_actionable_error(self, post):
        response = MagicMock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"message":{"content":"not json"}}
        post.return_value = response
        with self.assertRaises(OllamaError):
            LocalLLM().chat_json("system", "prompt")

if __name__ == "__main__":
    unittest.main()
