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
# Produces the WF-Provenance JSON-LD representation of a Digital Object.
#
# The provenance information associated with the requested PID is
# retrieved and converted into the WF-Provenance representation.
#
# -------------------------------------------------------------------------
#
# Required Configuration
#
#    None
#
# -------------------------------------------------------------------------
#
# Required Modules
#
#    Provenance
#         Retrieves Digital Object provenance information and converts
#         it into the WF-Provenance representation.
#
# -------------------------------------------------------------------------
"""

from modules.provenance import Provenance


class WFProvenanceHue:

    def __init__(self, provenance: Provenance):
        self.provenance = provenance

    async def represent(self,  handle):

        #
        # Parse request
        #
        params = self.parse_request( handle)

        if params is None:
            return self._result(
                status="invalid",
                code="INVALID_REQUEST",
                message="Unable to parse request"
            )
        #
        # Validate request
        #
        validation = self.validate(params)

        if not validation["valid"]:
            return self._result(
                status="invalid",
                code="INVALID_REQUEST",
                message=validation["message"]
            )

        #
        # Retrieve domain object
        #
        document = self.retrieve(params)

        if document is None:
            return self._result(
                status="not_found",
                code="PID_NOT_FOUND",
                message=f"PID not found: {handle}"
            )

        #
        # Build representation
        #
        representation = self.build_representation(document)

        return self._result(
            status="ok",
            content=representation
        )

    #
    # -------------------------------------------------------
    # Pipeline
    # -------------------------------------------------------
    #

    def parse_request(self, handle):

        if not handle:
            return None

        return {
            "handle": handle
        }

    def validate(self, params):

        if not params.get("handle"):
            return {
                "valid": False,
                "message": "Missing PID handle"
            }

        return {
            "valid": True,
            "message": None
        }

    def retrieve(self, params):

        return self.provenance.get_provenance(
            params["handle"]
        )

    def build_representation(self, document):

        return self.provenance.convert_to_wf_provenance(
            document
        )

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
            "error": (
                {
                    "code": code,
                    "message": message
                }
                if code else None
            )
        }