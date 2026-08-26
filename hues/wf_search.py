
from datetime import datetime
import json
import tornado.web
from rdflib import Graph
from jsonschema import validate, ValidationError
from pyshacl import validate as shacl_validate
from core.utils import normalize_time, is_date_only

class WFSearchHue:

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
        # retrieve search
        #
        ids = self.retrieve(params)

        #
        # Build representation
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
            # 1) Direct query params (?lat=...&lon=...)
            # 2) Handle-style path query (?q=/lat/.../lon/...)
            # --------------------------------------------------

            lat = handler.get_query_argument("lat", None)
            lon = handler.get_query_argument("lon", None)
            rad = handler.get_query_argument("rad", None)
            start = handler.get_query_argument("start", None)
            end = handler.get_query_argument("end", None)
            asof = handler.get_query_argument("asof", None)

            # If standard params are missing, try parsing q
            if not all([lat, lon, rad, start, end, asof]):
                q = handler.get_query_argument("q", None)

                # --- fallback for Handle-style urlappend ---
                if not q:
                    urlappend = handler.get_query_argument("urlappend", None)
                    if urlappend and urlappend.startswith("?q="):
                        q = urlappend[3:]

                if q:
                    parts = [p for p in q.strip("/").split("/") if p]

                    if len(parts) % 2 != 0:
                        handler.set_status(400)
                        handler.write({"error": "Malformed q query structure"})
                        return

                    parsed = dict(zip(parts[::2], parts[1::2]))

                    lat = parsed.get("lat")
                    lon = parsed.get("lon")
                    rad = parsed.get("rad")
                    start = parsed.get("start")
                    end = parsed.get("end")
                    asof = parsed.get("asof")


            # --- check missing param  ---
            missing = [p for p, v in (("lat", lat), ("lon", lon), ("rad", rad), ("start", start), ("end", end), ("asof", asof)) if
                       not v]
            if missing:
                handler.set_status(400)
                handler.write({"error": f"Missing parameter(s) or empty value: {', '.join(missing)}"})
                return

            date_only = (
                    start is not None and
                    end is not None and
                    is_date_only(start) and
                    is_date_only(end)
            )

            # --- validate numeric types ---
            try:
                lat_f = float(lat)
                lon_f = float(lon)
                rad_i = int(rad)
            except ValueError:
                handler.set_status(400)
                handler.write({"error": "Invalid numeric parameter type for lat/lon/rad"})
                return

            # --- check lat/lon ranges ---
            if not (-90 <= lat_f <= 90):
                handler.set_status(400)
                handler.write({"error": "Latitude out of range: must be between -90 and 90"})
                return
            if not (-180 <= lon_f <= 180):
                handler.set_status(400)
                handler.write({"error": "Longitude out of range: must be between -180 and 180"})
                return

            # --- validate date format ---
            try:
                # start_dt = datetime.fromisoformat(start)
                # end_dt = datetime.fromisoformat(end)
                start_dt = normalize_time(start, is_end=False)
                end_dt = normalize_time(end, is_end=True)

            except ValueError:
                handler.set_status(400)
                handler.write({"error": "Invalid date format, must be ISO 8601 (YYYY-MM-DD)"})
                return

            # --- logical check start <= end ---
            if start_dt > end_dt:
                handler.set_status(400)
                handler.write({"error": "Temporal logic error: date start must be earlier than or equal to date end"})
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

                "@type": "WFSearchRequest",

                "spatial": {
                    "lat": lat_f,
                    "lon": lon_f,
                    "rad": rad_i,
                },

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
        if not self._validate_wf_search_json(handler, params):
            return False

        self.log.info(
            "WF-Search JSON Schema validation: OK"
        )

        #
        # SHACL
        #
        if not self._validate_wf_search_shacl(handler, params):
            return False

        self.log.info(
            "WF-Search SHACL validation: OK"
        )

        return True

    def retrieve(self, params):

        flat_params = {

            **params["spatial"],
            **params["temporal"]

        }

        self.log.info(

            "WF-Search executing backend search | "
            f"lat={params['spatial']['lat']} "
            f"lon={params['spatial']['lon']} "
            f"rad={params['spatial']['rad']} "
            f"start={params['temporal']['start']} "
            f"end={params['temporal']['end']}"

        )

        results = self.metadata.do_search(
            flat_params
        )

        ids = [

            doc["dc_identifier"]

            for doc in results

        ]

        self.log.info(

            f"WF-Search backend returned {len(ids)} identifiers"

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

            "WF-Search manifest generated | "
            f"hasPart={len(crate.get('@graph', [])[1].get('hasPart', []))}"

        )

        return crate


    # ---------------------------
    # Validation helpers
    # ---------------------------

    # ---------------------------
    # WF-Search JSON Schema Validation
    # ---------------------------
    def _validate_wf_search_json(self, handler, data):
        try:
            with open(handler.WF_SEARCH_JSON_SCHEMA, "r") as f:
                schema = json.load(f)
            validate(instance=data, schema=schema)
        except FileNotFoundError:
            self.log.error("WF search JSON schema not found")
            handler.set_status(500)
            handler.write({"error": "Validation schema missing"})
            return False
        except ValidationError as e:
            handler.set_status(400)
            handler.write({
                "error": "Invalid wf-search input (JSON Schema)",
                "details": e.message
            })
            return False
        return True

    # ---------------------------
    # WF-Search SHACL Validation
    # ---------------------------
    def _validate_wf_search_shacl(self, handler, data):
        try:
            data_graph = Graph()
            data_graph.parse(
                data=json.dumps(data),
                format="json-ld"
            )

            shacl_graph = Graph()
            shacl_graph.parse(handler.WF_SEARCH_SHACL, format="turtle")

            conforms, _, report = shacl_validate(
                data_graph=data_graph,
                shacl_graph=shacl_graph,
                inference="rdfs"
            )
        except FileNotFoundError:
            self.log.error("WF search SHACL file not found")
            handler.set_status(500)
            handler.write({"error": "SHACL schema missing"})
            return False

        if not conforms:
            handler.set_status(422)
            handler.write({
                "error": "Invalid wf-search input (SHACL)",
                "details": report
            })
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
