import subprocess

def run_command(command, timeout=None):
    """Execute a shell command."""
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=timeout)
        return result.returncode, (result.stdout or '') + (result.stderr or '')
    except subprocess.TimeoutExpired as e:
        return 124, f"TimeoutExpired: {e}"
    except Exception as e:
        return 127, f"Error: {e}"
