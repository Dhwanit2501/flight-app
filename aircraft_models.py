"""Additional pinned exterior model assemblies and neutral display materials.

These are offline build definitions, not a live simulator. See each source's
PROVENANCE.md for license, attribution and intentional omissions.
"""
MODELS = {
    'c172': ('fg-c172', ('c172-common',)),
    'e175': ('fg-e175', ('erj175',)),
    'b38m': ('fg-b38m', ('737-8',)),
    'b789': ('fg-b789', ('787-9', 'GEnx')),
}
BLENDER_KINDS = ('a320', 'b738', *MODELS)


def visible(kind, name):
    n = name.lower()
    if kind == 'c172':
        return not any(s in n for s in (
            'interior', 'hotspot', 'tiedown', 'propeller.fast', 'cowlplug',
            'oilcompartment', 'fuelcompartment', 'blocker', 'carpet',
            'glovebox', 'seatmount', 'panel_', 'beaconoff')) and n not in (
                'landinglight', 'taxilight')
    if kind == 'b38m':
        return not (n.startswith(('mlg.', 'nlg.', 'overlay.', 'interior.', 'cargo.'))
                    or n in ('plane',))
    if kind == 'e175':
        return not (any(s in n for s in ('gear', 'tire')) or n.endswith('.in'))
    if kind == 'b789':
        return not any(s in n for s in (
            'gear', 'wheel', 'nosedoor', 'nosewheel', 'cockpit', 'interior',
            'lhfdoor', 'rhfdoor', 'lhibdoor', 'rhibdoor', 'lhobdoor', 'rhobdoor'))
    return True


def shade(kind, name, material):
    """Studio finish: 0 paint, 1 dark, 2 metal, 3 control, 4 glazing."""
    n = name.lower()
    mat, rgb, transparency = material
    if kind == 'c172':
        if ('glas' in n or (n in ('leftwindow', 'rightwindow'))
                or 'wheel' in n and 'strut' not in n or n == 'propeller'):
            return 1
    material_name = mat.lower()
    if ('window' in n and 'frame' not in n and 'bars' not in n
            or n == 'windshield' or 'windshield' in n
            or transparency > .2
            or any(token in material_name for token in ('glass', 'glazing'))):
        return 4
    if any(token in material_name for token in ('black', 'rubber')):
        return 1
    if any(s in n for s in ('fan', 'exhaust', 'enginecore', 'inside', 'opening')):
        if not any(s in n for s in ('fancase', 'fancasing')):
            return 1
    if (any(token in material_name for token in
            ('chrome', 'metal', 'aluminium', 'aluminum', 'silver'))
            or 'chrome' in n or n.endswith(('.cone', 'ring'))):
        return 2
    if any(token in n for token in
           ('aileron', 'elevator', 'rudder', 'spoiler', 'flap', 'slat',
            'reverser', 'trimtab', 'speedbrake')):
        return 3
    return 0
