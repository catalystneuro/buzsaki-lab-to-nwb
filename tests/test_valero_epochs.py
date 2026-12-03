"""The Valero (DANDI:000568) epochs: environment labels checked against the tracking, and the injection sentence.

The real cases: in fCamk3_201102_sess13 the CNOMaze epoch has environment "Home cage", in fCamk3_201109_sess18 the
CNOMaze epoch has "CNOPostStim" and the Maze epoch "Linear Maze", and in fCamk1_200902_sess13 the Maze epoch has
"LinearMaze"; the tracking covers each of these maze epochs.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pytest
from pynwb import NWBFile
from scipy.io import savemat

from buzsaki_lab_to_nwb.valero.epochsinterface import (
    ValeroEpochsInterface,
    corrected_environments,
    injection_sentence,
)

# (name, start, stop, behavioralParadigm, environment, notes)
EPOCHS = [
    ("s_201102_085324", 0.0, 100.0, "BaselinePre", "Home cage", None),
    ("s_201102_104543", 100.0, 200.0, "Maze", "Linear Maze", None),
    ("s_201102_121948", 200.0, 300.0, "BaselinePost", "Home cage", None),
    ("s_201102_131417", 300.0, 400.0, "CNOPre", "Home cage", "100ul CNO, 5mg/Kg"),
    ("s_201102_150838", 400.0, 500.0, "CNOMaze", "Home cage", None),
    ("s_201102_154412", 500.0, 600.0, "CNOPostStim", "Home cage", None),
    ("s_201102_164836", 600.0, 700.0, "CNOMaze2", "CNOPostStim", None),
]


def as_epochs(rows):
    epochs = []
    for name, start, stop, paradigm, environment, notes in rows:
        epoch = dict(name=name, startTime=start, stopTime=stop, behavioralParadigm=paradigm, environment=environment)
        if notes:
            epoch["notes"] = notes
        epochs.append(epoch)
    return epochs


def tracking(intervals, with_lin=True, track_cm=110.0):
    """A Behavior.mat struct with the mouse running the whole track during each (start, stop) interval."""
    timestamps = np.concatenate([np.arange(start, stop, 0.1) for start, stop in intervals])
    lin = (np.sin(timestamps) + 1) / 2 * track_cm
    position = dict(x=lin.copy(), y=np.zeros_like(lin))
    if with_lin:
        position["lin"] = lin
    return dict(timestamps=timestamps, position=position)


def test_maze_epochs_on_the_track_get_linear_maze():
    # tracked in Maze (100-200) and CNOMaze (400-500); CNOMaze2 (600-700) has no tracking
    result = corrected_environments(as_epochs(EPOCHS), tracking([(100, 200), (400, 500)]))
    assert result == [
        ("Home cage", None),
        ("Linear maze", None),  # a spelling, normalized without a note
        ("Home cage", None),
        ("Home cage", None),
        ("Linear maze", "environment in the lab's session.mat: Home cage"),
        ("Home cage", None),  # not a maze epoch: kept even though it is not checked against the tracking
        ("CNOPostStim", None),  # a maze epoch without tracking: the label is kept
    ]


def test_maze_epoch_with_other_label_and_tracking_is_corrected():
    result = corrected_environments(as_epochs(EPOCHS), tracking([(600, 700)]))
    assert result[-1] == ("Linear maze", "environment in the lab's session.mat: CNOPostStim")


@pytest.mark.parametrize(
    "intervals, with_lin, track_cm",
    [
        ([(400, 420)], True, 110.0),  # tracked over a fifth of the epoch only
        ([(400, 500)], True, 30.0),  # the linearized position covers a small part of the track
        (None, True, 110.0),  # no tracking file
    ],
)
def test_maze_epoch_without_confirming_tracking_keeps_its_label(intervals, with_lin, track_cm):
    data = None if intervals is None else tracking(intervals, with_lin=with_lin, track_cm=track_cm)
    assert corrected_environments(as_epochs(EPOCHS), data)[4] == ("Home cage", None)


def test_tracking_without_linearized_position_is_enough():
    assert corrected_environments(as_epochs(EPOCHS), tracking([(400, 500)], with_lin=False))[4][0] == "Linear maze"


def test_injection_sentence_names_drug_dose_and_blocks():
    sentence = injection_sentence(as_epochs(EPOCHS))
    assert "after an injection of CNO (100ul CNO, 5mg/Kg, as in the epoch notes), from 300 s" in sentence
    assert "(CNOPre, CNOMaze, CNOPostStim, CNOMaze2), which the paper does not analyse." in sentence


def test_session_without_injection_gets_no_sentence():
    assert injection_sentence(as_epochs([row[:5] + (None,) for row in EPOCHS])) is None


def test_epochs_table_holds_corrected_label_and_note(tmp_path):
    session_id = "s_201102_sess13"
    folder = tmp_path / session_id
    folder.mkdir()
    epochs = np.empty(len(EPOCHS), dtype=object)
    epochs[:] = as_epochs(EPOCHS)
    savemat(folder / f"{session_id}.session.mat", dict(session=dict(epochs=epochs)))
    savemat(folder / f"{session_id}.Behavior.mat", dict(behavior=tracking([(100, 200), (400, 500)])))
    nwbfile = NWBFile(
        session_description="test",
        identifier="test",
        session_start_time=datetime(2020, 11, 2, tzinfo=ZoneInfo("America/New_York")),
    )
    ValeroEpochsInterface(folder_path=folder).add_to_nwbfile(nwbfile, metadata={})
    table = nwbfile.epochs.to_dataframe()
    assert list(table["environment"]) == [
        "Home cage",
        "Linear maze",
        "Home cage",
        "Home cage",
        "Linear maze",
        "Home cage",
        "CNOPostStim",
    ]
    assert table["notes"].iloc[4] == "environment in the lab's session.mat: Home cage"
    assert table["notes"].iloc[3] == "100ul CNO, 5mg/Kg"
    assert "the notes give the lab's label" in nwbfile.epochs.description
