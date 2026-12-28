terraform {
  required_version = ">= 1.3"
  required_providers {
    huaweicloud = {
      source  = "huaweicloud/huaweicloud"
      version = ">= 1.60.0"
    }
  }
}

# Credentials come from HW_ACCESS_KEY and HW_SECRET_KEY. Never write them in a file.
provider "huaweicloud" {
  region = var.region
}
