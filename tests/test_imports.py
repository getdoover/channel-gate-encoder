def test_import_application():
    from channel_gate_encoder.application import ChannelGateEncoderApplication

    assert ChannelGateEncoderApplication.config_cls
    assert ChannelGateEncoderApplication.tags_cls
    assert ChannelGateEncoderApplication.ui_cls


def test_import_config():
    from channel_gate_encoder.app_config import ChannelGateEncoderConfig

    cfg = ChannelGateEncoderConfig()
    assert cfg.channel_a_pin is not None
    assert cfg.channel_b_pin is not None


def test_import_ui():
    from channel_gate_encoder.app_ui import ChannelGateEncoderUI

    # Framework instantiates the declarative UI with (manager, api, app) = None.
    assert ChannelGateEncoderUI(None, None, None) is not None
