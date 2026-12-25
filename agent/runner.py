"""Execute untrusted generated Python ONLY within a locked-down Docker container."""
from pathlib import Path
import subprocess

class DockerUnavailable(RuntimeError):
    pass

def run_tests(task_dir: Path, solution: str, timeout=40):
    """Mount generated code read-only and hidden tests read-only; no host execution."""
    task_dir=task_dir.resolve()
    generated=task_dir / '_generated'
    generated.mkdir(exist_ok=True)
    code_file=generated / 'solution.py'
    code_file.write_text(solution, encoding='utf-8')
    command=[
        'docker','run','--rm','--network','none','--read-only',
        '--cap-drop','ALL','--security-opt','no-new-privileges',
        '--memory','256m','--cpus','1','--pids-limit','64',
        '--tmpfs','/tmp:rw,noexec,nosuid,size=32m',
        '--mount',f'type=bind,src={generated},dst=/workspace,readonly',
        '--mount',f'type=bind,src={task_dir / "test_solution.py"},dst=/tests/test_solution.py,readonly',
        '-w','/tests','-e','PYTHONPATH=/workspace','-e','PYTHONDONTWRITEBYTECODE=1',
        'bsh-tdd-pytest:local','python','-m','pytest','-q','-p','no:cacheprovider','/tests/test_solution.py',
    ]
    try:
        res=subprocess.run(command,capture_output=True,text=True,timeout=timeout,check=False)
        return res.returncode == 0, (res.stdout+'\n'+res.stderr)[-6000:]
    except FileNotFoundError as e:
        raise DockerUnavailable('Docker not found. Install Docker Desktop and build the local image.') from e
    except subprocess.TimeoutExpired:
        return False,'Test execution exceeded timeout'
