name: Bug report
description: Something isn't working as expected
title: "[Bug]: "
labels: [bug]
body:
  - type: checkboxes
    attributes:
      label: Before submitting
      options:
        - label: I searched existing issues for this bug
          required: true
        - label: I am using the latest release
          required: true
        - label: I removed passwords, keys and server addresses from my output
          required: true
  - type: textarea
    attributes:
      label: What is the bug?
      description: Include what you expected to happen instead.
    validations:
      required: true
  - type: textarea
    attributes:
      label: Steps to reproduce
      placeholder: |
        1. Run lgsm-mod-sync
        2. Answer the prompts with...
        3. See error
    validations:
      required: true
  - type: textarea
    attributes:
      label: Output or traceback
      render: shell
  - type: input
    attributes:
      label: Script version
      placeholder: "0.1.1"
    validations:
      required: true
  - type: input
    attributes:
      label: Python version and OS (where you run the script)
    validations:
      required: true
  - type: input
    attributes:
      label: Minecraft version and mod loader
    validations:
      required: true
  - type: input
    attributes:
      label: LGSM version (gathered by running `./mcserver details`)
    validations:
      required: false
  - type: dropdown
    attributes:
      label: SSH authentication method
      options:
        - Password
        - Key file
        - ssh-agent
