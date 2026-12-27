"""Inputs for fresh numerical experiments.

The old protocol files are immutable. They can name private records that
motivated a study and are excluded from this distribution. A public replay
has its own manifest, pinned together with all numerical inputs, and cannot
certify the private investigation.
"""
from hashlib import sha256
from .dispatch import parse_numeric
from .host import checked
from .ledger import require


MANIFESTS = {
    'origin': '7e410058b5c73f124a6075066a92b19988a16b1c8aa7938cee39b7324868c963',
    'cluster': 'f7a63877b719c86fb045c255361c8136080c701fd93ef8a96a33a87e2baf980e',
    'pair': '1d0f46f8c55bc48e30172a01efc8b9cf287cc0c2fcccc3163efb9bf2156538c3',
    'probe_lag': '1103a10c2b3890ad4d294667f8b677e114494d2d1831921d54b7eb0e97a2c98a',
    'guard': 'a5104f01ed8b54fdc1ae1b35da2551b242afeb2a9464fc52303de3732b1227f2',
    'holdout': '0f6145c412a33670ea8e1cbbb0d21ccdef46bcaf2b5a944fedbb7a2dcf921e7f',
}


def load(root, name, protocol):
    path = f'inputs/replay/{name}.json'
    raw = checked(root, path).read_bytes()
    require(sha256(raw).hexdigest() == MANIFESTS[name], 'replay manifest changed ' + name)
    manifest = parse_numeric(raw.decode('utf-8-sig'))
    require(manifest['protocol'] == protocol and protocol in manifest['sources'],
            'unexpected replay protocol')
    inputs = {}
    for key, expected in manifest['sources'].items():
        data = checked(root, key).read_bytes()
        require(sha256(data).hexdigest() == expected, 'changed study input ' + key)
        inputs[key] = parse_numeric(data.decode('utf-8-sig'))
    return inputs
