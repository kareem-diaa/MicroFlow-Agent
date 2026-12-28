variable "region" {
  description = "Huawei Cloud region. AF-Cairo keeps business data in Egypt."
  type        = string
  default     = "af-north-1"
}

variable "name" {
  description = "Prefix for every resource"
  type        = string
  default     = "microflow"
}

variable "admin_cidr" {
  description = "Your own public address, for SSH (for example 203.0.113.7/32)"
  type        = string
  validation {
    condition     = can(cidrhost(var.admin_cidr, 0)) && var.admin_cidr != "0.0.0.0/0"
    error_message = "Give one address or a small range, never 0.0.0.0/0."
  }
}

variable "ssh_public_key" {
  description = "Public half of the SSH key used to reach the server"
  type        = string
}

variable "db_password" {
  type      = string
  sensitive = true
}

variable "redis_password" {
  type      = string
  sensitive = true
}
