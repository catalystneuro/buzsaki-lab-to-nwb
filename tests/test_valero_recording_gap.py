"""The Valero (DANDI:000568) check of a signal file that ends before the epochs, on small synthetic sessions.

fCamk2_201013_sess2 is the real case: the amplifier recording of its last sub-session ends 49.952 s before that
sub-session's time.dat, and session.mat's duration and nSamples give the shorter length.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pytest
from pynwb import NWBFile
from scipy.io import savemat

from buzsaki_lab_to_nwb.valero.ecephys_interface import ValeroEcephysInterface

N_CHANNELS, RATE, LFP_RATE = 2, 100.0, 10.0
# Two sub-sessions, 0-10 s and 10-30 s; the epochs and MergePoints end at 30 s
SUBSESSIONS = [("mouse_201013_084747", 0.0, 10.0), ("mouse_201013_121800", 10.0, 30.0)]


def make_session(tmp_path, duration: float, subsessions=SUBSESSIONS, lfp_seconds: float = None):
    """A session folder with session.mat and MergePoints, and a signals folder with an .lfp of `lfp_seconds`."""
    session_id = "mouse_201013_sess2"
    folder = tmp_path / "share" / session_id
    folder.mkdir(parents=True)
    # A cell array of structs, which read_mat returns as a list of dicts, as for the lab's session.mat files
    epochs = np.empty(len(subsessions), dtype=object)
    epochs[:] = [dict(name=name, startTime=start, stopTime=stop) for name, start, stop in subsessions]
    groups = np.empty(1, dtype=object)
    groups[0] = np.arange(1, N_CHANNELS + 1)
    session = dict(
        general=dict(duration=duration),
        extracellular=dict(
            nChannels=N_CHANNELS,
            sr=RATE,
            srLfp=LFP_RATE,
            leastSignificantBit=0.195,
            nSamples=duration * RATE,
            electrodeGroups=dict(channels=groups),
        ),
        epochs=epochs,
    )
    savemat(folder / f"{session_id}.session.mat", dict(session=session))
    names = np.empty(len(subsessions), dtype=object)
    names[:] = [name for name, _, _ in subsessions]
    merge_points = dict(
        timestamps=np.array([[start, stop] for _, start, stop in subsessions]),
        foldernames=names,
    )
    savemat(folder / f"{session_id}.MergePoints.events.mat", dict(MergePoints=merge_points))
    signals = tmp_path / "signals" / session_id
    signals.mkdir(parents=True)
    n_samples = int(round((duration if lfp_seconds is None else lfp_seconds) * LFP_RATE))
    data = np.arange(n_samples * N_CHANNELS, dtype=np.int16).reshape(n_samples, N_CHANNELS)
    data.tofile(signals / f"{session_id}.lfp")
    return ValeroEcephysInterface(folder_path=folder, signals_folder_path=signals)


def test_signal_with_session_length_ending_inside_last_subsession_is_accepted(tmp_path):
    interface = make_session(tmp_path, duration=25.0)
    gap = interface.recording_gap()
    assert gap == dict(duration=25.0, end=30.0, shortfall=5.0, subsession="mouse_201013_121800")
    path, external = interface.find_signal(".lfp", LFP_RATE)
    assert external and path.name == "mouse_201013_sess2.lfp"

    sentence = interface.gap_sentence()
    assert "ends at 25.000 s, 5.000 s before the end of the last sub-session (mouse_201013_121800)" in sentence
    assert "runs to 30.000 s" in sentence and "no electrophysiology data exist for the gap" in sentence

    nwbfile = NWBFile(
        session_description="test",
        identifier="test",
        session_start_time=datetime(2020, 10, 13, tzinfo=ZoneInfo("America/New_York")),
    )
    interface.add_to_nwbfile(nwbfile, metadata={}, write_raw=False, require_signals=True)
    description = nwbfile.processing["ecephys"]["LFP"]["ElectricalSeriesLFP"].description
    assert sentence[:-1] in description


def test_session_without_gap_gets_no_sentence(tmp_path):
    interface = make_session(tmp_path, duration=30.0)
    assert interface.recording_gap() is None and interface.gap_sentence() is None
    assert interface.find_signal(".lfp", LFP_RATE)[1]


@pytest.mark.parametrize(
    "duration, lfp_seconds, subsessions",
    [
        (30.0, 25.0, SUBSESSIONS),  # session.mat says 30 s: the short .lfp is another recording
        (25.0, 24.0, SUBSESSIONS),  # the .lfp is shorter than session.mat's own length
        (40.0, 40.0, SUBSESSIONS),  # longer than the epochs, as in fCamk2_201015_sess4
        # the shortfall reaches into the first sub-session: the second starts at 26 s, after the recording ends
        (25.0, 25.0, [("mouse_201013_084747", 0.0, 26.0), ("mouse_201013_121800", 26.0, 30.0)]),
    ],
)
def test_other_mismatches_are_rejected(tmp_path, duration, lfp_seconds, subsessions):
    interface = make_session(tmp_path, duration=duration, subsessions=subsessions, lfp_seconds=lfp_seconds)
    with pytest.raises(ValueError, match="so it is not this recording"):
        interface.find_signal(".lfp", LFP_RATE)
