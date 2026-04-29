variable "project_id" {
  type = string
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "cloud_sql_connection_name" {
  type = string
}

variable "service_account_email" {
  type = string
}

variable "db_password_secret_id" {
  type = string
}

variable "db_name" {
  type    = string
  default = "alex"
}

variable "db_user" {
  type    = string
  default = "alex"
}

variable "agents_url" {
  type        = string
  description = "Agents service URL (from 3_agents output)"
}

variable "openrouter_api_key_secret_id" {
  type    = string
  default = "alex-openrouter-api-key"
}

variable "openai_api_key_secret_id" {
  type    = string
  default = "alex-openai-api-key"
}

variable "clerk_secret_key_secret_id" {
  type    = string
  default = "alex-clerk-secret-key"
}

variable "clerk_jwks_url" {
  type        = string
  description = "Clerk JWKS URL (from Clerk dashboard)"
}

variable "next_public_clerk_publishable_key" {
  type = string
}

variable "tasks_sa_email" {
  type        = string
  description = "Service account email for Cloud Tasks to invoke Agents service"
}

variable "image_tag" {
  type    = string
  default = "latest"
}
