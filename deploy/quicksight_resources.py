from aws_cdk import Stack, aws_iam, aws_quicksight
from constructs import Construct


class QuickSightResources(Construct):

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        account_id: str,
        region: str,
        bucket_name: str,
        kms_key_arn: str,
        workgroup_name: str = "retail-analytics",
        database_name: str = "retail_analytics",
        table_name: str = "retail_curated",
    ):
        super().__init__(scope, construct_id)

        # QuickSight's Athena data-source role.
        # QuickSight must be activated in this AWS account first.
        quicksight_role = aws_iam.Role(
            self,
            "QuickSightAthenaRole",
            role_name="RetailQuickSightAthenaRole",
            assumed_by=aws_iam.ServicePrincipal("quicksight.amazonaws.com"),
        )

        quicksight_role.add_managed_policy(
            aws_iam.ManagedPolicy.from_aws_managed_policy_name(
                "service-role/AWSQuicksightAthenaAccess"
            )
        )

        quicksight_role.add_to_policy(
            aws_iam.PolicyStatement(
                actions=[
                    "s3:ListBucket",
                ],
                resources=[
                    f"arn:aws:s3:::{bucket_name}",
                ],
            )
        )

        quicksight_role.add_to_policy(
            aws_iam.PolicyStatement(
                actions=[
                    "s3:GetObject",
                    "s3:GetObjectVersion",
                ],
                resources=[
                    f"arn:aws:s3:::{bucket_name}/curated/*",
                ],
            )
        )

        quicksight_role.add_to_policy(
            aws_iam.PolicyStatement(
                actions=[
                    "s3:GetObject",
                    "s3:PutObject",
                    "s3:AbortMultipartUpload",
                ],
                resources=[
                    f"arn:aws:s3:::{bucket_name}/athena-results/*",
                ],
            )
        )

        quicksight_role.add_to_policy(
            aws_iam.PolicyStatement(
                actions=[
                    "kms:Decrypt",
                    "kms:Encrypt",
                    "kms:GenerateDataKey",
                    "kms:DescribeKey",
                ],
                resources=[kms_key_arn],
            )
        )

        # Athena data source
        data_source = aws_quicksight.CfnDataSource(
            self,
            "RetailAthenaDataSource",
            aws_account_id=account_id,
            data_source_id="retail-athena-source",
            name="Retail Athena Data Source",
            type="ATHENA",
            data_source_parameters=
            aws_quicksight.CfnDataSource.DataSourceParametersProperty(
                athena_parameters=
                aws_quicksight.CfnDataSource.AthenaParametersProperty(
                    work_group=workgroup_name,
                    role_arn=quicksight_role.role_arn,
                )
            ),
            permissions=[
                aws_quicksight.CfnDataSource.ResourcePermissionProperty(
                    principal=f"arn:aws:quicksight:{region}:"
                             f"{account_id}:user/default/"
                             "REPLACE_WITH_QUICKSIGHT_ADMIN",
                    actions=[
                        "quicksight:DescribeDataSource",
                        "quicksight:DescribeDataSourcePermissions",
                        "quicksight:PassDataSource",
                        "quicksight:UpdateDataSource",
                        "quicksight:DeleteDataSource",
                        "quicksight:UpdateDataSourcePermissions",
                    ],
                )
            ],
        )

        # Dataset schema
        columns = [
            ("event_id", "STRING"),
            ("event_type", "STRING"),
            ("event_ts", "DATETIME"),
            ("order_id", "STRING"),
            ("customer_id", "STRING"),
            ("product_id", "STRING"),
            ("product_name", "STRING"),
            ("category", "STRING"),
            ("quantity", "INTEGER"),
            ("unit_price", "DECIMAL"),
            ("discount_amount", "DECIMAL"),
            ("gross_amount", "DECIMAL"),
            ("net_amount", "DECIMAL"),
            ("region", "STRING"),
            ("event_date", "STRING"),
        ]

        dataset = aws_quicksight.CfnDataSet(
            self,
            "RetailCuratedDataset",
            aws_account_id=account_id,
            data_set_id="retail-curated-dataset",
            name="Retail Curated Dataset",
            import_mode="SPICE",
            physical_table_map={
                "RetailCuratedTable":
                aws_quicksight.CfnDataSet.PhysicalTableProperty(
                    relational_table=
                    aws_quicksight.CfnDataSet.RelationalTableProperty(
                        data_source_arn=data_source.attr_arn,
                        catalog="AwsDataCatalog",
                        schema=database_name,
                        name=table_name,
                        input_columns=[
                            aws_quicksight.CfnDataSet.InputColumnProperty(
                                name=name,
                                type=column_type,
                            )
                            for name, column_type in columns
                        ],
                    )
                )
            },
            permissions=[
                aws_quicksight.CfnDataSet.ResourcePermissionProperty(
                    principal=f"arn:aws:quicksight:{region}:"
                             f"{account_id}:user/default/"
                             "REPLACE_WITH_QUICKSIGHT_ADMIN",
                    actions=[
                        "quicksight:DescribeDataSet",
                        "quicksight:DescribeDataSetPermissions",
                        "quicksight:PassDataSet",
                        "quicksight:DescribeIngestion",
                        "quicksight:ListIngestions",
                        "quicksight:CreateIngestion",
                        "quicksight:CancelIngestion",
                        "quicksight:UpdateDataSet",
                        "quicksight:DeleteDataSet",
                        "quicksight:UpdateDataSetPermissions",
                    ],
                )
            ],
        )

        dataset.node.add_dependency(data_source)
