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

## Prerequisites

- **Python 3**: [Download](https://www.python.org/downloads/) and install the latest version.
- **AWS CLI v2**: [Install](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html) and configure with AWS credentials.  
  `aws configure`
- **Node.js**: [Install](https://nodejs.org/en/download) (includes `npm`).
- [AWS CDK CLI](https://docs.aws.amazon.com/cdk/v2/guide/getting-started.html):
  ```bash
  npm install -g aws-cdk
  cdk --version
  ```

## Deployment

### 1. Initial Setup (Run Once)

Create python the virtual environment
```sh
cd deploy
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

Bootstrap AWS account and region
```sh
cdk bootstrap
```

