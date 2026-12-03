"""Epochs (sub-sessions) of a Valero session (DANDI:000568)."""

import re
from pathlib import Path

import numpy as np
from neuroconv.basedatainterface import BaseDataInterface
from pydantic import DirectoryPath
from pymatreader import read_mat
from pynwb.epoch import TimeIntervals
from pynwb.file import NWBFile

from .behaviorinterface import TRACK_LENGTH_CM, read_position
from .valeroutils import as_list, read_cell_metrics_session, read_session

LINEAR_MAZE = "Linear maze"
# A maze epoch counts as on the track when the tracking has finite positions over at least this share of the epoch
# and, where the source gives a linearized position, the position covers at least this share of the track
MIN_TRACKED_SHARE, MIN_TRACK_SHARE = 0.5, 0.8

EPOCH_COLUMNS = {
    "name": ("epoch_name", "name of the sub-session folder"),
    "behavioralParadigm": ("behavioral_paradigm", "the lab's label of the epoch (behavioralParadigm)"),
    "environment": (
        "environment",
        "where the mouse was (environment); spellings of the linear maze are written Linear maze",
    ),
    "manipulation": ("manipulation", "stimulation in the epoch (manipulation)"),
    "notes": ("notes", "the lab's notes on the epoch"),
}


def same_epochs(epochs, other_epochs) -> bool:
    return len(epochs) == len(other_epochs) and all(
        epoch["name"] == other["name"] and abs(float(epoch["startTime"]) - float(other["startTime"])) < 1e-3
        for epoch, other in zip(epochs, other_epochs)
    )


def read_epochs(session_path: Path):
    """(epochs, source): from session.mat, or from its copy in cell_metrics when session.mat has names only."""
    epochs = as_list(read_session(session_path)["epochs"])
    if not any("behavioralParadigm" in epoch for epoch in epochs):
        copy = read_cell_metrics_session(session_path)
        if copy is not None and same_epochs(epochs, as_list(copy["epochs"])):
            return as_list(copy["epochs"]), (
                "the copy of session.mat saved in cell_metrics.cellinfo.mat (session.mat itself gives only the "
                "epoch names)"
            )
    return epochs, "session.mat"


def is_linear_maze(label) -> bool:
    """Whether a label is a spelling of the linear maze ("Linear maze", "Linear Maze", "LinearMaze")."""
    return re.sub(r"\s+", "", str(label)).lower() == "linearmaze"


def on_track(position_data, start: float, stop: float) -> bool:
    """Whether the lab's tracking shows the mouse on the linear track from `start` to `stop`.

    `position_data` is the struct of Behavior.mat or Tracking.Behavior.mat (see `read_position`).
    """
    if position_data is None:
        return False
    timestamps = np.asarray(position_data["timestamps"], dtype=float)
    position = position_data["position"]
    inside = (timestamps >= start) & (timestamps < stop) & np.isfinite(np.asarray(position["x"], dtype=float))
    if not inside.any() or (timestamps[inside].max() - timestamps[inside].min()) < MIN_TRACKED_SHARE * (stop - start):
        return False
    if "lin" in position:
        lin = np.asarray(position["lin"], dtype=float)[inside]
        lin = lin[np.isfinite(lin)]
        if lin.size == 0 or lin.max() - lin.min() < MIN_TRACK_SHARE * TRACK_LENGTH_CM:
            return False
    return True


def corrected_environments(epochs, position_data) -> list:
    """(environment, note) of each epoch: the lab's label, corrected where it disagrees with the epoch.

    Spellings of the linear maze become "Linear maze". An epoch whose behavioralParadigm names a maze but whose
    environment is something else (the home cage, or another epoch's label, as in fCamk3_201109_sess18) gets
    "Linear maze" when the tracking shows the mouse on the track in that epoch; the note then gives the source's
    label. Without such tracking the label is kept and the note is None.
    """
    result = []
    for epoch in epochs:
        environment = epoch.get("environment")
        if environment is None:
            result.append((None, None))
        elif is_linear_maze(environment):
            result.append((LINEAR_MAZE, None))
        elif "maze" in str(epoch.get("behavioralParadigm", "")).lower() and on_track(
            position_data, float(epoch["startTime"]), float(epoch["stopTime"])
        ):
            result.append((LINEAR_MAZE, f"environment in the lab's session.mat: {environment}"))
        else:
            result.append((str(environment), None))
    return result


def injection_sentence(epochs):
    """A sentence on the second half of a session that continues after an injection, or None.

    The injection is the first epoch with notes (e.g. "100ul CNO, 5mg/Kg" on CNOPre); the drug is the word of the
    notes that the labels of the later epochs start with (CNO in CNOPre, CNOPreStim, CNOMaze, ...).
    """
    epochs = sorted(epochs, key=lambda epoch: float(epoch["startTime"]))
    index = next((i for i, epoch in enumerate(epochs) if str(epoch.get("notes", "")).strip()), None)
    if not index:
        return None
    rest = epochs[index:]
    labels = [str(epoch.get("behavioralParadigm", "")).strip(" ,") for epoch in rest]
    notes = str(epochs[index]["notes"]).strip()
    words = re.findall(r"[A-Za-z][A-Za-z0-9]*", notes)
    drug = next((word for word in words if any(label.startswith(word) for label in labels)), None)
    injection = f"{drug} ({notes}, as in the epoch notes)" if drug else f"{notes} (the epoch notes)"
    return (
        f"After the post-track baseline, the session continues with a second half after an injection of {injection}, "
        f"from {float(rest[0]['startTime']):.0f} s, with its own home-cage, stimulation and maze blocks "
        f"({', '.join(labels)}), which the paper does not analyse."
    )


class ValeroEpochsInterface(BaseDataInterface):
    """Epochs from session.mat, or from the copy of session.mat in cell_metrics when session.mat has names only."""

    def __init__(self, folder_path: DirectoryPath, verbose: bool = False):
        super().__init__(folder_path=folder_path, verbose=verbose)
        self.session_path = Path(folder_path)
        self.session_id = self.session_path.name

    def add_to_nwbfile(self, nwbfile: NWBFile, metadata: dict, stub_test: bool = False):
        epochs, source = read_epochs(self.session_path)
        fields = [field for field in EPOCH_COLUMNS if any(field in epoch for epoch in epochs)]
        description = f"sub-sessions of the recording, from {source}"
        if "behavioralParadigm" not in fields:
            description += "; the source gives no label for the epochs"
        pulses_path = self.session_path / f"{self.session_id}.uLEDPulses.event.mat"
        if pulses_path.is_file():
            info = read_mat(str(pulses_path), variable_names=["uLEDPulses"])["uLEDPulses"].get("manipulationInfo", {})
            if info.get("effectorType") not in (None, "None"):
                description += (
                    f"; uLEDPulses.manipulationInfo gives effector {info['effectorType']} and injection of "
                    f"{info['injected']} at {float(info['manipulationTime']):.2f} s"
                )
        epochs = sorted(epochs, key=lambda epoch: float(epoch["startTime"]))
        environments = corrected_environments(epochs, read_position(self.session_path)[0])
        if any(note for _, note in environments):
            description += (
                "; where the lab's environment of a maze epoch is not the linear maze but the tracking shows the "
                "mouse on the track, the environment is Linear maze and the notes give the lab's label"
            )
            if "notes" not in fields:
                fields.append("notes")
        nwbfile.epochs = TimeIntervals(name="epochs", description=description)
        for field in fields:
            name, column_description = EPOCH_COLUMNS[field]
            nwbfile.add_epoch_column(name=name, description=column_description)
        for epoch, (environment, note) in zip(epochs, environments):
            row = {EPOCH_COLUMNS[field][0]: str(epoch.get(field, "")) for field in fields}
            if environment is not None:
                row["environment"] = environment
            if note:
                row["notes"] = "; ".join(text for text in (row.get("notes", ""), note) if text)
            nwbfile.add_epoch(start_time=float(epoch["startTime"]), stop_time=float(epoch["stopTime"]), **row)
