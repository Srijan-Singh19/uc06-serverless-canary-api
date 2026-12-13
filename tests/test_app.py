import json
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))
from app import lambda_handler


class TestFeedbackApi(unittest.TestCase):
    def test_options_cors_returns_200(self):
        res = lambda_handler({"httpMethod": "OPTIONS"}, None)
        self.assertEqual(res["statusCode"], 200)

    def test_missing_fields_returns_400(self):
        event = {"httpMethod": "POST", "body": json.dumps({"student_name": "Srijan"})}
        res = lambda_handler(event, None)
        self.assertEqual(res["statusCode"], 400)

    def test_invalid_rating_returns_400(self):
        event = {
            "httpMethod": "POST",
            "body": json.dumps({
                "student_name": "Srijan",
                "course_code": "IT317E",
                "comment": "Awesome DevOps pipeline!",
                "rating": 8,
            }),
        }
        res = lambda_handler(event, None)
        self.assertEqual(res["statusCode"], 400)

    def test_unsupported_method_returns_405(self):
        res = lambda_handler({"httpMethod": "PATCH"}, None)
        self.assertEqual(res["statusCode"], 405)


if __name__ == "__main__":
    unittest.main()