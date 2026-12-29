# LGSM Modrinth Sync

A simple Python script that takes the manual work of checking for mod updates away from server admins. Checks for updates to mods found on [Modrinth](https://modrinth.com/) for a [Linux Game Server Manager (LinuxGSM)](https://github.com/GameServerManagers/LinuxGSM) Minecraft server and optionally updates them automatically. This can also be used with any system that has a mods directory on the host and has mods hosted on [Modrinth](https://modrinth.com/).

## Features

- Connects to the game server remotely, so no install required on the game server itself
- Can check mods sources from other locations, as long as they are also hosted on [Modrinth](https://modrinth.com/)
- Optional flag to automatically apply new mods and restart the server to apply

## Requirements

- Machine with Python 3.12 or newer
- [LGSM](https://github.com/GameServerManagers/LinuxGSM) Minecraft server. If not using [LGSM](https://github.com/GameServerManagers/LinuxGSM), the auto application of new mods will fail
- SSH access to the game server and `curl` installed on the remote server
- Mods available on [Modrinth](https://modrinth.com/) (other mods are listed, but not updated)

## Installation

Running from source

```bash
git clone https://github.com/aeberle4/lgsm-modrinth-sync.git
cd lgsm-modrinth-sync
python -m venv .venv
source .venv/bin/activate
pip install .
```

## Usage

To run the program

```bash
lgsm-modrinth-sync
```

### Input Prompts

This program will begin with asking for inputs for details about the remote server. Below is each prompt, an example of what to enter, and descriptions for each input.

| Prompt        | Example                        | Notes                                                                                                                          |
|---------------|--------------------------------|--------------------------------------------------------------------------------------------------------------------------------|
|Server address |minecraft01                     |The hostname or IP address of the remote server. If using hostname, this must be resolvable by the host running the program     |
|SSH Port       |22                              |The port that SSH is set to on the remote server                                                                                |
|Username       |minecraft                       |The username of the game server user. This user must have r/w access to the mods directory and be able to start/stop the server |
|Mods Dir       |/home/minecraft/serverfiles/mods|The directory that mod files are located on the remote host                                                                     |
|Game Version   |26.3                            |The version of Minecraft the server and current mods utilize                                                                    |
|Loader         |neoforge, fabric, forge, quilt  |The mod loader utilized by the server                                                                                           |
|Version Type   |all, release                    |The type of mods that should be searched for. Type 'all' will include alpha and beta mods, where 'release' will not             |
|Auth Method    |password, key                   |The authentication method to use for SSH                                                                                        |

The below inputs will be presented if Auth Method is entered as `password`

| Prompt        |Notes                                                                                                 |
|---------------|------------------------------------------------------------------------------------------------------|
|SSH Password   |The password to use for the connection. This password is only saved in memory and never saved to disk.|

The below inputs will be presented if Auth Method is entered as `key`

| Prompt  | Example                  | Notes                                                                                                                                   |
|---------|--------------------------|-----------------------------------------------------------------------------------------------------------------------------------------|
|Key File |/home/username/.ssh/id_rsa|The full path to the SSH private key file to use for the connection. The remote server must have the corresponding public key authorized.|
|Protected|y, n                      |Whether the key is passphrase protected                                                                                                  |
|Key Pass |N/A                       |If the key is passphrase protected, enter the password used to decrypt the key                                                           |

## What Actually Happens?

This program executes in stages. The first stage will prompt for information about the server and how to connect. The script also supports either SSH key or password authentication, depending on what the server supports and what is supplied.

In the next stage, the script will utilize the supplied values to SSH to the remote machine, get the SHA1 hash of the currently loaded mods, and query the Modrinth API to gather the current version and latest version of the mod based on the currently loaded files SHA1 hash. It will then print a table showing all of the found mods, the current version, and latest version if applicable. It will also print 'N/A' for any mods not found on Modrinth.

After the table is presented, an option will be presented to have mods automatically staged for update. If yes, the program will pull the latest mod files and place them in a staging directory (**Note:** This step requires `curl` on the remote machine). Then if the user chooses to apply the updates, the script will stop the server, remove the old mod files, place the updated mod versions in the proper directory, and start the server (**Note:** This step assumes the remote server is an LGSM server and will fail if it is not).

## Warnings and Limitations

- If automatic updates are requested, it is recomended to backup your server and mods directory before running
- If automatic updates are requested, the server will restart to apply new mods, so the server will have brief downtime
- The program will reject unknown SSH keys. Ensure that an SSH session has been made to the remote machine prior to running, or manually add the server to your `known_hosts` file

## AI Disclosure

Local AI agents are sometimes used in developing code in this repository. Agents primarily perform the following functions:

- Assist with understanding Python libraries and syntax. Also advises on Python best practices and assists with researching Python methodologies.

- Assist with refactoring, debugging, and enhancing code. Agents do edit some files, but not without the maintainer explicitly approving any changes.

Code in this repo was all developed and initially created by the maintainer without AI writing any code. AI has made small, focused changes to the code to enhance the code in this project. Any and all code written by AI agents is manually reviewed and tested by a human before being commited to the repository. AI agents do not test their own code.

## Contributing

Contributions are welcome and encouraged! See [CONTRIBUTING.md](CONTRIBUTING.md) for details.
