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
# Provides human-readable documentation describing the miniSEED waveform
# format and the information associated with a Digital Object.
#
# The document explains the role of StationXML metadata, the SeedLink
# protocol and ObsPy, and describes how PID-LAND provides access to
# waveform data, descriptive metadata, provenance and related resources.
#
# The documentation message can be customized through the
# MESSAGE_DOCUMENT configuration parameter.
#
# -------------------------------------------------------------------------
#
# Required Configuration
#
#    MESSAGE_DOCUMENT
#         Optional custom documentation message.
#         If not defined, the default documentation is returned.
#
# -------------------------------------------------------------------------
#
# Required Modules
#
#    None
#
# -------------------------------------------------------------------------
"""


class DocumentHue:

    def __init__(self, config):

        self.config = config

    async def represent(self):

        #
        # Retrieve domain information
        #
        message = self.retrieve()

        #
        # Build representation
        #
        representation = self.build_representation(message)

        return self._result(
            status="ok",
            content=representation
        )

    #
    # -------------------------------------------------------
    # Pipeline
    # -------------------------------------------------------
    #

    def retrieve(self):

        #
        # Default message
        #
        message_default = """
        The miniSEED format is a compact and widely adopted standard for seismic waveform time series defined by the FDSN.
        It encodes numerical samples representing ground motion (e.g., velocity or acceleration) recorded by seismic sensors.
        This document describes the data format of the seismic waveform datasets that are accessible through the same PID.
        In particular, it documents datasets distributed in miniSEED format.
        To fully interpret miniSEED data—such as identifying the recording station, sensor characteristics, and physical units—the corresponding StationXML metadata is required.
        In typical acquisition workflows, waveform streams are generated and transmitted using the SeedLink protocol.
        Users can read, manipulate, and visualize miniSEED waveform data using established tools, such as the Python library ObsPy.
        Within this service, resolving the PID with urlappend=?q=metadata or urlappend=?q=provenance provides all the necessary references to access waveform datasets,
        descriptive metadata, and the associated StationXML information. Notably, the provenance response includes the direct URL of the StationXML service
        related to the described miniSEED datasets, enabling full interpretability, reproducibility, and downstream analysis.

        """.strip()

        return self.config.get(
            "MESSAGE_DOCUMENT",
            message_default
        )

    def build_representation(self, message):

        return {
            "message": message
        }

    #
    # -------------------------------------------------------
    # Result contract
    # -------------------------------------------------------
    #

    @staticmethod
    def _result(
        status,
        content=None,
        code=None,
        message=None
    ):

        return {
            "status": status,
            "content": content,
            "content_type": "application/json",
            "error": (
                {
                    "code": code,
                    "message": message
                }
                if code else None
            )
        }