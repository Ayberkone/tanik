# Convenience targets. Everything here is a thin wrapper over scripts/.
.PHONY: demo down samples

demo: ## build + start both services, wait for health, print URLs
	scripts/demo.sh up

down: ## stop the demo containers (keeps the template volume)
	scripts/demo.sh down

samples: ## download public sample images into ./samples (gitignored)
	scripts/fetch-samples.sh
