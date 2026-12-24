import requests
import paramiko
import paramiko.ssh_exception
import sys
import traceback
import cowsay
import re
import hashlib
import json
from pathlib import Path
from dataclasses import dataclass
from tabulate import tabulate


version = "0.1.0"
headers = {
        "User-Agent": f"aeberle4/lgsm-mod-sync:{version} (aeberle.dev@proton.me)"
    }


@dataclass
class CommandResult:
    stdout: str
    stderr: str
    rc: int


def main():

    try:
        ssh_client = paramiko.SSHClient()
        ssh_client.set_missing_host_key_policy(paramiko.WarningPolicy)
        print(cowsay.get_output_string("tux", f"Welcome to LGSM Mod Sync {version}!\nPlease follow the below prompts to begin checking for updates."))
        inputs = get_inputs()
        if inputs.get("auth_method") == "key":
            key_auth(
                server=inputs["server"],
                ssh_port=inputs["ssh_port"],
                username=inputs["username"],
                client=ssh_client
            )
        if inputs.get("auth_method") == "password":
            password_auth(
                server=inputs["server"],
                ssh_port=inputs["ssh_port"],
                username=inputs["username"],
                client=ssh_client
            )

        current_hashes = get_hashes(inputs["mods_dir"], ssh_client) # TODO: May remove this and put it directly in the check_updates() function
        current_versions = get_current_versions(current_hashes)
        latest_versions = get_latest_versions(current_hashes, current_versions, inputs["loader"], inputs["game_version"], inputs["version_type"])
        print(f"Mods found! Listed below are the current file names and versions found on {inputs["server"]} combined with the latest available version")
        print(tabulate(latest_versions, headers="keys", tablefmt="grid"))
        apply = apply_updates(current_hashes, current_versions, inputs["loader"], inputs["game_version"], inputs["version_type"])

        if apply:
            stage_updates(apply, inputs["mods_dir"], ssh_client)
            commit_updates()

    finally:
        if ssh_client:
            ssh_client.close()


def run_command(client, command: str):

    # Called by SSH functions to run commands and automatically decode stdout, stderr, and rc
    # instead of doing it for each command ran. Allows reusable command runs on SSH hosts
    _, stdout, stderr = client.exec_command(command=command)
    out = stdout.read().decode("utf-8", errors="replace").strip()
    err = stderr.read().decode("utf-8", errors="replace").strip()
    status = stdout.channel.recv_exit_status()
    # Uses the CommandResult dataclass to return text properly
    return CommandResult(stdout=out, stderr=err, rc=status)

def get_inputs():

    # Gather SSH connection information
    server = input("What is the address of the server running LGSM (IP or hostname resolvable by the current host)? ").strip().lower()
    ssh_port = int(input("What is the ssh port number of the remote host (if not changed, this will be '22')? "))
    username = input(f"What is the username of the server user? ").strip()

    # Gather Minecraft and server specific information
    mods_dir = Path(input(f"What is the full path to the mods directory on the remote host(i.e. '/home/{username}/serverfiles/mods')? "))
    game_version = input("What version of Minecraft is the server running (i.e. 26.4.1, 26.3, 1.21.11) ").strip()
    while True:
        loader = input("What mod loader does the server use? ").lower().strip()
        if loader not in ["neoforge", "fabric", "forge", "quilt"]:
            print("Supported loaders are 'neoforge, fabric, forge, or quilt'")
            continue
        break
    while True:
        version_type = input("Would you like to find the latest mod version including alpha and beta versions (accepted input, 'all' or 'release'? ").strip().lower()
        if version_type not in ["all", "release"]:
            print("Invalid input")
            continue
        break

    # Determine if SSH keys or a password will be used
    while True:
        auth_method = input("Will the SSH connection use a password or SSH key? ").strip().lower()
        if auth_method not in ["password", "key"]:
            print("Invalid input. Accepted options are 'password' or 'key'")
            continue
        break

    return {
        "server": server,
        "mods_dir": mods_dir,
        "ssh_port": ssh_port,
        "username": username,
        "auth_method": auth_method,
        "game_version": game_version,
        "loader": loader,
        "version_type": version_type
    }


def key_auth(server, ssh_port, username, client):

    # Get the path to the key. If invalid, prompt again until a path that exists is passed
    while True:
        key_file = Path(input("What is the full path to the SSH private key on this machine (i.e. /home/username/.ssh/id_rsa)? ").strip())
        if key_file.exists():
            print("SSH key found! Proceeding with SSH key based authentication")
            key_file = str(key_file)
            break
        else:
            print("Path to private key does not exist. Please ensure the key exists and retry")
            continue

    # If the key is password protected, get the password to unlock and connect
    # If it is not password protected, connect without a password
    while True:
        try:
            protected = input("Does this key have passphrase protection (y/n)? ").strip().lower()
            if protected == "y":
                key_pass = input("What is the passphrase for the SSH key? ").strip()
                client.connect(
                    hostname=server,
                    port=ssh_port,
                    username=username,
                    key_filename=key_file,
                    passphrase=key_pass,
                    banner_timeout=30,
                    timeout=60,
                    look_for_keys=False
                )
                break

            # If the ssh key is not password protected, connect without needing another password
            elif protected == "n":
                client.connect(
                    hostname=server,
                    port=ssh_port,
                    username=username,
                    key_filename=key_file,
                    banner_timeout=30,
                    timeout=60,
                    look_for_keys=False
                )
                break
            else:
                print("Please specify either 'y' or 'n'")
                continue

        # Catch paramiko exceptions and provide user-friendly messages
        except paramiko.ssh_exception.AuthenticationException:
            sys.exit(f"SSH authentication failed. Ensure that keys exist on both this host and {server}.")
        except paramiko.ssh_exception.NoValidConnectionsError:
            sys.exit(f"Connection failed to {server}. The server {server} may be incorrect or unable to resolve.")
        except paramiko.ssh_exception.SSHException as e:
            traceback.print_exc()
            sys.exit(f"An SSH exception occured: {e}. See above trace for details.")

    # Verify a command can run and return user who connected
    validate_ssh = run_command(client, "whoami")
    if validate_ssh.rc != 0:
        sys.exit(f"ERROR: Exit Code {validate_ssh.rc}: {validate_ssh.stderr}")
    print(f"Executing as user {validate_ssh.stdout}.")


def password_auth(server, ssh_port, username, client, banner_timeout=30, timeout=60):

    # Get the password from the user and ensure it was passed
    while True:
        ssh_password = input(f"What is the password that should be used for SSH authentication for {username}? ").strip()
        if ssh_password:
            break
        else:
            print("Password is required")
            continue

    # Attempt to start an SSH session using password
    try:
        client.connect(
            hostname=server,
            port=ssh_port,
            username=username,
            password=ssh_password,
            banner_timeout=banner_timeout,
            timeout=timeout,
            look_for_keys=False
        )
    # Catch paramiko exceptions and provide user-friendly messages
    except paramiko.ssh_exception.AuthenticationException:
        sys.exit("SSH authentication failed. If using password authentication, the password may be incorrect or the host may only allow keys.")
    except paramiko.ssh_exception.NoValidConnectionsError:
        sys.exit(f"Connection failed to {server}. The server {server} may be incorrect or unable to resolve.")
    except paramiko.ssh_exception.SSHException as e:
        traceback.print_exc()
        sys.exit(f"An unknown error occured. See the above trace for details. {e}")

    # Verify a command can run and return user who connected
    validate_ssh = run_command(client, "whoami")
    if validate_ssh.rc != 0:
        sys.exit(f"ERROR: Exit Code {validate_ssh.rc}: {validate_ssh.stderr}")
    print(f"Executing as user {validate_ssh.stdout}.")


def get_hashes(mods_dir, client):

    # Find files in the mods dir and only select those that are .jar files
    # Use SFTP to hash files OS agnosticly
    sftp = client.open_sftp()
    mod_hashes = {}
    mods_dir = str(mods_dir)
    try:
        for mod in sftp.listdir(str(mods_dir)):
            if re.match(r".+\.jar$", mod, re.IGNORECASE):
                sha1 = hashlib.sha1()
                file_path = f"{mods_dir}/{mod}"
                try:
                    with sftp.open(file_path, "rb") as file:
                        while chunk := file.read(65536):
                            sha1.update(chunk)
                except IOError:
                    continue
                mod_hashes[mod] = sha1.hexdigest()
    finally:
        sftp.close()

    return mod_hashes

def call_api_post(url, payload):

    if not isinstance(payload, dict):
        raise TypeError(f"Expected a dictionary, got {type(payload).__name__}")

    return requests.post(url, json=payload, headers=headers)

def call_api_get(url, params):

    if not isinstance(params, dict):
        raise TypeError(f"Expected a dictionary, got {type(params).__name__}")

    return requests.get(url, params=params, headers=headers)

def get_current_versions(current_hashes):

    # Modrinth API endpoint for bulk hash requests
    base_url = "https://api.modrinth.com/v2"
    current_version_url = f"{base_url}/version_files"
    project_url = f"{base_url}/projects"

    hashes = []
    results = []

    # Bulk check versions for the current files and store the versions in a dict
    for mod_hash in current_hashes.values():
        if mod_hash:
            hashes.append(mod_hash)

    payload = {
        "hashes": hashes,
        "algorithm": "sha1"
    }

    api_response = call_api_post(current_version_url, payload).json()

    # Get project IDs from the current hash API call
    project_ids = []
    for mod_hash in api_response.values():
        project_id = mod_hash.get("project_id")
        if project_id:
            project_ids.append(project_id)

    # Bulk fetch project information for the given hash, and save the mod name itself
    project_names = {}
    if project_ids:
        params = {"ids": json.dumps(project_ids)}
        projects_response = call_api_get(project_url, params).json()
        for project in projects_response:
            project_names[project["id"]] = project.get("title")

    # Take the responses from Modrinth and pair the mod name with the version found
    # If the version is not found, return 'Unknown'
    for mod_name, mod_hash in current_hashes.items():
        if not mod_hash:
            continue

        current_mod = api_response.get(mod_hash)
        if current_mod:
            project_id = current_mod.get("project_id")
            display_name = project_names.get(project_id) or mod_name
            results.append({
                "sha1": mod_hash,
                "Mod Name": display_name,
                "Current Running Version": current_mod.get("version_number") or "Unknown"
            })
        else:
            results.append({
                "sha1": mod_hash,
                "Mod Name": mod_name,
                "Current Running Version": "Mod not found!"
            })
    return results


def get_latest_versions(current_hashes, current_versions, loader, game_version, version_type):

    # Use the currently loaded hash to find the latest version of the mod
    base_url = "https://api.modrinth.com/v2"
    latest_version_url = f"{base_url}/version_files/update"
    hashes = []

    # Bulk check versions for the current files and store the versions in a dict
    for mod_hash in current_hashes.values():
        if mod_hash:
            hashes.append(mod_hash)

    payload = {
        "hashes": hashes,
        "algorithm": "sha1",
        "loaders": [loader],
        "game_versions": [game_version]
    }
    if version_type != "all":
        payload["version_types"] = [version_type]

    api_response = call_api_post(latest_version_url, payload).json()

    for mod in current_versions:
        mod_hash = mod.pop("sha1")
        latest_version = api_response.get(mod_hash)

        if mod["Current Running Version"] == "Mod not found!":
            mod[f"Latest Version for {game_version}"] = "N/A"
        elif latest_version:
            mod[f"Latest Version for {game_version}"] = latest_version.get("version_number") or "Unknown"
        else:
            mod[f"Latest Version for {game_version}"] = "No compatable version available"

        if mod["Current Running Version"] == "Mod not found!":
            mod["Already Running Latest"] = "N/A"
        elif mod["Current Running Version"] == mod[f"Latest Version for {game_version}"]:
            mod["Already Running Latest"] = "Yes"
        else:
            mod["Already Running Latest"] = "No"

    return current_versions


def apply_updates(current_hashes, current_versions, loader, game_version, version_type):

    # Check if all mods are already on the latest. If yes, skip asking for apply. Stop at the first yes in the list.
    for item in current_versions:
        if item.get("Already Running Latest") == "no":
            update_needed = True
            break

    # If mods aren't all on the latest, prompt the user for if the mods should be downloaded
    if update_needed:
        while True:
            try:
                apply = input("Should updates be staged for application? This will download the latest version of your mods and place them in a staging directory (y/n): ").lower().strip()

                if apply == "y":
                    # Get the information for the latest version of the mod to stage later
                    # Use the currently loaded hash to find the latest version of the mod
                    base_url = "https://api.modrinth.com/v2"
                    latest_version_url = f"{base_url}/version_files/update"
                    hashes = []

                    # Bulk check versions for the current files and store the versions in a dict
                    for mod_hash in current_hashes.values():
                        if mod_hash:
                            hashes.append(mod_hash)

                    payload = {
                        "hashes": hashes,
                        "algorithm": "sha1",
                        "loaders": [loader],
                        "game_versions": [game_version]
                    }
                    if version_type != "all":
                        payload["version_types"] = [version_type]

                    api_response = call_api_post(latest_version_url, payload).json()

                    download_info = []
                    for mod_hash in current_hashes.values():
                        if not mod_hash:
                            continue

                        current_mod = api_response.get(mod_hash)
                        if current_mod:
                            download_url = current_mod.files[0].get("url")
                            download_filename = current_mod.get("files").get("filename")
                            download_info.append({
                                "download_url": download_url,
                                "download_filename": download_filename
                            })
                    return download_info

                elif apply == "n":
                    print("Updates will not be applied")
                    update_needed = False
                    break
                else:
                    raise ValueError
            except ValueError:
                print("Please use 'y' or 'n'")
                pass

    if update_needed:
        return False


def stage_updates(download_info, mods_dir, client):

    # LGSM requires curl, so we can use curl directly on the remote host instead of downloading and SFTP locally
    # Create a mod staging directory and use curl to download the latest mod to this directory
    staging_dir = f"{mods_dir}/staging"
    create_staging_dir = run_command(client, f"mkdir -p {staging_dir}")
    if create_staging_dir.rc != 0:
        sys.exit(f"ERROR: Exit Code {create_staging_dir.rc}: {create_staging_dir.stderr}")
    print(f"Directory {staging_dir} created.")
    # TODO: Logic for curling the Modrinth API with a dest file to download the latest version into staging

def commit_updates():



if __name__ == "__main__":
    main()
