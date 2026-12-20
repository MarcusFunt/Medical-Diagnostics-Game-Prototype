"""Dispatch storage and validation without changing existing waveform blobs."""
import volume_store
import waveform_store


def _store(manifest):
    return volume_store if manifest.get("format") == "u16le-volume" else waveform_store


def validate_artifact_manifest(manifest):
    if _store(manifest) is volume_store:
        return volume_store.validate_volume(manifest)
    return waveform_store.validate_waveform_manifest(manifest)


def verify_artifact(manifest, data):
    if _store(manifest) is volume_store:
        return volume_store.verify_volume(manifest, data)
    return waveform_store.verify_waveform(manifest, data)


def create_tables(connection):
    waveform_store.create_tables(connection)
    volume_store.create_tables(connection)


def put(connection, manifest, data):
    return _store(manifest).put(connection, manifest, data)


def get(connection, manifest):
    return _store(manifest).get(connection, manifest)


def public_manifest(manifest):
    if _store(manifest) is volume_store:
        return volume_store.public_volume(manifest)
    return waveform_store.public_manifest(manifest)
