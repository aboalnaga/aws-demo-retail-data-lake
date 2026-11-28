from aws_cdk import (
    Stack,
    ArnFormat,
    Duration,
    RemovalPolicy,
    CfnOutput,
    aws_s3,
    aws_kms,
    aws_iam,
    aws_glue,
    aws_logs,
    aws_kinesisfirehose,
    aws_athena,
    aws_scheduler,
)
from constructs import Construct
from quicksight_resources import QuickSightResources


class RetailDataLakeStack(Stack):

    def __init__(self, scope: Construct, construct_id: str, *, bucket_name: str, **kwargs):
        super().__init__(scope, construct_id, **kwargs)

        key = aws_kms.Key(
            self,
            "DataLakeKey",
            enable_key_rotation=True,
            removal_policy=RemovalPolicy.RETAIN,
        )

        bucket = aws_s3.Bucket(
            self,
            bucket_name,
            encryption=aws_s3.BucketEncryption.KMS,
            encryption_key=key,
            block_public_access=aws_s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            versioned=True,
            removal_policy=RemovalPolicy.RETAIN,
            lifecycle_rules=[
                aws_s3.LifecycleRule(
                    prefix="raw/",
                    transitions=[
                        aws_s3.Transition(
                            storage_class=aws_s3.StorageClass.INTELLIGENT_TIERING,
                            transition_after=Duration.days(30),
                        )
                    ],
                ),
            ],
        )

        database = aws_glue.CfnDatabase(
            self,
            "RetailDatabase",
            catalog_id=self.account,
            database_input=aws_glue.CfnDatabase.DatabaseInputProperty(
                name="retail_analytics",
                description="Retail analytical datasets",
            ),
        )

        # Firehose delivery role
        firehose_role = aws_iam.Role(
            self,
            "FirehoseRole",
            assumed_by=aws_iam.ServicePrincipal("firehose.amazonaws.com"),
        )

        bucket.grant_read_write(firehose_role)
        key.grant_encrypt_decrypt(firehose_role)

        firehose_log_group = aws_logs.LogGroup(
            self,
            "FirehoseLogGroup",
            retention=aws_logs.RetentionDays.ONE_MONTH,
            removal_policy=RemovalPolicy.RETAIN,
        )

        firehose_log_stream = aws_logs.LogStream(
            self,
            "FirehoseLogStream",
            log_group=firehose_log_group,
        )

        firehose = aws_kinesisfirehose.CfnDeliveryStream(
            self,
            "RetailFirehose",
            delivery_stream_type="DirectPut",
            extended_s3_destination_configuration=
            aws_kinesisfirehose.CfnDeliveryStream.ExtendedS3DestinationConfigurationProperty(
                bucket_arn=bucket.bucket_arn,
                role_arn=firehose_role.role_arn,
                prefix="raw/year=!{timestamp:yyyy}/month=!{timestamp:MM}/"
                      "day=!{timestamp:dd}/",
                buffering_hints=
                aws_kinesisfirehose.CfnDeliveryStream.BufferingHintsProperty(
                    interval_in_seconds=300,
                    size_in_m_bs=5,
                ),
                compression_format="GZIP",
                encryption_configuration=
                aws_kinesisfirehose.CfnDeliveryStream.EncryptionConfigurationProperty(
                    kms_encryption_config=
                    aws_kinesisfirehose.CfnDeliveryStream.KMSEncryptionConfigProperty(
                        awskms_key_arn=key.key_arn
                    )
                ),
                cloud_watch_logging_options=
                aws_kinesisfirehose.CfnDeliveryStream.CloudWatchLoggingOptionsProperty(
                    enabled=True,
                    log_group_name=firehose_log_group.log_group_name,
                    log_stream_name=firehose_log_stream.log_stream_name,
                ),
            ),
        )

        # Glue job role
        glue_role = aws_iam.Role(
            self,
            "GlueJobRole",
            assumed_by=aws_iam.ServicePrincipal("glue.amazonaws.com"),
        )

        glue_role.add_managed_policy(
            aws_iam.ManagedPolicy.from_aws_managed_policy_name(
                "service-role/AWSGlueServiceRole"
            )
        )

        bucket.grant_read_write(glue_role)
        key.grant_encrypt_decrypt(glue_role)

        glue_job = aws_glue.CfnJob(
            self,
            "RetailETLJob",
            name="retail-json-to-parquet",
            role=glue_role.role_arn,
            glue_version="4.0",
            worker_type="G.1X",
            number_of_workers=2,
            command=aws_glue.CfnJob.JobCommandProperty(
                name="glueetl",
                python_version="3",
                script_location=(
                    f"s3://{bucket.bucket_name}/scripts/"
                    "retail_json_to_parquet.py"
                ),
            ),
            default_arguments={
                "--job-language": "python",
                "--enable-metrics": "true",
                "--enable-continuous-cloudwatch-log": "true",
                "--datalake-formats": "parquet",
                "--RAW_PATH": f"s3://{bucket.bucket_name}/raw/",
                "--CURATED_PATH": f"s3://{bucket.bucket_name}/curated/",
                "--TempDir": f"s3://{bucket.bucket_name}/glue-temp/",
            },
            execution_property=aws_glue.CfnJob.ExecutionPropertyProperty(
                max_concurrent_runs=1
            ),
        )

        # Crawler role
        crawler_role = aws_iam.Role(
            self,
            "GlueCrawlerRole",
            assumed_by=aws_iam.ServicePrincipal("glue.amazonaws.com"),
        )

        crawler_role.add_managed_policy(
            aws_iam.ManagedPolicy.from_aws_managed_policy_name(
                "service-role/AWSGlueServiceRole"
            )
        )

        bucket.grant_read(crawler_role)
        key.grant_decrypt(crawler_role)

        raw_crawler = aws_glue.CfnCrawler(
            self,
            "RawCrawler",
            name="retail-raw-crawler",
            role=crawler_role.role_arn,
            database_name=database.ref,
            targets=aws_glue.CfnCrawler.TargetsProperty(
                s3_targets=[
                    aws_glue.CfnCrawler.S3TargetProperty(
                        path=f"s3://{bucket.bucket_name}/raw/"
                    )
                ]
            ),
            schema_change_policy=
            aws_glue.CfnCrawler.SchemaChangePolicyProperty(
                update_behavior="UPDATE_IN_DATABASE",
                delete_behavior="LOG",
            ),
        )

        curated_crawler = aws_glue.CfnCrawler(
            self,
            "CuratedCrawler",
            name="retail-curated-crawler",
            role=crawler_role.role_arn,
            database_name=database.ref,
            targets=aws_glue.CfnCrawler.TargetsProperty(
                s3_targets=[
                    aws_glue.CfnCrawler.S3TargetProperty(
                        path=f"s3://{bucket.bucket_name}/curated/"
                    )
                ]
            ),
            schema_change_policy=
            aws_glue.CfnCrawler.SchemaChangePolicyProperty(
                update_behavior="UPDATE_IN_DATABASE",
                delete_behavior="LOG",
            ),
        )

        # Athena workgroup
        aws_athena.CfnWorkGroup(
            self,
            "RetailAthenaWorkGroup",
            name="retail-analytics",
            state="ENABLED",
            work_group_configuration=
            aws_athena.CfnWorkGroup.WorkGroupConfigurationProperty(
                enforce_work_group_configuration=True,
                publish_cloud_watch_metrics_enabled=True,
                result_configuration=
                aws_athena.CfnWorkGroup.ResultConfigurationProperty(
                    output_location=
                    f"s3://{bucket.bucket_name}/aggregated/",
                    encryption_configuration=
                    aws_athena.CfnWorkGroup.EncryptionConfigurationProperty(
                        encryption_option="SSE_KMS",
                        kms_key=key.key_arn,
                    ),
                ),
            ),
        )

        # EventBridge Scheduler role and schedule
        scheduler_role = aws_iam.Role(
            self,
            "GlueSchedulerRole",
            assumed_by=aws_iam.ServicePrincipal("scheduler.amazonaws.com"),
        )

        job_arn = Stack.of(self).format_arn(
            service="glue",
            resource="job",
            resource_name=glue_job.ref,
            arn_format=ArnFormat.SLASH_RESOURCE_NAME,
        )

        scheduler_role.add_to_policy(
            aws_iam.PolicyStatement(
                actions=["glue:StartJobRun"],
                resources=[job_arn],
            )
        )

        aws_scheduler.CfnSchedule(
            self,
            "DailyGlueSchedule",
            name="retail-etl-daily",
            schedule_expression="cron(0 2 * * ? *)",
            schedule_expression_timezone="UTC",
            flexible_time_window=
            aws_scheduler.CfnSchedule.FlexibleTimeWindowProperty(
                mode="OFF"
            ),
            target=aws_scheduler.CfnSchedule.TargetProperty(
                arn="arn:aws:scheduler:::aws-sdk:glue:startJobRun",
                role_arn=scheduler_role.role_arn,
                input=f'{{"JobName":"{glue_job.name}"}}',
            ),
        )

        # QuickSight resources
        QuickSightResources(
            self,
            "QuickSight",
            account_id=self.account,
            region=self.region,
            bucket_name=bucket.bucket_name,
            kms_key_arn=key.key_arn,
            workgroup_name="retail-analytics",
            database_name="retail_analytics",
            table_name="retail_curated",
        )

        CfnOutput(
            self,
            "DataLakeBucketName",
            value=bucket.bucket_name,
        )

        CfnOutput(
            self,
            "FirehoseDeliveryStreamName",
            value=firehose.ref,
        )

        CfnOutput(
            self,
            "GlueJobName",
            value=glue_job.name,
        )

        CfnOutput(
            self,
            "AthenaWorkGroup",
            value="retail-analytics",
        )
