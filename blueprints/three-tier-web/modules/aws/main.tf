locals {
  name_prefix = "tk-${var.environment_name}-${var.availability_tier}"

  rds_instance_map = {
    RDS_Postgres_t4g_micro             = "db.t4g.micro"
    RDS_Postgres_t4g_small             = "db.t4g.small"
    RDS_Postgres_t4g_small_KMS         = "db.t4g.small"
    RDS_Postgres_t4g_medium_Private_KMS = "db.t4g.medium"
    RDS_Postgres_t4g_medium_MultiAZ    = "db.t4g.medium"
    RDS_Postgres_m7g_large_MultiAZ_KMS = "db.m7g.large"
  }
  rds_instance_class = lookup(
    local.rds_instance_map,
    lookup(var.component_skus, "database", ""),
    "db.t4g.micro"
  )

  tags = merge(
    {
      managed_by        = "terrakit"
      workload          = var.workload
      environment       = var.environment_name
      security_posture  = var.security_posture
      availability_tier = var.availability_tier
    },
    var.common_tags
  )
}

# ---------------------------------------------------------------------------
# 1. Networking Layer (VPC, Isolated Subnets, Security Groups, PrivateLink)
# ---------------------------------------------------------------------------
resource "aws_vpc" "this" {
  cidr_block           = "10.30.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = merge(local.tags, { Name = "${local.name_prefix}-vpc" })
}

resource "aws_subnet" "private_a" {
  vpc_id                  = aws_vpc.this.id
  cidr_block              = "10.30.1.0/24"
  availability_zone       = "${var.region}a"
  map_public_ip_on_launch = false
  tags                    = merge(local.tags, { Name = "${local.name_prefix}-private-a" })
}

resource "aws_subnet" "private_b" {
  vpc_id                  = aws_vpc.this.id
  cidr_block              = "10.30.2.0/24"
  availability_zone       = "${var.region}b"
  map_public_ip_on_launch = false
  tags                    = merge(local.tags, { Name = "${local.name_prefix}-private-b" })
}

resource "aws_security_group" "api" {
  name        = "${local.name_prefix}-api-sg"
  description = "Container API security group"
  vpc_id      = aws_vpc.this.id

  ingress {
    description = "HTTPS/App traffic"
    from_port   = 8080
    to_port     = 8080
    protocol    = "tcp"
    cidr_blocks = [aws_vpc.this.cidr_block]
  }

  egress {
    description = "Controlled outbound HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = local.tags
}

resource "aws_security_group" "db" {
  name        = "${local.name_prefix}-db-sg"
  description = "Least-privilege PostgreSQL security group"
  vpc_id      = aws_vpc.this.id

  ingress {
    description     = "PostgreSQL 5432 from API tasks only"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.api.id]
  }

  tags = local.tags
}

resource "aws_vpc_endpoint" "secretsmanager" {
  count               = var.enable_private_endpoints ? 1 : 0
  vpc_id              = aws_vpc.this.id
  service_name        = "com.amazonaws.${var.region}.secretsmanager"
  vpc_endpoint_type   = "Interface"
  subnet_ids          = [aws_subnet.private_a.id, aws_subnet.private_b.id]
  security_group_ids  = [aws_security_group.api.id]
  private_dns_enabled = true
  tags                = local.tags
}

# ---------------------------------------------------------------------------
# 2. KMS, Secrets Manager & Secretless IAM OIDC Layer
# ---------------------------------------------------------------------------
resource "aws_kms_key" "cmk" {
  count                   = var.enable_kms_cmk ? 1 : 0
  description             = "Terrakit Customer-Managed Key (${local.name_prefix})"
  deletion_window_in_days = 30
  enable_key_rotation     = true
  multi_region            = var.high_availability
  tags                    = local.tags
}

resource "aws_iam_openid_connect_provider" "github" {
  count           = var.secretless_oidc ? 1 : 0
  url             = "https://token.actions.githubusercontent.com"
  client_id_list  = ["sts.amazonaws.com"]
  thumbprint_list = ["6938fd4d98bab03faadb97b34396831e3780aea1"]
  tags            = local.tags
}

data "aws_iam_policy_document" "ecs_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "workload" {
  name               = "${local.name_prefix}-task-role"
  assume_role_policy = data.aws_iam_policy_document.ecs_assume_role.json
  tags               = local.tags
}

resource "aws_secretsmanager_secret" "app_config" {
  name                    = "${local.name_prefix}/app-config"
  kms_key_id              = var.enable_kms_cmk ? aws_kms_key.cmk[0].arn : null
  recovery_window_in_days = 30
  tags                    = local.tags
}

# ---------------------------------------------------------------------------
# 3. Managed RDS PostgreSQL Layer (AWS-Managed Secret + IAM DB Auth)
# ---------------------------------------------------------------------------
resource "aws_db_subnet_group" "this" {
  name       = "${local.name_prefix}-db-subnets"
  subnet_ids = [aws_subnet.private_a.id, aws_subnet.private_b.id]
  tags       = local.tags
}

resource "aws_db_instance" "postgres" {
  identifier                          = "${local.name_prefix}-pg"
  engine                              = "postgres"
  engine_version                      = "16.3"
  instance_class                      = local.rds_instance_class
  allocated_storage                   = var.high_availability ? 100 : 32
  storage_type                        = "gp3"
  storage_encrypted                   = true
  kms_key_id                          = var.enable_kms_cmk ? aws_kms_key.cmk[0].arn : null
  username                            = "terrakit_admin"
  manage_master_user_password         = true
  iam_database_authentication_enabled = var.secretless_oidc
  multi_az                            = var.high_availability
  publicly_accessible                 = false
  db_subnet_group_name                = aws_db_subnet_group.this.name
  vpc_security_group_ids              = [aws_security_group.db.id]
  backup_retention_period             = var.backup_retention_days
  deletion_protection                 = var.high_availability
  skip_final_snapshot                 = !var.high_availability
  tags                                = local.tags
}

# ---------------------------------------------------------------------------
# 4. Observability & Managed WAFv2 Layer
# ---------------------------------------------------------------------------
resource "aws_cloudwatch_log_group" "api" {
  name              = "/ecs/${local.name_prefix}-api"
  retention_in_days = var.high_availability ? 90 : 30
  kms_key_id        = var.enable_kms_cmk ? aws_kms_key.cmk[0].arn : null
  tags              = local.tags
}

resource "aws_wafv2_web_acl" "edge" {
  count       = var.enable_waf ? 1 : 0
  name        = "${local.name_prefix}-waf"
  description = "Terrakit OWASP Managed Rule Set WebACL"
  scope       = "REGIONAL"

  default_action {
    allow {}
  }

  rule {
    name     = "AWSManagedRulesCommonRuleSet"
    priority = 1

    override_action {
      none {}
    }

    statement {
      managed_rule_group_statement {
        name        = "AWSManagedRulesCommonRuleSet"
        vendor_name = "AWS"
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${local.name_prefix}-crs"
      sampled_requests_enabled   = true
    }
  }

  visibility_config {
    cloudwatch_metrics_enabled = true
    metric_name                = "${local.name_prefix}-waf"
    sampled_requests_enabled   = true
  }

  tags = local.tags
}

# ---------------------------------------------------------------------------
# 5. Compute Layer (ECS Fargate)
# ---------------------------------------------------------------------------
resource "aws_ecs_cluster" "this" {
  name = "${local.name_prefix}-cluster"

  setting {
    name  = "containerInsights"
    value = "enabled"
  }

  tags = local.tags
}

resource "aws_ecs_task_definition" "api" {
  family                   = "${local.name_prefix}-api"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.high_availability ? "1024" : "512"
  memory                   = var.high_availability ? "2048" : "1024"
  execution_role_arn       = aws_iam_role.workload.arn
  task_role_arn            = aws_iam_role.workload.arn

  container_definitions = jsonencode([
    {
      name                   = "api"
      image                  = var.container_image
      essential              = true
      readonlyRootFilesystem = true
      portMappings = [
        {
          containerPort = 8080
          hostPort      = 8080
          protocol      = "tcp"
        }
      ]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          awslogs-group         = aws_cloudwatch_log_group.api.name
          awslogs-region        = var.region
          awslogs-stream-prefix = "ecs"
        }
      }
    }
  ])

  tags = local.tags
}

resource "aws_ecs_service" "api" {
  name            = "${local.name_prefix}-api"
  cluster         = aws_ecs_cluster.this.id
  task_definition = aws_ecs_task_definition.api.arn
  desired_count   = max(1, var.min_replicas)
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = [aws_subnet.private_a.id, aws_subnet.private_b.id]
    security_groups  = [aws_security_group.api.id]
    assign_public_ip = false
  }

  tags = local.tags
}

# ---------------------------------------------------------------------------
# 6. Private S3 + CloudFront OAC Frontend Layer
# ---------------------------------------------------------------------------
resource "aws_s3_bucket" "frontend" {
  bucket_prefix = "${substr(replace(lower(local.name_prefix), "/[^a-z0-9-]/", ""), 0, 24)}-web-"
  tags          = local.tags
}

resource "aws_s3_bucket_public_access_block" "frontend" {
  bucket                  = aws_s3_bucket.frontend.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "frontend" {
  bucket = aws_s3_bucket.frontend.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = var.enable_kms_cmk ? "aws:kms" : "AES256"
      kms_master_key_id = var.enable_kms_cmk ? aws_kms_key.cmk[0].arn : null
    }
  }
}

resource "aws_cloudfront_origin_access_control" "frontend" {
  name                              = "${local.name_prefix}-oac"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_cloudfront_distribution" "frontend" {
  enabled             = true
  default_root_object = "index.html"

  origin {
    domain_name              = aws_s3_bucket.frontend.bucket_regional_domain_name
    origin_id                = "s3-frontend"
    origin_access_control_id = aws_cloudfront_origin_access_control.frontend.id
  }

  default_cache_behavior {
    allowed_methods        = ["GET", "HEAD"]
    cached_methods         = ["GET", "HEAD"]
    target_origin_id       = "s3-frontend"
    viewer_protocol_policy = var.tls_enforced ? "redirect-to-https" : "allow-all"

    forwarded_values {
      query_string = false
      cookies {
        forward = "none"
      }
    }
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
    minimum_protocol_version       = "TLSv1.2_2021"
  }

  tags = local.tags
}
