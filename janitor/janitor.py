#!/usr/bin/env python3
"""
Cost Janitor for NimbusKart.
Detects and cleans up orphaned AWS resources to prevent waste.
"""

import sys
import os
import json
import re
from datetime import datetime, timezone
import logging
import click
import boto3
from botocore.exceptions import ClientError
from tabulate import tabulate

# Import cost constants
try:
    from constants import (
        EBS_GB_MONTH_PRICING,
        EBS_DEFAULT_GB_MONTH_PRICING,
        EC2_HOURLY_PRICING,
        EC2_DEFAULT_HOURLY_PRICING,
        UNASSOCIATED_EIP_HOURLY_PRICING,
        HOURS_IN_MONTH,
    )
except ImportError:
    from janitor.constants import (
        EBS_GB_MONTH_PRICING,
        EBS_DEFAULT_GB_MONTH_PRICING,
        EC2_HOURLY_PRICING,
        EC2_DEFAULT_HOURLY_PRICING,
        UNASSOCIATED_EIP_HOURLY_PRICING,
        HOURS_IN_MONTH,
    )

# Setup Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("cost-janitor")

# Required tags for cost attribution
REQUIRED_TAGS = ["Project", "Environment", "Owner"]


def get_session(endpoint_url=None, region_name="us-east-1"):
    """
    Returns a configured boto3 session with optional LocalStack endpoint overrides.
    """
    env_endpoint = os.environ.get("AWS_ENDPOINT_URL")
    if env_endpoint and not endpoint_url:
        endpoint_url = env_endpoint

    if not endpoint_url and os.environ.get("LOCALSTACK_HOSTNAME"):
        endpoint_url = f"http://{os.environ.get('LOCALSTACK_HOSTNAME')}:4566"

    session = boto3.Session(region_name=region_name)
    return session, endpoint_url


def parse_tags(tags_list):
    """
    Converts a list of boto3 tags [{"Key": "k", "Value": "v"}] to a dictionary.
    """
    if not tags_list:
        return {}
    return {tag["Key"]: tag["Value"] for tag in tags_list}


def check_tag_compliance(tags_dict):
    """
    Checks if a tag dictionary has all required tags and returns missing tags.
    """
    missing = []
    compliance_dict = {}
    for required in REQUIRED_TAGS:
        val = tags_dict.get(required)
        compliance_dict[required] = val
        if val is None or val.strip() == "":
            missing.append(required)
    return len(missing) == 0, compliance_dict, missing


def parse_ec2_stopped_duration(state_transition_reason):
    """
    Parses the StateTransitionReason (e.g. "User initiated (2026-05-21 10:00:00 GMT)")
    to extract the stopped timestamp and compute stopped duration in days.
    """
    if not state_transition_reason:
        return None

    match = re.search(r"\(([^)]+)\)", state_transition_reason)
    if not match:
        return None

    timestamp_str = match.group(1)
    timestamp_str = re.sub(r"\s*(GMT|UTC|Z)", "", timestamp_str).strip()

    formats = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M:%S %Z",
        "%Y-%m-%dT%H:%M:%S",
    ]

    for fmt in formats:
        try:
            dt = datetime.strptime(timestamp_str, fmt).replace(tzinfo=timezone.utc)
            now = datetime.now(timezone.utc)
            return max(0, (now - dt).days)
        except ValueError:
            continue
    return None


def calculate_ebs_monthly_cost(volume_size_gb, volume_type):
    """
    Calculates monthly estimated cost for EBS volume.
    """
    price_per_gb = EBS_GB_MONTH_PRICING.get(volume_type, EBS_DEFAULT_GB_MONTH_PRICING)
    return float(volume_size_gb * price_per_gb)


def calculate_ec2_monthly_cost(instance_type):
    """
    Calculates monthly estimated cost for an idle/stopped EC2 instance.
    """
    hourly_rate = EC2_HOURLY_PRICING.get(instance_type, EC2_DEFAULT_HOURLY_PRICING)
    return float(hourly_rate * HOURS_IN_MONTH)


def calculate_eip_monthly_cost():
    """
    Calculates monthly estimated cost for an unassociated Elastic IP.
    """
    return float(UNASSOCIATED_EIP_HOURLY_PRICING * HOURS_IN_MONTH)


@click.command()
@click.option(
    "--dry-run",
    is_flag=True,
    default=True,
    help="Scan resources and output report, but do not delete (default behavior).",
)
@click.option(
    "--delete",
    is_flag=True,
    default=False,
    help="Perform live deletion/cleanup of discovered eligible orphans.",
)
@click.option(
    "--region",
    default="us-east-1",
    envvar="AWS_DEFAULT_REGION",
    help="AWS Region to scan (default: us-east-1).",
)
@click.option(
    "--endpoint-url",
    default=None,
    help="Custom AWS Endpoint URL (primarily for LocalStack).",
)
@click.option(
    "--stopped-days-threshold",
    default=14,
    type=int,
    help="Number of days an EC2 instance can be stopped before being flagged as orphan (default: 14).",
)
@click.option(
    "--output-json",
    default="report.json",
    help="Output file path for the JSON format report (default: report.json).",
)
@click.option(
    "--output-markdown",
    default="report.md",
    help="Output file path for the human-readable Markdown summary (default: report.md).",
)
def main(
    dry_run,
    delete,
    region,
    endpoint_url,
    stopped_days_threshold,
    output_json,
    output_markdown,
):
    """
    Cost Janitor scans an AWS account/LocalStack in a specific region, identifies
    wasted/orphaned resources, estimates monthly costs, and prunes them safely.
    """
    if delete:
        dry_run = False
        logger.info("⚡ RUNNING IN --delete MODE. Eligible unprotected orphans will be deleted!")
    else:
        logger.info("🔍 RUNNING IN --dry-run MODE (default). No resources will be deleted.")

    session, endpoint_url = get_session(endpoint_url, region)
    logger.info(f"Target Region: {region}")
    if endpoint_url:
        logger.info(f"Target AWS Endpoint: {endpoint_url}")

    try:
        ec2_client = session.client("ec2", endpoint_url=endpoint_url, region_name=region)
        sts_client = session.client("sts", endpoint_url=endpoint_url, region_name=region)
    except Exception as e:
        logger.error(f"Failed to initialize AWS clients: {e}")
        sys.exit(2)

    try:
        caller_identity = sts_client.get_caller_identity()
        account_id = caller_identity.get("Account", "000000000000")
    except ClientError as ce:
        logger.warning(f"Could not retrieve caller identity (possible LocalStack mock limits): {ce}")
        account_id = "000000000000"

    scan_timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    findings = []
    total_orphans = 0
    estimated_monthly_waste = 0.0

    # 1. EBS Volume Audit
    logger.info("Scanning for unattached EBS volumes...")
    try:
        volumes_response = ec2_client.describe_volumes()
        for vol in volumes_response.get("Volumes", []):
            vol_id = vol.get("VolumeId")
            state = vol.get("State")
            size_gb = vol.get("Size", 0)
            vol_type = vol.get("VolumeType", "gp3")
            tags_list = vol.get("Tags", [])
            tags_dict = parse_tags(tags_list)

            compliant, compliance_dict, missing_tags = check_tag_compliance(tags_dict)
            is_unattached = state == "available"

            if is_unattached or not compliant:
                reasons = []
                suggested_action = "keep"
                safe_to_auto_delete = False  # Safety net for stateful resources

                if is_unattached:
                    reasons.append("unattached")
                    suggested_action = "delete"
                if not compliant:
                    reasons.append(f"missing_required_tags({','.join(missing_tags)})")

                create_time = vol.get("CreateTime")
                age_days = 0
                if create_time:
                    age_days = (datetime.now(timezone.utc) - create_time).days

                monthly_cost = calculate_ebs_monthly_cost(size_gb, vol_type)
                is_protected = tags_dict.get("Protected", "").lower() == "true"

                findings.append({
                    "resource_id": vol_id,
                    "resource_type": "ebs_volume",
                    "reason": " and ".join(reasons),
                    "age_days": age_days,
                    "estimated_monthly_cost_usd": monthly_cost,
                    "tags": compliance_dict,
                    "suggested_action": suggested_action,
                    "safe_to_auto_delete": safe_to_auto_delete,
                    "is_protected": is_protected,
                    "original_tags": tags_dict,
                })
                total_orphans += 1
                estimated_monthly_waste += monthly_cost
    except Exception as e:
        logger.error(f"Error scanning EBS volumes: {e}")

    # 2. EC2 Stopped Server Audit
    logger.info(f"Scanning for EC2 instances stopped for > {stopped_days_threshold} days...")
    try:
        instances_response = ec2_client.describe_instances()
        for reservation in instances_response.get("Reservations", []):
            for inst in reservation.get("Instances", []):
                inst_id = inst.get("InstanceId")
                state = inst.get("State", {}).get("Name")
                inst_type = inst.get("InstanceType", "t3.micro")
                tags_list = inst.get("Tags", [])
                tags_dict = parse_tags(tags_list)

                compliant, compliance_dict, missing_tags = check_tag_compliance(tags_dict)
                is_stopped_too_long = False
                stopped_days = 0

                if state == "stopped":
                    transition_reason = inst.get("StateTransitionReason", "")
                    duration = parse_ec2_stopped_duration(transition_reason)
                    if duration is not None:
                        stopped_days = duration
                    else:
                        launch_time = inst.get("LaunchTime")
                        if launch_time:
                            stopped_days = (datetime.now(timezone.utc) - launch_time).days

                    if stopped_days > stopped_days_threshold:
                        is_stopped_too_long = True

                if is_stopped_too_long or not compliant:
                    reasons = []
                    suggested_action = "keep"

                    if is_stopped_too_long:
                        reasons.append("stopped_too_long")
                        suggested_action = "delete"
                    if not compliant:
                        reasons.append(f"missing_required_tags({','.join(missing_tags)})")

                    monthly_cost = calculate_ec2_monthly_cost(inst_type)
                    is_protected = tags_dict.get("Protected", "").lower() == "true"

                    findings.append({
                        "resource_id": inst_id,
                        "resource_type": "ec2_instance",
                        "reason": " and ".join(reasons),
                        "age_days": stopped_days,
                        "estimated_monthly_cost_usd": monthly_cost,
                        "tags": compliance_dict,
                        "suggested_action": suggested_action,
                        "safe_to_auto_delete": False,  # Never auto-terminate stopped servers
                        "is_protected": is_protected,
                        "original_tags": tags_dict,
                    })
                    total_orphans += 1
                    estimated_monthly_waste += monthly_cost
    except Exception as e:
        logger.error(f"Error scanning EC2 instances: {e}")

    # 3. Elastic IP Audit
    logger.info("Scanning for unassociated Elastic IPs...")
    try:
        eips_response = ec2_client.describe_addresses()
        for address in eips_response.get("Addresses", []):
            alloc_id = address.get("AllocationId", address.get("PublicIp"))
            association_id = address.get("AssociationId")
            tags_list = address.get("Tags", [])
            tags_dict = parse_tags(tags_list)

            compliant, compliance_dict, missing_tags = check_tag_compliance(tags_dict)
            is_unassociated = association_id is None

            if is_unassociated or not compliant:
                reasons = []
                suggested_action = "keep"
                safe_to_auto_delete = is_unassociated  # Stateless EIPs are safe to release if idle

                if is_unassociated:
                    reasons.append("unassociated")
                    suggested_action = "delete"
                if not compliant:
                    reasons.append(f"missing_required_tags({','.join(missing_tags)})")

                age_days = 0
                monthly_cost = calculate_eip_monthly_cost()
                is_protected = tags_dict.get("Protected", "").lower() == "true"

                findings.append({
                    "resource_id": alloc_id,
                    "resource_type": "elastic_ip",
                    "reason": " and ".join(reasons),
                    "age_days": age_days,
                    "estimated_monthly_cost_usd": monthly_cost,
                    "tags": compliance_dict,
                    "suggested_action": suggested_action,
                    "safe_to_auto_delete": safe_to_auto_delete,
                    "is_protected": is_protected,
                    "original_tags": tags_dict,
                })
                total_orphans += 1
                estimated_monthly_waste += monthly_cost
    except Exception as e:
        logger.error(f"Error scanning Elastic IPs: {e}")

    # 4. Deletion Execution Block
    deleted_resources = []
    skipped_resources = []

    if not dry_run:
        logger.info("Executing deletion of eligible orphans...")
        for finding in findings:
            res_id = finding["resource_id"]
            res_type = finding["resource_type"]
            suggested_action = finding["suggested_action"]
            is_protected = finding["is_protected"]

            if suggested_action == "delete":
                if is_protected:
                    logger.info(f"🛡️ Skipping protected resource: {res_type} ({res_id})")
                    skipped_resources.append(res_id)
                    continue

                try:
                    if res_type == "ebs_volume":
                        logger.info(f"🗑️ Deleting EBS Volume: {res_id}...")
                        ec2_client.delete_volume(VolumeId=res_id)
                        deleted_resources.append(res_id)
                    elif res_type == "ec2_instance":
                        logger.info(f"🗑️ Terminating EC2 Instance: {res_id}...")
                        ec2_client.terminate_instances(InstanceIds=[res_id])
                        deleted_resources.append(res_id)
                    elif res_type == "elastic_ip":
                        logger.info(f"🗑️ Releasing Elastic IP (AllocationId): {res_id}...")
                        if res_id.startswith("eipalloc-"):
                            ec2_client.release_address(AllocationId=res_id)
                        else:
                            ec2_client.release_address(PublicIp=res_id)
                        deleted_resources.append(res_id)
                except Exception as ex:
                    logger.error(f"❌ Failed to delete {res_type} ({res_id}): {ex}")
                    skipped_resources.append(res_id)

    # 5. Output Report Compiling
    report_data = {
        "scan_timestamp": scan_timestamp,
        "account_id": account_id,
        "region": region,
        "summary": {
            "total_orphans": total_orphans,
            "estimated_monthly_waste_usd": float(round(estimated_monthly_waste, 2)),
        },
        "findings": [
            {
                "resource_id": f["resource_id"],
                "resource_type": f["resource_type"],
                "reason": f["reason"],
                "age_days": f["age_days"],
                "estimated_monthly_cost_usd": float(round(f["estimated_monthly_cost_usd"], 2)),
                "tags": f["tags"],
                "suggested_action": f["suggested_action"],
                "safe_to_auto_delete": f["safe_to_auto_delete"],
            }
            for f in findings
        ],
    }

    try:
        with open(output_json, "w") as jf:
            json.dump(report_data, jf, indent=2)
        logger.info(f"Saved JSON report to {output_json}")
    except Exception as e:
        logger.error(f"Failed to write JSON report: {e}")

    # Generate Markdown Summary
    md_lines = [
        f"# Cost Janitor Scan Report - {region}",
        f"**Timestamp:** {scan_timestamp} | **Account:** `{account_id}`",
        "",
        "## Summary Metrics",
        f"- **Total Orphans Detected:** {total_orphans}",
        f"- **Estimated Monthly Waste (USD):** **${estimated_monthly_waste:.2f}**",
        "",
    ]

    if not dry_run:
        md_lines.extend([
            "## Cleanup Actions Performed",
            f"- **Successfully Deleted/Pruned:** {len(deleted_resources)} resources",
            f"- **Skipped (Protected or Failed):** {len(skipped_resources)} resources",
            "",
        ])

    if findings:
        md_lines.append("## Detailed Findings")
        table_headers = ["Resource ID", "Type", "Reason", "Age (Days)", "Est. Monthly Cost", "Protected", "Auto-Delete"]
        table_rows = []
        for f in findings:
            protection_status = "🛡️ Yes" if f["is_protected"] else "❌ No"
            autodelete_status = "✅ Yes" if f["safe_to_auto_delete"] else "❌ No"
            table_rows.append([
                f"`{f['resource_id']}`",
                f["resource_type"],
                f["reason"],
                f["age_days"],
                f"${f['estimated_monthly_cost_usd']:.2f}",
                protection_status,
                autodelete_status,
            ])
        md_lines.append(tabulate(table_rows, headers=table_headers, tablefmt="github"))
    else:
        md_lines.append("🎉 **No cost anomalies or orphaned resources detected in this run!**")

    md_lines.append("\n---\n*Report generated automatically by NimbusKart Cost Janitor.*")

    try:
        with open(output_markdown, "w") as mf:
            mf.write("\n".join(md_lines))
        logger.info(f"Saved Markdown summary to {output_markdown}")
    except Exception as e:
        logger.error(f"Failed to write Markdown summary: {e}")

    # Fail pipeline in dry-run mode if waste is found
    if dry_run and total_orphans > 0:
        logger.warning(f"Found {total_orphans} orphans in dry-run mode. Exiting with non-zero code.")
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
