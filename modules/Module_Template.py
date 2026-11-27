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

# ModuleTemplate provides a reusable development template for implementing
# and testing PID-LAND modules independently of the PID-LAND application.
#
# It allows developers to implement and verify a module's functionality
# in an isolated environment, without having to install, configure or
# execute the complete PID-LAND architecture.
#
# The template separates the module implementation from its standalone
# test environment.
#
# Its main components include:
#
#   - ModuleTemplate:
#       Generic class representing the structure of a PID-LAND module.
#       It receives configuration parameters, a logger and optional
#       dependencies through its constructor.
#
#   - run():
#       Placeholder method to be replaced with the actual operations
#       exposed by the concrete module.
#
#   - build_test_logger():
#       Creates a standalone logger for development and debugging.
#
#   - build_test_config():
#       Provides a local configuration structure containing only the
#       parameters required by the module under development.
#
#   - main():
#       Acts as a standalone test harness, instantiating the module
#       and providing its configuration and logger.
#
# Development Workflow:
#
#   1. Copy this template into a temporary development script.
#
#   2. Rename ModuleTemplate and implement the concrete module
#      functionality, replacing the run() placeholder.
#
#   3. Add the configuration parameters required by the module
#      to build_test_config().
#
#   4. Add any external dependencies or supporting components
#      required by the implementation.
#
#   5. Implement test calls and parameters inside main().
#
#   6. Execute the temporary script directly to develop, debug
#      and verify the module independently.
#
# Once development and testing are complete, transfer only the
# concrete module implementation into the PID-LAND modules package.
#
# The standalone test harness (logger, test configuration, main()
# and the __main__ execution guard) must remain outside the final
# module and must not be included in its implementation.
#
# This approach allows modules to be developed and tested independently,
# while preserving the initialization and dependency-injection interface
# expected by PID-LAND.
#
# -------------------------------------------------------------------------
#
# Required Configuration
#
#    None.
#
#    Configuration parameters are defined locally in build_test_config()
#    and must be adapted to the requirements of the module under development.
#
#    The configuration structure is intended to reproduce the relevant
#    subset of the configuration normally supplied by PID-LAND.
#
# -------------------------------------------------------------------------
#
# Required Resources
#
#    None.
#
#    Additional resources required by a concrete module must be
#    configured in the standalone test environment.
#
# -------------------------------------------------------------------------
#
# Required Dependencies
#
#    Python Standard Library
#         logging: provides standalone logging facilities for module
#         development and debugging.
#
#    Additional dependencies must be imported and configured according
#    to the requirements of the concrete module being developed.
#
# -------------------------------------------------------------------------
"""

import logging


class ModuleTemplate:
    def __init__(self, config, log, **dependencies):
        self.config = config
        self.log = log
        self.dependencies = dependencies

    def run(self, **params):
        """Replace with the operations exposed by the concrete module."""
        raise NotImplementedError


def build_test_logger():
    log = logging.getLogger("module_test")
    log.setLevel(logging.DEBUG)
    if not log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(
            "%(asctime)s - %(levelname)s - %(message)s"
        ))
        log.addHandler(handler)
    return log


def build_test_config():
    # Add only the configuration required by the module under development.
    # -----------------------------
    # Test configuration
    # -----------------------------
    config = {
        "SOME_VARS": {
            "SOME_URL": "http://my_host.int.ingv.it:14000",
            "SOME_PATH": "/user/jhon.doe"
        },
        "OTHER_VARS": {
            "OTHER_PATH": "/usr/src/code/project/spare/massimo.fares.keytab",
            "OTHER_USER": "jhon.doe@MY_REALM.INT.INGV.IT"
        }
    }
    return config


def main():
    log = build_test_logger()
    config = build_test_config()
    module = ModuleTemplate(config=config, log=log)

    # Replace with concrete test parameters and calls.
    log.info("Standalone test environment ready.")
    _ = module


if __name__ == "__main__":
    main()
