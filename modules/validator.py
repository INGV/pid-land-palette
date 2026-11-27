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

# Validator provides reusable JSON Schema and SHACL validation services
# for PID-LAND components.
#
# It centralizes data validation operations and provides a consistent
# exception model to distinguish validation failures from configuration
# and execution errors.
#
# Its main responsibilities include:
#
#   - Loading and validating JSON Schema definitions.
#   - Validating JSON data structures against JSON Schema.
#   - Loading SHACL specifications expressed in Turtle format.
#   - Converting JSON-LD data into RDF graphs.
#   - Executing SHACL validation using RDFS inference.
#   - Reporting validation results through structured exceptions.
#
# The module defines three exception classes:
#
#   - ValidatorError:
#       Base exception for Validator-related errors.
#
#   - ValidatorConfigurationError:
#       Raised when a validation schema cannot be loaded or is invalid.
#
#   - DataValidationError:
#       Raised when input or output data does not conform to the
#       required validation constraints.
#       It also carries an HTTP status code associated with the failure.
#
# Validation outcomes:
#
#   - JSON Schema validation failure:
#       DataValidationError, status 400.
#
#   - Invalid JSON-LD data:
#       DataValidationError, status 400.
#
#   - SHACL conformance failure:
#       DataValidationError, status 422.
#
#   - SHACL execution failure:
#       ValidatorError, code SHACL_EXECUTION_ERROR.
#
#   - Missing, unreadable or invalid validation schema:
#       ValidatorConfigurationError.
#
# The module does not interact directly with HTTP handlers.
# It provides validation results and exceptions to the calling component,
# which is responsible for handling them appropriately.
#
# -------------------------------------------------------------------------
#
# Required Configuration
#
#    None.
#
#    The config object is accepted by the constructor but is not
#    currently used by the implementation.
#
#    Schema paths are supplied directly to validate_json()
#    and validate_shacl().
#
# -------------------------------------------------------------------------
#
# Required Resources
#
#    JSON Schema files
#         JSON Schema definitions used to validate JSON data structures.
#
#    SHACL schema files
#         SHACL specifications expressed in Turtle format,
#         used to validate JSON-LD data through RDF graphs.
#
#    Resource paths are provided by the calling component.
#
# -------------------------------------------------------------------------
#
# Required Dependencies
#
#    jsonschema
#         Loads and validates JSON structures against JSON Schema.
#
#    RDFLib
#         Parses JSON-LD data and Turtle SHACL specifications
#         into RDF graphs.
#
#    pySHACL
#         Executes SHACL validation with RDFS inference.
#
#    Python Standard Library
#         json: loads JSON Schema files and serializes JSON-LD data.
#
#         pathlib: handles validation schema paths.
#
# -------------------------------------------------------------------------
#
# Public Interface
#
#    validate_json(data, schema_path)
#         Validates a JSON data structure against a JSON Schema.
#
#    validate_shacl(data, shacl_path)
#         Validates JSON-LD data against a SHACL specification.
#
# -------------------------------------------------------------------------
"""

import json

from pathlib import Path

from jsonschema import validate as json_validate
from jsonschema.exceptions import ValidationError as JSONValidationError
from jsonschema.exceptions import SchemaError

from rdflib import Graph
from pyshacl import validate as shacl_validate_engine


# -------------------------------------------------------
# Validator Exceptions
# -------------------------------------------------------

class ValidatorError(Exception):
    """Base Validator exception."""

    def __init__(self, message, code="VALIDATOR_ERROR", details=None):
        super().__init__(message)
        self.code = code
        self.details = details


class ValidatorConfigurationError(ValidatorError):
    """Missing or invalid validation schema."""

    def __init__(self, message, details=None):
        super().__init__(
            message,
            code="VALIDATOR_CONFIGURATION_ERROR",
            details=details
        )


class DataValidationError(ValidatorError):
    """Input or output data does not conform to its schema."""

    def __init__(self, message, code, status, details=None):
        super().__init__(
            message,
            code=code,
            details=details
        )
        self.status = status


# -------------------------------------------------------
# Validator
# -------------------------------------------------------

class Validator:

    def __init__(self, config, log):

        self.config = config
        self.log = log

    # ---------------------------------------------------
    # JSON Schema Validation
    # ---------------------------------------------------

    def validate_json(self, data, schema_path):

        schema_path = Path(schema_path)

        #
        # Load schema
        #
        try:
            with open(schema_path, "r") as f:
                schema = json.load(f)

        except (OSError, json.JSONDecodeError) as e:

            self.log.error(
                "JSON Schema loading failed: %s",
                schema_path,
                exc_info=True
            )

            raise ValidatorConfigurationError(
                f"Unable to load JSON Schema: {schema_path}",
                details=str(e)
            ) from e

        #
        # Validate data
        #
        try:
            json_validate(
                instance=data,
                schema=schema
            )

        except JSONValidationError as e:

            self.log.warning(
                "JSON Schema validation failed: %s",
                e.message
            )

            raise DataValidationError(
                message="JSON Schema validation failed",
                code="JSON_SCHEMA_VALIDATION_FAILED",
                status=400,
                details=e.message
            ) from e

        except SchemaError as e:

            self.log.error(
                "Invalid JSON Schema: %s",
                schema_path,
                exc_info=True
            )

            raise ValidatorConfigurationError(
                f"Invalid JSON Schema: {schema_path}",
                details=str(e)
            ) from e

        self.log.debug(
            "JSON Schema validation passed: %s",
            schema_path
        )

        return True

    # ---------------------------------------------------
    # SHACL Validation
    # ---------------------------------------------------

    def validate_shacl(self, data, shacl_path):

        shacl_path = Path(shacl_path)

        #
        # Load SHACL schema
        #
        try:
            shacl_graph = Graph()
            shacl_graph.parse(
                str(shacl_path),
                format="turtle"
            )

        except Exception as e:

            self.log.error(
                "SHACL schema loading failed: %s",
                shacl_path,
                exc_info=True
            )

            raise ValidatorConfigurationError(
                f"Unable to load SHACL schema: {shacl_path}",
                details=str(e)
            ) from e

        #
        # Build data graph
        #
        try:
            data_graph = Graph()
            data_graph.parse(
                data=json.dumps(data),
                format="json-ld"
            )

        except Exception as e:

            self.log.warning(
                "Unable to parse JSON-LD data",
                exc_info=True
            )

            raise DataValidationError(
                message="Invalid JSON-LD data",
                code="INVALID_JSONLD",
                status=400,
                details=str(e)
            ) from e

        #
        # Execute SHACL validation
        #
        try:
            conforms, _, report = shacl_validate_engine(
                data_graph=data_graph,
                shacl_graph=shacl_graph,
                inference="rdfs"
            )

        except Exception as e:

            self.log.error(
                "SHACL validation execution failed",
                exc_info=True
            )

            raise ValidatorError(
                "SHACL validation execution failed",
                code="SHACL_EXECUTION_ERROR",
                details=str(e)
            ) from e

        #
        # Check conformance
        #
        if not conforms:

            self.log.warning(
                "SHACL validation failed:\n%s",
                report
            )

            raise DataValidationError(
                message="SHACL validation failed",
                code="SHACL_VALIDATION_FAILED",
                status=422,
                details=str(report)
            )

        self.log.debug(
            "SHACL validation passed: %s",
            shacl_path
        )

        return True