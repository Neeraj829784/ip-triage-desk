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
    assert 'type="submit" disabled' not in response.text
    assert ("Analyze sends each unique public address to" in response.text) == lookup_enabled
    assert "Spamhaus DROP checks run locally" in response.text
    assert "file-only-key" not in response.text


@pytest.mark.parametrize("abuse,vt", [(False, False), (True, False), (False, True), (True, True)])
def test_source_cards_report_key_presence_without_contacting_providers(monkeypatch, abuse, vt):
    if abuse:
        monkeypatch.setenv("ABUSEIPDB_API_KEY", "private-abuse-value")
    if vt:
        monkeypatch.setenv("VIRUSTOTAL_API_KEY", "private-vt-value")
    with entrypoint.app.test_client() as client:
        page = client.get("/").text

    assert f"{int(abuse) + int(vt)} of 2 configured" in page
    assert "private-abuse-value" not in page and "private-vt-value" not in page
    assert ("VirusTotal may scan queried addresses" in page) == vt
    for source, enabled in [("abuseipdb", abuse), ("virustotal", vt)]:
        card = page.split(f'id="source-{source}"', 1)[1].split("</section>", 1)[0]
        assert ("<strong>Configured</strong>" in card) == enabled
        assert ("<strong>Key required</strong>" in card) != enabled
        assert (f"{source.upper()}_API_KEY" in card) != enabled
        assert "Evidence available" not in card
