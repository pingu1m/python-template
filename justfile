# Install the git hooks in .pre-commit-config.yaml, once per clone. Humans run this; agents never
# install, skip or edit hooks.
hooks:
    uv run --locked prek install
