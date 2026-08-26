class DocumentHue:

    def __init__(self, config):
        self.config = config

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
        # Retrieve domain information
        #
        message = self.retrieve(params)

        #
        # Build representation
        #
        representation = self.build_representation(message)

        #
        # Send representation
        #
        handler.write(representation)

    #
    # -------------------------------------------------------
    # Pipeline
    # -------------------------------------------------------
    #

    def parse_request(self, handler):

        return {}

    def validate(self, handler, params):

        #
        # Nothing to validate.
        #
        return True

    def retrieve(self, params):

        #
        # Default message
        #
        message_default = (
            "The International Federation of Digital Seismograph Networks (FDSN) "
            "defines miniSEED as a format for digital data and related "
            "information. Metadata counterpart: StationXML."
        )

        return self.config.get(
            "MESSAGE_DOCUMENT",
            message_default
        )

    def build_representation(self, message):

        return {
            "message": message
        }