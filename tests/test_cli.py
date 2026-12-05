import os
import subprocess
import sys


def test_cli_workflow(tmp_path):
    root = tmp_path / "entrada"
    root.mkdir()
    source = root / "foto.PNG"
    source.write_bytes(b"ficticio")
    data = tmp_path / "dados"
    env = dict(os.environ, FILEORGANIZER_DATA_DIR=str(data), PYTHONIOENCODING="utf-8")

    def run(*args, stdin=""):
        return subprocess.run([sys.executable, "-m", "fileorganizer", *map(str, args)], env=env,
                              input=stdin, capture_output=True, encoding="utf-8", check=False)

    assert run("--help").returncode == 0
    assert "Imagens" in run("scan", root).stdout
    assert run("organize", root, "--mode", "category", "--dry-run").returncode == 0
    assert run("organize", root).returncode == 0 and source.exists() and not data.exists()
    assert run("organize", root, "--apply", "--dry-run").returncode == 2
    assert run("scan", root / "ausente").returncode == 1
    csv = tmp_path / "relatorio.csv"
    result = run("organize", root, "--apply", "--csv", csv)
    assert result.returncode == 0, result.stderr
    assert (root / "Imagens" / source.name).exists() and csv.is_file()
    history = run("history")
    identifier = history.stdout.split()[0]
    assert run("undo", identifier).returncode == 0 and not source.exists()
    assert run("undo", identifier, stdin="s\n").returncode == 0 and source.exists()
    assert run("undo", "nao-existe", "--apply").returncode == 1
