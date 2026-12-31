from pathlib import Path

WORKER = Path(__file__).parents[1] / "infra" / "azure" / "run-worker.sh"


def test_azcopy_release_is_pinned_and_verified_before_install():
    script = WORKER.read_text()

    assert "azcopy_version=10.34.4" in script
    assert (
        "https://github.com/Azure/azure-storage-azcopy/releases/download/"
        "v${azcopy_version}/${azcopy_archive}"
    ) in script
    assert "7116b1faf2c2174ff1d4fb663b15f43212828d931b92c5c3e35aa12c047d7a01" in script
    assert "https://aka.ms/downloadazcopy-v10-linux" not in script
    assert (
        script.index("sha256sum --check --status")
        < script.index('tar -xzf "$azcopy_archive"')
        < script.index('install -m 755 "azcopy_linux_amd64_${azcopy_version}/azcopy"')
    )
