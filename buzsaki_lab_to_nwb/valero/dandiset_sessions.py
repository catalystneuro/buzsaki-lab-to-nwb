"""The sessions of DANDI:000568 and the files written for each of them.

The lab's share (ValeroM/unindexedSubjets) has 48 session folders of the four mice. The dandiset holds 28 of them,
the sessions the author asked to have converted in 2023; the 20 others (fCamk3 sess23 to sess25 and 17 of fCamk5)
are not converted.
"""

# Session folders by mouse. The value says whether the session's full file in DANDI:000568 version 0.230705.1633
# holds the whole wide-band signal: 21 do; the files of fCamk1 sess13 to sess19 have none, and the file of fCamk3
# sess17 stops after 378 s. The lab's .dat file exists for all 28 sessions, and the wide-band signal is written for
# all 28, the seven included (decided by Ben Dichter on 2026-11-28).
#
# Units of fCamk3_201102_sess13: the share's folder of this session holds a later spike sorting with 48 units; the
# published file has the 99 units of the 2023 source copy (Google Drive,
# ValeroM/fCamk3/fCamk3_201030_sess12/fCamk3_201102_sess13). The session is converted from the share's folder, so
# the 48 units are written (decided by Ben Dichter on 2026-11-28).
DANDISET_SESSIONS = {
    "fCamk1": {
        "fCamk1_200827_sess9": True,
        "fCamk1_200901_sess12": True,
        "fCamk1_200902_sess13": False,
        "fCamk1_200904_sess15": False,
        "fCamk1_200908_sess16": False,
        "fCamk1_200909_sess17": False,
        "fCamk1_200910_sess18": False,
        "fCamk1_200911_sess19": False,
    },
    "fCamk2": {
        "fCamk2_201012_sess1": True,
        "fCamk2_201013_sess2": True,
        "fCamk2_201014_sess3": True,
        "fCamk2_201015_sess4": True,
    },
    "fCamk3": {
        "fCamk3_201028_sess10_cleanned": True,
        "fCamk3_201029_sess11_cleanned": True,
        "fCamk3_201030_sess12": True,
        "fCamk3_201102_sess13": True,
        "fCamk3_201103_sess14": True,
        "fCamk3_201105_sess16": True,
        "fCamk3_201106_sess17": False,
        "fCamk3_201109_sess18": True,
        "fCamk3_201110_sess19": True,
        "fCamk3_201111_sess20": True,
        "fCamk3_201113_sess22": True,
    },
    "fCamk5": {
        "fCamk5_210406_sess10": True,
        "fCamk5_210407_sess11": True,
        "fCamk5_210408_sess12": True,
        "fCamk5_210412_sess14": True,
        "fCamk5_210414_sess16": True,
    },
}

# The files of a session, in the layout of DANDI:000552 (decided by Ben Dichter on 2026-11-28; the published
# version 0.230705.1633 has a full file and a "no raw data" file per session instead). The key is the suffix of the
# file name and the value the options of `session_to_nwbfile`.
#   processed file: units, behavior, trials, epochs, events, pulses, videos and the LFP, without the wide-band signal
#   raw file: the epochs and the wide-band signal
# Both files hold the same subject and session metadata, device, electrode groups and electrodes table, with the
# same HERD annotations, so each can be used without the other.
SESSION_FILES = {
    "": dict(write_electrical_series=False, write_lfp=True),
    "_raw": dict(raw_only=True),
}


def asset_path(session_id: str, suffix: str = "", has_videos: bool = True) -> str:
    """The DANDI path of a session's file, named as `dandi organize` names the files of DANDI:000552.

    `sub-<mouse>/sub-<mouse>_ses-<session>_behavior+ecephys+image.nwb` for the processed file (without `+image` for
    a session without videos) and `sub-<mouse>/sub-<mouse>_ses-<session>-raw_ecephys.nwb` for the raw file.
    """
    subject = next(mouse for mouse, sessions in DANDISET_SESSIONS.items() if session_id in sessions)
    session = session_id.replace("_", "-")
    if suffix == "_raw":
        return f"sub-{subject}/sub-{subject}_ses-{session}-raw_ecephys.nwb"
    return f"sub-{subject}/sub-{subject}_ses-{session}_behavior+ecephys{'+image' if has_videos else ''}.nwb"
