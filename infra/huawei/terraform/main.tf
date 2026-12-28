# MicroFlow AI on Huawei Cloud: one public server, private database, cache, storage and key.
# Status: written from the provider documentation, not applied yet. Run `terraform plan` before anything else.

locals {
  tags = { project = "microflow-ai", stage = "competition" }
}

data "huaweicloud_availability_zones" "all" {}

# --- Network -----------------------------------------------------------------
resource "huaweicloud_vpc" "main" {
  name = "${var.name}-vpc"
  cidr = "10.20.0.0/16"
  tags = local.tags
}

resource "huaweicloud_vpc_subnet" "main" {
  name       = "${var.name}-subnet"
  vpc_id     = huaweicloud_vpc.main.id
  cidr       = "10.20.1.0/24"
  gateway_ip = "10.20.1.1"
  tags       = local.tags
}

resource "huaweicloud_networking_secgroup" "app" {
  name        = "${var.name}-app"
  description = "HTTPS from the internet, SSH from the team only"
}

resource "huaweicloud_networking_secgroup_rule" "https" {
  security_group_id = huaweicloud_networking_secgroup.app.id
  direction         = "ingress"
  ethertype         = "IPv4"
  protocol          = "tcp"
  port_range_min    = 443
  port_range_max    = 443
  remote_ip_prefix  = "0.0.0.0/0"
}

resource "huaweicloud_networking_secgroup_rule" "ssh" {
  security_group_id = huaweicloud_networking_secgroup.app.id
  direction         = "ingress"
  ethertype         = "IPv4"
  protocol          = "tcp"
  port_range_min    = 22
  port_range_max    = 22
  remote_ip_prefix  = var.admin_cidr
}

resource "huaweicloud_networking_secgroup" "data" {
  name        = "${var.name}-data"
  description = "Database: reachable from the app server only"
}

resource "huaweicloud_networking_secgroup_rule" "postgres" {
  security_group_id = huaweicloud_networking_secgroup.data.id
  direction         = "ingress"
  ethertype         = "IPv4"
  protocol          = "tcp"
  port_range_min    = 5432
  port_range_max    = 5432
  remote_group_id   = huaweicloud_networking_secgroup.app.id
}

# --- Key and storage ---------------------------------------------------------
resource "huaweicloud_kms_key" "master" {
  key_alias    = "${var.name}-master"
  pending_days = "7"
}

resource "huaweicloud_obs_bucket" "originals" {
  bucket        = "${var.name}-originals-${var.region}"
  acl           = "private"
  versioning    = true
  encryption    = true
  sse_algorithm = "kms"
  kms_key_id    = huaweicloud_kms_key.master.id
  tags          = local.tags
}

# --- Database and cache ------------------------------------------------------
data "huaweicloud_rds_flavors" "small" {
  db_type           = "PostgreSQL"
  db_version        = "16"
  instance_mode     = "single"
  group_type        = "general"
  vcpus             = 2
  memory            = 4
  availability_zone = data.huaweicloud_availability_zones.all.names[0]
}

resource "huaweicloud_rds_instance" "postgres" {
  name              = "${var.name}-pg"
  flavor            = data.huaweicloud_rds_flavors.small.flavors[0].name
  vpc_id            = huaweicloud_vpc.main.id
  subnet_id         = huaweicloud_vpc_subnet.main.id
  security_group_id = huaweicloud_networking_secgroup.data.id
  availability_zone = [data.huaweicloud_availability_zones.all.names[0]]

  db {
    type     = "PostgreSQL"
    version  = "16"
    password = var.db_password
  }

  volume {
    type = "CLOUDSSD"
    size = 40
  }

  backup_strategy {
    start_time = "01:00-02:00"
    keep_days  = 7
  }

  tags = local.tags
}

data "huaweicloud_dcs_flavors" "small" {
  cache_mode = "single"
  capacity   = 0.125
}

resource "huaweicloud_dcs_instance" "redis" {
  name               = "${var.name}-redis"
  engine             = "Redis"
  engine_version     = "5.0"
  capacity           = data.huaweicloud_dcs_flavors.small.capacity
  flavor             = data.huaweicloud_dcs_flavors.small.flavors[0].name
  availability_zones = [data.huaweicloud_availability_zones.all.names[0]]
  password           = var.redis_password
  vpc_id             = huaweicloud_vpc.main.id
  subnet_id          = huaweicloud_vpc_subnet.main.id

  whitelists {
    group_name = "app"
    ip_address = [huaweicloud_vpc_subnet.main.cidr]
  }

  tags = local.tags
}

# --- Application server ------------------------------------------------------
data "huaweicloud_compute_flavors" "app" {
  availability_zone = data.huaweicloud_availability_zones.all.names[0]
  cpu_core_count    = 2
  memory_size       = 4
}

data "huaweicloud_images_image" "ubuntu" {
  name        = "Ubuntu 22.04 server 64bit"
  most_recent = true
}

resource "huaweicloud_kps_keypair" "admin" {
  name       = "${var.name}-admin"
  public_key = var.ssh_public_key
}

resource "huaweicloud_compute_instance" "app" {
  name               = "${var.name}-app"
  image_id           = data.huaweicloud_images_image.ubuntu.id
  flavor_id          = data.huaweicloud_compute_flavors.app.ids[0]
  security_group_ids = [huaweicloud_networking_secgroup.app.id]
  availability_zone  = data.huaweicloud_availability_zones.all.names[0]
  key_pair           = huaweicloud_kps_keypair.admin.name
  system_disk_type   = "GPSSD"
  system_disk_size   = 40

  network {
    uuid = huaweicloud_vpc_subnet.main.id
  }

  eip_type = "5_bgp"
  bandwidth {
    share_type  = "PER"
    size        = 5
    charge_mode = "traffic"
  }

  tags = local.tags
}
