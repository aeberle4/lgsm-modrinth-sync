import requests
import paramiko
import paramiko.ssh_exception
import sys
import traceback
import cowsay
import re
import hashlib
import json
from getpass import getpass
from pathlib import Path
from dataclasses import dataclass
from tabulate import tabulate


# App version and headers required by the Modrinth API
version = "0.1.1"
headers = {
        "User-Agent": f"aeberle4/lgsm-mod-sync:{version} (aeberle.dev@proton.me)"
    }

# Modrinth API endpoints for bulk hash requests
base_url = "https://api.modrinth.com/v2"
current_version_url = f"{base_url}/version_files"
project_url = f"{base_url}/projects"
latest_version_url = f"{base_url}/version_files/update"


@dataclass
class CommandResult:
    stdout: str
    stderr: str
    rc: int


def main():

    try:
        # Set SSH client variables for future tasks
        ssh_client = paramiko.SSHClient()
        ssh_client.set_missing_host_key_policy(paramiko.WarningPolicy)

        # Welcome the user with Tux, fitting for a LINUX game server manager script
        print(cowsay.get_output_string("tux", f"Welcome to LGSM Mod Sync {version}!\nPlease follow the below prompts to begin checking for updates."))

        # Gather needed information from the user
        inputs = get_inputs()

        # If the user wants to use key auth, call the ssh key function
        # If the user wants to use password auth, call the password function
        if inputs.get("auth_method") == "key":
            key_auth(server=inputs["server"], ssh_port=inputs["ssh_port"], username=inputs["username"], client=ssh_client)
        if inputs.get("auth_method") == "password":
            password_auth(server=inputs["server"], ssh_port=inputs["ssh_port"], username=inputs["username"], client=ssh_client)

        # Get current mod file hashes, use that to check the current version, and use it to check for a latest version
        print("Gathering mod hashes. Note this may take a while depending on how many mods are present.")
        current_hashes = get_hashes(inputs["mods_dir"], ssh_client)
        current_versions = get_current_versions(current_hashes)
        latest_versions = get_latest_versions(current_hashes, current_versions, inputs["loader"], inputs["game_version"], inputs["version_type"])

        print(f"Mods found! Listed below are the current file names and versions found on {inputs["server"]} combined with the latest available version")
        print(tabulate(latest_versions, headers="keys", tablefmt="grid"))

        # Prompt the user for if they want to actually update mods
        apply = apply_updates(current_hashes, current_versions, inputs["loader"], inputs["game_version"], inputs["version_type"])

        if apply:
            # Stage mods on the server without applying
            stage_updates(apply, inputs["mods_dir"], ssh_client)

            # Apply the updates if the user requests to
            commit_updates(apply, current_versions, inputs["username"], inputs["mods_dir"], ssh_client)

            # If updates were applied, verify that the new file hashes are the latest and print a table with results
            new_hashes = get_hashes(inputs["mods_dir"], ssh_client)
            new_versions = get_current_versions(new_hashes)
            latest_versions = get_latest_versions(new_hashes, new_versions, inputs["loader"], inputs["game_version"], inputs["version_type"])
            print(tabulate(latest_versions, headers="keys", tablefmt="grid"))
            print("All mod updates have been applied successfully! To verify that mods have been successfully updated, see the above post-update table.")

    # Ensure that the SSH session is always closed whether successful or not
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
        # Ask the user if they would like to search for alpha and beta mods or just stable releases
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


def validate_ssh(client):
    validate_ssh = run_command(client, "whoami")
    if validate_ssh.rc != 0:
        sys.exit(f"ERROR: Unable to execute commands on the remote host. Exit Code {validate_ssh.rc}: {validate_ssh.stderr}")
    return f"Executing as user {validate_ssh.stdout}."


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
                key_pass = getpass("What is the passphrase for the SSH key? ").strip()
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
            sys.exit(f"SSH authentication failed. Ensure that keys exist on both this host and {server}. Or if the key is passphrase protected, ensure that is passed into the script.")
        except paramiko.ssh_exception.NoValidConnectionsError:
            sys.exit(f"Connection failed to {server}. The server {server} may be incorrect or unable to resolve.")
        except paramiko.ssh_exception.SSHException as e:
            traceback.print_exc()
            sys.exit(f"An SSH exception occured: {e}. See above trace for details.")

    # Verify a command can run and return user who connected
    print(validate_ssh(client))


def password_auth(server, ssh_port, username, client, banner_timeout=30, timeout=60):

    # Get the password from the user and ensure it was passed
    while True:
        ssh_password = getpass(f"What is the password that should be used for SSH authentication for {username}? ").strip()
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
    print(validate_ssh(client))


def get_hashes(mods_dir, client):

    # Find files in the mods dir and only select those that are .jar files
    # Use SFTP to hash files OS agnosticly
    sftp = client.open_sftp()
    mod_hashes = {}
    mods_dir = str(mods_dir)
    try:
        # Get the sha1 hash of each file in the mods dir.
        # Hash in 64kb chunks to prevent large files in memory.
        # If the file can't be hashed, print an error and do the rest.
        for mod in sftp.listdir(str(mods_dir)):
            if re.match(r".+\.jar$", mod, re.IGNORECASE):
                sha1 = hashlib.sha1()
                file_path = f"{mods_dir}/{mod}"
                try:
                    with sftp.open(file_path, "rb") as file:
                        while chunk := file.read(65536):
                            sha1.update(chunk)
                except IOError:
                    print(f"File {mod} was unable to be hashed, skipping.")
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

        try:
            current_mod = api_response.get(mod_hash)
            if current_mod:
                project_id = current_mod.get("project_id")
                display_name = project_names.get(project_id) or mod_name
                results.append({
                    "sha1": mod_hash,
                    "Mod Name": display_name,
                    "Current File Name": current_mod.get("files")[0]["filename"],
                    "Current Running Version": current_mod.get("version_number") or "Unknown"
                })
            else:
                results.append({
                    "sha1": mod_hash,
                    "Mod Name": mod_name,
                    "Current File Name": current_mod.get("files")[0]["filename"],
                    "Current Running Version": "Mod not found!"
                })
        except TypeError, AttributeError:
            print("A mod hash was unable to be found via Modrinth. Be sure to check the table for mods that were not located. This mod may have been sourced from another mod platform.")
    return results


def get_latest_versions(current_hashes, current_versions, loader, game_version, version_type):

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
    update_needed = False
    for item in current_versions:
        if item.get("Already Running Latest") == "No":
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
                    latest_hashes = []

                    for old_hash, version_info in api_response.items():
                        files = version_info.get("files") or []
                        if not files:
                            continue

                        primary_file = None
                        for file_info in files:
                            if file_info.get("primary"):
                                primary_file = file_info
                                break

                        # Fall back to the first file if none are marked primary
                        if primary_file is None:
                            primary_file = files[0]

                        latest_sha1 = primary_file.get("hashes").get("sha1")

                        # Skip if already up to date
                        if latest_sha1 and latest_sha1 == old_hash:
                            continue

                        if latest_sha1:
                            latest_hashes.append(latest_sha1)

                        download_info.append({
                            "download_url": primary_file.get("url"),
                            "download_filename": primary_file.get("filename"),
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

    else:
        print("All mods already up to date. No action needed.")

    return update_needed


def stage_updates(download_info, mods_dir, client):

    # LGSM requires curl, so we can use curl directly on the remote host instead of downloading and SFTP locally
    # Create a mod staging directory and use curl to download the latest mod to this directory
    staging_dir = f"{mods_dir}/staging"
    create_staging_dir = run_command(client, f"mkdir -p {staging_dir}")
    if create_staging_dir.rc != 0:
        sys.exit(f"ERROR: Exit Code {create_staging_dir.rc}: {create_staging_dir.stderr}")
    print(f"Directory {staging_dir} created.")

    for mod in download_info:
        curl = run_command(client, f"curl -fSL -o {staging_dir}/{mod['download_filename']} {mod['download_url']}")
        if curl.rc != 0:
            sys.exit(f"ERROR: Exit Code {curl.rc}: {curl.stderr}")
        print(f"File {mod['download_filename']} downloaded successfully")


def commit_updates(updated_files, current_versions, username,  mods_dir, client):

    new_filenames = []
    old_filenames = []

    # Find which files should be removed
    for mod in current_versions:
        if mod["Already Running Latest"] == "No":
            old_filenames.append(mod["Current File Name"])

    # Build a list of the new mod files
    for file in updated_files:
        new_filenames.append(file["download_filename"])

    mods_dir = str(mods_dir)
    staging_dir = f"{mods_dir}/staging"

    while True:
        try:
            apply = input(
                f"Would you like the following new mod files to be applied?\n\n{new_filenames}\n\nNote: This will require stopping your LGSM server. Entering 'y' will automatically stop the server, copy new files, and start the server (y/n): "
            ).lower().strip().replace("[", "").replace("]", "")

            if apply == "y":
                # Try using the mcserver command at the expected directory
                lgsm_path = f"/home/{username}/mcserver"
                while True:
                    sftp = client.open_sftp()
                    try:
                        sftp.stat(lgsm_path)
                        break
                    # If the mcserver command isn't where we expect, prompt the user for the correct path until correct
                    except OSError:
                        lgsm_path = input(f"ERROR: mcserver command not found at {lgsm_path}. Please specify the path of the mcserver command: ")
                        continue
                    finally:
                        sftp.close()

                #Stop the server before changing out mods
                print(f"Running {lgsm_path} stop")
                lgsm_stop = run_command(client, f"{lgsm_path} stop")
                if lgsm_stop.rc != 0:
                    sys.exit(f"ERROR: LGSM failed to stop. Exit Code {lgsm_stop.rc}: {lgsm_stop.stderr}")
                print(f"Server successfully stopped")

                # Remove old mods
                for file in old_filenames:
                    print("Removing old versions of dowloaded mods.")
                    remove_old = run_command(client, f"rm -f {mods_dir}/{file}")
                    if remove_old.rc != 0:
                        sys.exit(f"ERROR: Failed to remove {mods_dir}/{file}. Exit Code {remove_old.rc}: {remove_old.stderr}")
                    print(f"File {file} successfully removed")

                # Move new mods into the mods directory
                for file in new_filenames:
                    print("Moving new mods to the proper directory")
                    move_new = run_command(client, f"mv {staging_dir}/{file} {mods_dir}/{file}")
                    if move_new.rc != 0:
                        sys.exit(f"ERROR: Failed to move {staging_dir}/{file}. Exit Code {move_new.rc}: {move_new.stderr}")
                    print(f"File {file} successfully moved into {mods_dir}")

                # Cleanup the staging dir
                print("Removing staging directory")
                cleanup = run_command(client, f"rm -rf {staging_dir}")
                if cleanup.rc != 0:
                    sys.exit(f"ERROR: Failed to delete {staging_dir}. Exit Code {cleanup.rc}: {cleanup.stderr}")
                print(f"{staging_dir} successfully removed")

                # Start the server after moving mods
                print(f"Running {lgsm_path} start")
                lgsm_start = run_command(client, f"{lgsm_path} start")
                if lgsm_start.rc != 0:
                    sys.exit(f"ERROR: LGSM failed to start. Exit Code {lgsm_start.rc}: {lgsm_start.stderr}")
                print(f"Server successfully started")

                break

            elif apply == "n":
                print(f"Updates will not be applied. Newly downloaded mods will remain in {staging_dir} and can be manually applied.")
                break
            else:
                raise ValueError
        except ValueError:
            print("Please use 'y' or 'n'")
            pass


if __name__ == "__main__":
    main()
