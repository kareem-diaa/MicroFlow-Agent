output "app_public_ip" {
  value = huaweicloud_compute_instance.app.public_ip
}

output "kms_key_id" {
  value = huaweicloud_kms_key.master.id
}

output "obs_bucket" {
  value = huaweicloud_obs_bucket.originals.bucket
}

output "database_private_ip" {
  value = huaweicloud_rds_instance.postgres.private_ips
}

output "redis_private_ip" {
  value = huaweicloud_dcs_instance.redis.private_ip
}
