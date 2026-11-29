import sys
from datetime import datetime

from awsglue.utils import getResolvedOptions
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.context import SparkContext
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    IntegerType,
    DecimalType,
)


args = getResolvedOptions(
    sys.argv,
    [
        "JOB_NAME",
        "RAW_PATH",
        "CURATED_PATH",
    ],
)

sc = SparkContext.getOrCreate()
glue_context = GlueContext(sc)
spark = glue_context.spark_session

job = Job(glue_context)
job.init(args["JOB_NAME"], args)


schema = StructType([
    StructField("event_id", StringType(), True),
    StructField("event_type", StringType(), True),
    StructField("event_timestamp", StringType(), True),
    StructField("order_id", StringType(), True),
    StructField("customer_id", StringType(), True),
    StructField("product_id", StringType(), True),
    StructField("product_name", StringType(), True),
    StructField("category", StringType(), True),
    StructField("quantity", IntegerType(), True),
    StructField("unit_price", DecimalType(12, 2), True),
    StructField("discount_amount", DecimalType(12, 2), True),
    StructField("region", StringType(), True),
])


raw = (
    spark.read
    .schema(schema)
    .option("mode", "PERMISSIVE")
    .json(args["RAW_PATH"])
)

timestamp = F.to_timestamp(
    F.col("event_timestamp"),
    "yyyy-MM-dd'T'HH:mm:ssXXX",
)

gross_amount = (
    F.col("quantity").cast("decimal(14,2)")
    * F.col("unit_price")
)

transformed = (
    raw
    .withColumn("event_ts", timestamp)
    .withColumn("event_date", F.to_date("event_ts"))
    .withColumn("gross_amount", gross_amount)
    .withColumn(
        "net_amount",
        gross_amount - F.col("discount_amount"),
    )
    .withColumn(
        "region",
        F.coalesce(F.col("region"), F.lit("UNKNOWN")),
    )
    .withColumn(
        "rejection_reason",
        F.when(F.col("event_id").isNull(), "missing_event_id")
        .when(F.col("event_ts").isNull(), "invalid_timestamp")
        .when(F.col("order_id").isNull(), "missing_order_id")
        .when(F.col("product_id").isNull(), "missing_product_id")
        .when(F.col("quantity").isNull(), "missing_quantity")
        .when(F.col("quantity") <= 0, "invalid_quantity")
        .when(F.col("unit_price").isNull(), "missing_unit_price")
        .when(F.col("unit_price") < 0, "negative_unit_price")
        .when(
            F.col("discount_amount").isNull(),
            "missing_discount",
        )
        .when(
            F.col("discount_amount") < 0,
            "negative_discount",
        )
        .when(
            F.col("discount_amount") > gross_amount,
            "discount_exceeds_gross",
        )
        .otherwise(F.lit(None)),
    )
)

valid = transformed.filter(F.col("rejection_reason").isNull())

invalid = transformed.filter(F.col("rejection_reason").isNotNull())

# Write valid records in columnar format.
(
    valid
    .drop("rejection_reason")
    .write
    .mode("append")
    .format("parquet")
    .option("compression", "snappy")
    .partitionBy("event_date", "region")
    .save(args["CURATED_PATH"])
)

job.commit()
