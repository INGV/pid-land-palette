from modules.provenance import Provenance


class WFProvenanceHue:

    def __init__(self, provenance: Provenance):
        self.provenance = provenance

    async def represent(self, handler, handle):

        #
        # Parse request
        #
        params = self.parse_request(handler, handle)

        if params is None:
            return

        #
        # Validate request
        #
        if not self.validate(handler, params):
            return

        #
        # Retrieve domain information
        #
        document = self.retrieve(params)

        if document is None:
            handler.set_status(404)
            handler.write({"error": "PID not found"})
            return

        #
        # Build representation
        #
        representation = self.build_representation(document)

        #
        # Send representation
        #
        handler.set_header(
            "Content-Type",
            "application/ld+json"
        )

        handler.write(representation)

    #
    # -------------------------------------------------------
    # Pipeline
    # -------------------------------------------------------
    #

    def parse_request(self, handler, handle):

        return {
            "handle": handle
        }

    def validate(self, handler, params):

        #
        # Nothing to validate at the moment.
        #
        # This method is intentionally kept to preserve
        # the common Hue pipeline.
        #
        return True

    def retrieve(self, params):

        return self.provenance.get_provenance(
            params["handle"]
        )

    def build_representation(self, document):

        return self.provenance.convert_to_wf_provenance(
            document
        )