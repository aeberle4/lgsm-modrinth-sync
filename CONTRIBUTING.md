# Contributing

## Reporting Bugs

Open an issue with:

- Python version, OS, Minecraft version and mod loader
- If not using [LGSM](https://github.com/GameServerManagers/LinuxGSM), specify the server management tool being used
- Steps to reproduce, expected result and actual result
- Output or traceback (with redacted secrets)

## Suggesting Features

Feature requests are welcome and encouraged. When requesting a feature, keep in mind:

- Keep user inputs simple
- Ensure that the program can be ran fully automated
- Give users a choice when making changes that are saved to disk
- Features for servers other than minecraft servers can be suggested, but will take time to implement

## Development Setup

This repo comes with a `devcontainer.json` file for development, or can be ran in a local venv

### Option 1: Dev Container

Requires a container runtime, VS Code, and the Dev Containers extension

1. Open the repo in VS Code
2. Run **Dev Containers: Reopen in Container**
3. Wait for VS Code to reload inside the container
4. Run `pytest`

The tests use fake data, so no server or SSH connection details are needed

### Option 2: Local Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

### Running Against a Server from the Dev Container

The SSH directory is not mounted into the directory. If authenticating against the server using keys, forward your SSH agent.

1. On your own machine, check that an agent is running and add your key:

   ```bash
   ssh-add ~/.ssh/id_rsa   # use your key's path
   ```

2. Reopen the container, then confirm the key is visible inside it:

   ```bash
   ssh-add -l
   ```

3. Inside the container, connect once and verify the server's fingerprint and then exit:

   ```bash
   ssh -p 22 username@server
   ```

   Use the same address (in lowercase) and port that you will give the script. Repeat this after rebuilding the container.

4. Run `lgsm-mod-sync` and choose key authentication, then the ssh-agent option.

## Pull Requests

1. Fork the repository and create a branch
2. Keep each pull request to one change or feature
3. Add or update tests, and run `pytest`
4. Ensure code has descriptive comments
5. Describe what changed and why
6. Add a line under `[Unreleased]` in [CHANGELOG.md](CHANGELOG.md) in `Added`, `Changed`, `Fixed` and include your username as a .md link (not required, but recomended). For example: '- Your really great change (\[@your-username\](https://github.com/your-username))'

## License of Contributions

By contributing, you agree your work is licensed under AGPL-3.0-or-later.
