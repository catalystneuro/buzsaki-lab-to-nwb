"""Convert one Valero et al. 2022 session (DANDI:000568) to NWB."""

from pathlib import Path

from neuroconv.tools.nwb_helpers import (
    configure_and_write_nwbfile,
    get_default_backend_configuration,
)
from neuroconv.utils import load_dict_from_file

from buzsaki_lab_to_nwb.utils.iterators import set_streaming_chunks
from buzsaki_lab_to_nwb.valero.converter import ValeroNWBConverter
from buzsaki_lab_to_nwb.valero.valeroherd import add_external_resources
from buzsaki_lab_to_nwb.valero.valeroutils import find_signals_folder
from buzsaki_lab_to_nwb.valero.value_meanings import add_value_meanings

FOLDER_INTERFACES = [
    "Ecephys",
    "Sorting",
    "Epochs",
    "Trials",
    "OptogeneticStimuli",
    "BehaviorLinearTrack",
    "BehaviorLinearTrackRewards",
    "BehaviorSleepStates",
    "RippleEvents",
    "HSEvents",
    "UPDownEvents",
    "Video",
]


def session_to_nwbfile(
    session_dir_path,
    output_dir_path,
    stub_test: bool = False,
    write_electrical_series: bool = True,
    write_lfp: bool = True,
    signals_folder_path=None,
    signals_root_path=None,
    nwbfile_path=None,
    copy_videos: bool = False,
    require_signals: bool = False,
    verbose: bool = False,
) -> Path:
    """Convert a session folder of the Globus share (ValeroM/unindexedSubjets/<mouse>/<session>).

    `signals_folder_path` is a folder with <session>.lfp and <session>.dat from the 2023 source copy (Google Drive,
    ValeroM/<mouse>/<session>), used for the LFP and wide-band signal when the session folder lacks them; everything
    else comes from the session folder. `signals_root_path` is the root of such a copy instead: the session's folder
    is looked up in it by name (see `find_signals_folder`).

    The file is `nwbfile_path`, or by default `<output_dir_path>/<session>.nwb`, named `<session>_no_raw_data.nwb`
    when `write_electrical_series=False` leaves out the wide-band signal. With `copy_videos`, the videos are copied
    next to the file under their DANDI names (see ValeroVideoInterface). With `require_signals`, the conversion stops
    when the .lfp or .dat of a signal that is to be written is found in neither folder.
    """
    session_dir_path = Path(session_dir_path)
    output_dir_path = Path(output_dir_path) / ("nwb_stub" if stub_test else "")
    session_id = session_dir_path.name
    if nwbfile_path is None:
        nwbfile_path = output_dir_path / f"{session_id}{'' if write_electrical_series else '_no_raw_data'}.nwb"
    nwbfile_path = Path(nwbfile_path)
    nwbfile_path.parent.mkdir(parents=True, exist_ok=True)
    if signals_folder_path is None and signals_root_path is not None:
        signals_folder_path = find_signals_folder(signals_root_path, session_id)

    source_data = {name: dict(folder_path=str(session_dir_path)) for name in FOLDER_INTERFACES}
    if signals_folder_path is not None:
        source_data["Ecephys"]["signals_folder_path"] = str(signals_folder_path)
    converter = ValeroNWBConverter(source_data=source_data, session_folder_path=str(session_dir_path), verbose=verbose)
    metadata = converter.get_metadata()
    conversion_options = {name: dict(stub_test=stub_test) for name in FOLDER_INTERFACES}
    conversion_options["Ecephys"].update(
        write_raw=write_electrical_series, write_lfp=write_lfp, require_signals=require_signals
    )
    conversion_options["Video"].update(nwbfile_path=str(nwbfile_path), copy_videos=copy_videos)

    nwbfile = converter.create_nwbfile(metadata=metadata, conversion_options=conversion_options)
    add_external_resources(nwbfile)
    add_value_meanings(nwbfile, load_dict_from_file(Path(__file__).parent / "value_meanings.yaml"))
    backend_configuration = get_default_backend_configuration(nwbfile=nwbfile, backend="hdf5")
    set_streaming_chunks(backend_configuration)
    configure_and_write_nwbfile(
        nwbfile=nwbfile, nwbfile_path=str(nwbfile_path), backend_configuration=backend_configuration
    )
    if verbose:
        print(f"File saved to {nwbfile_path}")
    return nwbfile_path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session_dir_path", type=Path, help="session folder, e.g. ValeroM/fCamk1/fCamk1_200827_sess9")
    parser.add_argument("output_dir_path", type=Path)
    parser.add_argument("--stub", action="store_true")
    parser.add_argument("--no-raw", action="store_true", help="leave out the wide-band signal (.dat)")
    parser.add_argument("--no-lfp", action="store_true", help="leave out the LFP (.lfp)")
    parser.add_argument(
        "--signals-folder",
        type=Path,
        help="folder with <session>.lfp / <session>.dat from the 2023 source copy, for sessions that lack them",
    )
    parser.add_argument(
        "--signals-root",
        type=Path,
        help="root of the 2023 source copy (<mouse>/<session>, or flat), searched for the session's signals folder",
    )
    parser.add_argument("--require-signals", action="store_true", help="stop if a signal to write has no file")
    parser.add_argument("--nwbfile-path", type=Path, help="the output file (default OUTPUT_DIR/SESSION.nwb)")
    parser.add_argument(
        "--copy-videos", action="store_true", help="copy the videos next to the file, under their DANDI names"
    )
    args = parser.parse_args()
    session_to_nwbfile(
        args.session_dir_path,
        args.output_dir_path,
        stub_test=args.stub,
        write_electrical_series=not args.no_raw,
        write_lfp=not args.no_lfp,
        signals_folder_path=args.signals_folder,
        signals_root_path=args.signals_root,
        nwbfile_path=args.nwbfile_path,
        copy_videos=args.copy_videos,
        require_signals=args.require_signals,
        verbose=True,
    )
