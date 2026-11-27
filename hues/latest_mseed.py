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
# Hue Contract
# -------------------------------------------------------------------------
#
# A Hue is responsible for producing one specific representation of a
# Digital Object.
#
# Every Hue follows a common workflow:
#
#   1. Parse the incoming request, when required.
#   2. Validate the request parameters, when required.
#   3. Retrieve the required domain information.
#   4. Build the requested representation.
#   5. Return the representation to the caller.
#
# Design Principle
#
# Hues describe the workflow.
# Modules perform the work.
#
# Hues orchestrate the workflow but do not implement infrastructure
# details. Domain-specific capabilities (metadata access, loading,
# conversion, validation, etc.) are delegated to reusable modules.
#
# -------------------------------------------------------------------------
#
# Hue Description
#
# Retrieves the latest available version of a Digital Object and
# returns its waveform data in miniSEED format.
#
# The waveform file is resolved through the object's metadata and
# retrieved from the production SDS archive.
#
# -------------------------------------------------------------------------
#
# Required Configuration
#
#    PROD_ARCHIVE
#         Root directory of the production SDS archive.
#
# -------------------------------------------------------------------------
#
# Required Modules
#
#    Metadata
#         Retrieves the metadata associated with a Digital Object.
#
#    MSeed
#         Resolves and prepares miniSEED waveform data.
#
# -------------------------------------------------------------------------
"""

from palette.modules.mseed import MSeed


class SendLatestHue:

    def __init__(self, log, config, meta):
        self.log = log
        self.config = config
        self.meta = meta
        self.mseed = MSeed(config=config, log=log)

    async def represent(self, handle):

        #
        # Retrieve metadata
        #
        document = self.meta.do_metadata(handle)

        if not document:
            return {
                "status": "not_found",
                "error": {
                    "code": "PID_NOT_FOUND",
                    "message": "PID not found"
                }
            }

        file_name = document.get("fileId")

        if not file_name:
            return {
                "status": "error",
                "error": {
                    "code": "MISSING_FILE_ID",
                    "message": "Metadata document has no fileId"
                }
            }
        #
        # Prepare waveform representation
        #
        result = self.mseed.prepare(
            file_name=file_name,
            archive="PROD_ARCHIVE"
        )

        if result is None:
            return {
                "status": "not_found",
                "error": {
                    "code": "WAVEFORM_NOT_FOUND",
                    "message": "Waveform file not found"
                }
            }

        #
        # Return representation to PID-LAND
        #
        path = result["path"]

        return {
            "status": "ok",
            "kind": "binary",
            "content": {
                "type": "file",
                "path": str(path),
                "filename": path.name
            }
        }
