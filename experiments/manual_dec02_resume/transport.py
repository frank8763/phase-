"""Use verified ranged readback for each newly published evidence scope."""
from experiments.manual_dec02_stop_archive.close import enable_transport
from experiments.manual_dec02_stop_archive.disk import get_bytes, net
from experiments.manual_four_lane.publish_initializer_inputs import save
from experiments.manual_native_prediction_verification import publish_closed


def install():
    enable_transport()
    original = publish_closed.asset_transfer
    token = net.run([str(net.GH), 'auth', 'token']).stdout.decode().strip()

    def transfer(url, *, source=None, target=None):
        if target is None:
            return original(url, source=source)
        name = target.name.removeprefix('READBACK_')
        expected = target.parent/name
        # Standalone admission receipts retain their original member path.
        if not expected.is_file():
            return original(url, target=target)
        raw = expected.read_bytes()
        asset = dict(id=int(url.split('?', 1)[0].rsplit('/', 1)[1]),
                     name=name, size=len(raw))
        save(target, get_bytes(asset, token, raw))

    publish_closed.asset_transfer = transfer
