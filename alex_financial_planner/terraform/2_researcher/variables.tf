variable "project_id" {
  type = string
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "cloud_sql_connection_name" {
  type        = string
  description = "Output from 1_database module"
}

variable "service_account_email" {
  type        = string
  description = "Service account from 1_database module"
}

variable "db_password_secret_id" {
  type        = string
  description = "Secret Manager ID for DB password"
}

variable "openrouter_api_key_secret_id" {
  type        = string
  description = "Secret Manager ID for OpenRouter API key"
  default     = "alex-openrouter-api-key"
}

variable "openai_api_key_secret_id" {
  type        = string
  description = "Secret Manager ID for OpenAI API key (used for embeddings)"
  default     = "alex-openai-api-key"
}

variable "db_name" {
  type    = string
  default = "alex"
}

variable "db_user" {
  type    = string
  default = "alex"
}

variable "image_tag" {
  type    = string
  default = "latest"
}
