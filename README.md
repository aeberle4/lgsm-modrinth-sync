# LGSM Mod Sync

Checks for updates to mods found on [Modrinth](https://modrinth.com/) for a [Linux Game Server Manager (LinuxGSM)](https://github.com/GameServerManagers/LinuxGSM) Minecraft server and optionally updates them.
This can also be used with any system that has a mods directory on the host and has mods hosted on [Modrinth](https://modrinth.com/).
[Modrinth](https://modrinth.com/) was chosen over [CurseForge](https://www.curseforge.com/minecraft) due to not requiring signing up for an API token, as the [Modrinth](https://modrinth.com/) API does not require one.

## Video Demo:  TODO

## Description: TODO

Uses python 3.15.3 within a dev container (to not collide with Ubuntu shipped Python3.14.4) and is ran on a system running Ubuntu 26.04.1 LTS using Docker. LGSM strictly requires curl, so if not using LGSM, the remote server requires curl to be installed for this script to function properly. If curl is not installed, the script can still execute but it will be unable to automatically stage and apply updated mods.
