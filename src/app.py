import json
import os
import uuid
from datetime import datetime, timezone
import boto3
from botocore.exceptions import ClientError

dynamodb = boto3.resource("dynamodb")
TABLE_NAME = os.environ.get("TABLE_NAME", "StudentFeedbackTable")
APP_VERSION = os.environ.get("APP_VERSION", "v1.0.0")
SIMULATE_ERROR = os.environ.get("SIMULATE_ERROR", "false").lower() == "true"


def build_response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "GET,POST,DELETE,OPTIONS",
            "Access-Control-Expose-Headers": "X-App-Version",
            "X-App-Version": APP_VERSION,
        },
        "body": json.dumps(body),
    }


def lambda_handler(event, context):
    if event.get("httpMethod") == "OPTIONS":
        return build_response(200, {"message": "OK"})

    # Deliberate fault flag to demonstrate Canary Auto-Rollback during live evaluation
    if SIMULATE_ERROR:
        raise RuntimeError(f"Critical failure simulated in {APP_VERSION}!")

    method = event.get("httpMethod", "")
    path_params = event.get("pathParameters") or {}
    feedback_id = path_params.get("id")
    table = dynamodb.Table(TABLE_NAME)

    try:
        if method == "POST":
            body = json.loads(event.get("body") or "{}")
            student_name = str(body.get("student_name", "")).strip()
            course_code = str(body.get("course_code", "IT317E")).strip()
            comment = str(body.get("comment", "")).strip()
            rating = body.get("rating")

            if not student_name or not comment or rating is None:
                return build_response(400, {"error": "student_name, comment, and rating are required"})

            rating_int = int(rating)
            if rating_int < 1 or rating_int > 5:
                return build_response(400, {"error": "rating must be between 1 and 5"})

            item = {
                "feedback_id": str(uuid.uuid4()),
                "student_name": student_name,
                "course_code": course_code,
                "comment": comment,
                "rating": rating_int,
                "version": APP_VERSION,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            table.put_item(Item=item)
            return build_response(201, {"message": "Feedback created", "version": APP_VERSION, "data": item})

        elif method == "GET" and feedback_id:
            res = table.get_item(Key={"feedback_id": feedback_id})
            item = res.get("Item")
            if not item:
                return build_response(404, {"error": "Feedback not found"})
            item["rating"] = int(item["rating"])
            return build_response(200, {"version": APP_VERSION, "data": item})

        elif method == "GET":
            res = table.scan(Limit=50)
            items = res.get("Items", [])
            for item in items:
                if "rating" in item:
                    item["rating"] = int(item["rating"])
            items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return build_response(200, {"version": APP_VERSION, "count": len(items), "data": items})

        elif method == "DELETE" and feedback_id:
            table.delete_item(Key={"feedback_id": feedback_id})
            return build_response(200, {"message": f"Feedback {feedback_id} deleted", "version": APP_VERSION})

        return build_response(405, {"error": f"Unsupported method {method}"})

    except ClientError as exc:
        print(f"DynamoDB ClientError: {exc}")
        return build_response(500, {"error": "Database operation failed"})