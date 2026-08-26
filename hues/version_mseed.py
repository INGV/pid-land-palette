
# -------------------------------------------------------------------------
# Hue Contract
# -------------------------------------------------------------------------
#
# A Hue is responsible for producing one specific representation of a
# Digital Object.
#
# Every Hue follows the same workflow:
#
#   1. Parse the incoming request.
#   2. Validate the request parameters.
#   3. Retrieve the required domain information.
#   4. Build the requested representation.
#   5. Send the representation to the client.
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
# Produces a requested version of a Digital Object in miniSEED format.
#
# -------------------------------------------------------------------------
#
# Required Configuration
#
#    PROD_ARCHIVE
#         Root directory of the production SDS archive.
#
#     VERS_ARCHIVE
#         Root directory of the archived SDS versions.
#
# -------------------------------------------------------------------------
#
# Required Modules
#
#   Metadata
#         Retrieves Digital Object metadata.
#
#     Provenance
#         Retrieves historical versions of Digital Objects.
#
#     Cutter
#         Extracts time windows from miniSEED files.
#
# -------------------------------------------------------------------------



class VersionMSeedHue(BaseHue):

    async def represent(self):

        #
        # Parse request
        #
        params = self.parse_request()

        #
        # Validate request
        #
        self.validate(params)

        #
        # Retrieve domain information
        #
        document = self.retrieve(params)

        #
        # Build representation
        #
        representation = await self.build_representation(document, params)

        #
        # Send representation
        #
        await self.send(representation)

    # --------------------------------------------------------
    # Parse request
    # --------------------------------------------------------

    def parse_request(self):

        return {
            "handle": self.path_kwargs["handle"],
            "version": self.path_kwargs["version"],
            "q": self._extract_query()
        }

    # --------------------------------------------------------
    # Validate request
    # --------------------------------------------------------

    def validate(self, params):

        if not params["handle"]:
            raise ValueError("Missing handle")

        if not params["version"]:
            raise ValueError("Missing version")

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
            raise LookupError("Version not found")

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
            raise LookupError(
                "No file reference in version document"
            )

        #
        # Determine storage location
        #
        latest_doc = self.meta.do_metadata(
            params["handle"]
        )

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

    async def build_representation(self, document, params):

        #
        # Resolve Digital Object location
        #
        abs_path = self._resolve_archive_path(
            document["file_name"],
            document["archive"]
        )

        #
        # Load object
        #
        if params["q"]:
            stream = self._load_sliced_stream(
                abs_path,
                params["q"]
            )
            return {
                "stream": stream,
                "filename": self._build_slice_filename(
                    abs_path,
                    params["q"]
                ),
                "type": "mseed"
            }

        return {
            "path": abs_path,
            "filename": abs_path.name,
            "type": "file"
        }

    # --------------------------------------------------------
    # Send representation
    # --------------------------------------------------------

    async def send(self, representation):

        self.set_header(
            "Content-Type",
            "application/octet-stream"
        )

        self.set_header(
            "Content-Disposition",
            f'attachment; filename="{representation["filename"]}"'
        )

        if representation["type"] == "mseed":

            buf = io.BytesIO()
            representation["stream"].write(buf, format="MSEED")
            buf.seek(0)

            while chunk := buf.read(4096):
                self.write(chunk)
                await self.flush()

            return

        with open(representation["path"], "rb") as f:

            while chunk := f.read(4096):
                self.write(chunk)
                await self.flush()

    # ---------------------------
    # Time Handler
    # ---------------------------
    def _normalize_time(self, t, is_end=False):
        """
        Accept:
        - YYYY-MM-DD
        - YYYY-MM-DDTHH:MM
        - YYYY-MM-DDTHH:MM:SS

        Return a coherent datetime
        """

        if "T" not in t:
            # only date
            if is_end:
                return datetime.fromisoformat(t + "T23:59:59")
            else:
                return datetime.fromisoformat(t + "T00:00:00")

        return datetime.fromisoformat(t)






