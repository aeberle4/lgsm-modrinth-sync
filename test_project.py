import hashlib
import io

import pytest

import project
from project import (CommandResult, apply_updates, call_api_get, call_api_post, commit_updates,
                     get_current_versions, get_hashes, get_inputs, get_latest_versions,
                     key_auth, password_auth, run_command, stage_updates, validate_ssh)


# Every command ran gets saved to a list instead of ran on a live server
commands = []


# Define fake stand-in functions to use in place of a live server
def fake_run_command(client, command):

    commands.append(command)
    return CommandResult("steve", "", 0)


# Defini stand in values for the remote server so commands don't have to actually run
class FakeFiles:
    # Stands in for the server's file system
    def listdir(self, path):
        return ["sodium.jar", "notes.txt"]

    def open(self, path, mode):
        return io.BytesIO(b"hello") # What pytest sees in the file

    def stat(self, path):
        pass

    def close(self):
        pass


# Stands in for the SSH connection
class FakeClient:

    def connect(self, **settings):
        self.settings = settings

    def open_sftp(self):
        return FakeFiles()


# Stands in for the reply from Modrinth
class FakeResponse:

    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data


# Tests that use some of the faked data instead of a live connection
def test_run_command():

    class Output(io.BytesIO):
        # A command's output, which also holds the exit code
        channel = None

        def recv_exit_status(self):
            return 0

    class Client:

        def exec_command(self, command):
            output = Output(b"steve\n")
            output.channel = output # type: ignore
            errors = io.BytesIO(b"")
            return None, output, errors

    result = run_command(Client(), "whoami")
    assert result.stdout == "steve"
    assert result.rc == 0


def test_get_inputs():

    answers = ["myserver", "22", "steve", "/mods", "26.3", "fabric", "release", "password"]
    project.input = lambda prompt: answers.pop(0) # type: ignore

    result = get_inputs()
    assert result["server"] == "myserver"
    assert result["ssh_port"] == 22
    assert result["username"] == "steve"


def test_validate_ssh():

    project.run_command = fake_run_command
    assert validate_ssh(None) == "Executing as user steve."


def test_key_auth():

    answers = [__file__, "n"]
    project.input = lambda prompt: answers.pop(0) # type: ignore
    project.run_command = fake_run_command
    client = FakeClient()

    key_auth("myserver", 22, "steve", client)
    assert client.settings["key_filename"] == __file__


def test_password_auth():

    project.getpass = lambda prompt: "secret"
    project.run_command = fake_run_command
    client = FakeClient()

    password_auth("myserver", 22, "steve", client)
    assert client.settings["password"] == "secret"


def test_get_hashes():

    hello_hash = hashlib.sha1(b"hello").hexdigest()
    assert get_hashes("/mods", FakeClient()) == {"sodium.jar": hello_hash}


def test_call_api_post():

    with pytest.raises(TypeError):
        call_api_post("https://example.com", "not a dictionary")


def test_call_api_get():

    with pytest.raises(TypeError):
        call_api_get("https://example.com", "not a dictionary")


# Fake that Modrinth didn't return anything
def test_get_current_versions():

    project.call_api_post = lambda url, payload: FakeResponse({})

    result = get_current_versions({"custom.jar": "abc123"})
    assert result[0]["Current Running Version"] == "Mod not found!"


# Fake that Modrinth returned an updated version
def test_get_latest_versions():

    reply = {"abc123": {"version_number": "2.0"}}
    project.call_api_post = lambda url, payload: FakeResponse(reply)
    mods = [{"sha1": "abc123", "Current Running Version": "1.0"}]

    result = get_latest_versions({"sodium.jar": "abc123"}, mods, "fabric", "26.3", "release")
    assert result[0]["Latest Version for 26.3"] == "2.0"
    assert result[0]["Already Running Latest"] == "No"


def test_apply_updates():

    mods = [{"Already Running Latest": "Yes"}]
    assert apply_updates({}, mods, "fabric", "26.3", "release") == False


def test_stage_updates():

    project.run_command = fake_run_command
    commands.clear()
    downloads = [{"download_filename": "new.jar", "download_url": "https://example.com/new.jar"}]

    stage_updates(downloads, "/mods", None)
    assert commands == [
        "mkdir -p /mods/staging",
        "curl -fSL -o /mods/staging/new.jar https://example.com/new.jar",
    ]


def test_commit_updates():
    
    project.run_command = fake_run_command
    project.input = lambda prompt: "y" # type: ignore
    commands.clear()
    downloads = [{"download_filename": "new.jar", "old_filename": "old.jar"}]

    commit_updates(downloads, [], "steve", "/mods", FakeClient())
    assert commands == [
        "/home/steve/mcserver stop",
        "mv /mods/staging/new.jar /mods/new.jar",
        "rm -f /mods/old.jar",
        "rm -rf /mods/staging",
        "/home/steve/mcserver start",
    ]