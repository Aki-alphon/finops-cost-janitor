# Cost Janitor Scan Report - us-east-1
**Timestamp:** 2026-05-21T10:43:52.923139Z | **Account:** `123456789012`

## Summary Metrics
- **Total Orphans Detected:** 4
- **Estimated Monthly Waste (USD):** **$13.30**

## Detailed Findings
| Resource ID                  | Type       | Reason                                                    |   Age (Days) | Est. Monthly Cost   | Protected   | Auto-Delete   |
|------------------------------|------------|-----------------------------------------------------------|--------------|---------------------|-------------|---------------|
| `vol-6aac0e4e69001a48f`      | ebs_volume | unattached                                                |            0 | $1.00               | ❌ No        | ❌ No          |
| `vol-e16815a71eae16b6f`      | ebs_volume | unattached                                                |            0 | $5.00               | 🛡️ Yes      | ❌ No          |
| `eipalloc-8de1c3fae951164ec` | elastic_ip | unassociated                                              |            0 | $3.65               | ❌ No        | ✅ Yes         |
| `eipalloc-e8de1f96abd576e29` | elastic_ip | unassociated and missing_required_tags(Environment,Owner) |            0 | $3.65               | ❌ No        | ✅ Yes         |

---
*Report generated automatically by NimbusKart Cost Janitor.*