"""The plugin families the webui can classify (and therefore search/install),
and the PHAL capability providers — grounded in the real, non-archived repos."""
import pytest

from ovos_webui.pypi import classify


@pytest.mark.parametrize("name,kind", [
    # the modern intent stack was previously unclassifiable -> un-installable
    ("ovos-adapt-pipeline-plugin", "pipeline"),
    ("ovos-padatious-pipeline-plugin", "pipeline"),
    ("ovos-ocp-pipeline-plugin", "pipeline"),
    ("ovos-common-query-pipeline-plugin", "pipeline"),
    ("ovos-ollama-intent-pipeline-plugin", "pipeline"),
    # both solver naming conventions
    ("ovos-solver-wikipedia-plugin", "solver"),
    ("ovos-solver-plugin-wikipedia", "solver"),
    ("ovos-ddg-solver-plugin", "solver"),
    # both translate naming conventions
    ("ovos-translate-plugin-nllb", "translate"),
    ("ovos-google-translate-plugin", "translate"),
    ("ovos-gguf-translate-plugin", "translate"),
    # both lang-detect naming conventions
    ("ovos-lang-detect-plugin-linguonnx", "lang_detect"),
    ("ovos-lang-detector-fasttext-plugin", "lang_detect"),
    ("ovos-lang-detector-classics-plugin", "lang_detect"),
    # the client-of-a-server plugins still classify by their family
    ("ovos-tts-plugin-server", "tts"),
    ("ovos-stt-plugin-server", "stt"),
    ("ovos-translate-plugin-server", "translate"),
    # OCP's MediaProviders, the replacement for the OCP search skills
    ("ovos-media-provider-pyradios", "media_provider"),
    ("ovos-media-provider-somafm", "media_provider"),
    ("ovos-media-provider-youtube-music", "media_provider"),
    # home brands and calendar sources, loaded by their PHAL managers
    ("ovos-home-plugin-dirigera", "home"),
    ("ovos-home-plugin-homeassistant", "home"),
    ("ovos-calendar-plugin-ics", "calendar"),
    # where the listener reads audio from
    ("ovos-microphone-plugin-sounddevice", "microphone"),
    # ovos-skill-adventure's adventures
    ("ovos-adventure-plugin-sunken-ship", "adventure"),
    ("ovos-adventure-plugin-night-watch", "adventure"),
    # ovos-skill-tv's channels
    ("ovos-tv-provider-archive", "tv_provider"),
    # the radio's stations
    ("ovos-radio-provider-dr", "radio_provider"),
    # the panel's own extension pages
    ("ovos-control-panel-mark1", "panel_page"),
    # skills that are not named ovos-skill-*
    ("skill-homeassistant", "skill"),
    ("skill-monster-scanner", "skill"),
])
def test_family_is_classified(name, kind):
    assert classify(name) == kind


def test_network_capability_points_at_the_live_plugin():
    # the archived wifi-setup must not be referenced; network-manager is live
    from ovos_webui import phal

    net = phal.CAPABILITIES["network"]["plugins"]
    assert any("network-manager" in p for p in net)
    assert not any("wifi-setup" in p for p in net)


def test_admin_phal_package_set_is_the_live_plugin():
    # _admin_phal_packages derives from CAPABILITIES admin=True; it must be the
    # live network-manager, not the archived wifi-setup (drives admin routing)
    from ovos_webui.installer import _admin_phal_packages

    pkgs = _admin_phal_packages()
    assert any("network-manager" in p for p in pkgs)
    assert not any("wifi-setup" in p for p in pkgs)


def test_pipeline_plugin_broadcasts_because_core_has_no_installer(monkeypatch):
    """ovos-core binds only the plain `ovos.pip.install` and builds no
    ServiceInstaller, so there is no `ovos.pip.install.ovos_core` to target."""
    from ovos_webui import configio, installer

    # opt in to service targeting (a present webui.install_services block);
    # otherwise the install broadcasts and there is no per-family routing to assert.
    monkeypatch.setattr(configio, "user_or_merged",
                        lambda keys: {} if list(keys) == ["webui", "install_services"] else None)
    assert installer._install_service_for("ovos-adapt-pipeline-plugin") is None


def test_the_panel_itself_is_not_a_page():
    assert classify("ovos-control-panel") is None


@pytest.mark.parametrize("name,service", [
    ("ovos-home-plugin-hue", "ovos_PHAL"),
    ("ovos-calendar-plugin-ics", "ovos_PHAL"),
    ("ovos-microphone-plugin-alsa", "ovos_dinkum_listener"),
])
def test_new_families_install_where_they_load(name, service):
    from ovos_webui.installer import DEFAULT_INSTALL_SERVICE
    from ovos_webui.pypi import classify as kind_of
    assert DEFAULT_INSTALL_SERVICE[kind_of(name)] == service


def test_panel_pages_are_broadcast():
    # the panel loads them, and the panel answers no targeted install topic
    from ovos_webui.installer import DEFAULT_INSTALL_SERVICE
    assert "panel_page" not in DEFAULT_INSTALL_SERVICE
