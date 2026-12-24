# Shortcuts for scripts/deploy.py on macOS and Linux. On Windows run `py scripts\deploy.py <action>` with the same actions,
# and scripts\install.cmd in place of `make install` (it also installs Python when the machine has none).
# `make` alone lists the commands; extra options go in ARGS, for example: make deploy ARGS="--no-android"

PYTHON ?= $(if $(filter Windows_NT,$(OS)),py,python3)
DEPLOY = $(PYTHON) scripts/deploy.py

.PHONY: help status install env deploy backend seed android smoke stop logs

help: ## Liệt kê các lệnh
	@awk 'BEGIN {FS = ":.*## "} /^[a-z]+:.*## / {printf "  make %-8s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

status: ## Máy đã đủ để deploy chưa (✓ / ! / ✗), hệ thống và app đang chạy ra sao
	$(DEPLOY) status $(ARGS)

install: ## Cài các công cụ máy còn thiếu: Docker, JDK 17, Android CLI, SDK, máy ảo
	$(DEPLOY) install $(ARGS)

env: ## Tạo file .env từ .env.example nếu chưa có
	$(DEPLOY) env

deploy: ## Dựng toàn bộ: hệ thống trong Docker, dữ liệu demo, app Android trên máy ảo
	$(DEPLOY) all $(ARGS)

backend: ## Chỉ dựng hệ thống trong Docker: PostgreSQL, 4 service, gateway, web
	$(DEPLOY) backend $(ARGS)

seed: ## Tạo dữ liệu demo qua gateway (chạy lại không tạo trùng)
	$(DEPLOY) seed $(ARGS)

android: ## Build app, mở máy ảo, cài và mở app
	$(DEPLOY) android $(ARGS)

smoke: ## Kiểm tra app trên máy ảo: đăng nhập, mở từng màn, chụp ảnh
	$(DEPLOY) smoke $(ARGS)

stop: ## Dừng các container, giữ dữ liệu
	$(DEPLOY) stop

logs: ## Xem log của cả hệ thống
	docker compose logs -f --tail=100
