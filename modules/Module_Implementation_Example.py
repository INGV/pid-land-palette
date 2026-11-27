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
# Script Description
# -------------------------------------------------------------------------

# This script demonstrates the recommended development approach for
# implementing and testing PID-LAND modules independently of the
# PID-LAND application.
#
# It provides a practical example based on the MSeed module, showing
# how a module can be developed, configured, instantiated and tested
# without requiring the complete PID-LAND runtime environment.
#
# The script combines two logically separate components:
#
#   1. Module Implementation
#
#      Contains the actual MSeed class and its operational methods.
#      This is the code intended to become part of the PID-LAND
#      modules package after development and testing.
#
#   2. Standalone Test Harness
#
#      Provides a temporary execution environment for developing,
#      debugging and verifying the module independently.
#      It includes the logger, test configuration, dependency
#      initialization and command-line interface.
#
# Development Approach:
#
#   The development process follows these steps:
#
#   1. Copy the relevant module implementation into a temporary
#      standalone development script.
#
#   2. Implement or adapt the module without introducing dependencies
#      on the PID-LAND application or its internal execution framework.
#
#   3. Provide the required configuration parameters through a local
#      test configuration.
#
#   4. Instantiate the required dependencies independently and inject
#      them into the module through its constructor.
#
#   5. Implement test scenarios and execution parameters in the
#      standalone test harness.
#
#   6. Execute the script directly and verify the module behaviour.
#
#   7. Once the implementation has been tested successfully, transfer
#      the module class into the PID-LAND modules package.
#
# Integration Rules:
#
#   Only the actual module implementation must be transferred into
#   the final PID-LAND module.
#
#   The following components belong exclusively to the standalone
#   development environment and must remain outside the final module:
#
#      - Test logger initialization.
#      - Local test configuration.
#      - Command-line argument parsing.
#      - Test execution and result reporting.
#      - Main function and __main__ execution guard.
#
# This approach keeps module development independent from PID-LAND,
# while allowing the same implementation to be integrated later
# through the application's normal initialization and dependency
# injection mechanisms.
#
# -------------------------------------------------------------------------
#
# MSeed Implementation Example
#
#    MSeed
#         Demonstrates the implementation of a module responsible for
#         accessing miniSEED waveform files in an SDS archive and
#         preparing them for retrieval or time-window extraction.
#
#         Its main operations include:
#
#         - Resolving waveform file paths according to the SDS structure.
#         - Checking file existence and archive path validity.
#         - Parsing absolute date/time and time-only intervals.
#         - Preparing complete waveform files or sliced waveform streams.
#         - Delegating waveform cutting operations to Cutter.
#
#    Dependency Injection
#
#         Cutter is instantiated by the test harness and passed
#         explicitly to the MSeed constructor.
#
#         This demonstrates how a module can receive the components
#         it requires without depending on the PID-LAND application
#         to initialize them.
#
# -------------------------------------------------------------------------
#
# Standalone Test Harness
#
#    build_test_logger()
#         Creates a dedicated logger for standalone execution.
#
#    build_test_config()
#         Provides the configuration required by the MSeed implementation,
#         including the production and historical SDS archive paths.
#
#    main()
#         Implements the standalone execution environment.
#         It parses command-line arguments, initializes the configuration,
#         logger and Cutter dependency, instantiates MSeed and executes
#         the requested test.
#
#    Command-line Interface
#
#         --file
#              SDS filename to be tested.
#
#         --archive
#              Archive configuration key.
#              Default: PROD_ARCHIVE.
#
#         --start
#              Optional start time for waveform slicing.
#              Accepts an absolute date/time or a time-only value.
#
#         --end
#              Optional end time for waveform slicing.
#              Accepts an absolute date/time or a time-only value.
#
# -------------------------------------------------------------------------
#
# Test Scenarios
#
#    Full waveform retrieval
#         Resolves the requested SDS file and verifies its existence.
#         Returns the file path without loading waveform data into memory.
#
#    Time-only slicing
#         Extracts a waveform interval using start and end times
#         relative to the year and Julian day encoded in the SDS filename.
#
#    Absolute date/time slicing
#         Extracts a waveform interval using explicit ISO 8601
#         start and end timestamps.
#
#    Missing file or empty interval
#         Verifies the behaviour when the requested file does not exist
#         or no waveform data are available in the requested interval.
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
#    Archive paths are defined in build_test_config() and can be
#    adapted to the local development environment.
#
# -------------------------------------------------------------------------
#
# Required Resources
#
#    SDS Archive
#         Accessible directory containing miniSEED files organized
#         according to the SeisComP Data Structure (SDS) convention.
#
#    Cutter
#         PID-LAND module responsible for extracting waveform data
#         from miniSEED files.
#
# -------------------------------------------------------------------------
#
# Required Dependencies
#
#    ObsPy
#         Provides UTCDateTime for waveform time interval handling.
#
#    Cutter
#         Performs miniSEED waveform time-window extraction.
#
#    Python Standard Library
#         argparse: provides command-line argument parsing.
#
#         logging: provides standalone logging facilities.
#
#         pathlib: handles filesystem paths.
#
# -------------------------------------------------------------------------
"""

import argparse
import logging
import os
from pathlib import Path

from obspy import UTCDateTime
from modules.cutter import Cutter  # Adjust if Cutter lives elsewhere.


class MSeed:
    def __init__(self, config, log, cutter):
        self.config = config
        self.log = log
        self.cutter = cutter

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


# ---------------------------------------------------------------------
# Standalone test harness (temporary development code)
# ---------------------------------------------------------------------
def build_test_logger():
    log = logging.getLogger("mseed_standalone_test")
    log.setLevel(logging.DEBUG)
    if not log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(
            "%(asctime)s - %(levelname)s - %(message)s"
        ))
        log.addHandler(handler)
    return log


def build_test_config():

    config = {
            "PROD_ARCHIVE": "/var/lib/archive/trust",
            "VERS_ARCHIVE": "/var/lib/archive/version"
        }
    return config


def main():
    parser = argparse.ArgumentParser(description="Standalone MSeed test")
    parser.add_argument("--file", required=True, help="SDS filename")
    parser.add_argument("--archive", default="PROD_ARCHIVE")
    parser.add_argument("--start", help="Absolute date/time or time of day")
    parser.add_argument("--end", help="Absolute date/time or time of day")
    args = parser.parse_args()

    log = build_test_logger()
    config = build_test_config()
    cutter = Cutter(config=config, log=log)
    module = MSeed(config=config, log=log, cutter=cutter)

    try:
        result = module.prepare(
            file_name=args.file,
            archive=args.archive,
            start=args.start,
            end=args.end,
        )
    except Exception:
        log.exception("MSeed standalone test failed")
        raise SystemExit(1)

    if result is None:
        log.warning("No file or no waveform data returned.")
    elif result["type"] == "file":
        path = result["path"]
        log.info("Full file resolved: %s (%s bytes)", path, path.stat().st_size)
    else:
        stream = result["stream"]
        log.info("Sliced stream: %d trace(s)", len(stream))
        log.info("Samples per trace: %s", [tr.stats.npts for tr in stream])


if __name__ == "__main__":
    main()