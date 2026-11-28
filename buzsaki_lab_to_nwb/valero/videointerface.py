"""Behavior videos of a Valero session (DANDI:000568), referenced as external files."""

import os
import shutil
import struct
from pathlib import Path
from typing import Optional
from uuid import uuid4

import numpy as np
from neuroconv.basedatainterface import BaseDataInterface
from pydantic import DirectoryPath
from pynwb import NWBFile
from pynwb.image import ImageSeries

from .behaviorinterface import read_position
from .valeroutils import as_list, read_session


def read_avi_header(file_path: Path) -> tuple:
    """(number of frames, frames per second) from the AVI main header (and the OpenDML header, if any)."""
    with open(file_path, "rb") as file:
        head = file.read(1 << 16)
    index = head.find(b"avih")
    if index < 0:
        raise ValueError(f"{file_path} has no AVI main header")
    microseconds_per_frame, _, _, _, total_frames = struct.unpack("<5I", head[index + 8 : index + 28])
    dml = head.find(b"dmlh")
    if dml >= 0:
        total_frames = struct.unpack("<I", head[dml + 8 : dml + 12])[0]
    return total_frames, 1e6 / microseconds_per_frame


class ValeroVideoInterface(BaseDataInterface):
    """One ImageSeries referencing the .avi file of each epoch folder that has one.

    Frame times are the times of the lab's tracking samples: the tracking has one sample per camera frame, at the
    time of the camera's shutter signal in the recording (the times lie on the 30 kHz sample grid and their
    intervals jitter around 33.34 ms; the header of the .avi files says 30.0003 frames per second, a clock that is
    0.4 to 0.8 s early by the end of the five videos of fCamk1 sess12, fCamk3 sess13 and fCamk3 sess17). Frame i of
    a video is taken to be tracking sample i of its epoch. Frames after the last tracking sample (a video often has
    one or two more) are timed at the frame rate of the header. A video of an epoch without tracking samples starts
    at the epoch's start and runs at the header's rate.
    """

    def __init__(self, folder_path: DirectoryPath, verbose: bool = False):
        super().__init__(folder_path=folder_path, verbose=verbose)
        self.session_path = Path(folder_path)
        epochs = as_list(read_session(self.session_path)["epochs"])
        self.videos, self.skipped = [], []
        for epoch in sorted(epochs, key=lambda epoch: float(epoch["startTime"])):
            folder = self.session_path / str(epoch["name"])
            files = sorted(folder.glob("*.avi")) if folder.is_dir() else []
            if len(files) == 1:
                self.videos.append((files[0], float(epoch["startTime"]), float(epoch["stopTime"])))
            elif files:
                self.skipped.append(folder.name)
        if self.skipped:
            raise ValueError(
                f"{self.session_path.name}: more than one .avi file in the epoch folder(s) {', '.join(self.skipped)}"
            )

    @staticmethod
    def frame_times(n_frames: int, rate: float, tracking_times: np.ndarray, epoch_start: float) -> np.ndarray:
        """Times of a video's frames from the tracking samples of its epoch (see the class notes)."""
        if not tracking_times.size:
            return epoch_start + np.arange(n_frames) / rate
        times = tracking_times[:n_frames]
        extra = n_frames - times.size
        if extra > 0:
            times = np.concatenate((times, times[-1] + np.arange(1, extra + 1) / rate))
        return times

    def add_to_nwbfile(
        self,
        nwbfile: NWBFile,
        metadata: dict,
        stub_test: bool = False,
        nwbfile_path: Optional[str] = None,
        copy_videos: bool = False,
    ):
        """`external_file` holds paths relative to the folder of `nwbfile_path` (or to the session folder).

        With `copy_videos`, each video is copied next to the NWB file under the name `dandi organize` gives the
        external files of an ImageSeries, `<NWB file name without .nwb>/<ImageSeries object id>_external_file_<n>.avi`,
        so that a file written under its DANDI name can be uploaded with its videos as it is.
        """
        if not self.videos:
            return
        if copy_videos and not nwbfile_path:
            raise ValueError("copy_videos needs nwbfile_path")
        tracking, tracking_file = read_position(self.session_path)
        tracking_times = np.asarray(tracking["timestamps"], dtype=float) if tracking is not None else np.array([])
        object_id = str(uuid4())
        external_files, starting_frames, timestamps, notes, rates = [], [], [], [], set()
        for index, (file_path, epoch_start, epoch_stop) in enumerate(self.videos):
            n_frames, rate = read_avi_header(file_path)
            rates.add(f"{rate:.4f}")
            in_epoch = tracking_times[(tracking_times >= epoch_start) & (tracking_times < epoch_stop)]
            if in_epoch.size != n_frames:
                notes.append(
                    f"{file_path.name} has {n_frames} frames and the tracking {in_epoch.size} samples in its epoch"
                )
            starting_frames.append(sum(len(times) for times in timestamps))
            timestamps.append(self.frame_times(n_frames, rate, in_epoch, epoch_start))
            n_late = int(np.sum(timestamps[-1] >= epoch_stop))
            if n_late:
                notes.append(
                    f"the last {n_late} frames of {file_path.name} have no tracking sample, and their times pass "
                    "the end of the epoch"
                )
            if copy_videos:
                target = Path(nwbfile_path).with_suffix("") / f"{object_id}_external_file_{index}{file_path.suffix}"
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file_path, target)
                file_path = target
            base = Path(nwbfile_path).parent if nwbfile_path else self.session_path
            external_files.append(Path(os.path.relpath(file_path, base)).as_posix())
        timestamps = np.concatenate(timestamps)
        if np.any(np.diff(timestamps) <= 0):
            raise ValueError(f"{self.session_path.name}: the frame times of the videos do not increase")
        header_rate = f"the frame rate of the video's header ({' and '.join(sorted(rates))} Hz)"
        if tracking_times.size:
            timing = (
                f"Frame times are the times of the lab's tracking samples ({tracking_file}), one per camera frame, "
                "taken in order from the first frame of each video; frames after the last tracking sample of an epoch "
                f"are timed at {header_rate}, and so is a video of an epoch without tracking samples, from the "
                "epoch's start"
            )
        else:
            timing = (
                "The session has no tracking file, so the source has no frame times: each video starts at the start "
                f"of its epoch and runs at {header_rate}"
            )
        # The object id is chosen before the series is made because the names of the copied videos hold it
        series = ImageSeries.__new__(ImageSeries, object_id=object_id)
        series.__init__(
            name="ImageSeriesTrackingVideo",
            description=(
                "videos of the linear track recorded with a Basler camera, one per track epoch, stored as external "
                f"files. {timing}" + "".join(f"; {note}" for note in notes)
            ),
            external_file=external_files,
            starting_frame=starting_frames,
            format="external",
            timestamps=timestamps,
            unit="n.a.",
        )
        nwbfile.add_acquisition(series)
