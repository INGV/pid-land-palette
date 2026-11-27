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
#
# Metadata provides access to Digital Object metadata and implements
# the metadata-related operations required by PID-LAND.
#
# Its main responsibilities include:
#
#   - Retrieving metadata associated with a PID.
#   - Performing spatial and temporal searches for Digital Objects.
#   - Identifying Digital Objects matching network, station, location
#     and channel selection criteria.
#   - Converting MongoDB metadata documents into WF-Handle JSON-LD.
#   - Generating RO-Crate JSON-LD representations of search results.
#   - Resolving the version of a Digital Object valid at a given time.
#   - Validating WF-Handle representations against JSON Schema and SHACL.
#
# Metadata acts as the domain access and metadata representation layer
# between PID-LAND Hues and the underlying MongoDB collections.
#
# -------------------------------------------------------------------------
#
# Required Configuration
#
#    MONGO
#         MongoDB connection parameters:
#
#         HOST
#              MongoDB server hostname or IP address.
#
#         PORT
#              MongoDB server port.
#
#         AUTHENTICATE
#              Enables or disables MongoDB authentication.
#
#         USER
#              MongoDB authentication username.
#
#         PASSWORD
#              MongoDB authentication password.
#
#    METADATA
#         DB_NAME
#              Name of the MongoDB database containing WF-Handle
#              metadata.
#
#    PID_ENDPOINT
#         Base URL of the PID resolution service.
#         Default: https://hdl.handle.net/
#
#    WF_SEARCH_JSON_SCHEMA
#         Path to the JSON Schema used to validate WF-Search requests.
#
#    WF_SEARCH_SHACL
#         Path to the SHACL specification used to validate
#         WF-Search requests.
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
# Required Resources
#
#    schema/json/wf-handle.schema.json
#         JSON Schema used to validate WF-Handle representations.
#
#    schema/shacl/wf-handle.shacl.ttl
#         SHACL specification used to validate WF-Handle JSON-LD.
#
# -------------------------------------------------------------------------
#
# Required Dependencies
#
#    PyMongo
#         Provides connectivity and access to MongoDB collections.
#
#    jsonschema
#         Validates WF-Handle JSON structures.
#
#    pySHACL
#         Performs semantic validation against SHACL constraints.
#
#    RDFLib
#         Parses JSON-LD and represents RDF graphs for SHACL validation.
#
#    ObsPy
#         Provides UTCDateTime for seismic time-window operations.
#
# -------------------------------------------------------------------------
#
# MongoDB Collections
#
#    wf_do
#         Stores WF-Handle metadata documents.
#
#    wf_prov.do_vers
#         Provides version history information used to resolve
#         the version of a Digital Object at a given time.
#
# -------------------------------------------------------------------------
"""

import os
import json
import math
from pymongo import MongoClient
from datetime import datetime, timezone, timedelta
from jsonschema import validate, ValidationError, Draft202012Validator
from pyshacl import validate as shacl_validate_engine
from rdflib import Graph
import re
from obspy import UTCDateTime



class Metadata:

    def __init__(self, config, log):
        self.config = config
        self.log = log

        # ---------------------------
        # Validation Schemas (external files)
        # ---------------------------
        self.WF_SEARCH_JSON_SCHEMA = self.config.get("WF_SEARCH_JSON_SCHEMA", "schema/json/wf-search-input.schema.json")
        self.WF_SEARCH_SHACL = self.config.get("WF_SEARCH_SHACL", "schema/shacl/wf-search-input.shacl.ttl")
        self.WF_SELECT_JSON_SCHEMA = self.config.get("WF_SELECT_JSON_SCHEMA", "schema/json/wf-select-input.schema.json")
        self.WF_SELECT_SHACL = self.config.get("WF_SELECT_SHACL", "schema/shacl/wf-select-input.shacl.ttl")
        self.WF_MANIFEST_JSON_SCHEMA = self.config.get("WF_MANIFEST_JSON_SCHEMA",
                                                       "schema/json/wf-manifest-output.schema.json")
        self.WF_MANIFEST_SHACL = self.config.get("WF_MANIFEST_SHACL", "schema/shacl/wf-manifest-output.shacl.ttl")
        self.PID_ENDPOINT = self.config.get("PID_ENDPOINT", "https://hdl.handle.net/")

        # Mongo
        try:
            self.client = MongoClient(config["MONGO"]["HOST"], config["MONGO"]["PORT"])
            self.db = self.client[config['METADATA']['DB_NAME']]
            if config['MONGO']['AUTHENTICATE']:
                self.db.authenticate(
                    config['MONGO']['USER'],
                    config['MONGO']['PASSWORD']
                )
        except Exception:
            self.log.error("MongoDB connection failed", exc_info=True)
            raise

        # Load WF Handle JSON Schema (local, once)
        try:
            schema_path = os.path.abspath(
                os.path.join(os.path.dirname(__file__), "..", "schema", "json", "wf-handle.schema.json")
            )
            with open(schema_path, "r") as f:
                self.schema = json.load(f)
        except Exception:
            self.log.error("Failed to load WF Handle JSON Schema", exc_info=True)
            raise

    # ----------------------------
    # Find Metadata from PID
    # ----------------------------
    def do_metadata(self, handle):
        return self.db.wf_do.find_one({'dc_identifier': handle})

    # ----------------------------
    # get list of PID from bounding-box time-window
    # ----------------------------
    def do_search(self, params):
        deg_lat = params['rad'] / 111
        deg_lon = params['rad'] / (111 * math.cos(math.radians(params['lat'])))
        query = {
            "dc_coverage_t_max": {"$gte": params['start']},
            "dc_coverage_t_min": {"$lte": params['end']},
            "dc_coverage_x": {"$gte": params['lat'] - deg_lat, "$lte": params['lat'] + deg_lat},
            "dc_coverage_y": {"$gte": params['lon'] - deg_lon, "$lte": params['lon'] + deg_lon}
        }
        return list(self.db.wf_do.find(query))

    # ----------------------------
    # Find PID(s) from NSCL
    # ----------------------------
    def find_dc_identifiers(self, net, sta, loc, cha,
                             start_time, end_time):

        # wildcard handling
        sta_part = self._wildcard_to_regex(sta)

        # location handling
        if loc is None or loc == "":
            # explicit empty location (SDS "..")
            loc_part = ""

        elif loc == "*":
            # any location, including empty
            loc_part = ".*"

        else:
            # specific location / wildcards
            loc_part = self._wildcard_to_regex(loc)

        if cha == "*":
            cha_part = r"[A-Z0-9]{3}"
        else:
            cha_part = self._wildcard_to_regex(cha)

        regex = (
            f"^{re.escape(net)}\\."
            f"{sta_part}\\."
            f"{loc_part}"
            f"\\."
            f"{cha_part}\\."
        )


        start_day = start_time[:10] + "T00:00:00Z"
        end_day = end_time[:10] + "T23:59:59Z"

        """
        query = {
            "fileId": {"$regex": regex},
            "dc_coverage_t_min": {"$lte": end_day},
            "dc_coverage_t_max": {"$gte": start_day},
            "enabled": 1
        }
        """

        start_dt = UTCDateTime(start_time)
        end_dt = UTCDateTime(end_time)

        day_regexes = []

        current = UTCDateTime(
            year=start_dt.year,
            month=start_dt.month,
            day=start_dt.day
        )

        last = UTCDateTime(
            year=end_dt.year,
            month=end_dt.month,
            day=end_dt.day
        )

        while current <= last:
            year = current.year
            jday = current.julday

            day_regexes.append(
                regex + f".*\\.{year}\\.{jday:03d}$"
            )

            current += 86400

        if len(day_regexes) == 1:

            query = {
                "fileId": {"$regex": day_regexes[0]},
                "enabled": 1
            }

        else:

            query = {
                "$or": [
                    {"fileId": {"$regex": r}}
                    for r in day_regexes
                ],
                "enabled": 1
            }

        self.log.info(f"MongoDB query : {query}")

        projection = {
            "dc_identifier": 1,
            "_id": 0
        }

        self.log.info(
            f"WF-Select SDS days: "
            f"{[(r[-8:]) for r in day_regexes]}"
        )
        results = self.db.wf_do.find(query, projection)

        return [doc["dc_identifier"] for doc in results]


    # ----------------------------
    # Convert Mongo doc to WF Handle JSON
    # ----------------------------
    def convert_to_wf_handle(self, doc):

        # "$schema": self.schema.get("$id"),
        #    "$schema": self.schema.get("$schema"),
        #  doc.get("dc_rights")
        # f"Detailed documentation available at "   f"Provenance information available at "

        wf_handle = {
            "@context": {
                "dc": "http://purl.org/dc/elements/1.1/",
                "dcterms": "http://purl.org/dc/terms/",
                "schema": "http://schema.org/",
                "file": "http://schema.org/DigitalDocument"
            },
            "@type": "WF Handle",

            "dc:identifier": doc.get("dc_identifier"),
            "dc:creator": doc.get("dc_creator"),
            "dc:date": self._fmt_date(doc.get("dc_date", ''), "dc:date"),
            "dc:format": doc.get("dc_format"),
            "dc:publisher": doc.get("dc_publisher"),
            "dc:rights": "https://creativecommons.org/publicdomain/zero/1.0/",
            "dc:subject": doc.get("dc_subject", ""),
            "dc:title": doc.get("dc_title"),
            # get better type
            "dc:type": f"Dataset, {doc.get('dc_type', '')}",
            "dc:hasVersion": doc.get("dc_hasVersion", "0"),

            "dc:description": (
                f"{self.PID_ENDPOINT}{doc.get('dc_identifier')}?urlappend=?q=document"
            ),
            "dc:provenance": (
                f"{self.PID_ENDPOINT}{doc.get('dc_identifier')}?urlappend=?q=provenance"
            ),

            "dcterms:temporal": {
                "dcterms:start": self._fmt_date(doc.get("dc_coverage_t_min"), "dcterms:start"),
                "dcterms:end": self._fmt_date(doc.get("dc_coverage_t_max"), "dcterms:end")
            },

            "dcterms:spatial": {
                "schema:latitude": doc.get("dc_coverage_x"),
                "schema:longitude": doc.get("dc_coverage_y"),
                "schema:altitude": doc.get("dc_coverage_z", 0)
            },

            "dcterms:available": self._fmt_date(doc.get("dcterms_available"), "dcterms:available"),
            "dcterms:dateAccepted": self._fmt_date(doc.get("dcterms_dateAccepted"), "dcterms:dateAccepted"),
            "dcterms:isPartOf": doc.get("dcterms_isPartOf"),

            "file": {
                "schema:name": doc.get("fileId"),
                "schema:url": f"{self.PID_ENDPOINT}{doc.get('dc_identifier')}"
            }
        }

        # JSON Schema validation (structure)
        self._validate(wf_handle)

        # SHACL validation (semantics)
        self._shacl_validate(wf_handle)

        return wf_handle

    # ----------------------------
    # Convert Wildcard to RegEx
    # ----------------------------
    def _wildcard_to_regex3(self, value):
        """
        Convert user wildcard '?' into Mongo regex '.'
        Safely escapes other regex characters.
        """
        if value is None:
            return ""

        # escape everything
        value = re.escape(value)

        # convert escaped '?' into regex '.'
        value = value.replace(r"\?", ".")

        return value

    # ----------------------------
    # Convert Wildcard to RegEx
    # ----------------------------

    def _wildcard_to_regex(self, value):
        """
        Convert:
          *  -> .*
          ?  -> .
        while escaping everything else
        """

        if value is None:
            return ""

        value = re.escape(value)

        value = value.replace(r"\*", ".*")
        value = value.replace(r"\?", ".")

        return value
        


    # ----------------------------
    # Convert datetime to timezone-aware UTC
    # ----------------------------
    def to_utc(self,dt):

        if isinstance(dt, datetime):
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)

        # stringa
        s = str(dt)

        if s.endswith("Z"):
            s = s.replace("Z", "+00:00")

        d = datetime.fromisoformat(s)

        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)

        return d

    # ----------------------------
    # Check time overlap
    # ----------------------------
    def overlaps(self, a_start, a_end, b_start, b_end):
        return a_start < b_end and a_end > b_start

    # ----------------------------
    # Extract H:M:S
    # ----------------------------
    def extract_hms(self, s):
        s = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        return dt.strftime("%H:%M:%S")

    # ----------------------------
    # Extract Y:M:D
    # ----------------------------
    def extract_ymd(self, s):
        s = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        return dt.strftime("%Y-%m-%d")

    # ----------------------------
    # List day
    # ----------------------------
    def list_days(self, start, end):
        start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
        end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))

        days = []
        current = start_dt.date()
        last = end_dt.date()

        while current <= last:
            days.append(current.isoformat())  # YYYY-MM-DD
            current += timedelta(days=1)

        return days

    # ----------------------------
    # Generate RO-Crate JSON
    # ----------------------------
    def generate_ro_crate(self, file_ids, asof=None, original_query=None, start=None, end=None, date_only=None):

        ro_crate = self._init_ro_crate()
        request_time = asof if asof else datetime.utcnow()

        if original_query:
            if "?urlappend=" in original_query:
                original_query = original_query.lstrip("/")
                ro_crate["@graph"][1]["dc:identifier"] = f"{self.PID_ENDPOINT.rstrip('/')}/{original_query}"
            else:
                base, query = original_query.split("?", 1)
                new_query = f"{base}?urlappend=?{query}"
                new_query = new_query.lstrip("/")
                ro_crate["@graph"][1]["dc:identifier"] = f"{self.PID_ENDPOINT.rstrip('/')}/{new_query}"

        # print(f"start {start}, end {end}")

        # solo_day_start = self.extract_ymd(start)
        # solo_day_end = self.extract_ymd(end)
        solo_time_start = self.extract_hms(start)
        solo_time_end = self.extract_hms(end)

        daily_slices = []

        for day in self.list_days(start, end):
            slice_start = f"{day}T{solo_time_start}"
            slice_end = f"{day}T{solo_time_end}"

            daily_slices.append({
                "start": slice_start,
                "end": slice_end
            })


        for fid in file_ids:

            pid = fid.get("dc_identifier") if isinstance(fid, dict) else fid
            if not pid:
                self.log.warning(f"Invalid PID entry: {fid}")
                continue

            doc = self.db.wf_do.find_one({"dc_identifier": pid})
            if not doc:
                self.log.warning(f"WF Handle not found: {pid}")
                continue

            # resolve current version
            version = self.get_current_version(pid, request_time)

            if version is None:
                self.log.warning(f"No version found for PID {pid} at this asof {request_time}")
                continue

            # ---------------------------
            # SLICING LOGIC
            # ---------------------------
            if not date_only and start and end:

                versioned_pid = (
                    f"{self.PID_ENDPOINT}{pid}"
                    f"?urlappend=?q=version={version}/start/{solo_time_start}/end/{solo_time_end}"
                )

                self.log.debug(f"{pid} version={version} MATCH {solo_time_start} / {solo_time_end}")

            else:
                # date-only or no slicing
                versioned_pid = f"{self.PID_ENDPOINT}{pid}?urlappend=?q=version={version}"

            # ---------------------------
            # BUILD ENTITY
            # ---------------------------
            entity = self._build_ro_crate_file_entity(doc, version)

            entity["@id"] = versioned_pid

            ro_crate["@graph"].append(entity)

            ro_crate["@graph"][1]["hasPart"].append(
                {"@id": versioned_pid}
            )

        return ro_crate

    # ----------------------------
    # Init RO-Crate JSON
    # ----------------------------
    def _init_ro_crate(self):
        return {
            "@context": "https://w3id.org/ro/crate/1.1/context",
            "@graph": [
                {
                    "@id": "ro-crate-metadata.json",
                    "@type": "CreativeWork",
                    "about": {"@id": "./"}
                },
                {
                    "@id": "./",
                    "@type": "Dataset",
                    "name": "INGV mSEED Waveform Collection",
                    "description": "Collection of seismic waveform data",
                    "dateCreated": datetime.utcnow().isoformat() + "Z",
                    "dc:identifier": None,
                    "publisher": {
                        "@type": "Organization",
                        "name": "INGV EIDA NODE"
                    },
                    "hasPart": []
                }
            ]
        }

    # ----------------------------
    # Build RO-Crate JSON
    # ----------------------------

    def _build_ro_crate_file_entity(self, doc, version):

        #  doc.get("dc_rights")
        dc_id = doc.get("dc_identifier")
        versioned_pid = (
            f"{self.PID_ENDPOINT}{dc_id}?urlappend=?q=version={version}"
        )

        return {
            "@id": versioned_pid,
            "@type": "MediaObject",
            "name": doc.get("fileId"),
            "encodingFormat": "application/vnd.fdsn.mseed",

            "temporalCoverage": {
                "@type": "PeriodOfTime",
                "startDate": self._fmt_date(doc.get("dc_coverage_t_min")),
                "endDate": self._fmt_date(doc.get("dc_coverage_t_max"))
            },

            "spatialCoverage": {
                "@type": "Place",
                "geo": {
                    "@type": "GeoCoordinates",
                    "latitude": doc.get("dc_coverage_x"),
                    "longitude": doc.get("dc_coverage_y"),
                    "elevation": doc.get("dc_coverage_z", 0)
                }
            },

            "license": "https://creativecommons.org/publicdomain/zero/1.0/",

            "provenance": (
                f"{self.PID_ENDPOINT}{dc_id}?urlappend=?q=provenance"
            ),
            "metadata": (
                f"{self.PID_ENDPOINT}{dc_id}?urlappend=?q=metadata"
            )
        }



    # ----------------------------
    # Check date format
    # ----------------------------
    def _fmt_date(self, dt, field_name=None):
        """
        Format a date value to ISO 8601 (UTC, Z).

        Accepts:
        - datetime.datetime
        - ISO 8601 string
        - MongoDB {"$date": "..."}
        """

        if not dt:
            return None

        original = dt

        # Mongo extended JSON
        if isinstance(dt, dict) and "$date" in dt:
            dt = dt["$date"]

        # Native datetime from Mongo
        if isinstance(dt, datetime):
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

        # ISO string
        if isinstance(dt, str):
            try:
                return datetime.fromisoformat(dt.rstrip("Z")).isoformat() + "Z"
            except Exception as e:
                self.log.warning(
                    f"Could not parse date for {field_name}: '{original}' ({e})"
                )
                return None

        # Anything else → warning
        self.log.warning(
            f"Invalid date type for {field_name}: "
            f"{type(original).__name__} ({original})"
        )
        return None

    # ----------------------------
    # Schema Validator
    # ----------------------------
    def _validate(self, data):
        try:
            Draft202012Validator(self.schema).validate(data)
        except ValidationError as e:
            self.log.error(
                "WF Handle validation failed",
                extra={"error": str(e), "instance": data}
            )
            raise

    # ----------------------------
    # SHACL Validator (JSON-LD)
    # ----------------------------
    def _shacl_validate(self, jsonld_data):
        """
        Validate WF Handle against SHACL constraints.
        """

        shacl_path = os.path.abspath(
            os.path.join(
                os.path.dirname(__file__),
                "..",
                "schema",
                "shacl",
                "wf-handle.shacl.ttl"
            )
        )

        try:
            data_graph = Graph().parse(
                data=json.dumps(jsonld_data),
                format="json-ld"
            )

            shacl_graph = Graph().parse(
                shacl_path,
                format="turtle"
            )

            conforms, report_graph, report_text = shacl_validate_engine(
                data_graph,
                shacl_graph=shacl_graph,
                inference="rdfs",
                abort_on_first=False,
                allow_infos=False,
                allow_warnings=False
            )

            if not conforms:
                self.log.error("SHACL validation failed")
                self.log.error(report_text)
                raise ValueError("WF Handle SHACL validation failed")

        except Exception:
            self.log.error("SHACL validation error", exc_info=True)
            raise

    def get_current_version(self, pid, at_time=None):
        """
        Return the current version number of a PID at a given time.
        """
        if at_time is None:
            at_time = datetime.utcnow()

        q = {
            "dc_identifier": pid,
            "enabled": 1,
            "schema_startDate": {"$lte": at_time}
        }

        doc = (
            self.client["wf_prov"]["do_vers"]
            .find(q)
            .sort("schema_startDate", -1)
            .limit(1)
        )

        doc = list(doc)
        if not doc:
            return None

        return doc[0].get("dc_hasVersion")