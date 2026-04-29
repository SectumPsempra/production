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

variable "openrouter_api_key_secret_id" {
  type    = string
  default = "alex-openrouter-api-key"
}

variable "openai_api_key_secret_id" {
  type    = string
  default = "alex-openai-api-key"
}

variable "db_name" {
  type    = string
  default = "alex"
}

variable "db_user" {
  type    = string
  default = "alex"
}

variable "openrouter_model" {
  type    = string
  default = "openai/gpt-4o-mini"
}

variable "image_tag" {
  type    = string
  default = "latest"
}
