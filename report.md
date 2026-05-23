# Cost Janitor Scan Report - us-east-1
**Timestamp:** 2026-05-23T17:34:41.286175Z | **Account:** `000000000000`

## Summary Metrics
- **Total Orphans Detected:** 7
- **Estimated Monthly Waste (USD):** **$14.55**

## Detailed Findings
| Resource ID         | Type       | Reason                                           |   Age (Days) | Est. Monthly Cost   | Protected   | Auto-Delete   |
|---------------------|------------|--------------------------------------------------|--------------|---------------------|-------------|---------------|
| `vol-88e7f936`      | ebs_volume | unattached                                       |            0 | $1.20               | 🛡️ Yes      | ❌ No          |
| `vol-4756b8e6`      | ebs_volume | unattached                                       |            0 | $0.80               | ❌ No        | ❌ No          |
| `vol-e6af85dc`      | ebs_volume | missing_required_tags(Project,Environment,Owner) |            0 | $0.80               | ❌ No        | ❌ No          |
| `vol-b0dfbcf2`      | ebs_volume | missing_required_tags(Project,Environment,Owner) |            0 | $0.80               | ❌ No        | ❌ No          |
| `eipalloc-f2c4725c` | elastic_ip | unassociated                                     |            0 | $3.65               | ❌ No        | ✅ Yes         |
| `eipalloc-1539e8a9` | elastic_ip | unassociated and missing_required_tags(Owner)    |            0 | $3.65               | ❌ No        | ✅ Yes         |
| `eipalloc-15fdd703` | elastic_ip | unassociated                                     |            0 | $3.65               | 🛡️ Yes      | ✅ Yes         |

---
*Report generated automatically by NimbusKart Cost Janitor.*