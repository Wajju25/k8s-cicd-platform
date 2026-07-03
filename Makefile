# Developer entry points for the k8s-cicd-platform repository.
# Run `make help` for a summary of targets.

APP_NAME       ?= orders-api
AWS_REGION     ?= us-east-1
AWS_ACCOUNT_ID ?= 123456789012
ECR_REGISTRY   ?= $(AWS_ACCOUNT_ID).dkr.ecr.$(AWS_REGION).amazonaws.com
GIT_SHA        := $(shell git rev-parse HEAD 2>/dev/null || echo local)
IMAGE_TAG      := $(shell git rev-parse --short=7 HEAD 2>/dev/null || echo local)
IMAGE          ?= $(ECR_REGISTRY)/$(APP_NAME):$(IMAGE_TAG)
CHART          := charts/microservice
HELM_RELEASE   := orders-api
VENV           := app/.venv

.DEFAULT_GOAL := help

.PHONY: help install lint format test run docker-build docker-run scan ecr-login push \
        helm-lint helm-template deploy-dev deploy-staging deploy-prod clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-15s %s\n", $$1, $$2}'

install: ## Create a virtualenv and install dev dependencies
	python3.12 -m venv $(VENV)
	$(VENV)/bin/pip install --upgrade pip
	$(VENV)/bin/pip install -r app/requirements-dev.txt

lint: ## Run ruff checks and format verification
	cd app && .venv/bin/ruff check . && .venv/bin/ruff format --check .

format: ## Auto-format the Python code
	cd app && .venv/bin/ruff check --fix . && .venv/bin/ruff format .

test: ## Run the unit test suite with coverage
	cd app && .venv/bin/pytest --cov

run: ## Run the service locally with hot reload
	cd app && .venv/bin/uvicorn orders_api.main:app --reload --port 8000

docker-build: ## Build the container image
	docker build --file app/Dockerfile --build-arg GIT_SHA=$(GIT_SHA) --tag $(IMAGE) .

docker-run: docker-build ## Build and run the container locally
	docker run --rm --publish 8000:8000 $(IMAGE)

scan: ## Scan the built image with Trivy (fails on HIGH/CRITICAL)
	trivy image --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 $(IMAGE)

ecr-login: ## Authenticate the local Docker daemon to ECR
	aws ecr get-login-password --region $(AWS_REGION) \
		| docker login --username AWS --password-stdin $(ECR_REGISTRY)

push: ecr-login ## Push the image to ECR
	docker push $(IMAGE)

helm-lint: ## Lint the chart against every environment overlay
	helm lint $(CHART) --values $(CHART)/values-dev.yaml
	helm lint $(CHART) --values $(CHART)/values-staging.yaml
	helm lint $(CHART) --values $(CHART)/values-prod.yaml

helm-template: ## Render the chart with prod values for review
	helm template $(HELM_RELEASE) $(CHART) --values $(CHART)/values-prod.yaml --set image.tag=$(IMAGE_TAG)

deploy-dev: ## Deploy the current commit to the dev namespace
	helm upgrade --install $(HELM_RELEASE) $(CHART) \
		--namespace orders-dev --create-namespace \
		--values $(CHART)/values-dev.yaml \
		--set image.tag=$(IMAGE_TAG) --set env.GIT_SHA=$(GIT_SHA) \
		--atomic --wait --timeout 5m --history-max 10

deploy-staging: ## Deploy the current commit to the staging namespace
	helm upgrade --install $(HELM_RELEASE) $(CHART) \
		--namespace orders-staging --create-namespace \
		--values $(CHART)/values-staging.yaml \
		--set image.tag=$(IMAGE_TAG) --set env.GIT_SHA=$(GIT_SHA) \
		--atomic --wait --timeout 5m --history-max 10

deploy-prod: ## Deploy the current commit to the prod namespace
	helm upgrade --install $(HELM_RELEASE) $(CHART) \
		--namespace orders-prod --create-namespace \
		--values $(CHART)/values-prod.yaml \
		--set image.tag=$(IMAGE_TAG) --set env.GIT_SHA=$(GIT_SHA) \
		--atomic --wait --timeout 10m --history-max 10

clean: ## Remove local build artifacts
	rm -rf $(VENV) app/reports app/.pytest_cache app/.ruff_cache app/.coverage
	find . -type d -name __pycache__ -exec rm -rf {} +
