.PHONY: plan sync test

plan:
	bash sync.sh

sync:
	bash sync.sh --apply

test:
	bash tests/sync.test.sh

.PHONY: jira-install jira-test

jira-install:
	cd tools/sophon-jira && constraints=$$(uv export --locked --no-emit-project --no-hashes) && \
		printf '%s\n' "$$constraints" | uv tool install --constraints - .

jira-test:
	cd tools/sophon-jira && uv run --locked python -m unittest discover -s tests
