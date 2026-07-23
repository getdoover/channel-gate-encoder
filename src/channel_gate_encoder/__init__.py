import logging

from pydoover.docker import run_app

from .application import ChannelGateEncoderApplication


class PlatformLogFilter(logging.Filter):
    """Filter out the noisiest platform-interface log lines (pulse spam)."""

    def filter(self, record):
        if getattr(record, "name", "") == "pydoover.docker.platform.platform":
            return record.levelno >= logging.WARNING
        return True


def main():
    """Run the application."""
    run_app(
        ChannelGateEncoderApplication(),
        log_filters=PlatformLogFilter(),
    )
