# ─────────────────────────────────────────────────────────────────────────────
# Dockerfile — Một image dùng chung cho mọi instance service A, B, C
#
# Image chạy grpc_lb.microservices. Vai trò, cổng, Consul và chế độ discovery của từng
# instance do biến môi trường quyết định; scripts/multihost.py và deploy/compose.lab.yaml
# đặt các biến đó khi triển khai. Kiểm tra cấu hình mà không khởi động server:
#   python -m grpc_lb.microservices --check-config
# ─────────────────────────────────────────────────────────────────────────────

FROM python:3.12-slim AS base

# Tắt .pyc và bật unbuffered output để log hiển thị ngay
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# ── Cài dependency runtime ────────────────────────────────────────────────────
# Copy pyproject.toml trước để Docker cache layer này khi source chưa đổi
COPY pyproject.toml ./

# Cài đúng runtime dependencies đồng bộ với pyproject.toml
RUN pip install --no-cache-dir \
    "grpcio==1.84.0" \
    "grpcio-health-checking==1.84.0" \
    "protobuf==7.36.2" \
    "xds-protos==1.84.0" \
    "httpx==0.28.1" \
    "prometheus-client==0.26.0"

# ── Copy source ───────────────────────────────────────────────────────────────
COPY api/            ./api/
COPY src/grpc_lb/    ./src/grpc_lb/

# Thêm src vào PYTHONPATH để `from grpc_lb...` hoạt động
ENV PYTHONPATH="/app/src"

EXPOSE 9200

# ── Entry point ───────────────────────────────────────────────────────────────
CMD ["python", "-m", "grpc_lb.microservices"]
