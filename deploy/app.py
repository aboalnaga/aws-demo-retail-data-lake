#!/usr/bin/env python3

import aws_cdk as cdk

from retail_lake_stack import RetailDataLakeStack

app = cdk.App()

RetailDataLakeStack(
    app,
    "RetailDataLakeStack",
    bucket_name="DataLakeBucket",
    description="Serverless retail data lake project",
)

app.synth()
