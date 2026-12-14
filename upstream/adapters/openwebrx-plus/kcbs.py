# SPDX-License-Identifier: AGPL-3.0-only
"""OpenWebRX+ primary mode for the external KCBS receiver."""

from html import escape
import pickle
import re

from csdr.chain.demodulator import (
    BaseDemodulatorChain, FixedAudioRateChain, FixedIfSampleRateChain, HdStereo, MetaProvider,
)
from owrx.monitor import SocketMonitor
from pycsdr.modules import Convert, ExecModule
from pycsdr.types import Format


def panel_status(message):
    """Keep the receiver report and prepare safe fields for DrmMetaPanel."""
    if not isinstance(message, dict):
        return None
    if any(not isinstance(message.get(key), dict)
           for key in ("status", "media", "signal", "kcbs")):
        return None
    report = message["kcbs"]
    if (report.get("schema") not in ("kcbs-status-1", "kcbs-status-2")
            or report.get("cadence") != "host-500ms"):
        return None
    services = message.get("service_list", [])
    if not isinstance(services, list):
        return None
    out = dict(message)
    if "mode" in out:
        out["drm_mode"] = out["mode"]
    out["mode"] = "KCBS"
    # The panel uses HTML for programme rows. Forward only the display fields.
    rows = []
    for service in services:
        if not isinstance(service, dict):
            return None
        sid = service.get("id")
        label = service.get("label")
        if (not isinstance(sid, str) or not re.fullmatch("[0-9A-F]{1,6}", sid)
                or not isinstance(label, str) or type(service.get("is_audio")) is not bool):
            return None
        rows.append({"id": sid, "label": escape(label), "is_audio": service["is_audio"]})
    if "service_list" in out:
        out["service_list"] = rows
    return out


class Kcbs(BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain,
           HdStereo, MetaProvider):
    def __init__(self):
        path = SocketMonitor.getNewPathName("kcbs_status")
        self._writer = None
        self._monitor = SocketMonitor(path)
        self._monitor.add_callback(self._forward)
        args = ["kcbs-receiver", "-c", "6", "--sigsrate", "48000", "--audsrate", "48000",
                "-I", "-", "-O", "-", "--status-socket", path]
        pairs = Format.COMPLEX_SHORT
        super().__init__([
            Convert(Format.COMPLEX_FLOAT, pairs),
            ExecModule(pairs, pairs, args),
        ])
        self._monitor.start()

    def getFixedAudioRate(self):
        return 48000

    def getFixedIfSampleRate(self):
        return 48000

    def supportsSquelch(self):
        return False

    def setMetaWriter(self, writer):
        self._writer = writer

    def _forward(self, message):
        writer = self._writer
        if writer is not None:
            status = panel_status(message)
            if status is not None:
                writer.write(pickle.dumps(status))

    def stop(self):
        self._writer = None
        try:
            super().stop()
        finally:
            self._monitor.stop()
