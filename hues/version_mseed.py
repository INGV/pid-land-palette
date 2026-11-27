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
# Retrieves a specific version of a Digital Object and produces its
# waveform representation in miniSEED format.
#
# The requested version can be returned as a complete waveform file
# or as a time-windowed waveform stream when start and end parameters
# are provided.
#
# The waveform file is resolved from the version history and retrieved
# from the appropriate production or historical SDS archive.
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
#    Metadata
#         Retrieves the current metadata of a Digital Object to determine
#         the appropriate waveform archive.
#
#    Provenance
#         Retrieves the requested historical version of a Digital Object.
#
#    MSeed
#         Resolves and prepares miniSEED waveform data, supporting both
#         complete files and time-windowed streams.
#
# -------------------------------------------------------------------------
"""

from palette.modules.mseed import MSeed


class VersionMSeedHue:

    def __init__(self, log, config, meta, prov):
        self.log = log
        self.config = config
        self.meta = meta
        self.prov = prov
        self.mseed = MSeed(config=config, log=log)

    async def represent(self, handle, version, start=None, end=None):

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
        return self.build_representation(document, params)

    # --------------------------------------------------------
    # Parse request
    # --------------------------------------------------------

    def parse_request(self, handle, version, start=None, end=None):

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

        if bool(params["start"]) != bool(params["end"]):
            raise ValueError("Both start and end are required for slicing")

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
                    "message": "Waveform file or requested time interval not found"
                }
            }

        #
        # Full miniSEED file
        #
        if result["type"] == "file":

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

        #
        # Sliced miniSEED stream
        #
        if result["type"] == "stream":

            return {
                "status": "ok",
                "kind": "binary",
                "content": {
                    "type": "stream",
                    "stream": result["stream"],
                    "filename": document["file_name"]
                }
            }

        raise ValueError(
            f"Unsupported MSeed result type: {result.get('type')}"
        )

