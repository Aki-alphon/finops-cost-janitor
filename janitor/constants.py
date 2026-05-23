"""
Pricing constants for Cost Janitor.
Sources:
- EBS gp3: $0.08 per GB-month. Source: https://aws.amazon.com/ebs/pricing/
- EBS gp2: $0.10 per GB-month. Source: https://aws.amazon.com/ebs/pricing/
- EC2 t3.micro Linux On-Demand: $0.0104 per hour ($7.592 per month based on average 730 hours). Source: https://aws.amazon.com/ec2/pricing/on-demand/
- Unassociated Elastic IP: $0.005 per hour ($3.65 per month based on average 730 hours). Source: https://aws.amazon.com/ec2/pricing/on-demand/
"""

# Average number of hours in a month (365 days * 24 hours / 12 months = 730 hours)
HOURS_IN_MONTH = 730

# Cost per GB-month for different EBS volume types
EBS_GB_MONTH_PRICING = {
    "gp3": 0.08,
    "gp2": 0.10,
    "io1": 0.125,
    "io2": 0.125,
    "standard": 0.05,
    "sc1": 0.015,
    "st1": 0.045,
}

# Default EBS pricing if volume type not found
EBS_DEFAULT_GB_MONTH_PRICING = 0.08

# EC2 instance hourly pricing map
EC2_HOURLY_PRICING = {
    "t3.micro": 0.0104,
    "t3.nano": 0.0052,
    "t3.small": 0.0208,
    "t3.medium": 0.0416,
    "t2.micro": 0.0116,
    "t2.nano": 0.0058,
}

# Default EC2 hourly pricing (t3.micro)
EC2_DEFAULT_HOURLY_PRICING = 0.0104

# Unassociated Elastic IP hourly pricing
UNASSOCIATED_EIP_HOURLY_PRICING = 0.005
