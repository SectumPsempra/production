variable "project_id" {
  description = "GCP project ID"
  type        = string
}

variable "region" {
  description = "GCP region for Cloud SQL"
  type        = string
  default     = "us-central1"
}

variable "db_instance_tier" {
  description = "Cloud SQL machine type"
  type        = string
  default     = "db-f1-micro"
}

variable "db_name" {
  description = "PostgreSQL database name"
  type        = string
  default     = "alex"
}

variable "db_user" {
  description = "PostgreSQL user"
  type        = string
  default     = "alex"
}
