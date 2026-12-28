# Copilot Instructions

These instructions provide guidance for interacting with this repository using Copilot or other AI agents.

## General information
- The repository contains a Python script (`project.py`) that synchronizes Minecraft mods.
- Dependencies: `requests`, `paramiko`, `cowsay`, `tabulate`, `pytest`.
- Python 3.12+ is required.

## How to run tests
```bash
# Install dependencies and the project in editable mode
pip install -e .[dev]  # or `pip install -r requirements.txt`

# Run the test suite
pytest
```

## How to run the tool
```bash
python -m project
```

## Typical AI queries
- Code review of `project.py`.
- Adding unit tests.
- Improving SSH handling.
- Updating dependency versions.
- Explaining Modrinth API calls.

## Common pitfalls
- SSH requires a valid key or password.
- Modrinth API has rate limits and requires a `User-Agent` header.

## Agent configuration
The repo includes `.github/agents/readonly.agent.md`. Ensure the agent has `read` and `search` tools available.
