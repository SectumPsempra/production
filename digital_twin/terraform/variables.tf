variable "project_id" {
  description = "GCP project ID"
  type        = string
}

variable "region" {
  description = "GCP region for all resources"
  type        = string
  default     = "us-central1"
}

variable "project_name" {
  description = "Name prefix for all resources"
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9-]+$", var.project_name))
    error_message = "Project name must contain only lowercase letters, numbers, and hyphens."
  }
}

variable "environment" {
  description = "Environment name (dev, test, prod)"
  type        = string
  validation {
    condition     = contains(["dev", "test", "prod"], var.environment)
    error_message = "Environment must be one of: dev, test, prod."
  }
}

variable "backend_image" {
  description = "Full Artifact Registry image URL for the backend Cloud Run service"
  type        = string
}

variable "frontend_image" {
  description = "Full Artifact Registry image URL for the frontend Cloud Run service"
  type        = string
  default     = "nginx:alpine"
}

variable "openrouter_api_key" {
  description = "OpenRouter API key"
  type        = string
  sensitive   = true
}

variable "openrouter_model" {
  description = "OpenRouter model ID"
  type        = string
  default     = "anthropic/claude-3.5-haiku"
}
