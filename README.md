# Serverless Data Lake and Analytics Pipeline

fully serverless data lake on Amazon S3 for a retail use case.

## Data flow

1. Amazon Data Firehose stores raw transactional data in S3 Retail Data Lake.
2. AWS Glue raw-zone crawler infer schemas and populate the Data Catalog.
3. AWS Glue ETL job validates and transforms the events to curated-zone.
4. AWS Glue curated-zone crawler updates the Data Catalog.
5. Amazon Athena queries curated-zone and stores results to aggregated-zone.
6. Amazon QuickSight visualizes KPIs in an executive dashboard with SPICE caching.

## Architecture

![](architecture.svg)
