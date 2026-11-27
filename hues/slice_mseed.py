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
# Retrieves a specific version of a Digital Object and produces a
# time-windowed waveform representation in miniSEED format.
#
# The requested version is retrieved through its provenance record.
# The waveform file is resolved from the appropriate archive, and
# the requested temporal interval is extracted.
#
# -------------------------------------------------------------------------
#
# Required Configuration
#
#    PROD_ARCHIVE
#         Root directory of the production SDS archive.
#
#    VERS_ARCHIVE
#         Root directory of the archived SDS versions.
#
# -------------------------------------------------------------------------
#
# Required Modules
#
#    Provenance
#         Retrieves the requested Digital Object version.
#
#    Metadata
#         Retrieves the current metadata used to determine the
#         appropriate waveform archive.
#
#    MSeed
#         Resolves and prepares miniSEED waveform data, including
#         temporal extraction.
#
# -------------------------------------------------------------------------
"""

from palette.modules.mseed import MSeed


class VersionMSeedSlicedHue:

    def __init__(self, log, config, meta, prov):
        self.log = log
        self.config = config
        self.meta = meta
        self.prov = prov
        self.mseed = MSeed(config=config, log=log)

    async def represent(self, handle, version, start, end):

        #
        # Parse request
        #
        params = self.parse_request(handle, version, start, end)

        #
        # Validate request
        #
        self.validate(params)

        #
        # Retrieve domain information
        #
        document = self.retrieve(params)

        if document is None:
            return {
                "status": "not_found",
                "error": {
                    "code": "VERSION_NOT_FOUND",
                    "message": "Version or associated metadata not found"
                }
            }

        #
        # Build representation
        #
        representation = self.build_representation(document, params)

        return representation

    # --------------------------------------------------------
    # Parse request
    # --------------------------------------------------------

    def parse_request(self, handle, version, start, end):

        return {
            "handle": handle,
            "version": version,
            "start": start,
            "end": end
        }

    # --------------------------------------------------------
    # Validate request
    # --------------------------------------------------------

    def validate(self, params):

        if not params["handle"]:
            raise ValueError("Missing handle")

        if not params["version"]:
            raise ValueError("Missing version")

        if not params["start"] or not params["end"]:
            raise ValueError("Both start and end are required")

    # --------------------------------------------------------
    # Retrieve domain information
    # --------------------------------------------------------

    def retrieve(self, params):

        #
        # Retrieve requested version
        #
        version_doc = self.prov.get_version(
            params["handle"],
            params["version"]
        )

        if version_doc is None:
            return None

        #
        # Determine referenced file
        #
        file_name = (
            version_doc
            .get("schema_file", {})
            .get("name")
            or version_doc.get("fileId")
        )

        if not file_name:
            return None

        #
        # Determine storage location
        #
        latest_doc = self.meta.do_metadata(
            params["handle"]
        )

        if latest_doc is None:
            return None

        latest_version = str(
            latest_doc.get(
                "dc_hasVersion",
                params["version"]
            )
        )

        archive = (
            "PROD_ARCHIVE"
            if str(params["version"]) == latest_version
            else "VERS_ARCHIVE"
        )

        return {
            "file_name": file_name,
            "archive": archive
        }

    # --------------------------------------------------------
    # Build representation
    # --------------------------------------------------------

    def build_representation(self, document, params):

        result = self.mseed.prepare(
            file_name=document["file_name"],
            archive=document["archive"],
            start=params["start"],
            end=params["end"]
        )

        if result is None:
            return {
                "status": "not_found",
                "error": {
                    "code": "WAVEFORM_NOT_FOUND",
                    "message": "No waveform data in requested interval"
                }
            }

        #
        # Return representation to PID-LAND
        #
        return {
            "status": "ok",
            "kind": "binary",
            "content": {
                "type": "stream",
                "stream": result["stream"],
                "filename": document["file_name"]
            }
        }