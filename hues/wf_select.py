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
#   1. Parse the incoming request.
#   2. Validate the request parameters.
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
# Performs a temporal and waveform-channel-based search for Digital
# Objects matching the requested network, station, location and channel.
#
# Supports wildcard patterns in station, location and channel identifiers,
# according to the WF-Select request contract:
#
#   - '?' matches exactly one character.
#   - Up to two '?' wildcards are allowed in station and channel patterns.
#   - '*' is not allowed in network or station identifiers.
#   - Channel '*' is allowed and matches any three-character channel code.
#   - Location '*' matches any location code, including an empty location.
#   - An empty location explicitly matches records with no location code.
#
# The matching Digital Objects are used to generate an RO-Crate JSON-LD
# representation. The asof parameter defines the temporal reference
# used to retrieve the appropriate versions of the matching objects.
#
# Both the WF-Select request and the generated RO-Crate are validated
# against their respective JSON Schema and SHACL specifications.
#
# -------------------------------------------------------------------------
#
# Required Configuration
#
#    WF_SELECT_JSON_SCHEMA
#         Path to the JSON Schema used to validate WF-Select requests.
#
#    WF_SELECT_SHACL
#         Path to the SHACL specification used to validate
#         WF-Select requests.
#
#    WF_MANIFEST_JSON_SCHEMA
#         Path to the JSON Schema used to validate RO-Crate manifests.
#
#    WF_MANIFEST_SHACL
#         Path to the SHACL specification used to validate
#         RO-Crate manifests.
#
# -------------------------------------------------------------------------
#
# Required Modules
#
#    Metadata
#         Searches for matching Digital Objects and generates
#         the RO-Crate representation.
#
#    Validator
#         Validates WF-Select requests and generated RO-Crate
#         representations against JSON Schema and SHACL specifications.
#
#    Utils
#         Provides date handling and temporal normalization utilities.
#
# -------------------------------------------------------------------------
"""

import re
from datetime import datetime

from core.utils import Utils
from modules.validator import Validator, ValidatorError, DataValidationError


class WFSelectHue:

    def __init__(self, log, config, meta, prov):

        self.log = log
        self.config = config
        self.meta = meta
        self.prov = prov

        self.validator = Validator(config, log)
        self.utils = Utils()

    async def represent(self, request_type, original_query=None):

        #
        # Parse request
        #
        params = self.parse_request(request_type, original_query)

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
                code=validation["code"],
                message=validation["message"]
            )

        #
        # Retrieve search results
        #
        ids = self.retrieve(params)

        #
        # Build representation
        #
        representation = self.build_representation(ids, params)

        if not representation["valid"]:
            return self._result(
                status="invalid",
                code=representation["code"],
                message=representation["message"]
            )

        return self._result(
            status="ok",
            content=representation["content"]
        )

    #
    # -------------------------------------------------------
    # Pipeline
    # -------------------------------------------------------
    #

    def parse_request(self, request_type, original_query=None):

        allowed = {
            "net", "sta", "loc", "cha",
            "start", "end", "asof"
        }

        try:
            #
            # Accept either a dictionary or a slash-separated q string.
            #

            if isinstance(request_type, str):

                parts = request_type.strip("/").split("/")

                if len(parts) % 2 != 0:
                    return None

                keys = parts[::2]

                if len(keys) != len(set(keys)):
                    return None

                if any(not key for key in keys):
                    return None

                parsed = dict(zip(keys, parts[1::2]))
                if not set(parsed).issubset(allowed):
                    return None

            elif isinstance(request_type, dict):

                parsed = request_type.copy()
                if not set(parsed).issubset(allowed):
                    return None

            else:
                return None

            #
            # Required parameters
            #

            required = (
                "net",
                "sta",
                "cha",
                "start",
                "end",
                "asof"
            )

            if any(
                parsed.get(key) in (None, "")
                for key in required
            ):
                return None

            net = parsed["net"]
            sta = parsed["sta"]
            loc = parsed.get("loc")
            cha = parsed["cha"]
            start = parsed["start"]
            end = parsed["end"]
            asof = parsed["asof"]

            #
            # Normalize location
            #

            if loc == "":
                loc = None

            #
            # Wildcard policy
            #

            if net == "*" or sta == "*":
                return None

            #
            # Validate network / station / channel
            #

            network_pattern = r"^[A-Z0-9]{2}$"
            station_pattern = r"^[A-Z0-9?]{3,5}$"
            channel_pattern = r"^[A-Z0-9?]{3}$"

            if not re.fullmatch(network_pattern, net):
                return None

            if not re.fullmatch(station_pattern, sta):
                return None

            if cha != "*" and not re.fullmatch(channel_pattern, cha):
                return None

            #
            # Wildcard limits
            #

            if sta.count("?") > 2:
                return None

            if cha.count("?") > 2:
                return None

            #
            # Preserve date-only information
            #

            date_only = (
                self.utils.is_date_only(start)
                and self.utils.is_date_only(end)
            )

            #
            # Normalize temporal values
            #

            start_dt = self.utils.normalize_time(
                start,
                is_end=False
            )

            end_dt = self.utils.normalize_time(
                end,
                is_end=True
            )

            asof_dt = datetime.fromisoformat(asof)

            if start_dt > end_dt:
                return None

            if asof_dt < end_dt:
                return None

            #
            # Build WF-Select request
            #

            request = {
                "@type": "WFSelectRequest",
                "network": net,
                "station": sta,
                "location": loc,
                "channel": cha,
                "temporal": {
                    "start": start_dt.isoformat(),
                    "end": end_dt.isoformat()
                },
                "asof": asof_dt.isoformat()
            }

            return {
                "request": request,
                "asof": asof_dt,
                "start": start_dt.isoformat(),
                "end": end_dt.isoformat(),
                "date_only": date_only,
                "request_type": request_type,
                "original_query": original_query
            }

        except (ValueError, TypeError, KeyError, OverflowError):
            return None

    def validate(self, params):

        request = params["request"]

        try:
            #
            # JSON Schema
            #

            self.validator.validate_json(
                request,
                self.meta.WF_SELECT_JSON_SCHEMA
            )

            #
            # SHACL
            #

            self.validator.validate_shacl(
                request,
                self.meta.WF_SELECT_SHACL
            )

            return {
                "valid": True,
                "code": None,
                "message": None
            }

        except DataValidationError as e:

            return {
                "valid": False,
                "code": e.code,
                "message": str(e)
            }

        except ValidatorError:
            raise

    def retrieve(self, params):

        request = params["request"]

        self.log.info(
            "WF-Select executing backend query | "
            f"net={request['network']} "
            f"sta={request['station']} "
            f"loc={request['location']} "
            f"cha={request['channel']} "
            f"start={request['temporal']['start']} "
            f"end={request['temporal']['end']}"
        )

        ids = self.meta.find_dc_identifiers(
            request["network"],
            request["station"],
            request["location"],
            request["channel"],
            request["temporal"]["start"],
            request["temporal"]["end"]
        )

        self.log.info(
            f"WF-Select backend returned {len(ids)} identifiers"
        )

        if not ids:
            self.log.warning(
                "WF-Select empty result set | "
                f"net={request['network']} "
                f"sta={request['station']} "
                f"loc={request['location']} "
                f"cha={request['channel']}"
            )

        return ids

    def build_representation(self, ids, params):

        crate = self.meta.generate_ro_crate(
            ids,
            asof=params["asof"],
            original_query=params["original_query"],
            start=params["start"],
            end=params["end"],
            date_only=params["date_only"]
        )

        try:
            #
            # Validate RO-Crate JSON Schema
            #

            self.validator.validate_json(
                crate,
                self.meta.WF_MANIFEST_JSON_SCHEMA
            )

            #
            # Validate RO-Crate SHACL
            #

            self.validator.validate_shacl(
                crate,
                self.meta.WF_MANIFEST_SHACL
            )

            self.log.info(
                "WF-Select manifest generated | "
                f"hasPart={len(crate.get('@graph', [])[1].get('hasPart', []))}"
            )

            return {
                "valid": True,
                "code": None,
                "content": crate
            }

        except DataValidationError as e:

            return {
                "valid": False,
                "code": e.code,
                "message": str(e)
            }

        except ValidatorError:
            raise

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
