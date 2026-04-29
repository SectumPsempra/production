terraform {
  backend "gcs" {
    # Bucket and prefix are injected at runtime via -backend-config flags.
    # GCS provides built-in state locking — no separate DynamoDB/lock table needed.
    #
    # For local runs, the deploy.sh script calls:
    #   terraform init \
    #     -backend-config="bucket=twin-terraform-state-<PROJECT_ID>" \
    #     -backend-config="prefix=<ENVIRONMENT>"
  }
}
