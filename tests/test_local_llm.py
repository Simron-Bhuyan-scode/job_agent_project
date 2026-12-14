import json
import unittest
from unittest.mock import patch, MagicMock
from local_llm import LocalLLM, OllamaError, parse_json_response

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


    def test_parse_json_from_markdown_fence(self):
        self.assertEqual(parse_json_response('Here is JSON:\n```json\n{"facts": []}\n```'), {"facts": []})

    def test_parse_json_after_qwen_commentary(self):
        self.assertEqual(parse_json_response('Thinking...\\nFinal answer: {"facts":[{"field":"name"}]}'), {"facts":[{"field":"name"}]})

    def test_rejects_response_without_json(self):
        with self.assertRaises(OllamaError):
            parse_json_response("I cannot provide structured output.")

if __name__ == "__main__":
    unittest.main()
