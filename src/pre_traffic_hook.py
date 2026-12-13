import json
import os
import boto3

lambda_client = boto3.client("lambda")
codedeploy_client = boto3.client("codedeploy")


def handler(event, context):
    deployment_id = event["DeploymentId"]
    lifecycle_event_hook_execution_id = event["LifecycleEventHookExecutionId"]
    new_function_version = os.environ["NEW_VERSION"]

    status = "Failed"
    try:
        # Smoke-test the newly deployed Lambda version directly before shifting user traffic
        test_event = {"httpMethod": "OPTIONS"}
        response = lambda_client.invoke(
            FunctionName=new_function_version,
            InvocationType="RequestResponse",
            Payload=json.dumps(test_event),
        )
        payload = json.loads(response["Payload"].read().decode("utf-8"))

        if response.get("StatusCode") == 200 and payload.get("statusCode") == 200 and "FunctionError" not in response:
            print(f"PreTraffic validation passed for {new_function_version}")
            status = "Succeeded"
        else:
            print(f"PreTraffic validation failed: {payload}")
    except Exception as exc:
        print(f"PreTraffic exception: {exc}")
        status = "Failed"

    codedeploy_client.put_lifecycle_event_hook_execution_status(
        deploymentId=deployment_id,
        lifecycleEventHookExecutionId=lifecycle_event_hook_execution_id,
        status=status,
    )
    return {"status": status}