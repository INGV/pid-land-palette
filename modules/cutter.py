#!/usr/bin/env python3
"""
============
# LEGAL-INFO
============
# Disclaimer:
    This program is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    any later version.
    This script is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY.

# Copyright:
    2026 Massimo Fares, INGV - Italy <massimo.fares@ingv.it>;
    EIDA Italia Team, INGV - Italy <adaisacd.ont@ingv.it>

# License:
    GPLv3

# Platform:
    Linux

# Author:
    Massimo Fares, INGV - Italy <massimo.fares@ingv.it>
"""

"""
# -------------------------------------------------------------------------
# Module Description
# -------------------------------------------------------------------------

# Cutter provides miniSEED waveform time-window extraction operations.
#
# Its main responsibilities include:
#
#   - Reading miniSEED waveform files.
#   - Extracting waveform data within a requested time interval.
#   - Checking temporal overlap using waveform headers before reading
#     the complete waveform file.
#   - Returning the resulting ObsPy Stream or None when no data
#     overlap the requested interval.
#
# Two cutting strategies are available:
#
#   - cut_mseed_basic(): reads the complete waveform file before trimming.
#   - cut_mseed_fast(): checks temporal overlap using headers first,
#     avoiding unnecessary waveform data reads.
#
# -------------------------------------------------------------------------
#
# Required Configuration
#
#    None.
#
#    The config object is accepted by the constructor but is not
#    currently used by the implementation.
#
# -------------------------------------------------------------------------
#
# Required Resources
#
#    None.
#
# -------------------------------------------------------------------------
#
# Required Dependencies
#
#    ObsPy
#         Provides miniSEED waveform reading, UTCDateTime handling
#         and Stream trimming operations.
#
# -------------------------------------------------------------------------
"""

from obspy import read, UTCDateTime


class Cutter:

    def __init__(self, config, log):
        self.config = config
        self.log = log

    def cut_mseed_basic(self, file_path, t1, t2):
        t1 = UTCDateTime(t1)
        t2 = UTCDateTime(t2)

        self.log.debug(f"[CUT-basic] file={file_path} start={t1} end={t2}")

        st = read(file_path)

        st.trim(starttime=t1, endtime=t2)

        if len(st) == 0:
            self.log.debug("[CUT-basic] empty result")
            return None

        self.log.debug(
            f"[CUT-basic-result] traces={len(st)} "
            f"npts={[tr.stats.npts for tr in st]}"
        )

        return st

    def cut_mseed_fast(self, file_path, t1, t2):
        t1 = UTCDateTime(t1)
        t2 = UTCDateTime(t2)

        self.log.debug(f"[CUT-fast] file={file_path} start={t1} end={t2}")

        st_head = read(file_path, headonly=True)

        if not st_head:
            return None

        overlap = any(
            not (t2 < tr.stats.starttime or t1 > tr.stats.endtime)
            for tr in st_head
        )

        if not overlap:
            self.log.debug("[CUT-fast] no overlap")
            return None

        st = read(file_path)

        st.trim(starttime=t1, endtime=t2)

        if len(st) == 0:
            self.log.debug("[CUT-fast] empty result after trim")
            return None

        self.log.debug(
            f"[CUT-fast-result] traces={len(st)} "
            f"npts={[tr.stats.npts for tr in st]}"
        )

        return st