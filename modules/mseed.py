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

# MSeed provides access to miniSEED waveform files stored in an SDS archive
# and prepares them for retrieval or time-window extraction.
#
# It acts as the interface between PID-LAND Hues and the underlying
# waveform archive, delegating waveform cutting operations to Cutter.
#
# Its main responsibilities include:
#
#   - Resolving miniSEED file paths according to the SDS directory structure.
#   - Checking filename validity and preventing paths outside the
#     configured archive directory.
#   - Verifying the existence of waveform files.
#   - Parsing absolute date/time values and time-only values.
#   - Building time intervals using the year and Julian day encoded
#     in the SDS filename.
#   - Preparing complete waveform files or time-windowed waveform streams.
#
# The prepare() method supports two operating modes:
#
#   - Full waveform retrieval:
#       When no slicing interval is provided, returns the verified
#       file path without loading the waveform data into memory.
#
#   - Time-window extraction:
#       When start and end are provided, resolves the requested time
#       interval and delegates waveform extraction to Cutter.
#
# The returned dictionary identifies the representation type:
#
#   - type="file": provides the path to the original miniSEED file.
#   - type="stream": provides the extracted ObsPy Stream.
#
# If the requested file does not exist or no waveform data are available
# in the requested interval, prepare() returns None.
#
# -------------------------------------------------------------------------
#
# Required Configuration
#
#    PROD_ARCHIVE
#         Root directory of the production SDS archive.
#
#    VERS_ARCHIVE
#         Root directory of the historical versions SDS archive.
#
#    Archive configuration keys are supplied dynamically through the
#    archive parameter of resolve_path() and prepare().
#
#    If the requested archive key is not configured, the default
#    directory /mnt/archive is used.
#
# -------------------------------------------------------------------------
#
# Required Resources
#
#    SDS Archive
#         Accessible directory containing miniSEED files organized
#         according to the SeisComP Data Structure (SDS) convention:
#
#             YEAR/NETWORK/STATION/CHANNEL.D/FILENAME
#
# -------------------------------------------------------------------------
#
# Required Dependencies
#
#    pathlib
#         Provides filesystem path resolution and validation.
#
#    ObsPy
#         Provides UTCDateTime for waveform time interval handling.
#
#    Cutter
#         Performs miniSEED waveform time-window extraction.
#
# -------------------------------------------------------------------------
"""

from pathlib import Path
from obspy import UTCDateTime
from palette.modules.cutter import Cutter


class MSeed:
    def __init__(self, config, log):
        self.config = config
        self.log = log
        self.cutter = Cutter(config=config, log=log)

    def resolve_path(self, file_name, archive):
        archive_dir = Path(
            self.config.get(archive, "/mnt/archive")
        ).resolve()

        parts = file_name.split(".")
        if len(parts) < 7:
            raise ValueError(f"Invalid SDS filename: {file_name}")

        year, net, sta, cha = parts[5], parts[0], parts[1], parts[3]
        abs_path = (
                archive_dir / year / net / sta / f"{cha}.D" / file_name
        ).resolve()

        if not abs_path.is_relative_to(archive_dir):
            raise ValueError(f"Invalid archive path: {file_name}")

        if not abs_path.is_file():
            self.log.warning("File not found: %s", abs_path)
            return None

        return abs_path

    @staticmethod
    def _parse_absolute_time(value, is_end=False):
        if "T" not in value:
            value += "T23:59:59" if is_end else "T00:00:00"
        return UTCDateTime(value)

    @staticmethod
    def _parse_time_only(value, base_day):
        fields = value.split(":")
        if len(fields) not in (2, 3):
            raise ValueError(f"Invalid time: {value}")

        hour = int(fields[0])
        minute = int(fields[1])
        second = float(fields[2]) if len(fields) == 3 else 0.0

        if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second < 60):
            raise ValueError(f"Invalid time: {value}")

        return base_day + hour * 3600 + minute * 60 + second

    def parse_time_range(self, start, end, year, jday):
        if not start or not end:
            raise ValueError("Both start and end are required for slicing")

        start_is_absolute = "-" in start
        end_is_absolute = "-" in end
        if start_is_absolute != end_is_absolute:
            raise ValueError("start and end must use the same time format")

        if start_is_absolute:
            start_dt = self._parse_absolute_time(start, is_end=False)
            end_dt = self._parse_absolute_time(end, is_end=True)
        else:
            base_day = UTCDateTime(year=int(year), julday=int(jday))
            start_dt = self._parse_time_only(start, base_day)
            end_dt = self._parse_time_only(end, base_day)

        if end_dt < start_dt:
            raise ValueError("end must not be earlier than start")

        return start_dt, end_dt

    def prepare(self, file_name, archive, start=None, end=None):
        abs_path = self.resolve_path(file_name, archive)
        if abs_path is None:
            return None

        # No slicing requested: return the verified path, not file bytes.
        if start is None and end is None:
            return {"type": "file", "path": abs_path}

        parts = file_name.split(".")
        year, jday = parts[5], parts[6]
        start_dt, end_dt = self.parse_time_range(start, end, year, jday)

        stream = self.cutter.cut_mseed_fast(
            str(abs_path), start_dt.isoformat(), end_dt.isoformat()
        )
        if stream is None or len(stream) == 0:
            self.log.info(
                "No waveform data in requested interval: file=%s start=%s end=%s",
                file_name, start, end,
            )
            return None

        return {"type": "stream", "stream": stream}
