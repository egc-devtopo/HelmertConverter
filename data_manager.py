"""
Gestionnaire des données de conversion Helmert.
Charge, sauvegarde et manipule les conversions depuis conversions.json.
"""

import json
import os


CONVERSIONS_FILE = os.path.join(os.path.dirname(__file__), 'conversions.json')


def load_conversions():
    """Charge toutes les conversions depuis le fichier JSON."""
    with open(CONVERSIONS_FILE, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data.get('conversions', [])


def save_conversions(conversions):
    """Sauvegarde la liste des conversions dans le fichier JSON."""
    with open(CONVERSIONS_FILE, 'w', encoding='utf-8') as f:
        json.dump({'conversions': conversions}, f, indent=2, ensure_ascii=False)


def get_enabled_conversions(conversions):
    """Retourne uniquement les conversions activées."""
    return [c for c in conversions if c.get('enabled', True)]


def get_zones(conversions):
    """Retourne la liste triée des zones disponibles (parmi les conversions activées)."""
    zones = sorted(set(c['zone'] for c in get_enabled_conversions(conversions)))
    return zones


def get_conversions_for_zone(conversions, zone):
    """Retourne les conversions activées pour une zone donnée."""
    return [c for c in get_enabled_conversions(conversions) if c['zone'] == zone]


def delete_conversion(conversions, conv_id):
    """Supprime définitivement une conversion par son ID."""
    updated = [c for c in conversions if c['id'] != conv_id]
    save_conversions(updated)
    return updated


def toggle_conversion(conversions, conv_id, enabled):
    """Active ou désactive une conversion."""
    for c in conversions:
        if c['id'] == conv_id:
            c['enabled'] = enabled
            break
    save_conversions(conversions)
    return conversions


def update_notes(conversions, conv_id, notes):
    """Met à jour les notes d'une conversion."""
    for c in conversions:
        if c['id'] == conv_id:
            c['notes'] = notes
            break
    save_conversions(conversions)
    return conversions
