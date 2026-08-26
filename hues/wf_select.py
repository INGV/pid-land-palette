import json
import re

from pathlib import Path
from datetime import datetime

import tornado.web

from jsonschema import validate, ValidationError
from pyshacl import validate as shacl_validate
from rdflib import Graph

from core.utils import normalize_time, is_date_only


class WFSelectHue:

    def __init__(self,
                 config,
                 log,
                 metadata):

        self.config = config
        self.log = log
        self.metadata = metadata

    async def represent(self, handler):

        #
        # Parse request
        #
        params = self.parse_request(handler)

        if params is None:
            return

        #
        # Validate request
        #
        if not self.validate(handler, params):
            return

        #
        # retrieve backend search
        #
        ids = self.retrieve(params)

        #
        # Build RO-Crate
        #
        crate = self.build_representation(handler, ids, params)

        if crate is None:
            return

        #
        # Send representation
        #
        handler.set_header(
            "Content-Type",
            "application/ld+json"
        )

        handler.write(
            json.dumps(crate, indent=2)
        )

    #
    # -------------------------------------------------------
    # Pipeline
    # -------------------------------------------------------
    #
    def parse_request(self, handler):

        try:
            # --------------------------------------------------
            # Support both:
            # 1) Direct query params (?net=...&sta=...)
            # 2) Handle-style path query (?q=/net/.../sta/...)
            # --------------------------------------------------

            net = handler.get_query_argument("net", None)
            sta = handler.get_query_argument("sta", None)
            loc = handler.get_query_argument("loc", None)
            cha = handler.get_query_argument("cha", None)
            start = handler.get_query_argument("start", None)
            end = handler.get_query_argument("end", None)
            asof = handler.get_query_argument("asof", None)

            date_only = (
                    start is not None and
                    end is not None and
                    is_date_only(start) and
                    is_date_only(end)
            )

            # If standard params are missing, try parsing q
            if not all([net, sta, cha, start, end]):
                q = handler.get_query_argument("q", None)

                # --- fallback for Handle-style urlappend ---
                if not q:
                    urlappend = handler.get_query_argument("urlappend", None)
                    if urlappend and urlappend.startswith("?q="):
                        q = urlappend[3:]

                if q:
                    parts = q.strip("/").split("/")

                    if len(parts) % 2 != 0:
                        handler.set_status(400)
                        handler.write({"error": "Malformed q query structure"})
                        return

                    parsed = {}
                    for i in range(0, len(parts), 2):
                        key = parts[i]
                        value = parts[i + 1]  # può essere ""

                        # gestione esplicita loc vuoto
                        if key == "loc" and value == "":
                            value = None

                        parsed[key] = value

                    net = parsed.get("net")
                    sta = parsed.get("sta")
                    loc = parsed.get("loc")
                    cha = parsed.get("cha")
                    start = parsed.get("start")
                    end = parsed.get("end")
                    asof = parsed.get("asof")

                    date_only = (
                            start is not None and
                            end is not None and
                            is_date_only(start) and
                            is_date_only(end)
                    )

            # --- normalize loc ---
            if loc == "":
                loc = None

            # --- wildcard policy ---
            if net == "*" or sta == "*":
                handler.set_status(413)
                handler.write({
                    "error": "Query too large",
                    "details": "Wildcard '*' is not allowed for network or station"
                })
                return

            # --- check empty param ---
            missing = [p for p, v in (("net", net), ("sta", sta), ("cha", cha),
                                      ("start", start), ("end", end), ("asof", asof)) if not v]

            if missing:
                handler.set_status(400)
                handler.write({"error": f"Missing parameter(s) or empty value: {', '.join(missing)}"})
                return

            self.log.info(
                "WF-Select normalized parameters | "
                f"net={net} sta={sta} loc={loc} cha={cha} "
                f"start={start} end={end}"
            )

            if loc is None:
                self.log.warning("WF-Select request without location code (loc=None)")

            if cha == "*":
                self.log.info(
                    "WF-Select wildcard channel query | "
                    f"net={net} sta={sta} loc={loc or '--'} "
                    f"start={start} end={end}"
                )

            # --- validate network/station/channel ---
            network_pattern = r"^[A-Z0-9]{2}$"
            station_pattern = r"^[A-Z0-9?]{3,5}$"
            channel_pattern = r"^[A-Z0-9?]{3}$"

            if not re.match(network_pattern, net):
                handler.set_status(400)
                handler.write({"error": f"Invalid network code: {net}. Must be 2 chars (letters or digits)."})
                return

            if not re.match(station_pattern, sta):
                handler.set_status(400)
                handler.write({"error": f"Invalid station code: {sta}. Must be 3 to 5 chars (letters, digits or ?)."})
                return

            if cha != "*" and not re.match(channel_pattern, cha):
                handler.set_status(400)
                handler.write({
                    "error": f"Invalid channel code: {cha}. Must be 3 chars (letters or ?)."
                })
                return

            # --- wildcard policy ---
            if sta.count("?") > 2:
                handler.set_status(400)
                handler.write({"error": "Too many wildcard characters in station (max 2 allowed)"})
                return

            if cha.count("?") > 2:
                handler.set_status(400)
                handler.write({"error": "Too many wildcard characters in channel (max 2 allowed)"})
                return

            # --- validate date format ---
            try:
                start_dt = normalize_time(start, is_end=False)
                end_dt = normalize_time(end, is_end=True)
            except ValueError:
                handler.set_status(400)
                handler.write({"error": "Invalid date format, must be ISO 8601 (YYYY-MM-DD)"})
                return

            # --- logical check start <= end ---
            if start_dt > end_dt:
                handler.set_status(400)
                handler.write({"error": "Temporal logic error: start must be earlier than or equal to end"})
                return

            # --- validate asof ---
            try:
                asof_dt = datetime.fromisoformat(asof) if asof else datetime.utcnow()
            except ValueError:
                handler.set_status(400)
                handler.write({"error": "Invalid asof date format, must be ISO 8601 (YYYY-MM-DD)"})
                return

            # --- check asof >= end ---
            if asof_dt < end_dt:
                handler.set_status(400)
                handler.write({"error": "Invalid asof: must be >= end date"})
                return

            # --- prepare params JSON-LD ---
            params = {
                "@type": "WFSelectRequest",
                "network": net,
                "station": sta,
                "location": loc,
                "channel": cha,
                "temporal": {
                    "start": start_dt.isoformat(),
                    "end": end_dt.isoformat(),
                },
                "asof": asof_dt.isoformat(),

                #
                # internal values
                #
                "asof_dt": asof_dt,
                "date_only": date_only
            }

            return params

        except tornado.web.MissingArgumentError as e:
            handler.set_status(400)
            handler.write({"error": f"Missing parameter: {e.arg_name}"})
            return



    def validate(self, handler, params):

        #
        # JSON Schema
        #
        if not self._validate_wf_select_json(handler, params):
            return False

        self.log.info("WF-Select JSON Schema validation: OK")

        #
        # SHACL
        #
        if not self._validate_wf_select_shacl(handler, params):
            return False

        self.log.info("WF-Select SHACL validation: OK")

        return True

    def retrieve(self, params):

        self.log.info(
            "WF-Select executing backend query | "
            f"net={params['network']} "
            f"sta={params['station']} "
            f"loc={params['location']} "
            f"cha={params['channel']} "
            f"start={params['temporal']['start']} "
            f"end={params['temporal']['end']}"
        )

        ids = self.metadata.find_dc_identifiers(
            params["network"],
            params["station"],
            params["location"],
            params["channel"],
            params["temporal"]["start"],
            params["temporal"]["end"]
        )

        self.log.info(
            f"WF-Select backend returned {len(ids)} identifiers"
        )

        if not ids:
            self.log.warning(
                "WF-Select empty result set | "
                f"net={params['network']} "
                f"sta={params['station']} "
                f"loc={params['location']} "
                f"cha={params['channel']}"
            )

        return ids


    def build_representation(self,
                      handler,
                      ids,
                      params):

        crate = self.metadata.generate_ro_crate(
            ids,
            asof=params["asof_dt"],
            original_query=handler.request.uri,
            start=params["temporal"]["start"],
            end=params["temporal"]["end"],
            date_only=params["date_only"]
        )

        if not self._validate_manifest_json(handler, crate):
            return None

        if not self._validate_manifest_shacl(handler, crate):
            return None

        self.log.info(
            "WF-Select manifest generated | "
            f"hasPart={len(crate.get('@graph', [])[1].get('hasPart', []))}"
        )

        return crate
    # ---------------------------
    # WF-Select JSON Schema Validation
    # ---------------------------
    def _validate_wf_select_json(self, handler, data):


        schema_path = Path(handler.WF_SELECT_JSON_SCHEMA)
        if not schema_path.is_file():
            handler.set_status(500)
            handler.write({"error": f"WF-Select input JSON Schema not found at {schema_path}"})
            return False

        with open(schema_path, "r") as f:
            schema = json.load(f)

        try:
            validate(instance=data, schema=schema)
            return True
        except ValidationError as e:
            handler.set_status(400)
            handler.write({"error": f"WF-Select JSON Schema validation error: {e.message}"})
            return False

    # ---------------------------
    # WF-Select SHACL Validation
    # ---------------------------
    def _validate_wf_select_shacl(self, handler, data):

        shacl_path = Path(handler.WF_SELECT_SHACL)
        if not shacl_path.is_file():
            handler.set_status(500)
            handler.write({"error": f"WF-Select input SHACL not found at {shacl_path}"})
            return False

        g_data = Graph()
        g_data.parse(data=json.dumps(data), format="json-ld")

        conforms, results_graph, results_text = validate(
            data_graph=g_data,
            shacl_graph=str(shacl_path),
            ont_graph=None,
            inference='rdfs',
            abort_on_first=False,
            meta_shacl=False,
            debug=False
        )

        if not conforms:
            handler.set_status(400)
            handler.write({"error": "WF-Select SHACL validation failed", "details": results_text})
            return False

        return True

    # ---------------------------
    # WF-Manifest JSON Schema Validation
    # ---------------------------
    def _validate_manifest_json(self, handler, data):

        try:
            with open(handler.WF_MANIFEST_JSON_SCHEMA, "r") as f:
                schema = json.load(f)
            validate(instance=data, schema=schema)
        except FileNotFoundError:
            self.log.error(f"WF-Manifest JSON schema not found: {handler.WF_MANIFEST_JSON_SCHEMA}")
            handler.set_status(500)
            handler.write({"error": "Manifest validation schema missing"})
            return False
        except ValidationError as e:
            handler.set_status(400)
            handler.write({
                "error": "WF-Manifest JSON Schema validation failed",
                "details": e.message
            })
            return False

        self.log.info("WF-Manifest JSON Schema validation passed")
        return True

    # ---------------------------
    # WF-Manifest SHACL Validation
    # ---------------------------
    def _validate_manifest_shacl(self, handler, data):

        try:
            g_data = Graph()
            g_data.parse(data=json.dumps(data), format="json-ld")

            shacl_graph = Graph()
            shacl_graph.parse(handler.WF_MANIFEST_SHACL, format="turtle")

            conforms, _, report = shacl_validate(
                data_graph=g_data,
                shacl_graph=shacl_graph,
                inference="rdfs"
            )

        except FileNotFoundError:
            self.log.error(f"WF-Manifest SHACL file not found: {handler.WF_MANIFEST_SHACL}")
            handler.set_status(500)
            handler.write({"error": "Manifest SHACL schema missing"})
            return False

        if not conforms:
            handler.set_status(422)
            handler.write({"error": "WF-Manifest SHACL validation failed", "details": report})
            return False

        self.log.info("WF-Manifest SHACL validation passed")
        return True
