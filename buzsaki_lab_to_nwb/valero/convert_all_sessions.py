"""Convert the 28 sessions of DANDI:000568 (Valero et al. 2022), one at a time.

Each session gets the files of `dandiset_sessions.SESSION_FILES`: `<session>.nwb` and `<session>_no_raw_data.nwb`.
"""

import traceback
from pathlib import Path

from buzsaki_lab_to_nwb.valero.convert_session import session_to_nwbfile
from buzsaki_lab_to_nwb.valero.dandiset_sessions import DANDISET_SESSIONS, session_files

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root_path", type=Path, help="the Globus ValeroM/unindexedSubjets folder")
    parser.add_argument("output_dir_path", type=Path)
    parser.add_argument(
        "--signals-root",
        type=Path,
        help="root of the 2023 source copy (Google Drive ValeroM: <mouse>/<session>), for the .lfp and .dat files "
        "that the session folders lack",
    )
    parser.add_argument("--stub", action="store_true", help="only the first samples of the LFP and wide-band signal")
    parser.add_argument("--no-raw", action="store_true", help="leave the wide-band signal (.dat) out of every file")
    parser.add_argument(
        "--add-missing-wide-band",
        action="store_true",
        help="also write the wide-band signal of the seven sessions whose published file lacks it",
    )
    parser.add_argument("--only", nargs="+", help="convert only the sessions whose name contains one of these texts")
    parser.add_argument("--copy-videos", action="store_true", help="copy the videos next to each file (DANDI names)")
    args = parser.parse_args()

    failed = []
    for subject, sessions in DANDISET_SESSIONS.items():
        for session_id in sessions:
            if args.only and not any(text in session_id for text in args.only):
                continue
            session_dir_path = args.project_root_path / subject / session_id
            output_dir_path = args.output_dir_path / ("nwb_stub" if args.stub else "")
            for suffix, signals in session_files(session_id, args.add_missing_wide_band).items():
                if args.no_raw:
                    signals["write_electrical_series"] = False
                try:
                    session_to_nwbfile(
                        session_dir_path,
                        args.output_dir_path,
                        stub_test=args.stub,
                        signals_root_path=args.signals_root,
                        nwbfile_path=output_dir_path / f"{session_id}{suffix}.nwb",
                        copy_videos=args.copy_videos,
                        require_signals=True,
                        verbose=True,
                        **signals,
                    )
                except Exception:
                    failed.append(f"{session_id}{suffix}")
                    print(f"ERROR ({session_id}{suffix}):\n{traceback.format_exc()}")
    if failed:
        raise SystemExit(f"{len(failed)} file(s) failed: {', '.join(failed)}")
