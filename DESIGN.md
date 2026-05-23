# DESIGN - Cost Janitor Architecture Design Note

This design note outlines the hardening, productionisation, scaling, and architectural expansion of the NimbusKart Cost Janitor automation.

---

## 1. Multi-Cloud Architecture Design

To support GCP and Azure without rewriting the core scanning and cost estimation logic, we must decouple the cloud providers' resource representation from the central rules engine. We propose a provider-plugin interface.

### Module Boundaries sketch

```mermaid
graph TD
    CLI[CLI Entry Point: janitor.py] --> Core[Core Engine / Rules Evaluator]
    Core --> Pricing[Pricing Service: constants.py]
    Core --> ProviderAdapter[Provider Adapter Interface]
    
    ProviderAdapter --> AWS_P[AWS Provider Plugin]
    ProviderAdapter --> GCP_P[GCP Provider Plugin]
    ProviderAdapter --> AZR_P[Azure Provider Plugin]
    
    AWS_P --> Boto3[boto3 SDK]
    GCP_P --> GoogleCloudSDK[google-cloud SDK]
    AZR_P --> AzureSDK[azure-mgmt SDK]
```

### Module Responsibilities:
1. **Core Engine (`engine.py`)**: 
   - Orchestrates the execution sequence.
   - Evaluates standardized compliance models (e.g. tag requirements, state thresholds).
   - Generates the standard `report.json` and human-readable Markdowns.
2. **Provider Adapter Interface (`base_provider.py`)**:
   - An abstract base class defining standard return models.
   - Abstract methods: `discover_volumes()`, `discover_instances()`, `discover_ips()`, `delete_resource(resource_id, resource_type)`.
3. **Cloud Provider Plugins (`providers/`)**:
   - Implement the adapter interface.
   - Convert cloud-specific API shapes (e.g. GCP GCE Instance or Azure VM metadata) into standard internal JSON shapes: `Resource(id, type, state, size_gb, launch_time, tags_dict)`.
4. **Unified Schema Model (`models.py`)**:
   - Pydantic models for resources and findings to guarantee strict schema adherence.

---

## 2. Security & IAM Permissions

Adhering to the Principle of Least Privilege, the Cost Janitor uses distinct, minimal IAM roles depending on the mode of operation.

### Dry-Run Mode vs. Delete Mode Permissions
* **`--dry-run` Mode**: Requires only metadata read/describe access. Absolutely zero destructive or modification permissions.
* **`--delete` Mode**: Requires metadata read permissions plus targeted delete/release/terminate permissions for specific resource types.

### Minimal IAM Policy (JSON) for Read-Only Dry-Run Mode
This policy restricts the Janitor exclusively to reading metadata necessary for evaluating EC2, EBS, and Elastic IP waste:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "CostJanitorReadOnlyEC2Metadata",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeVolumes",
        "ec2:DescribeInstances",
        "ec2:DescribeAddresses",
        "ec2:DescribeTags"
      ],
      "Resource": "*"
    }
  ]
}
```

---

## 3. Production Safety Net & Guardrails

Naïve, automatic resource deletion in production environments is highly dangerous. We detail two specific failure modes and how to prevent them:

### Failure Mode 1: Deletion of "Stateful" Orphaned EBS Volumes
* **The Risk**: An EBS volume might be in `"available"` (unattached) state because a developer was performing a database upgrade, migrating state, or restoring from a snapshot. The volume is unattached but holds crucial persistent data. Naïve deletion leads to catastrophic data loss.
* **Guardrails**:
  1. **Enforce Mandatory Snapshots**: Configure the Janitor to invoke `ec2:CreateSnapshot` before executing the volume deletion, retaining the snapshot for 7 days.
  2. **Volume Age Threshold**: Introduce an age grace-period (e.g., volume must be unattached for > 7 days, tracked by checking the volume state change timestamp via CloudTrail).

### Failure Mode 2: "Tag Cascade" Outage (Missing Tags Deletion)
* **The Risk**: A critical infrastructure component (e.g., an core internal router, NAT Gateway, or database replica) is provisioned via an ad-hoc process or imported manually without required tags (`Project`, `Owner`). If the Janitor naively prunes untagged resources, it causes cascading system outages.
* **Guardrails**:
  1. **Classification Separation**: Split findings from missing tags from structural orphans. Set `safe_to_auto_delete: false` on untagged resources.
  2. **Opt-In Deletion Policy**: Untagged resources are ONLY flagged in report mode for manual review. Deletion is completely disallowed unless a resource is explicitly marked with `AutoPrune=true`.

---

## 4. Observability & FinOps Telemetry

To ensure continuous accountability, we recommend publishing telemetry metrics directly to Datadog or CloudWatch.

| Metric Name | Source | Telemetry Alert Threshold | Alert Target |
| :--- | :--- | :--- | :--- |
| `finops.janitor.monthly_waste_usd` | Janitor CLI Output Summary | Alert if waste exceeds `$500.00` | Slack & PagerDuty |
| `finops.janitor.deleted_resources.count` | Janitor Execution Logs | Alert on > 50 deletions in a single run (potential run-away logic) | PagerDuty (Sev-1) |
| `finops.janitor.error.count` | CLI Execution Exceptions | Alert if count > 0 (script crashed/throttled) | DevOps On-Call |
| `finops.janitor.protected_resources.count` | Janitor Scan Registry | Alert if protected count > 200 (detect tag abuse to bypass FinOps controls) | FinOps Manager |

---

## 5. What We Did Not Build (Scoping Context)

For this initial iteration, we consciously chose to omit the following:
1. **CloudTrail Verification for EBS Unattached Duration**: The script calculates volume age based on `CreateTime`, not state transition time. We omitted this because checking the transition time requires scanning CloudTrail event logs, which adds significant SDK latency, API costs, and setup complexity.
2. **Auto-snapshots before deletion**: Implementing automated backup snapshots prior to deleting EBS volumes was left out to keep the script's execution time fast and avoid incurring AWS snapshot costs.
3. **Multi-Region Scanning Orchestration**: The Janitor currently processes one region at a time. Multi-region support was omitted in favor of running separate pipeline executions, which simplifies the permissions structure and avoids complex thread management.