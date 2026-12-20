from unittest.mock import patch

import pytest

import app as entrypoint


@pytest.mark.parametrize(
    ("exported_key", "lookup_enabled"),
    [(None, True), ("", False)],
)
@pytest.mark.parametrize("key_name", ["ABUSEIPDB_API_KEY", "VIRUSTOTAL_API_KEY"])
def test_startup_reads_project_env_and_preserves_exported_values(tmp_path, monkeypatch, key_name, exported_key, lookup_enabled):
    monkeypatch.setenv(key_name, "restore-original-after-startup-test")
    if exported_key is None:
        monkeypatch.delenv(key_name)
    else:
        monkeypatch.setenv(key_name, exported_key)

    project = tmp_path / "project"
    project.mkdir()
    (project / ".env").write_text(f"{key_name}=file-only-key\n", encoding="utf-8")
    monkeypatch.setattr(entrypoint, "__file__", str(project / "app.py"))
    monkeypatch.chdir(tmp_path)

    with patch.object(entrypoint, "serve") as serve:
        entrypoint.main()

    serve.assert_called_once_with(
        entrypoint.app, host="127.0.0.1", port=5000, max_request_body_size=entrypoint.MAX_REQUEST_BYTES,
    )
    with entrypoint.app.test_client() as client:
        response = client.get("/")

    assert response.status_code == 200
    assert ('type="submit" disabled' not in response.text) == lookup_enabled
    assert "file-only-key" not in response.text
