import json
import unittest
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError

from frontend.api_client import ApiError, PintappApi


class PintappApiTests(unittest.TestCase):
    @patch("frontend.api_client.urlopen")
    def test_add_to_fitting_sends_session_token_and_json(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = b'{"garment_id":7,"name":"Camisa"}'

        result = PintappApi().add_to_fitting("secret-token", 7)

        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("X-session-token"), "secret-token")
        self.assertEqual(
            json.loads(request.data),
            {"garment_id": 7, "replace": False},
        )
        self.assertEqual(result["garment_id"], 7)

    @patch("frontend.api_client.urlopen")
    def test_api_error_preserves_backend_code_and_details(self, urlopen):
        body = json.dumps({
            "error": {
                "code": "zone_occupied",
                "message": "La zona ya está ocupada.",
                "details": {"blocked_by": [3]},
            }
        }).encode("utf-8")
        urlopen.side_effect = HTTPError(
            "http://127.0.0.1:8000/api/v1/sessions/me/fitting",
            409,
            "Conflict",
            None,
            BytesIO(body),
        )

        with self.assertRaises(ApiError) as raised:
            PintappApi().add_to_fitting("secret-token", 7)

        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(raised.exception.code, "zone_occupied")
        self.assertEqual(raised.exception.details, {"blocked_by": [3]})


if __name__ == "__main__":
    unittest.main()
