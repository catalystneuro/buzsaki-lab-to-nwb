"""The sessions of DANDI:000568 and the files written for each of them.

The lab's share (ValeroM/unindexedSubjets) has 48 session folders of the four mice. The dandiset holds 28 of them,
the sessions the author asked to have converted in 2023; the 20 others (fCamk3 sess23 to sess25 and 17 of fCamk5)
are not converted.
"""

# Session folders by mouse. The value says whether the session's full file in DANDI:000568 version 0.230705.1633
# holds the whole wide-band signal: 21 do; the files of fCamk1 sess13 to sess19 have none, and the file of fCamk3
# sess17 stops after 378 s.
#
# OPEN DECISION (units of fCamk3_201102_sess13). The share's folder of this session holds a later spike sorting with
# 48 units; the published file has the 99 units of the 2023 source copy. The session is converted from the folder
# that `convert_all_sessions.py` is given, so the 48 units are written. To keep the 99 units, convert this one
# session from its folder in the 2023 copy (Google Drive, ValeroM/fCamk3/fCamk3_201030_sess12/fCamk3_201102_sess13)
# as the session folder; its other files (epochs, pulses, ripples) are then the 2023 versions too.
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

# OPEN DECISION (file layout). The dandiset has two files per session, and this table keeps that layout: a full
# file, and a "no raw data" file that has neither the wide-band signal nor the LFP (as in the 2023 files). The key is
# the suffix of the file name and the value the signals written. For the layout of DANDI:000552 (a processed file
# with the LFP and a raw file with only the electrodes, the epochs and the wide-band signal), this table changes
# and `session_to_nwbfile` needs a mode that runs only the Ecephys and Epochs interfaces, as the Huszar conversion
# has (`raw_only`).
SESSION_FILES = {
    "": dict(write_electrical_series=True, write_lfp=True),
    "_no_raw_data": dict(write_electrical_series=False, write_lfp=False),
}


def session_files(session_id: str, add_missing_wide_band: bool = False) -> dict:
    """{file name suffix: signals to write} for a session of the dandiset.

    OPEN DECISION (wide-band signal of the seven sessions that lack it in the dandiset). The lab's .dat file exists
    for all 28 sessions. By default a session's full file gets the wide-band signal only if its published file has
    the whole signal; `add_missing_wide_band` writes it for the seven other sessions too.
    """
    published_wide_band = next(
        sessions[session_id] for sessions in DANDISET_SESSIONS.values() if session_id in sessions
    )
    files = {suffix: dict(signals) for suffix, signals in SESSION_FILES.items()}
    if not (published_wide_band or add_missing_wide_band):
        for signals in files.values():
            signals["write_electrical_series"] = False
    return files
