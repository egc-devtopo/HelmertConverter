def classFactory(iface):
    from .helmert_converter import HelmertConverterPlugin
    return HelmertConverterPlugin(iface)
