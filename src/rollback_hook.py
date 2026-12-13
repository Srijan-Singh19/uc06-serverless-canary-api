import os
import boto3

lambda_client = boto3.client("lambda")
FUNCTION_NAME = os.environ["TARGET_FUNCTION_NAME"]
ALIAS_NAME = os.environ.get("TARGET_ALIAS", "live")


def handler(event, context):
    print(f"CloudWatch Alarm triggered rollback for {FUNCTION_NAME}:{ALIAS_NAME}")
    print(f"Alarm Event: {event}")

    # Reset RoutingConfig to empty dict so 100% traffic snaps back to primary stable version
    response = lambda_client.update_alias(
        FunctionName=FUNCTION_NAME,
        Name=ALIAS_NAME,
        RoutingConfig={"AdditionalVersionWeights": {}},
    )
    print(f"Rollback complete. Alias now routes 100% to Version {response['FunctionVersion']}")
    return {"status": "RolledBack", "stable_version": response["FunctionVersion"]}