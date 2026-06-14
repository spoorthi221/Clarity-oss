import unittest
import sys
import types
from pathlib import Path

try:
    from fastapi import HTTPException
except ModuleNotFoundError:
    class HTTPException(Exception):
        def __init__(self, status_code: int, detail: str):
            super().__init__(detail)
            self.status_code = status_code
            self.detail = detail

    fastapi_stub = types.ModuleType("fastapi")
    fastapi_stub.HTTPException = HTTPException
    sys.modules["fastapi"] = fastapi_stub

sys.path.insert(0, str(Path(__file__).resolve().parent / "services"))

from chat_identity import resolve_effective_user_id


class ChatIdentityTests(unittest.TestCase):
    def test_anonymous_request_cannot_set_user_id(self):
        self.assertIsNone(resolve_effective_user_id("victim_uid", None))

    def test_authenticated_request_uses_token_uid(self):
        self.assertEqual(resolve_effective_user_id(None, "token_uid"), "token_uid")
        self.assertEqual(resolve_effective_user_id("token_uid", "token_uid"), "token_uid")

    def test_authenticated_request_cannot_impersonate_other_user(self):
        with self.assertRaises(HTTPException) as exc:
            resolve_effective_user_id("victim_uid", "attacker_uid")
        self.assertEqual(exc.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
